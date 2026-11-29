import os
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4
from app.infrastructure.models.recovery_token_model import RecoveryTokenModel
from sqlalchemy.orm import Session
from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from app.services.auth_contracts import RecoveryTokenIssue
from app.infrastructure.models.recovery_request_model import (
    RecoveryRequestModel,
)
from app.infrastructure.models.usuario_model import UsuarioModel
from app.services.auth_contracts import RefreshOutcome
from app.infrastructure.models.refresh_token_model import RefreshTokenModel
from app.infrastructure.security.jwt import (
    crear_access_token,
    crear_token_recuperacion,
    validar_token,
    TokenInvalidoError,
    TokenExpiradoError,
    TipoTokenIncorrectoError,
)
from app.infrastructure.security.refresh_tokens import (
    generar_refresh_token,
    hash_refresh_token,
)
from app.services.auth_contracts import (
    AuthUser,
    SessionTokens,
    AccessIdentity,
    TokenRejected,
)

class TokenGatewaySQLAlchemy:
    """Implementación inicial del gateway de tokens."""

    def __init__(self, session: Session):
        self.session = session

    @staticmethod
    def _now() -> datetime:
        return datetime.now(timezone.utc)
    def _insert_for_dialect(self, model):
        dialect = self.session.get_bind().dialect.name

        if dialect == "postgresql":
            return pg_insert(model)

        if dialect == "sqlite":
            return sqlite_insert(model)

        raise NotImplementedError(
            f"Motor de base de datos no soportado: {dialect}"
        )
    def _allow_recovery_request(
        self,
        identifier: str,
        now: datetime,
    ) -> bool:
        window = timedelta(minutes=15)
        max_requests = 3

        # Crear el registro si todavía no existe.
        statement = (
            self._insert_for_dialect(RecoveryRequestModel)
            .values(
                email=identifier,
                requests=0,
                window_started_at=now,
            )
            .on_conflict_do_nothing(
                index_elements=[RecoveryRequestModel.email]
            )
        )
        self.session.execute(statement)

        # Bloquear la fila para evitar solicitudes simultáneas
        # que sobrepasen el límite en PostgreSQL.
        record = self.session.scalar(
            select(RecoveryRequestModel)
            .where(RecoveryRequestModel.email == identifier)
            .with_for_update()
        )

        if record is None:
            return False

        window_started = record.window_started_at
        blocked_until = record.blocked_until

        # SQLite puede devolver fechas sin información de zona horaria.
        if window_started.tzinfo is None:
            window_started = window_started.replace(tzinfo=timezone.utc)

        if blocked_until is not None and blocked_until.tzinfo is None:
            blocked_until = blocked_until.replace(tzinfo=timezone.utc)

        # Si el bloqueo sigue vigente, rechazar la solicitud.
        if blocked_until is not None and blocked_until > now:
            return False

        # Si terminó la ventana, reiniciar el contador.
        if now >= window_started + window:
            record.requests = 0
            record.window_started_at = now
            record.blocked_until = None

        # La cuarta solicitud queda bloqueada.
        if record.requests >= max_requests:
            record.blocked_until = record.window_started_at + window
            return False

        record.requests += 1
        self.session.flush()

        return True
    @staticmethod
    def _refresh_duration() -> timedelta:
        try:
            days = int(os.getenv("REFRESH_TOKEN_DIAS", "7"))
        except ValueError as exc:
            raise RuntimeError(
                "REFRESH_TOKEN_DIAS debe ser un entero."
            ) from exc

        if days <= 0:
            raise ValueError("REFRESH_TOKEN_DIAS debe ser positivo.")

        return timedelta(days=days)
    def _create_refresh_record(
        self,
        user_id: UUID,
        family_id: UUID,
        now: datetime,
    ) -> tuple[str, RefreshTokenModel]:

        duration = self._refresh_duration()
        raw_token = generar_refresh_token()

        model = RefreshTokenModel(
            id_usuario=user_id,
            id_familia=family_id,
            token_hash=hash_refresh_token(raw_token),
            creado_en=now,
            expira_en=now + duration,
        )

        self.session.add(model)
        self.session.flush()

        return raw_token, model
    def issue_session(self, user: AuthUser) -> SessionTokens:
        now = self._now()
        duration = self._refresh_duration()
        family_id = uuid4()

        refresh_token, _ = self._create_refresh_record(
            user_id=UUID(user.id_usuario),
            family_id=family_id,
            now=now,
        )

        access_token = crear_access_token(
            sub=user.id_usuario,
            rol=user.rol,
            token_version=user.token_version,
        )

        return SessionTokens(
            id_usuario=user.id_usuario,
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=int(
                timedelta(
                    minutes=int(os.getenv("ACCESS_TOKEN_MINUTOS", "15"))
                ).total_seconds()
            ),
            refresh_expires_in=int(duration.total_seconds()),
        )
    def validate_access(self, token: str) -> AccessIdentity:
        try:
            payload = validar_token(token, "access")

            return AccessIdentity(
                id_usuario=payload["sub"],
                token_version=payload["token_version"],
            )

        except (
            TokenInvalidoError,
            TokenExpiradoError,
            TipoTokenIncorrectoError,
        ) as exc:
            raise TokenRejected() from exc
    def rotate_refresh(self, token: str) -> RefreshOutcome:
        if not isinstance(token, str) or not token:
            raise TokenRejected()

        token_hash = hash_refresh_token(token)

        current = self.session.scalar(
            select(RefreshTokenModel)
            .where(RefreshTokenModel.token_hash == token_hash)
            .with_for_update()
        )

        if current is None:
            raise TokenRejected()

        now = self._now()

        # Un token usado indica posible reutilización.
        if current.usado_en is not None:
            self.session.execute(
                update(RefreshTokenModel)
                .where(
                    RefreshTokenModel.id_familia == current.id_familia,
                    RefreshTokenModel.revocado_en.is_(None),
                )
                .values(revocado_en=now)
            )
            return RefreshOutcome(reused=True)

        if current.revocado_en is not None:
            raise TokenRejected()

        expiration = current.expira_en

        if expiration.tzinfo is None:
            expiration = expiration.replace(tzinfo=timezone.utc)

        if expiration <= now:
            raise TokenRejected()

        # Comprobar que el usuario todavía exista y esté activo.
        user = self.session.scalar(
            select(UsuarioModel)
            .where(UsuarioModel.id_usuario == current.id_usuario)
        )

        if user is None or not user.activo:
            self.revoke_all_sessions(str(current.id_usuario))
            return RefreshOutcome(inactive=True)

        current.usado_en = now

        new_token, replacement = self._create_refresh_record(
            user_id=current.id_usuario,
            family_id=current.id_familia,
            now=now,
        )

        current.reemplazado_por_id = replacement.id_refresh_token

        access_token = crear_access_token(
            sub=str(user.id_usuario),
            rol=user.rol,
            token_version=user.token_version,
        )

        duration = self._refresh_duration()

        return RefreshOutcome(
            tokens=SessionTokens(
                id_usuario=str(user.id_usuario),
                access_token=access_token,
                refresh_token=new_token,
                expires_in=int(
                    timedelta(
                        minutes=int(os.getenv("ACCESS_TOKEN_MINUTOS", "15"))
                    ).total_seconds()
                ),
                refresh_expires_in=int(duration.total_seconds()),
            )
        )
    def revoke_refresh_family(self, token: str) -> None:
        if not isinstance(token, str) or not token:
            raise TokenRejected()

        token_hash = hash_refresh_token(token)

        current = self.session.scalar(
            select(RefreshTokenModel)
            .where(RefreshTokenModel.token_hash == token_hash)
            .with_for_update()
        )

        if current is None:
            raise TokenRejected()

        now = self._now()

        self.session.execute(
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.id_familia == current.id_familia,
                RefreshTokenModel.revocado_en.is_(None),
            )
            .values(revocado_en=now)
        )
    def revoke_all_sessions(self, user_id: str) -> None:
        try:
            user_uuid = UUID(user_id)
        except (ValueError, TypeError) as exc:
            raise TokenRejected() from exc

        now = self._now()

        self.session.execute(
            update(RefreshTokenModel)
            .where(
                RefreshTokenModel.id_usuario == user_uuid,
                RefreshTokenModel.revocado_en.is_(None),
            )
            .values(revocado_en=now)
        )
    def request_recovery(
        self,
        user: AuthUser | None,
        *,
        identifier: str,
    ) -> RecoveryTokenIssue | None:
        # Normalizar el correo para evitar límites separados
        # por diferencias entre mayúsculas y minúsculas.
        normalized_identifier = identifier.strip().casefold()

        if not normalized_identifier:
            return

        now = self._now()

        # Aplicar el límite incluso si el correo no está registrado.
        allowed = self._allow_recovery_request(
            normalized_identifier,
            now,
        )

        if not allowed:
            return

        # No generar tokens para usuarios inexistentes o inactivos.
        if user is None or not user.activo:
            return

        duration = timedelta(
            minutes=int(os.getenv("RECOVERY_TOKEN_MINUTOS", "15"))
        )

        recovery_token = crear_token_recuperacion(user.id_usuario)

        recovery_record = RecoveryTokenModel(
            id_usuario=UUID(user.id_usuario),
            token_hash=hash_refresh_token(recovery_token),
            creado_en=now,
            expira_en=now + duration,
        )

        self.session.add(recovery_record)
        self.session.flush()
        return RecoveryTokenIssue(
            recipient=user.email,
            raw_token=recovery_token,
        )
    def invalidate_recovery(self, token: str) -> None:
        if not isinstance(token, str) or not token:
            return

        token_hash = hash_refresh_token(token)

        recovery_record = self.session.scalar(
            select(RecoveryTokenModel)
            .where(RecoveryTokenModel.token_hash == token_hash)
            .with_for_update()
        )

        if recovery_record is None:
            return

        if recovery_record.usado_en is None:
            recovery_record.usado_en = self._now()
            self.session.flush()
    def consume_recovery(self, token: str) -> str:
        try:
            payload = validar_token(token, "password_reset")
        except (
            TokenInvalidoError,
            TokenExpiradoError,
            TipoTokenIncorrectoError,
        ) as exc:
            raise TokenRejected() from exc

        token_hash = hash_refresh_token(token)

        recovery_record = self.session.scalar(
            select(RecoveryTokenModel)
            .where(RecoveryTokenModel.token_hash == token_hash)
            .with_for_update()
        )

        if recovery_record is None:
            raise TokenRejected()

        now = self._now()
        expiration = recovery_record.expira_en

        if expiration.tzinfo is None:
            expiration = expiration.replace(tzinfo=timezone.utc)

        if recovery_record.usado_en is not None:
            raise TokenRejected()

        if recovery_record.expira_en is None or expiration <= now:
            raise TokenRejected()

        if str(recovery_record.id_usuario) != payload["sub"]:
            raise TokenRejected()

        recovery_record.usado_en = now
        self.session.flush()

        return str(recovery_record.id_usuario)