"""The channels one account follows, with their risk score."""

from collections import defaultdict
from statistics import median

from app.core.errors import AppError
from app.dtos.group_dto import ChannelDetailDto
from app.dtos.watchlist_dto import (
    ChannelPartnerDto,
    ChannelRiskDto,
    FollowedChannelDto,
    RiskPointsDto,
    ScorePointDto,
    WatchlistStatus,
)
from app.repositories.analysis_repository import AnalysisRepository
from app.repositories.watchlist_repository import IWatchlistRepository
from app.services.group_service import GroupService

_NOT_ANALYSED = ChannelRiskDto(
    score=0,
    band="unknown",
    summary="This channel hasn't been analysed yet.",
    points=RiskPointsDto(narratives=0, partners=0, speed=0, shared_posts=0),
    posts_count=0,
    shared_groups_count=0,
    flagged_groups_count=0,
)


class WatchlistService:
    def __init__(
        self, repo: IWatchlistRepository, analysis: AnalysisRepository, groups: GroupService
    ) -> None:
        self._repo = repo
        self._analysis = analysis
        self._groups = groups

    def list_channels(self, user_id: str) -> list[FollowedChannelDto]:
        """Most recently added first."""
        followed = self._repo.list_followed(user_id)
        channels = {c.id: c for c in self._repo.list_channels(set(followed))}
        risks = self._analysis.latest_risks()
        history = self._analysis.risk_history()
        return [
            FollowedChannelDto(
                **channels[channel_id].model_dump(),
                status=status,
                added_at=added_at,
                risk=risks.get(channel_id, _NOT_ANALYSED),
                score_history=[score for _, score in history.get(channel_id, [])],
            )
            for channel_id, (status, added_at) in followed.items()
            if channel_id in channels
        ]

    def get_channel(self, user_id: str, channel_id: str) -> FollowedChannelDto:
        found = next((c for c in self.list_channels(user_id) if c.id == channel_id), None)
        if found is None:
            raise _not_followed()
        return found

    def get_detail(self, user_id: str, channel_id: str) -> ChannelDetailDto:
        channel = self.get_channel(user_id, channel_id)
        groups = self._groups.list_groups(user_id, channel_ids=[channel_id])
        partners: dict[str, list[tuple[int, bool]]] = defaultdict(list)
        info = {}
        for group in groups:
            own = next(c for c in group.channels if c.channel_id == channel_id)
            for other in group.channels:
                if other.channel_id != channel_id:
                    info[other.channel_id] = other
                    partners[other.channel_id].append(
                        (
                            abs(other.delay_seconds - own.delay_seconds),
                            group.label.status == "possible_narrative",
                        )
                    )
        return ChannelDetailDto(
            **channel.model_dump(),
            history=[
                ScorePointDto(day=day, score=score)
                for day, score in self._analysis.risk_history().get(channel_id, [])
            ],
            partners=sorted(
                (
                    ChannelPartnerDto(
                        channel_id=partner_id,
                        handle=info[partner_id].handle,
                        title=info[partner_id].title,
                        followed=info[partner_id].followed,
                        shared_groups_count=len(shared),
                        flagged_groups_count=sum(flagged for _, flagged in shared),
                        median_gap_seconds=round(median(gap for gap, _ in shared)),
                    )
                    for partner_id, shared in partners.items()
                ),
                key=lambda p: (-p.flagged_groups_count, -p.shared_groups_count, p.handle),
            ),
            groups=groups,
        )

    def toggle_status(self, user_id: str, channel_id: str) -> FollowedChannelDto:
        current = self.get_channel(user_id, channel_id)
        status: WatchlistStatus = "paused" if current.status == "active" else "active"
        self._repo.set_status(user_id, channel_id, status)
        return self.get_channel(user_id, channel_id)

    def remove_channel(self, user_id: str, channel_id: str) -> None:
        """Takes it off this account's list; other accounts keep it."""
        if not self._repo.unfollow(user_id, channel_id):
            raise _not_followed()


def _not_followed() -> AppError:
    return AppError(
        code="CHANNEL_NOT_FOUND", message="This channel isn't on your list.", status_code=404
    )
