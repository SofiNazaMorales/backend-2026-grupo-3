
from datetime import date, timedelta
from unittest.mock import MagicMock
from uuid import UUID

import pytest
from sqlalchemy import delete
from sqlalchemy.exc import SQLAlchemyError

from app.domain.justificativo import Justificativo
from app.domain.enums import TipoInasistencia, EstadoJustificativo

from app.infrastructure.models.estudiante_model import EstudianteModel
from app.infrastructure.models.curso_model import CursoModel

from app.infrastructure.repositories.justificativo_repository import (
    crear_justificativo,
    listar_justificativos,
    obtener_justificativo_por_id,
    actualizar_justificativo,
    eliminar_justificativo,
    consultar_pagina,
)


def preparar_dependencias(db):
    estudiante = EstudianteModel(
        rut_estudiante="20123554-5",
        nombre="Alexis",
        apellido="Obreque",
        email_institucional="alexis@universidad.cl",
        estado_alumno=True,
        id_carrera="ICI-INF"
    )

    curso = CursoModel(
        id_curso="CRS-INF1101",
        codigo_curso="INF1101",
        nombre_curso="Programacion",
        semestre=2,
        id_carrera="ICI-INF"
    )

    db.add_all([estudiante, curso])
    db.commit()


def crear_justificativo_prueba(**cambios):
    datos = {
        "id_justificativo": None,
        "rut_estudiante": "20123554-5",
        "id_curso": "CRS-INF1101",
        "fecha_inasistencia": date.today() - timedelta(days=1),
        "tipo_inasistencia": TipoInasistencia.CLASE,
        "motivo": "Problema de salud que impidio asistir",
        "fecha_registro": date.today(),
        "veces_editado": 0,
        "estado": EstadoJustificativo.PENDIENTE
    }

    datos.update(cambios)
    return Justificativo(**datos)


def test_crear_justificativo_con_uuid_automatico(db):
    preparar_dependencias(db)

    resultado = crear_justificativo(
        db,
        crear_justificativo_prueba()
    )

    assert resultado.id_justificativo is not None
    UUID(resultado.id_justificativo)
    assert resultado.rut_estudiante == "20123554-5"


def test_crear_justificativo_con_id_existente(db):
    preparar_dependencias(db)

    resultado = crear_justificativo(
        db,
        crear_justificativo_prueba(id_justificativo="JUST-001")
    )

    assert resultado.id_justificativo == "JUST-001"


def test_listar_justificativos(db):
    preparar_dependencias(db)

    crear_justificativo(db, crear_justificativo_prueba())

    resultados = listar_justificativos(db)

    assert len(resultados) == 1
    assert resultados[0].rut_estudiante == "20123554-5"


def test_listar_sin_justificativos(db):
    resultados = listar_justificativos(db)

    assert resultados == []


def test_obtener_justificativo_existente(db):
    preparar_dependencias(db)

    creado = crear_justificativo(
        db,
        crear_justificativo_prueba(id_justificativo="JUST-002")
    )

    resultado = obtener_justificativo_por_id(
        db,
        creado.id_justificativo
    )

    assert resultado is not None
    assert resultado.id_justificativo == "JUST-002"


def test_obtener_justificativo_inexistente(db):
    resultado = obtener_justificativo_por_id(db, "NO-EXISTE")

    assert resultado is None


def test_obtener_justificativo_con_bloqueo(db):
    preparar_dependencias(db)

    crear_justificativo(
        db,
        crear_justificativo_prueba(id_justificativo="JUST-003")
    )

    resultado = obtener_justificativo_por_id(
        db,
        "JUST-003",
        bloquear=True
    )

    assert resultado is not None
    assert resultado.id_justificativo == "JUST-003"


def test_actualizar_justificativo_existente(db):
    preparar_dependencias(db)

    crear_justificativo(
        db,
        crear_justificativo_prueba(id_justificativo="JUST-004")
    )

    nueva_fecha = date.today() - timedelta(days=2)

    resultado = actualizar_justificativo(
        db,
        "JUST-004",
        {
            "motivo": "Problema familiar que impidio asistir",
            "fecha_inasistencia": nueva_fecha,
            "veces_editado": 1
        }
    )

    assert resultado is not None
    assert resultado.motivo == "Problema familiar que impidio asistir"
    assert resultado.fecha_inasistencia == nueva_fecha
    assert resultado.veces_editado == 1


def test_actualizar_ignora_campos_no_permitidos(db):
    preparar_dependencias(db)

    crear_justificativo(
        db,
        crear_justificativo_prueba(id_justificativo="JUST-005")
    )

    resultado = actualizar_justificativo(
        db,
        "JUST-005",
        {
            "rut_estudiante": "11111111-1",
            "id_curso": "OTRO-CURSO",
            "estado": EstadoJustificativo.ACEPTADO
        }
    )

    assert resultado.rut_estudiante == "20123554-5"
    assert resultado.id_curso == "CRS-INF1101"
    assert resultado.estado == EstadoJustificativo.PENDIENTE


