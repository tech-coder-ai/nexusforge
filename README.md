# NexusForge — Enterprise AI Agent Platform

A production-grade, self-hosted AI coding agent platform. Angular 17 frontend,
FastAPI backend, SQLite/PostgreSQL, pluggable LLM providers, and a
plug-and-play capability system.

## Quick start

```bash
# Docker (fastest)
docker compose up -d                     # → http://localhost:8000

# macOS / Linux
./start.sh                               # dev: :4200 UI + :8000 API
./start.sh prod                          # prod: everything on :8000

# Windows (PowerShell)
.\start.ps1
.\start.ps1 prod
```

Default login: `admin` / `changeme123` (dev) — production **requires** you to
set `SECRET_KEY` and `ADMIN_PASSWORD` in `.env` or the server refuses to boot.

**Full install instructions (Windows & macOS):** [`docs/05_SETUP_GUIDE.md`](docs/05_SETUP_GUIDE.md)

## Features

| Area | What you get |
|---|---|
| **Agent** | Streaming chat over WebSocket; ReAct tool loop; user approval gates for writes/shell/commits; stop button; bounded iterations |
| **Tools** | read/write/edit files (workspace-sandboxed), list dirs, shell (timeboxed + deny-list), git status/diff/log/commit, SSRF-guarded URL fetch |
| **Providers** | OpenAI, Anthropic, Ollama (local), Gemini, any OpenAI-compatible endpoint; connection testing; keys AES-encrypted at rest |
| **Pipeline** | 3-slot Aux / Main / Expert model routing |
| **Capabilities** | 10 built-ins + drop-in YAML manifests with hot reload — no restart, no code |
| **Security** | JWT with refresh rotation & revocation, account lockout, password policy, RBAC (admin/developer/viewer), API tokens for CI, rate limiting, security headers, audit log |
| **Enterprise ops** | health/readiness probes, structured JSON logs with request IDs, consistent error envelopes, Alembic migrations, Docker + Postgres profile, 12-factor config |
| **Productivity** | session export (Markdown/JSON), prompt templates, cost tracking with configurable pricing, analytics dashboard |

## Project layout

```
nexusforge/
├── backend/
│   ├── app/
│   │   ├── core/           config · security · logging · middleware · errors
│   │   ├── models/         SQLAlchemy ORM
│   │   ├── schemas/        Pydantic API contracts
│   │   ├── repositories/   data access layer
│   │   ├── services/       business logic · agent orchestrator · registry
│   │   ├── providers/      LLM strategy implementations + factory
│   │   ├── tools/          sandboxed agent tools
│   │   ├── api/v1/         versioned REST routers
│   │   └── websocket/      streaming chat endpoint
│   ├── alembic/            migrations
│   ├── tests/              pytest suite (12 tests)
│   ├── scripts/            seed.py · generate_secret.py
│   └── capabilities/       drop-in YAML capabilities
├── frontend/nexusforge-ui/ Angular 17 (standalone + signals)
├── docs/                   requirements · tech spec · testing · manual ·
│                           setup guide · architecture
├── docker-compose.yml
├── start.sh                macOS/Linux launcher
└── start.ps1               Windows launcher
```

## Documentation

| Doc | Path |
|---|---|
| Requirements (PRD) | `docs/01_requirements_document.md` |
| Technical specification | `docs/02_technical_specification.md` |
| Testing plan | `docs/03_testing_plan.md` |
| User manual | `docs/04_user_manual.md` |
| **Setup guide (Windows & macOS)** | `docs/05_SETUP_GUIDE.md` |
| **Architecture & design patterns** | `docs/06_ARCHITECTURE.md` |

## API in 30 seconds

```bash
# Login
curl -X POST localhost:8000/api/auth/login \
  -H "Content-Type: application/json" \
  -d '{"username":"admin","password":"changeme123"}'

# Or mint a long-lived API token in Settings → API Tokens, then:
curl localhost:8000/api/sessions -H "Authorization: Bearer nxf_..."
```

Interactive docs at `http://localhost:8000/docs` (disabled in production).

## Testing

```bash
cd backend
pip install -r requirements-dev.txt
pytest        # auth rotation · RBAC · path traversal · API tokens · CRUD · export
```

## Scope notes (honest limitations)

- **Pipeline slots**: the agent currently routes all turns to the **Main** model.
  Aux/Expert are stored and configurable but not yet used for routing — wire-up
  point is `AgentRun._resolve_provider()`.
- **Prompt-level capabilities**: `test-generator`, `doc-writer`, `code-reviewer`,
  `sql-agent`, `data-analyst`, `diagram-generator` are prompting skills that use
  the core file/shell tools; they don't ship their own executables (their
  manifests say so).
- **Migrations**: Alembic is scaffolded; generate the initial revision when you
  move to PostgreSQL (`alembic revision --autogenerate -m initial`).
- **Housekeeping jobs**: expired refresh-token and audit-log purges exist as
  repository methods (`purge_expired`, `purge_older_than`) but are not yet on a
  scheduler — call from cron or add APScheduler.
- **Multi-instance**: in-memory rate limiter and WebSocket state are single-node;
  see `docs/06_ARCHITECTURE.md` §8 for the Redis scaling path.
