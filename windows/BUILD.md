# Riproduzione dei pacchetti Windows
Runtime usato: cpython-3.12.16+20261215-x86_64-pc-windows-msvc-install_only_stripped.tar.gz
SHA-256: 51ce1061f62891598a63d3adefd55d4e6381ac82f2d2dbc7fe352511789831da
Scaricabile dalla release Python Build Standalone 20261215.
Estrarre la cartella python dentro la directory payload PDFPulito. Installare i tre wheel Windows x64 indicati in requirements.txt in python/Lib/site-packages. Copiare app.py, engine.py, restoration.py, organizer.py, organizer_ui.py, organizer_cli.py, optimize.py, optimize_ui.py, optimize_cli.py, profiles.py, print_layout.py, print_ui.py, print_cli.py, cli.py, bootstrap.py, assets, tessdata, LICENSE, THIRD_PARTY.md, README.md, requirements.txt. I wheel e il runtime sono da fonti ufficiali; non modificare i binari.
Compilare con NSIS 3.11:
- makensis -DOUTPUT=<payload>/PDFPulito.exe launcher.nsi
- makensis -DPAYLOAD=<payload> -DOUTPUT=<percorso>/PDFPulito_Setup.exe installer.nsi
Creare lo ZIP portable con l'intera directory payload, senza omettere python.
Il bootstrap usa -I e il percorso dei moduli locali. Il launcher NSIS è PE32 (compatibile con Windows x64), il runtime Python è PE32+ x64.

Per creare un nuovo setup 0.8.0 da un pacchetto portable, estrarre l’intera cartella PDFPulito, ricompilare launcher.nsi sul payload e poi installer.nsi (NSIS). Verificare su Windows prima della distribuzione.

Compiler di questa build: NSIS 3.11-1 (Debian), SHA-256 dei pacchetti nsis e nsis-common verificati sui checksum pubblicati da Debian. Il payload riutilizza il runtime Windows verificato della beta precedente senza alterarne i binari; launcher e setup sono compilati nuovamente.

## Build 0.8.0

Riutilizzare il runtime Windows x64 della 0.7.0 precedentemente verificato con SHA-256. Copiare anche archive_security.py, compare_convert.py, security_ui.py, security_cli.py e la directory validator del sorgente nel payload; estrarre il JRE ufficiale Temurin Windows x64 nella sottocartella `validator/jre` (deve esistere `validator/jre/bin/java.exe`). Conservare tutti i file e le licenze originali. ZIP JRE e SHA-256 sono indicati in THIRD_PARTY.md. Il JAR veraPDF incluso nel sorgente è quello ufficiale della release 1.30.4, verificato con firma GPG. 
Ricompilare nuovamente launcher.nsi e installer.nsi, quindi creare il portable con tutto il payload. Usare verify_packages.py per verificare l'identità byte per byte tra i file in entrambi i pacchetti; il test statico non sostituisce un collaudo Windows.


## Build 0.9.0

Riutilizzare il runtime Windows x64, tessdata, JAR veraPDF e JRE Temurin della versione 0.8.0 verificata con SHA-256. Non sono necessarie nuove dipendenze. Copiare anche productivity.py, productivity_ui.py e productivity_cli.py, aggiornare tutti i moduli applicativi e README. Ricompilare launcher e installer e costruire lo ZIP portable dalla stessa cartella payload. Verificare hash e risorse PE con verify_packages.py.
Il collaudo grafico automatizzato Linux usa Tk 8.6 su display virtuale (CPython 3.13, PyMuPDF 1.26.6 ABI3, Pillow 11.1.0, NumPy 2.2.4); la suite motore usa CPython 3.12.16 con le dipendenze della release. Il collaudo non equivale a installazione/esecuzione Windows.

## Build 1.0.0
Dalla portable 0.9.0 verificata con SHA-256, copiare il codice applicativo aggiornato e i nuovi file version.py, diagnostics.py, release_ui.py, GUIDA_RAPIDA.txt e Diagnostica_PDFPulito.bat, oltre a README e log di collaudo. Non copiare test, script di stress, directory cache o strumenti di build nel payload finale. Il launcher usa il Python integrato con -I -B; lo script diagnostico usa -E -s -B affinché la directory dello script sia importabile. In sorgenti, la prova si avvia con python diagnostics.py.
Prima di compilare il setup, dopo aver compilato il launcher, eseguire `python uninstall_manifest.py <payload> uninstall_payload.nsh` nella cartella windows. Questa lista viene generata dall'esatto payload, non usa RMDir /r. Non inserire documenti personali nella cartella di installazione. La build è avvenuta con NSIS 3.11 e i runtime della portable 0.9.0, senza download nuovo.
Creare l'archivio portable con ogni file del medesimo payload, sotto la directory PDFPulito. Eseguire verify_packages.py con installer, portable, directory di estrazione vuota e 7zz; confrontare i file estratti con il payload. Generare SHA-256 del setup, portable e sorgenti. La definizione GitHub Actions (solo manuale) serve per verifiche indipendenti del sorgente Windows, non crea né pubblica i pacchetti e non è stata eseguita.


## Build automatizzata Windows x64 (preparazione firma digitale)

Il workflow `.github/workflows/windows-build.yml` esegue `windows/build_ci.py` su un runner Windows standard GitHub-hosted. Il codice applicativo viene compilato dalla revisione Git esatta; vengono scaricati soltanto input di versione e SHA-256 fissati. La build esegue test, diagnostica completa, compilazione NSIS, verifica della corrispondenza del payload e prova installazione/disinstallazione. Non carica artefatti, non firma e non pubblica release. Vedere `docs/CODE_SIGNING.md`; il risultato è verificabile nei log di Actions. La compilazione precedente in Linux resta documentata sopra.

## Build 1.1.0
Partire dalla portable 1.0.0 verificata con SHA-256
1d232f019f8bbd92180f509489327842afedf53b78d9c2997183f6f5c2f9c32f.
Riutilizzare integralmente runtime, modelli OCR, font, JAR e JRE, senza modifiche ai binari di terzi.
Copiare tutti i moduli applicativi aggiornati, i18n.py, i18n_en.json, ui_i18n.py, README.md, README_EN.md e le due guide rapide. Conservare il launcher batch portable che usa il Python integrato (non quello per la build sorgente con venv).
Compilare launcher.nsi con NSIS 3.11, rigenerare uninstall_payload.nsh dal payload esatto e compilare installer.nsi bilingue. Creare ZIP portable dalla medesima cartella.
Eseguire verify_packages.py e i test in Italiano con PDFPULITO_LANGUAGE=it (su Windows: set PDFPULITO_LANGUAGE=it). I nuovi test di lingua usano anche English, il rilevamento automatico e profili precedenti. Il collaudo statico e Linux non sostituisce la prova su Windows.
