"""Capability, template, and audit repositories."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, or_, select

from app.models import AuditLog, Capability, PromptTemplate
from app.repositories.base import BaseRepository


class CapabilityRepository(BaseRepository[Capability]):
    model = Capability

    async def list_all(self):
        stmt = select(Capability).order_by(Capability.name)
        return (await self.db.execute(stmt)).scalars().all()

    async def upsert(self, cap_id: str, **data) -> Capability:
        existing = await self.get(cap_id)
        if existing:
            return await self.update(existing, **data)
        return await self.create(id=cap_id, **data)


class TemplateRepository(BaseRepository[PromptTemplate]):
    model = PromptTemplate

    async def list_visible(self, user_id: str):
        stmt = select(PromptTemplate).where(
            or_(PromptTemplate.user_id == user_id, PromptTemplate.is_shared == True)  # noqa: E712
        ).order_by(PromptTemplate.updated_at.desc())
        return (await self.db.execute(stmt)).scalars().all()


class AuditRepository(BaseRepository[AuditLog]):
    model = AuditLog

    async def record(self, action: str, resource_type: str, *, user_id: str | None = None,
                     resource_id: str | None = None, details: dict | None = None,
                     ip_address: str | None = None) -> None:
        self.db.add(AuditLog(
            user_id=user_id, action=action, resource_type=resource_type,
            resource_id=resource_id, details=details or {}, ip_address=ip_address,
        ))
        await self.db.commit()

    async def list_page(self, skip: int = 0, limit: int = 50):
        stmt = select(AuditLog).order_by(AuditLog.created_at.desc()).offset(skip).limit(limit)
        items = (await self.db.execute(stmt)).scalars().all()
        total = await self.count()
        return items, total

    async def purge_older_than(self, days: int) -> None:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days)
        await self.db.execute(delete(AuditLog).where(AuditLog.created_at < cutoff))
        await self.db.commit()
