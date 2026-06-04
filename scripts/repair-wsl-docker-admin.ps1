# Run this from an elevated PowerShell window.

$ErrorActionPreference = "Stop"

$isAdmin = ([Security.Principal.WindowsPrincipal] [Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole(
    [Security.Principal.WindowsBuiltInRole]::Administrator
)
if (-not $isAdmin) {
    throw "This script must be run from an elevated PowerShell window."
}

Write-Host "Enabling required Windows features..."
Enable-WindowsOptionalFeature -Online -FeatureName Microsoft-Windows-Subsystem-Linux -All -NoRestart
Enable-WindowsOptionalFeature -Online -FeatureName VirtualMachinePlatform -All -NoRestart

Write-Host "Setting WSL2 as default..."
wsl --update
wsl --set-default-version 2

Write-Host "Installing Docker Desktop..."
winget install --id Docker.DockerDesktop -e --accept-package-agreements --accept-source-agreements

Write-Host ""
Write-Host "If Windows asks for a reboot, reboot now."
Write-Host "After reboot, open Docker Desktop once, enable the WSL2 backend, then run:"
Write-Host "  powershell -NoProfile -ExecutionPolicy Bypass -File .\scripts\start-service-ai.ps1"

