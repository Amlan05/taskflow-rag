# Registers a Windows scheduled task that runs the job hunt every day.
# Usage (PowerShell):  .\scripts\schedule_daily.ps1            -> 09:00 daily
#                      .\scripts\schedule_daily.ps1 -At 20:30  -> custom time
param([string]$At = "09:00")

$dir = Split-Path -Parent $PSScriptRoot  # project folder
$python = (Get-Command python).Source
$action = New-ScheduledTaskAction -Execute $python -Argument "run.py" -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -Daily -At $At
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -RunOnlyIfNetworkAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 1)
Register-ScheduledTask -TaskName "JobHuntEngine" -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Write-Host "Scheduled 'JobHuntEngine' daily at $At (runs: $python run.py in $dir)."
Write-Host "Remove with: Unregister-ScheduledTask -TaskName JobHuntEngine -Confirm:`$false"
