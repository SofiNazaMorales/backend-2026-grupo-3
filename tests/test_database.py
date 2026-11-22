
from unittest.mock import MagicMock

from app.infrastructure import database


def test_get_db_entrega_sesion(monkeypatch):
    sesion = MagicMock()
    contexto = MagicMock()
    contexto.__enter__.return_value = sesion

    monkeypatch.setattr(
        database,
        "SessionLocal",
        lambda: contexto
    )

    generador = database.get_db()

    resultado = next(generador)

    assert resultado is sesion

    try:
        next(generador)
    except StopIteration:
        pass

    sesion.rollback.assert_not_called()
    contexto.__exit__.assert_called_once()


def test_get_db_hace_rollback_si_ocurre_error(monkeypatch):
    sesion = MagicMock()
    contexto = MagicMock()
    contexto.__enter__.return_value = sesion

    monkeypatch.setattr(
        database,
        "SessionLocal",
        lambda: contexto
    )

    generador = database.get_db()

    resultado = next(generador)

    assert resultado is sesion

    error = RuntimeError("Error de prueba")

    try:
        generador.throw(error)
        assert False, "Se esperaba que la excepción fuera propagada"
    except RuntimeError as exc:
        assert exc is error

    sesion.rollback.assert_called_once()
    contexto.__exit__.assert_called_once()
