
import pytest

from app.infrastructure.security.refresh_tokens import (
    generar_refresh_token,
    hash_refresh_token,
    verificar_refresh_token,
)


def test_generar_refresh_token():
    token = generar_refresh_token()

    assert isinstance(token, str)
    assert len(token) > 50


def test_generar_refresh_tokens_diferentes():
    token1 = generar_refresh_token()
    token2 = generar_refresh_token()

    assert token1 != token2


def test_generar_hash_correctamente():
    token = generar_refresh_token()

    resultado = hash_refresh_token(token)

    assert isinstance(resultado, str)
    assert len(resultado) == 64
    assert resultado != token
    assert all(
    caracter in "0123456789abcdef"
    for caracter in resultado
)


def test_mismo_token_genera_mismo_hash():
    token = generar_refresh_token()

    hash1 = hash_refresh_token(token)
    hash2 = hash_refresh_token(token)

    assert hash1 == hash2


def test_verificar_refresh_token_correctamente():
    token = generar_refresh_token()
    hash_guardado = hash_refresh_token(token)

    assert verificar_refresh_token(token, hash_guardado) is True


def test_rechazar_refresh_token_incorrecto():
    token = generar_refresh_token()
    otro_token = generar_refresh_token()

    hash_guardado = hash_refresh_token(token)

    assert verificar_refresh_token(otro_token, hash_guardado) is False


def test_rechazar_token_vacio():
    assert verificar_refresh_token("", "hash_guardado") is False


def test_rechazar_hash_vacio():
    token = generar_refresh_token()

    assert verificar_refresh_token(token, "") is False


def test_rechazar_hash_con_token_vacio():
    with pytest.raises(ValueError):
        hash_refresh_token("")


def test_rechazar_token_none():
    assert verificar_refresh_token(None, "hash_guardado") is False
@pytest.mark.parametrize("token", [None, 123, [], {}])
def test_rechazar_tipos_invalidos_de_token(token):
    assert verificar_refresh_token(token, "hash_guardado") is False
@pytest.mark.parametrize("hash_guardado", [None, 123, [], {}])
def test_rechazar_tipos_invalidos_de_hash(hash_guardado):
    token = generar_refresh_token()

    assert verificar_refresh_token(token, hash_guardado) is False
