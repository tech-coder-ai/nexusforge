# NexusForge — Technical Specification
### Version 1.0 | June 2026

---

## 1. System Architecture Overview

NexusForge follows a **three-tier architecture**:

```
┌─────────────────────────────────────────────────────────────┐
│                    Angular 17 Frontend                       │
│   (SPA, served from FastAPI /static or standalone Nginx)    │
└───────────────────────────┬─────────────────────────────────┘
                            │  REST + WebSocket (JWT auth)
┌───────────────────────────▼─────────────────────────────────┐
│                    FastAPI Backend                           │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────────────┐  │
│  │ Session  │ │ Provider │ │Capability│ │   Agent       │  │
│  │ Service  │ │ Registry │ │ Registry │ │  Orchestrator │  │
│  └──────────┘ └──────────┘ └──────────┘ └───────────────┘  │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────────────┐  │
│  │ Auth     │ │ Audit    │ │ Analytics│ │   File        │  │
│  │ Service  │ │ Service  │ │ Service  │ │   Service     │  │
│  └──────────┘ └──────────┘ └──────────┘ └───────────────┘  │
└───────────────────────────┬─────────────────────────────────┘
                            │  SQLAlchemy ORM
┌───────────────────────────▼─────────────────────────────────┐
│         SQLite (dev) / PostgreSQL (production)               │
└─────────────────────────────────────────────────────────────┘
```

---

## 2. Backend: FastAPI Service

### 2.1 Technology Stack

| Component | Technology | Version |
|---|---|---|
| Framework | FastAPI | 0.111+ |
| ASGI Server | Uvicorn | 0.29+ |
| ORM | SQLAlchemy | 2.0+ |
| Migrations | Alembic | 1.13+ |
| Auth | python-jose + passlib | Latest |
| WebSocket | FastAPI native WebSocket | - |
| LLM SDK | openai, anthropic, google-generativeai | Latest |
| HTTP Client | httpx | 0.27+ |
| Config | pydantic-settings | 2.x |
| Encryption | cryptography (Fernet) | Latest |
| File System | aiofiles | Latest |
| Database: Dev | aiosqlite | Latest |
| Database: Prod | asyncpg | Latest |

### 2.2 Directory Structure

```
backend/
├── app/
│   ├── main.py                    # FastAPI app entry point
│   ├── config.py                  # Settings (pydantic-settings)
│   ├── database.py                # DB engine + session factory
│   ├── auth/
│   │   ├── router.py              # /api/auth/...
│   │   ├── service.py             # JWT, bcrypt
│   │   └── dependencies.py        # get_current_user
│   ├── models/                    # SQLAlchemy models
│   │   ├── user.py
│   │   ├── session.py
│   │   ├── message.py
│   │   ├── workspace.py
│   │   ├── provider.py
│   │   ├── audit_log.py
│   │   └── capability.py
│   ├── schemas/                   # Pydantic schemas (request/response)
│   │   ├── auth.py
│   │   ├── session.py
│   │   ├── message.py
│   │   └── ...
│   ├── routers/
│   │   ├── sessions.py            # CRUD sessions
│   │   ├── messages.py            # Send/stream messages
│   │   ├── providers.py           # Provider CRUD
│   │   ├── capabilities.py        # Capability registry
│   │   ├── workspaces.py          # Team workspaces
│   │   ├── files.py               # File system ops
│   │   ├── analytics.py           # Usage analytics
│   │   └── admin.py               # Admin endpoints
│   ├── services/
│   │   ├── agent_orchestrator.py  # Core agent loop
│   │   ├── llm_router.py          # Provider selection + failover
│   │   ├── tool_executor.py       # Tool call dispatcher
│   │   ├── capability_registry.py # YAML manifest loader
│   │   ├── file_service.py        # Safe file operations
│   │   ├── audit_service.py       # Audit log writer
│   │   └── encryption.py          # Secret encryption
│   ├── capabilities/              # Built-in capability manifests + implementations
│   │   ├── code_agent/
│   │   │   ├── capability.yaml
│   │   │   └── tools.py
│   │   ├── web_research/
│   │   │   ├── capability.yaml
│   │   │   └── tools.py
│   │   └── ...
│   └── websocket/
│       ├── manager.py             # Connection manager
│       └── handlers.py            # WS message handlers
├── alembic/                       # DB migrations
├── tests/
│   ├── unit/
│   ├── integration/
│   └── conftest.py
├── requirements.txt
├── .env.example
└── Dockerfile
```

