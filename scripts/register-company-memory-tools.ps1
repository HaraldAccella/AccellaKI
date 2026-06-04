param(
    [string]$BaseUrl = "http://localhost:3000",
    [string]$ApiUrl = "http://127.0.0.1:8010",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

$venvPython = ".\.venv-company-memory\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    $candidate = Get-Command python -ErrorAction SilentlyContinue
    if (-not $candidate) {
        throw "Python was not found. Run .\scripts\start-company-memory.ps1 first."
    }
    $venvPython = $candidate.Source
}

$args = @(
    ".\scripts\register_company_memory_tools.py",
    "--base-url",
    $BaseUrl,
    "--api-url",
    $ApiUrl
)

if ($DryRun) {
    $args += "--dry-run"
}

& $venvPython @args
exit $LASTEXITCODE
