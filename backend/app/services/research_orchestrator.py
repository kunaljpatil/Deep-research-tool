import asyncio
import logging
import time
import uuid
from datetime import datetime, timezone

from backend.app.agents.critic_agent import CriticAgent
from backend.app.agents.planner import PlannerAgent
from backend.app.agents.writer_agent import WriterAgent
from backend.app.core.config import get_settings
from backend.app.core.exceptions import PipelineCancelledError
from backend.app.database.connection import SessionLocal
from backend.app.database.repositories.research_repo import ResearchRepository
from backend.app.evaluation.metrics import compute_evaluation_summary
from backend.app.schemas.research import ResearchEvent, ResearchStage, ResearchStatus
from backend.app.schemas.source import ExtractionStatus
from backend.app.services.citation_service import CitationService
from backend.app.services.evidence_extraction import EvidenceExtractionService
from backend.app.services.llm_service import TokenTracker, get_llm
from backend.app.services.scraping_service import ScrapingService
from backend.app.services.search_service import SearchService
from backend.app.services.source_verification import SourceVerificationService

logger = logging.getLogger(__name__)


class ResearchOrchestrator:
    """Coordinates background research jobs, SSE event streaming, and DB persistence."""

    def __init__(self) -> None:
        self._tasks: dict[str, asyncio.Task] = {}
        self._cancelled: set[str] = set()
        self._subscribers: dict[str, list[asyncio.Queue[ResearchEvent | None]]] = {}
        self._event_history: dict[str, list[ResearchEvent]] = {}

    def new_research_id(self) -> str:
        return uuid.uuid4().hex[:12]

    def subscribe(self, research_id: str) -> asyncio.Queue[ResearchEvent | None]:
        queue: asyncio.Queue[ResearchEvent | None] = asyncio.Queue()
        for past in self._event_history.get(research_id, []):
            queue.put_nowait(past)
        self._subscribers.setdefault(research_id, []).append(queue)
        return queue

    def unsubscribe(self, research_id: str, queue: asyncio.Queue[ResearchEvent | None]) -> None:
        subs = self._subscribers.get(research_id)
        if subs and queue in subs:
            subs.remove(queue)

    async def _emit(
        self,
        research_id: str,
        event_type: str,
        stage: str | None = None,
        status: str | None = None,
        message: str | None = None,
        data: dict | None = None,
    ) -> None:
        event = ResearchEvent(
            type=event_type,
            research_id=research_id,
            stage=stage,
            status=status,
            message=message,
            data=data,
            timestamp=datetime.now(timezone.utc),
        )
        self._event_history.setdefault(research_id, []).append(event)
        for q in list(self._subscribers.get(research_id, [])):
            await q.put(event)

    async def _close_stream(self, research_id: str) -> None:
        for q in list(self._subscribers.get(research_id, [])):
            await q.put(None)

    def _check_cancelled(self, research_id: str) -> None:
        if research_id in self._cancelled:
            raise PipelineCancelledError(research_id)

    def start_job(
        self,
        research_id: str,
        topic: str,
        max_sources: int | None = None,
        max_revisions: int | None = None,
    ) -> None:
        task = asyncio.create_task(
            self.run_pipeline(
                research_id=research_id,
                topic=topic,
                max_sources=max_sources,
                max_revisions=max_revisions,
            )
        )
        self._tasks[research_id] = task

    async def cancel_job(self, research_id: str) -> bool:
        self._cancelled.add(research_id)
        task = self._tasks.get(research_id)
        if task and not task.done():
            task.cancel()
            return True
        return False

    async def run_pipeline(
        self,
        research_id: str,
        topic: str,
        max_sources: int | None = None,
        max_revisions: int | None = None,
    ) -> None:
        settings = get_settings()
        target_sources = max_sources or settings.max_scraped_sources
        revision_limit = (
            settings.max_revision_rounds if max_revisions is None else max_revisions
        )
        t0 = time.perf_counter()
        tracker = TokenTracker()
        search_service = SearchService()
        verifier = SourceVerificationService()
        scraper = ScrapingService()
        citation_service = CitationService()

        db = SessionLocal()
        repo = ResearchRepository(db)

        async def set_stage(stage: ResearchStage, state: str, msg: str | None = None, data: dict | None = None):
            repo.update_stage_state(research_id, stage.value, state)
            await self._emit(research_id, "stage", stage=stage.value, status=state, message=msg, data=data)

        try:
            repo.update_job_status(research_id, ResearchStatus.RUNNING)
            llm = get_llm()
            planner = PlannerAgent(llm, tracker=tracker)
            extractor = EvidenceExtractionService(llm, tracker=tracker)
            writer = WriterAgent(llm, tracker=tracker)
            critic = CriticAgent(llm, tracker=tracker)

            # 1. Planner
            self._check_cancelled(research_id)
            await set_stage(ResearchStage.PLANNER, "running", "Decomposing topic into research dimensions")
            plan = await planner.create_plan(topic)
            repo.save_plan(research_id, plan)
            repo.save_queries(research_id, plan.search_queries)
            await set_stage(
                ResearchStage.PLANNER,
                "done",
                f"Generated {len(plan.search_queries)} search queries across {len(plan.dimensions)} dimensions",
                data={"dimensions": plan.dimensions, "queries": [q.query for q in plan.search_queries]},
            )

            # 2. Search
            self._check_cancelled(research_id)
            await set_stage(ResearchStage.SEARCH, "running", "Discovering candidate sources")
            candidates = await search_service.discover_sources(plan.search_queries)
            await set_stage(
                ResearchStage.SEARCH,
                "done",
                f"Discovered {len(candidates)} unique candidate sources",
                data={"sources_discovered": len(candidates)},
            )

            # 3. Source Verification & Ranking
            self._check_cancelled(research_id)
            await set_stage(ResearchStage.VERIFICATION, "running", "Evaluating source credibility and relevance")
            ranked = verifier.verify_and_rank(topic, candidates, max_to_select=target_sources)
            selected = [c for c in ranked if c.extraction_status == ExtractionStatus.SELECTED]
            repo.save_sources(research_id, ranked)
            await set_stage(
                ResearchStage.VERIFICATION,
                "done",
                f"Selected top {len(selected)} authoritative sources",
                data={"sources_selected": len(selected)},
            )

            # 4. Multi-source Reading
            self._check_cancelled(research_id)
            await set_stage(ResearchStage.READER, "running", f"Scraping {len(selected)} sources concurrently")
            scraped = await scraper.scrape_sources(selected)
            scraped_map = {s.source_id: s for s in scraped}
            repo.save_sources(research_id, ranked, scraped_map=scraped_map)
            extracted_ok = sum(1 for s in scraped if s.extraction_status == ExtractionStatus.SCRAPED)
            await set_stage(
                ResearchStage.READER,
                "done",
                f"Scraped {extracted_ok}/{len(selected)} sources",
                data={"sources_extracted": extracted_ok},
            )

            # 5. Evidence Extraction + Optional Adaptive Follow-up Round
            self._check_cancelled(research_id)
            await set_stage(ResearchStage.EVIDENCE, "running", "Extracting structured evidence records")
            evidence = await extractor.extract_all(topic, scraped)

            if settings.max_search_rounds >= 2:
                follow_ups = await planner.plan_follow_up_queries(topic, plan, evidence)
                if follow_ups:
                    repo.save_queries(research_id, follow_ups)
                    existing_urls = {c.normalized_url for c in ranked}
                    extra_candidates = await search_service.discover_sources(
                        follow_ups, existing_urls=existing_urls, max_candidates=6
                    )
                    if extra_candidates:
                        extra_ranked = verifier.verify_and_rank(
                            topic, extra_candidates, max_to_select=min(3, len(extra_candidates))
                        )
                        extra_selected = [
                            c for c in extra_ranked if c.extraction_status == ExtractionStatus.SELECTED
                        ]
                        extra_scraped = await scraper.scrape_sources(extra_selected)
                        for s in extra_scraped:
                            scraped_map[s.source_id] = s
                        ranked.extend(extra_ranked)
                        scraped.extend(extra_scraped)
                        repo.save_sources(research_id, ranked, scraped_map=scraped_map)
                        extra_evidence = await extractor.extract_all(topic, extra_scraped)
                        for offset, item in enumerate(extra_evidence, start=len(evidence) + 1):
                            item.evidence_id = f"E{offset}"
                            evidence.append(item)

            repo.save_evidence(research_id, evidence)
            await set_stage(
                ResearchStage.EVIDENCE,
                "done",
                f"Extracted {len(evidence)} evidence items",
                data={"evidence_count": len(evidence)},
            )

            # 6. Writer (Initial Draft)
            self._check_cancelled(research_id)
            await set_stage(ResearchStage.WRITER, "running", "Synthesizing cited research report")
            references, source_to_num = citation_service.build_references(evidence, ranked)
            report = await writer.write_report(
                topic=topic,
                plan=plan,
                evidence=evidence,
                source_to_num=source_to_num,
                references=references,
                revision_round=0,
            )
            repo.save_report(research_id, report)
            await set_stage(
                ResearchStage.WRITER,
                "done",
                "Initial report draft complete",
                data={"citation_count": report.citation_validation.total_inline_citations},
            )

            # 7. Critic & Revision Loop
            current_round = 0
            await set_stage(ResearchStage.CRITIC, "running", "Evaluating report accuracy and citations")
            evaluation = await critic.evaluate_report(
                topic=topic,
                plan=plan,
                report_markdown=report.markdown_content,
                evidence=evidence,
                citation_validation=report.citation_validation,
            )
            repo.save_critic_feedback(research_id, current_round, evaluation)
            await set_stage(
                ResearchStage.CRITIC,
                "done",
                f"Critic score: {evaluation.overall_score}/10",
                data={"overall_score": evaluation.overall_score, "revision_needed": evaluation.revision_needed},
            )

            while evaluation.revision_needed and current_round < revision_limit:
                self._check_cancelled(research_id)
                current_round += 1
                await set_stage(
                    ResearchStage.REVISION,
                    "running",
                    f"Revising report (round {current_round}/{revision_limit})",
                    data={"revision_round": current_round},
                )
                report = await writer.write_report(
                    topic=topic,
                    plan=plan,
                    evidence=evidence,
                    source_to_num=source_to_num,
                    references=references,
                    critic_feedback=evaluation,
                    previous_report=report.markdown_content,
                    revision_round=current_round,
                )
                repo.save_report(research_id, report)

                evaluation = await critic.evaluate_report(
                    topic=topic,
                    plan=plan,
                    report_markdown=report.markdown_content,
                    evidence=evidence,
                    citation_validation=report.citation_validation,
                )
                repo.save_critic_feedback(research_id, current_round, evaluation)
                await set_stage(
                    ResearchStage.REVISION,
                    "done",
                    f"Revision {current_round} complete (score: {evaluation.overall_score}/10)",
                    data={"revision_round": current_round, "overall_score": evaluation.overall_score},
                )

            if current_round == 0:
                repo.update_stage_state(research_id, ResearchStage.REVISION.value, "skipped")

            # 8. Evaluation Metrics
            elapsed = round(time.perf_counter() - t0, 2)
            eval_summary = compute_evaluation_summary(
                research_id=research_id,
                topic=topic,
                plan=plan,
                candidates=ranked,
                scraped=scraped,
                evidence=evidence,
                report=report,
                critic=evaluation,
                tracker=tracker,
                search_api_calls=search_service.api_calls,
                execution_time_seconds=elapsed,
            )
            repo.save_evaluation(research_id, eval_summary)
            repo.update_job_status(research_id, ResearchStatus.COMPLETED)
            await self._emit(
                research_id,
                "done",
                status="completed",
                message="Research pipeline completed",
                data={"revision_count": current_round, "critic_score": evaluation.overall_score},
            )
        except (asyncio.CancelledError, PipelineCancelledError):
            repo.update_job_status(research_id, ResearchStatus.CANCELLED, error_message="Cancelled by user")
            await self._emit(research_id, "error", status="cancelled", message="Research job cancelled")
        except Exception as exc:
            logger.exception("Pipeline failed for %s: %s", research_id, exc)
            repo.update_job_status(research_id, ResearchStatus.FAILED, error_message=str(exc))
            await self._emit(research_id, "error", status="failed", message=str(exc))
        finally:
            await self._close_stream(research_id)
            self._tasks.pop(research_id, None)
            self._cancelled.discard(research_id)
            db.close()


orchestrator = ResearchOrchestrator()
