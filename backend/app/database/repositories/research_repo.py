from datetime import datetime, timezone
from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from backend.app.database.models import (
    CriticFeedbackRecord,
    EvaluationRecord,
    EvidenceRecord,
    ReportRecord,
    ResearchJob,
    SearchQueryRecord,
    SourceRecord,
)
from backend.app.schemas.evaluation import EvaluationSummary
from backend.app.schemas.evidence import EvidenceItem
from backend.app.schemas.report import CriticEvaluation, ResearchReport
from backend.app.schemas.research import ResearchPlan, ResearchStage, ResearchStatus
from backend.app.schemas.source import CandidateSource, ScrapedSource, SearchQueryItem


class ResearchRepository:
    """Data-access layer for research jobs and pipeline artifacts."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create_job(self, research_id: str, topic: str) -> ResearchJob:
        initial_stages = {stage.value: "pending" for stage in ResearchStage}
        job = ResearchJob(
            id=research_id,
            topic=topic,
            status=ResearchStatus.QUEUED.value,
            stage_states=initial_stages,
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)
        return job

    def get_job(self, research_id: str) -> ResearchJob | None:
        return self.db.get(ResearchJob, research_id)

    def list_jobs(self, limit: int = 30) -> list[ResearchJob]:
        stmt = select(ResearchJob).order_by(desc(ResearchJob.created_at)).limit(limit)
        return list(self.db.scalars(stmt).all())

    def update_job_status(
        self,
        research_id: str,
        status: ResearchStatus,
        current_stage: str | None = None,
        error_message: str | None = None,
    ) -> None:
        job = self.get_job(research_id)
        if not job:
            return
        job.status = status.value
        if current_stage is not None:
            job.current_stage = current_stage
        if error_message is not None:
            job.error_message = error_message
        if status in (ResearchStatus.COMPLETED, ResearchStatus.FAILED, ResearchStatus.CANCELLED):
            job.completed_at = datetime.now(timezone.utc)
        self.db.commit()

    def update_stage_state(self, research_id: str, stage: str, state: str) -> None:
        job = self.get_job(research_id)
        if not job:
            return
        states = dict(job.stage_states or {})
        states[stage] = state
        job.stage_states = states
        job.current_stage = stage
        self.db.commit()

    def save_plan(self, research_id: str, plan: ResearchPlan) -> None:
        job = self.get_job(research_id)
        if not job:
            return
        job.plan_json = plan.model_dump(mode="json")
        self.db.commit()

    def save_queries(self, research_id: str, queries: list[SearchQueryItem]) -> None:
        for q in queries:
            self.db.add(
                SearchQueryRecord(
                    research_id=research_id,
                    query=q.query,
                    dimension=q.dimension,
                    round_number=q.round_number,
                )
            )
        self.db.commit()

    def save_sources(
        self,
        research_id: str,
        candidates: list[CandidateSource],
        scraped_map: dict[str, ScrapedSource] | None = None,
    ) -> None:
        scraped_map = scraped_map or {}
        existing = self.db.scalars(
            select(SourceRecord).where(SourceRecord.research_id == research_id)
        ).all()
        for row in existing:
            self.db.delete(row)
        self.db.flush()

        for c in candidates:
            scraped = scraped_map.get(c.source_id)
            v = c.verification
            self.db.add(
                SourceRecord(
                    research_id=research_id,
                    source_id=c.source_id,
                    url=c.url,
                    normalized_url=c.normalized_url,
                    domain=c.domain,
                    title=c.title,
                    snippet=c.snippet,
                    publication_date=c.publication_date,
                    author=c.author,
                    query_origin=c.query_origin,
                    search_score=c.search_score,
                    category=v.category.value if v else "blog_opinion",
                    credibility_score=v.credibility_score if v else 0.0,
                    relevance_score=v.relevance_score if v else 0.0,
                    quality_score=v.quality_score if v else 0.0,
                    is_primary_source=v.is_primary_source if v else False,
                    publisher_verified=v.publisher_verified if v else False,
                    publisher_name=v.publisher_name if v else None,
                    selection_reason=v.selection_reason if v else "",
                    extraction_status=(
                        scraped.extraction_status.value if scraped else c.extraction_status.value
                    ),
                    extracted_text=scraped.extracted_text if scraped else None,
                    error_message=scraped.error_message if scraped else None,
                )
            )
        self.db.commit()

    def save_evidence(self, research_id: str, items: list[EvidenceItem]) -> None:
        existing = self.db.scalars(
            select(EvidenceRecord).where(EvidenceRecord.research_id == research_id)
        ).all()
        for row in existing:
            self.db.delete(row)
        self.db.flush()

        for item in items:
            self.db.add(
                EvidenceRecord(
                    research_id=research_id,
                    evidence_id=item.evidence_id,
                    source_id=item.source_id,
                    source_url=item.source_url,
                    source_title=item.source_title,
                    claim=item.claim,
                    supporting_passage=item.supporting_passage,
                    publication_date=item.publication_date,
                    page_number=item.page_number,
                    section_heading=item.section_heading,
                    category=item.category.value,
                    confidence=item.confidence,
                )
            )
        self.db.commit()

    def save_report(self, research_id: str, report: ResearchReport) -> None:
        self.db.add(
            ReportRecord(
                research_id=research_id,
                revision_round=report.revision_round,
                title=report.title,
                markdown_content=report.markdown_content,
                references_json=[r.model_dump(mode="json") for r in report.references],
                citation_validation_json=report.citation_validation.model_dump(mode="json"),
            )
        )
        job = self.get_job(research_id)
        if job:
            job.revision_count = report.revision_round
        self.db.commit()

    def save_critic_feedback(
        self, research_id: str, revision_round: int, evaluation: CriticEvaluation
    ) -> None:
        self.db.add(
            CriticFeedbackRecord(
                research_id=research_id,
                revision_round=revision_round,
                overall_score=evaluation.overall_score,
                revision_needed=evaluation.revision_needed,
                evaluation_json=evaluation.model_dump(mode="json"),
            )
        )
        self.db.commit()

    def save_evaluation(self, research_id: str, summary: EvaluationSummary) -> None:
        existing = self.db.scalar(
            select(EvaluationRecord).where(EvaluationRecord.research_id == research_id)
        )
        if existing:
            existing.summary_json = summary.model_dump(mode="json")
        else:
            self.db.add(
                EvaluationRecord(
                    research_id=research_id,
                    summary_json=summary.model_dump(mode="json"),
                )
            )
        self.db.commit()

    def get_latest_report(self, research_id: str) -> ReportRecord | None:
        stmt = (
            select(ReportRecord)
            .where(ReportRecord.research_id == research_id)
            .order_by(desc(ReportRecord.revision_round), desc(ReportRecord.id))
            .limit(1)
        )
        return self.db.scalar(stmt)

    def get_critic_history(self, research_id: str) -> list[CriticFeedbackRecord]:
        stmt = (
            select(CriticFeedbackRecord)
            .where(CriticFeedbackRecord.research_id == research_id)
            .order_by(CriticFeedbackRecord.revision_round, CriticFeedbackRecord.id)
        )
        return list(self.db.scalars(stmt).all())

    def get_sources(self, research_id: str) -> list[SourceRecord]:
        stmt = (
            select(SourceRecord)
            .where(SourceRecord.research_id == research_id)
            .order_by(desc(SourceRecord.quality_score))
        )
        return list(self.db.scalars(stmt).all())

    def get_evidence(self, research_id: str) -> list[EvidenceRecord]:
        stmt = select(EvidenceRecord).where(EvidenceRecord.research_id == research_id)
        return list(self.db.scalars(stmt).all())

    def get_queries(self, research_id: str) -> list[SearchQueryRecord]:
        stmt = select(SearchQueryRecord).where(SearchQueryRecord.research_id == research_id)
        return list(self.db.scalars(stmt).all())

    def get_evaluation(self, research_id: str) -> EvaluationRecord | None:
        stmt = select(EvaluationRecord).where(EvaluationRecord.research_id == research_id)
        return self.db.scalar(stmt)
