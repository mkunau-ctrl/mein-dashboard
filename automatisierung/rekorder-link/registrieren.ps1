param([switch]$Entfernen)
# Meldet gespraech-rekorder:// fuer den aktuellen Windows-Benutzer an (nur HKCU, keine Admin-Rechte).
# Aufruf: powershell -NoProfile -ExecutionPolicy Bypass -File registrieren.ps1
# Wieder entfernen: ... -File registrieren.ps1 -Entfernen

$Schluessel = 'HKCU:\Software\Classes\gespraech-rekorder'
if ($Entfernen) {
    Remove-Item -Path $Schluessel -Recurse -Force -ErrorAction SilentlyContinue
    Write-Output 'gespraech-rekorder:// entfernt.'
    return
}

$Handler = Join-Path $PSScriptRoot 'handler.ps1'
$Befehl = 'powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File "' + $Handler + '" "%1"'

New-Item -Path $Schluessel -Force | Out-Null
Set-ItemProperty -Path $Schluessel -Name '(default)' -Value 'URL:Gespraechs-Rekorder'
New-ItemProperty -Path $Schluessel -Name 'URL Protocol' -Value '' -PropertyType String -Force | Out-Null
New-Item -Path "$Schluessel\shell\open\command" -Force | Out-Null
Set-ItemProperty -Path "$Schluessel\shell\open\command" -Name '(default)' -Value $Befehl
Write-Output "gespraech-rekorder:// angemeldet -> $Befehl"
