' Startet schnelltaste.ps1 ohne sichtbares Fenster (powershell -WindowStyle Hidden blitzt unter Windows 11 kurz auf).
Option Explicit
Dim ordner, sh
ordner = Left(WScript.ScriptFullName, InStrRev(WScript.ScriptFullName, "\"))
Set sh = CreateObject("WScript.Shell")
sh.Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -File """ & ordner & "schnelltaste.ps1""", 0, False
