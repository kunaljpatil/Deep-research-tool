import re
from backend.app.schemas.evidence import (
    CitationReference,
    CitationValidationResult,
    EvidenceItem,
)
from backend.app.schemas.source import CandidateSource


class CitationService:
    """Manages inline citation numbering, reference formatting, and validation."""

    def build_references(
        self,
        evidence: list[EvidenceItem],
        sources: list[CandidateSource],
    ) -> tuple[list[CitationReference], dict[str, int]]:
        """Create ordered [1..N] references for sources that backed extracted evidence."""
        source_map = {s.source_id: s for s in sources}
        source_to_num: dict[str, int] = {}
        references: list[CitationReference] = []

        for ev in evidence:
            if ev.source_id in source_to_num:
                continue
            num = len(references) + 1
            source_to_num[ev.source_id] = num
            src = source_map.get(ev.source_id)
            publisher = (
                src.verification.publisher_name
                if src and src.verification and src.verification.publisher_name
                else (src.domain if src else None)
            )
            section_or_page = ev.page_number or ev.section_heading
            references.append(
                CitationReference(
                    citation_number=num,
                    source_id=ev.source_id,
                    title=ev.source_title,
                    url=ev.source_url,
                    publisher=publisher,
                    publication_date=ev.publication_date,
                    section_or_page=section_or_page,
                )
            )

        return references, source_to_num

    def format_references_markdown(self, references: list[CitationReference]) -> str:
        """Render a clean Markdown References section."""
        if not references:
            return "## References\n\nNo verified references available."
        lines = ["## References", ""]
        for ref in references:
            parts = [f"[{ref.citation_number}] **{ref.title}**"]
            if ref.publisher:
                parts.append(f"Publisher/Domain: {ref.publisher}")
            if ref.publication_date:
                parts.append(f"Date: {ref.publication_date}")
            if ref.section_or_page:
                parts.append(f"Section: {ref.section_or_page}")
            parts.append(ref.url)
            lines.append("- " + " — ".join(parts))
        return "\n".join(lines)

    def validate_citations(
        self,
        markdown_content: str,
        references: list[CitationReference],
    ) -> CitationValidationResult:
        """Verify that inline [n] citations in the report map to valid References."""
        valid_nums = {r.citation_number for r in references}
        # Exclude the References section itself when scanning inline citations
        body = re.split(r"(?m)^##\s+References\b", markdown_content, maxsplit=1)[0]
        found_nums = [int(m) for m in re.findall(r"\[(\d+)\]", body)]

        invalid = sorted({n for n in found_nums if n not in valid_nums})
        used = set(found_nums) & valid_nums
        uncited = sorted(valid_nums - used)

        total = len(found_nums)
        valid_count = sum(1 for n in found_nums if n in valid_nums)
        precision = round(valid_count / total, 3) if total > 0 else (1.0 if not references else 0.0)

        warnings: list[str] = []
        if invalid:
            warnings.append(f"Invalid citation numbers not in References: {invalid}")
        if total == 0 and references:
            warnings.append("Report body contains no inline [n] citations.")

        return CitationValidationResult(
            total_inline_citations=total,
            valid_inline_citations=valid_count,
            invalid_citation_numbers=invalid,
            uncited_references=uncited,
            citation_precision=precision,
            warnings=warnings,
        )
