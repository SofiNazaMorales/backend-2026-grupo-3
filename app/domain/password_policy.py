"""Política compartida por registro y restablecimiento, independiente de HTTP y ORM."""

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 1024


class PasswordPolicyError(ValueError):
    """La contraseña no cumple la política, sin incluir su valor en el error."""


def validate_password(password: str) -> str:
    if not isinstance(password, str):
        raise PasswordPolicyError("La contraseña debe ser texto")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordPolicyError("La contraseña debe tener al menos 12 caracteres")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordPolicyError("La contraseña no puede superar 1024 caracteres")
    # Los espacios y Unicode forman parte del secreto. No normalizar ni truncar.
    return password
