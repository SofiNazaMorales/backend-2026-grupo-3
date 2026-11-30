
from sqlalchemy import select
from uuid import UUID
from app.infrastructure.auth_factory import crear_auth_service
from app.infrastructure.models.refresh_token_model import RefreshTokenModel
from app.infrastructure.security.refresh_tokens import hash_refresh_token


def test_refresh_rota_token_y_conserva_familia(db):
    # Arrange: crear servicio y usuario.
    auth_service = crear_auth_service(db)

    email = "rotacion.auth@example.com"
    password = "ClaveSegura2026!"

    auth_service.register(
        nombre="Usuario de Rotacion",
        email=email,
        password=password,
    )

    tokens_iniciales = auth_service.login(email, password)

    # Act: utilizar el refresh token para obtener uno nuevo.
    tokens_nuevos = auth_service.refresh(
        tokens_iniciales.refresh_token
    )

    # Consultar ambos registros por sus respectivos hashes.
    registro_anterior = db.scalar(
        select(RefreshTokenModel).where(
            RefreshTokenModel.token_hash
            == hash_refresh_token(tokens_iniciales.refresh_token)
        )
    )

    registro_nuevo = db.scalar(
        select(RefreshTokenModel).where(
            RefreshTokenModel.token_hash
            == hash_refresh_token(tokens_nuevos.refresh_token)
        )
    )

    # Assert: se generó un refresh token diferente.
    assert tokens_nuevos.refresh_token
    assert tokens_nuevos.refresh_token != tokens_iniciales.refresh_token

    # Assert: ambos registros existen.
    assert registro_anterior is not None
    assert registro_nuevo is not None

    # Assert: el token anterior fue consumido.
    assert registro_anterior.usado_en is not None

    # Assert: el anterior apunta al nuevo.
    assert (
        registro_anterior.reemplazado_por_id
        == registro_nuevo.id_refresh_token
    )

    # Assert: ambos pertenecen a la misma familia.
    assert registro_anterior.id_familia == registro_nuevo.id_familia

    # Assert: el nuevo todavía no fue utilizado.
    assert registro_nuevo.usado_en is None
    assert registro_nuevo.revocado_en is None

def test_login_emite_tokens_y_persiste_hash_refresh(db):
    # Arrange: construir el servicio con adaptadores reales.
    auth_service = crear_auth_service(db)

    email = "integracion.auth@example.com"
    password = "ClaveSegura2026!"

    auth_service.register(
        nombre="Usuario de Integracion",
        email=email,
        password=password,
    )

    # Act: iniciar sesión.
    tokens = auth_service.login(email, password)

    # Consultar el refresh token persistido.
    registros = db.scalars(
        select(RefreshTokenModel).where(
            RefreshTokenModel.id_usuario == UUID(tokens.id_usuario)
        )
    ).all()
    # Assert: se emitieron ambos tokens.
    assert tokens.access_token
    assert tokens.refresh_token
    assert tokens.id_usuario

    # Assert: existe un único refresh token persistido.
    assert len(registros) == 1

    registro = registros[0]

    # Assert: se almacena el hash, nunca el token original.
    assert registro.token_hash != tokens.refresh_token
    assert registro.token_hash == hash_refresh_token(tokens.refresh_token)

    # Assert: pertenece al usuario que inició sesión.
    assert str(registro.id_usuario) == tokens.id_usuario

    # Assert: pertenece a una familia de tokens.
    assert registro.id_familia is not None
    assert registro.expira_en is not None

def test_reutilizar_refresh_anterior_revoca_toda_la_familia(db):
    # Arrange: crear servicio, usuario e iniciar sesión.
    auth_service = crear_auth_service(db)

    email = "reutilizacion.auth@example.com"
    password = "ClaveSegura2026!"

    auth_service.register(
        nombre="Usuario de Reutilizacion",
        email=email,
        password=password,
    )

    tokens_iniciales = auth_service.login(email, password)

    # Primera rotación: A -> B.
    tokens_nuevos = auth_service.refresh(
        tokens_iniciales.refresh_token
    )

    # Act: intentar reutilizar el token A.
    from app.domain.auth_errors import AuthError

    try:
        auth_service.refresh(tokens_iniciales.refresh_token)
        assert False, "Se esperaba rechazar el refresh token reutilizado"
    except AuthError as error:
        assert error.status_code == 401

    # Consultar todos los tokens de la familia.
    registros = db.scalars(
        select(RefreshTokenModel).where(
            RefreshTokenModel.id_familia
            == db.scalar(
                select(RefreshTokenModel.id_familia).where(
                    RefreshTokenModel.token_hash
                    == hash_refresh_token(tokens_iniciales.refresh_token)
                )
            )
        )
    ).all()

    # Assert: deben existir los dos tokens.
    assert len(registros) == 2

    # Assert: todos deben estar revocados.
    assert all(
        registro.revocado_en is not None
        for registro in registros
    )

