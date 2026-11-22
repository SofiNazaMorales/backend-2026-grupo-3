import pytest
from pydantic import ValidationError
from app.domain.estudiante import Estudiante
from app.schemas.estudiante_dto import (
    EstudianteCreateDTO as EstudianteCreate,
    EstudianteUpdateDTO as EstudianteUpdate
)


def test_crear_estudiante_valido():
    estudiante = EstudianteCreate(
        rut_estudiante="20.123.554-5",
        nombre="Roberto",
        apellido="Diaz",
        email_institucional="rdiaz2026@alu.uct.cl",
        id_carrera="ICI-INF"
    )

    assert estudiante.rut_estudiante == "20.123.554-5"
    assert estudiante.nombre == "Roberto"
    assert estudiante.apellido == "Diaz"
    assert estudiante.email_institucional == "rdiaz2026@alu.uct.cl"
    assert estudiante.id_carrera == "ICI-INF"


def test_formatear_rut_sin_puntos():
    estudiante = EstudianteCreate(
        rut_estudiante="20123554-5",
        nombre="Roberto",
        apellido="Diaz",
        email_institucional="rdiaz2026@alu.uct.cl",
        id_carrera="ICI-INF"
    )

    assert estudiante.rut_estudiante == "20.123.554-5"


def test_rechazar_rut_sin_guion():
    with pytest.raises(ValidationError):
        EstudianteCreate(
            rut_estudiante="201235545",
            nombre="Roberto",
            apellido="Diaz",
            email_institucional="rdiaz2026@alu.uct.cl",
            id_carrera="ICI-INF"
        )


def test_rechazar_rut_con_dv_invalido():
    with pytest.raises(ValidationError):
        EstudianteCreate(
            rut_estudiante="20.123.554-X",
            nombre="Roberto",
            apellido="Diaz",
            email_institucional="rdiaz2026@alu.uct.cl",
            id_carrera="ICI-INF"
        )


def test_rechazar_email_invalido():
    with pytest.raises(ValidationError):
        EstudianteCreate(
            rut_estudiante="20.123.554-5",
            nombre="Roberto",
            apellido="Diaz",
            email_institucional="correo-invalido",
            id_carrera="ICI-INF"
        )


def test_rechazar_nombre_muy_corto():
    with pytest.raises(ValidationError):
        EstudianteCreate(
            rut_estudiante="20.123.554-5",
            nombre="R",
            apellido="Diaz",
            email_institucional="rdiaz2026@alu.uct.cl",
            id_carrera="ICI-INF"
        )

def crear_estudiante_dominio(**cambios):
    datos = {
        "rut_estudiante": "20.123.554-5",
        "nombre": "Roberto",
        "apellido": "Diaz",
        "email_institucional": "rdiaz2026@alu.uct.cl",
        "id_carrera": "ICI-INF"
    }
    datos.update(cambios)
    return Estudiante(**datos)


def test_normalizar_datos_estudiante():
    estudiante = crear_estudiante_dominio(
        rut_estudiante=" 20.123.554-5 ",
        nombre=" Roberto ",
        apellido=" Diaz ",
        email_institucional=" RDIAZ2026@ALU.UCT.CL ",
        id_carrera=" ici-inf "
    )

    assert estudiante.rut_estudiante == "20.123.554-5"
    assert estudiante.nombre == "Roberto"
    assert estudiante.apellido == "Diaz"
    assert estudiante.email_institucional == "rdiaz2026@alu.uct.cl"
    assert estudiante.id_carrera == "ICI-INF"


def test_rechazar_rut_vacio_en_dominio():
    with pytest.raises(ValueError, match="RUT"):
        crear_estudiante_dominio(rut_estudiante="   ")


def test_rechazar_nombre_vacio_en_dominio():
    with pytest.raises(ValueError, match="nombre"):
        crear_estudiante_dominio(nombre="   ")


def test_rechazar_apellido_vacio_en_dominio():
    with pytest.raises(ValueError, match="apellido"):
        crear_estudiante_dominio(apellido="   ")


def test_rechazar_email_sin_arroba_en_dominio():
    with pytest.raises(ValueError, match="correo"):
        crear_estudiante_dominio(
            email_institucional="correo-invalido"
        )


def test_obtener_nombre_completo():
    estudiante = crear_estudiante_dominio()

    assert estudiante.nombre_completo == "Roberto Diaz"


def test_desactivar_estudiante():
    estudiante = crear_estudiante_dominio()

    estudiante.desactivar_estudiante()

    assert estudiante.estado_alumno is False


def test_activar_estudiante():
    estudiante = crear_estudiante_dominio(estado_alumno=False)

    estudiante.activar_estudiante()

    assert estudiante.estado_alumno is True

def test_rechazar_rut_con_varios_guiones():
    with pytest.raises(ValidationError, match="un solo"):
        EstudianteCreate(
            rut_estudiante="12-345-678-K",
            nombre="Roberto",
            apellido="Diaz",
            email_institucional="rdiaz2026@alu.uct.cl",
            id_carrera="ICI-INF"
        )
def test_rechazar_actualizacion_estudiante_sin_campos():
    with pytest.raises(
        ValidationError,
        match="Debe indicar al menos un campo para actualizar"
    ):
        EstudianteUpdate()