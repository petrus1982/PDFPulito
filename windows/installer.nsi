Unicode true
!include "MUI2.nsh"
Name "PDFPulito 1.0.0"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\PDFPulito"
RequestExecutionLevel user
SetCompressor /SOLID zlib
Icon "..\assets\logo.ico"
UninstallIcon "..\assets\logo.ico"
VIProductVersion "1.0.0.0"
VIAddVersionKey /LANG=1033 "ProductName" "PDFPulito"
VIAddVersionKey /LANG=1033 "LegalCopyright" "PDFPulito - Pietro Morena"
VIAddVersionKey /LANG=1033 "FileVersion" "1.0.0"
VIAddVersionKey /LANG=1033 "FileDescription" "Installazione di PDFPulito"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "..\LICENSE"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\PDFPulito.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "Italian"
Function .onInit
  FindWindow $0 "" "PDFPulito • 0.9.0"
  StrCmp $0 0 +3
  MessageBox MB_ICONSTOP "Chiudi PDFPulito 0.9.0 prima di aggiornare."
  Abort
  FindWindow $0 "" "PDFPulito • 1.0.0"
  StrCmp $0 0 +3
  MessageBox MB_ICONSTOP "Chiudi PDFPulito prima di installare."
  Abort
  IfFileExists "$INSTDIR\*.*" 0 ok
  IfFileExists "$INSTDIR\PDFPulito.install-marker" ok 0
  MessageBox MB_ICONSTOP "Esiste una cartella PDFPulito non riconosciuta. Rinominala prima di installare, senza eliminare i tuoi documenti."
  Abort
  ok:
FunctionEnd
Section "PDFPulito (obbligatorio)" Main
  SectionIn RO
  SetOutPath "$INSTDIR"
  File /r "${PAYLOAD}\*"
  FileOpen $0 "$INSTDIR\PDFPulito.install-marker" w
  FileWrite $0 "PDFPulito"
  FileClose $0
  WriteUninstaller "$INSTDIR\Disinstalla.exe"
  CreateDirectory "$SMPROGRAMS\PDFPulito"
  CreateShortCut "$SMPROGRAMS\PDFPulito\PDFPulito.lnk" "$INSTDIR\PDFPulito.exe"
  CreateShortCut "$SMPROGRAMS\PDFPulito\Disinstalla.lnk" "$INSTDIR\Disinstalla.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "DisplayName" "PDFPulito"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "DisplayVersion" "1.0.0"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "UninstallString" '"$INSTDIR\Disinstalla.exe"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "DisplayIcon" "$INSTDIR\PDFPulito.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "InstallLocation" "$INSTDIR"
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "NoRepair" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "EstimatedSize" 330000
SectionEnd
Section /o "Collegamento sul Desktop"
  CreateShortCut "$DESKTOP\PDFPulito.lnk" "$INSTDIR\PDFPulito.exe"
SectionEnd
Section "Uninstall"
  FindWindow $0 "" "PDFPulito • 1.0.0"
  StrCmp $0 0 +3
  MessageBox MB_ICONSTOP "Chiudi PDFPulito prima di disinstallare."
  Abort
  IfFileExists "$INSTDIR\PDFPulito.install-marker" +3 0
  MessageBox MB_ICONSTOP "Cartella di installazione non riconosciuta. Nessun file rimosso."
  Abort
  Delete "$DESKTOP\PDFPulito.lnk"
  Delete "$SMPROGRAMS\PDFPulito\PDFPulito.lnk"
  Delete "$SMPROGRAMS\PDFPulito\Disinstalla.lnk"
  RMDir "$SMPROGRAMS\PDFPulito"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito"
  ; Delete only the known files installed by this release.
  !include "uninstall_payload.nsh"
  Delete "$INSTDIR\PDFPulito.install-marker"
  Delete "$INSTDIR\Disinstalla.exe"
  RMDir "$INSTDIR"
SectionEnd
