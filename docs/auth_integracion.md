# Avance de Macarena: contrato de autenticación e integración pendiente

## Estado real

Rama local: feat/auth-endpoints, sobre el avance 7702b23. No se alteraron main,
usuarios semilla, credenciales existentes, puertos, Docker ni Kubero. No se realizó
commit, push o merge de este avance.

Se implementaron DTO, siete endpoints, servicios y dependencias por interfaces.
**Todavía no son un sistema de autenticación operativo contra la base de datos.**
No hay implementación duplicada de modelos, migraciones, JWT ni refresh: esas piezas
siguen siendo de Sofía/Alexis. Sin adaptadores conectados las operaciones dependientes
responden 503 AUTH_NOT_CONFIGURED y no emiten tokens ni crean cuentas simuladas.
GET /auth/me sin credencial devuelve 401.

## Archivos y responsabilidades

| Archivo | Responsabilidad |
|---|---|
| app/schemas/auth_dto.py | Entrada estricta, secretos con SecretStr, salida pública sin hashes |
| app/routers/auth.py | HTTP, respuestas tipadas y documentación OpenAPI |
| app/services/auth_service.py | Registro, login, usuario actual, refresh, logout y recuperación |
| app/services/auth_contracts.py | Puertos tipados que deben implementar los adaptadores |
| app/presentation/auth_dependencies.py | Fábrica del servicio, Bearer, usuario actual y require_roles |
| app/presentation/auth_transport.py | Cookies, comprobación de origen y CSRF |
| app/domain/auth_errors.py | Errores propios traducidos globalmente a HTTP |
| tests/unit/test_auth_service.py | Coordinación de los casos de uso con dobles explícitos |
| tests/unit/test_auth_http_contract.py | Contrato HTTP con dobles, NO integración real |

Se conservaron PasswordSecurity (Argon2id), validate_password y LoginPolicy del
avance anterior. Aplicación consume un puerto PasswordGateway, sin importar el
framework ni la implementación concreta de hashing.

## Contrato HTTP propuesto

Estos nombres son la propuesta de la capa HTTP de Macarena y deben coordinarse con
el equipo. No presuponen los nombres físicos del modelo Usuario.

| Método y ruta | Entrada | Éxito |
|---|---|---|
| POST /auth/registro | email, password | 201 con usuario público |
| POST /auth/login | email, password | 200 con access y cookies |
| GET /auth/me | Authorization: Bearer ACCESS | 200 con usuario público |
| POST /auth/refresh | Cookies y X-CSRF-Token, sin JSON | 200 con nuevo access y cookies rotadas |
| POST /auth/logout | Cookies y X-CSRF-Token, sin JSON | 204 sin cuerpo |
| POST /auth/recuperacion | email | 200 genérico |
| POST /auth/restablecer | token, nueva_password | 200 y eliminación de cookies |

Éxitos conservan success/data/error/message. Los errores conservan
error.code/message/details. Se documentan 400/401/403/409/422 y 503 de integración.
401 incluye WWW-Authenticate: Bearer. DTO rechaza rol, password_hash e ID de cuenta
en recuperación: la cuenta objetivo se obtiene solo del permiso validado.
Se exige la política mínima de 12 caracteres en registro/reset; una contraseña corta
en login se trata como credencial incorrecta, no se cambia la política retrospectivamente.
Los datos de entrada secretos no se reflejan en errores públicos de validación.

## Cookies y navegador

- Access en JSON para usar como Bearer, nunca se guarda como refresh.
- Refresh opaco en cookie refresh_token HttpOnly, SameSite=strict, ruta /auth.
- Cookie auth_csrf legible en / para que el frontend envíe X-CSRF-Token con el mismo
  valor al renovar o cerrar sesión. Se comprueba con comparación constante.
- Cada login/renovación rota el valor CSRF. Las respuestas de sesión usan no-store.
- Cookie Secure por defecto. AUTH_COOKIE_SECURE=false únicamente sirve para
  desarrollo HTTP local controlado; el entorno HTTPS debe conservar true.
- Se rechaza Origin ajeno salvo lista explícita AUTH_ALLOWED_ORIGINS. La opción
  no activa CORS: si el equipo integra un frontend de otro origen, debe configurar
  CORS con credenciales y orígenes explícitos de forma coordinada. No se añadió
  una configuración global CORS permisiva.
- Clientes no navegador también deben gestionar ambas cookies y X-CSRF-Token.
- No hay claves JWT ficticias, usuarios preconfigurados ni firmas de prueba en producción.

## Acuerdo requerido con Sofía

AuthRepository recibe la misma sesión SQLAlchemy de la petición. Sus métodos y
tipos están en auth_contracts.py; un adaptador debe convertir ORM a AuthUser:

- id_usuario/email/rol/activo/password_hash y token_version son nombres del puerto
  interno, no columnas inventadas en el modelo definitivo. Confirmar su mapeo.
- transaction() confirma al salir normalmente y revierte en excepción. El adaptador
  maneja la transacción de la petición sin commits internos en cada método.
- create_user(email, hash) asigna un perfil permitido del lado servidor y garantiza
  unicidad; traduce conflictos concurrentes a DuplicateIdentity.
