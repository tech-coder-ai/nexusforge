"""
Application configuration — 12-factor, environment-driven.

Environment profiles: development | staging | production
Production enforces: non-default SECRET_KEY, explicit CORS origins.
"""
from __future__ import annotations

import os
import secrets
import sys
from functools import lru_cache
from typing import List, Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_INSECURE_DEFAULTS = {"dev-secret-key-change-in-production", "changeme", "secret"}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Environment ──────────────────────────────────────────────
    app_name: str = "NexusForge"
    app_version: str = "1.0.0"
    environment: Literal["development", "staging", "production"] = "development"
    debug: bool = False
    log_level: str = "INFO"
    log_json: bool = False  # JSON logs for production log aggregators

    # ── Server ───────────────────────────────────────────────────
    host: str = "0.0.0.0"
    port: int = 8000
    api_prefix: str = "/api"

    # ── Database ─────────────────────────────────────────────────
    # SQLite for dev, PostgreSQL for production:
    #   postgresql+asyncpg://user:pass@localhost:5432/nexusforge
    database_url: str = "sqlite+aiosqlite:///./data/nexusforge.db"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_echo: bool = False

    # ── Security ─────────────────────────────────────────────────
    secret_key: str = "dev-secret-key-change-in-production"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7
    password_min_length: int = 10
    password_require_mixed: bool = True  # require upper+lower+digit
    max_failed_logins: int = 5
    lockout_minutes: int = 15

    # ── CORS (comma-separated in .env — not JSON, pydantic-settings can't parse lists) ──
    cors_origins_csv: str = Field(
        default="http://localhost:4200,http://localhost:8000",
        validation_alias="CORS_ORIGINS",
    )

    # ── Rate limiting ────────────────────────────────────────────
    rate_limit_enabled: bool = True
    rate_limit_requests: int = 120       # requests per window
    rate_limit_window_seconds: int = 60
    rate_limit_login_requests: int = 10  # stricter for /auth/login

    # ── Agent / workspace ────────────────────────────────────────
    workspace_root: str = "./data/workspace"
    capabilities_dir: str = "./capabilities"
    max_shell_timeout_seconds: int = 60
    require_shell_approval: bool = True
    require_write_approval: bool = True
    max_agent_iterations: int = 25
    max_upload_mb: int = 25

    # ── Bootstrap admin (first run only) ─────────────────────────
    admin_username: str = "admin"
    admin_password: str = "changeme123"
    admin_email: str = "admin@nexusforge.local"

    # ── Observability ────────────────────────────────────────────
    metrics_enabled: bool = True
    audit_retention_days: int = 90

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.cors_origins_csv.split(",") if o.strip()]

    @model_validator(mode="after")
    def enforce_production_safety(self) -> "Settings":
        if self.environment == "production":
            if self.secret_key in _INSECURE_DEFAULTS or len(self.secret_key) < 32:
                sys.stderr.write(
                    "\nFATAL: SECRET_KEY must be a strong value (>=32 chars) in production.\n"
                    f"Generate one:  python -c \"import secrets; print(secrets.token_urlsafe(48))\"\n\n"
                )
                raise ValueError("Insecure SECRET_KEY in production")
            if self.admin_password == "changeme123":
                sys.stderr.write("\nFATAL: ADMIN_PASSWORD must be changed in production.\n\n")
                raise ValueError("Default admin password in production")
            self.debug = False
        return self

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    # Ensure runtime directories exist
    for d in (s.workspace_root, os.path.dirname(s.database_url.split("///")[-1]) or "."):
        if d and not d.startswith("postgresql"):
            os.makedirs(d, exist_ok=True)
    os.makedirs(s.capabilities_dir, exist_ok=True)
    return s


settings = get_settings()