### 2.3 API Specification

#### Authentication

```
POST   /api/auth/login              # username + password → JWT pair
POST   /api/auth/refresh            # refresh_token → new access_token
POST   /api/auth/logout             # invalidate refresh token
POST   /api/auth/register           # (admin-only) create user
GET    /api/auth/me                 # current user profile
PUT    /api/auth/me/password        # change password
POST   /api/auth/tokens             # create API token
DELETE /api/auth/tokens/{id}        # revoke API token
```

#### Sessions

```
GET    /api/sessions                # list sessions (paginated, filterable)
POST   /api/sessions                # create session
GET    /api/sessions/{id}           # get session detail
PUT    /api/sessions/{id}           # update (rename, archive, tags)
DELETE /api/sessions/{id}           # delete session + messages
POST   /api/sessions/{id}/clone     # fork session
GET    /api/sessions/{id}/messages  # get message history
POST   /api/sessions/{id}/messages  # send message (triggers agent)
WS     /ws/sessions/{id}            # streaming agent responses
GET    /api/sessions/{id}/export    # export session as markdown/JSON
```

#### Providers

```
GET    /api/providers               # list configured providers
POST   /api/providers               # add provider (API key encrypted)
GET    /api/providers/{id}          # get provider config (key redacted)
PUT    /api/providers/{id}          # update provider
DELETE /api/providers/{id}          # remove provider
POST   /api/providers/{id}/test     # test connectivity + list models
GET    /api/providers/{id}/models   # list available models
GET    /api/providers/pipeline      # get current Aux/Main/Expert config
PUT    /api/providers/pipeline      # update pipeline configuration
```

#### Capabilities

```
GET    /api/capabilities            # list all capabilities (enabled/disabled)
GET    /api/capabilities/{id}       # capability detail + config schema
PUT    /api/capabilities/{id}       # update capability config (enable/disable)
POST   /api/capabilities/reload     # hot-reload capability manifests
GET    /api/tools                   # all registered tools (from enabled caps)
```

#### Files

```
GET    /api/files/tree              # directory tree (scoped to workspace root)
GET    /api/files/content           # file content (base64 for binary)
POST   /api/files/write             # write file content
DELETE /api/files                   # delete file
POST   /api/files/diff              # generate diff between two versions
```

#### Analytics

```
GET    /api/analytics/usage         # token usage time series
GET    /api/analytics/sessions      # session activity stats
GET    /api/analytics/costs         # estimated cost breakdown
GET    /api/analytics/tools         # tool execution frequency
```

#### WebSocket Protocol

Messages follow a typed JSON protocol:

```jsonc
// Client → Server: Send user message
{
  "type": "user_message",
  "content": "Refactor this function to use async/await",
  "model_override": null
}

// Server → Client: Streaming text chunk
{ "type": "text_delta", "content": "I'll refactor..." }

// Server → Client: Tool call started
{ "type": "tool_call_start", "tool_id": "read_file", "input": {"path": "src/app.py"} }

// Server → Client: Tool result
{ "type": "tool_call_result", "tool_id": "read_file", "output": "...", "duration_ms": 42 }

// Server → Client: Tool requires approval
{ "type": "tool_approval_required", "tool_id": "shell_exec", "input": {"command": "rm -rf dist/"} }

// Client → Server: Tool approval
{ "type": "tool_approval", "approved": true }

// Server → Client: Message complete
{ "type": "message_complete", "tokens_used": { "input": 1200, "output": 340 } }

// Server → Client: Error
{ "type": "error", "code": "PROVIDER_ERROR", "message": "OpenAI API rate limit" }
```

