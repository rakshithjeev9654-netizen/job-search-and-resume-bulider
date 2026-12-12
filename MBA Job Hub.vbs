Set WshShell = CreateObject("WScript.Shell")
ScriptDir = Left(WScript.ScriptFullName, InStrRev(WScript.ScriptFullName, "\"))
cmd = "powershell.exe -ExecutionPolicy Bypass -WindowStyle Normal -File """ & ScriptDir & "launch.ps1"""
WshShell.Run cmd, 1, False
