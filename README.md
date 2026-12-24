# PDFPulito

**Pulizia, restauro e organizzazione di PDF, completamente offline.**

Progetto open source di Pietro Morena, pensato per Windows 10/11 a 64 bit. Gratuito, senza account e senza invio dei documenti a servizi online.

> **Pre-release 1.0.0 (RC 1) in preparazione — non ancora scaricabile** — candidata al rilascio stabile. La build 1.0.0 è stata collaudata in ambiente Linux e i pacchetti Windows hanno superato le verifiche di integrità; il collaudo funzionale della nuova build direttamente su Windows 11 è ancora in attesa. La precedente 0.9.0 è stata testata con esito positivo dall'autore del progetto. Gli eseguibili non sono ancora firmati digitalmente.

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

La pre-release 1.0.0 RC 1 è in preparazione. I pacchetti non sono ancora pubblicati: saranno disponibili nella sezione **[Releases](https://github.com/petrus1982/PDFPulito/releases)** dopo il controllo degli allegati e delle licenze.

- **Installabile Windows x64:** avvia il setup dopo aver verificato origine e SHA-256. Chiudi tutte le istanze del programma prima di aggiornare.
- **Portable Windows x64:** estrai l'intero ZIP in una nuova cartella, quindi avvia PDFPulito.exe. Non spostare soltanto l'eseguibile.
- **Sorgenti:** archivio completo della build, con componenti, istruzioni di compilazione e rapporto di collaudo. Non confondere gli ZIP automatici di GitHub con il pacchetto portable.
- **SHA-256:** file di controllo dei tre artefatti.

I binari non sono firmati Authenticode. Non aggirare blocchi di sicurezza aziendali. L'avviso di versione preliminare va rispettato: usa copie di documenti non riservati per i primi test.

## Diagnostica

Dalla schermata principale, premi **Diagnostica…**. Il test usa un documento sintetico, creato localmente. Controlla la scrittura temporanea, il motore PDF, i modelli OCR, il riconoscimento di testo italiano e inglese e, in modalità completa, PDF/A-2b con veraPDF.

![Diagnostica offline](docs/diagnostics_100.png)

Durante il collaudo della 1.0.0 sono stati superati 251 test distinti (suite motore e GUI Linux). Un test sintetico di 1.146.929.323 byte e 112 pagine ha verificato interruzione, checkpoint e ripresa senza modificare il sorgente: pulizia a 96 DPI, senza OCR; OCR reale verificato separatamente. Le istruzioni e i limiti sono nella [guida completa](docs/Manuale_1.0.0.md), nel [rapporto di collaudo](docs/Collaudo_1.0.0.md) e nella [guida rapida](GUIDA_RAPIDA.txt).

## Compilazione e contributi

Il codice applicativo è Python. Per i test del sorgente occorrono Python 3.12 a 64 bit, le dipendenze in requirements.txt, Tk e Java 21 (veraPDF). Per dettagli sulla preparazione di installer e portable, consulta [windows/BUILD.md](windows/BUILD.md). I dati OCR, il font e il JAR ufficiale sono da aggiungere prima del collaudo completo e della pubblicazione; vedere [PREPARAZIONE_RELEASE.md](PREPARAZIONE_RELEASE.md). Le licenze e i riferimenti dei rispettivi progetti sono conservati. Il runtime Windows completo sarà negli asset della release, non nella cronologia Git.

Prima di aprire una segnalazione leggi [CONTRIBUTING.md](CONTRIBUTING.md). Non pubblicare documenti personali, password o rapporti contenenti dati sensibili. Per sicurezza consulta [SECURITY.md](SECURITY.md).

## Licenza

Il codice di PDFPulito è distribuito con **GNU Affero General Public License v3**, vedi [LICENSE](LICENSE). Per provenienza, versione, sorgenti e licenze dei componenti terzi, vedi [THIRD_PARTY.md](THIRD_PARTY.md) e le relative licenze incluse. Il progetto non è affiliato a Microsoft, Artifex o veraPDF.

## English summary

PDFPulito is a free, offline Windows x64 PDF cleaning, OCR, organization and print-preparation tool. The current 1.0.0 release candidate is not yet validated on native Windows. Both setup and portable archives are unsigned. Source code is available under GNU AGPL v3. Please test with non-sensitive sample files and report reproducible issues.
