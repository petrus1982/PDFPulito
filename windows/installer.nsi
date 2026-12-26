Unicode true
!include "MUI2.nsh"
Name "PDFPulito 1.2.0"
OutFile "${OUTPUT}"
InstallDir "$LOCALAPPDATA\Programs\PDFPulito"
RequestExecutionLevel user
SetCompressor /SOLID zlib
Icon "..\assets\logo.ico"
UninstallIcon "..\assets\logo.ico"
VIProductVersion "1.2.0.0"
VIAddVersionKey /LANG=1033 "ProductName" "PDFPulito"
VIAddVersionKey /LANG=1033 "LegalCopyright" "PDFPulito - Pietro Morena"
VIAddVersionKey /LANG=1033 "FileVersion" "1.2.0"
VIAddVersionKey /LANG=1033 "FileDescription" "PDFPulito setup"
VIAddVersionKey /LANG=1040 "ProductName" "PDFPulito"
VIAddVersionKey /LANG=1040 "LegalCopyright" "PDFPulito - Pietro Morena"
VIAddVersionKey /LANG=1040 "FileVersion" "1.2.0"
VIAddVersionKey /LANG=1040 "FileDescription" "Installazione di PDFPulito"
!define MUI_LANGDLL_REGISTRY_ROOT HKCU
!define MUI_LANGDLL_REGISTRY_KEY "Software\PDFPulito\Installer"
!define MUI_LANGDLL_REGISTRY_VALUENAME "Language"
!insertmacro MUI_PAGE_WELCOME
!insertmacro MUI_PAGE_LICENSE "..\LICENSE"
!insertmacro MUI_PAGE_COMPONENTS
!insertmacro MUI_PAGE_INSTFILES
!define MUI_FINISHPAGE_RUN "$INSTDIR\PDFPulito.exe"
!insertmacro MUI_PAGE_FINISH
!insertmacro MUI_UNPAGE_CONFIRM
!insertmacro MUI_UNPAGE_INSTFILES
!insertmacro MUI_LANGUAGE "English"
!insertmacro MUI_LANGUAGE "Italian"

LangString SEC_MAIN ${LANG_ENGLISH} "PDFPulito (required)"
LangString SEC_MAIN ${LANG_ITALIAN} "PDFPulito (obbligatorio)"
LangString SEC_DESKTOP ${LANG_ENGLISH} "Desktop shortcut"
LangString SEC_DESKTOP ${LANG_ITALIAN} "Collegamento sul Desktop"
LangString CLOSE_UPDATE ${LANG_ENGLISH} "Close PDFPulito before updating."
LangString CLOSE_UPDATE ${LANG_ITALIAN} "Chiudi PDFPulito prima di aggiornare."
LangString UNRECOGNIZED ${LANG_ENGLISH} "An unrecognized PDFPulito folder exists. Rename it before installing, without deleting your documents."
LangString UNRECOGNIZED ${LANG_ITALIAN} "Esiste una cartella PDFPulito non riconosciuta. Rinominala prima di installare, senza eliminare i tuoi documenti."
LangString CLOSE_UNINSTALL ${LANG_ENGLISH} "Close PDFPulito before uninstalling."
LangString CLOSE_UNINSTALL ${LANG_ITALIAN} "Chiudi PDFPulito prima di disinstallare."
LangString UNKNOWN_UNINSTALL ${LANG_ENGLISH} "Unrecognized installation folder. No files removed."
LangString UNKNOWN_UNINSTALL ${LANG_ITALIAN} "Cartella di installazione non riconosciuta. Nessun file rimosso."
LangString REMOVE_SHORTCUT ${LANG_ENGLISH} "Uninstall"
LangString REMOVE_SHORTCUT ${LANG_ITALIAN} "Disinstalla"

