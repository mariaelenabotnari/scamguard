"""HTTP route for fetching new posts from Telegram."""

from fastapi import APIRouter

from app.core.dependencies import CollectorServiceDep, CurrentUserDep
from app.dtos.collector_dto import CollectionRunDto

router = APIRouter(prefix="/api/v1/collector", tags=["collector"])


@router.post("/run", response_model=CollectionRunDto)
def trigger_collection_run(
    user: CurrentUserDep, collector_service: CollectorServiceDep
) -> CollectionRunDto:
    return collector_service.poll_active_channels()
