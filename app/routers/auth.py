from fastapi import APIRouter, Depends, Request, Response

from app.presentation.auth_dependencies import get_auth_service, get_current_user
from app.presentation.auth_transport import (
    CookieSettings, clear_session, read_refresh, verify_origin, write_session,
)
from app.respuestas import envelope
from app.schemas.auth_dto import (
    AccessTokenDTO, AuthErrorDTO, AuthResponseDTO, LoginDTO, MensajeAuthDTO,
    RegistroDTO, RestablecerDTO, SolicitarRecuperacionDTO, UsuarioPublicoDTO,
)
from app.services.auth_contracts import AuthUser
from app.services.auth_service import AuthService

router = APIRouter(prefix="/auth", tags=["AutenticaciÃ³n"], responses={
    400: {"model": AuthErrorDTO, "description": "Regla de negocio o recuperaciÃ³n invÃ¡lida"},
    401: {"model": AuthErrorDTO, "description": "Credencial ausente o invÃ¡lida", "headers": {"WWW-Authenticate": {"schema": {"type": "string"}}}},
    403: {"model": AuthErrorDTO, "description": "Permiso u origen/CSRF rechazado"},
    409: {"model": AuthErrorDTO, "description": "Identificador duplicado"},
    422: {"model": AuthErrorDTO, "description": "Datos invÃ¡lidos"},
    503: {"model": AuthErrorDTO, "description": "Adaptadores de autenticaciÃ³n aÃºn no conectados"},
})


@router.post("/registro", status_code=201, response_model=AuthResponseDTO[UsuarioPublicoDTO],
             summary="Registrar una cuenta", description="PolÃ­tica mÃ­nima de 12 caracteres. El servidor asigna el rol, nunca el cliente.")
def registro(payload: RegistroDTO, request: Request, response: Response,
             service: AuthService = Depends(get_auth_service)):
    verify_origin(request, CookieSettings.from_env())
    response.headers["Cache-Control"] = "no-store"
    user = service.register(
        payload.nombre,
        str(payload.email),
        payload.password.get_secret_value(),
    )
    return envelope(True, user, message="Cuenta registrada correctamente")


@router.post("/login", response_model=AuthResponseDTO[AccessTokenDTO],
             summary="Iniciar sesiÃ³n", description="Devuelve access Bearer y establece refresh HttpOnly. Rechazos genÃ©ricos y lÃ­mite de intentos.")
def login(payload: LoginDTO, request: Request, response: Response,
          service: AuthService = Depends(get_auth_service)):
    settings = CookieSettings.from_env()
    verify_origin(request, settings)
    tokens = service.login(str(payload.email), payload.password.get_secret_value())
    write_session(response, tokens, settings)
    return envelope(True, AccessTokenDTO(access_token=tokens.access_token, expires_in=tokens.expires_in), message="SesiÃ³n iniciada")


@router.get("/me", response_model=AuthResponseDTO[UsuarioPublicoDTO], summary="Consultar usuario actual",
            description="Valida access y estado/versiÃ³n actual de la cuenta. No devuelve hashes.")
def me(response: Response, user: AuthUser = Depends(get_current_user)):
    response.headers["Cache-Control"] = "no-store"
    return envelope(True, user, message="Usuario autenticado")


@router.post("/refresh", response_model=AuthResponseDTO[AccessTokenDTO], summary="Renovar sesiÃ³n",
             description="Requiere cookies refresh_token y auth_csrf, y cabecera X-CSRF-Token. Rota el refresh en una transacciÃ³n.")
def refresh(request: Request, response: Response, service: AuthService = Depends(get_auth_service)):
    settings = CookieSettings.from_env()
    tokens = service.refresh(read_refresh(request, settings))
    write_session(response, tokens, settings)
    return envelope(True, AccessTokenDTO(access_token=tokens.access_token, expires_in=tokens.expires_in), message="SesiÃ³n renovada")


@router.post("/logout", status_code=204, summary="Cerrar sesiÃ³n",
             description="Revoca la familia de refresh mediante el gateway y elimina cookies. No basta con borrarlas.")
def logout(request: Request, service: AuthService = Depends(get_auth_service)):
    settings = CookieSettings.from_env()
    service.logout(read_refresh(request, settings))
    response = Response(status_code=204)
    clear_session(response, settings)
    return response


@router.post("/recuperacion", response_model=AuthResponseDTO[MensajeAuthDTO], summary="Solicitar recuperaciÃ³n",
             description="Misma respuesta exista o no la cuenta. El gateway debe limitar y entregar por el canal de prueba configurado.")
def recuperacion(payload: SolicitarRecuperacionDTO, request: Request, response: Response,
                 service: AuthService = Depends(get_auth_service)):
    verify_origin(request, CookieSettings.from_env())
    service.request_recovery(str(payload.email))
    response.headers["Cache-Control"] = "no-store"
    message = "Si la cuenta permite recuperaciÃ³n, recibirÃ¡ las instrucciones"
    return envelope(True, MensajeAuthDTO(mensaje=message), message=message)


@router.post("/restablecer", response_model=AuthResponseDTO[MensajeAuthDTO], summary="Restablecer contraseÃ±a",
             description="JWT exclusivo y de un solo uso. Invalida sesiones anteriores; la cuenta se obtiene del token.")
def restablecer(payload: RestablecerDTO, request: Request, response: Response,
                service: AuthService = Depends(get_auth_service)):
    settings = CookieSettings.from_env()
    verify_origin(request, settings)
    service.reset_password(payload.token.get_secret_value(), payload.nueva_password.get_secret_value())
    clear_session(response, settings)
    return envelope(True, MensajeAuthDTO(mensaje="ContraseÃ±a actualizada. Inicie sesiÃ³n nuevamente"), message="ContraseÃ±a restablecida")


_examples = {
    "/auth/registro": {"nombre": "Alexis Obreque","email": "demo@example.com","password": "Clave-de-ejemplo-123"},
    "/auth/login": {"email": "demo@example.com", "password": "Clave-de-ejemplo-123"},
    "/auth/recuperacion": {"email": "demo@example.com"},
    "/auth/restablecer": {"token": "JWT_DE_RECUPERACION_DE_PRUEBA", "nueva_password": "Clave-nueva-de-ejemplo-456"},
}
for _route in router.routes:
    if _route.path in _examples:
        _route.openapi_extra = {"requestBody": {"content": {"application/json": {"example": _examples[_route.path]}}}}

    elif _route.path in {"/auth/refresh", "/auth/logout"}:
        _route.openapi_extra = {"parameters": [
            {"name": "refresh_token", "in": "cookie", "required": True,
             "description": "Refresh opaco, enviado en cookie HttpOnly", "schema": {"type": "string"}},
            {"name": "auth_csrf", "in": "cookie", "required": True,
             "description": "Valor anti-CSRF legible por el frontend", "schema": {"type": "string"}},
            {"name": "X-CSRF-Token", "in": "header", "required": True,
             "description": "Debe coincidir con auth_csrf", "schema": {"type": "string"}},
        ]}
