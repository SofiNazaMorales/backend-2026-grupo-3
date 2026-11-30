# AutenticaciÃ³n: integraciÃ³n de la parte de Macarena

## Estado y procedencia

Trabajo en `feat/auth-endpoints`, sin commit, push ni merge a main.
Se integraron desde `origin/feat/docker-setup` (cc18343, con implementaciÃ³n
e30928a de Alexis) los modelos, migraciones, repositorio SQLAlchemy, fÃ¡brica,
JWT, refresh y entrega SMTP necesarios para conectar las rutas ya preparadas.
No se modificaron Docker, Kubero, usuarios semilla, el archivo .env ni puertos.
Los cambios locales anteriores se respaldaron antes de integrar.

Macarena: rutas/DTO, coordinaciÃ³n de servicios, Argon2id, polÃ­tica de contraseÃ±a,
bloqueo de login y pruebas de integraciÃ³n HTTP. Alexis: implementaciÃ³n real de
tokens/adaptadores y sus pruebas. Los archivos integrados de Alexis aparecen
como nuevos respecto de esta rama; no representan trabajo reescrito desde cero.
Se adoptÃ³ su contrato real: `nombre` en registro y `token_version` en usuario/JWT.

## Rutas

| MÃ©todo | Ruta | Resultado |
|---|---|---|
| POST | /auth/registro | 201; contraseÃ±a >=12, rol estudiante asignado en servidor |
| POST | /auth/login | 200; access en JSON y refresh opaco en cookie HttpOnly |
| GET | /auth/me | 200; usuario activo y versiÃ³n del access vigentes |
| POST | /auth/refresh | 200; rotaciÃ³n y detecciÃ³n de reutilizaciÃ³n |
| POST | /auth/logout | 204; revocaciÃ³n de familia y eliminaciÃ³n de cookies |
| POST | /auth/recuperacion | 200 genÃ©rico para cuentas existentes o desconocidas |
| POST | /auth/restablecer | 200; clave nueva, consumo Ãºnico e invalidaciÃ³n de sesiones |

ValidaciÃ³n 422; duplicados 409; credenciales/tokens 401; origen/CSRF 403;
recuperaciÃ³n invÃ¡lida o misma contraseÃ±a 400. Cinco intentos de login fallidos
bloquean durante cinco minutos, dentro de una ventana de quince minutos.
Refresh y logout requieren cookie auth_csrf y cabecera X-CSRF-Token coincidentes.
Las cookies Secure se mantienen activas por defecto. Para pruebas exclusivamente
locales por HTTP se puede configurar AUTH_COOKIE_SECURE=false en el .env local;
en HTTPS debe mantenerse true. No enviar tokens ni claves a Git.

## Correcciones de esta integraciÃ³n

- Cambio de clave: consume tambiÃ©n los demÃ¡s permisos de recuperaciÃ³n pendientes,
  incrementa token_version y revoca todos los refresh anteriores en la misma transacciÃ³n.
- NormalizaciÃ³n UTC de fechas de intentos leÃ­das desde SQLite; evita error 500 al
  repetir un login fallido. PostgreSQL conserva su informaciÃ³n de zona horaria.
- MigraciÃ³n de autenticaciÃ³n usa CURRENT_TIMESTAMP, vÃ¡lido en SQLite y PostgreSQL.
- El rechazo de login se lanza despuÃ©s de confirmar el contador; reutilizaciÃ³n de
  refresh confirma la revocaciÃ³n antes de devolver 401.

## Pruebas reproducibles (PowerShell, desde la raÃ­z del repositorio)

```powershell
.\.venv\Scripts\python.exe -m pytest tests/integration/test_auth_endpoints.py -q
.\.venv\Scripts\python.exe -m pytest tests --cov=app --cov-report=term-missing --cov-report=html --cov-report=json -q
```

Las seis pruebas nuevas cubren las siete rutas usando HTTP TestClient, Argon2id,
JWT y repositorio reales. Cada prueba recibe una base SQLite en un directorio
temporal, creada mediante `alembic upgrade head`, sesiones reales por peticiÃ³n
y limpieza automÃ¡tica. No se sustituye la base por mocks. Solo la entrega del
correo se sustituye por un buzÃ³n capturado, para inspeccionar el enlace sin SMTP externo.
Son pruebas de integraciÃ³n; no son E2E contra un proceso HTTP externo.

