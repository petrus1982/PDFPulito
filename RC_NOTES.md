# PDFPulito 1.2.0 RC 1 — Studio

**Candidata non pubblicata / Unpublished release candidate** — 25 dicembre / December 2026  
Pietro Morena • Windows x64 • GNU AGPL v3 • Italiano / English

## Italiano
- Interfaccia Studio con temi chiaro, scuro e sistema, miniature, anteprima comparativa, trascinamento dei PDF e scala configurabile.
- Salvataggio e ripresa delle sessioni, annulla/ripeti del piano pagine, analisi indicativa della qualità e stima delle dimensioni su un campione.
- OCR locale italiano/inglese con normalizzazione opzionale dell'illuminazione, strumenti di restauro e rotazione, rimozione pagine, compressione, organizzazione, stampa e PDF/A.
- I documenti originali non vengono sovrascritti. I file di sessione e i report possono contenere percorsi locali: condividere solo dopo verifica.
- Versione installabile e portable. Estrai tutta la cartella portable, non soltanto l'EXE. Non firmata; verifica provenienza e SHA-256, non aggirare blocchi di sicurezza.
- Questa RC mantiene le cartelle e l'identità di installazione delle anteprime (PDFPulito-dev), separate dalla stabile 1.1.0; chiudi la vecchia anteprima prima di installarla. Non si tratta ancora della build stabile definitiva.

## English
- Studio interface with light, dark and system themes, thumbnails, comparison preview, PDF drag and drop and configurable scaling.
- Save and restore sessions, undo/redo page plans, advisory quality analysis and sampled output-size estimates.
- Offline Italian/English OCR with optional illumination normalization; restoration, rotation, page removal, compression, organization, print tools and PDF/A.
- Original documents are not overwritten. Session files and reports may contain local paths: inspect before sharing.
- Installer and portable builds. Extract the entire portable folder, not only the EXE. Unsigned: verify provenance and SHA-256; do not bypass security controls.
- This RC retains the preview installation identity and configuration directories (PDFPulito-dev), isolated from stable 1.1.0; close the previous preview before installing. It is not yet a final stable build.

## Collaudo / Verification
L'autore ha confermato il 25/12/2026 il funzionamento delle anteprime 1.2.0-dev e 3.1.0-dev sul proprio PC. L'esecuzione CI originale di PDFPulito ha superato 285 test, la diagnostica e il confronto integrale di 4.953 file tra portable e installazione: https://github.com/petrus1982/PDFPulito/actions/runs/51805607043 . Le nuove build RC richiedono un nuovo collaudo; non trasferire automaticamente la conferma manuale ai nuovi binari.
The author confirmed the previews worked on his own PC on 25 December 2026. The original PDFPulito CI run passed 285 tests, diagnostics and full comparison of 4,953 installed/portable files. Rebuilt RC binaries require fresh verification.

## Componenti e sorgenti / Components and source
The pinned runtime, wheels, OCR data and veraPDF/JRE inputs remain unchanged. See THIRD_PARTY.md and docs/VERIFICA_DIPENDENZE_1.0.0.md. The exact candidate source revision plus the existing corresponding dependency source supplement must accompany binary distribution. Supplement: https://github.com/petrus1982/PDFPulito/releases/download/v1.0.0-rc.1/PDFPulito_1.0.0_Dipendenze_Sorgenti.zip — SHA-256 f3d4be4685bfddb398562c9854451b9823fea50401d241e76d5d6abf9c79a108. This is a technical check, not legal certification or exhaustive vulnerability assessment.

## Checklist prima della pubblicazione stabile / Before stable publication
- [ ] Review the new build log, exact SHA-256 and actual screenshots, then test on Windows 11 with non-confidential copies, including interoperability with a separate PDF reader (Adobe Acrobat Reader not yet tested).
- [ ] Resolve the pending Microsoft analysis of the *previous* 1.1.0 portable and consider a fresh submission for the new binaries; no old determination automatically applies to different hashes.
- [ ] Verify signing status; do not claim a signature or certification unless confirmed. Choose stable installation identity, test in-place upgrade and retain user preferences, then compile and test final stable binaries.
- [ ] Authorize publication; attach installer, portable, exact source, corresponding dependency sources and checksums to GitHub and SourceForge. Verify actual downloads and checksums; submit WinGet with exact final URL and hash only after security checks.
- [ ] Update existing bilingual portal pages, screenshots and download links without changing URLs or sitemaps unnecessarily; update AlternativeTo only after release verification. No paid services.
