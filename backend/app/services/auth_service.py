"""Accounts (email, username, password, code by email) and JWT login sessions."""

import secrets
import time
from dataclasses import dataclass
from typing import Protocol

from app.core.errors import AppError
from app.core.security import (
    USERNAME_PATTERN,
    LoginRateLimiter,
    PasswordHasher,
    TokenManager,
    TokenType,
    normalise_email,
    password_problem,
)
from app.dtos.auth_dto import (
    AuthSessionDto,
    AuthUserDto,
    CodeChallengeDto,
    LoginInputDto,
    RegisterInputDto,
    VerifyCodeInputDto,
)
from app.repositories.user_repository import (
    IUserRepository,
    StoredSessionRecord,
    StoredUserRecord,
)
from app.services.email_code_service import EmailCodeService, NewAccount

# Two browser tabs can refresh at the same moment; the loser may still use the token that was
# replaced this many seconds ago. Later reuse means the token leaked, and ends the session.
REFRESH_REUSE_GRACE_SECONDS = 30


@dataclass(frozen=True)
class IssuedSession:
    session: AuthSessionDto
    refresh_token: str


class IAuthService(Protocol):
    def register(self, payload: RegisterInputDto) -> CodeChallengeDto: ...
    def login(self, payload: LoginInputDto) -> CodeChallengeDto: ...
    def resend_code(self, challenge_id: str) -> CodeChallengeDto: ...
    def verify_code(self, payload: VerifyCodeInputDto) -> IssuedSession: ...
    def refresh(self, refresh_token: str | None) -> IssuedSession: ...
    def logout(self, access_token: str | None, refresh_token: str | None = None) -> None: ...
    def require_user(self, access_token: str | None) -> AuthUserDto: ...


