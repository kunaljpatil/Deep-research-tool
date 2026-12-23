from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from backend.app.api.routes import evaluation, health, reports, research, sources
from backend.app.core.config import get_settings
from backend.app.core.exceptions import register_exception_handlers
from backend.app.core.logging import configure_logging
from backend.app.database.connection import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    configure_logging()
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "Production-style multi-agent Deep Research API with planning, multi-source "
            "retrieval, source verification, structured evidence extraction, citation "
            "validation, Writer-Critic revision loop, and SSE streaming."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)

    app.include_router(health.router, prefix="/api")
    app.include_router(research.router, prefix="/api")
    app.include_router(reports.router, prefix="/api")
    app.include_router(sources.router, prefix="/api")
    app.include_router(evaluation.router, prefix="/api")

    root_dir = Path(__file__).resolve().parents[2]

    @app.get("/", include_in_schema=False)
    async def serve_index() -> FileResponse:
        return FileResponse(root_dir / "index.html")

    @app.get("/styles.css", include_in_schema=False)
    async def serve_styles() -> FileResponse:
        return FileResponse(root_dir / "styles.css", media_type="text/css")

    @app.get("/app.js", include_in_schema=False)
    async def serve_script() -> FileResponse:
        return FileResponse(root_dir / "app.js", media_type="application/javascript")

    return app


app = create_app()
