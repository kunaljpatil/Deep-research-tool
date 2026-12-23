"""CLI entry point for the upgraded multi-agent Deep Research pipeline."""
import asyncio

from backend.app.core.logging import configure_logging
from backend.app.database.connection import SessionLocal, init_db
from backend.app.database.repositories.research_repo import ResearchRepository
from backend.app.services.research_orchestrator import orchestrator


async def run_cli(topic: str) -> None:
    configure_logging()
    init_db()
    rid = orchestrator.new_research_id()
    db = SessionLocal()
    ResearchRepository(db).create_job(rid, topic)
    db.close()

    print(f"Starting research job {rid} for: {topic}")
    await orchestrator.run_pipeline(rid, topic)

    db = SessionLocal()
    repo = ResearchRepository(db)
    report = repo.get_latest_report(rid)
    critic = repo.get_critic_history(rid)
    db.close()

    if report:
        print("\n" + "=" * 60)
        print(report.markdown_content)
    if critic:
        last = critic[-1]
        print("\n" + "=" * 60)
        print(f"Critic Score: {last.overall_score}/10 | Verdict: {last.evaluation_json.get('verdict')}")


if __name__ == "__main__":
    user_topic = input("\nEnter a research topic: ").strip()
    if user_topic:
        asyncio.run(run_cli(user_topic))
