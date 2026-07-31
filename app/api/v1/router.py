"""Aggregate router for API v1."""

from fastapi import APIRouter

from app.api.v1 import resume, status

api_v1_router = APIRouter(prefix="/api/v1")
api_v1_router.include_router(resume.router, tags=["resume"])
api_v1_router.include_router(status.router, tags=["resume"])
