
import secrets
import hashlib
import hmac


def generar_refresh_token() -> str:
    """
    Genera un Refresh Token aleatorio y criptográficamente seguro.
    """

    return secrets.token_urlsafe(64)


def hash_refresh_token(token: str) -> str:
    """
    Genera el SHA-256 del Refresh Token para almacenarlo en la BD.
    """

    if not isinstance(token, str) or not token:
        raise ValueError("El Refresh Token no puede estar vacío.")

    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def verificar_refresh_token(token: str, hash_guardado: str) -> bool:
    """
    Comprueba si un Refresh Token coincide con el hash almacenado.
    Utiliza comparación de tiempo constante.
    """

    if not isinstance(token, str) or not token:
        return False

    if not isinstance(hash_guardado, str) or not hash_guardado:
        return False

    hash_calculado = hash_refresh_token(token)

    return hmac.compare_digest(hash_calculado, hash_guardado)
