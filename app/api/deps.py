"""Dependency-injection providers.

Singletons (settings, tracker, limiter, engine, validator, service) are
constructed once in the application lifespan and stored on ``app.state``;
these providers read them back per request. No module-level mutable
globals.
"""

from typing import Annotated

from fastapi import Depends, Request

from app.core.concurrency import ConcurrencyLimiter
from app.core.config import Settings
from app.core.tracking import RequestTracker
from app.services.generation import ResumeGenerationService
from app.templates.registry import TemplateRegistry


def get_app_settings(request: Request) -> Settings:
    """The settings instance built at startup."""
    settings: Settings = request.app.state.settings
    return settings


def get_tracker(request: Request) -> RequestTracker:
    """The request tracker (idempotency + status)."""
    tracker: RequestTracker = request.app.state.tracker
    return tracker


def get_limiter(request: Request) -> ConcurrencyLimiter:
    """The concurrency limiter."""
    limiter: ConcurrencyLimiter = request.app.state.limiter
    return limiter


def get_registry(request: Request) -> TemplateRegistry:
    """The template registry."""
    registry: TemplateRegistry = request.app.state.registry
    return registry


def get_generation_service(request: Request) -> ResumeGenerationService:
    """The resume generation service."""
    service: ResumeGenerationService = request.app.state.service
    return service


SettingsDep = Annotated[Settings, Depends(get_app_settings)]
TrackerDep = Annotated[RequestTracker, Depends(get_tracker)]
LimiterDep = Annotated[ConcurrencyLimiter, Depends(get_limiter)]
RegistryDep = Annotated[TemplateRegistry, Depends(get_registry)]
ServiceDep = Annotated[ResumeGenerationService, Depends(get_generation_service)]
