$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
& "$PSScriptRoot\check-deps.ps1"

Write-Host 'Checking Dispatcher readiness...'
$ready = Invoke-RestMethod 'http://127.0.0.1:9080/readyz' -TimeoutSec 5
if (-not $ready.ready) { throw 'No Tor backend is ready.' }

Write-Host 'Checking HTTPS egress through SOCKS5/Tor...'
$response = & curl.exe --silent --show-error --fail --proxy 'socks5h://127.0.0.1:9050' 'https://check.torproject.org/api/ip'
if ($LASTEXITCODE -ne 0) { throw 'SOCKS5 HTTPS request failed.' }

$result = $response | ConvertFrom-Json
if (-not $result.IsTor) { throw 'The request was not identified as exiting through Tor.' }

Write-Host "Tor exit IP observed: $($result.IP)" -ForegroundColor Green
Write-Host 'Egress validation passed.' -ForegroundColor Green
