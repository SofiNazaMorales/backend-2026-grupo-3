import pytest
from pydantic import ValidationError
from app.domain.curso import Curso
from app.schemas.curso_dto import (
    CursoCreateDTO as CursoCreate,
    CursoUpdateDTO as CursoUpdate
)

def test_crear_curso_valido():
    curso = CursoCreate(
        id_curso="CRS-INF1108",
        codigo_curso="INF-1108",
        nombre_curso="Desarrollo de Backend",
        semestre=4,
        id_carrera="ICI-INF"
    )

    assert curso.id_curso == "CRS-INF1108"
    assert curso.codigo_curso == "INF-1108"
    assert curso.nombre_curso == "Desarrollo de Backend"
    assert curso.semestre == 4
    assert curso.id_carrera == "ICI-INF"


def test_normalizar_id_curso():
    curso = CursoCreate(
        id_curso="crs-inf1108",
        codigo_curso="INF-1108",
        nombre_curso="Desarrollo de Backend",
        semestre=4,
        id_carrera="ICI-INF"
    )

    assert curso.id_curso == "CRS-INF1108"


def test_rechazar_semestre_cero():
    with pytest.raises(ValidationError):
        CursoCreate(
            id_curso="CRS-TEST",
            codigo_curso="TEST-001",
            nombre_curso="Curso prueba",
            semestre=0,
            id_carrera="ICI-INF"
        )


def test_rechazar_semestre_negativo():
    with pytest.raises(ValidationError):
        CursoCreate(
            id_curso="CRS-TEST",
            codigo_curso="TEST-001",
            nombre_curso="Curso prueba",
            semestre=-1,
            id_carrera="ICI-INF"
        )

def crear_curso_dominio(**cambios):
    datos = {
        "id_curso": "CRS-INF1108",
        "codigo_curso": "INF-1108",
        "nombre_curso": "Desarrollo de Backend",
        "semestre": 4,
        "id_carrera": "ICI-INF"
    }
    datos.update(cambios)
    return Curso(**datos)


def test_normalizar_datos_curso():
    curso = crear_curso_dominio(
        id_curso=" crs-inf1108 ",
        codigo_curso=" inf-1108 ",
        nombre_curso=" Desarrollo de Backend ",
        id_carrera=" ici-inf "
    )

    assert curso.id_curso == "CRS-INF1108"
    assert curso.codigo_curso == "INF-1108"
    assert curso.nombre_curso == "Desarrollo de Backend"
    assert curso.id_carrera == "ICI-INF"


def test_rechazar_id_curso_vacio_en_dominio():
    with pytest.raises(ValueError, match="ID del curso"):
        crear_curso_dominio(id_curso="   ")


def test_rechazar_codigo_curso_vacio_en_dominio():
    with pytest.raises(ValueError, match="código"):
        crear_curso_dominio(codigo_curso="   ")


def test_rechazar_nombre_curso_vacio_en_dominio():
    with pytest.raises(ValueError, match="nombre"):
        crear_curso_dominio(nombre_curso="   ")


@pytest.mark.parametrize("semestre", [0, 15])
def test_rechazar_semestre_fuera_de_rango_en_dominio(semestre):
    with pytest.raises(ValueError, match="semestre"):
        crear_curso_dominio(semestre=semestre)

def test_rechazar_actualizacion_curso_sin_campos():
    with pytest.raises(
        ValidationError,
        match="Debe indicar al menos un campo para actualizar"
    ):
        CursoUpdate()