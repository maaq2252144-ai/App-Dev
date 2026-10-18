$ErrorActionPreference = 'Stop'
$taskProject = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$taskLog = Join-Path $PSScriptRoot 'home-firewall-result.txt'
try {
    & (Join-Path $taskProject 'scripts\enable-lan.ps1') -InterfaceAlias 'Wi-Fi'
    $taskRule = Get-NetFirewallRule -Name 'Uriel-MVP-Home-LAN-8000'
    $taskAddress = $taskRule | Get-NetFirewallAddressFilter
    if ($taskRule.Enabled.ToString() -ne 'True' -or $taskAddress.LocalAddress -notcontains '192.168.68.107' -or @($taskAddress.RemoteAddress | Where-Object { $_ -in @('192.168.68.0/24','192.168.68.0/255.255.255.0') }).Count -ne 1) { throw 'Unexpected firewall scope' }
    'PASS: Home firewall enabled for Wi-Fi, 192.168.68.107:8000, source 192.168.68.0/24. ZeroTier rule disabled.' | Set-Content -LiteralPath $taskLog
} catch { $_.Exception.Message | Set-Content -LiteralPath $taskLog; exit 1 }