def test_actualizar_ignora_valores_none(db):
    preparar_dependencias(db)

    crear_justificativo(
        db,
        crear_justificativo_prueba(id_justificativo="JUST-006")
    )

    resultado = actualizar_justificativo(
        db,
        "JUST-006",
        {"motivo": None}
    )

    assert resultado.motivo == "Problema de salud que impidio asistir"


def test_actualizar_justificativo_inexistente(db):
    resultado = actualizar_justificativo(
        db,
        "NO-EXISTE",
        {"motivo": "Nuevo motivo de inasistencia"}
    )

    assert resultado is None


def test_eliminar_justificativo_existente(db):
    preparar_dependencias(db)

    crear_justificativo(
        db,
        crear_justificativo_prueba(id_justificativo="JUST-007")
    )

    resultado = eliminar_justificativo(db, "JUST-007")

    assert resultado is True
    assert obtener_justificativo_por_id(db, "JUST-007") is None


def test_eliminar_justificativo_inexistente(db):
    resultado = eliminar_justificativo(db, "NO-EXISTE")

    assert resultado is False


def test_consultar_pagina_con_filtros(db):
    preparar_dependencias(db)

    crear_justificativo(
        db,
        crear_justificativo_prueba(
            id_justificativo="JUST-008",
            tipo_inasistencia=TipoInasistencia.EVALUACION,
            estado=EstadoJustificativo.ACEPTADO
        )
    )

    crear_justificativo(
        db,
        crear_justificativo_prueba(
            id_justificativo="JUST-009"
        )
    )

    items, total = consultar_pagina(
        db,
        id_curso="CRS-INF1101",
        estado=EstadoJustificativo.ACEPTADO,
        tipo=TipoInasistencia.EVALUACION,
        ordenar_por="fecha_inasistencia",
        direccion="desc",
        pagina=1,
        limite=10
    )

    assert total == 1
    assert len(items) == 1
    assert items[0].id_justificativo == "JUST-008"


def test_consultar_pagina_sin_filtros(db):
    preparar_dependencias(db)

    crear_justificativo(
        db,
        crear_justificativo_prueba(id_justificativo="JUST-010")
    )

    crear_justificativo(
        db,
        crear_justificativo_prueba(id_justificativo="JUST-011")
    )

    items, total = consultar_pagina(
        db,
        id_curso=None,
        estado=None,
        tipo=None,
        ordenar_por="id_justificativo",
        direccion="asc",
        pagina=1,
        limite=10
    )

    assert total == 2
    assert len(items) == 2


def test_consultar_pagina_respeta_limite(db):
    preparar_dependencias(db)

    crear_justificativo(
        db,
        crear_justificativo_prueba(id_justificativo="JUST-012")
    )

    crear_justificativo(
        db,
        crear_justificativo_prueba(id_justificativo="JUST-013")
    )

    items, total = consultar_pagina(
        db,
        None,
        None,
        None,
        "id_justificativo",
        "asc",
        1,
        1
    )

    assert total == 2
    assert len(items) == 1


def test_consultar_pagina_rechaza_ordenamiento_invalido(db):
    with pytest.raises(ValueError, match="Orden no permitido"):
        consultar_pagina(
            db,
            None,
            None,
            None,
            "rut_estudiante",
            "asc",
            1,
            10
        )


def test_consultar_pagina_rechaza_direccion_invalida(db):
    with pytest.raises(ValueError, match="Orden no permitido"):
        consultar_pagina(
            db,
            None,
            None,
            None,
            "id_justificativo",
            "diagonal",
            1,
            10
        )


def test_rollback_si_falla_la_creacion():
    db = MagicMock()
    db.add.side_effect = SQLAlchemyError("Error de persistencia")

    with pytest.raises(SQLAlchemyError, match="Error de persistencia"):
        crear_justificativo(db, crear_justificativo_prueba())

    db.rollback.assert_called_once()


def test_rollback_si_falla_la_actualizacion():
    db = MagicMock()

    actual = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = actual
    db.commit.side_effect = SQLAlchemyError("Error al actualizar")

    with pytest.raises(SQLAlchemyError, match="Error al actualizar"):
        actualizar_justificativo(
            db,
            "JUST-014",
            {"motivo": "Nuevo motivo de inasistencia"}
        )

    db.rollback.assert_called_once()


def test_rollback_si_falla_la_eliminacion():
    db = MagicMock()

    actual = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = actual
    db.commit.side_effect = SQLAlchemyError("Error al eliminar")

    with pytest.raises(SQLAlchemyError, match="Error al eliminar"):
        eliminar_justificativo(db, "JUST-015")

    db.rollback.assert_called_once()
