import re
from backend.app.schemas.evaluation import (
    EngineeringMetrics,
    EvaluationSummary,
    ReportQualityMetrics,
    ResearchQualityMetrics,
    RetrievalMetrics,
)
from backend.app.schemas.evidence import EvidenceItem
from backend.app.schemas.report import CriticEvaluation, ResearchReport
from backend.app.schemas.research import ResearchPlan
from backend.app.schemas.source import CandidateSource, ExtractionStatus, ScrapedSource
from backend.app.services.llm_service import TokenTracker


def _dimension_coverage(plan: ResearchPlan, text: str) -> float:
    if not plan.dimensions:
        return 1.0
    lower = text.lower()
    covered = 0
    for dim in plan.dimensions:
        tokens = [w for w in re.findall(r"[a-z0-9]+", dim.lower()) if len(w) > 3]
        if not tokens or any(t in lower for t in tokens):
            covered += 1
    return round(covered / len(plan.dimensions), 3)


def compute_evaluation_summary(
    research_id: str,
    topic: str,
    plan: ResearchPlan,
    candidates: list[CandidateSource],
    scraped: list[ScrapedSource],
    evidence: list[EvidenceItem],
    report: ResearchReport,
    critic: CriticEvaluation,
    tracker: TokenTracker,
    search_api_calls: int,
    execution_time_seconds: float,
) -> EvaluationSummary:
    """Compute retrieval, research quality, report quality, and engineering metrics."""
    selected = [c for c in candidates if c.extraction_status != ExtractionStatus.SKIPPED]
    relevant_threshold = 0.6
    relevant_selected = [
        c
        for c in selected
        if c.verification and c.verification.relevance_score >= relevant_threshold
    ]
    relevant_total = [
        c
        for c in candidates
        if c.verification and c.verification.relevance_score >= relevant_threshold
    ]

    precision_at_k = round(len(relevant_selected) / len(selected), 3) if selected else 0.0
    recall_at_k = (
        round(len(relevant_selected) / len(relevant_total), 3) if relevant_total else 1.0
    )
    avg_rel = (
        round(
            sum(c.verification.relevance_score for c in selected if c.verification)
            / len(selected),
            3,
        )
        if selected
        else 0.0
    )
    unique_domains = len({c.domain for c in selected})
    unique_categories = len(
        {c.verification.category for c in selected if c.verification}
    )
    diversity = round(min(1.0, unique_domains / max(1, len(selected))), 3)

    # Research quality
    citation_val = report.citation_validation
    used_sources = len(report.references) - len(citation_val.uncited_references)
    citation_completeness = (
        round(used_sources / len(report.references), 3) if report.references else 0.0
    )
    dim_cov = _dimension_coverage(plan, report.markdown_content)
    ev_cov = round(min(1.0, len(evidence) / max(1, len(selected) * 2)), 3)
    unsupported_penalty = min(0.5, len(critic.unsupported_claims) * 0.1)
    claim_support_rate = round(max(0.0, 1.0 - unsupported_penalty), 3)

    # Report quality
    scores = critic.scores
    faithfulness = round(scores.factual_accuracy / 10.0, 3)
    answer_rel = round(
        0.5 * (scores.research_completeness / 10.0) + 0.5 * dim_cov, 3
    )
    consistency = round(scores.logical_consistency / 10.0, 3)
    completeness = round(scores.research_completeness / 10.0, 3)

    # Engineering
    extracted_ok = sum(1 for s in scraped if s.extraction_status == ExtractionStatus.SCRAPED)
    failure_rate = (
        round((len(scraped) - extracted_ok) / len(scraped), 3) if scraped else 0.0
    )

    return EvaluationSummary(
        research_id=research_id,
        retrieval=RetrievalMetrics(
            precision_at_k=precision_at_k,
            recall_at_k=recall_at_k,
            avg_source_relevance=avg_rel,
            source_diversity_score=diversity,
            unique_domains=unique_domains,
            unique_categories=unique_categories,
        ),
        research_quality=ResearchQualityMetrics(
            claim_support_rate=claim_support_rate,
            citation_precision=citation_val.citation_precision,
            citation_completeness=citation_completeness,
            evidence_coverage=ev_cov,
            contradiction_count=0,
            dimension_coverage_rate=dim_cov,
        ),
        report_quality=ReportQualityMetrics(
            faithfulness=faithfulness,
            answer_relevance=answer_rel,
            logical_consistency=consistency,
            completeness=completeness,
            critic_overall_score=critic.overall_score,
        ),
        engineering=EngineeringMetrics(
            execution_time_seconds=execution_time_seconds,
            search_api_calls=search_api_calls,
            llm_calls=tracker.llm_calls,
            prompt_tokens=tracker.prompt_tokens,
            completion_tokens=tracker.completion_tokens,
            total_tokens=tracker.total_tokens,
            estimated_cost_usd=round(tracker.estimated_cost_usd, 6),
            sources_discovered=len(candidates),
            sources_attempted=len(scraped),
            sources_extracted=extracted_ok,
            extraction_failure_rate=failure_rate,
        ),
    )
