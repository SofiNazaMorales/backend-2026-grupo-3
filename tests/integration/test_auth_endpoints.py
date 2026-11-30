"""HTTP real con repositorio/tokens reales y esquema creado por Alembic.
Solo se sustituye la entrega de correo; nunca la persistencia ni los tokens.
"""
import os
from uuid import uuid4
from urllib.parse import urlsplit, parse_qs

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session

from app.infrastructure.database import get_db
from app.infrastructure.auth_factory import crear_auth_service
from app.infrastructure.models.usuario_model import UsuarioModel
from app.infrastructure.models.refresh_token_model import RefreshTokenModel
from app.main import app
from app.services.auth_service import AuthService

PASSWORD = "ClaveSeguraOriginal2026!"
NEW_PASSWORD = "ClaveSeguraNueva2026!"
EMAIL = "maca.integracion@example.com"


@pytest.fixture
def auth_http(tmp_path, monkeypatch, request):
    import app.infrastructure.database as database
    test_url = os.getenv("AUTH_TEST_DATABASE_URL")
    admin_engine = None
    schema = None
    if test_url:
        url = make_url(test_url)
        if url.get_backend_name() != "postgresql" or url.database != "backend_test":
            raise ValueError("AUTH_TEST_DATABASE_URL debe apuntar a PostgreSQL/backend_test")
        admin_engine = create_engine(url)
        schema = "auth_test_" + uuid4().hex
        with admin_engine.begin() as connection:
            connection.execute(text(f'CREATE SCHEMA "{schema}"'))
        engine = create_engine(url, connect_args={"options": f"-csearch_path={schema}"})
    else:
        engine = create_engine("sqlite:///" + (tmp_path / "auth.db").as_posix(),
                               connect_args={"check_same_thread": False})
    def cleanup_database():
        engine.dispose()
        if admin_engine is not None:
            # Solo se borra el esquema aleatorio creado por ESTA prueba.
            assert schema.startswith("auth_test_") and len(schema) == 42
            with admin_engine.begin() as connection:
                connection.execute(text(f'DROP SCHEMA "{schema}" CASCADE'))
            admin_engine.dispose()

    request.addfinalizer(cleanup_database)
    monkeypatch.setattr(database, "engine", engine)
    monkeypatch.setenv("JWT_SECRET", "clave_exclusiva_de_tests_integracion_123456789")
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "true")
    monkeypatch.setenv("AUTH_ALLOWED_ORIGINS", "")
    command.upgrade(Config("alembic.ini"), "head")
    messages = []

    class Mailbox:
        def send_recovery_email(self, *, recipient, recovery_url):
            messages.append((recipient, recovery_url))

    def factory(session):
        service = crear_auth_service(session)
        service.email_gateway = Mailbox()
        service.recovery_frontend_url = "https://frontend.example/restablecer"
        return service

    def db_dependency():
        with Session(engine) as session:
            yield session

    previous_factory = app.state.auth_service_factory
    previous_override = app.dependency_overrides.get(get_db)
    app.state.auth_service_factory = factory
    app.dependency_overrides[get_db] = db_dependency
    try:
        with TestClient(app, base_url="https://testserver") as client:
            yield client, engine, messages
    finally:
        app.state.auth_service_factory = previous_factory
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override



def register(client, **extra):
    return client.post("/auth/registro", json={
        "nombre": "Macarena Prueba", "email": EMAIL, "password": PASSWORD, **extra})


def login(client, password=PASSWORD):
    return client.post("/auth/login", json={"email": EMAIL, "password": password})


def csrf(client):
    return {"X-CSRF-Token": client.cookies.get("auth_csrf", "")}


def test_registro_persistencia_validaciones_y_duplicado(auth_http):
    client, engine, _ = auth_http
    assert register(client, password="corta").status_code == 422
    assert register(client, rol="admin").status_code == 422
    response = register(client)
    assert response.status_code == 201
    assert "password_hash" not in response.text
    assert register(client).status_code == 409
    with Session(engine) as session:
        user = session.scalar(select(UsuarioModel).where(UsuarioModel.email == EMAIL))
        assert user.rol == "estudiante"
        assert user.password_hash.startswith("$argon2id$")
        assert user.password_hash != PASSWORD


