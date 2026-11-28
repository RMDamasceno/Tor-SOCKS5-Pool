$ErrorActionPreference = 'Stop'

Write-Host 'Checking dispatcher readiness...'
$ready = Invoke-RestMethod 'http://127.0.0.1:9080/readyz' -TimeoutSec 5
if (-not $ready.ready) { throw 'No Tor backend is ready.' }

Write-Host 'Checking SOCKS5 egress through Tor...'
$response = curl.exe --silent --show-error --fail --socks5-hostname 127.0.0.1:9050 https://check.torproject.org/api/ip
if ($LASTEXITCODE -ne 0) { throw 'SOCKS5 request failed.' }
$result = $response | ConvertFrom-Json
if (-not $result.IsTor) { throw 'The request did not exit through a Tor relay.' }

Write-Host "Tor exit IP: $($result.IP)" -ForegroundColor Green
Write-Host 'All checks passed.' -ForegroundColor Green
