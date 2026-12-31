# Starts the SAIL MIS servers automatically 10 minutes after Windows starts,
# with no window and without anyone having to sign in.
#
# Run once, in PowerShell opened with "Run as administrator", signed in as the
# user whose profile holds Python and Playwright's Chromium:
#   powershell -ExecutionPolicy Bypass -File C:\opr-mis1\install-autostart.ps1
# Remove:       ... -File C:\opr-mis1\install-autostart.ps1 -Remove
# Restart now:  Start-ScheduledTask 'SAIL MIS Autostart'   (as administrator)
#
# Also turns off Windows Fast Startup: with it on, "Shut down" + power on
# resumes a saved Windows instead of starting it, so the task may not run.
param([switch]$Remove)
$ErrorActionPreference = 'Stop'
$name = 'SAIL MIS Autostart'

$me = [Security.Principal.WindowsIdentity]::GetCurrent()
if (-not ([Security.Principal.WindowsPrincipal]$me).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    throw 'Open PowerShell with "Run as administrator" and run this again.'
}
if ($Remove) {
    Unregister-ScheduledTask -TaskName $name -Confirm:$false
    Write-Host "Removed '$name'. Fast Startup is left off; turn it on in Power Options if wanted."
    return
}

$action = New-ScheduledTaskAction -Execute "$env:SystemRoot\System32\cmd.exe" `
    -Argument "/c `"`"$PSScriptRoot\start-production.bat`" hidden`"" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -AtStartup
$trigger.Delay = 'PT10M'
# S4U = run whether or not the user is signed in, no password stored, no visible window.
$principal = New-ScheduledTaskPrincipal -UserId $me.Name -LogonType S4U -RunLevel Limited
# By default a task does not start on battery, and stops when power is unplugged.
# Priority 4 = normal. The default (7) also means low disk priority, inherited by both
# servers: on a busy disk after boot the backend took 10 minutes to open its port.
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -Priority 4
Register-ScheduledTask -TaskName $name -Action $action -Trigger $trigger -Principal $principal -Settings $settings -Force | Out-Null

Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -Name HiberbootEnabled -Value 0 -Type DWord

Write-Host "Installed '$name': runs as $($me.Name), 10 minutes after Windows starts. Fast Startup is off."
