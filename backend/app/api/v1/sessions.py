"""Session and message endpoints, including transcript export."""
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import client_ip, get_current_user, require
from app.core.exceptions import NotFoundError
from app.core.security import Permission
from app.database import get_db
from app.models import Session as SessionModel, User
from app.repositories import AuditRepository, MessageRepository, SessionRepository
from app.schemas import (MessageOut, Page, SessionCreate, SessionOut, SessionUpdate)
from app.services import export_service

router = APIRouter()


async def _owned_session(session_id: str, user: User, db: AsyncSession) -> SessionModel:
    session = await SessionRepository(db).get(session_id)
    if session is None or (session.user_id != user.id and user.role != "admin"):
        raise NotFoundError("Session not found")
    return session


@router.get("", response_model=Page[SessionOut])
async def list_sessions(q: str | None = None, status: str | None = None,
                        tag: str | None = None, skip: int = 0,
                        limit: int = Query(default=50, le=200),
                        user: User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_db)):
    items, total = await SessionRepository(db).search(
        user.id, q=q, status=status, tag=tag, skip=skip, limit=limit)
    return Page(items=items, total=total, skip=skip, limit=limit)


@router.post("", response_model=SessionOut, status_code=201)
async def create_session(body: SessionCreate, request: Request,
                         user: User = Depends(require(Permission.SESSION_CREATE)),
                         db: AsyncSession = Depends(get_db)):
    session = await SessionRepository(db).create(
        user_id=user.id, title=body.title, working_directory=body.working_directory,
        tags=body.tags, system_prompt=body.system_prompt,
    )
    await AuditRepository(db).record("create", "session", user_id=user.id,
                                     resource_id=session.id, ip_address=client_ip(request))
    return session


@router.get("/{session_id}", response_model=SessionOut)
async def get_session(session_id: str, user: User = Depends(get_current_user),
                      db: AsyncSession = Depends(get_db)):
    return await _owned_session(session_id, user, db)


@router.put("/{session_id}", response_model=SessionOut)
async def update_session(session_id: str, body: SessionUpdate,
                         user: User = Depends(get_current_user),
                         db: AsyncSession = Depends(get_db)):
    session = await _owned_session(session_id, user, db)
    return await SessionRepository(db).update(session, **body.model_dump(exclude_unset=True))


@router.delete("/{session_id}", status_code=204)
async def delete_session(session_id: str, request: Request,
                         user: User = Depends(require(Permission.SESSION_DELETE)),
                         db: AsyncSession = Depends(get_db)):
    session = await _owned_session(session_id, user, db)
    await SessionRepository(db).delete(session)
    await AuditRepository(db).record("delete", "session", user_id=user.id,
                                     resource_id=session_id, ip_address=client_ip(request))


@router.get("/{session_id}/messages", response_model=Page[MessageOut])
async def list_messages(session_id: str, skip: int = 0,
                        limit: int = Query(default=200, le=500),
                        user: User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_db)):
    await _owned_session(session_id, user, db)
    items, total = await MessageRepository(db).list_for_session(session_id, skip, limit)
    return Page(items=items, total=total, skip=skip, limit=limit)


@router.get("/{session_id}/export")
async def export_session(session_id: str, format: str = Query(default="markdown", pattern="^(markdown|json)$"),
                         user: User = Depends(get_current_user),
                         db: AsyncSession = Depends(get_db)):
    session = await _owned_session(session_id, user, db)
    messages, _ = await MessageRepository(db).list_for_session(session_id, 0, 1000)
    if format == "json":
        content = export_service.export_json(session, messages)
        media, ext = "application/json", "json"
    else:
        content = export_service.export_markdown(session, messages)
        media, ext = "text/markdown", "md"
    safe_title = "".join(c if c.isalnum() or c in "-_ " else "" for c in session.title)[:40]
    return PlainTextResponse(content, media_type=media, headers={
        "Content-Disposition": f'attachment; filename="{safe_title or "session"}.{ext}"'
    })
