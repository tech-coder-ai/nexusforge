"""
Authentication service.

- Login with account lockout after N failed attempts
- Refresh-token rotation: each refresh invalidates the previous JTI
- Logout revokes all refresh tokens
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.exceptions import AccountLockedError, UnauthorizedError
from app.core.logging import get_logger
from app.core.security import (create_access_token, create_refresh_token,
                               decode_token, hash_password,
                               validate_password_policy, verify_password)
from app.models import User
from app.repositories import AuditRepository, RefreshTokenRepository, UserRepository
from app.schemas import TokenPair

log = get_logger("auth")


class AuthService:
    def __init__(self, db: AsyncSession):
        self.db = db
        self.users = UserRepository(db)
        self.refresh_tokens = RefreshTokenRepository(db)
        self.audit = AuditRepository(db)

    async def login(self, username: str, password: str, ip: str | None = None) -> TokenPair:
        user = await self.users.get_by_username(username)

        # Constant-time-ish behavior: verify against dummy hash when user missing
        if user is None:
            verify_password(password, "$2b$12$" + "x" * 53)
            raise UnauthorizedError("Invalid username or password")

        now = datetime.now(timezone.utc)
        locked_until = user.locked_until
        if locked_until and locked_until.tzinfo is None:
            locked_until = locked_until.replace(tzinfo=timezone.utc)
        if locked_until and locked_until > now:
            raise AccountLockedError(
                f"Account locked. Try again after {locked_until.strftime('%H:%M UTC')}"
            )

        if not user.is_active:
            raise UnauthorizedError("Account is disabled")

        if not verify_password(password, user.password_hash):
            user.failed_login_count += 1
            if user.failed_login_count >= settings.max_failed_logins:
                user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
                user.failed_login_count = 0
                log.warning("Account %s locked after repeated failures", username)
            await self.db.commit()
            raise UnauthorizedError("Invalid username or password")

        user.failed_login_count = 0
        user.locked_until = None
        user.last_login = now
        await self.db.commit()

        await self.audit.record("login", "auth", user_id=user.id, ip_address=ip)
        return await self._issue_tokens(user)

    async def refresh(self, refresh_token: str) -> TokenPair:
        payload = decode_token(refresh_token)
        if not payload or payload.get("type") != "refresh":
            raise UnauthorizedError("Invalid refresh token")

        jti = payload.get("jti", "")
        if not await self.refresh_tokens.is_valid(jti):
            raise UnauthorizedError("Refresh token expired or revoked")

        user = await self.users.get(payload["sub"])
        if user is None or not user.is_active:
            raise UnauthorizedError("User no longer active")

        # Rotation: burn the old token, issue a new pair
        await self.refresh_tokens.revoke(jti)
        return await self._issue_tokens(user)

    async def logout(self, user_id: str) -> None:
        await self.refresh_tokens.revoke_all_for_user(user_id)
        await self.audit.record("logout", "auth", user_id=user_id)

    async def change_password(self, user: User, current: str, new: str) -> None:
        if not verify_password(current, user.password_hash):
            raise UnauthorizedError("Current password is incorrect")
        validate_password_policy(new)
        user.password_hash = hash_password(new)
        await self.db.commit()
        # Invalidate all refresh tokens on password change
        await self.refresh_tokens.revoke_all_for_user(user.id)
        await self.audit.record("password_change", "auth", user_id=user.id)

    async def _issue_tokens(self, user: User) -> TokenPair:
        access = create_access_token(user.id, user.role)
        refresh, jti, expires_at = create_refresh_token(user.id)
        await self.refresh_tokens.create(jti=jti, user_id=user.id, expires_at=expires_at)
        return TokenPair(
            access_token=access,
            refresh_token=refresh,
            expires_in=settings.access_token_expire_minutes * 60,
        )
