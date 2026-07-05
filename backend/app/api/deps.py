"""
FastAPI dependencies — authentication + authorization.

Two auth mechanisms:
  1. JWT bearer (interactive web UI)
  2. API token 'nxf_...' bearer (programmatic access)
Permission checks via require() dependency factory.
"""
from __future__ import annotations

from datetime import datetime, timezone

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_token, has_permission, hash_api_token
from app.database import get_db
from app.models import User
from app.repositories import ApiTokenRepository, UserRepository

bearer = HTTPBearer(auto_error=False)


async def get_current_user(
    request: Request,
    creds: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    if creds is None:
        raise UnauthorizedError("Missing Authorization header")
    token = creds.credentials

    # Programmatic API token
    if token.startswith("nxf_"):
        repo = ApiTokenRepository(db)
        record = await repo.get_by_hash(hash_api_token(token))
        if record is None:
            raise UnauthorizedError("Invalid API token")
        if record.expires_at:
            exp = record.expires_at
            if exp.tzinfo is None:
                exp = exp.replace(tzinfo=timezone.utc)
            if exp < datetime.now(timezone.utc):
                raise UnauthorizedError("API token expired")
        record.last_used_at = datetime.now(timezone.utc)
        await db.commit()
        user = await UserRepository(db).get(record.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("Token owner inactive")
        return user

    # JWT
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        raise UnauthorizedError("Invalid or expired token")
    user = await UserRepository(db).get(payload["sub"])
    if user is None or not user.is_active:
        raise UnauthorizedError("User not found or inactive")
    return user


def require(permission: str):
    """Dependency factory: require(Permission.PROVIDER_MANAGE)"""
    async def checker(user: User = Depends(get_current_user)) -> User:
        if not has_permission(user.role, permission):
            raise ForbiddenError(f"Missing permission: {permission}")
        return user
    return checker


def client_ip(request: Request) -> str | None:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None
