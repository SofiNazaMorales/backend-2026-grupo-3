
import jwt
import pytest
import jwt
import pytest

from datetime import datetime, timedelta, timezone

from app.infrastructure.security.jwt import (
    crear_access_token,
    crear_token_recuperacion,
    validar_token,
    TokenInvalidoError,
)
from datetime import datetime, timedelta, timezone

from app.infrastructure.security import jwt as seguridad_jwt


@pytest.fixture
def secreto(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "secreto_de_prueba_seguro_con_mas_de_sesenta_y_cuatro_caracteres_para_pruebas")
    monkeypatch.setenv("ACCESS_TOKEN_MINUTOS", "15")


def test_crear_access_token_correctamente(secreto):
    token = seguridad_jwt.crear_access_token(
        sub="12345678-9",
        rol="ESTUDIANTE",
    )

    payload = jwt.decode(
        token,
        "secreto_de_prueba_seguro_con_mas_de_sesenta_y_cuatro_caracteres_para_pruebas",
        algorithms=["HS256"],
    )

    assert payload["sub"] == "12345678-9"
    assert payload["rol"] == "ESTUDIANTE"
    assert payload["type"] == "access"
    assert "jti" in payload
    assert "iat" in payload
    assert "exp" in payload


def test_validar_access_token_correctamente(secreto):
    token = seguridad_jwt.crear_access_token(
        sub="12345678-9",
        rol="ESTUDIANTE",
    )

    payload = seguridad_jwt.validar_token(token, "access")

    assert payload["sub"] == "12345678-9"
    assert payload["rol"] == "ESTUDIANTE"


def test_rechazar_token_con_firma_alterada(secreto):
    token = seguridad_jwt.crear_access_token(
        sub="12345678-9",
        rol="ESTUDIANTE",
    )

    partes = token.split(".")
    partes[2] = ("A" if partes[2][0] != "A" else "B") + partes[2][1:]
    token_alterado = ".".join(partes)

    with pytest.raises(seguridad_jwt.TokenInvalidoError):
        seguridad_jwt.validar_token(token_alterado, "access")


def test_rechazar_token_expirado(secreto):
    ahora = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": "12345678-9",
            "rol": "ESTUDIANTE",
            "type": "access",
            "iat": ahora - timedelta(minutes=10),
            "exp": ahora - timedelta(minutes=5),
            "jti": "token-expirado",
        },
        "secreto_de_prueba_seguro_con_mas_de_sesenta_y_cuatro_caracteres_para_pruebas",
        algorithm="HS256",
    )

    with pytest.raises(seguridad_jwt.TokenExpiradoError):
        seguridad_jwt.validar_token(token, "access")


def test_rechazar_token_de_proposito_incorrecto(secreto):
    token = seguridad_jwt.crear_token_recuperacion("12345678-9")

    with pytest.raises(seguridad_jwt.TipoTokenIncorrectoError):
        seguridad_jwt.validar_token(token, "access")


def test_rechazar_token_con_secreto_diferente(secreto, monkeypatch):
    token = seguridad_jwt.crear_access_token(
        sub="12345678-9",
        rol="ESTUDIANTE",
    )

    monkeypatch.setenv(
        "JWT_SECRET",
        "otro_secreto_distinto_de_32_caracteres"
    )

    with pytest.raises(seguridad_jwt.TokenInvalidoError):
        seguridad_jwt.validar_token(token, "access")


def test_rechazar_creacion_sin_secreto(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)

    with pytest.raises(RuntimeError):
        seguridad_jwt.crear_access_token(
            sub="12345678-9",
            rol="ESTUDIANTE",
        )


def test_rechazar_sujeto_vacio(secreto):
    with pytest.raises(ValueError):
        seguridad_jwt.crear_access_token(
            sub="",
            rol="ESTUDIANTE",
        )


def test_rechazar_duracion_invalida(secreto, monkeypatch):
    monkeypatch.setenv("ACCESS_TOKEN_MINUTOS", "0")

    with pytest.raises(ValueError):
        seguridad_jwt.crear_access_token(
            sub="12345678-9",
            rol="ESTUDIANTE",
        )

