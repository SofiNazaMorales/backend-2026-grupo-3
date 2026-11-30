"""Dobles exclusivamente unitarios. No prueban ORM, firma JWT ni migraciones."""
from contextlib import contextmanager
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone

from app.domain.login_policy import LoginAttemptState
from app.domain.password_policy import validate_password
from app.services.auth_contracts import (
    AccessIdentity, AuthUser, DuplicateIdentity, RefreshOutcome, SessionTokens,
    TokenRejected,
)
from app.services.auth_service import AuthService


class PasswordDouble:
    def hash_password(self, value):
        return "test-hash:" + validate_password(value)

    def verify_password(self, value, hashed):
        return hashed == "test-hash:" + value


class RepositoryDouble:
    def __init__(self):
        self.users = {}
        self.attempts = {}
        self.revoked = set()
        self.recovery_used = False
        self.refresh_used = False
        self.commits = self.rollbacks = 0
        self.duplicate_race = False

    @contextmanager
    def transaction(self):
        before = deepcopy((self.users, self.attempts, self.revoked, self.recovery_used, self.refresh_used))
        try:
            yield
        except Exception:
            (self.users, self.attempts, self.revoked, self.recovery_used, self.refresh_used) = before
            self.rollbacks += 1
            raise
        else:
            self.commits += 1

    def find_by_email(self, email):
        return next((u for u in self.users.values() if u.email == email), None)

    def find_by_id(self, user_id, *, for_update=False):
        return self.users.get(user_id)

    def create_user(self, nombre, email, password_hash):
        if self.duplicate_race:
            raise DuplicateIdentity()

        user = AuthUser(
            id_usuario=str(len(self.users) + 1),
            email=email,
            rol="estudiante",
            nombre=nombre,
            password_hash=password_hash
        )

        self.users[user.id_usuario] = user
        return user

    def get_login_state(self, email, *, for_update=False):
        return self.attempts.get(email, LoginAttemptState())

    def save_login_state(self, email, state):
        self.attempts[email] = state

    def replace_password_and_invalidate(self, user_id, password_hash):
        current = self.users[user_id]
        self.users[user_id] = replace(current, password_hash=password_hash, token_version=current.token_version+1)


class TokenDouble:
    def __init__(self, repo):
        self.repo = repo
        self.requested = []
        self.fail_revoke = False

    def issue_session(self, user):
        return SessionTokens(user.id_usuario, f"access-{user.id_usuario}-{user.token_version}", "refresh-test", 300, 3600)

    def validate_access(self, token):
        try:
            kind, user, version = token.split("-")
            if kind != "access":
                raise ValueError()
            return AccessIdentity(user, int(version))
        except ValueError as exc:
            raise TokenRejected() from exc

    def rotate_refresh(self, token):
        if token != "refresh-test":
            raise TokenRejected()
        if self.repo.refresh_used or "family" in self.repo.revoked:
            self.repo.revoked.add("family")
            return RefreshOutcome(reused=True)
        self.repo.refresh_used = True
        return RefreshOutcome(tokens=self.issue_session(self.repo.users["1"]))

    def revoke_refresh_family(self, token):
        if token != "refresh-test":
            raise TokenRejected()
        self.repo.revoked.add("family")

    def revoke_all_sessions(self, user_id):
        if self.fail_revoke:
            raise RuntimeError("Fallo unitario de persistencia")
        self.repo.revoked.add(user_id)

    def request_recovery(self, user, *, identifier):
        self.requested.append(user.id_usuario if user else None)

    def consume_recovery(self, token):
        if token != "recovery-test" or self.repo.recovery_used:
            raise TokenRejected()
        self.repo.recovery_used = True
        return "1"


def build_service():
    repo = RepositoryDouble()
    gateway = TokenDouble(repo)
    now = datetime(2026, 11, 28, tzinfo=timezone.utc)
    service = AuthService(repo, gateway, PasswordDouble(), clock=lambda: now)
    return service, repo, gateway
