from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.app.core.exceptions import ResearchNotFoundError
from backend.app.database.connection import get_db
from backend.app.database.repositories.research_repo import ResearchRepository
from backend.app.schemas.evidence import EvidenceCategory, EvidenceItem
from backend.app.schemas.research import SourcesResponse
from backend.app.schemas.source import (
    CandidateSource,
    ExtractionStatus,
    SearchQueryItem,
    SourceCategory,
    SourceVerificationResult,
)

router = APIRouter(prefix="/research", tags=["Sources"])


@router.get(
    "/{research_id}/sources",
    response_model=SourcesResponse,
    summary="Get discovered, verified, and scraped sources along with extracted evidence",
)
async def get_sources(
    research_id: str,
    db: Session = Depends(get_db),
) -> SourcesResponse:
    repo = ResearchRepository(db)
    job = repo.get_job(research_id)
    if not job:
        raise ResearchNotFoundError(research_id)

    queries = [
        SearchQueryItem(query=q.query, dimension=q.dimension, round_number=q.round_number)
        for q in repo.get_queries(research_id)
    ]
    sources = [
        CandidateSource(
            source_id=s.source_id,
            url=s.url,
            normalized_url=s.normalized_url,
            domain=s.domain,
            title=s.title,
            snippet=s.snippet,
            publication_date=s.publication_date,
            author=s.author,
            search_score=s.search_score,
            query_origin=s.query_origin,
            extraction_status=ExtractionStatus(s.extraction_status),
            verification=SourceVerificationResult(
                category=SourceCategory(s.category),
                credibility_score=s.credibility_score,
                relevance_score=s.relevance_score,
                quality_score=s.quality_score,
                is_primary_source=s.is_primary_source,
                publisher_verified=s.publisher_verified,
                publisher_name=s.publisher_name,
                selection_reason=s.selection_reason,
            ),
        )
        for s in repo.get_sources(research_id)
    ]
    evidence = [
        EvidenceItem(
            evidence_id=e.evidence_id,
            claim=e.claim,
            supporting_passage=e.supporting_passage,
            source_id=e.source_id,
            source_url=e.source_url,
            source_title=e.source_title,
            publication_date=e.publication_date,
            page_number=e.page_number,
            section_heading=e.section_heading,
            category=EvidenceCategory(e.category),
            confidence=e.confidence,
        )
        for e in repo.get_evidence(research_id)
    ]

    return SourcesResponse(
        research_id=research_id,
        queries=queries,
        sources=sources,
        evidence=evidence,
    )
