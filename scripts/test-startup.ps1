$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$startupScript = Join-Path $root "start-carbonwise.ps1"
$powershellExe = Join-Path $PSHOME "powershell.exe"
$testLogDirectory = Join-Path $env:TEMP ("carbonwise-startup-test-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $testLogDirectory | Out-Null
$supervisor = $null
$secondSupervisor = $null
$testPassed = $false

function Assert-Test([bool]$Condition, [string]$Message) {
    if (-not $Condition) {
        throw $Message
    }
}

function Get-ListenerProcess([int]$Port) {
    $listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($listener) {
        return Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)" -ErrorAction SilentlyContinue
    }
    return $null
}

foreach ($port in @(8000, 5175)) {
    if (Get-ListenerProcess $port) {
        throw "Cannot run startup integration tests while port $port is already in use."
    }
}

$supervisorOut = Join-Path $testLogDirectory "supervisor.out.log"
$supervisorErr = Join-Path $testLogDirectory "supervisor.err.log"
$conflictOut = Join-Path $testLogDirectory "conflict.out.log"
$conflictErr = Join-Path $testLogDirectory "conflict.err.log"

try {
    $startupArguments = '-NoProfile -ExecutionPolicy Bypass -File "{0}"' -f $startupScript
    $supervisor = Start-Process -PassThru -FilePath $powershellExe -ArgumentList $startupArguments -WorkingDirectory $root -RedirectStandardOutput $supervisorOut -RedirectStandardError $supervisorErr

    $startupReady = $false
    $lastStartupError = "No readiness response received."
    $startupDeadline = (Get-Date).AddSeconds(60)
    while ((Get-Date) -lt $startupDeadline) {
        $supervisor.Refresh()
        if ($supervisor.HasExited) {
            $logs = Get-Content $supervisorOut, $supervisorErr -ErrorAction SilentlyContinue
            throw "Startup supervisor exited before readiness.`n$($logs -join [Environment]::NewLine)"
        }

        try {
            $backendReady = Invoke-RestMethod -Uri "http://127.0.0.1:8000/ready" -TimeoutSec 2
            $frontendPage = Invoke-WebRequest -Uri "http://127.0.0.1:5175/" -TimeoutSec 2 -UseBasicParsing
            $proxiedCsrf = Invoke-WebRequest -Uri "http://127.0.0.1:5175/api/auth/csrf" -TimeoutSec 2 -UseBasicParsing
            $csrfPayload = $proxiedCsrf.Content | ConvertFrom-Json
            if ($backendReady.status -eq "ready" -and $frontendPage.StatusCode -eq 200 -and $proxiedCsrf.StatusCode -eq 200 -and $csrfPayload.csrf_token -and $proxiedCsrf.Headers["Set-Cookie"] -match "carbonwise_csrf=") {
                $startupReady = $true
                break
            }
            $lastStartupError = "Backend readiness, frontend page, or proxied CSRF response was invalid."
        } catch {
            $lastStartupError = $_.Exception.Message
        }
        Start-Sleep -Milliseconds 250
    }
    Assert-Test $startupReady "Startup readiness checks timed out: $lastStartupError"
    Write-Host "PASS startup readiness: backend, frontend and proxied CSRF are available."

    $backendProcess = Get-ListenerProcess 8000
    $frontendProcess = Get-ListenerProcess 5175
    Assert-Test ($backendProcess -and $backendProcess.CommandLine -match "uvicorn backend\.app\.main:app --host 127\.0\.0\.1 --port 8000") "Backend port is not owned by the expected Uvicorn process."
    Assert-Test ($frontendProcess -and $frontendProcess.Name -eq "node.exe" -and $frontendProcess.CommandLine -match "frontend\\node_modules\\vite\\bin\\vite\.js") "Frontend port is not owned directly by the expected Vite Node process."
    Write-Host "PASS backend/frontend processes: expected direct process ownership verified."

    for ($attempt = 1; $attempt -le 5; $attempt++) {
        $response = Invoke-WebRequest -Uri "http://127.0.0.1:5175/api/auth/csrf" -TimeoutSec 5 -UseBasicParsing
        Assert-Test ($response.StatusCode -eq 200 -and $response.Headers["Server"] -match "uvicorn" -and $response.Headers["Set-Cookie"] -match "carbonwise_csrf=") "Proxied CSRF check $attempt failed."
    }
    Write-Host "PASS proxied CSRF: 5/5 requests reached Uvicorn and returned the cookie."

    $conflict = Start-Process -PassThru -Wait -FilePath $powershellExe -ArgumentList $startupArguments -WorkingDirectory $root -RedirectStandardOutput $conflictOut -RedirectStandardError $conflictErr
    $conflict.Refresh()
    $conflictText = (Get-Content $conflictOut, $conflictErr -ErrorAction SilentlyContinue) -join [Environment]::NewLine
    Assert-Test ($conflict.ExitCode -ne 0 -and $conflictText -match "127\.0\.0\.1:8000 is already in use") "Occupied backend port was not rejected with a useful diagnostic."
    Write-Host "PASS port conflict: duplicate startup was rejected with the occupied address."

    $backendPid = [int]$backendProcess.ProcessId
    Stop-Process -Id $backendPid -Force -ErrorAction Stop
    $shutdownDeadline = (Get-Date).AddSeconds(15)
    do {
        $supervisor.Refresh()
        if ($supervisor.HasExited -and -not (Get-ListenerProcess 5175)) {
            break
        }
        Start-Sleep -Milliseconds 250
    } while ((Get-Date) -lt $shutdownDeadline)

    $supervisor.Refresh()
    Assert-Test ($supervisor.HasExited) "Supervisor did not detect the backend process termination."
    Assert-Test (-not (Get-ListenerProcess 8000) -and -not (Get-ListenerProcess 5175)) "Supervisor did not clean up both application listeners."
    $supervisorText = (Get-Content $supervisorOut, $supervisorErr -ErrorAction SilentlyContinue) -join [Environment]::NewLine
    Assert-Test ($supervisorText -match "backend process exited unexpectedly") "Supervisor did not report the backend process termination."
    Write-Host "PASS shutdown supervision: backend death was reported and both listeners were stopped."

    $secondSupervisorOut = Join-Path $testLogDirectory "second-supervisor.out.log"
    $secondSupervisorErr = Join-Path $testLogDirectory "second-supervisor.err.log"
    $secondSupervisor = Start-Process -PassThru -FilePath $powershellExe -ArgumentList $startupArguments -WorkingDirectory $root -RedirectStandardOutput $secondSupervisorOut -RedirectStandardError $secondSupervisorErr
    $secondStartupReady = $false
    $secondDeadline = (Get-Date).AddSeconds(60)
    while ((Get-Date) -lt $secondDeadline) {
        $secondSupervisor.Refresh()
        if ($secondSupervisor.HasExited) {
            $logs = Get-Content $secondSupervisorOut, $secondSupervisorErr -ErrorAction SilentlyContinue
            throw "Second startup supervisor exited before readiness.`n$($logs -join [Environment]::NewLine)"
        }

        try {
            $backendReady = Invoke-RestMethod -Uri "http://127.0.0.1:8000/ready" -TimeoutSec 2
            $frontendPage = Invoke-WebRequest -Uri "http://127.0.0.1:5175/" -TimeoutSec 2 -UseBasicParsing
            if ($backendReady.status -eq "ready" -and $frontendPage.StatusCode -eq 200) {
                $secondStartupReady = $true
                break
            }
        } catch {
            $lastStartupError = $_.Exception.Message
        }
        Start-Sleep -Milliseconds 250
    }
    Assert-Test $secondStartupReady "Second startup readiness checks timed out: $lastStartupError"

    $frontendProcess = Get-ListenerProcess 5175
    Assert-Test ($frontendProcess -and $frontendProcess.Name -eq "node.exe" -and $frontendProcess.CommandLine -match "frontend\\node_modules\\vite\\bin\\vite\.js") "Second Vite process ownership could not be verified."
    Stop-Process -Id ([int]$frontendProcess.ProcessId) -Force -ErrorAction Stop
    $secondShutdownDeadline = (Get-Date).AddSeconds(15)
    do {
        $secondSupervisor.Refresh()
        if ($secondSupervisor.HasExited -and -not (Get-ListenerProcess 8000)) {
            break
        }
        Start-Sleep -Milliseconds 250
    } while ((Get-Date) -lt $secondShutdownDeadline)

    $secondSupervisor.Refresh()
    Assert-Test ($secondSupervisor.HasExited) "Supervisor did not detect the Vite process termination."
    Assert-Test (-not (Get-ListenerProcess 8000) -and -not (Get-ListenerProcess 5175)) "Supervisor did not stop the backend process tree after Vite exited."
    $secondSupervisorText = (Get-Content $secondSupervisorOut, $secondSupervisorErr -ErrorAction SilentlyContinue) -join [Environment]::NewLine
    Assert-Test ($secondSupervisorText -match "frontend process exited unexpectedly") "Supervisor did not report the Vite process termination."
    Write-Host "PASS shutdown cleanup: Vite death stopped the complete backend process tree."

    $testPassed = $true
} finally {
    if (-not $testPassed) {
        foreach ($activeSupervisor in @($supervisor, $secondSupervisor)) {
            if (-not $activeSupervisor) {
                continue
            }
            $activeSupervisor.Refresh()
            if (-not $activeSupervisor.HasExited) {
                $backendProcess = Get-ListenerProcess 8000
                if ($backendProcess -and $backendProcess.CommandLine -match "uvicorn backend\.app\.main:app --host 127\.0\.0\.1 --port 8000") {
                    Stop-Process -Id ([int]$backendProcess.ProcessId) -Force -ErrorAction SilentlyContinue
                }
                $activeSupervisor.WaitForExit(10000)
            }
        }
        foreach ($port in @(8000, 5175)) {
            $process = Get-ListenerProcess $port
            if ($process -and (($port -eq 8000 -and $process.CommandLine -match "uvicorn backend\.app\.main:app") -or ($port -eq 5175 -and $process.CommandLine -match "frontend\\node_modules\\vite\\bin\\vite\.js"))) {
                Stop-Process -Id ([int]$process.ProcessId) -Force -ErrorAction SilentlyContinue
            }
        }
        Write-Host "Startup integration logs retained at $testLogDirectory" -ForegroundColor Yellow
    } elseif ($testPassed -and (Test-Path $testLogDirectory)) {
        Remove-Item -LiteralPath $testLogDirectory -Recurse -Force
    }
}