def test_login_bloqueo_persistido_y_error_generico(auth_http):
    client, engine, _ = auth_http
    assert register(client).status_code == 201
    unknown = client.post("/auth/login", json={"email": "nadie@example.com", "password": PASSWORD})
    wrong = login(client, "incorrecta")
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()
    for _ in range(4):
        assert login(client, "incorrecta").status_code == 401
    assert login(client).status_code == 401
    from app.infrastructure.models.login_attempt_model import LoginAttemptModel
    with Session(engine) as session:
        attempt = session.scalar(select(LoginAttemptModel).where(LoginAttemptModel.email == EMAIL))
        assert attempt.failures == 5
        assert attempt.blocked_until is not None


def test_me_valida_token_y_usuario_inactivo(auth_http):
    client, engine, _ = auth_http
    assert client.get("/auth/me").status_code == 401
    register(client)
    response = login(client)
    assert response.status_code == 200
    token = response.json()["data"]["access_token"]
    headers = {"Authorization": "Bearer " + token}
    assert client.get("/auth/me", headers=headers).status_code == 200
    assert client.get("/auth/me", headers={"Authorization": "Bearer alterado"}).status_code == 401
    with Session(engine) as session:
        user = session.scalar(select(UsuarioModel).where(UsuarioModel.email == EMAIL))
        user.activo = False
        session.commit()
    assert client.get("/auth/me", headers=headers).status_code == 401


def test_refresh_rotacion_csrf_y_reutilizacion(auth_http):
    client, engine, _ = auth_http
    register(client)
    assert login(client).status_code == 200
    old_refresh = client.cookies.get("refresh_token")
    assert client.post("/auth/refresh").status_code == 403
    assert client.post("/auth/refresh", headers=csrf(client)).status_code == 200
    assert client.cookies.get("refresh_token") != old_refresh
    from app.infrastructure.security.refresh_tokens import hash_refresh_token
    # Reutilizar el token anterior manteniendo CSRF correcto.
    client.cookies.clear()
    client.cookies.set("refresh_token", old_refresh, domain="testserver.local", path="/auth")
    client.cookies.set("auth_csrf", "csrf-prueba", domain="testserver.local", path="/")
    assert client.post("/auth/refresh", headers={"X-CSRF-Token": "csrf-prueba"}).status_code == 401
    with Session(engine) as session:
        rows = session.scalars(select(RefreshTokenModel)).all()
        assert len(rows) == 2
        assert all(row.revocado_en is not None for row in rows)
        assert all(row.token_hash != old_refresh for row in rows)


def test_logout_revoca_y_rechaza_renovacion(auth_http):
    client, engine, _ = auth_http
    register(client)
    login(client)
    assert client.post("/auth/logout", headers=csrf(client)).status_code == 204
    assert not client.cookies.get("refresh_token")
    assert client.post("/auth/refresh").status_code in (401, 403)
    with Session(engine) as session:
        assert all(row.revocado_en is not None for row in session.scalars(select(RefreshTokenModel)))


def test_recuperacion_uso_unico_invalida_sesiones_y_otros_enlaces(auth_http):
    client, engine, messages = auth_http
    register(client)
    old_access = login(client).json()["data"]["access_token"]
    existing = client.post("/auth/recuperacion", json={"email": EMAIL})
    missing = client.post("/auth/recuperacion", json={"email": "nadie@example.com"})
    assert existing.status_code == missing.status_code == 200
    assert existing.json() == missing.json()
    assert len(messages) == 1
    token = parse_qs(urlsplit(messages[0][1]).query)["token"][0]
    assert token not in existing.text
    client.post("/auth/recuperacion", json={"email": EMAIL})
    second = parse_qs(urlsplit(messages[1][1]).query)["token"][0]
    assert client.post("/auth/restablecer", json={"token": "invalido", "nueva_password": NEW_PASSWORD}).status_code == 400
    assert client.post("/auth/restablecer", json={"token": token, "nueva_password": "corta"}).status_code == 422
    assert client.post("/auth/restablecer", json={"token": token, "nueva_password": NEW_PASSWORD}).status_code == 200
    assert client.post("/auth/restablecer", json={"token": token, "nueva_password": PASSWORD}).status_code == 400
    assert client.post("/auth/restablecer", json={"token": second, "nueva_password": PASSWORD}).status_code == 400
    assert client.get("/auth/me", headers={"Authorization": "Bearer " + old_access}).status_code == 401
    assert login(client).status_code == 401
    assert login(client, NEW_PASSWORD).status_code == 200
    with Session(engine) as session:
        # La sesiÃƒÂ³n nueva sigue activa; las anteriores estÃƒÂ¡n revocadas.
        rows = session.scalars(select(RefreshTokenModel)).all()
        assert len(rows) == 2
        assert sum(row.revocado_en is not None for row in rows) == 1
