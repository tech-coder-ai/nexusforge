"""Pydantic v2 request/response schemas — the API contract layer."""
from __future__ import annotations

from datetime import datetime
from typing import Any, Generic, Literal, Optional, TypeVar

from pydantic import BaseModel, ConfigDict, EmailStr, Field

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True, protected_namespaces=())


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    skip: int = 0
    limit: int = 50


# ── Auth ───────────────────────────────────────────────────────────

class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=1, max_length=256)


class TokenPair(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class RefreshRequest(BaseModel):
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class UserOut(ORMModel):
    id: str
    username: str
    email: str
    role: str
    is_active: bool
    created_at: datetime
    last_login: Optional[datetime] = None


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64, pattern=r"^[a-zA-Z0-9_.-]+$")
    email: EmailStr
    password: str
    role: Literal["admin", "developer", "viewer"] = "developer"


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    role: Optional[Literal["admin", "developer", "viewer"]] = None
    is_active: Optional[bool] = None


# ── API tokens ─────────────────────────────────────────────────────

class ApiTokenCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    expires_in_days: Optional[int] = Field(default=None, ge=1, le=365)


class ApiTokenOut(ORMModel):
    id: str
    name: str
    token_prefix: str
    last_used_at: Optional[datetime] = None
    expires_at: Optional[datetime] = None
    created_at: datetime


class ApiTokenCreated(ApiTokenOut):
    token: str  # plaintext — returned exactly once


# ── Sessions ───────────────────────────────────────────────────────

class SessionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    working_directory: Optional[str] = Field(default=None, max_length=1024)
    tags: list[str] = Field(default_factory=list, max_length=10)
    system_prompt: Optional[str] = None


class SessionUpdate(BaseModel):
    title: Optional[str] = Field(default=None, min_length=1, max_length=255)
    status: Optional[Literal["active", "archived"]] = None
    tags: Optional[list[str]] = None
    system_prompt: Optional[str] = None


class SessionOut(ORMModel):
    id: str
    title: str
    status: str
    working_directory: Optional[str] = None
    tags: list = []
    message_count: int = 0
    total_tokens_in: int = 0
    total_tokens_out: int = 0
    total_cost_usd: float = 0.0
    created_at: datetime
    updated_at: datetime


class MessageOut(ORMModel):
    id: str
    role: str
    content: str
    tool_calls: list = []
    tokens_in: int = 0
    tokens_out: int = 0
    model_used: Optional[str] = None
    created_at: datetime


# ── Providers ──────────────────────────────────────────────────────

class ProviderCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    provider_type: Literal["openai", "anthropic", "gemini", "ollama", "openai_compatible"]
    base_url: Optional[str] = Field(default=None, max_length=512)
    api_key: Optional[str] = Field(default=None, max_length=512)
    models: list[str] = Field(default_factory=list)


class ProviderUpdate(BaseModel):
    name: Optional[str] = None
    base_url: Optional[str] = None
    api_key: Optional[str] = None
    models: Optional[list[str]] = None
    is_active: Optional[bool] = None


class ProviderOut(ORMModel):
    id: str
    name: str
    provider_type: str
    base_url: Optional[str] = None
    models: list = []
    is_active: bool
    created_at: datetime
    has_api_key: bool = False


class ProviderTestRequest(BaseModel):
    provider_type: str
    base_url: Optional[str] = None
    api_key: Optional[str] = None


class ProviderTestResult(BaseModel):
    success: bool
    message: str
    latency_ms: Optional[float] = None


class PipelineUpdate(BaseModel):
    aux_provider_id: Optional[str] = None
    aux_model: Optional[str] = None
    main_provider_id: Optional[str] = None
    main_model: Optional[str] = None
    expert_provider_id: Optional[str] = None
    expert_model: Optional[str] = None


class PipelineOut(ORMModel):
    id: str
    name: str
    aux_provider_id: Optional[str] = None
    aux_model: Optional[str] = None
    main_provider_id: Optional[str] = None
    main_model: Optional[str] = None
    expert_provider_id: Optional[str] = None
    expert_model: Optional[str] = None
    is_default: bool


# ── Capabilities ───────────────────────────────────────────────────

class CapabilityOut(ORMModel):
    id: str
    name: str
    version: str
    author: str
    description: str
    category: str
    icon: Optional[str] = None
    tools: list = []
    is_active: bool
    is_builtin: bool


class CapabilityUpdate(BaseModel):
    is_active: Optional[bool] = None
    config: Optional[dict] = None


# ── Prompt templates ───────────────────────────────────────────────

class TemplateCreate(BaseModel):
    name: str = Field(min_length=1, max_length=128)
    description: str = Field(default="", max_length=512)
    content: str = Field(min_length=1)
    variables: list[str] = Field(default_factory=list)
    is_shared: bool = False


class TemplateUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    content: Optional[str] = None
    variables: Optional[list[str]] = None
    is_shared: Optional[bool] = None


class TemplateOut(ORMModel):
    id: str
    name: str
    description: str
    content: str
    variables: list = []
    is_shared: bool
    created_at: datetime
    updated_at: datetime


# ── Analytics ──────────────────────────────────────────────────────

class OverviewStats(BaseModel):
    total_sessions: int
    active_sessions: int
    total_messages: int
    total_tokens: int
    total_cost_usd: float
    sessions_today: int
    messages_today: int


class ActivityPoint(BaseModel):
    date: str
    sessions: int
    messages: int
    tokens: int


class AuditEntryOut(ORMModel):
    id: str
    user_id: Optional[str] = None
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    details: dict = {}
    ip_address: Optional[str] = None
    created_at: datetime


# ── Health ─────────────────────────────────────────────────────────

class HealthOut(BaseModel):
    status: str
    version: str
    environment: str


class ReadinessOut(BaseModel):
    status: str
    checks: dict[str, Any]
