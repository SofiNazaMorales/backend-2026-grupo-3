"""Contrato HTTP con dobles. No cuenta como integración con BD ni como E2E."""
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
import pytest

from app.main import manejador_http, manejador_validacion
from app.domain.errores import ErrorAplicacion
from app.presentation.auth_dependencies import require_roles
from app.presentation.auth_transport import CookieSettings
from app.routers.auth import router
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException
from tests.unit.auth_doubles import build_service

EMAIL = "demo@example.com"
PASSWORD = "Clave-de-prueba-123"


@pytest.fixture
def setup(monkeypatch):
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "true")
    service, repo, gateway = build_service()
    app = FastAPI()
    app.include_router(router)
    app.add_exception_handler(ErrorAplicacion, manejador_http)
    app.add_exception_handler(HTTPException, manejador_http)
    app.add_exception_handler(RequestValidationError, manejador_validacion)
    app.state.auth_service_factory = lambda db: service

    @app.get("/privado")
    def privado(user=Depends(require_roles("academico"))):
        return {"id_usuario": user.id_usuario}

    with TestClient(app, base_url="https://testserver") as client:
        yield client, repo, gateway, app


def register_and_login(client):
    # El nombre es obligatorio únicamente para el registro.
    registro = {
        "nombre": "Usuario de prueba",
        "email": EMAIL,
        "password": PASSWORD
    }

    response_registro = client.post("/auth/registro", json=registro)
    assert response_registro.status_code == 201

    # El login utiliza solamente email y password.
    login = {
        "email": EMAIL,
        "password": PASSWORD
    }

    response_login = client.post("/auth/login", json=login)
    assert response_login.status_code == 200

    return response_login
def csrf(client):
    return {"X-CSRF-Token": client.cookies.get("auth_csrf")}


def test_registro_y_login_no_exponen_hash_ni_refresh(setup):
    client, _, _, _ = setup
    response = register_and_login(client)
    assert PASSWORD not in response.text and "password_hash" not in response.text
    assert "refresh_token" not in response.text
    assert response.headers["cache-control"] == "no-store"
    cookies = response.headers.get_list("set-cookie")
    assert any("HttpOnly" in c and "Secure" in c and "SameSite=strict" in c and c.startswith("refresh_token=") for c in cookies)
    assert client.get("/auth/me", headers={"Authorization": "Bearer "+response.json()["data"]["access_token"]}).status_code == 200


def test_validaciones_no_permiten_autoasignar_rol_y_no_filtran_secretos(setup):
    client, _, _, _ = setup

    for extra in ({"rol": "admin"}, {"password_hash": "inventado"}):
        response = client.post(
            "/auth/registro",
            json={
                "nombre": "Usuario de prueba",
                "email": EMAIL,
                "password": PASSWORD,
                **extra
            }
        )
        assert response.status_code == 422 and PASSWORD not in response.text

    response = client.post(
        "/auth/registro",
        json={
            "nombre": "Usuario de prueba",
            "email": EMAIL,
            "password": "corta"
        }
    )
    assert response.status_code == 422 and "corta" not in response.text

    assert client.post(
        "/auth/restablecer",
        json={
            "token": "secreto",
            "nueva_password": "corta",
            "id_usuario": "otro"
        }
    ).status_code == 422

def test_duplicados_login_erroneo_y_me_sin_token(setup):
    client, _, _, _ = setup
    register_and_login(client)
    assert client.post("/auth/registro",json={"nombre": "Usuario de prueba","email": EMAIL,"password": PASSWORD}).status_code == 409
    response = client.post("/auth/login",json={"email":EMAIL,"password":"otra"})
    assert response.status_code == 401 and response.headers["www-authenticate"] == "Bearer"
    assert client.get("/auth/me").status_code == 401
    assert client.get("/auth/me",headers={"Authorization":"Bearer invalido"}).status_code == 401


def test_permisos_401_403_y_200_segun_rol_actual(setup):
    from dataclasses import replace
    client, repo, _, _ = setup
    login = register_and_login(client)
    headers={"Authorization":"Bearer "+login.json()["data"]["access_token"]}
    assert client.get("/privado").status_code == 401
    assert client.get("/privado",headers=headers).status_code == 403
    repo.users["1"] = replace(repo.users["1"],rol="academico")
    assert client.get("/privado",headers=headers).status_code == 200


