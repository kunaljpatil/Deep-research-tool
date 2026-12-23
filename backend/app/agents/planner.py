import logging
from pydantic import BaseModel, Field
from langchain_core.messages import HumanMessage, SystemMessage

from backend.app.core.config import get_settings
from backend.app.schemas.evidence import EvidenceItem
from backend.app.schemas.research import ResearchPlan
from backend.app.schemas.source import SearchQueryItem
from backend.app.services.llm_service import TokenTracker, invoke_structured

logger = logging.getLogger(__name__)


class _PlanQuery(BaseModel):
    query: str
    dimension: str


class _PlanOutput(BaseModel):
    dimensions: list[str] = Field(default_factory=list)
    research_questions: list[str] = Field(default_factory=list)
    search_queries: list[_PlanQuery] = Field(default_factory=list)


class _GapOutput(BaseModel):
    missing_dimensions: list[str] = Field(default_factory=list)
    follow_up_queries: list[_PlanQuery] = Field(default_factory=list)


class PlannerAgent:
    """Decomposes a research topic into dimensions, questions, and targeted queries."""

    def __init__(self, llm: object, tracker: TokenTracker | None = None) -> None:
        self.llm = llm
        self.tracker = tracker
        self.settings = get_settings()

    async def create_plan(self, topic: str) -> ResearchPlan:
        system_msg = SystemMessage(
            content=(
                "You are a senior research strategist. Decompose the user's topic into clear "
                "research dimensions, focused research questions, and 3 to 5 targeted web search "
                "queries that cover different aspects (technology/evidence, market/policy, "
                "risks/limitations, recent data)."
            )
        )
        human_msg = HumanMessage(
            content=(
                f"Research Topic: {topic}\n\n"
                f"Generate 4-6 dimensions, 3-5 research questions, and 3-{self.settings.max_search_queries} "
                "diverse search queries."
            )
        )
        try:
            out = await invoke_structured(
                self.llm, [system_msg, human_msg], _PlanOutput, tracker=self.tracker
            )
            queries = [
                SearchQueryItem(query=q.query.strip(), dimension=q.dimension.strip(), round_number=1)
                for q in out.search_queries[: self.settings.max_search_queries]
                if q.query.strip()
            ]
            if queries:
                return ResearchPlan(
                    topic=topic,
                    dimensions=out.dimensions[:8],
                    research_questions=out.research_questions[:6],
                    search_queries=queries,
                )
        except Exception as exc:
            logger.warning("Planner LLM fallback for '%s': %s", topic, exc)

        # Deterministic fallback plan
        return ResearchPlan(
            topic=topic,
            dimensions=["overview", "key findings", "challenges and risks", "outlook"],
            research_questions=[
                f"What are the latest developments in {topic}?",
                f"What evidence and data support key claims about {topic}?",
                f"What are the main challenges and limitations of {topic}?",
            ],
            search_queries=[
                SearchQueryItem(query=f"{topic} overview recent developments", dimension="overview"),
                SearchQueryItem(query=f"{topic} research data statistics report", dimension="evidence"),
                SearchQueryItem(query=f"{topic} challenges limitations risks", dimension="challenges"),
                SearchQueryItem(query=f"{topic} future outlook industry trends", dimension="outlook"),
            ],
        )

    async def plan_follow_up_queries(
        self,
        topic: str,
        plan: ResearchPlan,
        evidence: list[EvidenceItem],
    ) -> list[SearchQueryItem]:
        """Identify uncovered dimensions and generate up to 2 targeted follow-up queries."""
        if not plan.dimensions:
            return []

        evidence_summary = "\n".join(f"- [{e.evidence_id}] {e.claim}" for e in evidence[:20])
        system_msg = SystemMessage(
            content=(
                "You are a research gap analyzer. Compare the planned research dimensions against "
                "the extracted evidence. Only propose 1 or 2 follow-up queries if critical "
                "dimensions have no supporting evidence."
            )
        )
        human_msg = HumanMessage(
            content=(
                f"Topic: {topic}\n"
                f"Planned Dimensions: {', '.join(plan.dimensions)}\n\n"
                f"Extracted Evidence:\n{evidence_summary or 'None'}\n\n"
                "Return missing_dimensions and up to 2 follow_up_queries (or empty if well covered)."
            )
        )
        try:
            out = await invoke_structured(
                self.llm, [system_msg, human_msg], _GapOutput, tracker=self.tracker
            )
            existing = {q.query.lower() for q in plan.search_queries}
            follow_ups: list[SearchQueryItem] = []
            for q in out.follow_up_queries[:2]:
                clean = q.query.strip()
                if clean and clean.lower() not in existing:
                    follow_ups.append(
                        SearchQueryItem(
                            query=clean,
                            dimension=q.dimension.strip() or "gap_fill",
                            round_number=2,
                        )
                    )
            return follow_ups
        except Exception as exc:
            logger.warning("Gap analysis skipped due to error: %s", exc)
            return []
