from datetime import datetime, timedelta, timezone

import pytest

from app.domain.login_policy import LoginAttemptState, LoginPolicy
from app.domain.password_policy import PasswordPolicyError, validate_password
from app.infrastructure.security.passwords import PasswordSecurity


@pytest.fixture(scope="module")
def passwords():
    return PasswordSecurity()


@pytest.mark.parametrize("value", ["", "corta", "a" * 11, "a" * 1025, None])
def test_password_rechaza_longitud_y_tipo_sin_revelar_secreto(value):
    with pytest.raises(PasswordPolicyError) as error:
        validate_password(value)
    if isinstance(value, str) and value:
        assert value not in str(error.value)


def test_password_acepta_doce_caracteres_y_conserva_espacios_unicode():
    assert validate_password("a" * 12) == "a" * 12
    value = "  Frase con ñ y espacios  "
    assert validate_password(value) == value


def test_hash_argon2id_es_salado_y_verificable(passwords):
    secret = "una-clave-de-prueba-segura"
    one, two = passwords.hash_password(secret), passwords.hash_password(secret)
    assert one.startswith("$argon2id$") and two.startswith("$argon2id$")
    assert one != two and secret not in one
    assert passwords.verify_password(secret, one)
    assert not passwords.verify_password("otra-clave-incorrecta", one)
    assert not passwords.needs_rehash(one)


def test_hash_aplica_misma_politica_para_registro_y_reset(passwords):
    with pytest.raises(PasswordPolicyError):
        passwords.hash_password("demasiadoc")
    secret = "otra-clave-de-prueba"
    assert passwords.verify_password(secret, passwords.hash_password(secret))


def test_credencial_inexistente_hash_corrupto_y_entrada_excesiva(passwords):
    assert not passwords.verify_password("una-clave-de-prueba", None)
    assert not passwords.verify_password("una-clave-de-prueba", "hash-invalido")
    assert not passwords.verify_password("a" * 1025, None)
    assert passwords.needs_rehash("hash-invalido")


def test_cinco_fallos_bloquean_sin_extender_bloqueo():
    policy, state = LoginPolicy(), LoginAttemptState()
    now = datetime(2026, 11, 28, tzinfo=timezone.utc)
    for number in range(5):
        state = policy.record_failure(state, now)
        assert policy.is_blocked(state, now) == (number == 4)
    assert state.blocked_until == now + timedelta(minutes=5)
    assert policy.record_failure(state, now + timedelta(minutes=1)) == state


def test_bloqueo_caduca_y_login_valido_reinicia_contador():
    policy = LoginPolicy()
    now = datetime(2026, 11, 28, tzinfo=timezone.utc)
    state = LoginAttemptState(5, now, now + timedelta(minutes=5))
    later = now + timedelta(minutes=5)
    assert not policy.is_blocked(state, later)
    assert policy.record_failure(state, later) == LoginAttemptState(1, later, None)
    assert policy.record_success() == LoginAttemptState()


def test_ventana_de_intentos_expira_sin_dormir():
    policy = LoginPolicy()
    now = datetime(2026, 11, 28, tzinfo=timezone.utc)
    before = LoginAttemptState(4, now - timedelta(minutes=16))
    assert policy.record_failure(before, now) == LoginAttemptState(1, now, None)
