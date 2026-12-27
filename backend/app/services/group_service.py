"""Messages posted by several channels, as one account sees them, and the alerts about them."""

import sqlite3
import time
from collections.abc import Sequence
from typing import cast

from app.core.errors import AppError
from app.dtos.group_dto import (
    AlertDto,
    GroupChannelDto,
    GroupPostDto,
    MatchKind,
    NarrativeLabelDto,
    PostGroupDetailDto,
    PostGroupDto,
)
from app.repositories.analysis_repository import AnalysisRepository
from app.repositories.watchlist_repository import IWatchlistRepository
from app.services.narrative_model import NARRATIVE_NAMES, narrative_name
from app.services.text_diff import word_diff
from app.services.time_format import display_time

_SEVERITY_ORDER = {"high": 0, "medium": 1, "low": 2}


def fold(text: str) -> str:
    """For searching: ignores case and Romanian diacritics."""
    return text.casefold().translate(str.maketrans("ăâîșşțţ", "aaisstt"))


def label_dto(row: sqlite3.Row) -> NarrativeLabelDto:
    if row["is_flagged"] is None:
        return NarrativeLabelDto(status="not_checked")
    if not row["is_flagged"]:
        return NarrativeLabelDto(status="no_narrative", score=row["flag_score"])
    return NarrativeLabelDto(
        status="possible_narrative",
        narrative=narrative_name(str(row["narrative"])),
        score=row["flag_score"],
    )


class GroupService:
    def __init__(self, repo: AnalysisRepository, channels: IWatchlistRepository) -> None:
        self._repo = repo
        self._channels = channels

    def list_groups(
        self,
        user_id: str,
        *,
        days: int | None = None,
        channel_ids: Sequence[str] = (),
        narrative: str | None = None,
        flagged_only: bool = False,
        query: str = "",
    ) -> list[PostGroupDto]:
        since = int(time.time()) - days * 86_400 if days else 0
        rows = self._repo.group_rows(user_id, since)
        if flagged_only:
            rows = [r for r in rows if r["is_flagged"]]
        if narrative:
            rows = [r for r in rows if r["narrative"] == narrative]
        # Only channels the account follows can be filtered on.
        followed = set(self._channels.list_followed(user_id))
        wanted = set(channel_ids)
        posts_of = self._repo.group_posts([str(r["id"]) for r in rows])
        if wanted:
            rows = [
                r
                for r in rows
                if wanted & followed & {str(p["channel_id"]) for p in posts_of[str(r["id"])]}
            ]
        needle = fold(" ".join(query.split()))
        if needle:
            rows = [
                r
                for r in rows
                if any(
                    needle in fold(" ".join(f"{p['text']} {p['handle']} {p['title']}".split()))
                    for p in posts_of[str(r["id"])]
                )
            ]
        return [self._to_dto(r, posts_of[str(r["id"])], followed) for r in rows]

    def get_group(self, user_id: str, group_id: str) -> PostGroupDetailDto:
        row = next((r for r in self._repo.group_rows(user_id) if r["id"] == group_id), None)
        if row is None:
            raise AppError(
                code="GROUP_NOT_FOUND",
                message="This message group doesn't exist or none of your channels are in it.",
                status_code=404,
            )
        posts = self._repo.group_posts([group_id])[group_id]
        followed = set(self._channels.list_followed(user_id))
        first_text = str(posts[0]["text"])
        return PostGroupDetailDto(
            **self._to_dto(row, posts, followed).model_dump(),
            posts=[
                GroupPostDto(
                    **_channel_dto(p, int(posts[0]["posted_at"]), followed).model_dump(),
                    id=str(p["message_id"]),
                    is_deleted_at_source=bool(p["is_deleted_at_source"]),
                    text=str(p["text"]),
                    diff=word_diff(first_text, str(p["text"])) if position else [],
                )
                for position, p in enumerate(posts)
            ],
        )

    def list_alerts(self, user_id: str, severity: str | None = None) -> list[AlertDto]:
        """Newest message first; the most severe first within one day."""
        groups = {g.id: g for g in self.list_groups(user_id, flagged_only=True)}
        alerts = [
            AlertDto(
                id=str(r["id"]),
                severity=r["severity"],
                created_at=str(r["created_at"]),
                group=groups[str(r["group_id"])],
            )
            for r in self._repo.alert_rows(user_id)
            if str(r["group_id"]) in groups and severity in (None, r["severity"])
        ]
        alerts.sort(key=lambda a: a.group.last_posted_at, reverse=True)
        alerts.sort(key=lambda a: _SEVERITY_ORDER[a.severity])
        alerts.sort(key=lambda a: a.group.last_posted_at[:10], reverse=True)
        return alerts

    def count_alerts(self, user_id: str) -> int:
        return len(self._repo.alert_rows(user_id))

    def dismiss_alert(self, user_id: str, alert_id: str) -> None:
        if alert_id not in {str(r["id"]) for r in self._repo.alert_rows(user_id)}:
            raise AppError(
                code="ALERT_NOT_FOUND", message="This alert doesn't exist.", status_code=404
            )
        self._repo.dismiss_alert(user_id, alert_id)

    @staticmethod
    def narratives() -> dict[str, str]:
        return dict(NARRATIVE_NAMES)

    @staticmethod
    def _to_dto(row: sqlite3.Row, posts: list[sqlite3.Row], followed: set[str]) -> PostGroupDto:
        first_at = int(row["first_posted_at"])
        channels: dict[str, GroupChannelDto] = {}
        for post in posts:
            channel_id = str(post["channel_id"])
            if channel_id not in channels:
                channels[channel_id] = _channel_dto(post, first_at, followed)
        return PostGroupDto(
            id=str(row["id"]),
            text=str(posts[0]["text"]),
            label=label_dto(row),
            match_kind=cast(MatchKind, str(row["match_kind"])),
            average_similarity=float(row["average_similarity"]),
            channels_count=int(row["channels_count"]),
            posts_count=int(row["posts_count"]),
            span_seconds=int(row["last_posted_at"]) - first_at,
            first_posted_at=display_time(first_at),
            last_posted_at=display_time(int(row["last_posted_at"])),
            channels=list(channels.values()),
        )


def _channel_dto(post: sqlite3.Row, first_at: int, followed: set[str]) -> GroupChannelDto:
    return GroupChannelDto(
        channel_id=str(post["channel_id"]),
        handle=str(post["handle"]),
        title=str(post["title"]),
        followed=str(post["channel_id"]) in followed,
        posted_at=display_time(int(post["posted_at"])),
        delay_seconds=int(post["posted_at"]) - first_at,
        similarity=float(post["similarity"]),
        match_kind=cast(MatchKind | None, post["match_kind"]),
        url=post["post_link"],
    )
