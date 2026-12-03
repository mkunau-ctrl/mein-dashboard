param([switch]$Probe, [switch]$Autostart, [switch]$AutostartEntfernen, [switch]$Stoppen)
# Doppel-Alt-Gr (zweimal schnell die rechte Alt-Taste) startet den Gespraechs-Rekorder und oeffnet im Dashboard die
# Rueckruf-Seite (#/akquise/rueckruf), wo man die anrufende Firma antippt. Laeuft unsichtbar im Hintergrund.
# Die Taste wird nur mitgelesen (nie blockiert), nichts wird gespeichert oder verschickt.
#   schnelltaste.ps1 -Autostart         startet kuenftig bei jeder Windows-Anmeldung (nur HKCU) und jetzt sofort
#   schnelltaste.ps1 -AutostartEntfernen / -Stoppen
#   -Probe: loest nur eine Markierungsdatei statt Aufnahme aus (zum Testen)
# Ohne Umlaute im Code (PowerShell 5.1 liest Dateien ohne BOM als ANSI).

$Ordner = Split-Path -Parent $MyInvocation.MyCommand.Path
$Versteckt = Join-Path $Ordner 'schnelltaste-versteckt.vbs'
$RunSchluessel = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$Name = 'GespraechsSchnelltaste'
$Adresse = 'https://portal-start.vercel.app/dashboard/#/akquise/rueckruf'

function Andere-Instanzen {
    @(Get-CimInstance Win32_Process -Filter "Name = 'powershell.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like '*schnelltaste.ps1*' -and $_.ProcessId -ne $PID })
}

if ($AutostartEntfernen) {
    Remove-ItemProperty -Path $RunSchluessel -Name $Name -ErrorAction SilentlyContinue
    Write-Output 'Autostart der Schnelltaste entfernt.'; return
}
if ($Stoppen) {
    Andere-Instanzen | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    Write-Output 'Schnelltaste beendet.'; return
}
if ($Autostart) {
    Set-ItemProperty -Path $RunSchluessel -Name $Name -Value ('wscript.exe //B //Nologo "' + $Versteckt + '"')
    Write-Output 'Autostart eingerichtet: Doppel-Alt-Gr funktioniert kuenftig nach jeder Anmeldung.'
    if ((Andere-Instanzen).Count -eq 0) { Start-Process wscript.exe -ArgumentList @('//B', '//Nologo', ('"' + $Versteckt + '"')) }
    return
}

$neu = $false
$mutex = New-Object Threading.Mutex($true, 'Local\GespraechsSchnelltaste', [ref]$neu)
if (-not $neu) { return }

if (-not ('Schnelltaste.Haken' -as [type])) {
    # Fragt nur den Zustand der rechten Alt-Taste ab (alle 25 ms). Kein Tastatur-Hook, andere Tasten werden nie gelesen.
    Add-Type -TypeDefinition @'
using System;
using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Threading;
namespace Schnelltaste {
  public static class Haken {
    public static string Datei = "";
    public static string Argumente = "";
    [DllImport("user32.dll")] static extern short GetAsyncKeyState(int vk);
    static void Ausloesen() {
      try {
        var p = new ProcessStartInfo(Datei, Argumente);
        p.UseShellExecute = false; p.CreateNoWindow = true;
        Process.Start(p);
      } catch { }
    }
    public static void Starte() {
      bool unten = false;
      long letzte = 0;
      while (true) {
        bool jetztUnten = (GetAsyncKeyState(0xA5) & 0x8000) != 0;
        if (jetztUnten && !unten) {
          long t = Environment.TickCount;
          if (t - letzte < 450) { letzte = 0; Ausloesen(); } else { letzte = t; }
        }
        unten = jetztUnten;
        Thread.Sleep(25);
      }
    }
  }
}
'@
}

$Aktion = Join-Path $Ordner 'schnellstart.ps1'
[Schnelltaste.Haken]::Datei = (Join-Path $env:WINDIR 'System32\WindowsPowerShell\v1.0\powershell.exe')
$arg = '-NoProfile -ExecutionPolicy Bypass -File "' + $Aktion + '" -Adresse "' + $Adresse + '"'
if ($Probe) { $arg += ' -Probe' }
[Schnelltaste.Haken]::Argumente = $arg
[Schnelltaste.Haken]::Starte()
