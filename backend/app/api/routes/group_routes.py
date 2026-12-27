"""Routes for messages posted by several channels, and the alerts about them."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query

from app.core.dependencies import CurrentUserDep, DirectoryRunnerDep, GroupServiceDep
from app.dtos.dashboard_dto import ShellSummaryDto
from app.dtos.group_dto import AlertDto, PostGroupDetailDto, PostGroupDto, SuggestionsDto

router = APIRouter(prefix="/api/v1", tags=["groups"])


@router.get("/groups", response_model=list[PostGroupDto])
def list_groups(
    user: CurrentUserDep,
    groups: GroupServiceDep,
    days: Annotated[int | None, Query(ge=1, le=365)] = None,
    channels: Annotated[str, Query(description="Comma-separated channel ids")] = "",
    narrative: Annotated[str | None, Query(max_length=60)] = None,
    flagged: bool = False,
    q: Annotated[str, Query(max_length=200)] = "",
) -> list[PostGroupDto]:
    return groups.list_groups(
        user.id,
        days=days,
        channel_ids=[c.strip() for c in channels.split(",") if c.strip()],
        narrative=narrative,
        flagged_only=flagged,
        query=q,
    )


@router.get("/groups/{group_id}", response_model=PostGroupDetailDto)
def get_group(user: CurrentUserDep, group_id: str, groups: GroupServiceDep) -> PostGroupDetailDto:
    return groups.get_group(user.id, group_id)


@router.get("/suggestions", response_model=SuggestionsDto)
def list_suggestions(
    user: CurrentUserDep,
    groups: GroupServiceDep,
    directory: DirectoryRunnerDep,
    days: Annotated[int, Query(ge=1, le=365)] = 7,
) -> SuggestionsDto:
    """Channels not on the account's list that post the same messages as its channels."""
    return SuggestionsDto(
        downloading=directory.running,
        checked_channels=directory.done,
        listed_channels=len(directory.entries),
        channels=groups.suggestions(user.id, days, directory.entries),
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
