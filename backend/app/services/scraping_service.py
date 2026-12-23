import asyncio
import logging
import re

import aiohttp
from bs4 import BeautifulSoup

from backend.app.core.config import get_settings
from backend.app.schemas.source import CandidateSource, ExtractionStatus, ScrapedSource

logger = logging.getLogger(__name__)

_INJECTION_PATTERNS = [
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"system\s+prompt", re.IGNORECASE),
    re.compile(r"you\s+are\s+now\s+a", re.IGNORECASE),
]


def sanitize_scraped_text(text: str) -> str:
    """Collapse whitespace and flag potential prompt-injection strings in untrusted web text."""
    cleaned = " ".join(text.split())
    for pat in _INJECTION_PATTERNS:
        cleaned = pat.sub("[FILTERED_UNTRUSTED_TEXT]", cleaned)
    return cleaned


def extract_readable_html(html: str, max_chars: int) -> tuple[str, list[str]]:
    """Parse HTML into clean text and section headings."""
    soup = BeautifulSoup(html, "lxml")
    for tag in soup(["script", "style", "nav", "footer", "header", "aside", "noscript", "svg"]):
        tag.decompose()

    headings: list[str] = []
    for h in soup.find_all(["h1", "h2", "h3"]):
        txt = " ".join(h.get_text(" ", strip=True).split())
        if txt and len(txt) < 180:
            headings.append(txt)
        if len(headings) >= 15:
            break

    text = sanitize_scraped_text(soup.get_text(separator=" ", strip=True))
    return text[:max_chars], headings


class ScrapingService:
    """Concurrent, resilient multi-source web scraper."""

    def __init__(self) -> None:
        self.settings = get_settings()

    async def _scrape_one(
        self,
        session: aiohttp.ClientSession,
        semaphore: asyncio.Semaphore,
        candidate: CandidateSource,
    ) -> ScrapedSource:
        v = candidate.verification
        base_kwargs = dict(
            source_id=candidate.source_id,
            url=candidate.url,
            domain=candidate.domain,
            title=candidate.title,
            publication_date=candidate.publication_date,
            author=candidate.author,
            category=v.category if v else "blog_opinion",
            quality_score=v.quality_score if v else 0.0,
            relevance_score=v.relevance_score if v else 0.0,
            selection_reason=v.selection_reason if v else "",
        )

        async with semaphore:
            try:
                timeout = aiohttp.ClientTimeout(total=self.settings.scrape_timeout_seconds)
                async with session.get(candidate.url, timeout=timeout, allow_redirects=True) as resp:
                    if resp.status >= 400:
                        raise RuntimeError(f"HTTP {resp.status}")
                    ctype = (resp.headers.get("Content-Type") or "").lower()
                    if "pdf" in ctype:
                        raise RuntimeError("PDF binary response (not HTML)")
                    html = await resp.text(errors="replace")

                text, headings = extract_readable_html(html, self.settings.max_chars_per_source)
                if len(text) < 120 and candidate.snippet:
                    text = sanitize_scraped_text(candidate.snippet)

                return ScrapedSource(
                    **base_kwargs,
                    extracted_text=text,
                    section_headings=headings,
                    char_count=len(text),
                    extraction_status=ExtractionStatus.SCRAPED,
                )
            except Exception as exc:
                logger.warning("Scrape failed for %s: %s", candidate.url, exc)
                # Fall back to Tavily snippet if available so research still has partial signal
                if candidate.snippet and len(candidate.snippet) >= 80:
                    fallback_text = sanitize_scraped_text(candidate.snippet)
                    return ScrapedSource(
                        **base_kwargs,
                        extracted_text=fallback_text,
                        section_headings=[],
                        char_count=len(fallback_text),
                        extraction_status=ExtractionStatus.FAILED,
                        error_message=f"Live scrape failed ({exc}); snippet retained.",
                    )
                return ScrapedSource(
                    **base_kwargs,
                    extracted_text="",
                    section_headings=[],
                    char_count=0,
                    extraction_status=ExtractionStatus.FAILED,
                    error_message=str(exc),
                )

    async def scrape_sources(self, candidates: list[CandidateSource]) -> list[ScrapedSource]:
        """Scrape selected candidate sources concurrently with bounded concurrency."""
        if not candidates:
            return []

        semaphore = asyncio.Semaphore(self.settings.scrape_concurrency)
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
            )
        }
        connector = aiohttp.TCPConnector(limit=self.settings.scrape_concurrency, ssl=False)
        async with aiohttp.ClientSession(headers=headers, connector=connector) as session:
            tasks = [self._scrape_one(session, semaphore, c) for c in candidates]
            return list(await asyncio.gather(*tasks))
