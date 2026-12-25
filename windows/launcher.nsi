Unicode true
Name "PDFPulito"
OutFile "${OUTPUT}"
Icon "..\assets\logo.ico"
RequestExecutionLevel user
SilentInstall silent
AutoCloseWindow true
VIProductVersion "1.2.0.0"
VIAddVersionKey /LANG=1033 "ProductName" "PDFPulito RC 1"
VIAddVersionKey /LANG=1033 "LegalCopyright" "PDFPulito - Pietro Morena"
VIAddVersionKey /LANG=1033 "FileDescription" "PDFPulito launcher"
VIAddVersionKey /LANG=1033 "FileVersion" "1.2.0-rc.1"
Section
  SetOutPath "$EXEDIR"
  IfFileExists "$EXEDIR\python\pythonw.exe" +3 0
  MessageBox MB_ICONSTOP "Missing runtime. Extract the entire PDFPulito folder, not only the executable.$\r$\nRuntime assente. Estrai tutta la cartella PDFPulito, non solo il programma."
  Quit
  IfFileExists "$EXEDIR\app.py" +3 0
  MessageBox MB_ICONSTOP "Program files missing. Extract the complete package again.$\r$\nFile del programma assenti. Estrai nuovamente il pacchetto completo."
  Quit
  ClearErrors
  Exec '"$EXEDIR\python\pythonw.exe" -I -B "$EXEDIR\bootstrap.py"'
  IfErrors 0 +2
  MessageBox MB_ICONSTOP "Unable to start PDFPulito. / Impossibile avviare PDFPulito."
SectionEnd

