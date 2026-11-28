$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
& "$PSScriptRoot\check-deps.ps1" -DockerOnly

Write-Host 'Container status' -ForegroundColor Cyan
docker compose ps
if ($LASTEXITCODE -ne 0) { throw 'Could not query Docker Compose status.' }

Write-Host 'Dispatcher status' -ForegroundColor Cyan
try {
    $status = Invoke-RestMethod 'http://127.0.0.1:9080/status' -TimeoutSec 5
    $status | ConvertTo-Json -Depth 10
} catch {
    Write-Warning "Dispatcher API is not reachable: $($_.Exception.Message)"
    exit 1
}
