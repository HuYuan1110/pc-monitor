' Start LibreHardwareMonitor with NO visible window (window style 0 = hidden).
' It must run with admin rights (inherited from the elevated BAT) so its WMI
' namespace root\LibreHardwareMonitor registers and sensors (CPU power, board
' temp, fans, voltages) become available to the PC service.
Set ws = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
base = fso.GetParentFolderName(WScript.ScriptFullName)
exe = base & "\tools\LibreHardwareMonitor\LibreHardwareMonitor.exe"

' 0 = hidden window, False = do not wait
ws.Run """" & exe & """", 0, False
