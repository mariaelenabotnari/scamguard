"""Password hashing, account input rules, JWT signing, and login rate limiting."""

import base64
import hashlib
import hmac
import re
import secrets
import time
from collections.abc import Callable
from typing import Literal

import jwt
from email_validator import EmailNotValidError, validate_email

from app.core.errors import AppError

TokenType = Literal["access", "refresh"]

USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_]{3,30}$")
MIN_PASSWORD_LENGTH = 8
MAX_PASSWORD_LENGTH = 128
MIN_SECRET_BYTES = 32

_COMMON_PASSWORDS = frozenset(
    {
        "password1", "password12", "password123", "passw0rd", "qwerty123", "qwerty12",
        "abc12345", "abcd1234", "admin123", "admin1234", "welcome1", "welcome123",
        "letmein1", "iloveyou1", "1q2w3e4r", "1qaz2wsx", "q1w2e3r4", "parola123",
        "parola12", "moldova1", "moldova123",
    }
)  # fmt: skip


def normalise_email(raw: str) -> str | None:
    """Lower-cased address, or None when it is not a valid email address."""
    try:
        return validate_email(raw.strip(), check_deliverability=False).normalized.lower()
    except EmailNotValidError:
        return None


def password_problem(password: str, username: str = "", email: str = "") -> str | None:
    """Why this password can't be used, or None when it is fine."""
    if len(password) < MIN_PASSWORD_LENGTH:
        return f"Use at least {MIN_PASSWORD_LENGTH} characters."
    if len(password) > MAX_PASSWORD_LENGTH:
        return f"Use at most {MAX_PASSWORD_LENGTH} characters."
    if not (any(ch.isalpha() for ch in password) and any(ch.isdigit() for ch in password)):
        return "Use at least one letter and one number."
    lowered = password.lower()
    if lowered in _COMMON_PASSWORDS:
        return "This password is too easy to guess."
    if lowered in (username.strip().lower(), email.strip().lower()):
        return "Don't use your username or email as the password."
    return None


class PasswordHasher:
    """Salted PBKDF2-SHA256 password hasher with constant-time verification."""

    def __init__(self, iterations: int = 600_000) -> None:
        self._iterations = iterations
        self._dummy_hash: str | None = None

    def hash_password(self, plain_password: str) -> str:
        salt = secrets.token_hex(16)
        digest = self._derive(plain_password, salt, self._iterations)
        return f"$pbkdf2-sha256$i={self._iterations}${salt}${digest}"

    def verify_password(self, plain_password: str, stored_hash: str) -> bool:
        parts = stored_hash.split("$")
        if len(parts) != 5 or not parts[2].startswith("i="):
            return False
        digest = self._derive(plain_password, parts[3], int(parts[2].removeprefix("i=")))
        return hmac.compare_digest(digest, parts[4])

    def burn_time(self, plain_password: str) -> None:
        """Does the work of one check, so an unknown account answers as slowly as a known one."""
        if self._dummy_hash is None:
            self._dummy_hash = self.hash_password(secrets.token_hex(8))
        self.verify_password(plain_password, self._dummy_hash)

    def needs_rehash(self, stored_hash: str) -> bool:
        return not stored_hash.startswith(f"$pbkdf2-sha256$i={self._iterations}$")

    @staticmethod
    def _derive(plain_password: str, salt: str, iterations: int) -> str:
        derived = hashlib.pbkdf2_hmac(
            "sha256", plain_password.encode("utf-8"), salt.encode("utf-8"), iterations
        )
        return base64.urlsafe_b64encode(derived).decode("ascii")


class TokenManager:
    """Signs and verifies HS256 JWTs. Whether a session is still open is AuthService's job."""

    ISSUER = "scamguard"

    def __init__(self, secret_key: str) -> None:
        if len(secret_key.encode("utf-8")) < MIN_SECRET_BYTES:
            raise ValueError(f"The token signing key needs at least {MIN_SECRET_BYTES} bytes.")
        self._secret = secret_key

    def create_token(
        self,
        user_id: str,
        session_id: str,
        token_type: TokenType,
        ttl_seconds: int,
        jti: str | None = None,
    ) -> str:
        now = int(time.time())
        return jwt.encode(
            {
                "iss": self.ISSUER,
                "sub": user_id,
                "sid": session_id,
                "type": token_type,
                "jti": jti or secrets.token_hex(12),
                "iat": now,
                "exp": now + ttl_seconds,
            },
            self._secret,
            algorithm="HS256",
        )

    def hash_code(self, code_id: str, code: str) -> str:
        """Keyed, because a plain hash of 6 digits can be undone by trying all of them."""
        message = f"email-code:{code_id}:{code}".encode()
        return hmac.new(self._secret.encode("utf-8"), message, hashlib.sha256).hexdigest()

    def verify_token(self, token: str, expected_type: TokenType = "access") -> dict[str, str]:
        try:
            claims = jwt.decode(
                token,
                self._secret,
                algorithms=["HS256"],
                issuer=self.ISSUER,
                options={"require": ["exp", "iat", "iss", "sub", "sid", "jti", "type"]},
            )
        except jwt.ExpiredSignatureError as exc:
            raise AppError("TOKEN_EXPIRED", "Your session has expired.", 401) from exc
        except jwt.InvalidTokenError as exc:
            raise AppError("INVALID_TOKEN", "Invalid authentication token.", 401) from exc
        if claims["type"] != expected_type:
            raise AppError("INVALID_TOKEN", "Invalid authentication token.", 401)
        return {key: str(claims[key]) for key in ("sub", "sid", "jti", "type")}


class LoginRateLimiter:
    """Blocks an identifier after too many failed logins inside a sliding time window."""

    def __init__(
        self,
        max_attempts: int = 5,
        window_seconds: int = 15 * 60,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._max_attempts = max_attempts
        self._window = window_seconds
        self._clock = clock
        self._failures: dict[str, list[float]] = {}

    def _recent(self, key: str) -> list[float]:
        cutoff = self._clock() - self._window
        return [t for t in self._failures.get(key, []) if t > cutoff]

    def check_allowed(self, key: str) -> None:
        recent = self._recent(key)
        if len(recent) >= self._max_attempts:
            wait_seconds = max(1, int(recent[0] + self._window - self._clock()))
            raise AppError(
                code="RATE_LIMITED",
                message=f"Too many failed attempts. Try again in {(wait_seconds + 59) // 60} min.",
                status_code=429,
                details={"retryAfterSeconds": wait_seconds},
            )

    def record_failure(self, key: str) -> None:
        if len(self._failures) > 10_000:  # keep made-up identifiers from filling memory
            self._failures = {k: r for k in self._failures if (r := self._recent(k))}
        self._failures[key] = [*self._recent(key), self._clock()]

    def reset(self, key: str) -> None:
        self._failures.pop(key, None)
