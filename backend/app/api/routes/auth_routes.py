"""Routes for creating an account, logging in, refreshing the session, and logging out."""

from typing import Annotated

from fastapi import APIRouter, Cookie, Response

from app.core.dependencies import AuthServiceDep, BearerTokenDep, CurrentUserDep, SettingsDep
from app.dtos.auth_dto import (
    AuthSessionDto,
    AuthUserDto,
    CodeChallengeDto,
    LoginInputDto,
    RegisterInputDto,
    ResendCodeInputDto,
    VerifyCodeInputDto,
)
from app.services.auth_service import IssuedSession

PREFIX = "/api/v1/auth"
REFRESH_COOKIE = "scamguard_refresh"

router = APIRouter(prefix=PREFIX, tags=["auth"])

RefreshCookieDep = Annotated[str | None, Cookie(alias=REFRESH_COOKIE)]


def _open(response: Response, issued: IssuedSession, secure: bool) -> AuthSessionDto:
    """Puts the refresh token where page scripts can't read it and other sites can't send it."""
    response.set_cookie(
        REFRESH_COOKIE,
        issued.refresh_token,
        path=PREFIX,
        httponly=True,
        samesite="strict",
        secure=secure,
    )
    response.headers["Cache-Control"] = "no-store"
    return issued.session


@router.post("/register", response_model=CodeChallengeDto, status_code=202)
def register_user(payload: RegisterInputDto, auth_service: AuthServiceDep) -> CodeChallengeDto:
    return auth_service.register(payload)


@router.post("/login", response_model=CodeChallengeDto, status_code=202)
def login_user(payload: LoginInputDto, auth_service: AuthServiceDep) -> CodeChallengeDto:
    return auth_service.login(payload)


@router.post("/code/resend", response_model=CodeChallengeDto, status_code=202)
def resend_code(payload: ResendCodeInputDto, auth_service: AuthServiceDep) -> CodeChallengeDto:
    return auth_service.resend_code(payload.challenge_id)


@router.post("/code/verify", response_model=AuthSessionDto)
def verify_code(
    payload: VerifyCodeInputDto,
    response: Response,
    auth_service: AuthServiceDep,
    settings: SettingsDep,
) -> AuthSessionDto:
    return _open(response, auth_service.verify_code(payload), settings.is_production)


@router.post("/refresh", response_model=AuthSessionDto)
def refresh_user_token(
    response: Response,
    auth_service: AuthServiceDep,
    settings: SettingsDep,
    refresh_token: RefreshCookieDep = None,
) -> AuthSessionDto:
    return _open(response, auth_service.refresh(refresh_token), settings.is_production)


@router.post("/logout")
def logout_user(
    response: Response,
    token: BearerTokenDep,
    auth_service: AuthServiceDep,
    refresh_token: RefreshCookieDep = None,
) -> dict[str, str]:
    auth_service.logout(token, refresh_token)
    response.delete_cookie(REFRESH_COOKIE, path=PREFIX, httponly=True, samesite="strict")
    return {"status": "logged_out"}


@router.get("/me", response_model=AuthUserDto)
def get_me(user: CurrentUserDep) -> AuthUserDto:
    return user
