from fastapi.testclient import TestClient
from sqlalchemy import text
from app.main import app
from app.infrastructure.database import SessionLocal, get_db
from app.infrastructure.models import CarreraModel

def test_api_raiz_responde_disponibilidad():
    """Verifica que la aplicación FastAPI responda en su ruta raíz."""
    # Arrange
    client = TestClient(app)

    # Act
    response = client.get("/")

    # Assert
    assert response.status_code == 200
    assert response.json() == {"mensaje": "API funcionando correctamente"}

def test_conexion_y_consulta_sql_en_base_de_datos(db):
    """
    Verifica conectividad SQL y ejecución de consultas sobre la sesión de prueba
    configurada en conftest.py (SQLite en memoria para pruebas automatizadas aisladas).
    """
    # Arrange y Act
    resultado = db.execute(text("SELECT 1")).scalar()

    # Assert
    assert resultado == 1

def test_persistencia_y_lectura_de_carrera_en_bd(db):
    """
    Verifica persistencia y lectura ORM sobre la sesión aislada de prueba (SQLite en memoria).
    La persistencia en PostgreSQL contenerizado se valida mediante el volumen `pgdata`
    en compose.yaml y la verificación contra la API levantada en Docker.
    """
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
    carrera_precargada = db.get(CarreraModel, "ICI-INF")

    # Assert
    assert carrera_guardada is not None
    assert carrera_guardada.codigo == "PLAN-IND"
    assert carrera_guardada.nombre_carrera == "Ingeniería Civil Industrial"
    assert carrera_precargada is not None

def test_endpoint_carreras_lee_desde_bd_aislada(db):
    """
    Verifica que GET /carreras consulte la BD aislada (SQLite en memoria)
    y retorne los datos reales del registro guardado en el contrato JSON.
    """
    # Arrange
    nueva_carrera = CarreraModel(
        id_carrera="ICI-MEC",
        codigo="PLAN-MEC",
        nombre_carrera="Ingeniería Civil Mecánica",
        duracion_semestre=10,
        facultad="Facultad de Ingeniería",
    )
    db.add(nueva_carrera)
    db.commit()
    
    app.dependency_overrides[get_db] = lambda: db
    client = TestClient(app)

    try:
        # Act
        response = client.get("/carreras")
        cuerpo = response.json()

        # Assert
        assert response.status_code == 200
        assert cuerpo["success"] is True

        datos = cuerpo["data"]
        lista_carreras = datos["items"] if isinstance(datos, dict) and "items" in datos else datos

        if isinstance(lista_carreras, list):
            ids_devueltos = [item["id_carrera"] for item in lista_carreras]
            assert "ICI-MEC" in ids_devueltos
        else:
            assert "ICI-MEC" in str(datos)
            assert "PLAN-MEC" in str(datos)

    finally:
        app.dependency_overrides.clear