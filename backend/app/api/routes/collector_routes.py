"""Route for downloading new posts from Telegram."""

from fastapi import APIRouter

from app.core.dependencies import CollectorServiceDep, CurrentUserDep, DirectoryRunnerDep
from app.dtos.collector_dto import CollectionRunDto

router = APIRouter(prefix="/api/v1/collector", tags=["collector"])


@router.post("/run", response_model=CollectionRunDto)
def collect_new_posts(
    user: CurrentUserDep, collector: CollectorServiceDep, directory: DirectoryRunnerDep
) -> CollectionRunDto:
    """For the account's own active channels. New posts are then analysed in the background."""
    run = collector.poll_active_channels(user.id)
    directory.request()
    return run
