from fastapi.testclient import TestClient
from sqlalchemy import text
from app.main import app
from app.infrastructure.database import get_db
from app.infrastructure.models import CarreraModel

def test_api_raiz_responde_disponibilidad():
    # Arrange
    client = TestClient(app)

    # Act
    response = client.get("/")

    # Assert
    assert response.status_code == 200
    assert response.json() == {"mensaje": "API funcionando correctamente"}

def test_conexion_y_consulta_sql_en_base_de_datos(db):
    # Arrange y Act
    resultado = db.execute(text("SELECT 1")).scalar()

    # Assert
    assert resultado == 1

def test_persistencia_y_lectura_de_carrera_en_bd(db):
    # Arrange
    nueva_carrera = CarreraModel(
        id_carrera="ICI-IND",
        codigo="PLAN-IND",
        nombre_carrera="Ingeniería Civil Industrial",
        duracion_semestre=10,
        facultad="Facultad de Ingeniería",
    )

    # Act
    db.add(nueva_carrera)
    db.commit()
    db.expire_all()

    carrera_guardada = db.get(CarreraModel, "ICI-IND")

    # Assert
    assert carrera_guardada is not None
    assert carrera_guardada.codigo == "PLAN-IND"
    assert carrera_guardada.nombre_carrera == "Ingeniería Civil Industrial"
    assert db.get(CarreraModel, "ICI-INF") is not None

def test_endpoint_carreras_lee_desde_bd_aislada(db):
    # Arrange
    app.dependency_overrides[get_db] = lambda: db
    client = TestClient(app)

    try:
        # Act
        response = client.get("/carreras")

        # Assert
        assert response.status_code == 200
    finally:
        app.dependency_overrides.clear()