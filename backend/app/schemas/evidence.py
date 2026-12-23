from enum import Enum
from pydantic import BaseModel, Field


class EvidenceCategory(str, Enum):
    FACT = "fact"
    STATISTIC = "statistic"
    FINDING = "finding"
    ESTIMATE = "estimate"
    PREDICTION = "prediction"
    OPINION = "opinion"
    LIMITATION = "limitation"


class EvidenceItem(BaseModel):
    evidence_id: str
    claim: str
    supporting_passage: str
    source_id: str
    source_url: str
    source_title: str
    publication_date: str | None = None
    page_number: str | None = None
    section_heading: str | None = None
    category: EvidenceCategory = EvidenceCategory.FINDING
    confidence: float = Field(default=0.8, ge=0.0, le=1.0)


class CitationReference(BaseModel):
    citation_number: int
    source_id: str
    title: str
    url: str
    publisher: str | None = None
    publication_date: str | None = None
    section_or_page: str | None = None


class ClaimMapping(BaseModel):
    statement: str
    evidence_ids: list[str] = Field(default_factory=list)
    citation_numbers: list[int] = Field(default_factory=list)
    supported_by_multiple_sources: bool = False
    has_conflicting_evidence: bool = False
    is_supported: bool = True


class CitationValidationResult(BaseModel):
    total_inline_citations: int = 0
    valid_inline_citations: int = 0
    invalid_citation_numbers: list[int] = Field(default_factory=list)
    uncited_references: list[int] = Field(default_factory=list)
    citation_precision: float = 1.0
    warnings: list[str] = Field(default_factory=list)
