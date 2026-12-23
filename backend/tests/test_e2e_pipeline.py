import pytest
from fastapi.testclient import TestClient

from backend.app.database.connection import SessionLocal, init_db
from backend.app.database.repositories.research_repo import ResearchRepository
from backend.app.main import app
from backend.app.schemas.evidence import EvidenceCategory, EvidenceItem
from backend.app.schemas.report import CriticEvaluation, CriticScores, ResearchReport
from backend.app.schemas.research import ResearchPlan
from backend.app.schemas.source import CandidateSource, ExtractionStatus, ScrapedSource, SearchQueryItem
from backend.app.services.research_orchestrator import ResearchOrchestrator


@pytest.mark.asyncio
async def test_e2e_pipeline_with_revision_loop_and_persistence(monkeypatch):
    init_db()
    orch = ResearchOrchestrator()
    rid = orch.new_research_id()

    db = SessionLocal()
    ResearchRepository(db).create_job(rid, "Quantum error correction progress")
    db.close()

    # Mock external dependencies for deterministic E2E execution
    monkeypatch.setattr("backend.app.services.research_orchestrator.get_llm", lambda: object())

    async def fake_create_plan(self, topic):
        return ResearchPlan(
            topic=topic,
            dimensions=["surface codes", "hardware"],
            research_questions=["What logical error rates were achieved?"],
            search_queries=[SearchQueryItem(query="quantum error correction 2026", dimension="surface codes")],
        )

    async def fake_follow_up(self, topic, plan, evidence):
        return []

    async def fake_discover(self, queries, existing_urls=None, max_candidates=None):
        return [
            CandidateSource(
                source_id="S1",
                url="https://nature.com/articles/qec-2026",
                normalized_url="https://nature.com/articles/qec-2026",
                domain="nature.com",
                title="Below-Threshold Quantum Error Correction",
                snippet="Logical qubit error rate suppressed below threshold.",
                publication_date="2026-01-15",
                search_score=0.95,
                query_origin=queries[0].query,
            )
        ]

    async def fake_scrape(self, candidates):
        return [
            ScrapedSource(
                source_id="S1",
                url="https://nature.com/articles/qec-2026",
                domain="nature.com",
                title="Below-Threshold Quantum Error Correction",
                publication_date="2026-01-15",
                extracted_text="Experiments demonstrated exponential error suppression in surface codes.",
                char_count=70,
                extraction_status=ExtractionStatus.SCRAPED,
            )
        ]

    async def fake_extract(self, topic, sources):
        return [
            EvidenceItem(
                evidence_id="E1",
                claim="Surface codes achieved exponential error suppression.",
                supporting_passage="Experiments demonstrated exponential error suppression in surface codes.",
                source_id="S1",
                source_url="https://nature.com/articles/qec-2026",
                source_title="Below-Threshold Quantum Error Correction",
                publication_date="2026-01-15",
                category=EvidenceCategory.FINDING,
            )
        ]

    async def fake_write(
        self,
        topic,
        plan,
        evidence,
        source_to_num,
        references,
        critic_feedback=None,
        previous_report=None,
        revision_round=0,
    ):
        md = (
            f"# {topic}\n\n## Executive Summary\nSurface codes achieved exponential error suppression [1].\n\n"
            "## References\n\n- [1] **Below-Threshold Quantum Error Correction** — https://nature.com/articles/qec-2026\n"
        )
        from backend.app.services.citation_service import CitationService

        val = CitationService().validate_citations(md, references)
        return ResearchReport(
            title=topic,
            markdown_content=md,
            references=references,
            citation_validation=val,
            revision_round=revision_round,
        )

    critic_calls = {"n": 0}

    async def fake_critic(self, topic, plan, report_markdown, evidence, citation_validation):
        critic_calls["n"] += 1
        if critic_calls["n"] == 1:
            return CriticEvaluation(
                overall_score=6.8,
                scores=CriticScores(
                    factual_accuracy=8.0,
                    citation_correctness=9.0,
                    source_reliability=9.0,
                    evidence_coverage=6.0,
                    research_completeness=5.5,
                    logical_consistency=8.0,
                ),
                strengths=["Accurate citation [1]."],
                identified_issues=["Needs hardware comparison."],
                recommended_corrections=["Expand hardware section."],
                revision_needed=True,
                verdict="Needs 1 revision for completeness.",
            )
        return CriticEvaluation(
            overall_score=8.7,
            scores=CriticScores(
                factual_accuracy=9.0,
                citation_correctness=9.5,
                source_reliability=9.0,
                evidence_coverage=8.5,
                research_completeness=8.5,
                logical_consistency=9.0,
            ),
            strengths=["Well cited and thorough."],
            revision_needed=False,
            verdict="Accepted.",
        )

    monkeypatch.setattr("backend.app.agents.planner.PlannerAgent.create_plan", fake_create_plan)
    monkeypatch.setattr("backend.app.agents.planner.PlannerAgent.plan_follow_up_queries", fake_follow_up)
    monkeypatch.setattr("backend.app.services.search_service.SearchService.discover_sources", fake_discover)
    monkeypatch.setattr("backend.app.services.scraping_service.ScrapingService.scrape_sources", fake_scrape)
    monkeypatch.setattr("backend.app.services.evidence_extraction.EvidenceExtractionService.extract_all", fake_extract)
    monkeypatch.setattr("backend.app.agents.writer_agent.WriterAgent.write_report", fake_write)
    monkeypatch.setattr("backend.app.agents.critic_agent.CriticAgent.evaluate_report", fake_critic)

    await orch.run_pipeline(rid, "Quantum error correction progress", max_revisions=2)

    with TestClient(app) as client:
        detail = client.get(f"/api/research/{rid}").json()
        assert detail["status"] == "completed"
        assert detail["revision_count"] == 1

        rep = client.get(f"/api/research/{rid}/report").json()
        assert "[1]" in rep["report_markdown"]
        assert len(rep["revision_history"]) == 2
        assert rep["critic_evaluation"]["overall_score"] == 8.7

        srcs = client.get(f"/api/research/{rid}/sources").json()
        assert len(srcs["sources"]) == 1
        assert len(srcs["evidence"]) == 1

        ev = client.get(f"/api/research/{rid}/evaluation").json()
        assert ev["research_quality"]["citation_precision"] == 1.0
        assert ev["report_quality"]["critic_overall_score"] == 8.7
