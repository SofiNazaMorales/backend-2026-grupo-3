
import pytest

from unittest.mock import MagicMock
from types import SimpleNamespace
from sqlalchemy import delete
from sqlalchemy.exc import SQLAlchemyError

from app.domain.curso import Curso
from app.infrastructure.models.curso_model import CursoModel
from app.infrastructure.repositories.curso_repository import CursoRepository


def crear_curso_prueba(**cambios):
    datos = {
        "id_curso": "CUR-101",
        "codigo_curso": "INF-101",
        "nombre_curso": "Programacion II",
        "semestre": 4,
        "id_carrera": "ICI-INF"
    }

    datos.update(cambios)
    return Curso(**datos)


def test_crear_curso_en_base_de_datos(db):
    repository = CursoRepository(db)

    curso = repository.crear(crear_curso_prueba())

    assert curso.id_curso == "CUR-101"
    assert curso.codigo_curso == "INF-101"

    modelo = db.get(CursoModel, "CUR-101")

    assert modelo is not None
    assert modelo.nombre_curso == "Programacion II"


def test_obtener_curso_existente(db):
    repository = CursoRepository(db)

    repository.crear(crear_curso_prueba())

    curso = repository.obtener_por_id("CUR-101")

    assert curso is not None
    assert curso.id_curso == "CUR-101"


def test_obtener_curso_inexistente(db):
    repository = CursoRepository(db)

    curso = repository.obtener_por_id("NO-EXISTE")

    assert curso is None


def test_obtener_curso_por_codigo(db):
    repository = CursoRepository(db)

    repository.crear(crear_curso_prueba())

    curso = repository.obtener_por_codigo("INF-101")

    assert curso is not None
    assert curso.codigo_curso == "INF-101"


def test_obtener_curso_por_codigo_inexistente(db):
    repository = CursoRepository(db)

    curso = repository.obtener_por_codigo("NO-EXISTE")

    assert curso is None


def test_actualizar_curso_existente(db):
    repository = CursoRepository(db)

    repository.crear(crear_curso_prueba())

    curso_actualizado = crear_curso_prueba(
        codigo_curso="INF-202",
        nombre_curso="Programacion Avanzada",
        semestre=5
    )

    resultado = repository.actualizar(curso_actualizado)

    assert resultado.id_curso == "CUR-101"
    assert resultado.codigo_curso == "INF-202"
    assert resultado.nombre_curso == "Programacion Avanzada"
    assert resultado.semestre == 5

    modelo = db.get(CursoModel, "CUR-101")

    assert modelo.codigo_curso == "INF-202"


def test_actualizar_curso_inexistente(db):
    repository = CursoRepository(db)

    curso = crear_curso_prueba()

    with pytest.raises(ValueError, match="No existe el curso"):
        repository.actualizar(curso)


def test_listar_cursos(db):
    repository = CursoRepository(db)

    repository.crear(crear_curso_prueba())

    cursos = repository.listar()

    assert len(cursos) == 1
    assert cursos[0].id_curso == "CUR-101"


def test_listar_sin_cursos(db):
    db.execute(delete(CursoModel))
    db.commit()

    repository = CursoRepository(db)

    cursos = repository.listar()

    assert cursos == []


def test_rollback_si_falla_la_creacion():
    session = MagicMock()
    session.add.side_effect = SQLAlchemyError("Error de persistencia")

    repository = CursoRepository(session)

    with pytest.raises(SQLAlchemyError, match="Error de persistencia"):
        repository.crear(crear_curso_prueba())

    session.rollback.assert_called_once()


def test_rollback_si_falla_la_actualizacion():
    session = MagicMock()

    actual = SimpleNamespace(
        id_curso="CUR-101",
        codigo_curso="INF-101",
        nombre_curso="Programacion II",
        semestre=4,
        id_carrera="ICI-INF"
    )

    session.query.return_value.filter.return_value.first.return_value = actual
    session.commit.side_effect = SQLAlchemyError("Error al actualizar")

    repository = CursoRepository(session)

    with pytest.raises(SQLAlchemyError, match="Error al actualizar"):
        repository.actualizar(crear_curso_prueba())

    session.rollback.assert_called_once()
