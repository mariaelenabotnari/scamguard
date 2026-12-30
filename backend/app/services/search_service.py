"""Search in the channels an account follows: channels, posts and shared messages."""

from app.dtos.group_dto import SearchMessageHitDto, SearchResultsDto
from app.repositories.analysis_repository import AnalysisRepository
from app.services.group_service import GroupService
from app.services.text_fold import fold
from app.services.time_format import display_time, to_epoch
from app.services.watchlist_service import WatchlistService

MAX_MESSAGES = 50
_SNIPPET_LENGTH = 240


def _snippet(text: str, needle: str) -> str:
    """The part of the text around the first match."""
    text = " ".join(text.split())
    position = max(0, fold(text).find(needle))
    start = max(0, position - 80)
    end = start + _SNIPPET_LENGTH
    return ("…" if start else "") + text[start:end].strip() + ("…" if end < len(text) else "")


class SearchService:
    def __init__(
        self, repo: AnalysisRepository, watchlist: WatchlistService, groups: GroupService
    ) -> None:
        self._repo = repo
        self._watchlist = watchlist
        self._groups = groups

    def search(self, user_id: str, query: str) -> SearchResultsDto:
        query = query.strip()
        needle = fold(" ".join(query.split()))
        if not needle:
            return SearchResultsDto(query=query, channels=[], messages=[], groups=[])
        messages = []
        for row in self._repo.iter_messages(user_id):
            text = " ".join(str(row["text"]).split())
            if needle not in fold(text):
                continue
            messages.append(
                SearchMessageHitDto(
                    id=str(row["id"]),
                    channel_id=str(row["channel_id"]),
                    handle=str(row["handle"]),
                    posted_at=display_time(to_epoch(str(row["posted_at"]))),
                    snippet=_snippet(text, needle),
                    group_id=row["group_id"],
                    url=row["post_link"],
                )
            )
            if len(messages) == MAX_MESSAGES:
                break
        return SearchResultsDto(
            query=query,
            channels=[
                c
                for c in self._watchlist.list_channels(user_id)
                if needle in fold(f"{c.handle}\n{c.title}")
            ],
            messages=messages,
            groups=self._groups.list_groups(user_id, query=query),
        )
