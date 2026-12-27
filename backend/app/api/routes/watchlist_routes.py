"""Routes for the channels an account follows."""

from fastapi import APIRouter

from app.core.dependencies import (
    CollectorServiceDep,
    CurrentUserDep,
    DirectoryRunnerDep,
    WatchlistServiceDep,
)
from app.dtos.group_dto import ChannelDetailDto
from app.dtos.watchlist_dto import AddWatchlistChannelInputDto, FollowedChannelDto

router = APIRouter(prefix="/api/v1/watchlist", tags=["watchlist"])

# Matches the longest look-back period offered on the dashboard.
BACKFILL_DAYS_ON_ADD = 30


@router.get("", response_model=list[FollowedChannelDto])
def list_channels(user: CurrentUserDep, watchlist: WatchlistServiceDep) -> list[FollowedChannelDto]:
    return watchlist.list_channels(user.id)


@router.post("", response_model=FollowedChannelDto, status_code=201)
def add_channel(
    payload: AddWatchlistChannelInputDto,
    user: CurrentUserDep,
    watchlist: WatchlistServiceDep,
    collector: CollectorServiceDep,
    directory: DirectoryRunnerDep,
) -> FollowedChannelDto:
    """Looks the channel up on Telegram, puts it on the account's list and downloads its last
    30 days of posts. The comparison with other channels then runs in the background."""
    channel = collector.add_channel(user.id, payload.handle_or_url, BACKFILL_DAYS_ON_ADD)
    directory.request()
    return watchlist.get_channel(user.id, channel.id)


@router.get("/{channel_id}", response_model=ChannelDetailDto)
def get_channel(
    channel_id: str, user: CurrentUserDep, watchlist: WatchlistServiceDep
) -> ChannelDetailDto:
    return watchlist.get_detail(user.id, channel_id)


@router.post("/{channel_id}/toggle", response_model=FollowedChannelDto)
def toggle_channel(
    channel_id: str, user: CurrentUserDep, watchlist: WatchlistServiceDep
) -> FollowedChannelDto:
    """Pauses or resumes downloading new posts for this account."""
    return watchlist.toggle_status(user.id, channel_id)


@router.delete("/{channel_id}", status_code=204)
def remove_channel(channel_id: str, user: CurrentUserDep, watchlist: WatchlistServiceDep) -> None:
    watchlist.remove_channel(user.id, channel_id)