### 2.4 Agent Orchestrator Loop

```python
async def run_agent_loop(session_id, user_message, ws_connection):
    # 1. Load session context (messages, tools, system prompt)
    # 2. Append user message
    # 3. Select model (Main model unless overridden)
    # 4. Stream LLM response
    #    - On text delta → send text_delta WS event
    #    - On tool_use block → dispatch tool
    # 5. Tool dispatch:
    #    a. Check if tool requires approval → send approval_required, wait
    #    b. Execute tool via ToolExecutor
    #    c. Append tool result to context
    #    d. Continue LLM loop with tool result
    # 6. On complete → save message, update token usage
    # 7. Log to audit trail
```

### 2.5 Database Schema

#### Users
```sql
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    username VARCHAR(64) UNIQUE NOT NULL,
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(32) NOT NULL DEFAULT 'developer',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW(),
    last_login TIMESTAMPTZ
);
```

#### Sessions
```sql
CREATE TABLE sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    workspace_id UUID REFERENCES workspaces(id),
    title VARCHAR(255) NOT NULL,
    status VARCHAR(32) DEFAULT 'active',
    working_directory TEXT,
    system_prompt TEXT,
    main_model VARCHAR(128),
    aux_model VARCHAR(128),
    expert_model VARCHAR(128),
    tags JSONB DEFAULT '[]',
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
```

