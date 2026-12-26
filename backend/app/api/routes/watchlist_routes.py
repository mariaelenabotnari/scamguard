"""HTTP routes for Telegram channel watchlist CRUD and pagination."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.core.dependencies import (
    AuthServiceDep,
    BearerTokenDep,
    CollectorServiceDep,
    WatchlistServiceDep,
)
from app.dtos.watchlist_dto import (
    AddWatchlistChannelInputDto,
    PaginatedWatchlistResponseDto,
    WatchlistChannelDto,
)

router = APIRouter(prefix="/api/v1/watchlist", tags=["watchlist"])

# Matches the longest look-back period offered on the dashboard.
BACKFILL_DAYS_ON_ADD = 30


@router.get("", response_model=PaginatedWatchlistResponseDto)
def list_watchlist_channels(
    watchlist_service: WatchlistServiceDep,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=500, alias="pageSize")] = 50,
) -> PaginatedWatchlistResponseDto:
    return watchlist_service.list_channels(page=page, page_size=page_size)


@router.post("", response_model=WatchlistChannelDto, status_code=201)
def add_watchlist_channel(
    payload: AddWatchlistChannelInputDto,
    token: BearerTokenDep,
    auth_service: AuthServiceDep,
    watchlist_service: WatchlistServiceDep,
    collector_service: CollectorServiceDep = None,  # type: ignore[assignment]
) -> WatchlistChannelDto:
    """Adds a public channel. With Telegram connected the channel is looked up (real title,
    subscribers, language) and its last 30 days of posts are downloaded."""
    user = auth_service.require_roles(token, ("journalist", "admin"))
    if collector_service is None:
        return watchlist_service.add_channel(payload, added_by=user.email)
    return collector_service.resolve_and_add_channel(
        payload.handle_or_url, added_by=user.email, backfill_days=BACKFILL_DAYS_ON_ADD
    )


@router.post("/{channel_id}/toggle", response_model=WatchlistChannelDto)
def toggle_watchlist_channel(
    channel_id: str,
    token: BearerTokenDep,
    auth_service: AuthServiceDep,
    watchlist_service: WatchlistServiceDep,
) -> WatchlistChannelDto:
    auth_service.require_roles(token, ("journalist", "admin"))
    return watchlist_service.toggle_status(channel_id)


@router.post("/{channel_id}/remove")
def remove_watchlist_channel(
    channel_id: str,
    token: BearerTokenDep,
    auth_service: AuthServiceDep,
    watchlist_service: WatchlistServiceDep,
) -> dict[str, str]:
    auth_service.require_roles(token, ("journalist", "admin"))
    watchlist_service.remove_channel(channel_id)
    return {"status": "removed", "channelId": channel_id}
