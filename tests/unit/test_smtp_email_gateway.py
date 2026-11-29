
from unittest.mock import patch

import pytest

from app.infrastructure.email.smtp_email_gateway import SMTPEmailGateway


def configurar_smtp(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "usuario@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "clave-de-prueba")
    monkeypatch.setenv("SMTP_FROM", "usuario@example.com")
    monkeypatch.setenv("SMTP_STARTTLS", "true")
    monkeypatch.setenv("SMTP_TIMEOUT", "10")


def test_enviar_correo_recuperacion(monkeypatch):
    configurar_smtp(monkeypatch)

    with patch(
        "app.infrastructure.email.smtp_email_gateway.smtplib.SMTP"
    ) as smtp_mock:
        gateway = SMTPEmailGateway()
        gateway.send_recovery_email(
            "destinatario@example.com",
            "http://localhost:5500/restablecer.html?token=token-prueba",
        )

        server = smtp_mock.return_value.__enter__.return_value

        smtp_mock.assert_called_once_with(
            "smtp.example.com",
            587,
            timeout=10.0,
        )
        server.starttls.assert_called_once()
        server.login.assert_called_once_with(
            "usuario@example.com",
            "clave-de-prueba",
        )
        server.send_message.assert_called_once()

        message = server.send_message.call_args.args[0]

        assert message["To"] == "destinatario@example.com"
        assert message["Subject"] == "Recuperación de contraseña"
        assert "token-prueba" in message.get_content()


def test_rechazar_smtp_sin_configuracion(monkeypatch):
    monkeypatch.delenv("SMTP_HOST", raising=False)
    monkeypatch.delenv("SMTP_FROM", raising=False)

    gateway = SMTPEmailGateway()

    with pytest.raises(RuntimeError):
        gateway.send_recovery_email(
            "destinatario@example.com",
            "http://localhost:5500/restablecer.html?token=token-prueba",
        )
