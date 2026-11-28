$ErrorActionPreference = 'Stop'
Set-Location 'D:\Works\tor-proxy'
if (-not (Test-Path '.env')) { throw 'Missing .env. Run .\setup.ps1 first.' }
docker compose build
if ($LASTEXITCODE -ne 0) { throw 'Docker build failed.' }
docker compose up -d
if ($LASTEXITCODE -ne 0) { throw 'Docker compose up failed.' }
docker compose ps
