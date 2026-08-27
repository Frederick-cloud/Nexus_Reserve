Set ws = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
ws.CurrentDirectory = fso.GetParentFolderName(WScript.ScriptFullName)
ws.Environment("Process")("ASSET_QR_MODE") = "hostname"
ws.Run "cmd /c python server.py", 0, False
