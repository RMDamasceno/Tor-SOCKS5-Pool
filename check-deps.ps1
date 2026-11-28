param(
    [switch]$DockerOnly
)

$ErrorActionPreference = 'Stop'

Write-Host 'Tor SOCKS5 Pool dependency validation' -ForegroundColor Cyan
Write-Host "Project: $PSScriptRoot"

$docker = Get-Command docker -ErrorAction SilentlyContinue
if (-not $docker) {
    throw 'Docker CLI not found. Install Docker Desktop and enable Linux containers.'
}

$composeVersion = & docker compose version 2>&1
if ($LASTEXITCODE -ne 0) {
    throw 'Docker Compose plugin not found. Install Docker Compose v2+ or update Docker Desktop.'
}

$engineVersion = & docker info --format '{{.ServerVersion}}' 2>$null
if ($LASTEXITCODE -ne 0 -or -not $engineVersion) {
    throw 'Docker Engine is not reachable. Start Docker Desktop and wait until its engine is ready.'
}

Write-Host "[OK] Docker CLI: $($docker.Source)" -ForegroundColor Green
Write-Host "[OK] Docker Engine: $engineVersion" -ForegroundColor Green
Write-Host "[OK] Compose: $composeVersion" -ForegroundColor Green

if (-not $DockerOnly) {
    $curl = Get-Command curl.exe -ErrorAction SilentlyContinue
    if (-not $curl) {
        throw 'curl.exe not found. Install a Windows build of curl or use a supported Windows version that includes it.'
    }

    & curl.exe --version *> $null
    if ($LASTEXITCODE -ne 0) {
        throw 'curl.exe was found but could not run.'
    }

    Write-Host '[OK] curl.exe available' -ForegroundColor Green
}

$python = Get-Command python -ErrorAction SilentlyContinue
$pyLauncher = Get-Command py -ErrorAction SilentlyContinue
if ($python) {
    $pythonVersion = & python --version 2>&1
    Write-Host "[INFO] Local Python: $pythonVersion (optional for local tests)" -ForegroundColor Cyan
} elseif ($pyLauncher) {
    $pythonVersion = & py -3 --version 2>&1
    Write-Host "[INFO] Local Python: $pythonVersion (optional for local tests)" -ForegroundColor Cyan
} else {
    Write-Host '[INFO] Local Python not found. Runtime and Docker-based tests use the container image; local Python tests will not be available.' -ForegroundColor Yellow
}

if ($DockerOnly) {
    Write-Host 'Docker dependency validation passed.' -ForegroundColor Green
} else {
    Write-Host 'Dependency validation passed.' -ForegroundColor Green
}
