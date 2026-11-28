$ErrorActionPreference = 'Stop'
Set-Location 'D:\Works\tor-proxy'
docker compose ps
Write-Host "`nDispatcher status:"
curl.exe -sS http://127.0.0.1:9080/status | ConvertFrom-Json | ConvertTo-Json -Depth 8
