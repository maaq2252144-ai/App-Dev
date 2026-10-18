param([int]$Port = 8000)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path $PSScriptRoot -Parent
$pythonExe = Join-Path $projectRoot '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $pythonExe)) {
    throw 'Create a Python virtual environment and install requirements.txt first. See README.md.'
}
$ollamaExe = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'
try { Invoke-RestMethod 'http://127.0.0.1:11434/api/tags' -TimeoutSec 2 | Out-Null }
catch {
    if (Test-Path -LiteralPath $ollamaExe) {
        Start-Process -FilePath $ollamaExe -ArgumentList 'serve' -WindowStyle Hidden
    }
}
Push-Location $projectRoot
try {
    Write-Host "Uriel: http://127.0.0.1:$Port (Ctrl+C to stop)"
    & $pythonExe -m uvicorn uriel.api:app --host 127.0.0.1 --port $Port
} finally { Pop-Location }
