param(
    [switch]$StopDatabase
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

function Get-EnvValue {
    param([string]$Key, [string]$DefaultValue)
    if (-not (Test-Path ".env")) { return $DefaultValue }
    $line = Get-Content ".env" | Where-Object { $_ -match "^$([regex]::Escape($Key))=" } | Select-Object -First 1
    if (-not $line) { return $DefaultValue }
    return (($line -split "=", 2)[1]).Trim()
}

function Stop-CompanyMemoryProcess {
    param([int]$ProcessId)
    $processInfo = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction SilentlyContinue
    if (-not $processInfo) { return $false }
    $commandLine = $processInfo.CommandLine
    if ($commandLine -notmatch "company_memory_api\.main:app|company-memory") {
        Write-Warning "Refusing to stop PID $ProcessId because it does not look like Company Memory."
        return $false
    }
    Stop-Process -Id $ProcessId -Force
    Write-Host "Stopped Company Memory API PID $ProcessId."
    return $true
}

$pidFile = Join-Path $Root "logs\company-memory-api.pid"
if (Test-Path $pidFile) {
    $pidValue = Get-Content $pidFile -ErrorAction SilentlyContinue
    if ($pidValue) {
        Stop-CompanyMemoryProcess -ProcessId ([int]$pidValue) | Out-Null
    }
    Remove-Item $pidFile -Force
} else {
    Write-Host "No Company Memory API PID file found."
}

$port = [int](Get-EnvValue -Key "COMPANY_MEMORY_API_PORT" -DefaultValue "8010")
$listeners = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
foreach ($listener in $listeners) {
    Stop-CompanyMemoryProcess -ProcessId ([int]$listener.OwningProcess) | Out-Null
}

if ($StopDatabase) {
    $docker = Get-Command docker -ErrorAction SilentlyContinue
    if ($docker) {
        docker compose -f .\docker-compose.company-memory.yml down
    } else {
        Write-Warning "Docker was not found; database container could not be stopped."
    }
}
