# Licenze e sorgenti dei componenti distribuiti
PDFPulito è rilasciato sotto GNU AGPL v3. Il sorgente applicativo completo è distribuito separatamente insieme alla release e include gli script di compilazione.
Versioni dei componenti:
- Python 3.12.16, build astral-sh/python-build-standalone 20261215, x86_64-pc-windows-msvc-install_only_stripped. Licenza PSF e componenti inclusi, rispettive licenze nella cartella python. Sorgente e informazioni di build: https://github.com/astral-sh/python-build-standalone/releases/tag/20261215 e https://www.python.org/downloads/source/
- PyMuPDF 1.26.6 (AGPL v3), MuPDF incluso: sorgente corrispondente e istruzioni di build https://pypi.org/project/PyMuPDF/1.26.6/#files e https://github.com/pymupdf/PyMuPDF/tree/1.26.6 ; MuPDF: https://github.com/ArtifexSoftware/mupdf . Si applica la licenza AGPL inclusa. L'archivio sorgente PyMuPDF fornito con questa release è quello ufficiale.
- Pillow 13.0.0: https://pypi.org/project/Pillow/13.0.0/#files
- NumPy 2.3.5: https://pypi.org/project/numpy/2.3.5/#files
Le licenze originali delle librerie presenti nel runtime sono conservate nelle relative directory .dist-info e nella distribuzione Python.
- NSIS 3.11 (stubs launcher/installatore): https://nsis.sourceforge.io/License e https://sourceforge.net/projects/nsis/files/NSIS%203/3.11/
- Tesseract è incorporato in MuPDF; non viene installato né eseguito un eseguibile Tesseract separato. Sorgente: https://github.com/tesseract-ocr/tesseract e sorgenti MuPDF. Modelli ufficiali tessdata_fast dalla repository https://github.com/tesseract-ocr/tessdata_fast (licenza Apache 2.0 inclusa in tessdata/LICENSE.txt). File non modificati:
  - ita.traineddata Git blob edbffbe0e51892b240630b5eeabededa7e7c9c4f; SHA-256 b8f89e1e785118dac4d51ae042c029a64edb5c3ee42ef73027a6d412748d8827.
  - eng.traineddata Git blob bbef4675053b5b468cdb477053e28b1c698ba08e; SHA-256 7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2.

MuPDF esatto usato da PyMuPDF 1.26.6: **1.26.11**. Archivio sorgente ufficiale indicato nel setup.py: https://mupdf.com/downloads/archive/mupdf-1.26.11-source.tar.gz .

- DejaVu Sans (font per le annotazioni di stampa), file DejaVuSans.ttf della distribuzione Debian, licenza Bitstream Vera/DejaVu inclusa in assets/fonts/LICENSE-DejaVu.txt. Fonte: https://dejavu-fonts.github.io/ . Il font viene incluso nei PDF che contengono numeri, timbri o filigrane testuali.

## Componenti 0.8.0

- veraPDF Greenfield CLI 1.30.4, distribuzione ufficiale firmata. Licenze GPLv3 / MPLv2 e componenti inclusi con rispettive licenze/NOTICE nell'archivio JAR. File `validator/cli-1.30.4.jar` non modificato, estratto dall'installer ufficiale https://software.verapdf.org/releases/verapdf-installer.zip ; firma GPG verificata con fingerprint 13DD102B4DD69354D12DE5A83184863278B17FE7. README e note di rilascio originali in validator. Codice sorgente e build: https://github.com/veraPDF/veraPDF-apps , https://github.com/veraPDF/veraPDF-library , https://github.com/veraPDF/veraPDF-validation-profiles e https://github.com/veraPDF . L'applicazione avvia questo strumento separato come processo locale.
- Eclipse Temurin OpenJDK JRE 21.0.13.1+2 per Windows x64, GPLv2 con Classpath Exception e altri componenti con licenze conservate in validator/jre/legal. Distribuzione originale, non modificata: https://github.com/adoptium/temurin21-binaries/releases/tag/jdk-21.0.13.1%2B2 . ZIP ufficiale OpenJDK21U-jre_x64_windows_hotspot_21.0.13.1_2.zip SHA-256 e15ee1e54a5a3b38027a09cedfa87bc3348d7dd3ce50866dd3d9671d7fffc6c1. Sorgente corrispondente e configurazione build: https://github.com/adoptium/jdk21u/tree/8799347eca78943c35c07c3b1842df37f0467f11 ; https://github.com/adoptium/temurin-build/tree/8d9fd6fa96e5066571a13823b07c2934e5958d8b ; archivio sorgente ufficiale incluso nel supplemento. Java è usato esclusivamente per l'esecuzione di veraPDF.


## Verifica RC 1 (24 dicembre 2026)

Consultare [docs/VERIFICA_DIPENDENZE_1.0.0.md](docs/VERIFICA_DIPENDENZE_1.0.0.md) per riferimenti alle versioni e ai sorgenti corrispondenti, checklist delle licenze e dettagli del supplemento dei sorgenti. Il supplemento deve restare disponibile accanto agli eseguibili. Il controllo è tecnico, non una certificazione legale.
