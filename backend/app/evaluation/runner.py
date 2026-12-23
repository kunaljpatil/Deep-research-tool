import asyncio
import json
from pathlib import Path

from backend.app.evaluation.dataset import BENCHMARK_DATASET
from backend.app.schemas.evaluation import BenchmarkCase


def summarize_dataset(cases: list[BenchmarkCase] = BENCHMARK_DATASET) -> dict:
    """Return structural summary of the benchmark evaluation dataset."""
    return {
        "total_cases": len(cases),
        "avg_dimensions_per_case": round(
            sum(len(c.expected_dimensions) for c in cases) / max(1, len(cases)), 2
        ),
        "sample_topics": [c.topic for c in cases[:5]],
    }


async def run_live_benchmark(limit: int = 3, output_path: str | None = None) -> list[dict]:
    """Run live end-to-end research jobs on a slice of BENCHMARK_DATASET."""
    from backend.app.database.connection import SessionLocal, init_db
    from backend.app.database.repositories.research_repo import ResearchRepository
    from backend.app.services.research_orchestrator import orchestrator

    init_db()
    results: list[dict] = []
    for case in BENCHMARK_DATASET[:limit]:
        rid = orchestrator.new_research_id()
        db = SessionLocal()
        repo = ResearchRepository(db)
        repo.create_job(rid, case.topic)
        db.close()

        await orchestrator.run_pipeline(rid, case.topic)

        db = SessionLocal()
        repo = ResearchRepository(db)
        eval_rec = repo.get_evaluation(rid)
        job = repo.get_job(rid)
        results.append(
            {
                "case_id": case.case_id,
                "research_id": rid,
                "status": job.status if job else "unknown",
                "evaluation": eval_rec.summary_json if eval_rec else None,
            }
        )
        db.close()

    if output_path:
        Path(output_path).write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


if __name__ == "__main__":
    print(json.dumps(summarize_dataset(), indent=2))
