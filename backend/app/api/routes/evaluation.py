from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.core.exceptions import AppError, ResearchNotFoundError
from backend.app.database.connection import get_db
from backend.app.database.repositories.research_repo import ResearchRepository
from backend.app.schemas.evaluation import EvaluationSummary

router = APIRouter(prefix="/research", tags=["Evaluation"])


@router.get(
    "/{research_id}/evaluation",
    response_model=EvaluationSummary,
    summary="Get automated retrieval, research quality, and engineering metrics",
)
async def get_evaluation(
    research_id: str,
    db: Session = Depends(get_db),
) -> EvaluationSummary:
    repo = ResearchRepository(db)
    job = repo.get_job(research_id)
    if not job:
        raise ResearchNotFoundError(research_id)
    rec = repo.get_evaluation(research_id)
    if not rec:
        raise AppError(
            message="Evaluation metrics are not available yet for this job.",
            status_code=404,
            error_code="evaluation_not_ready",
        )
    return EvaluationSummary.model_validate(rec.summary_json)
