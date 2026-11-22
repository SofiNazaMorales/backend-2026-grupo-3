from datetime import date, timedelta
from app.domain.justificativo import Justificativo
from app.domain.enums import EstadoJustificativo
import pytest
from pydantic import ValidationError

from app.domain import TipoInasistencia
from app.schemas.justificativo_dto import JustificativoCreateDTO as JustificacionCreate


def test_crear_justificacion_valida():
    justificacion = JustificacionCreate(
        rut_estudiante="20.123.554-5",
        id_curso="CRS-INF1101",
        fecha_inasistencia=date.today(),
        tipo_inasistencia=TipoInasistencia.CLASE,
        motivo="Cita medica de urgencia"
    )

    assert justificacion.rut_estudiante == "20.123.554-5"
    assert justificacion.id_curso == "CRS-INF1101"
    assert justificacion.fecha_inasistencia == date.today()
    assert justificacion.tipo_inasistencia == TipoInasistencia.CLASE
    assert justificacion.motivo == "Cita medica de urgencia"


def test_aceptar_fecha_pasada():
    fecha_pasada = date.today() - timedelta(days=1)

    justificacion = JustificacionCreate(
        rut_estudiante="20.123.554-5",
        id_curso="CRS-INF1101",
        fecha_inasistencia=fecha_pasada,
        tipo_inasistencia=TipoInasistencia.CLASE,
        motivo="Problema de salud"
    )

    assert justificacion.fecha_inasistencia == fecha_pasada


def test_rechazar_fecha_futura():
    fecha_futura = date.today() + timedelta(days=1)

    with pytest.raises(ValidationError):
        JustificacionCreate(
            rut_estudiante="20.123.554-5",
            id_curso="CRS-INF1101",
            fecha_inasistencia=fecha_futura,
            tipo_inasistencia=TipoInasistencia.CLASE,
            motivo="Problema de salud"
        )


def test_rechazar_motivo_muy_corto():
    with pytest.raises(ValidationError):
        JustificacionCreate(
            rut_estudiante="20.123.554-5",
            id_curso="CRS-INF1101",
            fecha_inasistencia=date.today(),
            tipo_inasistencia=TipoInasistencia.CLASE,
            motivo="Mal"
        )


def test_rechazar_tipo_inasistencia_invalido():
    with pytest.raises(ValidationError):
        JustificacionCreate(
            rut_estudiante="20.123.554-5",
            id_curso="CRS-INF1101",
            fecha_inasistencia=date.today(),
            tipo_inasistencia="Vacaciones",
            motivo="Motivo utilizado para realizar la prueba"
        )


def test_crear_justificacion_evaluacion():
    justificacion = JustificacionCreate(
        rut_estudiante="20.123.554-5",
        id_curso="CRS-INF1108",
        fecha_inasistencia=date.today(),
        tipo_inasistencia=TipoInasistencia.EVALUACION,
        motivo="No pudo asistir a la evaluacion"
    )

    assert justificacion.tipo_inasistencia == TipoInasistencia.EVALUACION

def crear_justificativo_dominio(**cambios):
    datos = {
        "id_justificativo": None,
        "rut_estudiante": "20.123.554-5",
        "id_curso": "CRS-INF1101",
        "fecha_inasistencia": date.today(),
        "tipo_inasistencia": TipoInasistencia.CLASE,
        "motivo": "Problema de salud que impidio asistir"
    }
    datos.update(cambios)
    return Justificativo(**datos)


def test_normalizar_datos_justificativo():
    justificativo = crear_justificativo_dominio(
        rut_estudiante=" 20.123.554-5 ",
        id_curso=" crs-inf1101 "
    )

    assert justificativo.rut_estudiante == "20.123.554-5"
    assert justificativo.id_curso == "CRS-INF1101"


def test_rechazar_motivo_vacio_en_dominio():
    with pytest.raises(ValueError, match="motivo"):
        crear_justificativo_dominio(motivo="   ")


def test_rechazar_motivo_corto_en_dominio():
    with pytest.raises(ValueError, match="motivo"):
        crear_justificativo_dominio(motivo="Muy corto")


def test_rechazar_fecha_futura_en_dominio():
    fecha_futura = date.today() + timedelta(days=1)

    with pytest.raises(ValueError, match="fecha"):
        crear_justificativo_dominio(
            fecha_inasistencia=fecha_futura
        )


def test_aceptar_justificativo():
    justificativo = crear_justificativo_dominio()

    justificativo.aceptar()

    assert justificativo.estado == EstadoJustificativo.ACEPTADO


def test_rechazar_justificativo():
    justificativo = crear_justificativo_dominio()

    justificativo.rechazar()

    assert justificativo.estado == EstadoJustificativo.RECHAZADO


def test_no_aceptar_justificativo_rechazado():
    justificativo = crear_justificativo_dominio()
    justificativo.rechazar()

    with pytest.raises(ValueError, match="rechazado"):
        justificativo.aceptar()

    assert justificativo.estado == EstadoJustificativo.RECHAZADO
