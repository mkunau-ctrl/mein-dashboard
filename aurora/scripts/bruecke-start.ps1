<#
.SYNOPSIS
    Startet den Bruecken-Dienst (B2) im Hintergrund.

.DESCRIPTION
    Startet "python -m scripts.bruecke_dienst" mit der virtuellen Umgebung des
    Projekts, ohne Fenster. Der Dienst schreibt JSON-Logs (nur Zeiten und
    Zustaende, nie Texte oder Schluessel) nach logs\bruecke.log. Absturztexte
    von Python landen getrennt in logs\bruecke-stderr.log.

    Bewusst KEIN Autostart: es wird keine geplante Aufgabe und kein
    Run-Eintrag angelegt. Start/Stopp macht der Nutzer selbst.

.PARAMETER ProjektWurzel
    Projektordner mit .venv und dem Paket bruecke. Standard: Elternordner
    dieses Skripts.

.PARAMETER LogDatei
    Zieldatei der Dienst-Logs. Standard: <Projekt>\logs\bruecke.log.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\scripts\bruecke-start.ps1

.EXAMPLE
    Get-Process python | Where-Object { $_.Path -like '*aurora*' }
    # Stoppen: Stop-Process -Id <PID>
#>
#Requires -Version 5.1

[CmdletBinding()]
param(
    [string]$ProjektWurzel = '',
    [string]$LogDatei = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$skriptOrdner = if ($PSScriptRoot) { $PSScriptRoot } else { Split-Path -Parent $MyInvocation.MyCommand.Path }
if (-not $ProjektWurzel) { $ProjektWurzel = Split-Path -Parent $skriptOrdner }
if (-not $LogDatei) { $LogDatei = Join-Path $ProjektWurzel 'logs\bruecke.log' }
$wurzel = (Resolve-Path -LiteralPath $ProjektWurzel).Path
$python = Join-Path $wurzel '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) {
    throw "Virtuelle Umgebung fehlt: $python"
}

$logOrdner = Split-Path -Parent $LogDatei
if (-not (Test-Path -LiteralPath $logOrdner)) {
    New-Item -ItemType Directory -Path $logOrdner | Out-Null
}

$stdout = Join-Path $logOrdner 'bruecke-stdout.log'
$stderr = Join-Path $logOrdner 'bruecke-stderr.log'
$prozess = Start-Process -FilePath $python `
    -ArgumentList '-m', 'scripts.bruecke_dienst' `
    -WorkingDirectory $wurzel `
    -WindowStyle Hidden `
    -RedirectStandardOutput $stdout `
    -RedirectStandardError $stderr `
    -PassThru

Write-Output "Bruecke gestartet (PID $($prozess.Id)). Log: $LogDatei"
