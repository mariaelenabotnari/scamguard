import pytest

from app.api.routes.auth_routes import (
    get_me,
    login_user,
    logout_user,
    refresh_user_token,
    register_user,
    resend_verification_code,
    verify_user_email,
)
from app.core.errors import AppError
from app.core.security import LoginRateLimiter, PasswordHasher, TokenManager
from app.db.database import DatabaseManager
from app.dtos.auth_dto import (
    LoginInputDto,
    RefreshTokenInputDto,
    RegisterInputDto,
    SendVerificationCodeInputDto,
    VerifyEmailInputDto,
)
from app.main import create_app
from app.repositories.user_repository import SqliteUserRepository
from app.services.auth_service import AuthService


def _build_services() -> AuthService:
    db_manager = DatabaseManager(":memory:")
    hasher = PasswordHasher(iterations=1_000)
    token_manager = TokenManager(secret_key="test-secret-key")
    rate_limiter = LoginRateLimiter(max_attempts=5)
    user_repo = SqliteUserRepository(db_manager=db_manager, hasher=hasher)
    return AuthService(
        user_repo=user_repo,
        hasher=hasher,
        token_manager=token_manager,
        rate_limiter=rate_limiter,
    )


def test_registration_password_rules_and_duplicate_protection() -> None:
    auth_service = _build_services()

    # Reject weak password without digits
    with pytest.raises(AppError) as exc_weak:
        register_user(
            payload=RegisterInputDto(
                username="testresearcher",
                fullName="Test Researcher",
                email="researcher@news.md",
                organization="News MD",
                password="onlyletters",
            ),
            auth_service=auth_service,
        )
    assert exc_weak.value.status_code == 422
    assert exc_weak.value.code == "WEAK_PASSWORD"

    # Valid registration sends verification code
    reg_response = register_user(
        payload=RegisterInputDto(
            username="maria_r",
            fullName="Maria Researcher",
            email="maria@news.md",
            organization="News MD",
            password="securePassword2026",
        ),
        auth_service=auth_service,
    )
    assert reg_response.requires_verification is True
    assert reg_response.code is not None
    assert len(reg_response.code) == 6

    # Attempting to log in before verification is rejected with 403 EMAIL_NOT_VERIFIED
    with pytest.raises(AppError) as exc_unverified:
        login_user(
            payload=LoginInputDto(
                username="maria_r",
                password="securePassword2026",
            ),
            auth_service=auth_service,
        )
    assert exc_unverified.value.status_code == 403
    assert exc_unverified.value.code == "EMAIL_NOT_VERIFIED"

    # Reject invalid verification code
    with pytest.raises(AppError) as exc_code:
        verify_user_email(
            payload=VerifyEmailInputDto(
                email="maria@news.md",
                code="000000",
            ),
            auth_service=auth_service,
        )
    assert exc_code.value.status_code == 400
    assert exc_code.value.code == "INVALID_VERIFICATION_CODE"

    # Resend verification code generates a new code
    resend_resp = resend_verification_code(
        payload=SendVerificationCodeInputDto(email="maria@news.md"),
        auth_service=auth_service,
    )
    assert resend_resp.requires_verification is True
    assert resend_resp.code is not None
    assert len(resend_resp.code) == 6

    # Verify email with resent code
    session = verify_user_email(
        payload=VerifyEmailInputDto(
            email="maria@news.md",
            code=resend_resp.code,
        ),
        auth_service=auth_service,
    )
    assert session.user.role == "journalist"
    assert session.user.username == "maria_r"
    assert session.user.is_verified is True
    assert session.user.account_age_days == 0

    # Login now succeeds with username
    login_session = login_user(
        payload=LoginInputDto(
            username="maria_r",
            password="securePassword2026",
        ),
        auth_service=auth_service,
    )
    assert login_session.user.email == "maria@news.md"
    assert login_session.user.username == "maria_r"

    # Reject duplicate registration by email
    with pytest.raises(AppError) as exc_dup_email:
        register_user(
            payload=RegisterInputDto(
                username="maria_alt",
                fullName="Maria Researcher",
                email="maria@news.md",
                organization="News MD",
                password="securePassword2026",
            ),
            auth_service=auth_service,
        )
    assert exc_dup_email.value.status_code == 409
    assert exc_dup_email.value.code == "EMAIL_ALREADY_REGISTERED"

    # Reject duplicate registration by username
    with pytest.raises(AppError) as exc_dup_user:
        register_user(
            payload=RegisterInputDto(
                username="maria_r",
                fullName="Maria Researcher",
                email="maria2@news.md",
                organization="News MD",
                password="securePassword2026",
            ),
            auth_service=auth_service,
        )
    assert exc_dup_user.value.status_code == 409
    assert exc_dup_user.value.code == "USERNAME_ALREADY_TAKEN"


