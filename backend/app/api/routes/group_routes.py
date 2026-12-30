"""Routes for messages posted by several channels, and the alerts about them."""

from datetime import date
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query

from app.core.dependencies import (
    AnalysisRunnerDep,
    CurrentUserDep,
    DirectoryRunnerDep,
    GroupServiceDep,
    SinglePostServiceDep,
)
from app.core.errors import AppError
from app.dtos.dashboard_dto import ShellSummaryDto
from app.dtos.group_dto import (
    AlertDto,
    PostGroupDetailDto,
    PostGroupDto,
    SinglePostsDto,
    SuggestionsDto,
)
from app.services.period import ALL_TIME, Period

router = APIRouter(prefix="/api/v1", tags=["groups"])

_FIRST_DATE, _LAST_DATE = date(2013, 1, 1), date(2100, 1, 1)  # Telegram started in 2013


def read_period(
    days: Annotated[int | None, Query(ge=1, le=365)] = None,
    first: Annotated[date | None, Query(alias="from", ge=_FIRST_DATE, le=_LAST_DATE)] = None,
    last: Annotated[date | None, Query(alias="to", ge=_FIRST_DATE, le=_LAST_DATE)] = None,
) -> Period:
    """`days` back from now, or whole days `from`-`to` in Chisinau time; dates win over `days`."""
    if first and last and first > last:
        raise AppError(
            code="INVALID_PERIOD",
            message="The first date must not be after the last date.",
            status_code=422,
        )
    if first or last:
        return Period.between(first, last)
    return Period.last_days(days) if days else ALL_TIME


def _ids(value: str) -> list[str]:
    return [part.strip() for part in value.split(",") if part.strip()]


PeriodDep = Annotated[Period, Depends(read_period)]


@router.get("/groups", response_model=list[PostGroupDto])
def list_groups(
    user: CurrentUserDep,
    groups: GroupServiceDep,
    period: PeriodDep,
    channels: Annotated[str, Query(description="Comma-separated channel ids")] = "",
    narrative: Annotated[str | None, Query(max_length=60)] = None,
    flagged: bool = False,
    q: Annotated[str, Query(max_length=200)] = "",
) -> list[PostGroupDto]:
    return groups.list_groups(
        user.id,
        period=period,
        channel_ids=_ids(channels),
        narrative=narrative,
        flagged_only=flagged,
        query=q,
    )


@router.get("/groups/{group_id}", response_model=PostGroupDetailDto)
def get_group(user: CurrentUserDep, group_id: str, groups: GroupServiceDep) -> PostGroupDetailDto:
    return groups.get_group(user.id, group_id)


@router.get("/single-posts", response_model=SinglePostsDto)
def list_single_posts(
    user: CurrentUserDep,
    single_posts: SinglePostServiceDep,
    runner: AnalysisRunnerDep,
    period: PeriodDep,
    channels: Annotated[str, Query(description="Comma-separated channel ids")] = "",
    followed: Annotated[bool, Query(description="Only channels on the account's list")] = False,
    narrative: Annotated[str | None, Query(max_length=60)] = None,
    flagged: bool = False,
    q: Annotated[str, Query(max_length=200)] = "",
    page: Annotated[int, Query(ge=1, le=100_000)] = 1,
    per_page: Annotated[int, Query(alias="perPage", ge=1, le=100)] = 20,
) -> SinglePostsDto:
    """Posts of all collected channels that no other channel repeated."""
    return single_posts.list_posts(
        user.id,
        period=period,
        channel_ids=_ids(channels),
        followed_only=followed,
        flagged_only=flagged,
        narrative=narrative,
        query=q,
        page=page,
        per_page=per_page,
        checking=runner.is_running,
    )


@router.get("/suggestions", response_model=SuggestionsDto)
def list_suggestions(
    user: CurrentUserDep,
    groups: GroupServiceDep,
    directory: DirectoryRunnerDep,
    period: PeriodDep,
) -> SuggestionsDto:
    """Channels not on the account's list that post the same messages as its channels."""
    return SuggestionsDto(
        downloading=directory.running,
        checked_channels=directory.done,
        listed_channels=len(directory.entries),
        channels=groups.suggestions(user.id, period, directory.entries),
    )


@router.get("/narratives", response_model=dict[str, str])
def list_narratives(user: CurrentUserDep, groups: GroupServiceDep) -> dict[str, str]:
    """Filter value -> name, for every narrative the model can recognise."""
    return groups.narratives()


@router.get("/alerts", response_model=list[AlertDto])
def list_alerts(
    user: CurrentUserDep,
    groups: GroupServiceDep,
    severity: Literal["high", "medium", "low"] | None = None,
) -> list[AlertDto]:
    return groups.list_alerts(user.id, severity)


@router.post("/alerts/{alert_id}/dismiss", status_code=204)
def dismiss_alert(user: CurrentUserDep, alert_id: str, groups: GroupServiceDep) -> None:
    groups.dismiss_alert(user.id, alert_id)


@router.post("/alerts/dismiss-all", status_code=204)
def dismiss_all_alerts(user: CurrentUserDep, groups: GroupServiceDep) -> None:
    groups.dismiss_all_alerts(user.id)


@router.get("/meta/shell-summary", response_model=ShellSummaryDto)
def get_shell_summary(user: CurrentUserDep, groups: GroupServiceDep) -> ShellSummaryDto:
    return ShellSummaryDto(unreadAlertsCount=groups.count_alerts(user.id))
