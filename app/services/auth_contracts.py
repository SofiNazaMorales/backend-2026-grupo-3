"""Puertos de integración. No son modelos ORM ni implementaciones de JWT.

Los adaptadores de Sofía/Alexis deben compartir sesión y transacción por petición.
"""
from contextlib import AbstractContextManager
from dataclasses import dataclass, field
from typing import Protocol

from app.domain.login_policy import LoginAttemptState


@dataclass(frozen=True)
class AuthUser:
    id_usuario: str
    email: str
    rol: str
    activo: bool = True
    token_version: int = 0
    password_hash: str = field(default="", repr=False)


@dataclass(frozen=True)
class AccessIdentity:
    id_usuario: str
    token_version: int


@dataclass(frozen=True)
class SessionTokens:
    id_usuario: str
    access_token: str = field(repr=False)
    refresh_token: str = field(repr=False)
    expires_in: int
    refresh_expires_in: int


@dataclass(frozen=True)
class RefreshOutcome:
    tokens: SessionTokens | None = None
    reused: bool = False


class TokenRejected(Exception):
    """El adaptador traduce token inválido/vencido/manipulado a este error."""


class DuplicateIdentity(Exception):
    """El repositorio traduce una carrera de unicidad del identificador."""


class AuthRepository(Protocol):
    def transaction(self) -> AbstractContextManager: ...
    def find_by_email(self, email: str) -> AuthUser | None: ...
    def find_by_id(self, user_id: str, *, for_update: bool = False) -> AuthUser | None: ...
    def create_user(self, email: str, password_hash: str) -> AuthUser: ...
    def get_login_state(self, email: str, *, for_update: bool = False) -> LoginAttemptState: ...
    def save_login_state(self, email: str, state: LoginAttemptState) -> None: ...
    def replace_password_and_invalidate(self, user_id: str, password_hash: str) -> None: ...


class TokenGateway(Protocol):
    def issue_session(self, user: AuthUser) -> SessionTokens: ...
    def validate_access(self, token: str) -> AccessIdentity: ...
    def rotate_refresh(self, token: str) -> RefreshOutcome: ...
    def revoke_refresh_family(self, token: str) -> None: ...
    def revoke_all_sessions(self, user_id: str) -> None: ...
    def request_recovery(self, user: AuthUser | None, *, identifier: str) -> None: ...
    def consume_recovery(self, token: str) -> str: ...


class PasswordGateway(Protocol):
    def hash_password(self, password: str) -> str: ...
    def verify_password(self, password: str, password_hash: str | None) -> bool: ...
