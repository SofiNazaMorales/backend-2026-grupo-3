
from sqlalchemy.orm import Session

from app.infrastructure.repositories.auth_repository import (
    AuthRepositorySQLAlchemy,
)
from app.infrastructure.security.password_gateway import (
    PasswordGatewayAdapter,
)
from app.infrastructure.security.token_gateway import (
    TokenGatewaySQLAlchemy,
)
from app.infrastructure.email.smtp_email_gateway import (
    SMTPEmailGateway,
)
from app.services.auth_service import AuthService


def crear_auth_service(session: Session) -> AuthService:
    """Construye el servicio de autenticación para una petición."""

    repository = AuthRepositorySQLAlchemy(session)
    tokens = TokenGatewaySQLAlchemy(session)
    passwords = PasswordGatewayAdapter()
    email_gateway = SMTPEmailGateway()

    return AuthService(
        repository=repository,
        tokens=tokens,
        passwords=passwords,
        email_gateway=email_gateway,
    )
