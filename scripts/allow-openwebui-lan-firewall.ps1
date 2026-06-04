param(
    [int]$Port = 3000,
    [string]$RuleName = "Service AI Open WebUI LAN",
    [string[]]$Profiles = @("Private", "Domain")
)

$ErrorActionPreference = "Stop"

$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run this script from PowerShell as Administrator so Windows Firewall can be updated."
}

$existing = Get-NetFirewallRule -DisplayName $RuleName -ErrorAction SilentlyContinue

if ($existing) {
    Set-NetFirewallRule -DisplayName $RuleName -Enabled True -Direction Inbound -Action Allow -Profile $Profiles
    $existing | Get-NetFirewallPortFilter | Set-NetFirewallPortFilter -Protocol TCP -LocalPort $Port
    Write-Host "Updated firewall rule '$RuleName' for TCP port $Port on profiles: $($Profiles -join ', ')."
} else {
    New-NetFirewallRule `
        -DisplayName $RuleName `
        -Direction Inbound `
        -Action Allow `
        -Protocol TCP `
        -LocalPort $Port `
        -Profile $Profiles `
        | Out-Null

    Write-Host "Created firewall rule '$RuleName' for TCP port $Port on profiles: $($Profiles -join ', ')."
}

Write-Host "This does not open Open WebUI to the internet by itself; it only allows inbound LAN traffic on matching Windows network profiles."
