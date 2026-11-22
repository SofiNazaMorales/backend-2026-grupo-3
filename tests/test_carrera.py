import pytest
from pydantic import ValidationError
from app.domain.carrera import Carrera
from app.domain import Facultad
from app.schemas.carrera_dto import CarreraCreateDTO as CarreraCreate


def test_crear_carrera_valida():
    carrera = CarreraCreate(
        id_carrera="ICI-INF",
        codigo="PLAN-2023-INF",
        nombre_carrera="Ingenieria Civil Informatica",
        facultad=Facultad.INGENIERIA,
        duracion_semestre=10
    )

    assert carrera.id_carrera == "ICI-INF"
    assert carrera.codigo == "PLAN-2023-INF"
    assert carrera.nombre_carrera == "Ingenieria Civil Informatica"
    assert carrera.facultad == Facultad.INGENIERIA
    assert carrera.duracion_semestre == 10


def test_rechazar_id_carrera_muy_corto():
    with pytest.raises(ValidationError):
        CarreraCreate(
            id_carrera="I",
            codigo="PLAN-2023-INF",
            nombre_carrera="Ingenieria Civil Informatica",
            facultad=Facultad.INGENIERIA,
            duracion_semestre=10
        )


def test_rechazar_codigo_muy_corto():
    with pytest.raises(ValidationError):
        CarreraCreate(
            id_carrera="ICI-INF",
            codigo="123",
            nombre_carrera="Ingenieria Civil Informatica",
            facultad=Facultad.INGENIERIA,
            duracion_semestre=10
        )


def test_rechazar_nombre_muy_corto():
    with pytest.raises(ValidationError):
        CarreraCreate(
            id_carrera="ICI-INF",
            codigo="PLAN-2023-INF",
            nombre_carrera="IC",
            facultad=Facultad.INGENIERIA,
            duracion_semestre=10
        )


def test_rechazar_duracion_cero():
    with pytest.raises(ValidationError):
        CarreraCreate(
            id_carrera="ICI-INF",
            codigo="PLAN-2023-INF",
            nombre_carrera="Ingenieria Civil Informatica",
            facultad=Facultad.INGENIERIA,
            duracion_semestre=0
        )


def test_rechazar_duracion_mayor_a_14():
    with pytest.raises(ValidationError):
        CarreraCreate(
            id_carrera="ICI-INF",
            codigo="PLAN-2023-INF",
            nombre_carrera="Ingenieria Civil Informatica",
            facultad=Facultad.INGENIERIA,
            duracion_semestre=15
        )


def test_rechazar_facultad_invalida():
    with pytest.raises(ValidationError):
        CarreraCreate(
            id_carrera="ICI-INF",
            codigo="PLAN-2023-INF",
            nombre_carrera="Ingenieria Civil Informatica",
            facultad="Facultad Inventada",
            duracion_semestre=10
        )

def crear_carrera_dominio(**cambios):
    datos = {
        "id_carrera": "ICI-INF",
        "codigo": "PLAN-2023-INF",
        "nombre_carrera": "Ingenieria Civil Informatica",
        "duracion_semestre": 10,
        "facultad": Facultad.INGENIERIA
    }
    datos.update(cambios)
    return Carrera(**datos)


def test_normalizar_datos_carrera():
    carrera = crear_carrera_dominio(
        id_carrera=" ici-inf ",
        codigo=" plan-2023-inf ",
        nombre_carrera=" Ingenieria Civil Informatica "
    )

    assert carrera.id_carrera == "ICI-INF"
    assert carrera.codigo == "PLAN-2023-INF"
    assert carrera.nombre_carrera == "Ingenieria Civil Informatica"


def test_rechazar_id_carrera_vacio_en_dominio():
    with pytest.raises(ValueError, match="identificador"):
        crear_carrera_dominio(id_carrera="   ")


def test_rechazar_codigo_corto_en_dominio():
    with pytest.raises(ValueError, match="código"):
        crear_carrera_dominio(codigo="ABC")


def test_rechazar_nombre_vacio_en_dominio():
    with pytest.raises(ValueError, match="nombre"):
        crear_carrera_dominio(nombre_carrera="   ")


@pytest.mark.parametrize("duracion", [0, 15])
def test_rechazar_duracion_invalida_en_dominio(duracion):
    with pytest.raises(ValueError, match="duración"):
        crear_carrera_dominio(duracion_semestre=duracion)
