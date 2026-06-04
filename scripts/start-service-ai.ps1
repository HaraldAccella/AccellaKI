param(
    [string]$ChatModel = "qwen3:8b",
    [string]$EmbeddingModel = "nomic-embed-text",
    [switch]$SkipModelPull
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

function Test-Command {
    param([string]$Name)
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

function Get-ToolPath {
    param(
        [string]$Name,
        [string[]]$Candidates
    )

    $command = Get-Command $Name -ErrorAction SilentlyContinue
    if ($command -and $command.Source) {
        return $command.Source
    }

    foreach ($candidate in $Candidates) {
        $expanded = [Environment]::ExpandEnvironmentVariables($candidate)
        if (Test-Path $expanded) {
            return $expanded
        }
    }

    return $null
}

function Test-Ollama {
    try {
        Invoke-RestMethod -Uri "http://localhost:11434/api/tags" -TimeoutSec 3 | Out-Null
        return $true
    } catch {
        return $false
    }
}

function Get-LanIps {
    Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object {
            $_.IPAddress -notlike "127.*" -and
            $_.IPAddress -notlike "169.254.*" -and
            $_.PrefixOrigin -ne "WellKnown" -and
            $_.AddressState -eq "Preferred" -and
            $_.InterfaceAlias -notmatch "Loopback|vEthernet|Docker|WSL"
        } |
        Select-Object -ExpandProperty IPAddress -Unique
}

$Ollama = Get-ToolPath -Name "ollama" -Candidates @(
    "%LOCALAPPDATA%\Programs\Ollama\ollama.exe",
    "%ProgramFiles%\Ollama\ollama.exe"
)
$Docker = Get-ToolPath -Name "docker" -Candidates @(
    "%ProgramFiles%\Docker\Docker\resources\bin\docker.exe"
)

if (-not $Ollama) {
    throw "Ollama is not installed or not on PATH. Run .\scripts\install-prereqs.ps1 first."
}

if (-not (Test-Ollama)) {
    Write-Host "Starting Ollama server..."
    Start-Process -FilePath $Ollama -ArgumentList "serve" -WindowStyle Hidden
    Start-Sleep -Seconds 5
}

if (-not (Test-Ollama)) {
    throw "Ollama did not respond on http://localhost:11434. Open Ollama manually and rerun this script."
}

if (-not $SkipModelPull) {
    Write-Host "Pulling chat model: $ChatModel"
    & $Ollama pull $ChatModel
    Write-Host "Pulling embedding model: $EmbeddingModel"
    & $Ollama pull $EmbeddingModel
}

if (-not (Test-Path ".env")) {
    $secret = ([guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N"))
    (Get-Content ".env.example") -replace "replace-with-a-long-random-secret", $secret | Set-Content ".env" -Encoding UTF8
    Write-Host "Created local .env with a generated WEBUI_SECRET_KEY."
}

if (-not $Docker) {
    throw "Docker is not installed or not on PATH. Run .\scripts\install-prereqs.ps1 first, then start Docker Desktop."
}

Write-Host "Starting Open WebUI..."
& $Docker compose -f docker-compose.openwebui.yml up -d

Write-Host ""
Write-Host "Service AI Pilot is starting."
Write-Host "Open WebUI: http://localhost:3000"
foreach ($ip in (Get-LanIps)) {
    Write-Host "LAN URL:    http://$ip`:3000"
}
Write-Host "Ollama:     http://localhost:11434"
Write-Host ""
Write-Host "If coworkers cannot connect, run .\scripts\allow-openwebui-lan-firewall.ps1 as Administrator."
Write-Host "In Open WebUI, create Knowledge 'Service AI Pilot' and import only memory\approved_knowledge."
