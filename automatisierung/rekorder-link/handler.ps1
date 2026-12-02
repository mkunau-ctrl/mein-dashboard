param([string]$Link)
# Wird von Windows aufgerufen, wenn das Dashboard gespraech-rekorder://start oder ://stopp oeffnet.
# Erlaubt sind NUR diese zwei Links; alles andere wird ignoriert (jede Webseite koennte den Link ausloesen).
# Ohne Umlaute im Code (PowerShell 5.1 liest Dateien ohne BOM als ANSI).

$Rekorder = 'C:\Users\PC\Projekte\gespraechs-rekorder\schnell\aufnahme.ps1'
$AppDaten = Join-Path $env:APPDATA 'gespraechs-rekorder'
New-Item -ItemType Directory -Force $AppDaten | Out-Null
$Log = Join-Path $AppDaten 'link-handler.log'

$aktion = $null
if ($Link -match '^gespraech-rekorder://(start|stopp)/?$') { $aktion = $Matches[1] }

if (-not $aktion) {
    Add-Content -Path $Log -Value ("{0:yyyy-MM-dd HH:mm:ss} abgelehnt: {1}" -f (Get-Date), $Link) -Encoding UTF8
    return
}
if (-not (Test-Path $Rekorder)) {
    Add-Content -Path $Log -Value ("{0:yyyy-MM-dd HH:mm:ss} Rekorder-Skript fehlt: {1}" -f (Get-Date), $Rekorder) -Encoding UTF8
    return
}

Add-Content -Path $Log -Value ("{0:yyyy-MM-dd HH:mm:ss} {1}" -f (Get-Date), $aktion) -Encoding UTF8
& powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File $Rekorder -Aktion $aktion
