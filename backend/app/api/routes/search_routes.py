"""Route for searching the channels an account follows."""

from typing import Annotated

from fastapi import APIRouter, Query

from app.core.dependencies import CurrentUserDep, SearchServiceDep
from app.dtos.group_dto import SearchResultsDto

router = APIRouter(prefix="/api/v1", tags=["search"])


@router.get("/search", response_model=SearchResultsDto)
def search(
    user: CurrentUserDep,
    search_service: SearchServiceDep,
    q: Annotated[str, Query(max_length=200)] = "",
) -> SearchResultsDto:
    return search_service.search(user.id, q)
