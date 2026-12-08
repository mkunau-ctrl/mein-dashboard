param([string]$Adresse, [switch]$Probe)
# Wird von schnelltaste.ps1 bei Doppel-Alt-Gr gestartet: Aufnahme starten (falls sie nicht schon laeuft) und das
# Dashboard auf der Rueckruf-Seite oeffnen. Die Aufnahme laeuft ueber denselben Weg wie der Knopf im Dashboard.
$Ordner = Split-Path -Parent $MyInvocation.MyCommand.Path
$AppDaten = Join-Path $env:APPDATA 'gespraechs-rekorder'
$TokenDatei = Join-Path $AppDaten 'link-token.txt'
if ($Adresse -ne 'https://portal-start.vercel.app/dashboard/#/akquise/rueckruf') { return }
if ($Probe) { Set-Content -Path (Join-Path $AppDaten 'schnelltaste-probe.txt') -Value (Get-Date).ToString('o'); return }
if (Test-Path $TokenDatei) {
    $t = (Get-Content -Path $TokenDatei -Raw).Trim().ToLower()
    if ($t -match '^[0-9a-f]{32}$') {
        # handler.ps1 startet den Assistenten (falls noetig) und den Rekorder; laeuft die Aufnahme schon, wird start ignoriert.
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $Ordner 'handler.ps1') ("gespraech-rekorder://start?t=" + $t) | Out-Null
    }
}
[Media.SystemSounds]::Asterisk.Play()
Start-Process $Adresse
