param(
    [string]$DatabasePath = ".\openwebui-data\webui.db",
    [string[]]$ModelIds = @(),
    [string]$OllamaBaseUrl = "http://localhost:11434"
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

$Python = Join-Path $env:LOCALAPPDATA "Programs\Python\Python312\python.exe"
if (-not (Test-Path $Python)) {
    $PythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if (-not $PythonCommand) {
        throw "Python was not found. Install Python or open a fresh terminal after installation."
    }
    $Python = $PythonCommand.Source
}

if (-not (Test-Path $DatabasePath)) {
    throw "Open WebUI database was not found at $DatabasePath."
}

$resolvedDb = (Resolve-Path $DatabasePath).Path
$scriptArgs = @(
    ".\scripts\share_openwebui_local_models.py",
    "--db",
    $resolvedDb,
    "--ollama-url",
    $OllamaBaseUrl
)

if ($ModelIds.Count -eq 0) {
    $scriptArgs += "--all-chat-models"
} else {
    foreach ($modelId in $ModelIds) {
        $scriptArgs += @("--model", $modelId)
    }
}

& $Python @scriptArgs
