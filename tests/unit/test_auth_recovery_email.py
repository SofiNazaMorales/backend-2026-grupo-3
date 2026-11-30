
from app.services.auth_contracts import (
    AuthUser,
    RecoveryTokenIssue,
)
from app.services.auth_service import AuthService
from tests.unit.auth_doubles import (
    PasswordDouble,
    RepositoryDouble,
    TokenDouble,
)


class RecoveryTokenDouble(TokenDouble):
    def request_recovery(self, user, *, identifier):
        super().request_recovery(user, identifier=identifier)
        self.invalidated = []

        if user is None or not user.activo:
            return None

        return RecoveryTokenIssue(
            recipient=user.email,
            raw_token="token-prueba",
        )
    def invalidate_recovery(self, token: str) -> None:
        self.invalidated.append(token)


class EmailGatewayDouble:
    def __init__(self, repo=None):
        self.repo = repo
        self.sent = []
        self.fail = False

    def send_recovery_email(self, recipient, recovery_url):
        if self.fail:
            raise RuntimeError("Error SMTP simulado")

        if self.repo is not None:
            assert self.repo.commits == 1

        self.sent.append((recipient, recovery_url))


def crear_usuario(repo):
    repo.users["1"] = AuthUser(
        id_usuario="1",
        nombre="Usuario de prueba",
        email="usuario@example.com",
        rol="estudiante",
        activo=True,
    )


def test_solicitud_recuperacion_envia_correo_despues_de_confirmar():
    repo = RepositoryDouble()
    crear_usuario(repo)

    tokens = RecoveryTokenDouble(repo)
    email = EmailGatewayDouble(repo)

    service = AuthService(
        repository=repo,
        tokens=tokens,
        passwords=PasswordDouble(),
        email_gateway=email,
        recovery_frontend_url=(
            "http://localhost:5500/restablecer.html"
        ),
    )

    service.request_recovery(" USUARIO@example.com ")

    assert repo.commits == 1
    assert tokens.requested == ["1"]
    assert len(email.sent) == 1

    recipient, recovery_url = email.sent[0]

    assert recipient == "usuario@example.com"
    assert recovery_url.startswith(
        "http://localhost:5500/restablecer.html?token="
    )
    assert "token-prueba" in recovery_url


def test_correo_inexistente_no_envia_email():
    repo = RepositoryDouble()
    tokens = RecoveryTokenDouble(repo)
    email = EmailGatewayDouble(repo)

    service = AuthService(
        repository=repo,
        tokens=tokens,
        passwords=PasswordDouble(),
        email_gateway=email,
        recovery_frontend_url=(
            "http://localhost:5500/restablecer.html"
        ),
    )

    service.request_recovery("inexistente@example.com")

    assert repo.commits == 1
    assert tokens.requested == [None]
    assert email.sent == []


def test_fallo_smtp_no_se_propaga_al_solicitante():
    repo = RepositoryDouble()
    crear_usuario(repo)

    tokens = RecoveryTokenDouble(repo)
    email = EmailGatewayDouble(repo)
    email.fail = True

    service = AuthService(
        repository=repo,
        tokens=tokens,
        passwords=PasswordDouble(),
        email_gateway=email,
        recovery_frontend_url=(
            "http://localhost:5500/restablecer.html"
        ),
    )

    # El error SMTP no debe revelar información de la cuenta.
    service.request_recovery("usuario@example.com")

    assert repo.commits == 2
    assert tokens.invalidated == ["token-prueba"]
    assert email.sent == []
def test_configuracion_incompleta_invalida_token():
    repo = RepositoryDouble()
    crear_usuario(repo)

    tokens = RecoveryTokenDouble(repo)

    service = AuthService(
        repository=repo,
        tokens=tokens,
        passwords=PasswordDouble(),
        email_gateway=None,
        recovery_frontend_url=(
            "http://localhost:5500/restablecer.html"
        ),
    )

    service.request_recovery("usuario@example.com")

    assert repo.commits == 2
    assert tokens.invalidated == ["token-prueba"]