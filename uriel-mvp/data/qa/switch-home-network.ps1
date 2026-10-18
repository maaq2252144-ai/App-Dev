$ErrorActionPreference = 'Stop'
$taskProject = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$taskRoot = Split-Path -Parent $taskProject
$taskLauncher = Join-Path $taskRoot 'Uriel.exe'
$taskUpdate = Join-Path $taskRoot 'Uriel-LAN-update.exe'
$taskProcesses = @(Get-Process Uriel -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $taskLauncher })
if ($taskProcesses.Count -gt 1) { throw 'Multiple launchers found; no process stopped.' }
if ($taskProcesses.Count -eq 1) {
$taskWorkspace = Invoke-RestMethod 'http://10.168.174.192:8000/api/workspace'
if (@($taskWorkspace.cases | ForEach-Object { $_.queue } | Where-Object { $_.status -in @('queued','processing') }).Count) { throw 'Wait for active comparisons before switching.' }
# Closing the launcher's stdin pipe requests graceful shutdown in desktop_server.py.
$taskProcess = $taskProcesses[0]
Stop-Process -Id $taskProcess.Id
$taskProcess.WaitForExit()
for ($taskAttempt=0; $taskAttempt -lt 30; $taskAttempt++) {
    try { Invoke-WebRequest -UseBasicParsing 'http://10.168.174.192:8000/openapi.json' -TimeoutSec 1 | Out-Null }
    catch { break }
    Start-Sleep -Milliseconds 500
}
}
if (@(Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue).Count) { throw 'Port 8000 is still occupied; no replacement server started.' }
Copy-Item -LiteralPath $taskUpdate -Destination $taskLauncher -Force
Start-Process -FilePath $taskLauncher -WorkingDirectory $taskRoot -WindowStyle Hidden
Write-Output 'Installed the tested LAN launcher and started Uriel on the home network.'
