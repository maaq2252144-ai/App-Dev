param([string]$InterfaceAlias = 'Wi-Fi', [int]$Port = 8000, [switch]$ZeroTier)
$ErrorActionPreference = 'Stop'
if ($ZeroTier) {
    $adapters = @(Get-NetAdapter | Where-Object { $_.Name -like '*ZeroTier*' -and $_.Status -eq 'Up' })
    if ($adapters.Count -ne 1) { throw 'Connect exactly one intended ZeroTier network before configuring access.' }
    $InterfaceAlias = $adapters[0].Name
}
$projectRoot = Split-Path $PSScriptRoot -Parent
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Uriel Python environment not found.' }
$address = Get-NetIPAddress -AddressFamily IPv4 | Where-Object { $_.InterfaceAlias -eq $InterfaceAlias } |
    Where-Object { $_.AddressState -eq 'Preferred' -and $_.IPAddress -notlike '169.254.*' } |
    Select-Object -First 1
if (-not $address) { throw "No active IPv4 address found for $InterfaceAlias." }
$octets = ([Net.IPAddress]::Parse($address.IPAddress)).GetAddressBytes()
$private = $octets[0] -eq 10 -or ($octets[0] -eq 172 -and $octets[1] -ge 16 -and $octets[1] -le 31) -or ($octets[0] -eq 192 -and $octets[1] -eq 168)
if (-not $private) { throw 'Only a private home-network IPv4 address may be enabled by this helper.' }
$network = for ($i = 0; $i -lt 4; $i++) {
    $bits = [Math]::Max(0, [Math]::Min(8, $address.PrefixLength - 8 * $i))
    $mask = if ($bits -eq 0) { 0 } else { 256 - [Math]::Pow(2, 8 - $bits) }
    [int]$octets[$i] -band [int]$mask
}
$subnet = ($network -join '.') + '/' + $address.PrefixLength
$runtime = (& $python -c 'import sys; print(sys._base_executable)').Trim()
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $runtime)) { throw 'Could not identify Uriel Python runtime.' }
$ruleName = if ($ZeroTier) { 'Uriel-MVP-ZeroTier-' + $Port } else { 'Uriel-MVP-Home-LAN-' + $Port }
$ruleLabel = if ($ZeroTier) { 'ZeroTier network' } else { 'home network' }
# NetSecurity resolves interface aliases as wildcard patterns. ZeroTier's normal
# bracketed network ID must be escaped to match the literal adapter name.
$firewallAlias = [System.Management.Automation.WildcardPattern]::Escape($InterfaceAlias)
$existing = Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue
if ($existing) {
    Set-NetFirewallRule -Name $ruleName -Enabled True -Direction Inbound -Action Allow -Profile Any -Protocol TCP -LocalPort $Port -LocalAddress $address.IPAddress -RemoteAddress $subnet -Program $runtime -InterfaceAlias $firewallAlias -EdgeTraversalPolicy Block | Out-Null
} else {
    New-NetFirewallRule -Name $ruleName -DisplayName "Uriel MVP - $ruleLabel TCP $Port" -Enabled True -Direction Inbound -Action Allow -Profile Any -Protocol TCP -LocalPort $Port -LocalAddress $address.IPAddress -RemoteAddress $subnet -Program $runtime -InterfaceAlias $firewallAlias -EdgeTraversalPolicy Block | Out-Null
}
if ($ZeroTier) {
    Get-NetFirewallRule -Name ('Uriel-MVP-Home-LAN-' + $Port) -ErrorAction SilentlyContinue | Disable-NetFirewallRule | Out-Null
} else {
    Get-NetFirewallRule -Name ('Uriel-MVP-ZeroTier-' + $Port) -ErrorAction SilentlyContinue | Disable-NetFirewallRule | Out-Null
}
Write-Host "Uriel firewall access enabled: http://$($address.IPAddress):$Port"
Write-Host "Restricted to $InterfaceAlias, source subnet $subnet, TCP $Port, and Uriel's Python runtime."
Write-Host 'The network category and other firewall rules were not changed.'