La cobertura se calcula sobre app, incluidos los paquetes sin __init__.py, con
umbral 85 en .coveragerc. El informe navegable queda en reports/coverage/index.html.
No se excluyeron archivos de aplicaciÃ³n para aumentar el porcentaje.

## ConfiguraciÃ³n de recuperaciÃ³n y pendientes del equipo

SMTP_HOST, SMTP_PORT, SMTP_FROM y, cuando corresponda, SMTP_USER/SMTP_PASSWORD
configuran el envÃ­o. RECOVERY_FRONTEND_URL indica la pÃ¡gina receptora del enlace;
este backend no incluye dicha interfaz. JWT_SECRET debe ser un secreto propio.
.env.example contiene valores de ejemplo, no sustituye una configuraciÃ³n real.
Sin SMTP/URL vÃ¡lidos, se conserva la respuesta genÃ©rica y se invalida el permiso
que no pudo entregarse. No se devuelve el JWT de recuperaciÃ³n en JSON.

Pendientes externos: ejecuciÃ³n contra PostgreSQL real, entrega SMTP real,
protecciÃ³n por roles de las rutas de negocio a cargo de SofÃ­a, los tres E2E de
Alexis y la validaciÃ³n de CI/Docker/despliegue de Carlos. La suite local no
certifica por sÃ­ sola esos puntos ni el entorno final.

## Comprobación en PostgreSQL local

Las seis pruebas de tests/integration/test_auth_endpoints.py también pasaron
contra PostgreSQL real en el contenedor backend-g3-postgres-test: 6 passed.
Cada prueba crea un esquema auth_test_<uuid>, ejecuta Alembic en ese esquema y
lo elimina al finalizar (también si falla la prueba o la migración). No usa las
tablas públicas ni la base clase. Esta comprobación no certifica despliegue,
correo SMTP o concurrencia.

Para repetir con el contenedor de prueba configurado en esta conversación:

```powershell
$env:AUTH_TEST_DATABASE_URL='postgresql+psycopg2://backend_test:clave_solo_pruebas_locales@127.0.0.1:55432/backend_test'
.\.venv\Scripts\python.exe -m pytest tests/integration/test_auth_endpoints.py -v
Remove-Item Env:AUTH_TEST_DATABASE_URL
```

La contraseña anterior pertenece únicamente al contenedor local de pruebas.
Sin AUTH_TEST_DATABASE_URL, estas pruebas vuelven a usar SQLite temporal.
La fixture rechaza motores distintos de PostgreSQL y bases distintas de backend_test
cuando se proporciona esta variable. No modifica .env ni los puertos de la API.

## Revisión del PR #17 después de integrar el PR #15

Se incorporó origin/main 4d334ce a feat/auth-endpoints y se resolvieron los
conflictos preservando las correcciones de recuperación, UTC y migraciones.
Se mantuvo el ajuste de Alexis que fija AUTH_COOKIE_SECURE=true en los tests
de contrato y se retiró el print de cookies de depuración.

Compose transmite AUTH_COOKIE_SECURE (nombre consumido por la aplicación),
orígenes y variables SMTP/recuperación. Se retiró COOKIE_SECURE del ejemplo.
El workflow instala requirements-dev y exige cobertura >=85. Agrega ejecución
de las seis pruebas auth con Alembic contra una base backend_test aislada.
Las credenciales auth_ci del workflow son efímeras y solo sirven en CI.

Validación local de esta revisión: 179 passed, cobertura 92,95%; Compose
valida con docker compose --env-file .env.example config --quiet.
La repetición PostgreSQL quedó bloqueada: conexión rechazada en 55432 y
motor Docker Desktop no disponible. Las seis pruebas PostgreSQL habían
pasado en la revisión anterior. Se deben repetir al iniciar Docker.
El nuevo workflow necesita ejecutarse en GitHub después del commit/push.
No se comprobó entrega SMTP real, E2E externos, linter/formateador ni Kubero.
No se realizó commit, push o fusión del PR a main en esta revisión.
