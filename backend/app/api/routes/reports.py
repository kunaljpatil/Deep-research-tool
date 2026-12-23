from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.core.exceptions import ResearchNotFoundError
from backend.app.database.connection import get_db
from backend.app.database.repositories.research_repo import ResearchRepository
from backend.app.schemas.evidence import CitationReference
from backend.app.schemas.report import CriticEvaluation, RevisionEntry
from backend.app.schemas.research import ReportResponse, ResearchStatus

router = APIRouter(prefix="/research", tags=["Reports"])


@router.get(
    "/{research_id}/report",
    response_model=ReportResponse,
    summary="Get the generated report, citations, critic evaluation, and revision history",
)
async def get_report(
    research_id: str,
    db: Session = Depends(get_db),
) -> ReportResponse:
    repo = ResearchRepository(db)
    job = repo.get_job(research_id)
    if not job:
        raise ResearchNotFoundError(research_id)

    latest_report = repo.get_latest_report(research_id)
    critic_rows = repo.get_critic_history(research_id)

    references = (
        [CitationReference.model_validate(r) for r in latest_report.references_json]
        if latest_report
        else []
    )
    latest_critic = (
        CriticEvaluation.model_validate(critic_rows[-1].evaluation_json)
        if critic_rows
        else None
    )
    revision_history = [
        RevisionEntry(
            round_number=row.revision_round,
            overall_score=row.overall_score,
            revision_needed=row.revision_needed,
            issues_count=len(row.evaluation_json.get("identified_issues", [])),
            verdict=row.evaluation_json.get("verdict", ""),
            created_at=row.created_at,
        )
        for row in critic_rows
    ]

    return ReportResponse(
        research_id=job.id,
        topic=job.topic,
        status=ResearchStatus(job.status),
        report_markdown=latest_report.markdown_content if latest_report else None,
        references=references,
        critic_evaluation=latest_critic,
        revision_history=revision_history,
    )
