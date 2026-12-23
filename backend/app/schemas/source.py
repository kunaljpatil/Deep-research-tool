from enum import Enum
from pydantic import BaseModel, Field


class SourceCategory(str, Enum):
    OFFICIAL = "official"
    ACADEMIC = "academic"
    GOVERNMENT = "government"
    INDUSTRY_REPORT = "industry_report"
    REPUTABLE_NEWS = "reputable_news"
    BLOG_OPINION = "blog_opinion"


class ExtractionStatus(str, Enum):
    PENDING = "pending"
    SELECTED = "selected"
    SCRAPED = "scraped"
    FAILED = "failed"
    SKIPPED = "skipped"


class SearchQueryItem(BaseModel):
    query: str
    dimension: str = "general"
    round_number: int = 1


class SourceVerificationResult(BaseModel):
    category: SourceCategory
    credibility_score: float = Field(ge=0.0, le=1.0)
    relevance_score: float = Field(ge=0.0, le=1.0)
    quality_score: float = Field(ge=0.0, le=1.0)
    is_primary_source: bool = False
    publisher_verified: bool = False
    publisher_name: str | None = None
    selection_reason: str
    metadata_notes: str = ""


class CandidateSource(BaseModel):
    source_id: str
    url: str
    normalized_url: str
    domain: str
    title: str
    snippet: str = ""
    raw_content: str | None = None
    publication_date: str | None = None
    author: str | None = None
    search_score: float = 0.0
    query_origin: str = ""
    verification: SourceVerificationResult | None = None
    extraction_status: ExtractionStatus = ExtractionStatus.PENDING


class ScrapedSource(BaseModel):
    source_id: str
    url: str
    domain: str
    title: str
    publication_date: str | None = None
    author: str | None = None
    category: SourceCategory = SourceCategory.BLOG_OPINION
    quality_score: float = 0.0
    relevance_score: float = 0.0
    selection_reason: str = ""
    extracted_text: str = ""
    section_headings: list[str] = Field(default_factory=list)
    char_count: int = 0
    extraction_status: ExtractionStatus = ExtractionStatus.SCRAPED
    error_message: str | None = None
