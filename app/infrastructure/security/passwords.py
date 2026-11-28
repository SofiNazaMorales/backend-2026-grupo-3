"""Argon2id para contraseñas. No genera ni valida JWT o refresh tokens."""
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError

from app.domain.password_policy import validate_password


class PasswordSecurity:
    def __init__(self):
        self._hasher = PasswordHasher(
            time_cost=3, memory_cost=65536, parallelism=4, type=Type.ID
        )
        # Misma operación costosa para un identificador inexistente en el login.
        # Este hash no pertenece a una cuenta y no se persiste.
        self._dummy_hash = self._hasher.hash("dummy-password-for-timing-only")

    def hash_password(self, password: str) -> str:
        return self._hasher.hash(validate_password(password))

    def verify_password(self, password: str, password_hash: str | None) -> bool:
        """False para credenciales inválidas; nunca devuelve hash o contraseña."""
        candidate_hash = password_hash or self._dummy_hash
        # Evitar entradas enormes sin aceptar una coincidencia accidental.
        invalid_input = not isinstance(password, str) or len(password) > 1024
        candidate = "invalid-password-for-timing" if invalid_input else password
        try:
            valid = self._hasher.verify(candidate_hash, candidate)
        except (VerificationError, InvalidHashError, TypeError):
            return False
        return bool(valid and password_hash is not None and not invalid_input)

    def needs_rehash(self, password_hash: str) -> bool:
        try:
            return self._hasher.check_needs_rehash(password_hash)
        except (VerificationError, InvalidHashError, TypeError):
            return True
