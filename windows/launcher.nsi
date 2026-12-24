Unicode true
Name "PDFPulito"
OutFile "${OUTPUT}"
Icon "..\assets\logo.ico"
RequestExecutionLevel user
SilentInstall silent
AutoCloseWindow true
VIProductVersion "1.0.0.0"
VIAddVersionKey /LANG=1033 "ProductName" "PDFPulito"
VIAddVersionKey /LANG=1033 "LegalCopyright" "PDFPulito - Pietro Morena"
VIAddVersionKey /LANG=1033 "FileDescription" "PDFPulito - avviatore"
VIAddVersionKey /LANG=1033 "FileVersion" "1.0.0"
Section
  SetOutPath "$EXEDIR"
  IfFileExists "$EXEDIR\python\pythonw.exe" +3 0
  MessageBox MB_ICONSTOP "Runtime assente. Estrai tutta la cartella PDFPulito, non solo il programma."
  Quit
  IfFileExists "$EXEDIR\app.py" +3 0
  MessageBox MB_ICONSTOP "File del programma assenti. Estrai nuovamente il pacchetto completo."
  Quit
  ClearErrors
  Exec '"$EXEDIR\python\pythonw.exe" -I -B "$EXEDIR\bootstrap.py"'
  IfErrors 0 +2
  MessageBox MB_ICONSTOP "Impossibile avviare PDFPulito."
SectionEnd
