"""
Security primitives.

- Password hashing (bcrypt) + configurable password policy
- JWT access/refresh tokens with JTI for refresh rotation & revocation
- Fernet AES-128 encryption for provider API keys at rest
- RBAC permission matrix
"""
from __future__ import annotations

import base64
import hashlib
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from typing import Optional

from cryptography.fernet import Fernet, InvalidToken
from jose import JWTError, jwt
from passlib.context import CryptContext

from app.core.config import settings
from app.core.exceptions import ValidationFailedError

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


# ── Passwords ──────────────────────────────────────────────────────

def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain: str, hashed: str) -> bool:
    return pwd_context.verify(plain, hashed)


def validate_password_policy(password: str) -> None:
    """Raise ValidationFailedError if the password violates policy."""
    if len(password) < settings.password_min_length:
        raise ValidationFailedError(
            f"Password must be at least {settings.password_min_length} characters"
        )
    if settings.password_require_mixed:
        if not (re.search(r"[a-z]", password)
                and re.search(r"[A-Z]", password)
                and re.search(r"\d", password)):
            raise ValidationFailedError(
                "Password must contain uppercase, lowercase, and a digit"
            )


# ── JWT ────────────────────────────────────────────────────────────

def create_access_token(user_id: str, role: str) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": user_id,
        "role": role,
        "type": "access",
        "iat": now,
        "exp": now + timedelta(minutes=settings.access_token_expire_minutes),
        "jti": uuid.uuid4().hex,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def create_refresh_token(user_id: str) -> tuple[str, str, datetime]:
    """Returns (token, jti, expires_at). JTI is persisted for rotation/revocation."""
    now = datetime.now(timezone.utc)
    jti = uuid.uuid4().hex
    expires_at = now + timedelta(days=settings.refresh_token_expire_days)
    payload = {"sub": user_id, "type": "refresh", "iat": now, "exp": expires_at, "jti": jti}
    token = jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)
    return token, jti, expires_at


def decode_token(token: str) -> Optional[dict]:
    try:
        return jwt.decode(token, settings.secret_key, algorithms=[settings.jwt_algorithm])
    except JWTError:
        return None


# ── API tokens (programmatic access) ───────────────────────────────

def generate_api_token() -> tuple[str, str, str]:
    """Returns (plaintext_token, prefix, sha256_hash). Only the hash is stored."""
    raw = "nxf_" + secrets.token_urlsafe(32)
    prefix = raw[:12]
    token_hash = hashlib.sha256(raw.encode()).hexdigest()
    return raw, prefix, token_hash


def hash_api_token(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


# ── Encryption at rest (provider API keys) ─────────────────────────

def _fernet() -> Fernet:
    key = hashlib.sha256(settings.secret_key.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(key))


def encrypt_secret(plaintext: str) -> str:
    return _fernet().encrypt(plaintext.encode()).decode()


def decrypt_secret(ciphertext: str) -> str:
    try:
        return _fernet().decrypt(ciphertext.encode()).decode()
    except InvalidToken:
        raise ValidationFailedError("Stored secret cannot be decrypted (SECRET_KEY changed?)")


# ── RBAC ───────────────────────────────────────────────────────────

class Role:
    ADMIN = "admin"
    DEVELOPER = "developer"
    VIEWER = "viewer"


class Permission:
    SESSION_CREATE = "session:create"
    SESSION_READ = "session:read"
    SESSION_DELETE = "session:delete"
    PROVIDER_MANAGE = "provider:manage"
    CAPABILITY_MANAGE = "capability:manage"
    USER_MANAGE = "user:manage"
    ANALYTICS_READ = "analytics:read"
    AUDIT_READ = "audit:read"
    TOKEN_MANAGE = "token:manage"


ROLE_PERMISSIONS: dict[str, set[str]] = {
    Role.ADMIN: {
        Permission.SESSION_CREATE, Permission.SESSION_READ, Permission.SESSION_DELETE,
        Permission.PROVIDER_MANAGE, Permission.CAPABILITY_MANAGE,
        Permission.USER_MANAGE, Permission.ANALYTICS_READ, Permission.AUDIT_READ,
        Permission.TOKEN_MANAGE,
    },
    Role.DEVELOPER: {
        Permission.SESSION_CREATE, Permission.SESSION_READ, Permission.SESSION_DELETE,
        Permission.PROVIDER_MANAGE, Permission.ANALYTICS_READ, Permission.TOKEN_MANAGE,
    },
    Role.VIEWER: {
        Permission.SESSION_READ, Permission.ANALYTICS_READ,
    },
}


def has_permission(role: str, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, set())
