"""User, refresh-token, and API-token repositories."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import delete, select, update

from app.models import ApiToken, RefreshToken, User
from app.repositories.base import BaseRepository


class UserRepository(BaseRepository[User]):
    model = User

    async def get_by_username(self, username: str) -> User | None:
        stmt = select(User).where(User.username == username)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def get_by_email(self, email: str) -> User | None:
        stmt = select(User).where(User.email == email)
        return (await self.db.execute(stmt)).scalar_one_or_none()


class RefreshTokenRepository(BaseRepository[RefreshToken]):
    model = RefreshToken

    async def revoke(self, jti: str) -> None:
        await self.db.execute(
            update(RefreshToken).where(RefreshToken.jti == jti).values(revoked=True)
        )
        await self.db.commit()

    async def revoke_all_for_user(self, user_id: str) -> None:
        await self.db.execute(
            update(RefreshToken).where(RefreshToken.user_id == user_id).values(revoked=True)
        )
        await self.db.commit()

    async def is_valid(self, jti: str) -> bool:
        token = await self.get(jti)
        if token is None or token.revoked:
            return False
        expires = token.expires_at
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        return expires > datetime.now(timezone.utc)

    async def purge_expired(self) -> None:
        await self.db.execute(
            delete(RefreshToken).where(RefreshToken.expires_at < datetime.now(timezone.utc))
        )
        await self.db.commit()


class ApiTokenRepository(BaseRepository[ApiToken]):
    model = ApiToken

    async def get_by_hash(self, token_hash: str) -> ApiToken | None:
        stmt = select(ApiToken).where(ApiToken.token_hash == token_hash)
        return (await self.db.execute(stmt)).scalar_one_or_none()

    async def list_for_user(self, user_id: str):
        stmt = select(ApiToken).where(ApiToken.user_id == user_id).order_by(ApiToken.created_at.desc())
        return (await self.db.execute(stmt)).scalars().all()
