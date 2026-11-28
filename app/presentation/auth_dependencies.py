"""Punto explícito de conexión con los adaptadores de Sofía/Alexis."""
from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.domain.auth_errors import AuthError
from app.infrastructure.database import get_db
from app.services.auth_contracts import AuthUser
from app.services.auth_service import AuthService

bearer = HTTPBearer(auto_error=False, scheme_name="AccessJWT")


def resolve_auth_service(request: Request, db: Session) -> AuthService:
    factory = getattr(request.app.state, "auth_service_factory", None)
    if factory is None:
        # Sin adaptadores reales no se emiten tokens ni se acepta ninguna identidad.
        raise AuthError(503, "AUTH_NOT_CONFIGURED", "Autenticación pendiente de integración")
    return factory(db)


def get_auth_service(request: Request, db: Session = Depends(get_db)) -> AuthService:
    return resolve_auth_service(request, db)


def get_current_user(request: Request,
                     credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
                     db: Session = Depends(get_db)) -> AuthUser:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise AuthError(401, "UNAUTHENTICATED", "Se requiere una credencial Bearer válida")
    return resolve_auth_service(request, db).current_user(credentials.credentials)


def require_roles(*roles: str):
    def check(user: AuthUser = Depends(get_current_user)) -> AuthUser:
        if user.rol not in roles:
            raise AuthError(403, "FORBIDDEN", "No tiene permiso para esta operación")
        return user
    return check
