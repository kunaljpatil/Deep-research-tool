from pydantic import BaseModel, Field


class RetrievalMetrics(BaseModel):
    precision_at_k: float = Field(ge=0.0, le=1.0)
    recall_at_k: float = Field(ge=0.0, le=1.0)
    avg_source_relevance: float = Field(ge=0.0, le=1.0)
    source_diversity_score: float = Field(ge=0.0, le=1.0)
    unique_domains: int = 0
    unique_categories: int = 0


class ResearchQualityMetrics(BaseModel):
    claim_support_rate: float = Field(ge=0.0, le=1.0)
    citation_precision: float = Field(ge=0.0, le=1.0)
    citation_completeness: float = Field(ge=0.0, le=1.0)
    evidence_coverage: float = Field(ge=0.0, le=1.0)
    contradiction_count: int = 0
    dimension_coverage_rate: float = Field(ge=0.0, le=1.0)


class ReportQualityMetrics(BaseModel):
    faithfulness: float = Field(ge=0.0, le=1.0)
    answer_relevance: float = Field(ge=0.0, le=1.0)
    logical_consistency: float = Field(ge=0.0, le=1.0)
    completeness: float = Field(ge=0.0, le=1.0)
    critic_overall_score: float = Field(ge=0.0, le=10.0)


class EngineeringMetrics(BaseModel):
    execution_time_seconds: float = 0.0
    search_api_calls: int = 0
    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0
    sources_discovered: int = 0
    sources_attempted: int = 0
    sources_extracted: int = 0
    extraction_failure_rate: float = 0.0


class EvaluationSummary(BaseModel):
    research_id: str
    retrieval: RetrievalMetrics
    research_quality: ResearchQualityMetrics
    report_quality: ReportQualityMetrics
    engineering: EngineeringMetrics


class BenchmarkCase(BaseModel):
    case_id: str
    topic: str
    expected_dimensions: list[str]
    expected_keywords: list[str]
    reference_domains: list[str] = Field(default_factory=list)
