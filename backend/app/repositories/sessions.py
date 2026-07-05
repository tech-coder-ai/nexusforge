"""Session and message repositories."""
from __future__ import annotations

from sqlalchemy import or_, select

from app.models import Message, Session
from app.repositories.base import BaseRepository


class SessionRepository(BaseRepository[Session]):
    model = Session

    async def search(self, user_id: str, q: str | None = None, status: str | None = None,
                     tag: str | None = None, skip: int = 0, limit: int = 50):
        filters = [Session.user_id == user_id]
        if status:
            filters.append(Session.status == status)
        if q:
            filters.append(or_(Session.title.ilike(f"%{q}%")))
        stmt = (select(Session).where(*filters)
                .order_by(Session.updated_at.desc()).offset(skip).limit(limit))
        items = (await self.db.execute(stmt)).scalars().all()
        if tag:
            items = [s for s in items if tag in (s.tags or [])]
        total = await self.count(*filters)
        return items, total


class MessageRepository(BaseRepository[Message]):
    model = Message

    async def list_for_session(self, session_id: str, skip: int = 0, limit: int = 200):
        stmt = (select(Message).where(Message.session_id == session_id)
                .order_by(Message.created_at.asc()).offset(skip).limit(limit))
        items = (await self.db.execute(stmt)).scalars().all()
        total = await self.count(Message.session_id == session_id)
        return items, total
