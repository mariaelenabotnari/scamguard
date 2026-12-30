"""Posts that no other channel repeated, as one account sees them."""

from collections.abc import Sequence

from app.dtos.group_dto import SinglePostDto, SinglePostsDto
from app.repositories.analysis_repository import AnalysisRepository, SinglePostFilter
from app.services.group_service import label_dto
from app.services.period import Period
from app.services.time_format import display_time


class SinglePostService:
    def __init__(self, repo: AnalysisRepository) -> None:
        self._repo = repo

    def list_posts(
        self,
        user_id: str,
        *,
        period: Period,
        channel_ids: Sequence[str] = (),
        followed_only: bool = False,
        flagged_only: bool = False,
        narrative: str | None = None,
        query: str = "",
        page: int = 1,
        per_page: int = 20,
        checking: bool = False,
    ) -> SinglePostsDto:
        """Newest first. Shows the account's channels and the built-in list, never a channel that
        only another account follows."""
        wanted = SinglePostFilter(
            user_id=user_id,
            period=period,
            channel_ids=tuple(channel_ids),
            followed_only=followed_only,
            flagged_only=flagged_only,
            narrative=narrative,
            query=query,
        )
        total, unchecked = self._repo.count_single_posts(wanted)
        rows = self._repo.single_post_rows(wanted, limit=per_page, offset=(page - 1) * per_page)
        return SinglePostsDto(
            total=total,
            unchecked=unchecked,
            checking=checking,
            posts=[
                SinglePostDto(
                    id=str(r["message_id"]),
                    channel_id=str(r["channel_id"]),
                    handle=str(r["handle"]),
                    title=str(r["title"]),
                    followed=bool(r["followed"]),
                    posted_at=display_time(int(r["posted_at"])),
                    text=str(r["text"]),
                    label=label_dto(r),
                    url=r["post_link"],
                )
                for r in rows
            ],
        )
