"""Sends email through an SMTP server."""

import smtplib
import ssl
from email.message import EmailMessage
from typing import Protocol

from app.core.errors import AppError
from app.core.logging import get_logger

TIMEOUT_SECONDS = 15
SSL_PORT = 465


class IEmailSender(Protocol):
    def send(self, to: str, subject: str, text: str) -> None: ...


class SmtpEmailSender:
    """Encrypts the connection whenever the server can, and never sends a password without it."""

    def __init__(
        self,
        host: str | None,
        port: int = 587,
        username: str | None = None,
        password: str | None = None,
        sender: str | None = None,
    ) -> None:
        self._host = host
        self._port = port
        self._username = username
        self._password = password
        self._sender = sender or (
            username if username and "@" in username else "ScamGuard <no-reply@scamguard.local>"
        )

    def send(self, to: str, subject: str, text: str) -> None:
        if not self._host:
            raise AppError(
                "EMAIL_NOT_CONFIGURED",
                "The server can't send emails yet. Set SMTP_HOST in .env.",
                503,
            )
        message = EmailMessage()
        message["From"] = self._sender
        message["To"] = to
        message["Subject"] = subject
        message.set_content(text)
        try:
            with self._connect(self._host) as smtp:
                if self._username:
                    smtp.login(self._username, self._password or "")
                smtp.send_message(message)
        except (OSError, smtplib.SMTPException) as exc:
            # Only the kind of error: the full text can hold the address.
            get_logger("email").error("Email could not be sent: %s", type(exc).__name__)
            raise AppError(
                "EMAIL_NOT_SENT", "The email could not be sent. Try again in a moment.", 503
            ) from exc

    def _connect(self, host: str) -> smtplib.SMTP:
        tls = ssl.create_default_context()
        if self._port == SSL_PORT:
            return smtplib.SMTP_SSL(host, self._port, timeout=TIMEOUT_SECONDS, context=tls)
        smtp = smtplib.SMTP(host, self._port, timeout=TIMEOUT_SECONDS)
        try:
            smtp.ehlo()
            if smtp.has_extn("starttls"):
                smtp.starttls(context=tls)
            elif self._username:
                raise smtplib.SMTPNotSupportedError("The server offers no encryption.")
        except BaseException:
            smtp.close()
            raise
        return smtp
