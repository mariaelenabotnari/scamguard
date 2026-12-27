"""HTTP routes for triggering the unified analysis pipeline."""

from fastapi import APIRouter

from app.core.dependencies import (
    AnalysisPipelineServiceDep,
    CurrentUserDep,
)
from app.dtos.analysis_dto import AnalysisPipelineResultDto

router = APIRouter(prefix="/api/v1/analysis", tags=["analysis"])


@router.post("/run", response_model=AnalysisPipelineResultDto)
def trigger_analysis_pipeline(
    user: CurrentUserDep,
    analysis_service: AnalysisPipelineServiceDep,
) -> AnalysisPipelineResultDto:
    return analysis_service.run_analysis_pipeline()
