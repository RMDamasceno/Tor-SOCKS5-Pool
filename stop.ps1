param(
    [switch]$RemoveVolumes
)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
& "$PSScriptRoot\check-deps.ps1" -DockerOnly

if ($RemoveVolumes) {
    Write-Warning 'This removes all eight persistent Tor data volumes.'
    $confirmation = Read-Host 'Type DELETE to confirm volume removal'
    if ($confirmation -cne 'DELETE') {
        Write-Host 'Cancelled. Containers and volumes were not changed.' -ForegroundColor Yellow
        exit 0
    }
    docker compose down --volumes
} else {
    docker compose down
}

if ($LASTEXITCODE -ne 0) { throw 'docker compose down failed.' }
