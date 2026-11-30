
import os
import smtplib
import ssl
from email.message import EmailMessage


class SMTPEmailGateway:
    """Adaptador para enviar correos mediante SMTP."""

    def __init__(self):
        self.host = os.getenv("SMTP_HOST", "").strip()
        self.port = int(os.getenv("SMTP_PORT", "587"))
        self.username = os.getenv("SMTP_USER", "").strip()
        self.password = os.getenv("SMTP_PASSWORD", "")
        self.sender = os.getenv("SMTP_FROM", "").strip()
        self.starttls = (
            os.getenv("SMTP_STARTTLS", "true").strip().casefold() == "true"
        )
        self.timeout = float(os.getenv("SMTP_TIMEOUT", "10"))

    def send_recovery_email(
        self,
        recipient: str,
        recovery_url: str,
    ) -> None:
        if not self.host or not self.sender:
            raise RuntimeError("La configuración SMTP está incompleta.")

        message = EmailMessage()
        message["Subject"] = "Recuperación de contraseña"
        message["From"] = self.sender
        message["To"] = recipient

        message.set_content(
            f"""Hola,

Recibimos una solicitud para restablecer tu contraseña.

Para continuar, abre el siguiente enlace:

{recovery_url}

Este enlace es temporal y solo puede utilizarse una vez.

Si no solicitaste este cambio, puedes ignorar este correo.

Saludos,
Equipo de soporte.
"""
        )

        context = ssl.create_default_context()

        with smtplib.SMTP(
            self.host,
            self.port,
            timeout=self.timeout,
        ) as server:
            server.ehlo()

            if self.starttls:
                server.starttls(context=context)
                server.ehlo()

            if self.username:
                server.login(self.username, self.password)

            server.send_message(message)