Function .onInit
  !insertmacro MUI_LANGDLL_DISPLAY
  FindWindow $0 "" "PDFPulito • 0.9.0"
  StrCmp $0 0 +3
  MessageBox MB_ICONSTOP "$(CLOSE_UPDATE)"
  Abort
  FindWindow $0 "" "PDFPulito • 1.0.0"
  StrCmp $0 0 +3
  MessageBox MB_ICONSTOP "$(CLOSE_UPDATE)"
  Abort
  FindWindow $0 "" "PDFPulito • 1.1.0"
  StrCmp $0 0 +3
  MessageBox MB_ICONSTOP "$(CLOSE_UPDATE)"
  Abort
  FindWindow $0 "" "PDFPulito • 1.2.0"
  StrCmp $0 0 +3
  MessageBox MB_ICONSTOP "$(CLOSE_UPDATE)"
  Abort
  FindWindow $0 "" "PDFPulito • 1.2.0-dev"
  StrCmp $0 0 +3
  MessageBox MB_ICONSTOP "$(CLOSE_UPDATE)"
  Abort
  FindWindow $0 "" "PDFPulito • 1.2.0-rc.1"
  StrCmp $0 0 +3
  MessageBox MB_ICONSTOP "$(CLOSE_UPDATE)"
  Abort
  IfFileExists "$INSTDIR\*.*" 0 ok
  IfFileExists "$INSTDIR\PDFPulito.install-marker" ok 0
  MessageBox MB_ICONSTOP "$(UNRECOGNIZED)"
  Abort
  ok:
FunctionEnd
Section "$(SEC_MAIN)" Main
  SectionIn RO
  SetOutPath "$INSTDIR"
  File /r "${PAYLOAD}\*"
  FileOpen $0 "$INSTDIR\PDFPulito.install-marker" w
  FileWrite $0 "PDFPulito"
  FileClose $0
  WriteUninstaller "$INSTDIR\Disinstalla.exe"
  CreateDirectory "$SMPROGRAMS\PDFPulito"
  CreateShortCut "$SMPROGRAMS\PDFPulito\PDFPulito.lnk" "$INSTDIR\PDFPulito.exe"
  Delete "$SMPROGRAMS\PDFPulito\Disinstalla.lnk"
  Delete "$SMPROGRAMS\PDFPulito\Uninstall.lnk"
  CreateShortCut "$SMPROGRAMS\PDFPulito\$(REMOVE_SHORTCUT).lnk" "$INSTDIR\Disinstalla.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "DisplayName" "PDFPulito"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "DisplayVersion" "1.2.0"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "UninstallString" '"$INSTDIR\Disinstalla.exe"'
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "DisplayIcon" "$INSTDIR\PDFPulito.exe"
  WriteRegStr HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "InstallLocation" "$INSTDIR"
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "NoModify" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "NoRepair" 1
  WriteRegDWORD HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito" "EstimatedSize" 330000
SectionEnd
Section /o "$(SEC_DESKTOP)"
  CreateShortCut "$DESKTOP\PDFPulito.lnk" "$INSTDIR\PDFPulito.exe"
SectionEnd
Function un.onInit
  !insertmacro MUI_UNGETLANGUAGE
FunctionEnd
Section "Uninstall"
  FindWindow $0 "" "PDFPulito • 1.2.0"
  StrCmp $0 0 +3
  MessageBox MB_ICONSTOP "$(CLOSE_UNINSTALL)"
  Abort
  IfFileExists "$INSTDIR\PDFPulito.install-marker" +3 0
  MessageBox MB_ICONSTOP "$(UNKNOWN_UNINSTALL)"
  Abort
  Delete "$DESKTOP\PDFPulito.lnk"
  Delete "$SMPROGRAMS\PDFPulito\PDFPulito.lnk"
  Delete "$SMPROGRAMS\PDFPulito\Disinstalla.lnk"
  Delete "$SMPROGRAMS\PDFPulito\Uninstall.lnk"
  RMDir "$SMPROGRAMS\PDFPulito"
  DeleteRegKey HKCU "Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFPulito"
  ; Delete only the known files installed by this release.
  !include "uninstall_payload.nsh"
  Delete "$INSTDIR\PDFPulito.install-marker"
  Delete "$INSTDIR\Disinstalla.exe"
  RMDir "$INSTDIR"
SectionEnd

