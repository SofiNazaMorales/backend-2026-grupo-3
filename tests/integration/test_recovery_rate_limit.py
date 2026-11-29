
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from app.infrastructure.security import token_gateway as token_gateway_module
from app.infrastructure.database import Base
from app.infrastructure.models import (
    RecoveryRequestModel,
    RecoveryTokenModel,
    UsuarioModel,
)
from app.infrastructure.security.token_gateway import TokenGatewaySQLAlchemy
from app.services.auth_contracts import AuthUser


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(engine)

    with Session(engine) as session:
        yield session

    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def gateway(db, monkeypatch):
    gateway = TokenGatewaySQLAlchemy(db)

    current_time = datetime(2026, 11, 29, 12, 0, tzinfo=timezone.utc)
    monkeypatch.setattr(gateway, "_now", lambda: current_time)

    return gateway


def test_permite_tres_solicitudes_y_rechaza_la_cuarta(gateway):
    now = gateway._now()

    for _ in range(3):
        assert gateway._allow_recovery_request("demo@example.com", now)

    assert not gateway._allow_recovery_request("demo@example.com", now)


def test_rechaza_solicitudes_mientras_el_bloqueo_sigue_vigente(gateway):
    now = gateway._now()

    for _ in range(3):
        gateway._allow_recovery_request("demo@example.com", now)

    assert not gateway._allow_recovery_request("demo@example.com", now)

    assert not gateway._allow_recovery_request(
        "demo@example.com",
        now + timedelta(minutes=10),
    )


def test_reinicia_contador_despues_de_quince_minutos(gateway):
    now = gateway._now()

    for _ in range(3):
        assert gateway._allow_recovery_request("demo@example.com", now)

    assert not gateway._allow_recovery_request("demo@example.com", now)

    later = now + timedelta(minutes=15)

    assert gateway._allow_recovery_request("demo@example.com", later)


def test_correos_diferentes_tienen_limites_independientes(gateway):
    now = gateway._now()

    for _ in range(3):
        assert gateway._allow_recovery_request("demo@example.com", now)

    assert not gateway._allow_recovery_request("demo@example.com", now)

    assert gateway._allow_recovery_request("otro@example.com", now)
def test_request_recovery_aplica_limite_a_correo_inexistente(
    gateway,
    db,
):
    identifier = "inexistente@example.com"

    for _ in range(3):
        with db.begin():
            gateway.request_recovery(
                None,
                identifier=identifier,
            )

    with db.begin():
        gateway.request_recovery(
            None,
            identifier=identifier,
        )

    record = db.get(RecoveryRequestModel, identifier)

    assert record is not None
    assert record.requests == 3
    assert record.blocked_until is not None

    # Un correo inexistente consume solicitudes,
    # pero nunca genera tokens de recuperación.
    assert db.query(RecoveryTokenModel).count() == 0


def test_request_recovery_normaliza_el_correo(
    gateway,
    db,
):
    identifier = "demo@example.com"

    with db.begin():
        gateway.request_recovery(
            None,
            identifier="  DEMO@EXAMPLE.COM  ",
        )

    record = db.get(RecoveryRequestModel, identifier)

    assert record is not None
    assert record.requests == 1