$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

$Python = $null
try {
    python --version *> $null
    if ($LASTEXITCODE -eq 0) {
        $Python = (Get-Command python).Source
    }
} catch {}

if (-not $Python) {
    $candidate = [Environment]::ExpandEnvironmentVariables("%LOCALAPPDATA%\Programs\Python\Python312\python.exe")
    if (Test-Path $candidate) {
        $Python = $candidate
    }
}

if (-not $Python) {
    throw "Python is not installed or not on PATH. Run .\scripts\install-prereqs.ps1 first."
}

& $Python -m unittest discover -s tests -v
& $Python .\scripts\validate_knowledge.py .\memory\approved_knowledge
