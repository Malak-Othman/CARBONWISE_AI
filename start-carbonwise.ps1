param(
    [switch]$SkipMigration
)

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
Set-Location $Root

function Fail([string]$Message) {
    Write-Host "STARTUP FAILED: $Message" -ForegroundColor Red
    exit 1
}

Write-Host "CARBONWISE AI startup" -ForegroundColor Cyan

$python = $null
$venvPython = Join-Path $Root ".venv\Scripts\python.exe"
if (Test-Path $venvPython) {
    $python = $venvPython
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $python = (Get-Command python).Source
} elseif (Get-Command py -ErrorAction SilentlyContinue) {
    $python = (Get-Command py).Source
} else {
    Fail "Python was not found. Install Python 3.12 or create a .venv."
}

if (-not (Get-Command node -ErrorAction SilentlyContinue)) {
    Fail "Node.js was not found in PATH."
}
if (-not (Get-Command npm.cmd -ErrorAction SilentlyContinue)) {
    Fail "npm was not found in PATH."
}

$envFile = Join-Path $Root ".env"
if (-not (Test-Path $envFile)) {
    Fail ".env is missing. Copy .env.example to .env and configure DATABASE_URL and JWT_SECRET_KEY."
}

$envValues = @{}
Get-Content $envFile | Where-Object { $_ -match '^[A-Za-z_][A-Za-z0-9_]*=' } | ForEach-Object {
    $name, $value = $_ -split '=', 2
    $envValues[$name.Trim()] = $value.Trim()
}

if (-not $env:DATABASE_URL -and -not $envValues["DATABASE_URL"]) {
    Fail "DATABASE_URL is missing. Configure it in .env or the process environment."
}
if (-not $env:JWT_SECRET_KEY -and -not $envValues["JWT_SECRET_KEY"]) {
    Fail "JWT_SECRET_KEY is missing. Generate a 48-byte URL-safe secret."
}

$databaseUrl = if ($env:DATABASE_URL) { $env:DATABASE_URL } else { $envValues["DATABASE_URL"] }
$jwtSecret = if ($env:JWT_SECRET_KEY) { $env:JWT_SECRET_KEY } else { $envValues["JWT_SECRET_KEY"] }
if ($databaseUrl -match "REPLACE_WITH" -or $jwtSecret -match "^$") {
    Fail "The .env placeholders have not been replaced."
}

Write-Host "Checking Python dependencies..."
& $python -c "import backend, fastapi, uvicorn, sqlalchemy, alembic, psycopg" 2>&1
if ($LASTEXITCODE -ne 0) {
    Fail "Required Python dependencies are unavailable. Run: python -m pip install -r requirements.txt"
}

if (-not (Test-Path (Join-Path $Root "frontend\node_modules"))) {
    Write-Host "Frontend dependencies are not installed; running npm ci..." -ForegroundColor Yellow
    & npm.cmd --prefix frontend ci
    if ($LASTEXITCODE -ne 0) {
        Fail "npm ci failed for the frontend."
    }
}

if (-not $SkipMigration) {
    Write-Host "Applying database migrations..."
    & $python -m alembic -c backend/alembic.ini upgrade head
    if ($LASTEXITCODE -ne 0) {
        Fail "Database migration failed. The existing database was not reset."
    }
} else {
    Write-Host "Skipping migrations because -SkipMigration was specified." -ForegroundColor Yellow
}

$logDirectory = Join-Path $env:TEMP "carbonwise-ai"
New-Item -ItemType Directory -Force -Path $logDirectory | Out-Null
$backendOutLog = Join-Path $logDirectory "backend.out.log"
$backendErrLog = Join-Path $logDirectory "backend.err.log"
$frontendOutLog = Join-Path $logDirectory "frontend.out.log"
$frontendErrLog = Join-Path $logDirectory "frontend.err.log"
Remove-Item $backendOutLog, $backendErrLog, $frontendOutLog, $frontendErrLog -Force -ErrorAction SilentlyContinue

$backendArgument = "-m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000"
$backend = Start-Process -PassThru -FilePath $python -ArgumentList $backendArgument -WorkingDirectory $Root -RedirectStandardOutput $backendOutLog -RedirectStandardError $backendErrLog

$frontend = $null
$frontendReady = $false
$backendReady = $false

try {
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try {
            $response = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 2
            if ($response.status -eq "ok") {
                $backendReady = $true
                break
            }
        } catch {}
        if ($backend.HasExited) {
            break
        }
        Start-Sleep -Milliseconds 500
    }

    if (-not $backendReady) {
        $details = if (Test-Path $backendErrLog) { Get-Content $backendErrLog -Tail 40 -Raw } else { "No backend log was produced." }
        throw "The backend did not become healthy.`n$details"
    }

    Write-Host "Backend healthy at http://127.0.0.1:8000" -ForegroundColor Green

    $frontend = Start-Process -PassThru -FilePath "npm.cmd" -ArgumentList @(
        "--prefix",
        "frontend",
        "run",
        "dev",
        "--",
        "--host",
        "127.0.0.1",
        "--port",
        "5175"
    ) -WorkingDirectory $Root -RedirectStandardOutput $frontendOutLog -RedirectStandardError $frontendErrLog

    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try {
            $frontendStatus = Invoke-WebRequest -Uri "http://127.0.0.1:5175/" -TimeoutSec 2 -UseBasicParsing
            if ($frontendStatus.StatusCode -eq 200) {
                $frontendReady = $true
                break
            }
        } catch {}
        if ($frontend.HasExited) {
            break
        }
        Start-Sleep -Milliseconds 500
    }

    if (-not $frontendReady) {
        $details = if (Test-Path $frontendErrLog) { Get-Content $frontendErrLog -Tail 40 -Raw } else { "No frontend log was produced." }
        throw "The frontend did not become available.`n$details"
    }

    Write-Host "Frontend available at http://127.0.0.1:5175/" -ForegroundColor Green
    Write-Host "API docs: http://127.0.0.1:8000/docs"
    Write-Host "Backend logs: $backendOutLog and $backendErrLog"
    Write-Host "Frontend logs: $frontendOutLog and $frontendErrLog"
    Write-Host "Press Ctrl+C to stop both processes." -ForegroundColor Yellow

    while (-not $backend.HasExited -and -not $frontend.HasExited) {
        Start-Sleep -Milliseconds 500
    }

    if ($backend.HasExited) {
        $details = if (Test-Path $backendErrLog) { Get-Content $backendErrLog -Tail 60 -Raw } else { "No backend log was produced." }
        throw "The backend process exited unexpectedly.`n$details"
    }
    if ($frontend.HasExited) {
        $details = if (Test-Path $frontendErrLog) { Get-Content $frontendErrLog -Tail 60 -Raw } else { "No frontend log was produced." }
        throw "The frontend process exited unexpectedly.`n$details"
    }
} catch {
    Fail $_.Exception.Message
} finally {
    if ($frontend -and -not $frontend.HasExited) {
        Stop-Process -Id $frontend.Id -Force -ErrorAction SilentlyContinue
    }
    if ($backend -and -not $backend.HasExited) {
        Stop-Process -Id $backend.Id -Force -ErrorAction SilentlyContinue
    }
}
