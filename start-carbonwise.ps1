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

function Get-PortListenerDetails([int]$Port) {
    $listeners = @(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue)
    if ($listeners.Count -eq 0) {
        return $null
    }

    $details = foreach ($listener in ($listeners | Sort-Object OwningProcess -Unique)) {
        $process = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)" -ErrorAction SilentlyContinue
        if ($process) {
            "PID {0} ({1}): {2}" -f $process.ProcessId, $process.Name, $process.CommandLine
        } else {
            "PID {0} is listening on {1}:{2}" -f $listener.OwningProcess, $listener.LocalAddress, $Port
        }
    }
    return ($details -join "`n")
}

function Assert-PortAvailable([int]$Port, [string]$Service) {
    $listeners = Get-PortListenerDetails $Port
    if ($listeners) {
        throw "$Service cannot start because 127.0.0.1:$Port is already in use:`n$listeners"
    }

    $probe = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Parse("127.0.0.1"), $Port)
    $probe.Server.ExclusiveAddressUse = $true
    try {
        $probe.Start()
    } catch [System.Net.Sockets.SocketException] {
        $listeners = Get-PortListenerDetails $Port
        if (-not $listeners) {
            $listeners = $_.Exception.Message
        }
        throw "$Service cannot start because 127.0.0.1:$Port is already in use:`n$listeners"
    } finally {
        $probe.Stop()
    }
}

function Test-ProcessInTree([int]$RootProcessId, [int]$CandidateProcessId) {
    if ($RootProcessId -eq $CandidateProcessId) {
        return $true
    }

    $processes = @(Get-CimInstance Win32_Process -ErrorAction Stop)
    $processById = @{}
    foreach ($process in $processes) {
        $processById[[int]$process.ProcessId] = $process
    }

    $currentId = $CandidateProcessId
    for ($depth = 0; $depth -lt 32; $depth++) {
        $current = $processById[$currentId]
        if (-not $current) {
            return $false
        }
        $currentId = [int]$current.ParentProcessId
        if ($currentId -eq $RootProcessId) {
            return $true
        }
    }
    return $false
}

function Get-LogTail([string[]]$Paths, [int]$Lines = 40) {
    $contents = foreach ($path in $Paths) {
        if (Test-Path $path) {
            (Get-Content $path -Tail $Lines) -join [Environment]::NewLine
        }
    }
    if ($contents) {
        return ($contents -join "`n")
    }
    return "No process log was produced."
}

function Stop-StartedProcess([System.Diagnostics.Process]$Process, [string]$Service) {
    if (-not $Process) {
        return
    }

    try {
        $processes = @(Get-CimInstance Win32_Process -ErrorAction Stop)
        $processIds = New-Object "System.Collections.Generic.HashSet[int]"
        $pending = New-Object "System.Collections.Generic.Queue[int]"
        $tree = New-Object "System.Collections.Generic.List[object]"
        [void]$processIds.Add([int]$Process.Id)
        $pending.Enqueue([int]$Process.Id)

        while ($pending.Count -gt 0) {
            $parentId = $pending.Dequeue()
            foreach ($child in $processes) {
                if ([int]$child.ParentProcessId -eq $parentId -and $processIds.Add([int]$child.ProcessId)) {
                    $tree.Add($child)
                    $pending.Enqueue([int]$child.ProcessId)
                }
            }
        }

        [object[]]$processTree = $tree.ToArray()
        [array]::Reverse($processTree)
        $rootProcess = $processes | Where-Object { [int]$_.ProcessId -eq [int]$Process.Id } | Select-Object -First 1
        if ($rootProcess) {
            $processTree += $rootProcess
        }
        foreach ($entry in $processTree) {
            $current = Get-CimInstance Win32_Process -Filter "ProcessId=$($entry.ProcessId)" -ErrorAction SilentlyContinue
            if ($current -and
                [int]$current.ParentProcessId -eq [int]$entry.ParentProcessId -and
                $current.ExecutablePath -eq $entry.ExecutablePath -and
                $current.CommandLine -eq $entry.CommandLine) {
                $managedProcess = Get-Process -Id ([int]$entry.ProcessId) -ErrorAction SilentlyContinue
                Stop-Process -Id ([int]$entry.ProcessId) -Force -ErrorAction Stop
                if ($managedProcess) {
                    $managedProcess.WaitForExit(5000)
                }
            }
        }
    } catch {
        Write-Host "Could not stop the $Service process tree rooted at PID $($Process.Id): $($_.Exception.Message)" -ForegroundColor Yellow
    }
}

Write-Host "CARBONWISE AI startup" -ForegroundColor Cyan

$backendHost = "127.0.0.1"
$backendPort = 8000
$frontendHost = "127.0.0.1"
$frontendPort = 5175
$backendUrl = "http://${backendHost}:$backendPort"
$frontendUrl = "http://${frontendHost}:$frontendPort"

try {
    Assert-PortAvailable $backendPort "Backend"
    Assert-PortAvailable $frontendPort "Frontend"
} catch {
    Fail $_.Exception.Message
}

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

$backend = $null
$backendArgument = @(
    "-m",
    "uvicorn",
    "backend.app.main:app",
    "--host",
    $backendHost,
    "--port",
    "$backendPort"
)

$frontend = $null
$frontendReady = $false
$backendReady = $false
$backendListenerPid = $null
$backendLastError = "No successful backend readiness response was received."
$frontendLastError = "No successful frontend readiness response was received."

