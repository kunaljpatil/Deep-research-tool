import json
import logging
import re
from dataclasses import dataclass, field
from typing import Any, TypeVar

from langchain_core.messages import BaseMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from pydantic import BaseModel
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

from backend.app.core.config import get_settings
from backend.app.core.exceptions import ExternalServiceError

logger = logging.getLogger(__name__)
T = TypeVar("T", bound=BaseModel)


@dataclass
class TokenTracker:
    """Tracks LLM call counts, token usage, and estimated cost."""

    llm_calls: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0
    _lock: bool = field(default=False, repr=False)

    def record(self, response: Any) -> None:
        self.llm_calls += 1
        meta = getattr(response, "usage_metadata", None) or {}
        if not meta and isinstance(response, BaseMessage):
            meta = getattr(response, "response_metadata", {}).get("token_usage", {})
        in_tok = int(meta.get("input_tokens") or meta.get("prompt_tokens") or 0)
        out_tok = int(meta.get("output_tokens") or meta.get("completion_tokens") or 0)
        tot_tok = int(meta.get("total_tokens") or (in_tok + out_tok))
        self.prompt_tokens += in_tok
        self.completion_tokens += out_tok
        self.total_tokens += tot_tok
        # Approximate flash-lite pricing ($0.075 / 1M input, $0.30 / 1M output)
        self.estimated_cost_usd += (in_tok * 0.075 + out_tok * 0.30) / 1_000_000


def normalize_message_content(content: Any) -> str:
    """Normalize LangChain/Gemini message content (str or list of blocks) to str."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if "text" in item:
                    parts.append(str(item["text"]))
                elif "content" in item:
                    parts.append(str(item["content"]))
        return "\n".join(parts)
    return str(content)


def get_llm(temperature: float | None = None) -> ChatGoogleGenerativeAI:
    """Create a configured ChatGoogleGenerativeAI instance."""
    settings = get_settings()
    if not settings.gemini_api_key:
        raise ExternalServiceError("Gemini", "GEMINI_API_KEY is not configured.")
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.gemini_api_key,
        temperature=settings.llm_temperature if temperature is None else temperature,
        timeout=settings.llm_timeout_seconds,
    )


def _extract_json_block(text: str) -> str:
    fenced = re.search(r"```(?:json)?\s*([\s\S]*?)```", text)
    if fenced:
        return fenced.group(1).strip()
    brace_match = re.search(r"(\{[\s\S]*\}|\[[\s\S]*\])", text)
    if brace_match:
        return brace_match.group(1).strip()
    return text.strip()


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    retry=retry_if_exception_type(Exception),
    reraise=True,
)
async def invoke_text(
    llm: Any,
    messages: list[Any],
    tracker: TokenTracker | None = None,
) -> str:
    """Invoke LLM asynchronously with retry and normalized text output."""
    response = await llm.ainvoke(messages)
    if tracker is not None:
        tracker.record(response)
    if isinstance(response, BaseMessage):
        return normalize_message_content(response.content)
    return normalize_message_content(response)


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    retry=retry_if_exception_type(Exception),
    reraise=True,
)
async def invoke_structured(
    llm: Any,
    messages: list[Any],
    schema_cls: type[T],
    tracker: TokenTracker | None = None,
) -> T:
    """Invoke LLM for structured Pydantic output, with JSON fallback parsing."""
    try:
        structured_llm = llm.with_structured_output(schema_cls)
        result = await structured_llm.ainvoke(messages)
        if tracker is not None:
            tracker.llm_calls += 1
        if isinstance(result, schema_cls):
            return result
        if isinstance(result, dict):
            return schema_cls.model_validate(result)
    except Exception as exc:
        logger.warning(
            "Structured output fallback for %s: %s", schema_cls.__name__, exc
        )

    raw_text = await invoke_text(llm, messages, tracker=tracker)
    json_str = _extract_json_block(raw_text)
    data = json.loads(json_str)
    return schema_cls.model_validate(data)
