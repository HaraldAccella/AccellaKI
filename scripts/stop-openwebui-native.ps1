$ErrorActionPreference = "Stop"

$processes = Get-Process -ErrorAction SilentlyContinue | Where-Object {
    $_.ProcessName -like "open-webui*" -or
    ($_.Path -and $_.Path -like "*.venv-openwebui*")
}

if (-not $processes) {
    Write-Host "No Open WebUI native process found."
    exit 0
}

$processes | Stop-Process -Force
Write-Host "Stopped Open WebUI native process."