class AuthService:
    """Registers accounts, checks passwords, and issues, rotates and revokes JWT sessions.

    Registering and logging in only send a code by email. `verify_code` is the one place where a
    session starts.
    """

    def __init__(
        self,
        user_repo: IUserRepository,
        hasher: PasswordHasher,
        token_manager: TokenManager,
        rate_limiter: LoginRateLimiter,
        email_codes: EmailCodeService,
        access_ttl_seconds: int = 30 * 60,
        refresh_ttl_seconds: int = 7 * 86_400,
    ) -> None:
        self._users = user_repo
        self._hasher = hasher
        self._tokens = token_manager
        self._rate_limiter = rate_limiter
        self._codes = email_codes
        self._access_ttl = access_ttl_seconds
        self._refresh_ttl = refresh_ttl_seconds

    def register(self, payload: RegisterInputDto) -> CodeChallengeDto:
        email = normalise_email(payload.email)
        username = payload.username.strip()

        invalid: dict[str, object] = {}
        if email is None:
            invalid["email"] = "Enter a valid email address."
        if not USERNAME_PATTERN.fullmatch(username):
            invalid["username"] = "Use 3–30 letters, numbers or underscores."
        problem = password_problem(payload.password, username, email or "")
        if problem:
            invalid["password"] = problem
        if email is None or invalid:
            raise AppError(
                "INVALID_REGISTRATION", "Check the highlighted fields.", 422, {"fields": invalid}
            )

        self._raise_if_taken(email, username)
        password_hash = self._hasher.hash_password(payload.password)
        return self._codes.start(email, new_account=NewAccount(username, password_hash))

    def resend_code(self, challenge_id: str) -> CodeChallengeDto:
        return self._codes.resend(challenge_id)

    def verify_code(self, payload: VerifyCodeInputDto) -> IssuedSession:
        pending = self._codes.verify(payload.challenge_id, payload.code)
        if pending.user_id is not None:
            user = self._users.get_by_id(pending.user_id)
            if user is None:
                raise AppError("SESSION_REVOKED", "This account no longer exists.", 401)
        else:
            user = self._create_account(
                pending.email, pending.username or "", pending.password_hash or ""
            )
        return self._start_session(user)

    def _create_account(self, email: str, username: str, password_hash: str) -> StoredUserRecord:
        user = self._users.create_user(
            user_id=f"usr-{secrets.token_hex(8)}",
            email=email,
            username=username,
            password_hash=password_hash,
        )
        if user is None:  # somebody else took it while the code was on its way
            self._raise_if_taken(email, username)
            raise AppError("ACCOUNT_EXISTS", "This account already exists.", 409)
        return user

    def _raise_if_taken(self, email: str, username: str) -> None:
        taken: dict[str, object] = {}
        if self._users.get_by_email(email):
            taken["email"] = "This email already has an account."
        if self._users.get_by_username(username):
            taken["username"] = "This username is taken."
        if taken:
            raise AppError(
                "ACCOUNT_EXISTS", " ".join(str(v) for v in taken.values()), 409, {"fields": taken}
            )

    def login(self, payload: LoginInputDto) -> CodeChallengeDto:
        identifier = payload.identifier.strip().lower()
        # Usernames can't contain "@", so one field safely covers both.
        user = (
            self._users.get_by_email(identifier)
            if "@" in identifier
            else self._users.get_by_username(identifier)
        )
        # Count by account, so switching between email and username doesn't give extra tries.
        rate_key = user.id if user else identifier
        self._rate_limiter.check_allowed(rate_key)

        if user is None:
            self._hasher.burn_time(payload.password)
        if user is None or not self._hasher.verify_password(payload.password, user.password_hash):
            self._rate_limiter.record_failure(rate_key)
            raise AppError("INVALID_CREDENTIALS", "Wrong email, username or password.", 401)

        self._rate_limiter.reset(rate_key)
        if self._hasher.needs_rehash(user.password_hash):
            self._users.update_password_hash(
                user.id, self._hasher.hash_password(payload.password)
            )
        return self._codes.start(user.email, user_id=user.id)

    def refresh(self, refresh_token: str | None) -> IssuedSession:
        if not refresh_token:
            raise AppError("UNAUTHORIZED", "Please log in.", 401)
        claims = self._tokens.verify_token(refresh_token, expected_type="refresh")
        session = self._open_session(claims["sid"])
        user = self._session_user(session)

        new_jti = secrets.token_hex(12)
        if claims["jti"] == session.refresh_jti and self._users.rotate_session(
            session.id, session.refresh_jti, new_jti, int(time.time()) + self._refresh_ttl
        ):
            return self._issue(user, session.id, new_jti)

        session = self._open_session(claims["sid"])
        just_rotated = time.time() - session.rotated_at <= REFRESH_REUSE_GRACE_SECONDS
        if claims["jti"] == session.previous_refresh_jti and just_rotated:
            return self._issue(user, session.id, session.refresh_jti)

        self._users.revoke_session(session.id)
        raise AppError("SESSION_REVOKED", "Please log in again.", 401)

    def logout(self, access_token: str | None, refresh_token: str | None = None) -> None:
        """Ends the session; the refresh token still does it when the access token expired."""
        given: tuple[tuple[str | None, TokenType], ...] = (
            (access_token, "access"),
            (refresh_token, "refresh"),
        )
        for token, token_type in given:
            if not token:
                continue
            try:
                claims = self._tokens.verify_token(token, expected_type=token_type)
            except AppError:
                continue
            self._users.revoke_session(claims["sid"])
            return

    def require_user(self, access_token: str | None) -> AuthUserDto:
        if not access_token:
            raise AppError("UNAUTHORIZED", "Please log in.", 401)
        claims = self._tokens.verify_token(access_token, expected_type="access")
        return self._to_user_dto(self._session_user(self._open_session(claims["sid"])))

    def _open_session(self, session_id: str) -> StoredSessionRecord:
        session = self._users.get_session(session_id)
        if session is None or session.revoked or session.expires_at < time.time():
            raise AppError("SESSION_REVOKED", "Please log in again.", 401)
        return session

    def _session_user(self, session: StoredSessionRecord) -> StoredUserRecord:
        user = self._users.get_by_id(session.user_id)
        if user is None:
            raise AppError("SESSION_REVOKED", "This account no longer exists.", 401)
        return user

    def _start_session(self, user: StoredUserRecord) -> IssuedSession:
        session_id, jti = secrets.token_hex(12), secrets.token_hex(12)
        self._users.create_session(
            session_id, user.id, jti, int(time.time()) + self._refresh_ttl
        )
        return self._issue(user, session_id, jti)

    def _issue(self, user: StoredUserRecord, session_id: str, refresh_jti: str) -> IssuedSession:
        return IssuedSession(
            session=AuthSessionDto(
                accessToken=self._tokens.create_token(
                    user.id, session_id, "access", self._access_ttl
                ),
                user=self._to_user_dto(user),
            ),
            refresh_token=self._tokens.create_token(
                user.id, session_id, "refresh", self._refresh_ttl, jti=refresh_jti
            ),
        )

    @staticmethod
    def _to_user_dto(user: StoredUserRecord) -> AuthUserDto:
        return AuthUserDto(
            id=user.id, email=user.email, username=user.username, createdAt=user.created_at
        )
