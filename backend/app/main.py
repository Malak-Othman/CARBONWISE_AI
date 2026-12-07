import logging
import uuid
from collections.abc import Callable
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.api import (
    auth,
    datasets,
    engineering,
    engineering_basis,
    engineering_reference,
    process_design,
    projects,
    reports,
    scientific,
    scientific_foundation,
    mp8,
    visualization,
    workflow,
    adsorption_science,
    engineering_models,
    material_selection,
    synthetic_dataset,
)
from backend.app.core.config import Settings, get_settings
from backend.app.db.session import make_session_factory
from backend.app.mof_simulator.router import (
    mof_simulator_lifespan,
    router as mof_simulator_router,
)


def create_app(
    settings: Settings | None = None,
    session_factory: Callable[[], Session] | None = None,
) -> FastAPI:
    app_settings = settings or get_settings()
    app = FastAPI(title="CARBONWISE API", version="0.1.0", lifespan=mof_simulator_lifespan)
    app.state.settings = app_settings
    app.state.session_factory = session_factory or make_session_factory(
        app_settings.database_url
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-CSRF-Token"],
    )

    @app.middleware("http")
    async def request_correlation(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        logging.getLogger("carbonwise.request").info(
            "method=%s path=%s status=%s request_id=%s",
            request.method,
            request.url.path,
            response.status_code,
            request_id,
        )
        return response

    app.include_router(auth.router, prefix="/api/auth")
    app.include_router(projects.router, prefix="/api/projects")
    app.include_router(datasets.router, prefix="/api")
    app.include_router(scientific.router, prefix="/api")
    app.include_router(scientific_foundation.router, prefix="/api")
    app.include_router(process_design.router, prefix="/api/process")
    app.include_router(engineering.router, prefix="/api")
    app.include_router(engineering_basis.router, prefix="/api")
    app.include_router(engineering_reference.router, prefix="/api")
    app.include_router(reports.router, prefix="/api")
    app.include_router(mp8.router, prefix="/api")
    app.include_router(visualization.router, prefix="/api")
    app.include_router(adsorption_science.router, prefix="/api")
    app.include_router(engineering_models.router, prefix="/api")
    app.include_router(material_selection.router, prefix="/api")
    app.include_router(workflow.router, prefix="/api")
    app.include_router(synthetic_dataset.router, prefix="/api")
    app.include_router(mof_simulator_router, prefix="/api")

    @app.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/ready", tags=["health"])
    def ready() -> dict[str, str]:
        session_factory = app.state.session_factory
        with session_factory() as session:
            session.execute(text("SELECT 1"))
        return {"status": "ready"}

    frontend_dist = Path(__file__).resolve().parents[3] / "frontend" / "dist"
    if frontend_dist.is_dir():
        app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")

    return app


app = create_app()
