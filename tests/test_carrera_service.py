
import pytest

from app.domain.errores import ErrorAplicacion
from app.domain.enums import Facultad
from app.infrastructure.repositories.carrera_repository import CarreraRepository
from app.schemas.carrera_dto import CarreraCreateDTO
from app.services.carrera_service import CarreraService


def crear_servicio(db):
    repository = CarreraRepository(db)
    return CarreraService(repository)


def crear_carrera_prueba(servicio):
    datos = CarreraCreateDTO(
        id_carrera="ICI-OTRA",
        codigo="PLAN-2024",
        nombre_carrera="Ingenieria Civil Industrial",
        facultad=Facultad.INGENIERIA,
        duracion_semestre=10
    )
    return servicio.crear(datos)


def test_listar_carreras(db):
    servicio = crear_servicio(db)

    carreras = servicio.listar()

    assert len(carreras) == 1
    assert carreras[0].id_carrera == "ICI-INF"


def test_obtener_carrera_existente(db):
    servicio = crear_servicio(db)

    carrera = servicio.obtener("ici-inf")

    assert carrera.id_carrera == "ICI-INF"
    assert carrera.nombre_carrera == "Informática"


def test_obtener_carrera_inexistente(db):
    servicio = crear_servicio(db)

    with pytest.raises(ErrorAplicacion) as error:
        servicio.obtener("NO-EXISTE")

    assert error.value.status_code == 404
    assert "Carrera no encontrada" in error.value.detail


def test_crear_carrera_correctamente(db):
    servicio = crear_servicio(db)

    carrera = crear_carrera_prueba(servicio)

    assert carrera.id_carrera == "ICI-OTRA"
    assert carrera.codigo == "PLAN-2024"
    assert carrera.nombre_carrera == "Ingenieria Civil Industrial"
    assert carrera.facultad == Facultad.INGENIERIA
    assert carrera.duracion_semestre == 10


def test_rechazar_carrera_duplicada_con_http_409(db):
    servicio = crear_servicio(db)

    duplicado = CarreraCreateDTO(
        id_carrera="ICI-INF",
        codigo="PLAN-OTRO",
        nombre_carrera="Otra Carrera",
        facultad=Facultad.INGENIERIA,
        duracion_semestre=8
    )

    with pytest.raises(ErrorAplicacion) as error:
        servicio.crear(duplicado)

    assert error.value.status_code == 409
    assert "Ya existe una carrera" in error.value.detail
