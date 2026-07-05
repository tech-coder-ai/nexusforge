# NexusForge — Architecture & Design Patterns

A reference for engineers extending the platform.

## 1. System overview

```
┌──────────────────────────────────────────────────────────────┐
│  Angular 17 SPA (standalone components, signals)             │
│  auth interceptor → silent refresh · toast service · guards  │
└──────────────┬───────────────────────────┬───────────────────┘
               │ REST /api/*               │ WebSocket /ws/*
┌──────────────▼───────────────────────────▼───────────────────┐
│  FastAPI                                                     │
│  ┌─ Middleware: RateLimit → SecurityHeaders → RequestContext │
│  ├─ api/v1 routers  (thin — validation & wiring only)        │
│  ├─ services        (business logic, agent orchestration)    │
│  ├─ repositories    (all data access)                        │
│  └─ models          (SQLAlchemy ORM)                         │
└──────────────┬───────────────────────────────────────────────┘
               │ async SQLAlchemy
┌──────────────▼──────────────┐   ┌───────────────────────────┐
│ SQLite (dev) / Postgres     │   │ LLM providers (Strategy)  │
│ WAL, FKs, pooled            │   │ OpenAI·Anthropic·Ollama·… │
└─────────────────────────────┘   └───────────────────────────┘
```

## 2. Backend layering

Strict one-way dependency flow — a layer may only import from layers below it:

```
api/v1  →  services  →  repositories  →  models  →  database
   ↘         ↘             ↘
    schemas   core (config, security, logging, exceptions)
```

| Layer | Responsibility | Never does |
|---|---|---|
| `api/v1` | HTTP wiring, auth deps, response models | business logic, SQL |
| `services` | business rules, orchestration, side effects | HTTP concerns |
| `repositories` | queries & persistence | business decisions |
| `models` | schema definition | logic |
| `core` | cross-cutting: config, security, logging, errors | domain knowledge |

**Why:** testability (services test without HTTP; repos test without business
rules) and safe refactors (swap SQLite→Postgres or add caching in one layer).

## 3. Design patterns in use

| Pattern | Where | Purpose |
|---|---|---|
| **App Factory** | `app/main.py:create_app()` | testable app construction, multiple configs |
| **Repository** | `app/repositories/*` | isolate persistence; generic `BaseRepository[M]` |
| **Strategy** | `app/providers/base.py` | each LLM provider implements one contract |
| **Factory** | `app/providers/factory.py` | `provider_type` string → implementation |
| **Registry (Singleton)** | `capability_registry`, `tool_registry` | plug-and-play discovery, hot-reload |
| **Dependency Injection** | FastAPI `Depends` throughout | per-request DB session, auth, RBAC |
| **Middleware chain** | `app/core/middleware.py` | rate limit → headers → request context |
| **Ports & adapters** | `RateLimitBackend` Protocol | in-memory now, Redis later, no call-site changes |
| **Command + async Future** | `ApprovalGate` in orchestrator | tool approval as awaitable user decision |

## 4. The agent loop (ReAct)

`services/agent_orchestrator.py` implements a bounded ReAct loop:

```
user msg → LLM stream ──► text deltas → client
                    └───► tool_use?
                             ├─ requires approval? → await ApprovalGate future
                             ├─ execute tool (sandboxed)
                             └─ append result → loop (≤ MAX_AGENT_ITERATIONS)
finally: persist message + usage + cost
```

Key invariants:
- **Every path persists** — even cancellation writes what was generated.
- **Approval is a future** — the WebSocket receive loop resolves it; the agent
  task simply `await`s. No polling, no shared mutable flags.
- **Iterations are bounded** — a confused model cannot loop forever.

## 5. Security model

| Control | Implementation |
|---|---|
| Password storage | bcrypt via passlib |
| Password policy | length + complexity, enforced in service layer |
| Brute force | account lockout (N failures → M-minute lock) + per-IP login rate limit |
| Sessions | 15-min JWT access + 7-day refresh with **rotation & revocation** (JTI table) |
| Programmatic access | `nxf_…` API tokens — SHA-256 hash stored, plaintext shown once |
| Secrets at rest | provider API keys encrypted with Fernet (AES-128-CBC + HMAC) |
| RBAC | role → permission matrix in `core/security.py`, enforced via `require()` dependency |
| Filesystem | every agent file op resolves inside the session workspace; traversal rejected |
| Shell | deny-list + timeout + approval gate |
| SSRF | `fetch_url` resolves DNS and refuses private/loopback ranges |
| HTTP | security headers middleware; HSTS in production |
| Errors | consistent envelope, no stack traces to clients, request-ID correlation |
| Config | production profile refuses default SECRET_KEY / admin password |

## 6. Observability

- **Structured logs** — console format in dev, JSON (`LOG_JSON=true`) for
  aggregators; every line carries the request ID.
- **Request tracing** — `X-Request-ID` accepted or generated, returned in
  responses and error envelopes.
- **Probes** — `/api/health` (liveness) and `/api/ready` (readiness incl. DB
  check) for load balancers and Kubernetes.
- **Audit trail** — mutations recorded with user, action, resource, IP;
  retention configurable.

## 7. Extension points

### Add an LLM provider
1. Create `app/providers/my_provider.py` implementing `BaseLLMProvider`
   (`stream_completion` yielding the event dicts, `list_models`).
2. Register it in `PROVIDER_TYPES` in `factory.py`.
3. Add the type to `ProviderCreate` Literal in schemas. Done.

### Add an agent tool
1. Subclass `BaseTool` in `app/tools/`, implement `get_schema()` (OpenAI
   function format) and `execute()`. Set `requires_approval = True` for
   anything with side effects.
2. Register in `load_builtin_tools()`.

### Add a capability (no code)
Drop a folder with `capability.yaml` into `CAPABILITIES_DIR`, hit
**Hot Reload** in Settings. See `backend/capabilities/README.md`.

### Swap the rate limiter for Redis
Implement the `RateLimitBackend` protocol (`is_allowed(key, limit, window)`),
assign it in `middleware.py`. Nothing else changes.

## 8. Scaling path

| Stage | Change |
|---|---|
| Single box, ≤20 users | ship as-is (SQLite + in-memory rate limit) |
| Team, ~100 users | Postgres (`DATABASE_URL`), Alembic migrations, Docker |
| Multi-instance | Redis rate-limit backend; sticky sessions or a WS gateway for sockets; shared Postgres |
| Heavy agent load | move agent runs to a task queue (arq/Celery) publishing events over Redis pub/sub to WS gateways |

## 9. Frontend architecture

- **Standalone components + signals** — no NgModules, fine-grained reactivity.
- **Lazy routes** — every feature is its own chunk.
- **Interceptor chain** — Bearer attach → 401 → single-flight silent refresh →
  retry original request → logout on refresh failure. Error envelopes surface
  as toasts (429/5xx/403), inline for form-level errors.
- **WebSocket protocol** — typed events (`text_delta`, `tool_call_start`,
  `tool_approval_required`, …) with auto-reconnect.
