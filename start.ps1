# ═══════════════════════════════════════════════════════════════
#  NexusForge startup — Windows PowerShell
#
#    .\start.ps1          dev mode  (backend :8000 + Angular :4200)
#    .\start.ps1 prod     prod mode (backend serves built UI on :8000)
#
#  First run may require:
#    Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
# ═══════════════════════════════════════════════════════════════
param([string]$Mode = "dev")

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$Backend = Join-Path $Root "backend"
$Frontend = Join-Path $Root "frontend\nexusforge-ui"

Write-Host ""
Write-Host "  NexusForge AI Platform" -ForegroundColor Cyan
Write-Host "  ----------------------" -ForegroundColor Cyan

# ── Checks ──────────────────────────────────────────────────────
function Find-Python {
    foreach ($cmd in @("python", "py")) {
        try {
            $v = & $cmd --version 2>$null
            if ($v -match "Python 3\.(1[12])") { return $cmd }
        } catch {}
    }
    Write-Host "  [X] Python 3.11/3.12 not found. Install: winget install Python.Python.3.12" -ForegroundColor Red
    exit 1
}
$Python = Find-Python
Write-Host "  [OK] $(& $Python --version)"

try { $null = node --version } catch {
    Write-Host "  [X] Node.js not found. Install: winget install OpenJS.NodeJS.LTS" -ForegroundColor Red
    exit 1
}
Write-Host "  [OK] Node $(node --version)"

# ── Backend setup ───────────────────────────────────────────────
Set-Location $Backend
if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "  [i] Created backend\.env - edit it before production use" -ForegroundColor Yellow
}
if (-not (Test-Path ".venv")) {
    Write-Host "  Creating virtualenv..."
    & $Python -m venv .venv
}
& ".venv\Scripts\Activate.ps1"
Write-Host "  Installing backend dependencies..."
pip install -q -r requirements.txt

# ── Launch ──────────────────────────────────────────────────────
Write-Host ""
Write-Host "  Starting backend on http://localhost:8000 ..." -ForegroundColor Green
$backendJob = Start-Process -PassThru -NoNewWindow `
    -FilePath ".venv\Scripts\uvicorn.exe" `
    -ArgumentList "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload" `
    -WorkingDirectory $Backend

if ($Mode -eq "dev") {
    Set-Location $Frontend
    if (-not (Test-Path "node_modules")) {
        Write-Host "  Installing frontend dependencies (first run)..."
        npm install --legacy-peer-deps --no-audit --no-fund
    }
    Write-Host "  Starting Angular dev server on http://localhost:4200 ..." -ForegroundColor Green
    Write-Host ""
    Write-Host "  ==============================================" -ForegroundColor Cyan
    Write-Host "   Frontend : http://localhost:4200"
    Write-Host "   Backend  : http://localhost:8000"
    Write-Host "   API docs : http://localhost:8000/docs"
    Write-Host "   Login    : admin / changeme123 (dev default)"
    Write-Host "  ==============================================" -ForegroundColor Cyan
    Write-Host ""
    try {
        npx ng serve --proxy-config proxy.conf.json --open
    } finally {
        if ($backendJob -and -not $backendJob.HasExited) { Stop-Process -Id $backendJob.Id -Force }
    }
} else {
    Write-Host ""
    Write-Host "  ==============================================" -ForegroundColor Cyan
    Write-Host "   App      : http://localhost:8000"
    Write-Host "   API docs : http://localhost:8000/docs"
    Write-Host "   Login    : admin / (ADMIN_PASSWORD from .env)"
    Write-Host "  ==============================================" -ForegroundColor Cyan
    Write-Host "  Press Ctrl+C to stop."
    Wait-Process -Id $backendJob.Id
}
