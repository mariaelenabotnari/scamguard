"""DTOs for the same message posted by several channels."""

from typing import Literal

from pydantic import Field

from app.dtos.watchlist_dto import (
    CamelModel,
    ChannelPartnerDto,
    FollowedChannelDto,
    ScorePointDto,
)

MatchKind = Literal["forward", "exact", "near", "reworded"]
# "not_checked": no narrative model is installed. Never a verdict that something is fake.
LabelStatus = Literal["possible_narrative", "no_narrative", "not_checked"]


class NarrativeLabelDto(CamelModel):
    status: LabelStatus
    narrative: str | None = None
    score: float | None = None


class GroupChannelDto(CamelModel):
    """One channel's first post of the message."""

    channel_id: str
    handle: str
    title: str
    # False for channels only other accounts follow; they are shown as evidence.
    followed: bool
    posted_at: str
    delay_seconds: int
    similarity: float
    # How the post relates to the first one; None for the first post itself.
    match_kind: MatchKind | None = None
    url: str | None = None


class PostGroupDto(CamelModel):
    id: str
    text: str
    label: NarrativeLabelDto
    match_kind: MatchKind
    average_similarity: float
    channels_count: int
    posts_count: int
    span_seconds: int
    first_posted_at: str
    last_posted_at: str
    channels: list[GroupChannelDto]


class DiffTokenDto(CamelModel):
    text: str
    is_changed: bool = False


class GroupPostDto(GroupChannelDto):
    id: str
    is_deleted_at_source: bool
    text: str
    # Word differences from the first post; empty when the wording has nothing in common.
    diff: list[DiffTokenDto] = Field(default_factory=list)


class PostGroupDetailDto(PostGroupDto):
    posts: list[GroupPostDto]


class ChannelDetailDto(FollowedChannelDto):
    history: list[ScorePointDto]
    partners: list[ChannelPartnerDto]
    groups: list[PostGroupDto]


class AnalysisStatusDto(CamelModel):
    state: Literal["idle", "running"]
    stage: str | None = None
    last_finished_at: str | None = None
    failed: bool = False
    narrative_model_installed: bool


class SuggestionDto(CamelModel):
    """A channel the account doesn't follow that posts the same messages as its channels."""

    channel_id: str
    handle: str
    title: str
    shared_count: int
    median_gap_seconds: int
    with_channels: list[str]
    category: str | None = None
    note: str | None = None
    source_url: str | None = None


class SuggestionsDto(CamelModel):
    downloading: bool
    checked_channels: int
    listed_channels: int
    channels: list[SuggestionDto]


class SinglePostDto(CamelModel):
    """A post that no other collected channel repeated."""

    id: str
    channel_id: str
    handle: str
    title: str
    # False for channels of the built-in list that the account doesn't follow.
    followed: bool
    posted_at: str
    text: str
    label: NarrativeLabelDto
    url: str | None = None


class SinglePostsDto(CamelModel):
    """One page of posts, and how many there are in total."""

    total: int
    # Posts of the same channels and period that the model hasn't read yet.
    unchecked: int
    checking: bool
    posts: list[SinglePostDto]


class AlertDto(CamelModel):
    id: str
    severity: Literal["high", "medium", "low"]
    created_at: str
    group: PostGroupDto


class SearchMessageHitDto(CamelModel):
    id: str
    channel_id: str
    handle: str
    posted_at: str
    snippet: str
    group_id: str | None = None
    url: str | None = None


class SearchResultsDto(CamelModel):
    query: str
    channels: list[FollowedChannelDto]
    messages: list[SearchMessageHitDto]
    groups: list[PostGroupDto]
