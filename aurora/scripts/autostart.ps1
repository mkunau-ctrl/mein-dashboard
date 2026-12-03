<#
.SYNOPSIS
    Legt die geplante Aufgabe "AURORA-Start" fuer den angemeldeten Nutzer an.

.DESCRIPTION
    Die Aufgabe laeuft bei der Anmeldung des Nutzers, startet einen
    dauerhaft laufenden WSL-Prozess ("wsl -d Ubuntu-24.04 -- sleep infinity",
    ohne Fenster), damit die WSL-Distribution nicht in den Leerlauf geht, und
    startet danach den Docker-Stack per "docker compose up -d" in ~/aurora.

    Bewusst nur Nutzerebene:
      * keine Admin-Rechte, kein RunLevel Highest,
      * keine Aenderung an Energie-, BIOS- oder Sicherheitsoptionen,
      * kein gespeichertes Passwort (LogonType Interactive),
      * die Aufgabe laeuft nur, solange der Nutzer angemeldet ist.

    Entfernen:
        powershell -ExecutionPolicy Bypass -File .\scripts\autostart.ps1 -Entfernen

    Trockenlauf (zeigt nur, was passieren wuerde):
        powershell -ExecutionPolicy Bypass -File .\scripts\autostart.ps1 -WhatIf

    Voraussetzungen: WSL-Distribution vorhanden, Nutzer "aurora" in WSL,
    Projekt unter ~/aurora gespiegelt, sudo ohne Passwort fuer docker
    (siehe scripts/wsl-basis.sh) oder Mitgliedschaft in der docker-Gruppe.

.PARAMETER Distro
    WSL-Distributionsname, Standard Ubuntu-24.04.

.PARAMETER WslUser
    Linux-Nutzer fuer den Compose-Start, Standard aurora.

.PARAMETER TaskName
    Name der geplanten Aufgabe, Standard AURORA-Start.

.PARAMETER Entfernen
    Entfernt die Aufgabe wieder.

.PARAMETER StartWsl
    Interner Modus, den die geplante Aufgabe ausfuehrt: WSL wachhalten und
    Compose starten. Nicht von Hand noetig.

.EXAMPLE
    .\scripts\autostart.ps1 -WhatIf
    .\scripts\autostart.ps1
    .\scripts\autostart.ps1 -Entfernen
#>
#Requires -Version 5.1

