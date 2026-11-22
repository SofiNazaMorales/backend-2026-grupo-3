
from fastapi.testclient import TestClient

from app.main import app
from app.domain.enums import Facultad


def test_obtener_todas_las_facultades():
    client = TestClient(app)

    response = client.get("/facultades")

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["total"] == len(Facultad)
    assert len(data["items"]) == len(Facultad)

    codigos = {item["codigo"] for item in data["items"]}

    assert codigos == {facultad.name for facultad in Facultad}


def test_obtener_facultad_por_codigo():
    client = TestClient(app)

    response = client.get("/facultades/INGENIERIA")

    assert response.status_code == 200

    data = response.json()["data"]

    assert data["codigo"] == "INGENIERIA"
    assert data["nombre"] == Facultad.INGENIERIA.value


def test_obtener_facultad_inexistente():
    client = TestClient(app)

    response = client.get("/facultades/INEXISTENTE")

    print("\nRespuesta JSON:", response.json())

    assert response.status_code == 404