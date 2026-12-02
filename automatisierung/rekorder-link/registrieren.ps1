param([switch]$Entfernen, [switch]$NeuesKuerzel)
# Meldet gespraech-rekorder:// fuer den aktuellen Windows-Benutzer an (nur HKCU, keine Admin-Rechte).
# Aufruf: powershell -NoProfile -ExecutionPolicy Bypass -File registrieren.ps1
# Wieder entfernen: ... -File registrieren.ps1 -Entfernen

$Schluessel = 'HKCU:\Software\Classes\gespraech-rekorder'
if ($Entfernen) {
    Remove-Item -Path $Schluessel -Recurse -Force -ErrorAction SilentlyContinue
    Write-Output 'gespraech-rekorder:// entfernt.'
    return
}

# Geheimes Kuerzel einmal erzeugen und lokal ablegen (bleibt bei erneutem Aufruf gleich).
# Mit -NeuesKuerzel wird ein neues erzeugt. Es landet in der Zwischenablage, damit Mark es im Dashboard einfuegt.
$AppDaten = Join-Path $env:APPDATA 'gespraechs-rekorder'
New-Item -ItemType Directory -Force $AppDaten | Out-Null
$TokenDatei = Join-Path $AppDaten 'link-token.txt'
if ($NeuesKuerzel -or -not (Test-Path $TokenDatei)) {
    $bytes = New-Object byte[] 16
    [Security.Cryptography.RandomNumberGenerator]::Create().GetBytes($bytes)
    $token = -join ($bytes | ForEach-Object { $_.ToString('x2') })
    [IO.File]::WriteAllText($TokenDatei, $token, (New-Object Text.UTF8Encoding $false))
}
$token = (Get-Content -Path $TokenDatei -Raw).Trim()
Set-Clipboard -Value $token
Write-Output "Kuerzel liegt in der Zwischenablage (und in $TokenDatei). Im Dashboard beim ersten Klick auf 'Aufnahme starten' einfuegen."

$Handler = Join-Path $PSScriptRoot 'handler.ps1'
$Befehl = 'powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $Handler + '" "%1"'

New-Item -Path $Schluessel -Force | Out-Null
Set-ItemProperty -Path $Schluessel -Name '(default)' -Value 'URL:Gespraechs-Rekorder'
New-ItemProperty -Path $Schluessel -Name 'URL Protocol' -Value '' -PropertyType String -Force | Out-Null
New-Item -Path "$Schluessel\shell\open\command" -Force | Out-Null
Set-ItemProperty -Path "$Schluessel\shell\open\command" -Name '(default)' -Value $Befehl
Write-Output "gespraech-rekorder:// angemeldet -> $Befehl"
