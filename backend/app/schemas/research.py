from datetime import datetime
from enum import Enum
from typing import Any
from pydantic import BaseModel, Field

from backend.app.schemas.evidence import CitationReference, EvidenceItem
from backend.app.schemas.report import CriticEvaluation, RevisionEntry
from backend.app.schemas.source import CandidateSource, SearchQueryItem


class ResearchStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ResearchStage(str, Enum):
    PLANNER = "planner"
    SEARCH = "search"
    VERIFICATION = "verification"
    READER = "reader"
    EVIDENCE = "evidence"
    WRITER = "writer"
    CRITIC = "critic"
    REVISION = "revision"


class ResearchPlan(BaseModel):
    topic: str
    dimensions: list[str] = Field(default_factory=list)
    research_questions: list[str] = Field(default_factory=list)
    search_queries: list[SearchQueryItem] = Field(default_factory=list)


class ResearchCreateRequest(BaseModel):
    topic: str = Field(..., min_length=3, max_length=500)
    max_sources: int | None = Field(default=None, ge=1, le=15)
    max_revisions: int | None = Field(default=None, ge=0, le=3)


class ResearchCreateResponse(BaseModel):
    research_id: str
    topic: str
    status: ResearchStatus
    stream_url: str
    created_at: datetime


class ResearchListItem(BaseModel):
    research_id: str
    topic: str
    status: ResearchStatus
    current_stage: str | None = None
    revision_count: int = 0
    critic_score: float | None = None
    created_at: datetime
    completed_at: datetime | None = None


class ResearchDetailResponse(BaseModel):
    research_id: str
    topic: str
    status: ResearchStatus
    current_stage: str | None = None
    stage_states: dict[str, str] = Field(default_factory=dict)
    plan: ResearchPlan | None = None
    sources_discovered: int = 0
    sources_extracted: int = 0
    evidence_count: int = 0
    revision_count: int = 0
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime
    completed_at: datetime | None = None


class ReportResponse(BaseModel):
    research_id: str
    topic: str
    status: ResearchStatus
    report_markdown: str | None = None
    references: list[CitationReference] = Field(default_factory=list)
    critic_evaluation: CriticEvaluation | None = None
    revision_history: list[RevisionEntry] = Field(default_factory=list)


class SourcesResponse(BaseModel):
    research_id: str
    queries: list[SearchQueryItem] = Field(default_factory=list)
    sources: list[CandidateSource] = Field(default_factory=list)
    evidence: list[EvidenceItem] = Field(default_factory=list)


class ResearchEvent(BaseModel):
    type: str
    research_id: str
    stage: str | None = None
    status: str | None = None
    message: str | None = None
    data: dict[str, Any] | None = None
    timestamp: datetime
