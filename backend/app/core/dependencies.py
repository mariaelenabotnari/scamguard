"""Dependency injection wiring for services, security primitives, and repositories."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Header

from app.core.config import Settings, get_settings, resolve_secret_key
from app.core.security import LoginRateLimiter, PasswordHasher, TokenManager
from app.db.database import DatabaseManager, get_database_manager
from app.dtos.auth_dto import AuthUserDto
from app.repositories.analysis_repository import AnalysisRepository
from app.repositories.email_code_repository import SqliteEmailCodeRepository
from app.repositories.message_repository import SqliteMessageRepository
from app.repositories.user_repository import SqliteUserRepository
from app.repositories.watchlist_repository import SqliteWatchlistRepository
from app.services.analysis_service import AnalysisRunner, AnalysisService
from app.services.auth_service import AuthService, IAuthService
from app.services.channel_directory import CHANNELS
from app.services.collector_service import TelegramCollectorService
from app.services.directory_service import DirectoryRunner
from app.services.email_code_service import EmailCodeService
from app.services.email_sender import IEmailSender, SmtpEmailSender
from app.services.export_service import ExportService
from app.services.group_service import GroupService
from app.services.health_service import HealthService, IHealthService
from app.services.narrative_model import NarrativeModel
from app.services.search_service import SearchService
from app.services.single_post_service import SinglePostService
from app.services.telegram_client import (
    ITelegramClientAdapter,
    TelethonClientAdapter,
    UnconfiguredTelegramClientAdapter,
)
from app.services.text_embedder import SentenceEmbedder
from app.services.text_normaliser import TextNormaliser
from app.services.watchlist_service import WatchlistService

SettingsDep = Annotated[Settings, Depends(get_settings)]
DatabaseDep = Annotated[DatabaseManager, Depends(get_database_manager)]

_default_hasher = PasswordHasher()
_default_rate_limiter = LoginRateLimiter()


@lru_cache
def get_token_manager() -> TokenManager:
    return TokenManager(secret_key=resolve_secret_key(get_settings()))


def get_health_service(settings: SettingsDep, db_manager: DatabaseDep) -> IHealthService:
    return HealthService(settings=settings, db_manager=db_manager)


def get_email_sender(settings: SettingsDep) -> IEmailSender:
    return SmtpEmailSender(
        host=settings.smtp_host,
        port=settings.smtp_port,
        username=settings.smtp_username,
        password=settings.smtp_password,
        sender=settings.smtp_from,
    )


EmailSenderDep = Annotated[IEmailSender, Depends(get_email_sender)]


def get_auth_service(
    db_manager: DatabaseDep, settings: SettingsDep, email_sender: EmailSenderDep
) -> IAuthService:
    user_repo = SqliteUserRepository(db_manager=db_manager, hasher=_default_hasher)
    return AuthService(
        user_repo=user_repo,
        hasher=_default_hasher,
        token_manager=get_token_manager(),
        rate_limiter=_default_rate_limiter,
        email_codes=EmailCodeService(
            SqliteEmailCodeRepository(db_manager), email_sender, get_token_manager()
        ),
        access_ttl_seconds=settings.access_token_expire_minutes * 60,
        refresh_ttl_seconds=settings.refresh_token_expire_days * 86_400,
    )


@lru_cache
def get_narrative_model() -> NarrativeModel:
    return NarrativeModel(get_settings().narrative_model_dir)


@lru_cache
def get_text_embedder() -> SentenceEmbedder:
    return SentenceEmbedder()


def build_analysis_service(db_manager: DatabaseManager) -> AnalysisService:
    return AnalysisService(
        db_manager=db_manager,
        narrative_model=get_narrative_model(),
        embedder=get_text_embedder(),
        flag_threshold=get_settings().narrative_flag_threshold,
    )


@lru_cache
def get_analysis_runner() -> AnalysisRunner:
    main_db = get_database_manager()

    def build() -> AnalysisService:
        # Its own connection, so a long run never holds up or half-commits a request's work.
        path = main_db.sqlite_path
        return build_analysis_service(main_db if path == ":memory:" else DatabaseManager(path))

    return AnalysisRunner(build, get_narrative_model())


AnalysisRunnerDep = Annotated[AnalysisRunner, Depends(get_analysis_runner)]


@lru_cache
def get_telegram_client() -> ITelegramClientAdapter:
    """One client for the whole app: a session file can only be opened once."""
    settings = get_settings()
    session_file = Path(settings.telegram_session_path).resolve().with_suffix(".session")
    if settings.telegram_api_id and settings.telegram_api_hash and session_file.exists():
        return TelethonClientAdapter(
            session_path=settings.telegram_session_path,
            api_id=settings.telegram_api_id,
            api_hash=settings.telegram_api_hash,
        )
    return UnconfiguredTelegramClientAdapter()


TelegramClientDep = Annotated[ITelegramClientAdapter, Depends(get_telegram_client)]


def get_collector_service(
    db_manager: DatabaseDep, client: TelegramClientDep, runner: AnalysisRunnerDep
) -> TelegramCollectorService:
    return TelegramCollectorService(
        watchlist_repo=SqliteWatchlistRepository(db_manager),
        message_repo=SqliteMessageRepository(db_manager),
        normaliser=TextNormaliser(),
        telegram_client=client,
        max_wait_seconds=20,
        on_new_posts=runner.request,
    )


@lru_cache
def get_directory_runner() -> DirectoryRunner:
    main_db = get_database_manager()
    settings = get_settings()
    analysis = get_analysis_runner()

    def build() -> TelegramCollectorService:
        path = main_db.sqlite_path
        db = main_db if path == ":memory:" else DatabaseManager(path)
        return TelegramCollectorService(
            watchlist_repo=SqliteWatchlistRepository(db),
            message_repo=SqliteMessageRepository(db),
            normaliser=TextNormaliser(),
            telegram_client=get_telegram_client(),
        )

    entries = CHANNELS if settings.suggested_channels else ()
    return DirectoryRunner(build, entries, settings.suggested_channels_days, analysis.request)


DirectoryRunnerDep = Annotated[DirectoryRunner, Depends(get_directory_runner)]


def get_analysis_repository(db_manager: DatabaseDep) -> AnalysisRepository:
    return AnalysisRepository(db_manager)


AnalysisRepositoryDep = Annotated[AnalysisRepository, Depends(get_analysis_repository)]


def get_group_service(db_manager: DatabaseDep, repo: AnalysisRepositoryDep) -> GroupService:
    return GroupService(repo, SqliteWatchlistRepository(db_manager))


GroupServiceDep = Annotated[GroupService, Depends(get_group_service)]


def get_single_post_service(repo: AnalysisRepositoryDep) -> SinglePostService:
    return SinglePostService(repo)


SinglePostServiceDep = Annotated[SinglePostService, Depends(get_single_post_service)]


def get_watchlist_service(
    db_manager: DatabaseDep, repo: AnalysisRepositoryDep, groups: GroupServiceDep
) -> WatchlistService:
    return WatchlistService(SqliteWatchlistRepository(db_manager), repo, groups)


WatchlistServiceDep = Annotated[WatchlistService, Depends(get_watchlist_service)]


def get_search_service(
    repo: AnalysisRepositoryDep, watchlist: WatchlistServiceDep, groups: GroupServiceDep
) -> SearchService:
    return SearchService(repo, watchlist, groups)


def get_export_service(
    db_manager: DatabaseDep, watchlist: WatchlistServiceDep, groups: GroupServiceDep
) -> ExportService:
    return ExportService(db_manager, watchlist, groups)


def extract_bearer_token(
    authorization: Annotated[str | None, Header()] = None,
) -> str | None:
    if not authorization:
        return None
    if authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return authorization.strip()


HealthServiceDep = Annotated[IHealthService, Depends(get_health_service)]
AuthServiceDep = Annotated[IAuthService, Depends(get_auth_service)]
CollectorServiceDep = Annotated[TelegramCollectorService, Depends(get_collector_service)]
SearchServiceDep = Annotated[SearchService, Depends(get_search_service)]
ExportServiceDep = Annotated[ExportService, Depends(get_export_service)]
BearerTokenDep = Annotated[str | None, Depends(extract_bearer_token)]


def get_current_user(token: BearerTokenDep, auth_service: AuthServiceDep) -> AuthUserDto:
    return auth_service.require_user(token)


CurrentUserDep = Annotated[AuthUserDto, Depends(get_current_user)]
