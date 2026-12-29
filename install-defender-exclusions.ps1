# Excludes the MIS app folders and runtimes from Windows Defender real-time
# scanning, which otherwise re-scans node_modules, Chromium and the MySQL data
# files on every access and burns CPU on a small host.
#
# Run once in PowerShell opened as administrator:
#   powershell -ExecutionPolicy Bypass -File C:\opr-mis1\install-defender-exclusions.ps1
# Remove: ... -File C:\opr-mis1\install-defender-exclusions.ps1 -Remove
param([switch]$Remove)
$ErrorActionPreference = 'Stop'

$me = [Security.Principal.WindowsIdentity]::GetCurrent()
if (-not ([Security.Principal.WindowsPrincipal]$me).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Open PowerShell with "Run as administrator" and run this again.'
}

$paths = @($PSScriptRoot, 'C:\mysql', "$env:LOCALAPPDATA\ms-playwright")
$procs = @('node.exe', 'python.exe', 'mysqld.exe')

if ($Remove) {
    Remove-MpPreference -ExclusionPath $paths -ExclusionProcess $procs
    Write-Host 'Defender exclusions removed.'
    return
}
Add-MpPreference -ExclusionPath $paths -ExclusionProcess $procs
Write-Host 'Defender exclusions added for:'
$paths + $procs | ForEach-Object { Write-Host "  $_" }