[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$Distro = 'Ubuntu-24.04',
    [string]$WslUser = 'aurora',
    [string]$TaskName = 'AURORA-Start',
    [switch]$Entfernen,
    [switch]$StartWsl
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$WslExe = Join-Path $env:SystemRoot 'System32\wsl.exe'
$LogOrdner = Join-Path $env:LOCALAPPDATA 'AURORA'
$LogDatei = Join-Path $LogOrdner 'autostart.log'
$ComposeBefehl = 'cd ~/aurora/infrastructure/docker && sudo -n docker compose --env-file ../../.env up -d'

function Write-AuroraLog {
    param([string]$Text)
    New-Item -ItemType Directory -Force -Path $LogOrdner | Out-Null
    $zeit = (Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
    Add-Content -Path $LogDatei -Value "$zeit $Text" -Encoding UTF8
}

function Test-WslVoraussetzungen {
    if (-not (Test-Path $WslExe)) {
        throw "wsl.exe wurde nicht gefunden: $WslExe"
    }
    $namen = & $WslExe --list --quiet 2>$null
    if ($LASTEXITCODE -ne 0) {
        throw "wsl --list ist fehlgeschlagen (Exit $LASTEXITCODE)"
    }
    $vorhanden = @(
        $namen |
            ForEach-Object { $_.Trim([char]0, [char]32, [char]9) } |
            Where-Object { $_ }
    )
    if ($vorhanden -notcontains $Distro) {
        throw "WSL-Distribution '$Distro' nicht gefunden. Vorhanden: $($vorhanden -join ', ')"
    }
}

function Start-AuroraWsl {
    # 1. Dauerhaft laufender Prozess ohne Fenster; haelt die Distribution wach.
    $wachhalter = Start-Process -FilePath $WslExe `
        -ArgumentList @('-d', $Distro, '--', 'sleep', 'infinity') `
        -WindowStyle Hidden -PassThru
    Write-AuroraLog "WSL $Distro wachgehalten (PID $($wachhalter.Id))"

    # 2. Stack idempotent starten (restart: unless-stopped uebernimmt den Rest).
    # docker compose schreibt Fortschritt nach stderr; mit 'Stop' wuerde das als Fehler abbrechen.
    $vorher = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $ausgabe = & $WslExe -d $Distro -u $WslUser -- bash -lc $ComposeBefehl 2>&1
        $code = $LASTEXITCODE
    }
    finally {
        $ErrorActionPreference = $vorher
    }
    if ($ausgabe) {
        Write-AuroraLog ("Compose: " + (($ausgabe | Out-String).Trim()))
    }
    if ($code -ne 0) {
        Write-AuroraLog "FEHLER: Compose-Start Exit $code"
    }
    else {
        Write-AuroraLog 'Compose-Start ok'
    }

    # 3. Solange warten, wie der WSL-Prozess laeuft: Die Aufgabe endet nicht,
    #    und WSL bleibt auch nach dem Compose-Aufruf aktiv.
    Wait-Process -Id $wachhalter.Id
}

# -- Entfernen -------------------------------------------------------------
if ($Entfernen) {
    $vorhanden = Get-ScheduledTask -TaskName $TaskName -ErrorAction SilentlyContinue
    if ($null -eq $vorhanden) {
        Write-Host "Aufgabe '$TaskName' ist nicht vorhanden."
        return
    }
    if ($PSCmdlet.ShouldProcess($TaskName, 'Geplante Aufgabe entfernen')) {
        Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
        Write-Host "Aufgabe '$TaskName' entfernt."
    }
    return
}

# -- Interner Startmodus (wird von der Aufgabe aufgerufen) ------------------
if ($StartWsl) {
    if ($PSCmdlet.ShouldProcess($Distro, 'WSL wachhalten und Docker-Stack starten')) {
        Write-AuroraLog "Autostart gestartet (Nutzer $env:USERNAME)"
        try {
            Test-WslVoraussetzungen
            Write-AuroraLog 'Voraussetzungen ok'
            Start-AuroraWsl
        }
        catch {
            Write-AuroraLog ("FEHLER: " + $_.Exception.Message)
            throw
        }
    }
    return
}

# -- Aufgabe anlegen -------------------------------------------------------
Test-WslVoraussetzungen

# Die Aufgabe startet bewusst KEIN PowerShell: auf diesem System bleibt powershell.exe in einer
# geplanten Aufgabe schon beim Start haengen (gemessen: einfache -Command-Aufgabe schreibt nichts,
# cmd.exe funktioniert). Stattdessen startet conhost --headless direkt wsl.exe: ein Prozess startet
# den Stack und bleibt mit "exec sleep infinity" bestehen, das haelt WSL wach.
$bash = "cd ~/aurora/infrastructure/docker && " +
    "(sudo -n docker compose --env-file ../../.env up -d >> ~/aurora-autostart.log 2>&1 || " +
    "echo 'compose-start fehlgeschlagen' >> ~/aurora-autostart.log); exec sleep infinity"
$argument = '--headless "{0}" -d {1} -u {2} -- bash -lc "{3}"' -f $WslExe, $Distro, $WslUser, $bash
$action = New-ScheduledTaskAction -Execute (Join-Path $env:SystemRoot 'System32\conhost.exe') -Argument $argument
$trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
# ExecutionTimeLimit 0 = unbegrenzt, weil der WSL-Prozess dauerhaft laeuft.
# Laptop: auch im Akkubetrieb starten und nicht stoppen (ohne das stoppt Windows die Aufgabe).
$settings = New-ScheduledTaskSettingsSet `
    -StartWhenAvailable `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -MultipleInstances IgnoreNew `
    -ExecutionTimeLimit ([TimeSpan]::Zero)
# RunLevel Limited: ausdruecklich keine Admin-Rechte.
$principal = New-ScheduledTaskPrincipal `
    -UserId "$env:USERDOMAIN\$env:USERNAME" `
    -LogonType Interactive `
    -RunLevel Limited

if ($PSCmdlet.ShouldProcess($TaskName, 'Geplante Aufgabe anlegen')) {
    Register-ScheduledTask `
        -TaskName $TaskName `
        -Action $action `
        -Trigger $trigger `
        -Settings $settings `
        -Principal $principal `
        -Description 'Haelt WSL wach und startet den AURORA-Docker-Stack bei der Anmeldung.' `
        -Force | Out-Null
    Write-Host "Aufgabe '$TaskName' angelegt (nur Nutzerebene, keine Admin-Rechte)."
    Write-Host "Status: Get-ScheduledTask -TaskName '$TaskName'"
    Write-Host "Entfernen: powershell -ExecutionPolicy Bypass -File $PSCommandPath -Entfernen"
}
