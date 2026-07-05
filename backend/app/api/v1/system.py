"""Health, readiness, and metrics endpoints — for load balancers & monitoring."""
import time

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.database import check_db, get_db
from app.schemas import HealthOut, ReadinessOut
from app.services.capability_registry import registry

router = APIRouter()
_started = time.time()


@router.get("/health", response_model=HealthOut)
async def health():
    """Liveness — is the process up? (no dependencies checked)"""
    return HealthOut(status="ok", version=settings.app_version,
                     environment=settings.environment)


@router.get("/ready", response_model=ReadinessOut)
async def ready():
    """Readiness — can we serve traffic? (checks DB)"""
    db_ok = await check_db()
    status = "ready" if db_ok else "degraded"
    return ReadinessOut(status=status, checks={
        "database": "ok" if db_ok else "fail",
        "capabilities_loaded": len(registry.all()),
        "uptime_seconds": round(time.time() - _started),
    })
