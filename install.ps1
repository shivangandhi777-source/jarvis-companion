# Run once in PowerShell (normal user, not admin). Creates a Task Scheduler entry that starts at logon and restarts on failure.
$py = (Get-Command python).Source
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$a = New-ScheduledTaskAction -Execute $py -Argument "-m jarvis_companion" -WorkingDirectory $dir
$t = New-ScheduledTaskTrigger -AtLogOn
$s = New-ScheduledTaskSettingsSet -RestartCount 5 -RestartInterval (New-TimeSpan -Minutes 1) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
Register-ScheduledTask -TaskName "JarvisCompanion" -Action $a -Trigger $t -Settings $s -Force
powercfg /change standby-timeout-ac 0
powercfg /change monitor-timeout-ac 15
Write-Host "Installed. To remove: Unregister-ScheduledTask JarvisCompanion -Confirm:`$false"