def test_logout_revoca_toda_la_familia(db):
    # Arrange: crear servicio y usuario.
    auth_service = crear_auth_service(db)

    email = "logout.auth@example.com"
    password = "ClaveSegura2026!"

    auth_service.register(
        nombre="Usuario de Logout",
        email=email,
        password=password,
    )

    tokens_iniciales = auth_service.login(email, password)

    # Crear un segundo token dentro de la misma familia.
    tokens_nuevos = auth_service.refresh(
        tokens_iniciales.refresh_token
    )

    # Act: cerrar sesión usando el token actual.
    auth_service.logout(tokens_nuevos.refresh_token)

    # Consultar la familia completa.
    registros = db.scalars(
        select(RefreshTokenModel).where(
            RefreshTokenModel.id_familia
            == db.scalar(
                select(RefreshTokenModel.id_familia).where(
                    RefreshTokenModel.token_hash
                    == hash_refresh_token(tokens_iniciales.refresh_token)
                )
            )
        )
    ).all()

    # Assert: existen ambos registros.
    assert len(registros) == 2

    # Assert: toda la familia quedó revocada.
    assert all(
        registro.revocado_en is not None
        for registro in registros
    )

def test_revocar_una_familia_no_afecta_otra_sesion(db):
    # Arrange: crear usuario e iniciar dos sesiones independientes.
    auth_service = crear_auth_service(db)

    email = "sesiones.auth@example.com"
    password = "ClaveSegura2026!"

    auth_service.register(
        nombre="Usuario de Sesiones",
        email=email,
        password=password,
    )

    sesion_a = auth_service.login(email, password)
    sesion_b = auth_service.login(email, password)

    # Obtener los registros de ambas sesiones.
    registro_a = db.scalar(
        select(RefreshTokenModel).where(
            RefreshTokenModel.token_hash
            == hash_refresh_token(sesion_a.refresh_token)
        )
    )

    registro_b = db.scalar(
        select(RefreshTokenModel).where(
            RefreshTokenModel.token_hash
            == hash_refresh_token(sesion_b.refresh_token)
        )
    )

    assert registro_a is not None
    assert registro_b is not None

    # Las sesiones deben pertenecer a familias diferentes.
    assert registro_a.id_familia != registro_b.id_familia
    db.commit()
    # Act: cerrar solamente la sesión A.
    auth_service.logout(sesion_a.refresh_token)

    # Consultar nuevamente los registros.
    db.refresh(registro_a)
    db.refresh(registro_b)

    # Assert: la familia A quedó revocada.
    assert registro_a.revocado_en is not None

    # Assert: la familia B permanece activa.
    assert registro_b.revocado_en is None
from datetime import datetime, timedelta, timezone

import pytest

from app.domain.auth_errors import AuthError


def test_refresh_token_expirado_es_rechazado(db):
    # Arrange: crear usuario e iniciar sesión.
    auth_service = crear_auth_service(db)

    email = "expiracion.auth@example.com"
    password = "ClaveSegura2026!"

    auth_service.register(
        nombre="Usuario de Expiracion",
        email=email,
        password=password,
    )

    tokens = auth_service.login(email, password)

    # Buscar el registro del refresh token.
    registro = db.scalar(
        select(RefreshTokenModel).where(
            RefreshTokenModel.token_hash
            == hash_refresh_token(tokens.refresh_token)
        )
    )

    assert registro is not None

    # Simular que el refresh token ya expiró.
    registro.expira_en = datetime.now(timezone.utc) - timedelta(days=1)
    db.commit()

    # Act y Assert: la renovación debe rechazarse.
    with pytest.raises(AuthError) as error:
        auth_service.refresh(tokens.refresh_token)

    assert error.value.status_code == 401
def test_usuario_inactivo_no_puede_renovar_refresh_token(db):
    from app.domain.auth_errors import AuthError
    from app.infrastructure.models.usuario_model import UsuarioModel

    # Arrange: crear usuario e iniciar sesión.
    auth_service = crear_auth_service(db)

    email = "inactivo.auth@example.com"
    password = "ClaveSegura2026!"

    usuario = auth_service.register(
        nombre="Usuario Inactivo",
        email=email,
        password=password,
    )

    tokens = auth_service.login(email, password)

    # Desactivar al usuario directamente en PostgreSQL.
    registro_usuario = db.get(UsuarioModel, UUID(usuario.id_usuario))
    assert registro_usuario is not None

    registro_usuario.activo = False
    db.commit()

    # Act y Assert: no debe poder renovar su sesión.
    with pytest.raises(AuthError) as error:
        auth_service.refresh(tokens.refresh_token)

    assert error.value.status_code == 401

    # Comprobar que la sesión fue revocada.
    registro_token = db.scalar(
        select(RefreshTokenModel).where(
            RefreshTokenModel.token_hash
            == hash_refresh_token(tokens.refresh_token)
        )
    )

    assert registro_token is not None
    assert registro_token.revocado_en is not None