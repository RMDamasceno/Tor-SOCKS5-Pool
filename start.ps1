param(
    [switch]$NoBuild,
    [ValidateRange(1, 30)]
    [int]$WaitMinutes = 5
)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

& "$PSScriptRoot\check-deps.ps1" -DockerOnly

if (-not (Test-Path '.env')) {
    & "$PSScriptRoot\setup.ps1"
}

docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw 'Compose configuration is invalid.' }

if (-not $NoBuild) {
    docker compose build
    if ($LASTEXITCODE -ne 0) { throw 'Docker build failed.' }
}

docker compose up -d
if ($LASTEXITCODE -ne 0) { throw 'Docker Compose failed to start the stack.' }

docker compose ps

Write-Host "Waiting up to $WaitMinutes minute(s) for Dispatcher readiness..."
$deadline = (Get-Date).AddMinutes($WaitMinutes)
$ready = $false

while ((Get-Date) -lt $deadline) {
    try {
        $response = Invoke-RestMethod 'http://127.0.0.1:9080/readyz' -TimeoutSec 4
        if ($response.ready) {
            $ready = $true
            break
        }
    } catch {
        # The API may still be starting or Tor may still be bootstrapping.
    }
    Start-Sleep -Seconds 5
}

if (-not $ready) {
    docker compose logs --tail 100 dispatcher
    throw 'Dispatcher did not become ready before the timeout. Review the logs and backend status.'
}

Write-Host 'Dispatcher is ready. Use .\verify.ps1 to validate Tor egress.' -ForegroundColor Green
