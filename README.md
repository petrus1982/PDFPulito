# PDFPulito

> **PDFPulito 1.2.0 — versione stabile / stable release.** Collaudata dall'autore su Windows (installabile e portable), 286 test automatizzati superati, 4.956 file verificati. Interfaccia Studio, temi chiaro/scuro/sistema, anteprima comparativa, sessioni e OCR migliorato. Unsigned / non firmata.

[Setup](https://github.com/petrus1982/PDFPulito/releases/download/v1.2.0/PDFPulito_1.2.0_Windows_Setup_unsigned.exe) · [Portable](https://github.com/petrus1982/PDFPulito/releases/download/v1.2.0/PDFPulito_1.2.0_Windows_Portable_unsigned.zip) · [SHA-256](https://github.com/petrus1982/PDFPulito/releases/download/v1.2.0/SHA256.txt) · [Sorgenti e kit / Source and kit](https://github.com/petrus1982/PDFPulito/releases/tag/v1.2.0) · [Build verificata](https://github.com/petrus1982/PDFPulito/actions/runs/51926132621)

**Pulizia, restauro e organizzazione di PDF, completamente offline.**

Progetto open source di Pietro Morena, pensato per Windows 10/11 a 64 bit. Gratuito, senza account e senza invio dei documenti a servizi online.

**[Pietro Morena Software — Portale ufficiale / Official portal](https://petrus1982.github.io/)** · [Pagina di PDFPulito](https://petrus1982.github.io/progetti/pdfpulito/) · [English project page](https://petrus1982.github.io/en/projects/pdfpulito/)

**[Canale YouTube ufficiale / Official YouTube channel](https://www.youtube.com/@PietroMorenaSoftware)**

> La precedente versione 1.1.0 rimane disponibile nello storico. I pacchetti della 1.2.0 sono stati collaudati personalmente dall’autore il 26 dicembre 2026.

![Interfaccia Studio 1.2.0 — tema chiaro](https://petrus1982.github.io/assets/pdfpulito-1.2.0-it-light.png)

![Interfaccia Studio 1.2.0 — tema scuro](https://petrus1982.github.io/assets/pdfpulito-1.2.0-it-dark.png)

## Funzionalità

- Interfaccia italiana e inglese, lingua Windows automatica o scelta manuale memorizzata. Guide, diagnostica e installer bilingui. La lingua OCR resta indipendente da quella dell'interfaccia.

- Pulizia delle scansioni, regolazione fondo/contrasto, nitidezza, riduzione ombre e puntinatura, rotazione automatica e manuale, raddrizzamento.
- OCR integrato italiano e inglese, ricerca nei documenti e produzione di PDF con livello di testo.
- Organizzazione delle pagine: unione, divisione, estrazione, riordino, individuazione di duplicati.
- Compressione, ridimensionamento del formato e ritaglio.
- Preparazione alla stampa: impaginazione multipla, libretti, fronte-retro, numerazione, filigrane.
- PDF/A-2b con convalida veraPDF, protezione PDF, oscuramento rasterizzato, conversioni, confronto, inventario, metadati e segnalibri.
- Elaborazione in lotti, annullamento e ripresa della pulizia a checkpoint, diagnostica e guida offline.

## Download

La **[release stabile 1.2.0](https://github.com/petrus1982/PDFPulito/releases/tag/v1.2.0)** è disponibile. Verifica gli SHA-256 prima dell’uso. Le [versioni precedenti](https://github.com/petrus1982/PDFPulito/releases) restano disponibili.

- **Installabile Windows x64:** avvia il setup dopo aver verificato origine e SHA-256. Chiudi tutte le istanze del programma prima di aggiornare.
- **Portable Windows x64:** estrai l'intero ZIP in una nuova cartella, quindi avvia PDFPulito.exe. Non spostare soltanto l'eseguibile.
- **Sorgenti:** archivio completo della build, con componenti, istruzioni di compilazione e rapporto di collaudo. Non confondere gli ZIP automatici di GitHub con il pacchetto portable.
- **Sorgenti integrativi delle dipendenze:** archivio dei sorgenti esatti MuPDF, Temurin, veraPDF e moduli Java identificati. Vedi [verifica delle dipendenze](docs/VERIFICA_DIPENDENZE_1.0.0.md).
- **SHA-256:** file di controllo degli artefatti della 1.2.0.

I binari non sono firmati Authenticode. Non aggirare blocchi di sicurezza aziendali. Usa copie di documenti non riservati per i primi test.

## Diagnostica

Dalla schermata principale, premi **Diagnostica…**. Il test usa un documento sintetico, creato localmente. Controlla la scrittura temporanea, il motore PDF, i modelli OCR, il riconoscimento di testo italiano e inglese e, in modalità completa, PDF/A-2b con veraPDF.

![Diagnostica offline (1.0.0)](docs/diagnostics_100.png)

La 1.1.0 ha superato 248 test automatizzati e le verifiche di integrità di tutti i 4.370 file di setup e portable; 15 prove GUI non sono state eseguite in ambiente automatizzato. L'autore ha confermato il funzionamento su Windows 11. Consulta il [rapporto di collaudo](COLLAUDO_110.md), il [manuale italiano](MANUALE_IT.md), l'[English manual](README_EN.md), la [guida rapida italiana](GUIDA_RAPIDA.txt) e la [English quick guide](GUIDA_RAPIDA_EN.txt).

## Compilazione e contributi

Il codice applicativo è Python. Per i test del sorgente occorrono Python 3.12 a 64 bit, le dipendenze in requirements.txt, Tk e Java 21 (veraPDF). Per dettagli sulla preparazione di installer e portable, consulta [windows/BUILD.md](windows/BUILD.md). I dati OCR, il font e il JAR ufficiale sono contenuti nell'archivio sorgente della build, disponibile tra gli allegati della release; per ricostruire il payload dalla repository vedere [PREPARAZIONE_RELEASE.md](PREPARAZIONE_RELEASE.md). Le licenze e i riferimenti dei rispettivi progetti sono conservati. Il runtime Windows completo è negli asset della release, non nella cronologia Git.

**[Roadmap 2027 / Development roadmap](ROADMAP.md)** — priorità di consolidamento e proposta 1.3.0 / consolidation priorities and proposed 1.3.0.

Prima di aprire una segnalazione leggi [CONTRIBUTING.md](CONTRIBUTING.md). Non pubblicare documenti personali, password o rapporti contenenti dati sensibili. Per sicurezza consulta [SECURITY.md](SECURITY.md).

## Code signing policy / Politica di firma digitale

PDFPulito non è ancora firmato. La candidatura gratuita a SignPath Foundation è stata inviata il 24 dicembre 2026; non è disponibile alcuna approvazione della firma. Consulta la [politica di firma digitale e privacy](docs/CODE_SIGNING.md) e la [compilazione Windows verificabile](.github/workflows/windows-build.yml). La precedente RC 1 resta invariata.

## Licenza

Il codice di PDFPulito è distribuito con **GNU Affero General Public License v3**, vedi [LICENSE](LICENSE). Per provenienza, versione, sorgenti e licenze dei componenti terzi, vedi [THIRD_PARTY.md](THIRD_PARTY.md) e le relative licenze incluse. Il progetto non è affiliato a Microsoft, Artifex o veraPDF.

## English summary

PDFPulito is a free, offline Windows x64 PDF cleaning, OCR, organization and print-preparation tool. Version 1.2.0 includes the new Studio interface, sessions, comparative previews and improved OCR, in addition to the Italian/English interface, documentation, diagnostics and installer. The author confirmed successful Windows 11 operation. Both setup and portable archives are unsigned. Source code is distributed under GNU AGPL v3. See the [English manual](README_EN.md) and [release downloads](https://github.com/petrus1982/PDFPulito/releases/tag/v1.2.0).
