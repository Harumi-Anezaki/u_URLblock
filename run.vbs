' u_URLblock - Silent Background Launcher (Commercial Edition)
' Double-clicking this script launches the application silently without opening a black command prompt window.

Set objFSO = CreateObject("Scripting.FileSystemObject")
Set objShell = CreateObject("WScript.Shell")
Set objWMIService = GetObject("winmgmts:\\.\root\cimv2")

' Terminate existing watchdog processes simultaneously using taskkill to prevent them from resurrecting each other
' This dynamic WQL query also captures stray pythonw.exe instances running the app
Set colProcessList = objWMIService.ExecQuery("Select ProcessId from Win32_Process Where Name = 'WinLogonAssist.exe' OR Name = 'AudioDG_helper.exe' OR Name = 'FontHost_worker.exe' OR Name = 'SpoolerSub_helper.exe' OR ((Name = 'python.exe' OR Name = 'pythonw.exe') AND CommandLine LIKE '%u_URLblock%')")

strPIDs = ""
For Each objProcess in colProcessList
    strPIDs = strPIDs & " /PID " & objProcess.ProcessId
Next

If strPIDs <> "" Then
    objShell.Run "taskkill /F" & strPIDs, 0, True
End If

' Small delay to allow Mutexes to release cleanly
WScript.Sleep 1000

strCurrentDir = objFSO.GetParentFolderName(WScript.ScriptFullName)
objShell.CurrentDirectory = strCurrentDir

' Use python.exe because pythonw.exe crashes if run via objShell.Run with no handles. vbHide (0) keeps it perfectly hidden anyway.
strExePath = objFSO.BuildPath(strCurrentDir, "bin\python.exe")
strScriptPath = objFSO.BuildPath(strCurrentDir, "core\system_guard.pyw")
strCacheDir = objFSO.BuildPath(strCurrentDir, "authenticated_users_kakikomi_true\__pycache__")

If Not objFSO.FileExists(strExePath) Then
    MsgBox "The portable Python environment is not set up yet." & vbCrLf & vbCrLf & _
           "Please run 'setup.bat' first to initialize the environment.", _
           vbExclamation + vbOKOnly, "u_URLblock - Setup Required"
    WScript.Quit 1
End If

objShell.Environment("PROCESS").Item("PYTHONPYCACHEPREFIX") = strCacheDir
objShell.Run """" & strExePath & """ """ & strScriptPath & """", 0, False
