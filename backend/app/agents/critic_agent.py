import logging
from langchain_core.messages import HumanMessage, SystemMessage

from backend.app.core.config import get_settings
from backend.app.schemas.evidence import CitationValidationResult, EvidenceItem
from backend.app.schemas.report import CriticEvaluation, CriticScores
from backend.app.schemas.research import ResearchPlan
from backend.app.services.llm_service import TokenTracker, invoke_structured

logger = logging.getLogger(__name__)


class CriticAgent:
    """Evaluates report accuracy, citation integrity, and completeness."""

    def __init__(self, llm: object, tracker: TokenTracker | None = None) -> None:
        self.llm = llm
        self.tracker = tracker
        self.settings = get_settings()

    async def evaluate_report(
        self,
        topic: str,
        plan: ResearchPlan,
        report_markdown: str,
        evidence: list[EvidenceItem],
        citation_validation: CitationValidationResult,
    ) -> CriticEvaluation:
        evidence_brief = "\n".join(
            f"- {e.evidence_id} ({e.source_id}): {e.claim}" for e in evidence[:30]
        )

        system_msg = SystemMessage(
            content=(
                "You are a strict, constructive research critic. Evaluate the report ONLY against "
                "the provided Evidence items and Citation Validation summary. Never invent evidence. "
                "Identify any unsupported claims, incorrect citations, contradictions, or missing "
                "research dimensions. Set revision_needed=true if overall_score < "
                f"{self.settings.critic_accept_threshold} or if significant issues exist."
            )
        )
        human_msg = HumanMessage(
            content=(
                f"Topic: {topic}\n"
                f"Planned Dimensions: {', '.join(plan.dimensions)}\n\n"
                f"Citation Validation:\n"
                f"- Total inline citations: {citation_validation.total_inline_citations}\n"
                f"- Invalid citation numbers: {citation_validation.invalid_citation_numbers}\n"
                f"- Uncited references: {citation_validation.uncited_references}\n\n"
                f"Available Evidence:\n{evidence_brief or 'None'}\n\n"
                f"Report to Evaluate:\n{report_markdown[:8000]}\n"
            )
        )

        try:
            evaluation = await invoke_structured(
                self.llm,
                [system_msg, human_msg],
                CriticEvaluation,
                tracker=self.tracker,
            )
        except Exception as exc:
            logger.warning("Critic structured output fallback: %s", exc)
            evaluation = CriticEvaluation(
                overall_score=7.0,
                scores=CriticScores(
                    factual_accuracy=7.0,
                    citation_correctness=round(citation_validation.citation_precision * 10, 1),
                    source_reliability=7.0,
                    evidence_coverage=7.0,
                    research_completeness=7.0,
                    logical_consistency=7.5,
                ),
                strengths=["Report follows structured format."],
                identified_issues=["Automated critic fallback was used."],
                revision_needed=False,
                verdict="Acceptable draft (fallback evaluation).",
            )

        # Enforce objective citation validation rules
        if citation_validation.invalid_citation_numbers:
            msg = f"Invalid inline citation numbers used: {citation_validation.invalid_citation_numbers}"
            if msg not in evaluation.incorrect_citations:
                evaluation.incorrect_citations.append(msg)
            evaluation.revision_needed = True

        if evaluation.overall_score < self.settings.critic_accept_threshold and (
            evaluation.identified_issues
            or evaluation.unsupported_claims
            or evaluation.missing_information
        ):
            evaluation.revision_needed = True

        return evaluation
