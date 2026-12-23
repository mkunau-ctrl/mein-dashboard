# Legt zwei Windows-Aufgaben an (nur Benutzerebene, keine Adminrechte):
#   MeinDashboard-ObsidianSync   alle 15 Minuten: Wissen abgleichen + Akquise/Firmen + Akquise/Gespraeche exportieren
#   MeinDashboard-Telegram       beim Anmelden: Telegram-Bruecke starten
# Aufruf aus dem Ordner, in dem .env und node_modules liegen (z. B. mein-dashboard-main):
#   powershell -ExecutionPolicy Bypass -File automatisierung\aufgaben-registrieren.ps1 [-WhatIf]
# Entfernen: Unregister-ScheduledTask -TaskName "MeinDashboard-ObsidianSync" -Confirm:$false (ebenso ...-Telegram)
[CmdletBinding(SupportsShouldProcess)]
param()
$ErrorActionPreference = 'Stop'
$basis = Split-Path -Parent $PSScriptRoot
$node = (Get-Command node).Source
if (-not (Test-Path (Join-Path $basis 'automatisierung\.env'))) { throw "automatisierung\.env fehlt in $basis" }

$syncBefehl = "Set-Location '$basis'; & '$node' automatisierung\obsidian-sync.mjs; & '$node' automatisierung\obsidian-kunden.mjs"
$syncAktion = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -WindowStyle Hidden -Command `"$syncBefehl`""
$syncTrigger = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 15)
$einst = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 10)

$tgBefehl = "Set-Location '$basis'; & '$node' automatisierung\telegram-bruecke\bruecke.mjs"
$tgAktion = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -WindowStyle Hidden -Command `"$tgBefehl`""
$tgTrigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME
$tgEinst = New-ScheduledTaskSettingsSet -StartWhenAvailable -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)

if ($PSCmdlet.ShouldProcess('MeinDashboard-ObsidianSync', 'Aufgabe anlegen')) {
  Register-ScheduledTask -TaskName 'MeinDashboard-ObsidianSync' -Action $syncAktion -Trigger $syncTrigger -Settings $einst -Force | Out-Null
}
if ($PSCmdlet.ShouldProcess('MeinDashboard-Telegram', 'Aufgabe anlegen')) {
  Register-ScheduledTask -TaskName 'MeinDashboard-Telegram' -Action $tgAktion -Trigger $tgTrigger -Settings $tgEinst -Force | Out-Null
}
# Versand-Dienst fuer E-Mails (Termin-Mail mit Meet-Link): nur anlegen, wenn Google eingerichtet ist.
if (Select-String -Path (Join-Path $basis 'automatisierung\.env') -Pattern '^GOOGLE_REFRESH_TOKEN=.+' -Quiet) {
  $mailBefehl = "Set-Location '$basis'; & '$node' automatisierung\mail-senden.mjs"
  $mailAktion = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -WindowStyle Hidden -Command `"$mailBefehl`""
  # Auch im Akkubetrieb laufen lassen, sonst bleiben Mails liegen, sobald der Stecker gezogen ist.
  $mailEinst = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -RestartCount 3 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)
  if ($PSCmdlet.ShouldProcess('MeinDashboard-MailSenden', 'Aufgabe anlegen')) {
    Register-ScheduledTask -TaskName 'MeinDashboard-MailSenden' -Action $mailAktion -Trigger $tgTrigger -Settings $mailEinst -Force | Out-Null
  }
}
Write-Host "Fertig. Basis: $basis"
