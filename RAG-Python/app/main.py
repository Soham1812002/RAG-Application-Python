"""FastAPI application factory and runtime entrypoint."""

import logging
import uuid
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint

from app.api.routes import health
from app.api.v1.router import router as api_v1_router
from app.core.config import settings
from app.core.errors import register_exception_handlers
from app.core.logging import RequestContextFilter, configure_logging
from app.db.session import engine

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncGenerator[None]:
    """Configure logging on startup and dispose the engine on shutdown."""

    configure_logging(settings.log_level)
    logger.info("Starting %s in %s mode", settings.app_name, settings.environment)
    try:
        yield
    finally:
        await engine.dispose()
        logger.info("Database engine disposed")


class RequestIDMiddleware(BaseHTTPMiddleware):
    """Propagate a caller-supplied request ID or generate one.

    Also injects request_id into the logging context filter so every log
    record emitted during this request automatically carries the trace ID.
    """

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.request_id = request_id

        # Inject into structured log context for this request
        RequestContextFilter.set(request_id=request_id)
        try:
            response = await call_next(request)
        finally:
            RequestContextFilter.clear()

        response.headers["X-Request-ID"] = request_id
        return response


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="Retrieval-augmented chat API built with FastAPI and SQLAlchemy.",
        lifespan=lifespan,
    )

    app.add_middleware(RequestIDMiddleware)
    if settings.cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials="*" not in settings.cors_origins,
            allow_methods=["*"],
            allow_headers=["*"],
            expose_headers=["X-Request-ID", "Location"],
        )

    register_exception_handlers(app)

    app.include_router(health.router)
    app.include_router(api_v1_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()
