from fastapi import APIRouter

from backend.app.core.config import get_settings
from backend.app.database.connection import check_db_health

router = APIRouter(tags=["Health"])


@router.get("/health", summary="Service health check")
async def health_check() -> dict:
    settings = get_settings()
    db_ok = check_db_health()
    return {
        "status": "ok" if db_ok else "degraded",
        "version": settings.app_version,
        "database": "connected" if db_ok else "unavailable",
        "gemini_configured": bool(settings.gemini_api_key),
        "tavily_configured": bool(settings.tavily_api_key),
    }
