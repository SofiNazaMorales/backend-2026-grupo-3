
from datetime import date, timedelta

import pytest

from app.domain.enums import TipoInasistencia
from app.services.servicios import (
    ReglaDeNegocioError,
    crear_justificativo,
    editar_justificativo,
)


def test_rechazar_fecha_futura_al_crear_justificativo():
    datos = {
        "rut_estudiante": "20.123.554-5",
        "id_curso": "CRS-INF1101",
        "fecha_inasistencia": date.today() + timedelta(days=1),
        "tipo_inasistencia": TipoInasistencia.CLASE,
        "motivo": "Problema de salud que impidio asistir",
    }

    with pytest.raises(ReglaDeNegocioError) as error:
        crear_justificativo(None, datos)

    assert error.value.code == "INVALID_DATE"


def test_rechazar_edicion_de_justificativo_inexistente(monkeypatch):
    def justificativo_inexistente(*args, **kwargs):
        return None

    monkeypatch.setattr(
        "app.services.servicios.repo.obtener_justificativo_por_id",
        justificativo_inexistente,
    )

    with pytest.raises(ReglaDeNegocioError) as error:
        editar_justificativo(None, "ID-INEXISTENTE", {})

    assert error.value.code == "NOT_FOUND"
