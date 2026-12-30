"""DTOs for the channels an account follows, their risk score and their profile page."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from pydantic.alias_generators import to_camel

WatchlistStatus = Literal["active", "paused"]
ChannelLanguage = Literal["RO", "RU", "MIXED"]
# "unknown": nothing has been analysed yet, or no narrative model is installed.
RiskBand = Literal["low", "medium", "high", "unknown"]

_TELEGRAM_URL_PATTERN = re.compile(
    r"^(?:https?://)?(?:www\.)?t\.me/(?:s/)?([a-zA-Z0-9_]{5,32})(?:/\d*)?/?$"
)
_TELEGRAM_HANDLE_PATTERN = re.compile(r"^@?([a-zA-Z0-9_]{5,32})$")


def normalize_telegram_handle(raw_input: str) -> str | None:
    """Turns `@name`, `name` or a t.me link into `@name`; None when it is none of these."""
    trimmed = raw_input.strip()
    match = _TELEGRAM_URL_PATTERN.match(trimmed) or _TELEGRAM_HANDLE_PATTERN.match(trimmed)
    return f"@{match.group(1)}" if match else None


class CamelModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True, alias_generator=to_camel)


class RiskPointsDto(CamelModel):
    """Where the score comes from; the four parts add up to it."""

    narratives: int = Field(ge=0, le=50)
    partners: int = Field(ge=0, le=20)
    speed: int = Field(ge=0, le=15)
    shared_posts: int = Field(ge=0, le=15)


class ChannelRiskDto(CamelModel):
    score: int = Field(ge=0, le=100)
    band: RiskBand
    summary: str
    points: RiskPointsDto
    posts_count: int
    shared_groups_count: int
    flagged_groups_count: int
    main_narrative: str | None = None
    # The same two counts in posts: a channel can post one message several times.
    shared_posts_count: int = 0
    flagged_posts_count: int = 0
    # The channel that posted most of the possible disinformation too, if it did so repeatedly.
    top_partner: str | None = None
    top_partner_count: int = 0
    # Usual time between its possible disinformation and the same message elsewhere.
    typical_gap_seconds: int | None = None


class WatchlistChannelDto(CamelModel):
    """A channel as stored, shared by every account that follows it."""

    id: str
    handle: str
    title: str
    language: ChannelLanguage = "RO"
    subscribers_count: int = 0
    telegram_channel_id: int | None = None
    last_collected_at: str | None = None
    last_error: str | None = None


class FollowedChannelDto(WatchlistChannelDto):
    """A channel on one account's list."""

    status: WatchlistStatus
    added_at: str
    risk: ChannelRiskDto
    # Daily scores, oldest first.
    score_history: list[int] = Field(default_factory=list)


class AddWatchlistChannelInputDto(CamelModel):
    handle_or_url: str = Field(max_length=200)


class ChannelPartnerDto(CamelModel):
    """Another channel that posts the same messages."""

    channel_id: str
    handle: str
    title: str
    followed: bool
    shared_groups_count: int
    flagged_groups_count: int
    median_gap_seconds: int


class ScorePointDto(CamelModel):
    day: str
    score: int
