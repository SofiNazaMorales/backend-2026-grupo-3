# Autenticación: integración de la parte de Macarena

## Estado y procedencia

Trabajo en `feat/auth-endpoints`, sin commit, push ni merge a main.
Se integraron desde `origin/feat/docker-setup` (cc18343, con implementación
e30928a de Alexis) los modelos, migraciones, repositorio SQLAlchemy, fábrica,
JWT, refresh y entrega SMTP necesarios para conectar las rutas ya preparadas.
No se modificaron Docker, Kubero, usuarios semilla, el archivo .env ni puertos.
Los cambios locales anteriores se respaldaron antes de integrar.

Macarena: rutas/DTO, coordinación de servicios, Argon2id, política de contraseña,
bloqueo de login y pruebas de integración HTTP. Alexis: implementación real de
tokens/adaptadores y sus pruebas. Los archivos integrados de Alexis aparecen
como nuevos respecto de esta rama; no representan trabajo reescrito desde cero.
Se adoptó su contrato real: `nombre` en registro y `token_version` en usuario/JWT.

## Rutas

| Método | Ruta | Resultado |
|---|---|---|
| POST | /auth/registro | 201; contraseña >=12, rol estudiante asignado en servidor |
| POST | /auth/login | 200; access en JSON y refresh opaco en cookie HttpOnly |
| GET | /auth/me | 200; usuario activo y versión del access vigentes |
| POST | /auth/refresh | 200; rotación y detección de reutilización |
| POST | /auth/logout | 204; revocación de familia y eliminación de cookies |
| POST | /auth/recuperacion | 200 genérico para cuentas existentes o desconocidas |
| POST | /auth/restablecer | 200; clave nueva, consumo único e invalidación de sesiones |

Validación 422; duplicados 409; credenciales/tokens 401; origen/CSRF 403;
recuperación inválida o misma contraseña 400. Cinco intentos de login fallidos
bloquean durante cinco minutos, dentro de una ventana de quince minutos.
Refresh y logout requieren cookie auth_csrf y cabecera X-CSRF-Token coincidentes.
Las cookies Secure se mantienen activas por defecto. Para pruebas exclusivamente
locales por HTTP se puede configurar AUTH_COOKIE_SECURE=false en el .env local;
en HTTPS debe mantenerse true. No enviar tokens ni claves a Git.

## Correcciones de esta integración

- Cambio de clave: consume también los demás permisos de recuperación pendientes,
  incrementa token_version y revoca todos los refresh anteriores en la misma transacción.
- Normalización UTC de fechas de intentos leídas desde SQLite; evita error 500 al
  repetir un login fallido. PostgreSQL conserva su información de zona horaria.
- Migración de autenticación usa CURRENT_TIMESTAMP, válido en SQLite y PostgreSQL.
- El rechazo de login se lanza después de confirmar el contador; reutilización de
  refresh confirma la revocación antes de devolver 401.

## Pruebas reproducibles (PowerShell, desde la raíz del repositorio)

```powershell
.\.venv\Scripts\python.exe -m pytest tests/integration/test_auth_endpoints.py -q
.\.venv\Scripts\python.exe -m pytest tests --cov=app --cov-report=term-missing --cov-report=html --cov-report=json -q
```

Las seis pruebas nuevas cubren las siete rutas usando HTTP TestClient, Argon2id,
JWT y repositorio reales. Cada prueba recibe una base SQLite en un directorio
temporal, creada mediante `alembic upgrade head`, sesiones reales por petición
y limpieza automática. No se sustituye la base por mocks. Solo la entrega del
correo se sustituye por un buzón capturado, para inspeccionar el enlace sin SMTP externo.
Son pruebas de integración; no son E2E contra un proceso HTTP externo.

La cobertura se calcula sobre app, incluidos los paquetes sin __init__.py, con
umbral 85 en .coveragerc. El informe navegable queda en reports/coverage/index.html.
No se excluyeron archivos de aplicación para aumentar el porcentaje.

## Configuración de recuperación y pendientes del equipo

SMTP_HOST, SMTP_PORT, SMTP_FROM y, cuando corresponda, SMTP_USER/SMTP_PASSWORD
configuran el envío. RECOVERY_FRONTEND_URL indica la página receptora del enlace;
este backend no incluye dicha interfaz. JWT_SECRET debe ser un secreto propio.
.env.example contiene valores de ejemplo, no sustituye una configuración real.
Sin SMTP/URL válidos, se conserva la respuesta genérica y se invalida el permiso
que no pudo entregarse. No se devuelve el JWT de recuperación en JSON.

Pendientes externos: entrega SMTP real,
protección por roles de las rutas de negocio a cargo de Sofía, los tres E2E de
Alexis y la validación de CI/Docker/despliegue de Carlos. La suite local no
certifica por sí sola esos puntos ni el entorno final.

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
El workflow de esa revisión ya pasó en GitHub. Los cambios posteriores deben volver a pasar CI.
No se comprobó entrega SMTP real, E2E externos, linter/formateador ni Kubero.
No se realizó commit, push o fusión del PR a main en esta revisión.

## Evidencia de CI y diferencia con la repetición local (30 de noviembre de 2026)

En el commit `392999f4ca02fb93517b3c70de64f90954b27be6` del PR #17 pasaron:

- [CI PostgreSQL y persistencia, ejecución 46372931600](https://github.com/SofiNazaMorales/backend-2026-grupo-3/actions/runs/46372931600):
  suite local del runner con umbral de cobertura, arranque de Compose, pruebas
  `tests_postgres` sobre `clase_test`, y las seis pruebas de rutas auth con
  Alembic sobre `backend_test`. También pasaron la inserción de un registro,
  reinicio de contenedores conservando volúmenes y consulta del registro persistido.
- [Build del PR, ejecución 46372931650](https://github.com/SofiNazaMorales/backend-2026-grupo-3/actions/runs/46372931650):
  `build-pr` terminó correctamente. `publish-image` quedó omitido porque este
  evento es un pull request. Esto no acredita una imagen publicada ni Kubero.

Estas comprobaciones de PostgreSQL sí se ejecutaron en el runner de GitHub.
En la última revisión local no se pudo repetir PostgreSQL: el contenedor de
prueba en `127.0.0.1:55432` no estaba disponible y Docker Desktop no estaba activo.
El error ocurrió al conectar, antes de ejecutar las aserciones; no contradice
el resultado de CI. La ejecución local anterior de esas seis pruebas sí pasó.
La suite local SQLite de la revisión obtuvo 179 pruebas y 92,95 % de cobertura.

Los resultados anteriores corresponden al commit identificado, no a cambios
posteriores. Después de este arreglo de codificación deben revisarse los nuevos
checks del mismo PR. La entrega SMTP, los E2E externos y el despliegue en Kubero
siguen requiriendo sus propias evidencias.
