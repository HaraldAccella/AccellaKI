param(
    [string]$VenvPath = ".venv-openwebui"
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

function Get-Python {
    try {
        python --version *> $null
        if ($LASTEXITCODE -eq 0) {
            return (Get-Command python).Source
        }
    } catch {}

    $candidate = [Environment]::ExpandEnvironmentVariables("%LOCALAPPDATA%\Programs\Python\Python312\python.exe")
    if (Test-Path $candidate) {
        return $candidate
    }

    return $null
}

$Python = Get-Python
if (-not $Python) {
    throw "Python is not installed. Run .\scripts\install-prereqs.ps1 first."
}

if (-not (Test-Path $VenvPath)) {
    Write-Host "Creating Open WebUI virtual environment at $VenvPath..."
    & $Python -m venv $VenvPath
}

$VenvPython = Resolve-Path (Join-Path $VenvPath "Scripts\python.exe")
Write-Host "Upgrading pip..."
& $VenvPython -m pip install --upgrade pip

Write-Host "Installing Open WebUI into $VenvPath..."
& $VenvPython -m pip install open-webui

Write-Host "Open WebUI native installation complete."
Write-Host "Start it with: powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-openwebui-native.ps1"

