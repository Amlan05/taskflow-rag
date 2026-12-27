# Registers a Windows scheduled task that emails due "My Notes" reminders every day at 20:00 (IST).
# If the PC is asleep it wakes up for it; if it was off, the task runs as soon as the PC is back on
# Reminders whose day has already passed are marked Missed, not sent.
# Usage (PowerShell):  .\scripts\schedule_reminders.ps1            -> 20:00 daily
#                      .\scripts\schedule_reminders.ps1 -At 19:30  -> custom time (also set REMINDER_HOUR in .env)
param([string]$At = "20:00")

$dir = Split-Path -Parent $PSScriptRoot  # project folder
$python = (Get-Command python).Source
$action = New-ScheduledTaskAction -Execute $python -Argument "run.py --send-reminders" -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -Daily -At $At
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -WakeToRun -RunOnlyIfNetworkAvailable `
    -ExecutionTimeLimit (New-TimeSpan -Minutes 15)
Register-ScheduledTask -TaskName "JobHuntReminders" -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
Write-Host "Scheduled 'JobHuntReminders' daily at $At (runs: $python run.py --send-reminders in $dir)."
Write-Host "Remove with: Unregister-ScheduledTask -TaskName JobHuntReminders -Confirm:`$false"
