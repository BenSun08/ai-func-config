Unicode true
RequestExecutionLevel user
CRCCheck force
SetCompressor lzma
SetCompressorDictSize 16
!include "LogicLib.nsh"
!include "WinVer.nsh"
!include "x64.nsh"
!include "MUI2.nsh"
!define WVKEY "Software\Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"

Name "BusConfig"
Caption "BusConfig · 离线安装"
OutFile "BusConfigOffline.exe"
InstallDir "$LOCALAPPDATA\Programs\BusConfig\${BUILD_ID}"
ShowInstDetails show
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_INSTFILES
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_LANGUAGE "SimpChinese"

Function .onInit
    SetShellVarContext current
    SetRegView 32
    StrCpy $INSTDIR "$LOCALAPPDATA\Programs\BusConfig\${BUILD_ID}"
    ${IfNot} ${IsNativeAMD64}
    ${OrIfNot} ${AtLeastWin10}
        MessageBox MB_OK|MB_ICONSTOP "需要 Windows 10 或 11 x64。" /SD IDOK
        SetErrorLevel 10
        Abort
    ${EndIf}
    IfFileExists "$INSTDIR\." 0 ready
        MessageBox MB_OK|MB_ICONSTOP "此版本的安装目录已存在，未更改任何文件。" /SD IDOK
        SetErrorLevel 11
        Abort
    ready:
FunctionEnd

Function WebViewVersion
    StrCpy $0 ""
    ReadRegStr $0 HKLM "${WVKEY}" "pv"
    ${If} $0 == ""
    ${OrIf} $0 == "0.0.0.0"
        ReadRegStr $0 HKCU "${WVKEY}" "pv"
    ${EndIf}
FunctionEnd

Section
    ; Extract only to a fresh sibling. Do not modify earlier binaries or user projects.
    ClearErrors
    CreateDirectory "$LOCALAPPDATA\Programs\BusConfig"
    IfErrors InstallFail
    GetTempFileName $R0 "$LOCALAPPDATA\Programs\BusConfig"
    IfErrors InstallFail
    Delete "$R0"
    IfErrors InstallFail
    SetOutPath "$R0"
    IfErrors InstallFail
    SetOverwrite off
    File /r "app\*"
    IfErrors InstallFail
    DetailPrint "正在核验全部程序文件和 Python 运行时"
    ClearErrors
    ExecWait '"$R0\runtime\python.exe" -I -B "$R0\verify.py" ${MANIFEST}' $1
    IfErrors InstallFail
    StrCmp $1 "0" 0 InstallFail
    Call WebViewVersion
    ${If} $0 == ""
    ${OrIf} $0 == "0.0.0.0"
        InitPluginsDir
        SetOutPath "$PLUGINSDIR"
        DetailPrint "正在离线安装 Microsoft Edge WebView2 运行时"
        ClearErrors
        !ifdef SEPARATE_WEBVIEW
            CopyFiles /SILENT "$EXEDIR\MicrosoftEdgeWebView2RuntimeInstallerX64.exe" "$PLUGINSDIR"
            IfErrors WebFail
        !else
            SetCompress off
            File "/oname=MicrosoftEdgeWebView2RuntimeInstallerX64.exe" "WebView2.exe"
            SetCompress auto
        !endif
        StrCpy $R1 "$PLUGINSDIR\MicrosoftEdgeWebView2RuntimeInstallerX64.exe"
        ClearErrors
        ExecWait '"$R0\runtime\python.exe" -I -B "$R0\verify.py" ${MANIFEST} "$R1"' $1
        IfErrors WebFail
        StrCmp $1 "0" 0 WebFail
        ClearErrors
        ExecWait '"$R1" /silent /install' $1
        IfErrors WebFail
        StrCmp $1 "0" 0 WebFail
        Call WebViewVersion
        StrCmp $0 "" WebFail
        StrCmp $0 "0.0.0.0" WebFail
    ${EndIf}

    SetOutPath "$LOCALAPPDATA\Programs\BusConfig"
    IfFileExists "$INSTDIR\." InstallFail
    ClearErrors
    Rename "$R0" "$INSTDIR"
    IfErrors InstallFail
    SetOutPath "$INSTDIR"
    CreateShortcut "$SMPROGRAMS\${BUILD_ID}.lnk" "$INSTDIR\busconfig-desktop.exe"
    IfErrors ShortcutFail
    SetErrorLevel 0
    Goto Finished
    WebFail:
        MessageBox MB_OK|MB_ICONSTOP "WebView2 离线安装未完成。请检查离线组件、系统兼容性和安装权限。" /SD IDOK
        SetErrorLevel 12
        Abort
    InstallFail:
        MessageBox MB_OK|MB_ICONSTOP "文件写入或核验失败。旧版本和本机项目已保留。" /SD IDOK
        SetErrorLevel 13
        Abort
    ShortcutFail:
        MessageBox MB_OK|MB_ICONSTOP "程序已核验，未能创建快捷方式。请从安装目录启动。" /SD IDOK
        SetErrorLevel 14
        Abort
    Finished:
SectionEnd
