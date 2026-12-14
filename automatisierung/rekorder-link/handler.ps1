param([string]$Link)
# Wird von Windows aufgerufen, wenn das Dashboard gespraech-rekorder://start oder ://stopp oeffnet.
# Erlaubt sind NUR diese zwei Links; alles andere wird ignoriert (jede Webseite koennte den Link ausloesen).
# Ohne Umlaute im Code (PowerShell 5.1 liest Dateien ohne BOM als ANSI).

$Rekorder = 'C:\Users\PC\Projekte\gespraechs-rekorder\schnell\aufnahme.ps1'
$AppDaten = Join-Path $env:APPDATA 'gespraechs-rekorder'
New-Item -ItemType Directory -Force $AppDaten | Out-Null
$Log = Join-Path $AppDaten 'link-handler.log'

# Zusaetzlich muss der Link das geheime Kuerzel tragen (?t=<32 Hex>), das registrieren.ps1 lokal in
# link-token.txt ablegt. Fremde Webseiten kennen es nicht. Das Kuerzel kommt nie ins Log.
$TokenDatei = Join-Path $AppDaten 'link-token.txt'
$aktion = $null
if ($Link -match '^gespraech-rekorder://(start|stopp)/?\?t=([0-9a-fA-F]{32})$') {
    $gesendet = $Matches[2].ToLower()
    $erwartet = $null
    if (Test-Path $TokenDatei) { $erwartet = (Get-Content -Path $TokenDatei -Raw).Trim().ToLower() }
    if ($erwartet -and $erwartet.Length -eq 32 -and $gesendet -ceq $erwartet) { $aktion = $Matches[1] }
}

if (-not $aktion) {
    $kurz = ($Link -replace '\?.*$', '')
    Add-Content -Path $Log -Value ("{0:yyyy-MM-dd HH:mm:ss} abgelehnt: {1} (Kuerzel fehlt oder falsch)" -f (Get-Date), $kurz) -Encoding UTF8
    return
}
if (-not (Test-Path $Rekorder)) {
    Add-Content -Path $Log -Value ("{0:yyyy-MM-dd HH:mm:ss} Rekorder-Skript fehlt: {1}" -f (Get-Date), $Rekorder) -Encoding UTF8
    return
}

Add-Content -Path $Log -Value ("{0:yyyy-MM-dd HH:mm:ss} {1}" -f (Get-Date), $aktion) -Encoding UTF8
if ($aktion -eq 'start') {
    # Der Assistent soll mithoeren (Recap nach dem Auflegen): laeuft er nicht (Absturz, noch nicht gestartet), jetzt starten.
    # Er liest die Aufnahme von Anfang an, es geht also kein Ton verloren. starten.ps1 startet nichts doppelt.
    $Assistent = Join-Path $PSScriptRoot '..\gespraechs-assistent\starten.ps1'
    if (Test-Path $Assistent) {
        try { & powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File $Assistent | Out-Null } catch { }
    }
}
& powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File $Rekorder -Aktion $aktion
