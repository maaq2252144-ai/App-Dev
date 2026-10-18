$ErrorActionPreference = 'Stop'
$log = Join-Path $PSScriptRoot 'zerotier-firewall-result.txt'
try {
    $helper = Join-Path $PSScriptRoot '..\..\scripts\enable-lan.ps1'
    & $helper -ZeroTier *>&1 | Out-File -LiteralPath $log -Encoding utf8
    exit 0
} catch {
    $_ | Out-String | Out-File -LiteralPath $log -Encoding utf8 -Append
    exit 1
}
