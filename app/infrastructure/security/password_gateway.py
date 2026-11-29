
from app.infrastructure.security.passwords import PasswordSecurity


class PasswordGatewayAdapter:
    """Adapta PasswordSecurity al contrato PasswordGateway."""

    def __init__(self, security: PasswordSecurity | None = None):
        self.security = security or PasswordSecurity()

    def hash_password(self, password: str) -> str:
        return self.security.hash_password(password)

    def verify_password(
        self,
        password: str,
        password_hash: str | None,
    ) -> bool:
        return self.security.verify_password(password, password_hash)
