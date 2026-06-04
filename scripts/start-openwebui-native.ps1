param(
    [string]$VenvPath = ".venv-openwebui",
    [int]$Port = 3000,
    [string]$HostAddress = "0.0.0.0",
    [string]$CorsAllowOrigin = "auto"
)

$ErrorActionPreference = "Stop"
$Root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $Root

$OpenWebUI = Resolve-Path (Join-Path $VenvPath "Scripts\open-webui.exe") -ErrorAction SilentlyContinue
if (-not $OpenWebUI) {
    throw "Open WebUI native venv was not found. Run .\scripts\install-openwebui-native.ps1 first."
}

if (-not (Test-Path ".env")) {
    $secret = ([guid]::NewGuid().ToString("N") + [guid]::NewGuid().ToString("N"))
    (Get-Content ".env.example") -replace "replace-with-a-long-random-secret", $secret | Set-Content ".env" -Encoding UTF8
    Write-Host "Created local .env with a generated WEBUI_SECRET_KEY."
}

$envValues = Get-Content ".env" | Where-Object { $_ -and ($_ -notmatch "^\s*#") -and ($_ -match "=") }
foreach ($line in $envValues) {
    $parts = $line -split "=", 2
    [Environment]::SetEnvironmentVariable($parts[0].Trim(), $parts[1].Trim(), "Process")
}

$env:OLLAMA_BASE_URL = "http://localhost:11434"
$env:DATA_DIR = (Join-Path $Root "openwebui-data")
$env:PORT = "$Port"
$env:USER_AGENT = "ServiceAIPilot/0.1"
$env:ENABLE_API_KEYS = "true"
$env:RAG_EMBEDDING_ENGINE = "ollama"
$env:RAG_EMBEDDING_MODEL = "nomic-embed-text"
$env:ENABLE_RAG_HYBRID_SEARCH = "True"

$LanIps = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue |
    Where-Object {
        $_.IPAddress -notlike "127.*" -and
        $_.IPAddress -notlike "169.254.*" -and
        $_.PrefixOrigin -ne "WellKnown" -and
        $_.AddressState -eq "Preferred" -and
        $_.InterfaceAlias -notmatch "Loopback|vEthernet|Docker|WSL"
    } |
    Select-Object -ExpandProperty IPAddress -Unique

if ($CorsAllowOrigin -eq "auto") {
    $origins = @(
        "http://localhost:$Port",
        "http://127.0.0.1:$Port",
        "http://$env:COMPUTERNAME`:$Port"
    )
    foreach ($ip in $LanIps) {
        $origins += "http://$ip`:$Port"
    }
    $env:CORS_ALLOW_ORIGIN = ($origins | Select-Object -Unique) -join ";"
} else {
    $env:CORS_ALLOW_ORIGIN = $CorsAllowOrigin
}

New-Item -ItemType Directory -Force -Path ".\logs" | Out-Null
$out = (Resolve-Path ".\logs").Path + "\openwebui-native.out.log"
$err = (Resolve-Path ".\logs").Path + "\openwebui-native.err.log"

Write-Host "Starting Open WebUI native server on $HostAddress`:$Port ..."
Start-Process -FilePath $OpenWebUI -ArgumentList @("serve", "--host", "$HostAddress", "--port", "$Port") -WindowStyle Hidden -RedirectStandardOutput $out -RedirectStandardError $err
Start-Sleep -Seconds 8

Write-Host "Open WebUI should be available at http://localhost:$Port"
foreach ($ip in $LanIps) {
    Write-Host "LAN URL: http://$ip`:$Port"
}
Write-Host "If coworkers cannot connect, run .\scripts\allow-openwebui-lan-firewall.ps1 as Administrator."
Write-Host "Logs: logs\openwebui-native.out.log and logs\openwebui-native.err.log"
