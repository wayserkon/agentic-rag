"""FastAPI application factory.

Assembles all routes, middleware, and static file serving.
"""

import logging
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .routes import config_routes, files_routes, images_routes

logger = logging.getLogger(__name__)

WEB_DIST = Path(__file__).resolve().parent.parent.parent / "web" / "dist"


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title="file-conv",
        version="0.1.0",
        description="Document to Markdown conversion service",
    )

    # CORS for development (Vite dev server on :5173)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # API routes
    app.include_router(config_routes.router)
    app.include_router(files_routes.router)
    app.include_router(images_routes.router)

    # Serve React frontend in production
    if WEB_DIST.exists():
        app.mount(
            "/",
            StaticFiles(directory=str(WEB_DIST), html=True),
            name="frontend",
        )
        logger.info("Serving frontend from %s", WEB_DIST)
    else:
        logger.info("No frontend build found at %s (run: cd web && npm run build)", WEB_DIST)

    return app
