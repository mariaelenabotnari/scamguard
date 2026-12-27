"""Route for the numbers shown around every page."""

from fastapi import APIRouter

from app.core.dependencies import CurrentUserDep, DashboardServiceDep
from app.dtos.dashboard_dto import ShellSummaryDto

router = APIRouter(prefix="/api/v1", tags=["dashboard"])


@router.get("/meta/shell-summary", response_model=ShellSummaryDto)
def get_shell_summary(
    user: CurrentUserDep, dashboard_service: DashboardServiceDep
) -> ShellSummaryDto:
    return dashboard_service.get_shell_summary()
