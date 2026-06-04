param(
    [string[]]$Department
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

$venvPython = ".\.venv-company-memory\Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    throw "Company Memory venv was not found. Run .\scripts\start-company-memory.ps1 first."
}

$args = @("-m", "company_memory_api.ingest")
foreach ($dept in $Department) {
    $args += @("--department", $dept)
}

& $venvPython @args
exit $LASTEXITCODE
