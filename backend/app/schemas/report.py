from datetime import datetime
from pydantic import BaseModel, Field

from backend.app.schemas.evidence import CitationReference, CitationValidationResult


class CriticScores(BaseModel):
    factual_accuracy: float = Field(ge=0.0, le=10.0)
    citation_correctness: float = Field(ge=0.0, le=10.0)
    source_reliability: float = Field(ge=0.0, le=10.0)
    evidence_coverage: float = Field(ge=0.0, le=10.0)
    research_completeness: float = Field(ge=0.0, le=10.0)
    logical_consistency: float = Field(ge=0.0, le=10.0)


class CriticEvaluation(BaseModel):
    overall_score: float = Field(ge=0.0, le=10.0)
    scores: CriticScores
    strengths: list[str] = Field(default_factory=list)
    identified_issues: list[str] = Field(default_factory=list)
    unsupported_claims: list[str] = Field(default_factory=list)
    incorrect_citations: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    recommended_corrections: list[str] = Field(default_factory=list)
    revision_needed: bool = False
    verdict: str = ""


class RevisionEntry(BaseModel):
    round_number: int
    overall_score: float
    revision_needed: bool
    issues_count: int
    verdict: str
    created_at: datetime


class ResearchReport(BaseModel):
    title: str
    markdown_content: str
    references: list[CitationReference] = Field(default_factory=list)
    citation_validation: CitationValidationResult = Field(
        default_factory=CitationValidationResult
    )
    revision_round: int = 0
