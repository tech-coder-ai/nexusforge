#!/usr/bin/env bash
# ═══════════════════════════════════════════════════════════════
#  NexusForge startup — macOS / Linux
#
#    ./start.sh          dev mode  (backend :8000 + Angular :4200)
#    ./start.sh prod     prod mode (backend serves built UI on :8000)
# ═══════════════════════════════════════════════════════════════
set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"
BACKEND="$ROOT/backend"
FRONTEND="$ROOT/frontend/nexusforge-ui"
MODE="${1:-dev}"

echo ""
echo "  NexusForge AI Platform"
echo "  ----------------------"

# ── Checks ──────────────────────────────────────────────────────
PYTHON="$(command -v python3.12 || command -v python3.11 || command -v python3 || true)"
if [ -z "$PYTHON" ]; then
  echo "  [X] Python 3 not found. macOS: brew install python@3.12"
  exit 1
fi
echo "  [OK] $($PYTHON --version)"

if ! command -v node >/dev/null; then
  echo "  [X] Node.js not found. macOS: brew install node"
  exit 1
fi
echo "  [OK] Node $(node --version)"

# ── Backend setup ───────────────────────────────────────────────
cd "$BACKEND"
[ -f .env ] || { cp .env.example .env; echo "  [i] Created backend/.env — edit before production"; }
[ -d .venv ] || { echo "  Creating virtualenv..."; "$PYTHON" -m venv .venv; }
source .venv/bin/activate
echo "  Installing backend dependencies..."
pip install -q -r requirements.txt

echo ""
echo "  Starting backend on http://localhost:8000 ..."
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload &
BACKEND_PID=$!
trap 'kill $BACKEND_PID 2>/dev/null || true' EXIT

if [ "$MODE" = "dev" ]; then
  cd "$FRONTEND"
  [ -d node_modules ] || { echo "  Installing frontend dependencies (first run)..."; npm install --legacy-peer-deps --no-audit --no-fund; }
  echo "  Building frontend (served on :4200; also copied to backend/static for :8000)..."
  npx ng build --configuration production --no-progress
  rm -rf "$BACKEND/static"
  cp -r dist/nexusforge-ui/browser "$BACKEND/static"
  echo ""
  echo "  =============================================="
  echo "   Frontend : http://localhost:4200  (live reload)"
  echo "   Backend  : http://localhost:8000"
  echo "   API docs : http://localhost:8000/docs"
  echo "   Login    : admin / changeme123 (dev default)"
  echo "  =============================================="
  echo ""
  npx ng serve --proxy-config proxy.conf.json --open
else
  cd "$FRONTEND"
  [ -d node_modules ] || npm install --legacy-peer-deps --no-audit --no-fund
  echo "  Building frontend for production..."
  npx ng build --configuration production --no-progress
  rm -rf "$BACKEND/static"
  cp -r dist/nexusforge-ui/browser "$BACKEND/static"
  echo ""
  echo "  =============================================="
  echo "   App      : http://localhost:8000"
  echo "   API docs : http://localhost:8000/docs"
  echo "   Login    : admin / (ADMIN_PASSWORD from .env)"
  echo "  =============================================="
  echo "  Press Ctrl+C to stop."
  wait $BACKEND_PID
fi
