
from unittest.mock import MagicMock

import pytest

from app.domain.errores import ErrorAplicacion
from app.services.estudiante_service import EstudianteService


def test_rechazar_rut_invalido_en_servicio():
    repository = MagicMock()
    service = EstudianteService(repository)

    with pytest.raises(ErrorAplicacion) as exc:
        service.obtener("201235545")

    assert exc.value.status_code == 422
    repository.obtener_por_id.assert_not_called()


def test_listar_estudiantes():
    repository = MagicMock()
    estudiantes = []

    repository.listar.return_value = estudiantes

    service = EstudianteService(repository)

    resultado = service.listar()

    assert resultado == estudiantes
    repository.listar.assert_called_once()
