' Startet handler.ps1 ohne sichtbares Fenster (powershell.exe -WindowStyle Hidden blitzt unter Windows 11 kurz auf).
' Nimmt genau ein Argument: den Link. Nur Zeichen, die in unseren Links vorkommen, sonst passiert nichts.
Option Explicit
Dim link, ordner, sh, i, c
If WScript.Arguments.Count <> 1 Then WScript.Quit 1
link = WScript.Arguments(0)
If Len(link) > 200 Then WScript.Quit 1
For i = 1 To Len(link)
  c = Mid(link, i, 1)
  If InStr("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789:/?=-", c) = 0 Then WScript.Quit 1
Next
ordner = Left(WScript.ScriptFullName, InStrRev(WScript.ScriptFullName, "\"))
Set sh = CreateObject("WScript.Shell")
sh.Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -File """ & ordner & "handler.ps1"" """ & link & """", 0, False
