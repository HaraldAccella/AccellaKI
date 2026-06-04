param(
    [switch]$SkipDocker,
    [switch]$SkipPython,
    [switch]$SkipGit,
    [switch]$SkipOllama
)

$ErrorActionPreference = "Stop"

function Test-Command {
    param([string]$Name)
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

function Test-Executable {
    param(
        [string]$Name,
        [string[]]$Args = @("--version")
    )

    if (-not (Test-Command $Name)) {
        return $false
    }

    try {
        & $Name @Args *> $null
        return ($LASTEXITCODE -eq 0)
    } catch {
        return $false
    }
}

function Install-WingetPackage {
    param(
        [string]$Id,
        [string]$Name
    )

    Write-Host "Installing $Name ($Id) with winget..."
    winget install --id $Id -e --accept-package-agreements --accept-source-agreements
}

if (-not (Test-Command winget)) {
    throw "winget is required. Install App Installer from Microsoft Store, then rerun this script."
}

Write-Host "Checking WSL2..."
if (Test-Command wsl) {
    $job = Start-Job -ScriptBlock { wsl --status 2>&1 }
    if (Wait-Job $job -Timeout 20) {
        Receive-Job $job | Out-Host
    } else {
        Stop-Job $job
        Write-Host "WSL status did not return within 20 seconds. Docker Desktop may repair this after installation."
    }
    Remove-Job $job -Force
} else {
    Write-Host "WSL command not found. Attempting WSL installation/repair. A reboot may be required."
    wsl --install --no-distribution
}

if (-not $SkipGit -and -not (Test-Executable git)) {
    Install-WingetPackage -Id "Git.Git" -Name "Git"
}

if (-not $SkipPython -and -not (Test-Executable python)) {
    Install-WingetPackage -Id "Python.Python.3.12" -Name "Python 3.12"
}

if (-not $SkipDocker -and -not (Test-Executable docker)) {
    Install-WingetPackage -Id "Docker.DockerDesktop" -Name "Docker Desktop"
}

if (-not $SkipOllama -and -not (Test-Executable ollama)) {
    Install-WingetPackage -Id "Ollama.Ollama" -Name "Ollama"
}

Write-Host ""
Write-Host "Prerequisite installation requested."
Write-Host "Next steps:"
Write-Host "1. Reboot if Windows or Docker Desktop asks for it."
Write-Host "2. Open Docker Desktop once and enable WSL2 backend."
Write-Host "3. Rerun: .\scripts\start-service-ai.ps1"
