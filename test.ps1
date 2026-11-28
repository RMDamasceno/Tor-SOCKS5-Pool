param(
    [switch]$NoBuild
)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
& "$PSScriptRoot\check-deps.ps1" -DockerOnly

if (-not (Test-Path '.env')) {
    & "$PSScriptRoot\setup.ps1"
}

if (-not $NoBuild) {
    docker compose build dispatcher
    if ($LASTEXITCODE -ne 0) { throw 'Dispatcher image build failed.' }
}

docker compose run --rm --no-deps dispatcher python -m unittest discover -s /app/tests -v
if ($LASTEXITCODE -ne 0) { throw 'Unit tests failed.' }