def test_rechazar_algoritmo_incorrecto(secreto):
    token = jwt.encode(
        {
            "sub": "12345678-9",
            "rol": "ESTUDIANTE",
            "type": "access",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
            "jti": "algoritmo-incorrecto",
        },
        "secreto_de_prueba_seguro_con_mas_de_sesenta_y_cuatro_caracteres_para_pruebas",
        algorithm="HS512",
    )

    with pytest.raises(seguridad_jwt.TokenInvalidoError):
        seguridad_jwt.validar_token(token, "access")


def test_rechazar_fecha_emision_futura(secreto):
    ahora = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": "12345678-9",
            "rol": "ESTUDIANTE",
            "type": "access",
            "iat": ahora + timedelta(minutes=10),
            "exp": ahora + timedelta(minutes=20),
            "jti": "fecha-futura",
        },
        "secreto_de_prueba_seguro_con_mas_de_sesenta_y_cuatro_caracteres_para_pruebas",
        algorithm="HS256",
    )

    with pytest.raises(seguridad_jwt.TokenInvalidoError):
        seguridad_jwt.validar_token(token, "access")


def test_rechazar_tipo_de_token_desconocido(secreto):
    token = seguridad_jwt.crear_access_token(
        sub="12345678-9",
        rol="ESTUDIANTE",
    )

    with pytest.raises(ValueError):
        seguridad_jwt.validar_token(token, "refresh")

def test_crear_token_recuperacion_correctamente(secreto):
    token = seguridad_jwt.crear_token_recuperacion("12345678-9")

    payload = seguridad_jwt.validar_token(token, "password_reset")

    assert payload["sub"] == "12345678-9"
    assert payload["type"] == "password_reset"
    assert "jti" in payload
    assert "exp" in payload


def test_token_recuperacion_no_tiene_rol_de_acceso(secreto):
    token = seguridad_jwt.crear_token_recuperacion("12345678-9")

    payload = seguridad_jwt.validar_token(token, "password_reset")

    assert "rol" not in payload


def test_rechazar_token_recuperacion_expirado(secreto):
    ahora = datetime.now(timezone.utc)

    token = jwt.encode(
        {
            "sub": "12345678-9",
            "type": "password_reset",
            "iat": ahora - timedelta(minutes=30),
            "exp": ahora - timedelta(minutes=15),
            "jti": "recuperacion-expirada",
        },
        "secreto_de_prueba_seguro_con_mas_de_sesenta_y_cuatro_caracteres_para_pruebas",
        algorithm="HS256",
    )

    with pytest.raises(seguridad_jwt.TokenExpiradoError):
        seguridad_jwt.validar_token(token, "password_reset")
def test_rechazar_secreto_menor_a_32_caracteres(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "secreto_corto")

    with pytest.raises(RuntimeError):
        crear_access_token("12345678-9", "estudiante")

def test_rechazar_access_token_con_sujeto_vacio(secreto):
    with pytest.raises(ValueError):
        crear_access_token("", "estudiante")
def test_rechazar_recovery_token_con_sujeto_vacio(secreto):
    with pytest.raises(ValueError):
        crear_token_recuperacion("")