- get_login_state/save_login_state persisten el contador incluso para identificadores
  inexistentes, aplican limpieza/TTL para evitar crecimiento sin límites y serializan
  intentos concurrentes. for_update no puede ser solo decorativo.
- replace_password_and_invalidate cambia hash e incrementa la versión o mecanismo
  equivalente que current_user pueda comprobar para invalidar access anteriores.
- Todos los tiempos se normalizan a UTC con zona horaria.

Los intentos fallidos se confirman antes de emitir 401. Lanzar el error dentro de
la transacción borraría el contador con rollback; los tests comprueban esta diferencia.

## Acuerdo requerido con Alexis

TokenGateway es un adaptador sobre SUS funciones, no una segunda implementación:

- issue_session(user) devuelve SessionTokens y persiste el refresh usando la sesión
  de la petición. El access incluye versión de cuenta equivalente al contrato.
- validate_access valida firma, algoritmo permitido, sub, exp, propósito y requisitos
  de claims y traduce token inválido a TokenRejected. El servicio contrasta la versión
  con la cuenta persistida y toma el rol actual de esa cuenta.
- rotate_refresh bloquea y valida la fila (hash, expiración, estado y cuenta), marca
  usado_en, inserta el reemplazo y enlaza reemplazado_por_id de forma atómica.
- Si detecta reutilización, revoca toda la familia y DEVUELVE
  RefreshOutcome(reused=True). No lanzar antes del commit: eso desharía la revocación.
  El servicio confirma y solo después responde 401.
- revoke_refresh_family revoca la sesión al hacer logout; no basta borrar la cookie.
- request_recovery(user_o_None, identifier=...) controla solicitudes repetidas para
  todos los identificadores y ofrece la misma respuesta exista o no la cuenta.
  Encola/entrega por el canal independiente acordado sin exponer JWT en esta respuesta.
  Debe coordinar la entrega con el commit para no enviar permisos que luego se reviertan.
- consume_recovery valida firma/algoritmo/sub/exp/propósito/uso y consume el permiso
  con bloqueo transaccional. Devuelve el usuario del token, sin aceptar ID libre.
- revoke_all_sessions invalida todos los refresh y permisos de recuperación pendientes.
  Junto con el cambio de versión del usuario impide reutilizar access previos.

Se respeta la estructura RefreshTokenModel enviada por el equipo:
id_refresh_token, id_usuario, id_familia, token_hash, creado_en, expira_en, usado_en,
revocado_en y reemplazado_por_id. No se crearon ni se renombraron esos campos.

## Conexión en el ensamblaje, cuando existan adaptadores

La dependencia busca app.state.auth_service_factory. El ensamblaje deberá asignar
una función que reciba la Session de get_db y devuelva AuthService construido con
AuthRepository real, TokenGateway real y PasswordSecurity. Ambos adaptadores deben
usar la MISMA sesión y respetar la frontera transaccional. No registrar los dobles
de tests/unit como fábrica real.

Sofía puede consumir get_current_user y require_roles para proteger routers de negocio.
En este avance no se modificó su política de permisos ni se protegieron sus endpoints
por cuenta propia. Login/me no equivalen a protección de todas las rutas.

## Pruebas y cobertura

```powershell
uv pip install --python .venv\Scripts\python.exe -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest tests --cov=app --cov-report=term-missing --cov-report=html:reports/coverage --cov-report=json:reports/coverage.json --cov-fail-under=85
Start-Process .\reports\coverage\index.html
```

pytest-cov queda incluido en requirements-dev.txt. El informe se calcula sobre app
completa, sin exclusiones nuevas para elevar el porcentaje. .coverage y reports se
ignoran en Git para no subir archivos locales con rutas del equipo.

Los tests nuevos usan dobles explícitos de repositorio y tokens. Verifican
coordinación, rollback/commit, códigos, DTO, cookies y CSRF. NO certifican firma
JWT, comportamiento del ORM de seguridad, almacenamiento de refresh en PostgreSQL,
entrega de correo ni E2E. Su ubicación tests/unit/ lo deja explícito.

Pendiente de integración real: fixtures de Alexis con migraciones y base aislada,
todos los endpoints contra adaptadores reales, escenarios de JWT alterado/vencido,
rotación concurrente, reutilización persistida, recuperación de uso único y sesiones
previas, y los tres E2E HTTP de la pauta. Superar 85% de líneas no sustituye esas pruebas.

## Resultado de esta revisión local

- 90 pruebas aprobadas, sin fallos.
- Cobertura de líneas de app: 93,30% (1337 de 1433 líneas ejecutables), con
  59 archivos considerados e inclusión de módulos de paquetes sin __init__.py.
- El comando con --cov-fail-under=85 terminó correctamente.
- Reportes locales: reports/coverage/index.html y reports/coverage.json.
- Este resultado corresponde al árbol de trabajo de feat/auth-endpoints posterior
  a 7702b23. Los cambios nuevos todavía no tienen commit ni se han subido.
- Una cobertura superior a 85% no certifica los modelos de seguridad, JWT,
  PostgreSQL ni E2E que aún deben integrarse. Medir de nuevo tras cada integración.
