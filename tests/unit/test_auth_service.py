"""Pruebas de coordinación con dobles, no integración real de tokens/BD."""
from dataclasses import replace
from datetime import timedelta

import pytest

from app.domain.auth_errors import AuthError
from app.domain.password_policy import PasswordPolicyError
from tests.unit.auth_doubles import build_service

EMAIL = "demo@example.com"
PASSWORD = "Clave-de-prueba-123"


@pytest.fixture
def setup():
    service, repo, tokens = build_service()
    service.register("Alexis",EMAIL, PASSWORD)
    return service, repo, tokens


def test_registro_normaliza_y_rol_lo_asigna_servidor():
    service, repo, _ = build_service()
    user = service.register("Alexis", "  DEMO@EXAMPLE.COM  ", PASSWORD)
    assert user.email == EMAIL and user.rol == "estudiante"
    assert repo.commits == 1 and PASSWORD not in repr(user)
    assert user.nombre == "Alexis"
    with pytest.raises(AuthError) as error:
        service.register("Alexis", EMAIL, PASSWORD)
    assert error.value.status_code == 409


def test_duplicado_concurrente_se_traduce_a_conflicto():
    service, repo, _ = build_service()
    repo.duplicate_race = True
    with pytest.raises(AuthError) as error:
        service.register("Alexis", EMAIL, PASSWORD)
    assert error.value.status_code == 409 and repo.rollbacks == 1


def test_login_valido_y_fallo_generico_para_usuario_inexistente(setup):
    service, repo, _ = setup
    session = service.login(EMAIL, PASSWORD)
    assert session.access_token and repo.attempts[EMAIL].failures == 0
    errors = []
    for email in (EMAIL, "unknown@example.com"):
        with pytest.raises(AuthError) as error:
            service.login(email, "incorrecta")
        errors.append((error.value.status_code, error.value.detail))
    assert errors[0] == errors[1] and errors[0][0] == 401
    assert repo.attempts["unknown@example.com"].failures == 1


def test_fallos_se_confirman_aunque_login_rechace_y_bloqueo_vence(setup):
    service, repo, _ = setup
    for _ in range(5):
        with pytest.raises(AuthError):
            service.login(EMAIL, "incorrecta")
    assert repo.attempts[EMAIL].failures == 5
    assert repo.rollbacks == 0
    until = repo.attempts[EMAIL].blocked_until
    with pytest.raises(AuthError):
        service.login(EMAIL, PASSWORD)
    assert repo.attempts[EMAIL].blocked_until == until
    service.clock = lambda: until + timedelta(seconds=1)
    assert service.login(EMAIL, PASSWORD).access_token
    assert repo.attempts[EMAIL].failures == 0


def test_login_cuenta_inactiva_no_emite_sesion(setup):
    service, repo, _ = setup
    repo.users["1"] = replace(repo.users["1"], activo=False)
    with pytest.raises(AuthError) as error:
        service.login(EMAIL, PASSWORD)
    assert error.value.status_code == 401


@pytest.mark.parametrize("token", ["invalido", "access-1--1", "access-unknown-0", "access-1-99"])
def test_me_rechaza_identidad_invalida_o_version_anterior(setup, token):
    service, _, _ = setup
    with pytest.raises(AuthError) as error:
        service.current_user(token)
    assert error.value.status_code == 401


def test_me_usuario_activo_y_rol_desde_bd_no_del_token(setup):
    service, repo, _ = setup
    assert service.current_user("access-1-0").rol == "estudiante"
    repo.users["1"] = replace(repo.users["1"], activo=False)
    with pytest.raises(AuthError):
        service.current_user("access-1-0")


def test_refresh_reutilizado_confirma_revocacion_antes_de_rechazar(setup):
    service, repo, _ = setup
    assert service.refresh("refresh-test").access_token
    before = repo.commits
    with pytest.raises(AuthError) as error:
        service.refresh("refresh-test")
    assert error.value.status_code == 401
    assert "family" in repo.revoked and repo.commits == before+1


def test_refresh_invalido_y_cuenta_inactiva(setup):
    service, repo, _ = setup
    with pytest.raises(AuthError):
        service.refresh("otro-token")
    repo.users["1"] = replace(repo.users["1"], activo=False)
    with pytest.raises(AuthError):
        service.refresh("refresh-test")
    assert "1" in repo.revoked


def test_logout_revoca_familia_y_token_invalido_rechaza(setup):
    service, repo, _ = setup
    service.logout("refresh-test")
    assert "family" in repo.revoked
    with pytest.raises(AuthError):
        service.logout("incorrecto")


def test_solicitud_recuperacion_no_filtra_si_cuenta_existe(setup):
    service, repo, tokens = setup
    assert service.request_recovery(EMAIL) is None
    assert service.request_recovery("unknown@example.com") is None
    repo.users["1"] = replace(repo.users["1"], activo=False)
    assert service.request_recovery(EMAIL) is None
    assert tokens.requested == ["1", None, None]


def test_reset_cambia_hash_version_revoca_sesiones_y_rechaza_reuso(setup):
    service, repo, _ = setup
    new = "Clave-nueva-de-prueba-456"
    service.reset_password("recovery-test", new)
    assert repo.users["1"].token_version == 1
    assert repo.recovery_used and "1" in repo.revoked
    assert service.login(EMAIL, new).access_token
    for action in (lambda: service.login(EMAIL, PASSWORD),
                   lambda: service.current_user("access-1-0"),
                   lambda: service.reset_password("recovery-test", "Otra-clave-nueva-789")):
        with pytest.raises(AuthError):
            action()


def test_reset_rechaza_clave_anterior_sin_consumir_permiso(setup):
    service, repo, _ = setup
    with pytest.raises(AuthError) as error:
        service.reset_password("recovery-test", PASSWORD)
    assert error.value.status_code == 400
    assert not repo.recovery_used and repo.users["1"].token_version == 0


def test_reset_hash_consumo_y_revocacion_son_atomicos(setup):
    service, repo, tokens = setup
    tokens.fail_revoke = True
    with pytest.raises(RuntimeError):
        service.reset_password("recovery-test", "Clave-nueva-de-prueba-456")
    assert not repo.recovery_used and repo.users["1"].token_version == 0
    assert repo.users["1"].password_hash == "test-hash:"+PASSWORD


def test_reset_invalido_inactivo_y_politica(setup):
    service, repo, _ = setup
    with pytest.raises(AuthError) as error:
        service.reset_password("invalido", "Clave-nueva-de-prueba-456")
    assert error.value.code == "INVALID_RECOVERY"
    repo.users["1"] = replace(repo.users["1"], activo=False)
    with pytest.raises(AuthError):
        service.reset_password("recovery-test", "Clave-nueva-de-prueba-456")
    assert not repo.recovery_used
    with pytest.raises(PasswordPolicyError):
        service.reset_password("recovery-test", "corta")