#### Messages
```sql
CREATE TABLE messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID REFERENCES sessions(id) ON DELETE CASCADE,
    role VARCHAR(32) NOT NULL,  -- user | assistant | tool
    content TEXT,
    content_blocks JSONB,       -- structured blocks (text, tool_use, tool_result)
    model_used VARCHAR(128),
    tokens_input INTEGER,
    tokens_output INTEGER,
    parent_message_id UUID,     -- for branching
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

#### Providers
```sql
CREATE TABLE providers (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID REFERENCES users(id),
    name VARCHAR(128) NOT NULL,
    provider_type VARCHAR(64) NOT NULL,  -- openai, anthropic, ollama, etc.
    base_url TEXT,
    api_key_encrypted TEXT,              -- Fernet encrypted
    models JSONB DEFAULT '[]',
    config JSONB DEFAULT '{}',
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
```

#### Audit Logs
```sql
CREATE TABLE audit_logs (
    id BIGSERIAL PRIMARY KEY,
    user_id UUID REFERENCES users(id),
    session_id UUID,
    action VARCHAR(128) NOT NULL,
    resource_type VARCHAR(64),
    resource_id TEXT,
    details JSONB,
    ip_address INET,
    created_at TIMESTAMPTZ DEFAULT NOW()
);
CREATE INDEX idx_audit_logs_created_at ON audit_logs(created_at);
CREATE INDEX idx_audit_logs_user_id ON audit_logs(user_id);
```

#### Capabilities
```sql
CREATE TABLE capabilities (
    id VARCHAR(128) PRIMARY KEY,
    manifest JSONB NOT NULL,
    is_enabled BOOLEAN DEFAULT TRUE,
    config JSONB DEFAULT '{}',
    workspace_overrides JSONB DEFAULT '{}',
    discovered_at TIMESTAMPTZ DEFAULT NOW(),
    updated_at TIMESTAMPTZ DEFAULT NOW()
);
```

---

## 3. Frontend: Angular 17 Application

### 3.1 Technology Stack

| Component | Technology | Version |
|---|---|---|
| Framework | Angular | 17.x |
| Language | TypeScript | 5.x |
| UI Library | Angular Material | 17.x |
| Styling | SCSS + CSS Custom Properties | - |
| State | NgRx (Store + Effects + Signals) | 17.x |
| Markdown | ngx-markdown + highlight.js | Latest |
| Code Editor | Monaco Editor (angular-monaco-editor) | Latest |
| Charts | ECharts (ngx-echarts) | Latest |
| WebSocket | RxJS WebSocketSubject | - |
| HTTP | HttpClient + interceptors | - |
| Icons | Tabler Icons (SVG sprite) | Latest |
| Terminal | xterm.js | Latest |
| Diff Viewer | diff2html | Latest |

### 3.2 Module Structure

```
src/
├── app/
│   ├── core/
│   │   ├── auth/               # AuthService, AuthGuard, JwtInterceptor
│   │   ├── api/                # ApiService, WebSocketService
│   │   └── store/              # Root NgRx store
│   ├── shared/
│   │   ├── components/         # Shared UI components
│   │   │   ├── code-block/
│   │   │   ├── diff-viewer/
│   │   │   ├── file-tree/
│   │   │   ├── token-usage/
│   │   │   └── ...
│   │   └── pipes/
│   ├── features/
│   │   ├── auth/               # Login, profile pages
│   │   ├── sessions/           # Session list + chat interface
│   │   │   ├── session-list/
│   │   │   ├── chat-view/
│   │   │   │   ├── message-bubble/
│   │   │   │   ├── tool-timeline/
│   │   │   │   ├── chat-input/
│   │   │   │   └── context-panel/
│   │   │   └── session-store/  # NgRx feature store
│   │   ├── workspaces/
│   │   ├── settings/
│   │   │   ├── providers/
│   │   │   ├── models/
│   │   │   ├── capabilities/
│   │   │   └── account/
│   │   ├── analytics/
│   │   │   ├── dashboard/
│   │   │   ├── usage-chart/
│   │   │   └── audit-log/
│   │   └── admin/
│   │       ├── user-management/
│   │       └── system-health/
│   ├── layout/
│   │   ├── sidebar/
│   │   ├── header/
│   │   └── main-layout/
│   ├── app.routes.ts
│   └── app.config.ts
├── styles/
│   ├── _variables.scss
│   ├── _theme.scss             # Dark/light mode tokens
│   ├── _typography.scss
│   └── global.scss
└── environments/
    ├── environment.ts
    └── environment.prod.ts
```

### 3.3 Key Component Architecture

#### Chat View Component
- Receives streaming WebSocket messages via RxJS Observable
- Renders messages with progressive disclosure (tool calls collapsible)
- Virtual scroll for long conversations (CDK VirtualScroll)
- Auto-scroll with "scroll to bottom" indicator
- Markdown rendering with code block copy + language badge

#### Tool Timeline Component
- Accordion list of tool calls in execution order
- Each item shows: icon, tool name, duration, status badge
- Expandable detail showing input params + output (truncated with "expand" button)
- Color coding: pending (gray), running (blue pulse), success (green), error (red)

#### Capability Settings Component
- Dynamically renders from capability manifest schema
- Input types: text, password (masked), boolean toggle, select, multi-select
- Validates required fields before save
- Reload button triggers hot-reload endpoint

### 3.4 Design System Tokens

```scss
// Color palette — enterprise tech aesthetic
:root {
  // Brand
  --nf-primary: #5B6CF6;          // Indigo primary
  --nf-primary-dark: #4451D3;
  --nf-accent: #22D3EE;           // Cyan accent
  
  // Surfaces
  --nf-bg-base: #0A0B0F;          // Near-black base (dark mode)
  --nf-bg-surface: #111318;       // Card surface
  --nf-bg-elevated: #1A1D26;      // Elevated surface
  --nf-bg-hover: #1F2335;
  
  // Text
  --nf-text-primary: #E8EAF0;
  --nf-text-secondary: #8B8FA8;
  --nf-text-muted: #555870;
  
  // Borders
  --nf-border: rgba(255,255,255,0.07);
  --nf-border-strong: rgba(255,255,255,0.12);
  
  // Semantic
  --nf-success: #10B981;
  --nf-warning: #F59E0B;
  --nf-error: #EF4444;
  --nf-info: #3B82F6;
  
  // Tool call colors
  --nf-tool-pending: #555870;
  --nf-tool-running: #5B6CF6;
  --nf-tool-success: #10B981;
  --nf-tool-error: #EF4444;
}
```

---

## 4. Security Architecture

### 4.1 Authentication Flow
1. Login → backend validates credentials → returns JWT (15min) + refresh token (7d)
2. Frontend stores access token in memory (not localStorage), refresh token in httpOnly cookie
3. `HttpInterceptor` adds `Authorization: Bearer <token>` to all API requests
4. On 401 → auto-refresh via refresh token → retry original request
5. WebSocket auth: token passed as query param `?token=...` on initial connect

### 4.2 Secret Management
- Provider API keys encrypted with Fernet (AES-128-CBC) before DB storage
- Encryption key stored in `SECRET_KEY` env var, never in DB
- API keys never returned to frontend after initial save (replaced with `***`)
- All secrets configurable via env vars (12-factor app)

### 4.3 File System Safety
- All file operations validated against configured `WORKSPACE_ROOT` env var
- Path traversal prevention: `os.path.realpath` check against allowed roots
- Shell commands: executed in isolated subprocess, timeout enforced
- High-risk patterns detected and flagged for approval (rm -rf, sudo, curl | bash, etc.)

---

## 5. Deployment

### 5.1 Environment Variables

```bash
# Database
DATABASE_URL=sqlite+aiosqlite:///./nexusforge.db
# Or: DATABASE_URL=postgresql+asyncpg://user:pass@host:5432/nexusforge

# Security
SECRET_KEY=<32-byte-random-string>     # JWT signing + Fernet encryption
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=15
REFRESH_TOKEN_EXPIRE_DAYS=7

# App
CORS_ORIGINS=http://localhost:4200,https://nexusforge.internal
WORKSPACE_ROOT=/home/user/projects     # Scoped filesystem root
CAPABILITIES_DIR=./app/capabilities    # Capability manifest directory
MAX_SHELL_TIMEOUT_SECONDS=60
REQUIRE_SHELL_APPROVAL=true

# Analytics
TRACK_TOKEN_USAGE=true
ESTIMATED_COST_PER_1K_TOKENS=0.002    # Approximate, per provider
```

### 5.2 Docker Compose (Production)

```yaml
version: '3.9'
services:
  backend:
    build: ./backend
    ports: ["8000:8000"]
    volumes:
      - ./capabilities:/app/capabilities
      - ./workspaces:/workspaces
    environment:
      DATABASE_URL: postgresql+asyncpg://nexus:pass@db/nexusforge
      SECRET_KEY: ${SECRET_KEY}
    depends_on: [db]
  
  frontend:
    build: ./frontend
    ports: ["80:80"]
    depends_on: [backend]
  
  db:
    image: postgres:16-alpine
    volumes: [pgdata:/var/lib/postgresql/data]
    environment:
      POSTGRES_DB: nexusforge
      POSTGRES_USER: nexus
      POSTGRES_PASSWORD: ${DB_PASSWORD}

volumes:
  pgdata:
```

---

## 6. Plugin Developer Guide

### 6.1 Creating a New Capability

1. Create directory: `capabilities/my_capability/`
2. Add `capability.yaml` following the manifest schema
3. Add `tools.py` implementing `async def execute_tool(tool_id, input_data, context) -> dict`
4. Tools are auto-registered on startup or hot-reload
5. Tool inputs/outputs follow JSON Schema defined in manifest

### 6.2 Tool Implementation Contract

```python
# capabilities/my_capability/tools.py

from app.services.tool_executor import ToolResult

async def execute_tool(tool_id: str, input_data: dict, context: dict) -> ToolResult:
    if tool_id == "my_tool":
        result = await do_something(input_data["param"])
        return ToolResult(
            success=True,
            output=result,
            metadata={"duration_ms": 100}
        )
    raise ValueError(f"Unknown tool: {tool_id}")
```

### 6.3 External Capability Registration (REST)

External services can register tools via:
```
POST /api/capabilities/external
{
  "id": "my-external-capability",
  "tools": [...],
  "endpoint": "http://my-service:8080/execute"
}
```

The backend will proxy tool calls to the registered endpoint.
