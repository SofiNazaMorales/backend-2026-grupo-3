"""Cookies y CSRF de la presentación. Sin hashing ni firma de JWT."""
from dataclasses import dataclass
import os
import secrets

from fastapi import Request, Response

from app.domain.auth_errors import AuthError
from app.services.auth_contracts import SessionTokens

REFRESH_COOKIE = "refresh_token"
CSRF_COOKIE = "auth_csrf"
COOKIE_PATH = "/auth"


@dataclass(frozen=True)
class CookieSettings:
    secure: bool = True
    samesite: str = "strict"
    allowed_origins: tuple[str, ...] = ()

    @classmethod
    def from_env(cls):
        value = os.getenv("AUTH_COOKIE_SECURE", "true").lower()
        if value not in {"true", "false"}:
            raise ValueError("AUTH_COOKIE_SECURE debe ser true o false")
        origins = tuple(v.strip().rstrip("/") for v in os.getenv("AUTH_ALLOWED_ORIGINS", "").split(",") if v.strip())
        # No habilitar dominios con credenciales por comodín.
        if "*" in origins:
            raise ValueError("Los orígenes de autenticación deben ser explícitos")
        return cls(secure=value == "true", allowed_origins=origins)


def verify_origin(request: Request, settings: CookieSettings) -> None:
    origin = request.headers.get("origin")
    if origin is not None:
        expected = str(request.base_url).rstrip("/")
        if origin.rstrip("/") not in (expected, *settings.allowed_origins):
            raise AuthError(403, "CSRF_REJECTED", "Origen no permitido")


def read_refresh(request: Request, settings: CookieSettings) -> str:
    verify_origin(request, settings)
    token = request.cookies.get(REFRESH_COOKIE)
    if not token or len(token) > 4096:
        raise AuthError(401, "UNAUTHENTICATED", "Se requiere una sesión válida")
    cookie, header = request.cookies.get(CSRF_COOKIE), request.headers.get("X-CSRF-Token")
    if not cookie or not header or len(cookie) > 256 or len(header) > 256 or not secrets.compare_digest(cookie.encode("utf-8"), header.encode("utf-8")):
        raise AuthError(403, "CSRF_REJECTED", "Verificación CSRF requerida")
    return token


def write_session(response: Response, tokens: SessionTokens, settings: CookieSettings) -> None:
    csrf = secrets.token_urlsafe(32)
    response.set_cookie(REFRESH_COOKIE, tokens.refresh_token, max_age=tokens.refresh_expires_in,
                        path=COOKIE_PATH, httponly=True, secure=settings.secure,
                        samesite=settings.samesite)
    response.set_cookie(CSRF_COOKIE, csrf, max_age=tokens.refresh_expires_in,
                        path="/", httponly=False, secure=settings.secure,
                        samesite=settings.samesite)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"


def clear_session(response: Response, settings: CookieSettings) -> None:
    for name in (REFRESH_COOKIE, CSRF_COOKIE):
        response.delete_cookie(name, path=COOKIE_PATH if name == REFRESH_COOKIE else "/", secure=settings.secure,
                               httponly=name == REFRESH_COOKIE, samesite=settings.samesite)
    response.headers["Cache-Control"] = "no-store"
