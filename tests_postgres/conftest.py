
import os

import pytest
from dotenv import dotenv_values
from sqlalchemy import URL, create_engine
from sqlalchemy.orm import sessionmaker

# Leer las credenciales sin mostrar sus valores.
config = dotenv_values(".env")

required = ("DB_USER", "DB_PASSWORD", "DB_HOST", "DB_PORT")

missing = [key for key in required if not config.get(key)]
if missing:
    raise RuntimeError(
        f"Faltan variables de conexión en .env: {', '.join(missing)}"
    )

# Protección: esta configuración solo puede conectarse
# a la base de pruebas clase_test en localhost:5433.
if config["DB_HOST"] != "localhost" or config["DB_PORT"] != "5433":
    raise RuntimeError("Host o puerto inesperado para las pruebas PostgreSQL.")

url = URL.create(
    "postgresql+psycopg2",
    username=config["DB_USER"],
    password=config["DB_PASSWORD"],
    host=config["DB_HOST"],
    port=int(config["DB_PORT"]),
    database="clase_test",
)

if url.database != "clase_test":
    raise RuntimeError("Las pruebas solo pueden utilizar clase_test.")

# Configurar el entorno antes de importar la aplicación.
os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
os.environ["JWT_SECRET"] = "secreto_exclusivo_para_pruebas_2026_seguro"

from app.infrastructure.database import Base
from app.infrastructure.models import (
    CarreraModel,
    CursoModel,
    EstudianteModel,
    JustificativoModel,
    UsuarioModel,
    RefreshTokenModel,
    RecoveryTokenModel,
    LoginAttemptModel,
    RecoveryRequestModel,
)

engine = create_engine(url)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


@pytest.fixture
def db():
    # Recrear las tablas únicamente en clase_test.
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    try:
        with SessionLocal() as session:
            yield session
    finally:
        Base.metadata.drop_all(bind=engine)
