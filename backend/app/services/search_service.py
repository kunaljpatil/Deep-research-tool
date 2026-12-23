import asyncio
import logging
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

from tavily import TavilyClient
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from backend.app.core.config import get_settings
from backend.app.core.exceptions import ExternalServiceError
from backend.app.schemas.source import CandidateSource, SearchQueryItem

logger = logging.getLogger(__name__)

_TRACKING_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "ref",
}


def normalize_url(url: str) -> str:
    """Normalize a URL by removing tracking query params, fragments, and trailing slashes."""
    parsed = urlparse(url.strip())
    scheme = (parsed.scheme or "https").lower()
    netloc = parsed.netloc.lower()
    if netloc.startswith("www."):
        netloc = netloc[4:]
    path = parsed.path.rstrip("/") or "/"
    filtered_query = [
        (k, v) for k, v in parse_qsl(parsed.query) if k.lower() not in _TRACKING_PARAMS
    ]
    query = urlencode(sorted(filtered_query))
    return urlunparse((scheme, netloc, path, "", query, ""))


def extract_domain(url: str) -> str:
    """Extract clean domain name from a URL."""
    netloc = urlparse(url.strip()).netloc.lower()
    if ":" in netloc:
        netloc = netloc.split(":", 1)[0]
    if netloc.startswith("www."):
        netloc = netloc[4:]
    return netloc


class SearchService:
    """Multi-query Tavily search and URL deduplication service."""

    def __init__(self, client: TavilyClient | None = None) -> None:
        settings = get_settings()
        self.settings = settings
        self._client = client
        self.api_calls = 0

    @property
    def client(self) -> TavilyClient:
        if self._client is None:
            if not self.settings.tavily_api_key:
                raise ExternalServiceError("Tavily", "TAVILY_API_KEY is not configured.")
            self._client = TavilyClient(api_key=self.settings.tavily_api_key)
        return self._client

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=1, max=8),
        retry=retry_if_exception_type(Exception),
        reraise=True,
    )
    def _search_sync(self, query: str, max_results: int) -> dict:
        self.api_calls += 1
        return self.client.search(
            query=query,
            max_results=max_results,
            search_depth="advanced",
            include_raw_content=False,
        )

    async def search_query(
        self, query_item: SearchQueryItem, max_results: int | None = None
    ) -> list[dict]:
        """Execute a single Tavily search asynchronously."""
        limit = max_results or self.settings.max_results_per_query
        try:
            response = await asyncio.to_thread(self._search_sync, query_item.query, limit)
            return response.get("results", [])
        except ExternalServiceError:
            raise
        except Exception as exc:
            logger.warning("Tavily search failed for query '%s': %s", query_item.query, exc)
            return []

    async def discover_sources(
        self,
        queries: list[SearchQueryItem],
        existing_urls: set[str] | None = None,
        max_candidates: int | None = None,
    ) -> list[CandidateSource]:
        """Run multiple queries, deduplicate URLs/titles, and return candidate sources."""
        limit = max_candidates or self.settings.max_candidate_urls
        seen_urls: set[str] = set(existing_urls or set())
        seen_titles: set[str] = set()
        candidates: list[CandidateSource] = []

        tasks = [self.search_query(q) for q in queries]
        results_per_query = await asyncio.gather(*tasks)

        idx = len(seen_urls) + 1
        for query_item, results in zip(queries, results_per_query):
            for r in results:
                raw_url = (r.get("url") or "").strip()
                if not raw_url:
                    continue
                norm_url = normalize_url(raw_url)
                title = (r.get("title") or "Untitled").strip()
                norm_title = " ".join(title.lower().split())

                if norm_url in seen_urls or (norm_title and norm_title in seen_titles):
                    continue

                seen_urls.add(norm_url)
                if norm_title:
                    seen_titles.add(norm_title)

                candidates.append(
                    CandidateSource(
                        source_id=f"S{idx}",
                        url=raw_url,
                        normalized_url=norm_url,
                        domain=extract_domain(raw_url),
                        title=title,
                        snippet=(r.get("content") or "")[:600],
                        raw_content=r.get("raw_content"),
                        publication_date=r.get("published_date"),
                        author=r.get("author"),
                        search_score=float(r.get("score") or 0.5),
                        query_origin=query_item.query,
                    )
                )
                idx += 1
                if len(candidates) >= limit:
                    return candidates

        return candidates
