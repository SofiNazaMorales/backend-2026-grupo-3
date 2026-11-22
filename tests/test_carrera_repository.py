
import pytest
from unittest.mock import MagicMock

from sqlalchemy import delete

from app.domain.carrera import Carrera
from app.domain.enums import Facultad
from app.infrastructure.models.carrera_model import CarreraModel
from app.infrastructure.repositories.carrera_repository import CarreraRepository


def crear_carrera_prueba():
    return Carrera(
        id_carrera="ICI-OTRA",
        codigo="PLAN-2024",
        nombre_carrera="Ingenieria Civil Industrial",
        duracion_semestre=10,
        facultad=Facultad.INGENIERIA
    )


def test_crear_carrera_en_base_de_datos(db):
    repository = CarreraRepository(db)

    carrera = repository.crear(crear_carrera_prueba())

    assert carrera.id_carrera == "ICI-OTRA"
    assert carrera.codigo == "PLAN-2024"

    modelo = db.get(CarreraModel, "ICI-OTRA")
    assert modelo is not None
    assert modelo.nombre_carrera == "Ingenieria Civil Industrial"


def test_obtener_carrera_existente(db):
    repository = CarreraRepository(db)

    carrera = repository.obtener_por_id("ICI-INF")

    assert carrera is not None
    assert carrera.id_carrera == "ICI-INF"


def test_obtener_carrera_inexistente(db):
    repository = CarreraRepository(db)

    carrera = repository.obtener_por_id("NO-EXISTE")

    assert carrera is None


def test_listar_carreras(db):
    repository = CarreraRepository(db)

    carreras = repository.listar()

    assert len(carreras) == 1
    assert carreras[0].id_carrera == "ICI-INF"


def test_listar_sin_carreras(db):
    db.execute(delete(CarreraModel))
    db.commit()

    repository = CarreraRepository(db)

    carreras = repository.listar()

    assert carreras == []


def test_rollback_si_falla_la_creacion():
    session = MagicMock()
    session.add.side_effect = RuntimeError("Error de persistencia")

    repository = CarreraRepository(session)

    with pytest.raises(RuntimeError, match="Error de persistencia"):
        repository.crear(crear_carrera_prueba())

    session.rollback.assert_called_once()
