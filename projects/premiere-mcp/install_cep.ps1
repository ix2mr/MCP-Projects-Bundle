<#
.SYNOPSIS
    Installs the Premiere MCP Bridge CEP extension for the current user and enables Adobe CEP PlayerDebugMode.
#>
$ErrorActionPreference = "Stop"

$src = Join-Path $PSScriptRoot "cep-extension\com.premiere.mcp.bridge"
$destRoot = Join-Path $env:APPDATA "Adobe\CEP\extensions"
$dest = Join-Path $destRoot "com.premiere.mcp.bridge"

New-Item -ItemType Directory -Force -Path $destRoot | Out-Null
if (Test-Path $dest) {
    Remove-Item -Recurse -Force $dest
}
Copy-Item -Recurse -Force $src $dest
Write-Output "Installed CEP extension to: $dest"

foreach ($ver in @("CSXS.9", "CSXS.10", "CSXS.11", "CSXS.12")) {
    $regPath = "HKCU:\Software\Adobe\$ver"
    if (-not (Test-Path $regPath)) {
        New-Item -Path $regPath -Force | Out-Null
    }
    Set-ItemProperty -Path $regPath -Name "PlayerDebugMode" -Value "1" -Type String
}
Write-Output "Enabled CEP PlayerDebugMode=1 for CSXS.9 through CSXS.12."
Write-Output "Next: Open Adobe Premiere Pro -> Window -> Extensions -> Premiere MCP Bridge."