def test_rechazar_duracion_recovery_invalida(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", "secreto_de_prueba_seguro_de_32_caracteres")
    monkeypatch.setenv("RECOVERY_TOKEN_MINUTOS", "0")

    with pytest.raises(ValueError):
        crear_token_recuperacion("12345678-9")
def test_rechazar_token_sin_campos_obligatorios(secreto):
    token = jwt.encode(
        {
            "sub": "12345678-9",
            "type": "access",
        },
        "secreto_de_prueba_seguro_de_32_caracteres",
        algorithm="HS256",
    )

    with pytest.raises(TokenInvalidoError):
        validar_token(token, "access")
def test_rechazar_token_con_sujeto_invalido(secreto):
    token = jwt.encode(
        {
            "sub": "",
            "rol": "estudiante",
            "type": "access",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
            "jti": "identificador-prueba",
        },
        "secreto_de_prueba_seguro_de_32_caracteres",
        algorithm="HS256",
    )

    with pytest.raises(TokenInvalidoError):
        validar_token(token, "access")
def test_rechazar_access_token_sin_rol(secreto):
    token = jwt.encode(
        {
            "sub": "12345678-9",
            "type": "access",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
            "jti": "identificador-prueba",
        },
        "secreto_de_prueba_seguro_de_32_caracteres",
        algorithm="HS256",
    )

    with pytest.raises(TokenInvalidoError):
        validar_token(token, "access")
def test_rechazar_access_token_con_rol_vacio(secreto):
    with pytest.raises(ValueError):
        crear_access_token("12345678-9", "")
def test_rechazar_token_con_sujeto_vacio(secreto, monkeypatch):
    payload = {
        "sub": "",
        "rol": "estudiante",
        "type": "access",
        "jti": "identificador-prueba",
    }

    monkeypatch.setattr(jwt, "decode", lambda *args, **kwargs: payload)

    with pytest.raises(TokenInvalidoError):
        validar_token("token-prueba", "access")
def test_rechazar_token_con_jti_vacio(secreto, monkeypatch):
    payload = {
        "sub": "12345678-9",
        "rol": "estudiante",
        "type": "access",
        "jti": "",
    }

    monkeypatch.setattr(jwt, "decode", lambda *args, **kwargs: payload)

    with pytest.raises(TokenInvalidoError):
        validar_token("token-prueba", "access")
def test_rechazar_token_con_rol_vacio(secreto, monkeypatch):
    payload = {
        "sub": "12345678-9",
        "rol": "",
        "type": "access",
        "jti": "identificador-prueba",
    }

    monkeypatch.setattr(jwt, "decode", lambda *args, **kwargs: payload)

    with pytest.raises(TokenInvalidoError):
        validar_token("token-prueba", "access")
def test_rechazar_duracion_access_no_numerica(monkeypatch):
    monkeypatch.setenv(
        "JWT_SECRET",
        "secreto_de_prueba_seguro_de_32_caracteres"
    )
    monkeypatch.setenv("ACCESS_TOKEN_MINUTOS", "abc")

    with pytest.raises(RuntimeError):
        crear_access_token("12345678-9", "estudiante")
def test_rechazar_duracion_recovery_no_numerica(monkeypatch):
    monkeypatch.setenv(
        "JWT_SECRET",
        "secreto_de_prueba_seguro_de_32_caracteres"
    )
    monkeypatch.setenv("RECOVERY_TOKEN_MINUTOS", "abc")

    with pytest.raises(RuntimeError):
        crear_token_recuperacion("12345678-9")
@pytest.mark.parametrize("token", ["", None, 123])
def test_rechazar_token_vacio_o_tipo_incorrecto(secreto, token):
    with pytest.raises(TokenInvalidoError):
        validar_token(token, "access")
def test_access_token_version_por_defecto(secreto):
    token = crear_access_token(
        "12345678-9",
        "ESTUDIANTE",
    )

    payload = validar_token(token, "access")

    assert payload["token_version"] == 0


def test_access_token_version_personalizada(secreto):
    token = crear_access_token(
        "12345678-9",
        "ESTUDIANTE",
        token_version=3,
    )

    payload = validar_token(token, "access")

    assert payload["token_version"] == 3


@pytest.mark.parametrize(
    "version",
    [-1, 1.5, "1", True, None],
)
def test_rechazar_creacion_con_token_version_invalida(secreto, version):
    with pytest.raises(ValueError):
        crear_access_token(
            "12345678-9",
            "ESTUDIANTE",
            token_version=version,
        )


@pytest.mark.parametrize(
    "version",
    [-1, 1.5, "1", True, None],
)
def test_rechazar_validacion_con_token_version_invalida(
    secreto,
    monkeypatch,
    version,
):
    payload = {
        "sub": "12345678-9",
        "rol": "ESTUDIANTE",
        "type": "access",
        "token_version": version,
        "jti": "identificador-prueba",
    }

    monkeypatch.setattr(
        jwt,
        "decode",
        lambda *args, **kwargs: payload,
    )

    with pytest.raises(TokenInvalidoError):
        validar_token("token-prueba", "access")


def test_rechazar_access_token_sin_token_version(secreto):
    token = jwt.encode(
        {
            "sub": "12345678-9",
            "rol": "ESTUDIANTE",
            "type": "access",
            "iat": datetime.now(timezone.utc),
            "exp": datetime.now(timezone.utc) + timedelta(minutes=15),
            "jti": "identificador-prueba",
        },
        "secreto_de_prueba_seguro_de_32_caracteres",
        algorithm="HS256",
    )

    with pytest.raises(TokenInvalidoError):
        validar_token(token, "access")
