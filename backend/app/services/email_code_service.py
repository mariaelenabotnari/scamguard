"""The second login step: a 6-digit code sent to the account's email address."""

import hmac
import secrets
import time
from dataclasses import dataclass

from app.core.errors import AppError
from app.core.security import TokenManager
from app.dtos.auth_dto import CodeChallengeDto
from app.repositories.email_code_repository import IEmailCodeRepository, PendingCode
from app.services.email_sender import IEmailSender

CODE_TTL_SECONDS = 10 * 60
MAX_ATTEMPTS = 5
RESEND_AFTER_SECONDS = 60
MAX_EMAILS = 5
EMAIL_WINDOW_SECONDS = 15 * 60


@dataclass(frozen=True)
class NewAccount:
    username: str
    password_hash: str


def mask_email(email: str) -> str:
    """Enough to recognise the address, e.g. `m***@example.com`."""
    name, _, domain = email.partition("@")
    return f"{name[:1]}***@{domain}"


class EmailCodeService:
    """Sends codes and checks them. Only a keyed hash of a code is stored, never the code."""

    def __init__(
        self, repo: IEmailCodeRepository, sender: IEmailSender, token_manager: TokenManager
    ) -> None:
        self._repo = repo
        self._sender = sender
        self._tokens = token_manager

    def start(
        self, email: str, user_id: str | None = None, new_account: NewAccount | None = None
    ) -> CodeChallengeDto:
        """Emails a code for a login (`user_id`) or for an account that is being created."""
        self._check_email_limit(email)
        code_id, code, now = secrets.token_urlsafe(24), self._new_code(), int(time.time())
        pending = PendingCode(
            id=code_id,
            user_id=user_id,
            email=email,
            username=new_account.username if new_account else None,
            password_hash=new_account.password_hash if new_account else None,
            code_hash=self._tokens.hash_code(code_id, code),
            attempts=0,
            sends=1,
            last_sent_at=now,
            expires_at=now + CODE_TTL_SECONDS,
        )
        self._repo.add(pending)
        try:
            self._send(email, code)
        except AppError:
            self._repo.delete(code_id)
            raise
        return self._challenge(pending)

    def resend(self, code_id: str) -> CodeChallengeDto:
        pending = self._repo.get(code_id)
        if pending is None or pending.attempts >= MAX_ATTEMPTS:
            raise self._expired()
        self._check_email_limit(pending.email)
        code, now = self._new_code(), int(time.time())
        if not self._repo.replace_code(
            code_id,
            self._tokens.hash_code(code_id, code),
            expires_at=now + CODE_TTL_SECONDS,
            sent_before=now - RESEND_AFTER_SECONDS,
        ):
            wait = max(1, pending.last_sent_at + RESEND_AFTER_SECONDS - now)
            raise AppError(
                "RATE_LIMITED",
                "Wait a moment before asking for another code.",
                429,
                {"retryAfterSeconds": wait},
            )
        self._send(pending.email, code)
        return self._challenge(pending)

    def verify(self, code_id: str, code: str) -> PendingCode:
        """What the code was for. A code works once, for a few minutes and a few tries."""
        if not self._repo.count_attempt(code_id, MAX_ATTEMPTS):
            raise self._expired()
        pending = self._repo.get(code_id)
        if pending is None:
            raise self._expired()
        given = self._tokens.hash_code(code_id, "".join(code.split()))
        if not hmac.compare_digest(given, pending.code_hash):
            left = MAX_ATTEMPTS - pending.attempts
            if left <= 0:
                raise self._expired()
            tries = "1 try" if left == 1 else f"{left} tries"
            raise AppError("INVALID_CODE", f"That code is not right. {tries} left.", 400)
        if not self._repo.use(code_id, given):
            raise self._expired()
        return pending

    def _check_email_limit(self, email: str) -> None:
        since = int(time.time()) - EMAIL_WINDOW_SECONDS
        if self._repo.emails_sent_since(email, since) >= MAX_EMAILS:
            raise AppError(
                "RATE_LIMITED",
                f"Too many codes were sent. Try again in {EMAIL_WINDOW_SECONDS // 60} min.",
                429,
                {"retryAfterSeconds": EMAIL_WINDOW_SECONDS},
            )

    def _send(self, email: str, code: str) -> None:
        self._sender.send(
            to=email,
            subject="Your ScamGuard code",
            text=(
                f"Your ScamGuard code is {code}\n\n"
                f"It works once, for {CODE_TTL_SECONDS // 60} minutes. "
                "Don't share it with anyone.\n\n"
                "If you didn't try to log in or create an account, someone else entered your "
                "email address. They can't get in without this code. If you already have an "
                "account, they may know its password.\n"
            ),
        )

    @staticmethod
    def _new_code() -> str:
        return f"{secrets.randbelow(1_000_000):06d}"

    @staticmethod
    def _challenge(pending: PendingCode) -> CodeChallengeDto:
        return CodeChallengeDto(
            challengeId=pending.id,
            email=mask_email(pending.email),
            expiresInSeconds=CODE_TTL_SECONDS,
            resendInSeconds=RESEND_AFTER_SECONDS,
        )

    @staticmethod
    def _expired() -> AppError:
        return AppError("CODE_EXPIRED", "This code no longer works. Please start again.", 400)
