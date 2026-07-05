"""Analytics — overview stats, activity time series, audit log."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require
from app.core.security import Permission
from app.database import get_db
from app.models import Message, Session, User
from app.repositories import AuditRepository
from app.schemas import (ActivityPoint, AuditEntryOut, OverviewStats, Page)

router = APIRouter()


@router.get("/overview", response_model=OverviewStats)
async def overview(user: User = Depends(require(Permission.ANALYTICS_READ)),
                   db: AsyncSession = Depends(get_db)):
    is_admin = user.role == "admin"
    session_filter = [] if is_admin else [Session.user_id == user.id]

    total_sessions = (await db.execute(
        select(func.count()).select_from(Session).where(*session_filter))).scalar_one()
    active_sessions = (await db.execute(
        select(func.count()).select_from(Session)
        .where(Session.status == "active", *session_filter))).scalar_one()

    msg_join = select(func.count()).select_from(Message)
    tok_join = select(
        func.coalesce(func.sum(Session.total_tokens_in + Session.total_tokens_out), 0),
        func.coalesce(func.sum(Session.total_cost_usd), 0.0),
    ).select_from(Session).where(*session_filter)
    if not is_admin:
        msg_join = msg_join.join(Session, Message.session_id == Session.id).where(Session.user_id == user.id)
    total_messages = (await db.execute(msg_join)).scalar_one()
    tokens_row = (await db.execute(tok_join)).one()

    today = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
    sessions_today = (await db.execute(
        select(func.count()).select_from(Session)
        .where(Session.created_at >= today, *session_filter))).scalar_one()
    msgs_today_stmt = select(func.count()).select_from(Message).where(Message.created_at >= today)
    if not is_admin:
        msgs_today_stmt = (msgs_today_stmt.join(Session, Message.session_id == Session.id)
                           .where(Session.user_id == user.id))
    messages_today = (await db.execute(msgs_today_stmt)).scalar_one()

    return OverviewStats(
        total_sessions=total_sessions, active_sessions=active_sessions,
        total_messages=total_messages, total_tokens=int(tokens_row[0]),
        total_cost_usd=round(float(tokens_row[1]), 4),
        sessions_today=sessions_today, messages_today=messages_today,
    )


@router.get("/activity", response_model=list[ActivityPoint])
async def activity(days: int = Query(default=7, ge=1, le=90),
                   user: User = Depends(require(Permission.ANALYTICS_READ)),
                   db: AsyncSession = Depends(get_db)):
    is_admin = user.role == "admin"
    since = datetime.now(timezone.utc) - timedelta(days=days)

    stmt = select(Message.created_at, Message.tokens_in, Message.tokens_out, Message.session_id)\
        .where(Message.created_at >= since)
    if not is_admin:
        stmt = stmt.join(Session, Message.session_id == Session.id).where(Session.user_id == user.id)
    rows = (await db.execute(stmt)).all()

    buckets: dict[str, dict] = {}
    for i in range(days):
        d = (datetime.now(timezone.utc) - timedelta(days=days - 1 - i)).strftime("%Y-%m-%d")
        buckets[d] = {"sessions": set(), "messages": 0, "tokens": 0}
    for created_at, t_in, t_out, session_id in rows:
        key = created_at.strftime("%Y-%m-%d")
        if key in buckets:
            buckets[key]["messages"] += 1
            buckets[key]["tokens"] += (t_in or 0) + (t_out or 0)
            buckets[key]["sessions"].add(session_id)

    return [ActivityPoint(date=d, sessions=len(v["sessions"]),
                          messages=v["messages"], tokens=v["tokens"])
            for d, v in buckets.items()]


@router.get("/audit", response_model=Page[AuditEntryOut])
async def audit_log(skip: int = 0, limit: int = Query(default=50, le=200),
                    user: User = Depends(require(Permission.AUDIT_READ)),
                    db: AsyncSession = Depends(get_db)):
    items, total = await AuditRepository(db).list_page(skip, limit)
    return Page(items=items, total=total, skip=skip, limit=limit)
