import re
from backend.app.schemas.source import (
    CandidateSource,
    ExtractionStatus,
    SourceCategory,
    SourceVerificationResult,
)

_ACADEMIC_DOMAINS = {
    "arxiv.org",
    "scholar.google.com",
    "pubmed.ncbi.nlm.nih.gov",
    "ncbi.nlm.nih.gov",
    "nature.com",
    "science.org",
    "sciencedirect.com",
    "springer.com",
    "ieee.org",
    "ieeexplore.ieee.org",
    "acm.org",
    "dl.acm.org",
    "semanticscholar.org",
    "biorxiv.org",
    "medrxiv.org",
    "plos.org",
}

_INDUSTRY_DOMAINS = {
    "mckinsey.com",
    "gartner.com",
    "forrester.com",
    "bcg.com",
    "deloitte.com",
    "pwc.com",
    "statista.com",
    "iea.org",
    "irena.org",
    "imf.org",
    "worldbank.org",
    "oecd.org",
    "weforum.org",
    "who.int",
}

_REPUTABLE_NEWS_DOMAINS = {
    "reuters.com",
    "apnews.com",
    "bloomberg.com",
    "ft.com",
    "wsj.com",
    "nytimes.com",
    "bbc.com",
    "bbc.co.uk",
    "economist.com",
    "nature.com",
    "technologyreview.com",
    "arstechnica.com",
    "theverge.com",
    "cnbc.com",
}

_CATEGORY_CREDIBILITY = {
    SourceCategory.GOVERNMENT: 0.92,
    SourceCategory.ACADEMIC: 0.92,
    SourceCategory.OFFICIAL: 0.86,
    SourceCategory.INDUSTRY_REPORT: 0.82,
    SourceCategory.REPUTABLE_NEWS: 0.76,
    SourceCategory.BLOG_OPINION: 0.48,
}


def classify_domain(domain: str, title: str, url: str) -> tuple[SourceCategory, bool, str | None]:
    """Classify a source domain into a category without fabricating metadata."""
    d = domain.lower()
    if d.endswith(".gov") or d.endswith(".gov.uk") or ".gov." in d or d.endswith(".mil"):
        return SourceCategory.GOVERNMENT, True, d
    if d in _ACADEMIC_DOMAINS or d.endswith(".edu") or ".ac." in d:
        return SourceCategory.ACADEMIC, True, d
    if d in _INDUSTRY_DOMAINS:
        return SourceCategory.INDUSTRY_REPORT, True, d
    if d in _REPUTABLE_NEWS_DOMAINS:
        return SourceCategory.REPUTABLE_NEWS, False, d
    if any(
        token in url.lower()
        for token in ("/docs", "/documentation", "/whitepaper", "/research", "/investor")
    ) or any(word in title.lower() for word in ("official", "annual report", "press release")):
        return SourceCategory.OFFICIAL, True, d
    return SourceCategory.BLOG_OPINION, False, None


def compute_topic_relevance(topic: str, title: str, snippet: str) -> float:
    """Compute lexical overlap relevance between topic and source title/snippet."""
    stop = {"the", "and", "for", "with", "of", "in", "on", "to", "a", "an", "how", "what", "is"}
    topic_terms = {
        w for w in re.findall(r"[a-z0-9]+", topic.lower()) if len(w) > 2 and w not in stop
    }
    if not topic_terms:
        return 0.5
    text_terms = set(re.findall(r"[a-z0-9]+", f"{title} {snippet}".lower()))
    overlap = len(topic_terms & text_terms) / len(topic_terms)
    return min(1.0, round(0.35 + 0.65 * overlap, 3))


class SourceVerificationService:
    """Evaluates source credibility, relevance, and diversity for multi-source selection."""

    def verify_source(self, topic: str, source: CandidateSource) -> SourceVerificationResult:
        category, is_primary, publisher = classify_domain(
            source.domain, source.title, source.url
        )
        base_cred = _CATEGORY_CREDIBILITY[category]
        # Slight bonus when publication date or author metadata is explicitly present
        metadata_bonus = 0.04 if source.publication_date else 0.0
        credibility = min(1.0, round(base_cred + metadata_bonus, 3))

        lexical_rel = compute_topic_relevance(topic, source.title, source.snippet)
        relevance = min(1.0, round(0.55 * lexical_rel + 0.45 * min(1.0, source.search_score), 3))

        quality = round(0.50 * relevance + 0.40 * credibility + (0.10 if is_primary else 0.0), 3)

        reasons = [f"category={category.value}", f"relevance={relevance:.2f}", f"credibility={credibility:.2f}"]
        if is_primary:
            reasons.append("primary_or_institutional_source")
        if source.publication_date:
            reasons.append(f"published={source.publication_date}")

        notes = (
            "Metadata (domain/date/author) observed from search result; factual claims still require passage-level verification."
        )

        return SourceVerificationResult(
            category=category,
            credibility_score=credibility,
            relevance_score=relevance,
            quality_score=quality,
            is_primary_source=is_primary,
            publisher_verified=publisher is not None,
            publisher_name=publisher,
            selection_reason="; ".join(reasons),
            metadata_notes=notes,
        )

    def verify_and_rank(
        self,
        topic: str,
        candidates: list[CandidateSource],
        max_to_select: int,
    ) -> list[CandidateSource]:
        """Verify all candidates, rank with domain diversity, and mark top N as SELECTED."""
        for candidate in candidates:
            candidate.verification = self.verify_source(topic, candidate)

        # Sort by quality_score descending, then enforce domain diversity (max 2 per domain first)
        sorted_all = sorted(
            candidates,
            key=lambda c: c.verification.quality_score if c.verification else 0.0,
            reverse=True,
        )

        selected_ids: set[str] = set()
        domain_counts: dict[str, int] = {}
        for c in sorted_all:
            if len(selected_ids) >= max_to_select:
                break
            if domain_counts.get(c.domain, 0) < 2:
                selected_ids.add(c.source_id)
                domain_counts[c.domain] = domain_counts.get(c.domain, 0) + 1

        # Fill remaining slots if diversity cap left fewer than max_to_select
        for c in sorted_all:
            if len(selected_ids) >= max_to_select:
                break
            if c.source_id not in selected_ids:
                selected_ids.add(c.source_id)

        for c in sorted_all:
            c.extraction_status = (
                ExtractionStatus.SELECTED
                if c.source_id in selected_ids
                else ExtractionStatus.SKIPPED
            )

        return sorted_all
