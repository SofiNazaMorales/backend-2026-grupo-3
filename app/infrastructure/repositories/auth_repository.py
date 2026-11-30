
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import delete, select, update
from datetime import datetime, timezone
from app.infrastructure.models.recovery_token_model import RecoveryTokenModel
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain.login_policy import LoginAttemptState
from app.infrastructure.models.login_attempt_model import LoginAttemptModel
from app.infrastructure.models.usuario_model import UsuarioModel
from app.services.auth_contracts import (
    AuthUser,
    DuplicateIdentity,
)


class AuthRepositorySQLAlchemy:
    def __init__(self, session: Session):
        self.session = session
    def _insert_for_dialect(self, model):
        dialect = self.session.get_bind().dialect.name

        if dialect == "postgresql":
            return pg_insert(model)

        if dialect == "sqlite":
            return sqlite_insert(model)

        raise NotImplementedError(
            f"Motor de base de datos no soportado: {dialect}"
        )

    @contextmanager
    def transaction(self):
        """Controla una transacciÃƒÂ³n completa del caso de uso."""
        with self.session.begin():
            yield

    @staticmethod
    def _to_domain(model: UsuarioModel) -> AuthUser:
        return AuthUser(
            id_usuario=str(model.id_usuario),
            nombre=model.nombre,
            email=model.email,
            rol=model.rol,
            activo=model.activo,
            token_version=model.token_version,
            password_hash=model.password_hash,
        )

    def find_by_email(self, email: str) -> AuthUser | None:
        model = self.session.scalar(
            select(UsuarioModel).where(UsuarioModel.email == email)
        )
        return self._to_domain(model) if model else None

    def find_by_id(
        self,
        user_id: str,
        *,
        for_update: bool = False,
    ) -> AuthUser | None:
        try:
            identifier = UUID(user_id)
        except (ValueError, TypeError, AttributeError):
            return None

        query = select(UsuarioModel).where(
            UsuarioModel.id_usuario == identifier
        )

        if for_update:
            query = query.with_for_update()

        model = self.session.scalar(query)
        return self._to_domain(model) if model else None

    def create_user(
        self,
        nombre: str,
        email: str,
        password_hash: str,
    ) -> AuthUser:
        model = UsuarioModel(
            nombre=nombre,
            email=email,
            password_hash=password_hash,
            rol="estudiante",
        )

        try:
            # El savepoint permite traducir una colisiÃƒÂ³n de unicidad
            # sin invalidar la transacciÃƒÂ³n exterior.
            with self.session.begin_nested():
                self.session.add(model)
                self.session.flush()

        except IntegrityError as exc:
            raise DuplicateIdentity() from exc

        return self._to_domain(model)

    def get_login_state(
        self,
        email: str,
        *,
        for_update: bool = False,
    ) -> LoginAttemptState:
        # Crear una fila inicial si no existe. En PostgreSQL, el
        # INSERT ... ON CONFLICT permite serializar los primeros
        # intentos concurrentes para un mismo correo.
        statement = (
            self._insert_for_dialect(LoginAttemptModel)
            .values(email=email, failures=0)
            .on_conflict_do_nothing(
                index_elements=[LoginAttemptModel.email]
            )
        )
        self.session.execute(statement)

        query = select(LoginAttemptModel).where(
            LoginAttemptModel.email == email
        )

        if for_update:
            query = query.with_for_update()

        model = self.session.scalar(query)

        if model is None:
            return LoginAttemptState()

        def utc(value):
            return value.replace(tzinfo=timezone.utc) if value is not None and value.tzinfo is None else value

        return LoginAttemptState(
            failures=model.failures,
            first_failure_at=utc(model.first_failure_at),
            blocked_until=utc(model.blocked_until),
        )

    def save_login_state(
        self,
        email: str,
        state: LoginAttemptState,
    ) -> None:
        if (
            state.failures == 0
            and state.first_failure_at is None
            and state.blocked_until is None
        ):
            self.session.execute(
                delete(LoginAttemptModel).where(
                    LoginAttemptModel.email == email
                )
            )
            return

        statement = (
            self._insert_for_dialect(LoginAttemptModel)
            .values(
                email=email,
                failures=state.failures,
                first_failure_at=state.first_failure_at,
                blocked_until=state.blocked_until,
            )
            .on_conflict_do_update(
                index_elements=[LoginAttemptModel.email],
                set_={
                    "failures": state.failures,
                    "first_failure_at": state.first_failure_at,
                    "blocked_until": state.blocked_until,
                },
            )
        )
        self.session.execute(statement)

    def replace_password_and_invalidate(
        self,
        user_id: str,
        password_hash: str,
    ) -> None:
        try:
            identifier = UUID(user_id)
        except (ValueError, TypeError, AttributeError):
            return

        model = self.session.scalar(
            select(UsuarioModel)
            .where(UsuarioModel.id_usuario == identifier)
            .with_for_update()
        )

        if model is None:
            return

        model.password_hash = password_hash
        model.token_version += 1
        self.session.execute(
            update(RecoveryTokenModel)
            .where(RecoveryTokenModel.id_usuario == identifier, RecoveryTokenModel.usado_en.is_(None))
            .values(usado_en=datetime.now(timezone.utc))
        )
        model.intentos_fallidos = 0
        model.bloqueado_hasta = None

        self.session.execute(
            delete(LoginAttemptModel).where(
                LoginAttemptModel.email == model.email
            )
        )

        self.session.flush()
