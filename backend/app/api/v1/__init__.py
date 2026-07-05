"""API v1 — versioned router aggregation."""
from fastapi import APIRouter

from app.api.v1 import (analytics, auth, capabilities, providers, sessions,
                        system, templates, tokens, users)

api_router = APIRouter()
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(users.router, prefix="/users", tags=["users"])
api_router.include_router(tokens.router, prefix="/tokens", tags=["api-tokens"])
api_router.include_router(sessions.router, prefix="/sessions", tags=["sessions"])
api_router.include_router(providers.router, prefix="/providers", tags=["providers"])
api_router.include_router(capabilities.router, prefix="/capabilities", tags=["capabilities"])
api_router.include_router(templates.router, prefix="/templates", tags=["templates"])
api_router.include_router(analytics.router, prefix="/analytics", tags=["analytics"])
api_router.include_router(system.router, tags=["system"])
