from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment variables and .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Deep Research Agent API"
    app_version: str = "2.0.0"
    environment: str = "development"
    debug: bool = False
    log_level: str = "INFO"

    # External API credentials
    gemini_api_key: str = Field(default="", repr=False)
    tavily_api_key: str = Field(default="", repr=False)

    # Model configuration
    gemini_model: str = "gemini-3.5-flash-lite"
    llm_temperature: float = 0.1
    llm_timeout_seconds: int = 60

    # Database configuration (PostgreSQL in production, SQLite fallback locally)
    database_url: str = "sqlite:///./deep_research.db"

    # CORS
    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://localhost:5000",
            "http://localhost:5173",
            "http://127.0.0.1:3000",
            "http://127.0.0.1:5000",
            "http://127.0.0.1:5173",
        ]
    )

    # Research pipeline limits
    max_search_queries: int = 5
    max_results_per_query: int = 5
    max_candidate_urls: int = 20
    max_scraped_sources: int = 8
    scrape_timeout_seconds: int = 10
    scrape_concurrency: int = 4
    max_chars_per_source: int = 6000
    max_search_rounds: int = 2
    max_revision_rounds: int = 2
    critic_accept_threshold: float = 8.0


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