def test_login_rate_limiting_refresh_and_logout() -> None:
    auth_service = _build_services()

    # 5 failed login attempts trigger 429 RATE_LIMITED on the 6th attempt
    for _ in range(5):
        with pytest.raises(AppError) as exc_bad:
            login_user(
                payload=LoginInputDto(email="ion.rusu@scamguard.md", password="wrongpassword1"),
                auth_service=auth_service,
            )
        assert exc_bad.value.status_code == 401

    with pytest.raises(AppError) as exc_rate:
        login_user(
            payload=LoginInputDto(email="ion.rusu@scamguard.md", password="journalist2026"),
            auth_service=auth_service,
        )
    assert exc_rate.value.status_code == 429
    assert exc_rate.value.code == "RATE_LIMITED"

    # Admin login succeeds, refresh rotates tokens, and logout revokes access token
    admin_session = login_user(
        payload=LoginInputDto(email="elena.botnari@scamguard.md", password="scamguard2026"),
        auth_service=auth_service,
    )
    assert admin_session.user.role == "admin"

    me = get_me(token=admin_session.access_token, auth_service=auth_service)
    assert me.email == "elena.botnari@scamguard.md"

    refreshed = refresh_user_token(
        payload=RefreshTokenInputDto(refreshToken=admin_session.refresh_token),
        auth_service=auth_service,
    )
    assert refreshed.access_token != admin_session.access_token

    logout_user(token=refreshed.access_token, auth_service=auth_service)
    with pytest.raises(AppError) as exc_revoked:
        get_me(token=refreshed.access_token, auth_service=auth_service)
    assert exc_revoked.value.status_code == 401
    assert exc_revoked.value.code == "TOKEN_REVOKED"


def test_rbac_enforcement_across_visitor_journalist_and_admin_roles() -> None:
    auth_service = _build_services()

    # 1. Visitor (no token) is rejected with 401
    with pytest.raises(AppError) as exc_visitor:
        auth_service.require_roles(None, ("journalist", "admin"))
    assert exc_visitor.value.status_code == 401

    # 2. Journalist passes a journalist/admin check but is rejected with 403 on an admin-only one
    journalist_session = login_user(
        payload=LoginInputDto(email="ion.rusu@scamguard.md", password="journalist2026"),
        auth_service=auth_service,
    )
    allowed = auth_service.require_roles(journalist_session.access_token, ("journalist", "admin"))
    assert allowed.role == "journalist"
    with pytest.raises(AppError) as exc_forbidden:
        auth_service.require_roles(journalist_session.access_token, ("admin",))
    assert exc_forbidden.value.status_code == 403
    assert exc_forbidden.value.code == "FORBIDDEN"

    # 3. Admin passes both checks
    admin_session = login_user(
        payload=LoginInputDto(email="elena.botnari@scamguard.md", password="scamguard2026"),
        auth_service=auth_service,
    )
    assert auth_service.require_roles(admin_session.access_token, ("admin",)).role == "admin"

    # OpenAPI schema includes the auth routes; the thresholds editor is gone
    openapi_paths = create_app().openapi()["paths"]
    for path in ("register", "verify-email", "resend-code", "login", "refresh", "logout", "me"):
        assert f"/api/v1/auth/{path}" in openapi_paths
    assert "/api/v1/admin/parameters" not in openapi_paths


def test_account_age_comes_from_creation_date_and_demo_users_are_opt_in(monkeypatch) -> None:
    from app.services.auth_service import _account_age_days

    assert _account_age_days("2026-01-01T00:00:00Z") > 0
    assert _account_age_days("not a date") == 0
    from datetime import UTC, datetime

    assert _account_age_days(datetime.now(UTC).isoformat()) == 0

    monkeypatch.delenv("SCAMGUARD_SEED_DEMO_USERS", raising=False)
    db_manager = DatabaseManager(":memory:")
    repo = SqliteUserRepository(db_manager=db_manager, hasher=PasswordHasher(iterations=1_000))
    assert repo.get_by_email("elena.botnari@scamguard.md") is None
    assert repo.get_by_email("ion.rusu@scamguard.md") is None


def test_idempotent_verification_and_unverified_reregistration() -> None:
    auth_service = _build_services()

    reg = register_user(
        payload=RegisterInputDto(
            username="resilient_user",
            fullName="Resilient User",
            email="resilient@newsroom.md",
            organization="Investigative Hub",
            password="StrongPassword2026!",
        ),
        auth_service=auth_service,
    )
    assert reg.requires_verification is True
    assert reg.code is not None

    # Re-registering with same email before verifying should re-issue code
    rereg = register_user(
        payload=RegisterInputDto(
            username="resilient_user",
            fullName="Resilient User",
            email="resilient@newsroom.md",
            organization="Investigative Hub",
            password="StrongPassword2026!",
        ),
        auth_service=auth_service,
    )
    assert rereg.requires_verification is True
    assert rereg.code is not None

    # Verify with the newly issued code
    session = verify_user_email(
        payload=VerifyEmailInputDto(email="resilient@newsroom.md", code=rereg.code),
        auth_service=auth_service,
    )
    assert session.user.is_verified is True

    # Idempotent re-verify (e.g. accidental double submit) returns the session without error
    session_repeat = verify_user_email(
        payload=VerifyEmailInputDto(email="resilient@newsroom.md", code=rereg.code),
        auth_service=auth_service,
    )
    assert session_repeat.user.id == session.user.id
    assert session_repeat.user.is_verified is True