def test_refresh_csrf_rotacion_y_reutilizacion(setup):
    client, repo, _, _ = setup
    register_and_login(client)
    assert client.post("/auth/refresh").status_code == 403
    assert client.post("/auth/refresh", headers={**csrf(client),"Origin":"https://ajeno.example"}).status_code == 403
    assert client.post("/auth/refresh", headers=csrf(client)).status_code == 200
    assert client.post("/auth/refresh", headers=csrf(client)).status_code == 401
    assert "family" in repo.revoked


def test_logout_revoca_y_borra_cookies(setup):
    client, repo, _, _ = setup
    register_and_login(client)
    response=client.post("/auth/logout",headers=csrf(client))
    assert response.status_code == 204 and not response.content
    assert "family" in repo.revoked and not client.cookies.get("refresh_token")
    assert client.post("/auth/refresh").status_code == 401


def test_recuperacion_respuesta_generica_y_reset_uso_unico(setup):
    client, repo, _, _ = setup
    login=register_and_login(client)
    one=client.post("/auth/recuperacion",json={"email":EMAIL})
    other=client.post("/auth/recuperacion",json={"email":"unknown@example.com"})
    assert one.status_code == other.status_code == 200 and one.json() == other.json()
    payload={"token":"recovery-test","nueva_password":"Clave-nueva-de-prueba-456"}
    assert client.post("/auth/restablecer",json=payload).status_code == 200
    assert client.post("/auth/restablecer",json=payload).status_code == 400
    assert client.get("/auth/me",headers={"Authorization":"Bearer "+login.json()["data"]["access_token"]}).status_code == 401
    assert repo.users["1"].token_version == 1


def test_sin_adaptadores_no_hay_autenticacion_simulada(setup):
    client, _, _, app = setup
    del app.state.auth_service_factory
    response=client.post("/auth/login",json={"email":EMAIL,"password":PASSWORD})
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "AUTH_NOT_CONFIGURED"
    assert not client.cookies.get("refresh_token")
    assert client.get("/auth/me").status_code == 401


def test_origen_y_configuracion_seguros(setup,monkeypatch):
    client, _, _, _ = setup
    response = client.post("/auth/registro",json={"nombre": "Usuario de prueba","email": EMAIL,"password": PASSWORD},headers={"Origin": "https://ajeno.example"})
    assert response.status_code == 403
    monkeypatch.setenv("AUTH_ALLOWED_ORIGINS","*")
    with pytest.raises(ValueError): CookieSettings.from_env()
    monkeypatch.setenv("AUTH_ALLOWED_ORIGINS", "https://frontend.example")
    assert CookieSettings.from_env().allowed_origins == ("https://frontend.example",)
    monkeypatch.setenv("AUTH_COOKIE_SECURE", "incorrecto")
    with pytest.raises(ValueError): CookieSettings.from_env()


def test_csrf_no_ascii_rechaza_con_403_sin_error_interno():
    from starlette.requests import Request
    from app.domain.auth_errors import AuthError
    from app.presentation.auth_transport import read_refresh
    request = Request({"type": "http", "method": "POST", "scheme": "https",
                       "server": ("testserver", 443), "path": "/auth/refresh",
                       "query_string": b"", "headers": [
                           (b"cookie", b"refresh_token=refresh-test; auth_csrf=valido"),
                           (b"x-csrf-token", bytes([255])),
                       ]})
    with pytest.raises(AuthError) as error:
        read_refresh(request, CookieSettings())
    assert error.value.status_code == 403


def test_respuestas_auth_conservan_acentos_utf8(setup):
    client, _, _, _ = setup
    response = register_and_login(client)
    assert response.json()["message"] == "Sesión iniciada"
    refresh = client.post("/auth/refresh", headers=csrf(client))
    assert refresh.status_code == 200
    assert refresh.json()["message"] == "Sesión renovada"
    recovery = client.post("/auth/recuperacion", json={"email": EMAIL})
    assert recovery.status_code == 200
    assert recovery.json()["message"] == "Si la cuenta permite recuperación, recibirá las instrucciones"
    invalid = client.post("/auth/login", json={"email": EMAIL, "password": "incorrecta"})
    assert invalid.status_code == 401
    assert invalid.json()["error"]["message"] == "Credenciales inválidas o acceso no permitido"
