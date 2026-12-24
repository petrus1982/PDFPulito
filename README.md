# PDFPulito

**Pulizia, restauro e organizzazione di PDF, completamente offline.**

Progetto open source di Pietro Morena, pensato per Windows 10/11 a 64 bit. Gratuito, senza account e senza invio dei documenti a servizi online.

> **Pre-release 1.0.0 (RC 1) pubblicata — scaricabile** — candidata al rilascio stabile. La build 1.0.0 è stata collaudata in ambiente Linux e i pacchetti Windows hanno superato le verifiche di integrità; il 24 dicembre 2026 Pietro Morena ha confermato il funzionamento della nuova build su Windows 11. I dettagli dei singoli test manuali non sono documentati. Gli eseguibili non sono ancora firmati digitalmente.

![Interfaccia PDFPulito](docs/main_100.png)

## Funzionalità

- Pulizia delle scansioni, regolazione fondo/contrasto, nitidezza, riduzione ombre e puntinatura, rotazione automatica e manuale, raddrizzamento.
- OCR integrato italiano e inglese, ricerca nei documenti e produzione di PDF con livello di testo.
- Organizzazione delle pagine: unione, divisione, estrazione, riordino, individuazione di duplicati.
- Compressione, ridimensionamento del formato e ritaglio.
- Preparazione alla stampa: impaginazione multipla, libretti, fronte-retro, numerazione, filigrane.
- PDF/A-2b con convalida veraPDF, protezione PDF, oscuramento rasterizzato, conversioni, confronto, inventario, metadati e segnalibri.
- Elaborazione in lotti, annullamento e ripresa della pulizia a checkpoint, diagnostica e guida offline.

## Download

La **[pre-release 1.0.0 RC 1](https://github.com/petrus1982/PDFPulito/releases/tag/v1.0.0-rc.1)** è stata pubblicata il 24 dicembre 2026. Tutti e cinque gli allegati sono disponibili; prima dell'uso, verificare gli SHA-256 con il file di controllo.

- **Installabile Windows x64:** avvia il setup dopo aver verificato origine e SHA-256. Chiudi tutte le istanze del programma prima di aggiornare.
- **Portable Windows x64:** estrai l'intero ZIP in una nuova cartella, quindi avvia PDFPulito.exe. Non spostare soltanto l'eseguibile.
- **Sorgenti:** archivio completo della build, con componenti, istruzioni di compilazione e rapporto di collaudo. Non confondere gli ZIP automatici di GitHub con il pacchetto portable.
- **Sorgenti integrativi delle dipendenze:** archivio dei sorgenti esatti MuPDF, Temurin, veraPDF e moduli Java identificati. Vedi [verifica delle dipendenze](docs/VERIFICA_DIPENDENZE_1.0.0.md).
- **SHA-256:** file RC 1 di controllo dei quattro artefatti.

I binari non sono firmati Authenticode. Non aggirare blocchi di sicurezza aziendali. L'avviso di versione preliminare va rispettato: usa copie di documenti non riservati per i primi test.

## Diagnostica

Dalla schermata principale, premi **Diagnostica…**. Il test usa un documento sintetico, creato localmente. Controlla la scrittura temporanea, il motore PDF, i modelli OCR, il riconoscimento di testo italiano e inglese e, in modalità completa, PDF/A-2b con veraPDF.

![Diagnostica offline](docs/diagnostics_100.png)

Durante il collaudo della 1.0.0 sono stati superati 251 test distinti (suite motore e GUI Linux). Un test sintetico di 1.146.929.323 byte e 112 pagine ha verificato interruzione, checkpoint e ripresa senza modificare il sorgente: pulizia a 96 DPI, senza OCR; OCR reale verificato separatamente. Le istruzioni e i limiti sono nella [guida completa](docs/Manuale_1.0.0.md), nel [rapporto di collaudo](docs/Collaudo_1.0.0.md) e nella [guida rapida](GUIDA_RAPIDA.txt).

## Compilazione e contributi

Il codice applicativo è Python. Per i test del sorgente occorrono Python 3.12 a 64 bit, le dipendenze in requirements.txt, Tk e Java 21 (veraPDF). Per dettagli sulla preparazione di installer e portable, consulta [windows/BUILD.md](windows/BUILD.md). I dati OCR, il font e il JAR ufficiale sono contenuti nell'archivio sorgente della build, disponibile tra gli allegati della release; per ricostruire il payload dalla repository vedere [PREPARAZIONE_RELEASE.md](PREPARAZIONE_RELEASE.md). Le licenze e i riferimenti dei rispettivi progetti sono conservati. Il runtime Windows completo è negli asset della release, non nella cronologia Git.

Prima di aprire una segnalazione leggi [CONTRIBUTING.md](CONTRIBUTING.md). Non pubblicare documenti personali, password o rapporti contenenti dati sensibili. Per sicurezza consulta [SECURITY.md](SECURITY.md).

## Code signing policy / Politica di firma digitale

PDFPulito non è ancora firmato. La candidatura gratuita a SignPath Foundation per la firma del software open source è stata inviata il 24 dicembre 2026; è in attesa di valutazione. Consulta la [politica di firma digitale e privacy](docs/CODE_SIGNING.md) e la [compilazione Windows verificabile](.github/workflows/windows-build.yml). L'attuale RC 1 resta invariata.

## Licenza

Il codice di PDFPulito è distribuito con **GNU Affero General Public License v3**, vedi [LICENSE](LICENSE). Per provenienza, versione, sorgenti e licenze dei componenti terzi, vedi [THIRD_PARTY.md](THIRD_PARTY.md) e le relative licenze incluse. Il progetto non è affiliato a Microsoft, Artifex o veraPDF.

## English summary

PDFPulito is a free, offline Windows x64 PDF cleaning, OCR, organization and print-preparation tool. The author reported successful testing of the 1.0.0 release candidate on Windows 11. Both setup and portable archives are unsigned. Source code is available under GNU AGPL v3. Please test with non-sensitive sample files and report reproducible issues.
