# Einmalig: Bot-Token sicher abfragen, in automatisierung\.env speichern, Chat-ID per erster Nachricht ermitteln.
# 1) In Telegram @BotFather -> /newbot -> Namen und Benutzernamen (endet auf "bot") vergeben -> Token kopieren.
# 2) Dieses Skript starten:  powershell -ExecutionPolicy Bypass -File automatisierung\telegram-bruecke\einrichten.ps1
$ErrorActionPreference = 'Stop'
$basis = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$env_ = Join-Path $basis 'automatisierung\.env'
$sicher = Read-Host 'Bot-Token (Eingabe bleibt unsichtbar)' -AsSecureString
$token = [Runtime.InteropServices.Marshal]::PtrToStringAuto([Runtime.InteropServices.Marshal]::SecureStringToBSTR($sicher))
if ($token -notmatch '^\d+:[A-Za-z0-9_-]{30,}$') { throw 'Das sieht nicht wie ein Bot-Token aus (Format 123456:ABC...).' }
$zeilen = @(); if (Test-Path $env_) { $zeilen = Get-Content $env_ | Where-Object { $_ -notmatch '^TELEGRAM_BOT_TOKEN=' } }
$zeilen + "TELEGRAM_BOT_TOKEN=$token" | Set-Content -Path $env_ -Encoding utf8
Write-Host 'Token gespeichert. Jetzt dem Bot in Telegram eine Nachricht schreiben ...'
Set-Location $basis
node automatisierung\telegram-bruecke\einrichten.mjs
