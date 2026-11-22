
import pytest
from unittest.mock import MagicMock

from sqlalchemy import delete
from sqlalchemy.exc import SQLAlchemyError

from app.domain.estudiante import Estudiante
from app.infrastructure.models.estudiante_model import EstudianteModel
from app.infrastructure.repositories.estudiante_repository import EstudianteRepository


def crear_estudiante_prueba(**cambios):
    datos = {
        "rut_estudiante": "12345678-9",
        "nombre": "Alexis",
        "apellido": "Obreque",
        "email_institucional": "alexis@universidad.cl",
        "id_carrera": "ICI-INF",
        "estado_alumno": True
    }

    datos.update(cambios)
    return Estudiante(**datos)


def test_crear_estudiante_en_base_de_datos(db):
    repository = EstudianteRepository(db)

    estudiante = repository.crear(crear_estudiante_prueba())

    assert estudiante.rut_estudiante == "12345678-9"
    assert estudiante.nombre == "Alexis"

    modelo = db.get(EstudianteModel, "12345678-9")

    assert modelo is not None
    assert modelo.email_institucional == "alexis@universidad.cl"


def test_obtener_estudiante_existente(db):
    repository = EstudianteRepository(db)

    repository.crear(crear_estudiante_prueba())

    estudiante = repository.obtener_por_id("12345678-9")

    assert estudiante is not None
    assert estudiante.rut_estudiante == "12345678-9"


def test_obtener_estudiante_inexistente(db):
    repository = EstudianteRepository(db)

    estudiante = repository.obtener_por_id("11111111-1")

    assert estudiante is None


def test_listar_estudiantes(db):
    repository = EstudianteRepository(db)

    repository.crear(crear_estudiante_prueba())

    estudiantes = repository.listar()

    assert len(estudiantes) == 1
    assert estudiantes[0].rut_estudiante == "12345678-9"


def test_listar_sin_estudiantes(db):
    db.execute(delete(EstudianteModel))
    db.commit()

    repository = EstudianteRepository(db)

    estudiantes = repository.listar()

    assert estudiantes == []


def test_actualizar_estudiante_existente(db):
    repository = EstudianteRepository(db)

    repository.crear(crear_estudiante_prueba())

    actualizado = crear_estudiante_prueba(
        nombre="Alexis Actualizado",
        apellido="Obreque",
        email_institucional="alexis.actualizado@universidad.cl",
        estado_alumno=False
    )

    resultado = repository.actualizar(actualizado)

    assert resultado is not None
    assert resultado.nombre == "Alexis Actualizado"
    assert resultado.email_institucional == "alexis.actualizado@universidad.cl"
    assert resultado.estado_alumno is False

    modelo = db.get(EstudianteModel, "12345678-9")

    assert modelo.nombre == "Alexis Actualizado"


def test_actualizar_estudiante_inexistente(db):
    repository = EstudianteRepository(db)

    resultado = repository.actualizar(crear_estudiante_prueba())

    assert resultado is None


def test_eliminar_estudiante_existente(db):
    repository = EstudianteRepository(db)

    repository.crear(crear_estudiante_prueba())

    resultado = repository.eliminar("12345678-9")

    assert resultado is True
    assert db.get(EstudianteModel, "12345678-9") is None


def test_eliminar_estudiante_inexistente(db):
    repository = EstudianteRepository(db)

    resultado = repository.eliminar("11111111-1")

    assert resultado is False


def test_rollback_si_falla_la_creacion():
    session = MagicMock()
    session.add.side_effect = SQLAlchemyError("Error de persistencia")

    repository = EstudianteRepository(session)

    with pytest.raises(SQLAlchemyError, match="Error de persistencia"):
        repository.crear(crear_estudiante_prueba())

    session.rollback.assert_called_once()


def test_rollback_si_falla_la_actualizacion():
    session = MagicMock()

    modelo = EstudianteModel(
        rut_estudiante="12345678-9",
        nombre="Alexis",
        apellido="Obreque",
        email_institucional="alexis@universidad.cl",
        id_carrera="ICI-INF",
        estado_alumno=True
    )

    session.get.return_value = modelo
    session.commit.side_effect = SQLAlchemyError("Error al actualizar")

    repository = EstudianteRepository(session)

    with pytest.raises(SQLAlchemyError, match="Error al actualizar"):
        repository.actualizar(crear_estudiante_prueba())

    session.rollback.assert_called_once()


def test_rollback_si_falla_la_eliminacion():
    session = MagicMock()

    modelo = EstudianteModel(
        rut_estudiante="12345678-9",
        nombre="Alexis",
        apellido="Obreque",
        email_institucional="alexis@universidad.cl",
        id_carrera="ICI-INF",
        estado_alumno=True
    )

    session.get.return_value = modelo
    session.commit.side_effect = SQLAlchemyError("Error al eliminar")

    repository = EstudianteRepository(session)

    with pytest.raises(SQLAlchemyError, match="Error al eliminar"):
        repository.eliminar("12345678-9")

    session.rollback.assert_called_once()
