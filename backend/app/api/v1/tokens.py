"""API token management (programmatic access) — new feature."""
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require
from app.core.exceptions import NotFoundError
from app.core.security import Permission, generate_api_token
from app.database import get_db
from app.models import User
from app.repositories import ApiTokenRepository, AuditRepository
from app.schemas import ApiTokenCreate, ApiTokenCreated, ApiTokenOut

router = APIRouter()


@router.get("", response_model=list[ApiTokenOut])
async def list_tokens(user: User = Depends(require(Permission.TOKEN_MANAGE)),
                      db: AsyncSession = Depends(get_db)):
    return await ApiTokenRepository(db).list_for_user(user.id)


@router.post("", response_model=ApiTokenCreated, status_code=201)
async def create_token(body: ApiTokenCreate,
                       user: User = Depends(require(Permission.TOKEN_MANAGE)),
                       db: AsyncSession = Depends(get_db)):
    raw, prefix, token_hash = generate_api_token()
    expires_at = None
    if body.expires_in_days:
        expires_at = datetime.now(timezone.utc) + timedelta(days=body.expires_in_days)
    record = await ApiTokenRepository(db).create(
        user_id=user.id, name=body.name, token_prefix=prefix,
        token_hash=token_hash, expires_at=expires_at,
    )
    await AuditRepository(db).record("create", "api_token", user_id=user.id, resource_id=record.id)
    return ApiTokenCreated(
        id=record.id, name=record.name, token_prefix=record.token_prefix,
        last_used_at=None, expires_at=record.expires_at,
        created_at=record.created_at, token=raw,
    )


@router.delete("/{token_id}", status_code=204)
async def revoke_token(token_id: str,
                       user: User = Depends(require(Permission.TOKEN_MANAGE)),
                       db: AsyncSession = Depends(get_db)):
    repo = ApiTokenRepository(db)
    record = await repo.get(token_id)
    if record is None or record.user_id != user.id:
        raise NotFoundError("Token not found")
    await repo.delete(record)
    await AuditRepository(db).record("delete", "api_token", user_id=user.id, resource_id=token_id)
