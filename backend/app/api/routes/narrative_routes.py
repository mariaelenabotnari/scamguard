"""HTTP routes for listing the 10 disinformation categories."""

from fastapi import APIRouter

from app.core.dependencies import (
    CurrentUserDep,
    NarrativeClassifierServiceDep,
)
from app.dtos.narrative_dto import NarrativeCategorySpecDto

router = APIRouter(prefix="/api/v1/narratives", tags=["narratives"])


@router.get("/categories", response_model=list[NarrativeCategorySpecDto])
def get_narrative_categories(
    user: CurrentUserDep,
    classifier_service: NarrativeClassifierServiceDep,
) -> list[NarrativeCategorySpecDto]:
    return classifier_service.list_categories()
