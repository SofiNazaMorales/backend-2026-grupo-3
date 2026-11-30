"""Casos de uso de Macarena, independientes del transporte y los modelos ORM."""
from collections.abc import Callable
from datetime import datetime, timezone
import logging
import os
from urllib.parse import urlencode

from app.services.auth_contracts import EmailGateway
from app.domain.auth_errors import AuthError
from app.domain.login_policy import LoginPolicy
from app.domain.password_policy import validate_password
from app.services.auth_contracts import (
    AuthRepository, AuthUser, DuplicateIdentity, PasswordGateway, SessionTokens, TokenGateway,
    TokenRejected,
)


def unauthorized() -> AuthError:
    return AuthError(401, "INVALID_CREDENTIALS", "Credenciales invÃ¡lidas o acceso no permitido")

logger = logging.getLogger(__name__)
class AuthService:
    def __init__(
        self,
        repository: AuthRepository,
        tokens: TokenGateway,
        passwords: PasswordGateway,
        policy: LoginPolicy | None = None,
        clock: Callable[[], datetime] | None = None,
        email_gateway: EmailGateway | None = None,
        recovery_frontend_url: str | None = None,
    ):
        self.repository = repository
        self.tokens = tokens
        self.passwords = passwords
        self.policy = policy or LoginPolicy()
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.email_gateway = email_gateway
        self.recovery_frontend_url = (
            recovery_frontend_url
            or os.getenv("RECOVERY_FRONTEND_URL", "")
        ).strip()

    def register(self, nombre: str, email: str, password: str) -> AuthUser:
        nombre = nombre.strip()
        email = email.strip().casefold()
        password_hash = self.passwords.hash_password(password)

        try:
            with self.repository.transaction():
                if self.repository.find_by_email(email) is not None:
                    raise DuplicateIdentity()

                # El rol lo decide el servidor/repositorio, nunca el cliente.
                return self.repository.create_user(
                    nombre,
                    email,
                    password_hash
                )

        except DuplicateIdentity as exc:
            raise AuthError(
                409,
                "IDENTITY_CONFLICT",
                "No se puede registrar ese identificador"
            ) from exc

    def login(self, email: str, password: str) -> SessionTokens:
        email = email.strip().casefold()
        result = None
        with self.repository.transaction():
            state = self.repository.get_login_state(email, for_update=True)
            now = self.clock()
            if not self.policy.is_blocked(state, now):
                user = self.repository.find_by_email(email)
                valid = self.passwords.verify_password(password, user.password_hash if user else None)
                if valid and user is not None and user.activo:
                    self.repository.save_login_state(email, self.policy.record_success())
                    result = self.tokens.issue_session(user)
                else:
                    self.repository.save_login_state(email, self.policy.record_failure(state, now))
        # Fuera de la transacciÃ³n: el rechazo no debe deshacer el contador de fallos.
        if result is None:
            raise unauthorized()
        return result

    def current_user(self, access_token: str) -> AuthUser:
        try:
            identity = self.tokens.validate_access(access_token)
        except TokenRejected as exc:
            raise unauthorized() from exc
        with self.repository.transaction():
            user = self.repository.find_by_id(identity.id_usuario)
            if user is None or not user.activo or user.token_version != identity.token_version:
                raise unauthorized()
            return user

    def refresh(self, refresh_token: str) -> SessionTokens:
        result = None
        try:
            with self.repository.transaction():
                outcome = self.tokens.rotate_refresh(refresh_token)
                # El gateway marca usada/reemplazada la fila. Si hubo reutilizaciÃ³n,
                # revoca la familia y devuelve reused=True SIN lanzar aÃºn un error.
                if not outcome.reused and outcome.tokens is not None:
                    user = self.repository.find_by_id(outcome.tokens.id_usuario)
                    if user is not None and user.activo:
                        result = outcome.tokens
                    else:
                        self.tokens.revoke_all_sessions(outcome.tokens.id_usuario)
        except TokenRejected as exc:
            raise unauthorized() from exc
        # TambiÃ©n confirmar la revocaciÃ³n al detectar reutilizaciÃ³n.
        if result is None:
            raise unauthorized()
        return result

    def logout(self, refresh_token: str) -> None:
        try:
            with self.repository.transaction():
                self.tokens.revoke_refresh_family(refresh_token)
        except TokenRejected as exc:
            raise unauthorized() from exc

    def request_recovery(self, email: str) -> None:
        normalized_email = email.strip().casefold()

        # Generar y registrar el token dentro de la transacciÃ³n.
        with self.repository.transaction():
            user = self.repository.find_by_email(normalized_email)

            recovery_issue = self.tokens.request_recovery(
                user if user and user.activo else None,
                identifier=normalized_email,
            )

        # La transacciÃ³n ya fue confirmada. Ahora podemos enviar el correo.
        if recovery_issue is None:
            return

        # Evitar intentar enviar si falta la configuraciÃ³n.
        if self.email_gateway is None or not self.recovery_frontend_url:
            logger.error(
                "No se pudo enviar el correo de recuperaciÃ³n: "
                "servicio de correo o URL no configurados."
            )
            self._invalidate_recovery_token(recovery_issue.raw_token)
            return

        # Construir el enlace sin exponer el token en registros.
        separator = "&" if "?" in self.recovery_frontend_url else "?"
        recovery_url = (
            f"{self.recovery_frontend_url}"
            f"{separator}{urlencode({'token': recovery_issue.raw_token})}"
        )

        try:
            self.email_gateway.send_recovery_email(
                recipient=recovery_issue.recipient,
                recovery_url=recovery_url,
            )
        except Exception:
            logger.error("FallÃ³ el envÃ­o del correo de recuperaciÃ³n.")
            self._invalidate_recovery_token(recovery_issue.raw_token)

    def _invalidate_recovery_token(self, token: str) -> None:
        try:
            with self.repository.transaction():
                self.tokens.invalidate_recovery(token)
        except Exception:
            logger.error(
                "No se pudo invalidar el permiso de recuperaciÃ³n."
            )
    def reset_password(self, recovery_token: str, password: str) -> None:
        validate_password(password)
        password_hash = self.passwords.hash_password(password)
        try:
            with self.repository.transaction():
                user_id = self.tokens.consume_recovery(recovery_token)
                user = self.repository.find_by_id(user_id, for_update=True)
                if user is None or not user.activo:
                    raise TokenRejected()
                # Un permiso vÃ¡lido solo permite definir una clave nueva.
                if self.passwords.verify_password(password, user.password_hash):
                    raise AuthError(400, "PASSWORD_UNCHANGED", "La contraseÃ±a nueva debe ser diferente")
                self.repository.replace_password_and_invalidate(user_id, password_hash)
                self.repository.save_login_state(user.email, self.policy.record_success())
                self.tokens.revoke_all_sessions(user_id)
                # Consumo, hash, versiÃ³n y revocaciÃ³n se confirman juntos.
        except TokenRejected as exc:
            raise AuthError(400, "INVALID_RECOVERY", "El permiso de recuperaciÃ³n no es vÃ¡lido") from exc