try {
    $backend = Start-Process -PassThru -FilePath $python -ArgumentList $backendArgument -WorkingDirectory $Root -RedirectStandardOutput $backendOutLog -RedirectStandardError $backendErrLog

    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        if ($backend.HasExited) {
            break
        }
        try {
            $readiness = Invoke-RestMethod -Uri "$backendUrl/ready" -TimeoutSec 2
            if ($readiness.status -eq "ready") {
                $csrfResponse = Invoke-WebRequest -Uri "$backendUrl/api/auth/csrf" -TimeoutSec 2 -UseBasicParsing
                $csrfPayload = $csrfResponse.Content | ConvertFrom-Json
                if ($csrfResponse.StatusCode -eq 200 -and $csrfPayload.csrf_token -and $csrfResponse.Headers["Set-Cookie"] -match "carbonwise_csrf=") {
                    $backendListener = Get-NetTCPConnection -State Listen -LocalPort $backendPort -ErrorAction SilentlyContinue |
                        Where-Object { $_.LocalAddress -eq $backendHost } |
                        Select-Object -First 1
                    if ($backendListener -and (Test-ProcessInTree $backend.Id ([int]$backendListener.OwningProcess))) {
                        $backendReady = $true
                        $backendListenerPid = [int]$backendListener.OwningProcess
                        break
                    } elseif ($backendListener) {
                        $backendLastError = "The backend endpoint is responding, but listener PID $($backendListener.OwningProcess) does not belong to this startup."
                    } else {
                        $backendLastError = "The backend readiness endpoints responded, but no IPv4 listener was found at $backendUrl."
                    }
                } else {
                    $backendLastError = "The backend CSRF response was missing its token or carbonwise_csrf cookie."
                }
            } else {
                $backendLastError = "The backend /ready endpoint did not return status 'ready'."
            }
        } catch {
            $backendLastError = $_.Exception.Message
        }
        if ($backend.HasExited) {
            break
        }
        Start-Sleep -Milliseconds 500
    }

    if (-not $backendReady) {
        $details = Get-LogTail @($backendOutLog, $backendErrLog)
        throw "The backend did not become ready at $backendUrl. Last check: $backendLastError`n$details"
    }

    Write-Host "Backend ready at $backendUrl (database and CSRF endpoint verified)." -ForegroundColor Green

    $node = (Get-Command node -ErrorAction Stop).Source
    $viteEntry = Join-Path $Root "frontend\node_modules\vite\bin\vite.js"
    $frontendArgument = "`"$viteEntry`" --host $frontendHost --port $frontendPort --strictPort"
    $frontend = Start-Process -PassThru -FilePath $node -ArgumentList $frontendArgument -WorkingDirectory (Join-Path $Root "frontend") -RedirectStandardOutput $frontendOutLog -RedirectStandardError $frontendErrLog

    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        if ($frontend.HasExited) {
            break
        }
        try {
            $frontendStatus = Invoke-WebRequest -Uri "$frontendUrl/" -TimeoutSec 2 -UseBasicParsing
            if ($frontendStatus.StatusCode -eq 200) {
                $proxiedCsrf = Invoke-WebRequest -Uri "$frontendUrl/api/auth/csrf" -TimeoutSec 2 -UseBasicParsing
                $proxiedCsrfPayload = $proxiedCsrf.Content | ConvertFrom-Json
                if ($proxiedCsrf.StatusCode -eq 200 -and $proxiedCsrfPayload.csrf_token -and $proxiedCsrf.Headers["Set-Cookie"] -match "carbonwise_csrf=") {
                    $frontendListener = Get-NetTCPConnection -State Listen -LocalPort $frontendPort -ErrorAction SilentlyContinue |
                        Where-Object { $_.LocalAddress -eq $frontendHost } |
                        Select-Object -First 1
                    if ($frontendListener -and (Test-ProcessInTree $frontend.Id ([int]$frontendListener.OwningProcess))) {
                        $frontendReady = $true
                        break
                    } elseif ($frontendListener) {
                        $frontendLastError = "The frontend responds, but listener PID $($frontendListener.OwningProcess) does not belong to this startup."
                    } else {
                        $frontendLastError = "The frontend responds, but no IPv4 listener was found at $frontendUrl."
                    }
                } else {
                    $frontendLastError = "The Vite-proxied CSRF response was missing its token or carbonwise_csrf cookie."
                }
            }
        } catch {
            $frontendLastError = $_.Exception.Message
        }
        if ($frontend.HasExited) {
            break
        }
        Start-Sleep -Milliseconds 500
    }

    if (-not $frontendReady) {
        $details = Get-LogTail @($frontendOutLog, $frontendErrLog)
        throw "The frontend did not become available with a working API proxy at $frontendUrl. Last check: $frontendLastError`n$details"
    }

    Write-Host "Frontend available at $frontendUrl/ (Vite-proxied CSRF endpoint verified)." -ForegroundColor Green
    Write-Host "API docs: $backendUrl/docs"
    Write-Host "Backend logs: $backendOutLog and $backendErrLog"
    Write-Host "Frontend logs: $frontendOutLog and $frontendErrLog"
    Write-Host "Press Ctrl+C to stop both processes." -ForegroundColor Yellow

    while (-not $backend.HasExited -and -not $frontend.HasExited) {
        Start-Sleep -Milliseconds 500
    }

    if ($backend.HasExited) {
        $details = Get-LogTail @($backendOutLog, $backendErrLog) 60
        $processId = if ($backendListenerPid) { $backendListenerPid } else { $backend.Id }
        throw "The backend process exited unexpectedly (PID $processId).`n$details"
    }
    if ($frontend.HasExited) {
        $details = Get-LogTail @($frontendOutLog, $frontendErrLog) 60
        throw "The frontend process exited unexpectedly (PID $($frontend.Id)).`n$details"
    }
} catch {
    Fail $_.Exception.Message
} finally {
    Stop-StartedProcess $frontend "frontend"
    Stop-StartedProcess $backend "backend"
}
