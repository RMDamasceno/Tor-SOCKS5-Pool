$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot

& "$PSScriptRoot\check-deps.ps1" -DockerOnly

if (-not (Test-Path '.env')) {
    $bytes = New-Object byte[] 48
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try {
        $rng.GetBytes($bytes)
    } finally {
        $rng.Dispose()
    }
    $secret = [BitConverter]::ToString($bytes).Replace('-', '')
    "TOR_CONTROL_PASSWORD=$secret" | Set-Content -Encoding ascii '.env'
    Write-Host 'Created .env with a random Tor ControlPort password.' -ForegroundColor Green
} else {
    Write-Host 'Existing .env preserved.' -ForegroundColor Yellow
}

docker compose config --quiet
if ($LASTEXITCODE -ne 0) {
    throw 'docker compose config failed. Check .env and docker-compose.yml.'
}

Write-Host ''
Write-Host 'Configuration validated. Run .\start.ps1 to build and start the stack.' -ForegroundColor Green
