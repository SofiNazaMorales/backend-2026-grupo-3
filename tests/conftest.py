import os
# Base exclusiva de tests, nunca la base real de la persona que ejecuta pytest.
os.environ["JWT_SECRET"] = "secreto_exclusivo_para_pruebas_2026_seguro"
os.environ["DATABASE_URL"] = "sqlite://"
import pytest
from app.infrastructure.database import Base, engine, SessionLocal
from app.infrastructure.models import CarreraModel

@pytest.fixture
def db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as session:
        session.add(CarreraModel(id_carrera="ICI-INF",codigo="PLAN-INF",nombre_carrera="Informática",duracion_semestre=10,facultad="Facultad de Ingeniería"))
        session.commit()
        yield session
    Base.metadata.drop_all(engine)
from fastapi.testclient import TestClient
from app.main import app
from app.infrastructure.database import get_db


@pytest.fixture
def api_client(db):
    def override_get_db():
        yield db

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)