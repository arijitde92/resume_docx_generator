"""Application entry point and factory."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app import __version__
from app.api.errors import register_exception_handlers
from app.api.middleware import BodySizeLimitMiddleware, RequestContextMiddleware
from app.api.v1 import health
from app.api.v1.router import api_v1_router
from app.core.concurrency import ConcurrencyLimiter
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging, get_logger
from app.core.tracking import RequestTracker
from app.services.generation import ResumeGenerationService
from app.templates.engine import RenderEngine
from app.templates.registry import load_builtin_templates, registry
from app.validators.document import DocxValidator

logger = get_logger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build a fully wired application instance.

    Passing ``settings`` lets tests inject configuration without
    touching the environment.
    """
    app_settings = settings or get_settings()
    configure_logging(app_settings.log_level)
    load_builtin_templates()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = app_settings
        app.state.registry = registry
        app.state.tracker = RequestTracker(ttl_seconds=app_settings.request_ttl_seconds)
        app.state.limiter = ConcurrencyLimiter(app_settings.max_concurrent_requests)
        engine = RenderEngine(registry)
        validator = DocxValidator()
        app.state.service = ResumeGenerationService(
            engine=engine,
            validator=validator,
            tracker=app.state.tracker,
            limiter=app.state.limiter,
            settings=app_settings,
        )
        logger.info(
            "service_started",
            templates=registry.names(),
            max_concurrent=app_settings.max_concurrent_requests,
        )
        yield
        logger.info("service_stopped")

    app = FastAPI(
        title="Resume Generation Service",
        version=__version__,
        description="Renders structured resume JSON into professionally formatted DOCX documents.",
        lifespan=lifespan,
    )

    # Middleware runs in reverse registration order: context binding first,
    # then the body-size gate.
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=app_settings.max_request_size_bytes)
    app.add_middleware(RequestContextMiddleware)

    register_exception_handlers(app)
    app.include_router(api_v1_router)
    app.include_router(health.router, tags=["health"])
    return app


app = create_app()
