$ErrorActionPreference = 'Stop'
$ProjectRoot = 'D:\Works\tor-proxy'

New-Item -ItemType Directory -Force -Path $ProjectRoot | Out-Null
Set-Location $ProjectRoot

if (-not (Get-Command docker -ErrorAction SilentlyContinue)) {
    throw 'Docker CLI not found. Install/start Docker Desktop first.'
}

docker version | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'Docker Engine is not reachable. Start Docker Desktop.' }

if (-not (Test-Path '.env')) {
    $bytes = New-Object byte[] 48
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    $rng.GetBytes($bytes)
    $rng.Dispose()
    $secret = [BitConverter]::ToString($bytes).Replace('-', '')
    "TOR_CONTROL_PASSWORD=$secret" | Set-Content -Encoding ascii '.env'
    Write-Host 'Created .env with a random Tor ControlPort password.' -ForegroundColor Green
} else {
    Write-Host 'Existing .env preserved.' -ForegroundColor Yellow
}

docker compose config | Out-Null
if ($LASTEXITCODE -ne 0) { throw 'docker compose config failed. Check .env and docker-compose.yml.' }

Write-Host ''
Write-Host 'Configuration validated. Start the stack with:' -ForegroundColor Green
Write-Host '  docker compose build'
Write-Host '  docker compose up -d'
