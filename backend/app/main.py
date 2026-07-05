"""
NexusForge application factory.

Startup sequence:
  1. Configure structured logging
  2. Init DB (dev) — production uses Alembic
  3. Load capability registry + builtin tools
  4. Bootstrap admin user (first run only)
"""
from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, WebSocket
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1 import api_router
from app.core.config import settings
from app.core.exceptions import register_exception_handlers
from app.core.logging import configure_logging, get_logger
from app.core.middleware import (RateLimitMiddleware, RequestContextMiddleware,
                                 SecurityHeadersMiddleware)
from app.core.security import hash_password
from app.database import SessionLocal, init_db
from app.services.capability_registry import registry
from app.tools import load_builtin_tools
from app.websocket.handlers import websocket_session_endpoint

log = get_logger("main")


async def _bootstrap_admin() -> None:
    from app.repositories import UserRepository
    async with SessionLocal() as db:
        repo = UserRepository(db)
        if await repo.get_by_username(settings.admin_username) is None:
            await repo.create(
                username=settings.admin_username,
                email=settings.admin_email,
                password_hash=hash_password(settings.admin_password),
                role="admin",
            )
            log.info("Bootstrapped admin user '%s'", settings.admin_username)


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    log.info("Starting %s v%s [%s]", settings.app_name, settings.app_version, settings.environment)
    await init_db()
    registry.load()
    load_builtin_tools()
    await _bootstrap_admin()
    log.info("Ready — API at %s, docs at /docs", settings.api_prefix)
    yield
    log.info("Shutting down")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs" if not settings.is_production else None,
        redoc_url=None,
        lifespan=lifespan,
    )

    # Middleware (outermost first)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    register_exception_handlers(app)
    app.include_router(api_router, prefix=settings.api_prefix)

    @app.websocket("/ws/sessions/{session_id}")
    async def ws_endpoint(websocket: WebSocket, session_id: str, token: str = ""):
        await websocket_session_endpoint(websocket, session_id, token)

    # ── Serve Angular production build (if present) ──────────────
    static_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), "static")
    if os.path.isdir(static_dir):
        app.mount("/assets", StaticFiles(directory=static_dir), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def spa_fallback(full_path: str):
            candidate = os.path.join(static_dir, full_path)
            if full_path and os.path.isfile(candidate):
                return FileResponse(candidate)
            return FileResponse(os.path.join(static_dir, "index.html"))

    return app


app = create_app()
