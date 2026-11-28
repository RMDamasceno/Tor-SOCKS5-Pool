param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$ComposeArguments
)

$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
& "$PSScriptRoot\check-deps.ps1" -DockerOnly

if (-not $ComposeArguments -or $ComposeArguments.Count -eq 0) {
    docker compose logs --follow
} else {
    docker compose logs @ComposeArguments
}

if ($LASTEXITCODE -ne 0) { throw 'docker compose logs failed.' }
