param(
    [string]$BaseUrl = "http://localhost:3000",
    [switch]$DryRun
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

$manifests = @(
    ".\branches\service\branch.manifest.json",
    ".\branches\process\branch.manifest.json",
    ".\branches\legal\branch.manifest.json",
    ".\branches\product-management\branch.manifest.json",
    ".\branches\product-development\branch.manifest.json",
    ".\branches\sales\branch.manifest.json"
)

foreach ($manifest in $manifests) {
    $args = @(
        ".\scripts\seed_openwebui_branch.py",
        $manifest,
        "--base-url",
        $BaseUrl
    )

    if ($DryRun) {
        $args += "--dry-run"
    }

    Write-Host ""
    Write-Host "Seeding department manifest: $manifest"
    & $Python @args
    if ($LASTEXITCODE -ne 0) {
        exit $LASTEXITCODE
    }
}

Write-Host ""
Write-Host "Department seeding complete."
