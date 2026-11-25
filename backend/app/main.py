from collections.abc import Callable

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from backend.app.api import auth, datasets, process_design, projects, scientific
from backend.app.core.config import Settings, get_settings
from backend.app.db.session import make_session_factory


def create_app(
    settings: Settings | None = None,
    session_factory: Callable[[], Session] | None = None,
) -> FastAPI:
    app_settings = settings or get_settings()
    app = FastAPI(title="CARBONWISE AI API", version="0.1.0")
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
    app.include_router(auth.router, prefix="/api/auth")
    app.include_router(projects.router, prefix="/api/projects")
    app.include_router(datasets.router, prefix="/api")
    app.include_router(scientific.router, prefix="/api")
    app.include_router(process_design.router, prefix="/api/process")

    @app.get("/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
