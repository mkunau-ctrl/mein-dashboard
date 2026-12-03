param([switch]$Autostart, [switch]$AutostartEntfernen, [switch]$Stoppen)
# Startet den Gespraechs-Assistenten unsichtbar im Hintergrund (nur auf Marks PC, lauscht nur auf 127.0.0.1).
#   starten.ps1                      startet ihn jetzt (falls er nicht schon laeuft)
#   starten.ps1 -Autostart           startet ihn kuenftig bei jeder Windows-Anmeldung (nur HKCU, keine Admin-Rechte)
#   starten.ps1 -AutostartEntfernen  nimmt den Autostart wieder weg
#   starten.ps1 -Stoppen             beendet ihn
# Er schreibt nur mit, solange der Gespraechs-Rekorder aufnimmt. Gespraechstext liegt nur im Arbeitsspeicher.

$Ordner = Split-Path -Parent $MyInvocation.MyCommand.Path
$Skript = Join-Path $Ordner 'assistent.py'
$RunSchluessel = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$Name = 'GespraechsAssistent'

function Finde-Pythonw {
    $py = (Get-Command python -ErrorAction SilentlyContinue).Source
    if (-not $py) { throw 'Python nicht gefunden.' }
    $w = Join-Path (Split-Path -Parent $py) 'pythonw.exe'
    if (Test-Path $w) { return $w }
    return $py
}

function Antwortet {
    # Nimmt der Dienst Verbindungen an? (Ein beendeter "Zombie"-Prozess haelt manchmal noch den Port, antwortet aber nie.)
    try {
        $c = New-Object Net.Sockets.TcpClient
        $ok = $c.ConnectAsync('127.0.0.1', 47831).Wait(1500) -and $c.Connected
        $c.Close()
        return [bool]$ok
    } catch { return $false }
}

function Laeuft {
    # "Laeuft" heisst: Prozess lebt (nicht nur ein Eintrag mit ~4 KB Speicher nach Standby/Absturz) UND der Port antwortet.
    # Haengt ein lebender Prozess, wird er hier abgeraeumt, damit der Aufrufer sauber neu startet.
    $treffer = @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like '*gespraechs-assistent*assistent.py*' })
    $lebend = @($treffer | Where-Object {
        $p = Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue
        $p -and $p.WorkingSet64 -gt 20MB
    })
    if ($lebend.Count -gt 0 -and (Antwortet)) { return $true }
    $lebend | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    return $false
}

if ($AutostartEntfernen) {
    Remove-ItemProperty -Path $RunSchluessel -Name $Name -ErrorAction SilentlyContinue
    Write-Output 'Autostart entfernt.'
    return
}
if ($Stoppen) {
    Get-CimInstance Win32_Process -Filter "Name like 'python%'" |
        Where-Object { $_.CommandLine -like '*gespraechs-assistent*assistent.py*' } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    Write-Output 'Assistent beendet.'
    return
}

$exe = Finde-Pythonw
if ($Autostart) {
    Set-ItemProperty -Path $RunSchluessel -Name $Name -Value ('"' + $exe + '" -I "' + $Skript + '"')
    Write-Output 'Autostart eingerichtet: der Assistent startet kuenftig mit Windows.'
}
if (Laeuft) { Write-Output 'Assistent laeuft bereits.'; return }
Start-Process -FilePath $exe -ArgumentList @('-I', ('"' + $Skript + '"')) -WindowStyle Hidden
Write-Output 'Assistent gestartet (http://127.0.0.1:47831, nur lokal).'
