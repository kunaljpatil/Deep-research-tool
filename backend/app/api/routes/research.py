import asyncio
import json
from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from backend.app.core.exceptions import ResearchNotFoundError
from backend.app.database.connection import get_db
from backend.app.database.repositories.research_repo import ResearchRepository
from backend.app.schemas.research import (
    ResearchCreateRequest,
    ResearchCreateResponse,
    ResearchDetailResponse,
    ResearchListItem,
    ResearchPlan,
    ResearchStatus,
)
from backend.app.services.research_orchestrator import orchestrator

router = APIRouter(prefix="/research", tags=["Research"])


@router.post(
    "",
    response_model=ResearchCreateResponse,
    status_code=202,
    summary="Start a new multi-agent research job",
)
async def create_research(
    payload: ResearchCreateRequest,
    db: Session = Depends(get_db),
) -> ResearchCreateResponse:
    repo = ResearchRepository(db)
    research_id = orchestrator.new_research_id()
    job = repo.create_job(research_id=research_id, topic=payload.topic.strip())
    orchestrator.start_job(
        research_id=research_id,
        topic=job.topic,
        max_sources=payload.max_sources,
        max_revisions=payload.max_revisions,
    )
    return ResearchCreateResponse(
        research_id=job.id,
        topic=job.topic,
        status=ResearchStatus(job.status),
        stream_url=f"/api/research/{job.id}/stream",
        created_at=job.created_at,
    )


@router.get(
    "",
    response_model=list[ResearchListItem],
    summary="List recent research jobs",
)
async def list_research(
    limit: int = 30,
    db: Session = Depends(get_db),
) -> list[ResearchListItem]:
    repo = ResearchRepository(db)
    jobs = repo.list_jobs(limit=min(max(limit, 1), 100))
    items: list[ResearchListItem] = []
    for j in jobs:
        history = repo.get_critic_history(j.id)
        score = history[-1].overall_score if history else None
        items.append(
            ResearchListItem(
                research_id=j.id,
                topic=j.topic,
                status=ResearchStatus(j.status),
                current_stage=j.current_stage,
                revision_count=j.revision_count,
                critic_score=score,
                created_at=j.created_at,
                completed_at=j.completed_at,
            )
        )
    return items


@router.get(
    "/{research_id}",
    response_model=ResearchDetailResponse,
    summary="Get research job status and metadata",
)
async def get_research(
    research_id: str,
    db: Session = Depends(get_db),
) -> ResearchDetailResponse:
    repo = ResearchRepository(db)
    job = repo.get_job(research_id)
    if not job:
        raise ResearchNotFoundError(research_id)

    sources = repo.get_sources(research_id)
    evidence = repo.get_evidence(research_id)
    extracted = sum(1 for s in sources if s.extraction_status == "scraped")
    plan = ResearchPlan.model_validate(job.plan_json) if job.plan_json else None

    return ResearchDetailResponse(
        research_id=job.id,
        topic=job.topic,
        status=ResearchStatus(job.status),
        current_stage=job.current_stage,
        stage_states=job.stage_states or {},
        plan=plan,
        sources_discovered=len(sources),
        sources_extracted=extracted,
        evidence_count=len(evidence),
        revision_count=job.revision_count,
        error_message=job.error_message,
        created_at=job.created_at,
        updated_at=job.updated_at,
        completed_at=job.completed_at,
    )


@router.get(
    "/{research_id}/stream",
    summary="Stream real-time research progress via Server-Sent Events (SSE)",
)
async def stream_research(
    research_id: str,
    request: Request,
    db: Session = Depends(get_db),
) -> StreamingResponse:
    repo = ResearchRepository(db)
    job = repo.get_job(research_id)
    if not job:
        raise ResearchNotFoundError(research_id)

    queue = orchestrator.subscribe(research_id)

    async def event_generator():
        try:
            # If job already finished before subscriber connected and no buffered events exist
            if job.status in (
                ResearchStatus.COMPLETED.value,
                ResearchStatus.FAILED.value,
                ResearchStatus.CANCELLED.value,
            ) and queue.empty():
                payload = json.dumps(
                    {
                        "type": "done" if job.status == "completed" else "error",
                        "research_id": research_id,
                        "status": job.status,
                        "message": job.error_message or f"Job already {job.status}",
                    }
                )
                yield f"data: {payload}\n\n"
                return

            while True:
                if await request.is_disconnected():
                    break
                try:
                    event = await asyncio.wait_for(queue.get(), timeout=15.0)
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
                    continue
                if event is None:
                    break
                yield f"event: {event.type}\ndata: {event.model_dump_json()}\n\n"
        finally:
            orchestrator.unsubscribe(research_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.post(
    "/{research_id}/cancel",
    summary="Cancel a running research job",
)
async def cancel_research(
    research_id: str,
    db: Session = Depends(get_db),
) -> dict:
    repo = ResearchRepository(db)
    job = repo.get_job(research_id)
    if not job:
        raise ResearchNotFoundError(research_id)
    cancelled = await orchestrator.cancel_job(research_id)
    return {"research_id": research_id, "cancellation_requested": cancelled}
