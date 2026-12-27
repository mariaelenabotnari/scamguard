"""HTTP routes for coordinated clusters list, side-by-side comparison, and detection trigger."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.core.dependencies import ClusteringServiceDep, CurrentUserDep
from app.dtos.cluster_dto import ClusterDetailDto, ClusterSummaryDto

router = APIRouter(prefix="/api/v1/clusters", tags=["clusters"])


@router.get("", response_model=list[ClusterSummaryDto])
def list_detected_clusters(
    user: CurrentUserDep,
    clustering_service: ClusteringServiceDep,
    days: Annotated[int | None, Query(ge=1, le=365)] = None,
    channels: Annotated[
        str | None, Query(description="Comma-separated channel ids to follow")
    ] = None,
) -> list[ClusterSummaryDto]:
    channel_ids = [c.strip() for c in channels.split(",") if c.strip()] if channels else None
    return clustering_service.list_clusters(days=days, channel_ids=channel_ids)


@router.get("/{cluster_id}", response_model=ClusterDetailDto)
def get_cluster_comparison(
    user: CurrentUserDep,
    cluster_id: str,
    clustering_service: ClusteringServiceDep,
) -> ClusterDetailDto:
    return clustering_service.get_cluster_detail(cluster_id)
