
from fastapi.testclient import TestClient

from app.main import app
from app.infrastructure.database import get_db

def test_flujo_completo_auth_http_postgres(db):
    # Cada solicitud HTTP obtiene una sesión SQLAlchemy real.
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    try:
        # HTTPS permite probar las cookies Secure sin desactivar seguridad.
        with TestClient(app, base_url="https://testserver") as client:

            origen = {"Origin": "https://testserver"}

            # 1. Registro.
            respuesta_registro = client.post(
                "/auth/registro",
                json={
                    "nombre": "Usuario Integracion HTTP",
                    "email": "http.postgres@example.com",
                    "password": "ClaveSegura2026!",
                },
                headers=origen,
            )

            assert respuesta_registro.status_code == 201
            datos_usuario = respuesta_registro.json()["data"]
            assert datos_usuario["email"] == "http.postgres@example.com"
            assert "password_hash" not in datos_usuario

            # 2. Login.
            respuesta_login = client.post(
                "/auth/login",
                json={
                    "email": "http.postgres@example.com",
                    "password": "ClaveSegura2026!",
                },
                headers=origen,
            )

            assert respuesta_login.status_code == 200

            access_token = respuesta_login.json()["data"]["access_token"]
            assert access_token

            # Verificar cookies de sesión.
            csrf = client.cookies.get("auth_csrf")
            assert csrf

            cookies_login = respuesta_login.headers.get_list("set-cookie")
            assert any("refresh_token=" in cookie for cookie in cookies_login)
            assert any("HttpOnly" in cookie for cookie in cookies_login)

            # 3. Consultar usuario autenticado.
            respuesta_me = client.get(
                "/auth/me",
                headers={"Authorization": f"Bearer {access_token}"},
            )

            assert respuesta_me.status_code == 200
            assert respuesta_me.json()["data"]["email"] == (
                "http.postgres@example.com"
            )

            # 4. Renovar sesión con refresh y CSRF.
            respuesta_refresh = client.post(
                "/auth/refresh",
                headers={
                    **origen,
                    "X-CSRF-Token": csrf,
                },
            )

            assert respuesta_refresh.status_code == 200

            nuevo_access_token = respuesta_refresh.json()["data"]["access_token"]
            assert nuevo_access_token
            assert nuevo_access_token != access_token

            # La cookie CSRF puede renovarse durante el refresh.
            nuevo_csrf = client.cookies.get("auth_csrf")
            assert nuevo_csrf

            # 5. Cerrar sesión.
            respuesta_logout = client.post(
                "/auth/logout",
                headers={
                    **origen,
                    "X-CSRF-Token": nuevo_csrf,
                },
            )

            assert respuesta_logout.status_code == 204

    finally:
        app.dependency_overrides.pop(get_db, None)
