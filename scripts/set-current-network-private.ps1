param(
    [string]$InterfaceAlias = ""
)

$ErrorActionPreference = "Stop"

$principal = New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw "Run this script from PowerShell as Administrator so the Windows network profile can be changed."
}

$profiles = Get-NetConnectionProfile
if ($InterfaceAlias) {
    $profiles = $profiles | Where-Object { $_.InterfaceAlias -eq $InterfaceAlias }
} else {
    $profiles = $profiles | Where-Object { $_.IPv4Connectivity -ne "Disconnected" }
}

if (-not $profiles) {
    throw "No matching active network profile was found."
}

foreach ($profile in $profiles) {
    if ($profile.NetworkCategory -eq "DomainAuthenticated") {
        Write-Host "Leaving '$($profile.InterfaceAlias)' as DomainAuthenticated."
        continue
    }

    Set-NetConnectionProfile -InterfaceAlias $profile.InterfaceAlias -NetworkCategory Private
    Write-Host "Set '$($profile.InterfaceAlias)' network category to Private."
}
