param(
    [string]$VenvPath = ".venv-company-memory",
    [switch]$SkipDatabaseStart
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

function New-SecretValue {
    return ([guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N"))
}

function Get-EnvValue {
    param([string]$Key)
    if (-not (Test-Path ".env")) { return $null }
    $line = Get-Content ".env" | Where-Object { $_ -match "^$([regex]::Escape($Key))=" } | Select-Object -First 1
    if (-not $line) { return $null }
    return (($line -split "=", 2)[1]).Trim()
}

function Set-EnvValue {
    param([string]$Key, [string]$Value)
    $lines = @()
    if (Test-Path ".env") {
        $lines = @(Get-Content ".env")
    }
    $pattern = "^$([regex]::Escape($Key))="
    $updated = $false
    $lines = @($lines | ForEach-Object {
        if ($_ -match $pattern) {
            $updated = $true
            "$Key=$Value"
        } else {
            $_
        }
    })
    if (-not $updated) {
        $lines += "$Key=$Value"
    }
    Set-Content ".env" -Value $lines -Encoding UTF8
    [Environment]::SetEnvironmentVariable($Key, $Value, "Process")
}

function Ensure-EnvValue {
    param([string]$Key, [string]$DefaultValue, [switch]$GenerateWhenPlaceholder)
    $current = Get-EnvValue -Key $Key
    if (-not $current -or ($GenerateWhenPlaceholder -and $current -match "^replace-with-")) {
        Set-EnvValue -Key $Key -Value $DefaultValue
        return $DefaultValue
    }
    [Environment]::SetEnvironmentVariable($Key, $current, "Process")
    return $current
}

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
}

$apiKey = Ensure-EnvValue -Key "COMPANY_MEMORY_API_KEY" -DefaultValue (New-SecretValue) -GenerateWhenPlaceholder
$adminKey = Ensure-EnvValue -Key "COMPANY_MEMORY_ADMIN_API_KEY" -DefaultValue (New-SecretValue) -GenerateWhenPlaceholder
$pgPassword = Ensure-EnvValue -Key "COMPANY_MEMORY_POSTGRES_PASSWORD" -DefaultValue (New-SecretValue) -GenerateWhenPlaceholder
Ensure-EnvValue -Key "COMPANY_MEMORY_POSTGRES_PORT" -DefaultValue "5433" | Out-Null
Ensure-EnvValue -Key "COMPANY_MEMORY_POSTGRES_DB" -DefaultValue "company_memory" | Out-Null
Ensure-EnvValue -Key "COMPANY_MEMORY_POSTGRES_USER" -DefaultValue "company_memory" | Out-Null
Ensure-EnvValue -Key "COMPANY_MEMORY_API_URL" -DefaultValue "http://127.0.0.1:8010" | Out-Null
Ensure-EnvValue -Key "COMPANY_MEMORY_API_HOST" -DefaultValue "127.0.0.1" | Out-Null
Ensure-EnvValue -Key "COMPANY_MEMORY_API_PORT" -DefaultValue "8010" | Out-Null
Ensure-EnvValue -Key "COMPANY_MEMORY_OLLAMA_BASE_URL" -DefaultValue "http://localhost:11434" | Out-Null
Ensure-EnvValue -Key "COMPANY_MEMORY_EMBEDDING_MODEL" -DefaultValue "nomic-embed-text" | Out-Null

$dbUser = Get-EnvValue -Key "COMPANY_MEMORY_POSTGRES_USER"
$dbName = Get-EnvValue -Key "COMPANY_MEMORY_POSTGRES_DB"
$dbPort = Get-EnvValue -Key "COMPANY_MEMORY_POSTGRES_PORT"
$databaseUrl = "postgresql+psycopg://$dbUser`:$pgPassword@127.0.0.1:$dbPort/$dbName`?connect_timeout=3"
Set-EnvValue -Key "COMPANY_MEMORY_DATABASE_URL" -Value $databaseUrl

if (-not $SkipDatabaseStart) {
    $docker = Get-Command docker -ErrorAction SilentlyContinue
    if ($docker) {
        docker compose -f .\docker-compose.company-memory.yml up -d
    } else {
        Write-Warning "Docker was not found. Install/repair Docker Desktop before Postgres+pgvector can start."
    }
}

$python = Get-Command python -ErrorAction SilentlyContinue
if (-not $python) {
    throw "Python was not found on PATH."
}

$venvPython = Join-Path $VenvPath "Scripts\python.exe"
if (-not (Test-Path $venvPython)) {
    & $python.Source -m venv $VenvPath
}

& $venvPython -m pip install --upgrade pip
& $venvPython -m pip install -e .

New-Item -ItemType Directory -Force -Path ".\logs" | Out-Null
$out = (Resolve-Path ".\logs").Path + "\company-memory-api.out.log"
$err = (Resolve-Path ".\logs").Path + "\company-memory-api.err.log"
$pidFile = Join-Path $Root "logs\company-memory-api.pid"

if (Test-Path $pidFile) {
    $existingPid = Get-Content $pidFile -ErrorAction SilentlyContinue
    if ($existingPid) {
        $existing = Get-Process -Id ([int]$existingPid) -ErrorAction SilentlyContinue
        if ($existing) {
            Write-Host "Company Memory API is already running with PID $existingPid."
            exit 0
        }
    }
}

$hostAddress = Get-EnvValue -Key "COMPANY_MEMORY_API_HOST"
$port = Get-EnvValue -Key "COMPANY_MEMORY_API_PORT"
Write-Host "Starting Company Memory API on http://$hostAddress`:$port ..."
$process = Start-Process -FilePath $venvPython -ArgumentList @("-m", "uvicorn", "company_memory_api.main:app", "--host", $hostAddress, "--port", $port) -WindowStyle Hidden -RedirectStandardOutput $out -RedirectStandardError $err -PassThru

Start-Sleep -Seconds 4
$listener = Get-NetTCPConnection -LocalPort ([int]$port) -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
if ($listener) {
    Set-Content $pidFile -Value $listener.OwningProcess -Encoding ASCII
} else {
    Set-Content $pidFile -Value $process.Id -Encoding ASCII
}

Write-Host "Company Memory API URL: http://$hostAddress`:$port"
Write-Host "Health: http://$hostAddress`:$port/health"
Write-Host "Logs: logs\company-memory-api.out.log and logs\company-memory-api.err.log"
