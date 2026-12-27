"""Routes for the state of the analysis that runs in the background."""

from fastapi import APIRouter

from app.core.dependencies import AnalysisRepositoryDep, AnalysisRunnerDep, CurrentUserDep
from app.dtos.group_dto import AnalysisStatusDto

router = APIRouter(prefix="/api/v1/analysis", tags=["analysis"])


@router.get("/status", response_model=AnalysisStatusDto)
def get_analysis_status(
    user: CurrentUserDep, runner: AnalysisRunnerDep, repo: AnalysisRepositoryDep
) -> AnalysisStatusDto:
    return runner.status(repo)
