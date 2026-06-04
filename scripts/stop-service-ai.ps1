$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

$Docker = (Get-Command docker -ErrorAction SilentlyContinue).Source
if (-not $Docker) {
    $candidate = [Environment]::ExpandEnvironmentVariables("%ProgramFiles%\Docker\Docker\resources\bin\docker.exe")
    if (Test-Path $candidate) {
        $Docker = $candidate
    }
}
if (-not $Docker) {
    throw "Docker is not installed or not on PATH."
}

& $Docker compose -f docker-compose.openwebui.yml down
Write-Host "Stopped Service AI Open WebUI container."
