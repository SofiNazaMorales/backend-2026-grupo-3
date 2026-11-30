
import os
import uuid
from datetime import datetime, timedelta, timezone

import jwt
from jwt.exceptions import ExpiredSignatureError, InvalidTokenError


ALGORITHM = "HS256"


# Excepciones propias del módulo
class TokenInvalidoError(Exception):
    """El token no es válido."""


class TokenExpiradoError(Exception):
    """El token ha expirado."""


class TipoTokenIncorrectoError(Exception):
    """El token no corresponde al propósito esperado."""


def _obtener_secret() -> str:
    """Obtiene y comprueba el secreto utilizado para firmar JWT."""

    secret = os.getenv("JWT_SECRET")

    if not secret:
        raise RuntimeError("La variable JWT_SECRET no está configurada.")

    if len(secret) < 32:
        raise RuntimeError("JWT_SECRET debe tener al menos 32 caracteres.")

    return secret


def _obtener_minutos(variable: str, defecto: str) -> int:
    """Obtiene una duración en minutos desde una variable de entorno."""

    try:
        minutos = int(os.getenv(variable, defecto))
    except ValueError as error:
        raise RuntimeError(
            f"La variable {variable} debe contener un número entero."
        ) from error

    if minutos <= 0:
        raise ValueError(
            f"La duración configurada en {variable} debe ser positiva."
        )

    return minutos


def _generar_token(datos: dict, duracion: timedelta) -> str:
    """Genera un JWT firmado con HS256."""

    ahora = datetime.now(timezone.utc)

    payload = {
        **datos,
        "iat": ahora,
        "exp": ahora + duracion,
        "jti": str(uuid.uuid4()),
    }

    return jwt.encode(
        payload,
        _obtener_secret(),
        algorithm=ALGORITHM,
    )


def crear_access_token(
    sub: str,
    rol: str,
    token_version: int = 0,
) -> str:
    """Crea un token de acceso para un usuario."""

    if not isinstance(sub, str) or not sub:
        raise ValueError("El sujeto del token no puede estar vacío.")

    if not isinstance(rol, str) or not rol:
        raise ValueError("El rol del usuario no puede estar vacío.")

    if (
        isinstance(token_version, bool)
        or not isinstance(token_version, int)
        or token_version < 0
    ):
        raise ValueError("La versión del token debe ser un entero no negativo.")

    minutos = _obtener_minutos("ACCESS_TOKEN_MINUTOS", "15")

    return _generar_token(
        {
            "sub": sub,
            "rol": rol,
            "type": "access",
            "token_version": token_version,
        },
        timedelta(minutes=minutos),
    )


def crear_token_recuperacion(sub: str) -> str:
    """Crea un JWT exclusivo para recuperar una contraseña."""

    if not isinstance(sub, str) or not sub:
        raise ValueError("El sujeto del token no puede estar vacío.")

    minutos = _obtener_minutos("RECOVERY_TOKEN_MINUTOS", "15")

    return _generar_token(
        {
            "sub": sub,
            "type": "password_reset",
        },
        timedelta(minutes=minutos),
    )


def validar_token(token: str, tipo: str) -> dict:

    if tipo not in ("access", "password_reset"):
        raise ValueError("El tipo de token solicitado no es válido.")

    if not isinstance(token, str) or not token:
        raise TokenInvalidoError("El token no puede estar vacío.")

    try:
        payload = jwt.decode(
            token,
            _obtener_secret(),
            algorithms=[ALGORITHM],
            options={
                "require": ["sub", "iat", "exp", "jti", "type"],
            },
        )

    except ExpiredSignatureError as error:
        raise TokenExpiradoError("El token ha expirado.") from error

    except InvalidTokenError as error:
        raise TokenInvalidoError("El token no es válido.") from error

    if payload.get("type") != tipo:
        raise TipoTokenIncorrectoError(
            "El token no corresponde al propósito solicitado."
        )

    if not isinstance(payload.get("sub"), str) or not payload["sub"]:
        raise TokenInvalidoError("El sujeto del token no es válido.")

    if not isinstance(payload.get("jti"), str) or not payload["jti"]:
        raise TokenInvalidoError("El identificador del token no es válido.")

    if tipo == "access":
        if not isinstance(payload.get("rol"), str) or not payload["rol"]:
            raise TokenInvalidoError("El token no contiene un rol válido.")

        version = payload.get("token_version")

        if (
            isinstance(version, bool)
            or not isinstance(version, int)
            or version < 0
        ):
            raise TokenInvalidoError("La versión del token no es válida.")

    return payload