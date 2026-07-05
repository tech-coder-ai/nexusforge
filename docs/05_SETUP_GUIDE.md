# NexusForge — Setup Guide (Windows & macOS)

This guide takes you from a clean machine to a running NexusForge instance.
Choose **Path A (Docker)** for the fastest start, or **Path B (native)** for development.

---

## Prerequisites

| Requirement | Version | Check with |
|---|---|---|
| Python | 3.11 or 3.12 | `python --version` / `python3 --version` |
| Node.js | 18+ (20 LTS recommended) | `node --version` |
| Git | any recent | `git --version` |
| Docker Desktop | (Path A only) | `docker --version` |

---

## Path A — Docker (fastest, both platforms)

Works identically on Windows (with Docker Desktop + WSL2) and macOS.

```bash
cd nexusforge

# 1. Generate a secret key
python -c "import secrets; print(secrets.token_urlsafe(48))"

# 2. Create a .env at the repo root
#    (Windows: use Notepad; macOS: nano/vim)
#    Minimum content:
#    SECRET_KEY=<paste the generated key>
#    ADMIN_PASSWORD=<pick a strong password>

# 3. Start (SQLite, single container)
docker compose up -d

# 3b. OR start with PostgreSQL for production
docker compose --profile postgres up -d
```

Open **http://localhost:8000** and log in with `admin` / your `ADMIN_PASSWORD`.

To stop: `docker compose down` (data persists in the `nexus_data` volume).

---

## Path B — Native development setup

### B.1 — Windows 10/11

**1. Install prerequisites**

Using [winget](https://learn.microsoft.com/en-us/windows/package-manager/winget/) (built into Windows 11):

```powershell
winget install Python.Python.3.12
winget install OpenJS.NodeJS.LTS
winget install Git.Git
```

Close and reopen your terminal after installation so PATH updates apply.

> **Tip:** If `python` opens the Microsoft Store, disable the alias under
> *Settings → Apps → Advanced app settings → App execution aliases*.

**2. Backend**

```powershell
cd nexusforge\backend

# Create and activate a virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# If activation is blocked by execution policy, run once:
#   Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser

pip install -r requirements.txt

# Configure
copy .env.example .env
# Edit .env in Notepad — at minimum set SECRET_KEY (see "Generate a secret" below)

# Run
uvicorn app.main:app --reload --port 8000
```

**3. Frontend** (new terminal)

```powershell
cd nexusforge\frontend\nexusforge-ui
npm install --legacy-peer-deps
npx ng serve --proxy-config proxy.conf.json
```

Open **http://localhost:4200** → log in `admin` / `changeme123` (dev default).

**4. One-command start (after first-time setup)**

```powershell
cd nexusforge
.\start.ps1          # dev mode: backend :8000 + frontend :4200
.\start.ps1 prod     # prod mode: backend serves the built UI on :8000
```

---

### B.2 — macOS (Intel & Apple Silicon)

**1. Install prerequisites**

Using [Homebrew](https://brew.sh):

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
brew install python@3.12 node git
```

**2. Backend**

```bash
cd nexusforge/backend

python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env — at minimum set SECRET_KEY (see "Generate a secret" below)

uvicorn app.main:app --reload --port 8000
```

**3. Frontend** (new terminal)

```bash
cd nexusforge/frontend/nexusforge-ui
npm install --legacy-peer-deps
npx ng serve --proxy-config proxy.conf.json
```

Open **http://localhost:4200** → log in `admin` / `changeme123` (dev default).

**4. One-command start (after first-time setup)**

```bash
cd nexusforge
./start.sh          # dev mode
./start.sh prod     # prod mode on :8000
```

> **Apple Silicon note:** all dependencies (bcrypt, cryptography, aiosqlite)
> ship arm64 wheels — no Rosetta needed.

---

## Generate a secret key (both platforms)

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the output into `.env` as `SECRET_KEY=...`.
**In production the server refuses to start with the default key.**

---

## First-run checklist

1. **Log in** — `admin` / password from `.env` (`changeme123` in dev).
2. **Change the admin password** — Settings → Account.
3. **Add an LLM provider** — Settings → Providers → *Add Provider*:
   - **OpenAI** — paste your `sk-…` key.
   - **Anthropic** — paste your `sk-ant-…` key.
   - **Ollama (fully local, free)** — install from [ollama.com](https://ollama.com),
     run `ollama pull llama3.2`, then add a provider with type *Ollama* and
     base URL `http://localhost:11434`.
   - Click **Test Connection** before saving.
4. **Configure the pipeline** — Settings → Pipeline → pick provider + model
   for the **Main** slot (Aux/Expert are optional).
5. **Create a session** — Sessions → *+ New Session*. Set the *working directory*
   to the project you want the agent to operate on.

---

## Verify your installation

```bash
curl http://localhost:8000/api/health   # → {"status":"ok",...}
curl http://localhost:8000/api/ready    # → {"status":"ready","checks":{...}}
```

Run the backend test suite:

```bash
cd backend
pip install -r requirements-dev.txt
pytest            # 12 tests should pass
```

---

## Switching to PostgreSQL (production)

1. Install the driver: `pip install asyncpg`
2. In `.env`:
   ```
   DATABASE_URL=postgresql+asyncpg://nexus:PASSWORD@localhost:5432/nexusforge
   ENVIRONMENT=production
   ```
3. Run migrations instead of auto-create:
   ```bash
   alembic revision --autogenerate -m "initial"
   alembic upgrade head
   ```

---

## Troubleshooting

| Symptom | Platform | Fix |
|---|---|---|
| `python` opens Microsoft Store | Windows | Disable App Execution Alias (see above) or use `py -3.12` |
| `Activate.ps1 cannot be loaded` | Windows | `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser` |
| `EACCES` on `npm install -g` | macOS | Don't use `sudo`; use `npx ng` instead of global install |
| Port 8000 already in use | both | `netstat -ano \| findstr :8000` (Win) / `lsof -i :8000` (mac), kill the PID or set `PORT=8001` |
| bcrypt build error | both | Ensure Python 3.11/3.12 (not 3.13); `pip install --upgrade pip` first |
| CORS errors in browser | both | Add your frontend origin to `CORS_ORIGINS` in `.env` |
| `FATAL: Insecure SECRET_KEY` | both | You set `ENVIRONMENT=production` with the default key — generate one |
| WebSocket won't connect | both | Dev: confirm `proxy.conf.json` has the `/ws` entry; check the JWT hasn't expired (auto-refresh handles this after first page load) |
| Ollama test fails | both | Confirm `ollama serve` is running: `curl http://localhost:11434/api/tags` |

---

## Uninstall / reset

- **Reset data (keep code):** stop the server, delete `backend/data/` (SQLite DB + workspace).
- **Docker:** `docker compose down -v` (removes volumes too).
