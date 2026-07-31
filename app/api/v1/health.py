"""Liveness and readiness probes (Docker HEALTHCHECK / ALB target group)."""

from typing import Any

from fastapi import APIRouter

from app.api.deps import LimiterDep, RegistryDep

router = APIRouter()


@router.get("/health/live", summary="Liveness probe")
async def live() -> dict[str, str]:
    """Process is up."""
    return {"status": "alive"}


@router.get("/health/ready", summary="Readiness probe")
async def ready(limiter: LimiterDep, registry: RegistryDep) -> dict[str, Any]:
    """Service can accept work; reports capacity and loaded templates."""
    return {
        "status": "ready",
        "active_renders": limiter.active,
        "max_concurrent": limiter.max_concurrent,
        "templates": registry.names(),
    }
