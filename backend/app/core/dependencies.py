"""Dependency injection wiring for services, security primitives, and repositories."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from fastapi import Depends, Header

from app.core.config import Settings, get_settings, resolve_secret_key
from app.core.security import LoginRateLimiter, PasswordHasher, TokenManager
from app.db.database import DatabaseManager, get_database_manager
from app.dtos.auth_dto import AuthUserDto
from app.repositories.cluster_repository import SqliteClusterRepository
from app.repositories.message_repository import SqliteMessageRepository
from app.repositories.user_repository import SqliteParameterRepository, SqliteUserRepository
from app.repositories.watchlist_repository import SqliteWatchlistRepository
from app.services.alert_service import AlertService, IAlertService
from app.services.analysis_pipeline_service import (
    AnalysisPipelineService,
    IAnalysisPipelineService,
)
from app.services.auth_service import AuthService, IAuthService
from app.services.clustering_service import ClusteringService, IClusteringService
from app.services.collector_service import (
    ICollectorService,
    TelegramCollectorService,
)
from app.services.dashboard_service import DashboardService, IDashboardService
from app.services.export_service import ExportService, IExportService
from app.services.health_service import HealthService, IHealthService
from app.services.narrative_classifier_service import (
    INarrativeClassifierService,
    NarrativeClassifierService,
)
from app.services.scoring_service import IScoringService, ScoringService
from app.services.search_service import ISearchService, SearchService
from app.services.similarity_service import SimilarityService
from app.services.telegram_client import (
    ITelegramClientAdapter,
    TelethonClientAdapter,
    UnconfiguredTelegramClientAdapter,
)
from app.services.text_normaliser import TextNormaliser
from app.services.watchlist_service import IWatchlistService, WatchlistService

SettingsDep = Annotated[Settings, Depends(get_settings)]
DatabaseDep = Annotated[DatabaseManager, Depends(get_database_manager)]

_default_hasher = PasswordHasher()
_default_rate_limiter = LoginRateLimiter()


@lru_cache
def get_token_manager() -> TokenManager:
    return TokenManager(secret_key=resolve_secret_key(get_settings()))


def get_health_service(settings: SettingsDep, db_manager: DatabaseDep) -> IHealthService:
    return HealthService(settings=settings, db_manager=db_manager)


def get_auth_service(db_manager: DatabaseDep, settings: SettingsDep) -> IAuthService:
    user_repo = SqliteUserRepository(db_manager=db_manager, hasher=_default_hasher)
    return AuthService(
        user_repo=user_repo,
        hasher=_default_hasher,
        token_manager=get_token_manager(),
        rate_limiter=_default_rate_limiter,
        access_ttl_seconds=settings.access_token_expire_minutes * 60,
        refresh_ttl_seconds=settings.refresh_token_expire_days * 86_400,
    )


def get_watchlist_service(db_manager: DatabaseDep) -> IWatchlistService:
    watchlist_repo = SqliteWatchlistRepository(db_manager=db_manager)
    return WatchlistService(repo=watchlist_repo)


def get_collector_service(db_manager: DatabaseDep) -> ICollectorService:
    settings = get_settings()
    watchlist_repo = SqliteWatchlistRepository(db_manager=db_manager)
    message_repo = SqliteMessageRepository(db_manager=db_manager)
    normaliser = TextNormaliser()

    session_file = Path(settings.telegram_session_path).resolve().with_suffix(".session")
    client: ITelegramClientAdapter
    if settings.telegram_api_id and settings.telegram_api_hash and session_file.exists():
        client = TelethonClientAdapter(
            session_path=settings.telegram_session_path,
            api_id=settings.telegram_api_id,
            api_hash=settings.telegram_api_hash,
        )
    else:
        client = UnconfiguredTelegramClientAdapter()

    return TelegramCollectorService(
        watchlist_repo=watchlist_repo,
        message_repo=message_repo,
        normaliser=normaliser,
        telegram_client=client,
        sleep_fn=lambda _s: None,
    )


def get_clustering_service(db_manager: DatabaseDep) -> IClusteringService:
    message_repo = SqliteMessageRepository(db_manager=db_manager)
    cluster_repo = SqliteClusterRepository(db_manager=db_manager)
    param_repo = SqliteParameterRepository(db_manager=db_manager)
    similarity_service = SimilarityService()
    narrative_classifier = get_narrative_classifier_service(db_manager=db_manager)
    return ClusteringService(
        message_repo=message_repo,
        cluster_repo=cluster_repo,
        param_repo=param_repo,
        similarity_service=similarity_service,
        narrative_classifier=narrative_classifier,
        max_span_minutes=get_settings().cluster_max_span_minutes,
    )


def get_analysis_pipeline_service(db_manager: DatabaseDep) -> IAnalysisPipelineService:
    param_repo = SqliteParameterRepository(db_manager=db_manager)
    message_repo = SqliteMessageRepository(db_manager=db_manager)
    normaliser = TextNormaliser()
    classifier = get_narrative_classifier_service(db_manager=db_manager)
    clustering = get_clustering_service(db_manager=db_manager)
    scoring = get_scoring_service(db_manager=db_manager)
    alert = get_alert_service(db_manager=db_manager)
    return AnalysisPipelineService(
        param_repo=param_repo,
        message_repo=message_repo,
        normaliser=normaliser,
        clustering_service=clustering,
        narrative_classifier=classifier,
        scoring_service=scoring,
        alert_service=alert,
    )


def get_narrative_classifier_service(
    db_manager: DatabaseDep,
) -> INarrativeClassifierService:
    return NarrativeClassifierService(db_manager=db_manager)


def get_scoring_service(db_manager: DatabaseDep) -> IScoringService:
    return ScoringService(db_manager=db_manager)


def get_alert_service(db_manager: DatabaseDep) -> IAlertService:
    return AlertService(db_manager=db_manager)


def get_search_service(
    db_manager: DatabaseDep,
    scoring_service: Annotated[IScoringService, Depends(get_scoring_service)],
    clustering_service: Annotated[IClusteringService, Depends(get_clustering_service)],
) -> ISearchService:
    return SearchService(
        db_manager=db_manager,
        scoring_service=scoring_service,
        clustering_service=clustering_service,
    )


def get_export_service(
    db_manager: DatabaseDep,
    scoring_service: Annotated[IScoringService, Depends(get_scoring_service)],
    clustering_service: Annotated[IClusteringService, Depends(get_clustering_service)],
) -> IExportService:
    return ExportService(
        db_manager=db_manager,
        scoring_service=scoring_service,
        clustering_service=clustering_service,
    )


def get_dashboard_service(db_manager: DatabaseDep) -> IDashboardService:
    return DashboardService(db_manager=db_manager)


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
WatchlistServiceDep = Annotated[IWatchlistService, Depends(get_watchlist_service)]
CollectorServiceDep = Annotated[ICollectorService, Depends(get_collector_service)]
AnalysisPipelineServiceDep = Annotated[
    IAnalysisPipelineService, Depends(get_analysis_pipeline_service)
]
ClusteringServiceDep = Annotated[IClusteringService, Depends(get_clustering_service)]
NarrativeClassifierServiceDep = Annotated[
    INarrativeClassifierService, Depends(get_narrative_classifier_service)
]
ScoringServiceDep = Annotated[IScoringService, Depends(get_scoring_service)]
AlertServiceDep = Annotated[IAlertService, Depends(get_alert_service)]
SearchServiceDep = Annotated[ISearchService, Depends(get_search_service)]
ExportServiceDep = Annotated[IExportService, Depends(get_export_service)]
DashboardServiceDep = Annotated[IDashboardService, Depends(get_dashboard_service)]
BearerTokenDep = Annotated[str | None, Depends(extract_bearer_token)]


def get_current_user(token: BearerTokenDep, auth_service: AuthServiceDep) -> AuthUserDto:
    return auth_service.require_user(token)


CurrentUserDep = Annotated[AuthUserDto, Depends(get_current_user)]
