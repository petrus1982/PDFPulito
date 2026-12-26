# PDFPulito 1.2.0 — preparazione definitiva / final-version preparation

Build collaudata e pubblicata, non firmata / Tested and published, unsigned build — 26 dicembre 2026.

**Aggiornamento dopo la preparazione / Post-preparation update:** l’autore ha collaudato entrambe le build definitive e autorizzato la pubblicazione. [Release stabile / Stable release](https://github.com/petrus1982/PDFPulito/releases/tag/v1.2.0). Il testo seguente conserva il contesto storico della preparazione.
Pietro Morena • Windows x64 • AGPL v3 • Italiano / English.

## Italiano
Interfaccia Studio con temi chiaro, scuro e sistema, miniature e anteprima comparativa, trascinamento e scala configurabile; sessioni, annulla/ripeti piano pagine, qualità indicativa e stima su campione; OCR offline migliorato.
L'autore ha confermato 11/11 controlli manuali con Adobe Acrobat Reader sulla RC1: vedi docs/QA_ACROBAT_READER_RC1.md. I binari ricompilati devono essere verificati separatamente. Non è certificazione Adobe.
La build usa l'identità stabile PDFPulito (cartelle programma e preferenze della 1.1.0). Prima dell'aggiornamento chiudere tutte le istanze, copiare le preferenze e salvare sessioni/profili. I dati PDFPulito-dev delle anteprime restano separati e intatti: nessuna fusione automatica. Per recuperare una sessione aprire il JSON salvato esplicitamente; non modificare checkpoint.
Portable: estrarre tutto in nuova cartella. Non usare dati riservati per il collaudo; non aggirare blocchi di sicurezza. La 1.1.0 pubblica rimane invariata.

## English
Studio light/dark/system themes, thumbnails, comparison preview, drag/drop, configurable scale, sessions, page-plan undo/redo, advisory quality and sampled size estimate, improved offline OCR.
The author reported 11/11 Acrobat Reader checks passed on RC1 (docs/QA_ACROBAT_READER_RC1.md); rebuilt binaries need separate verification. Not Adobe certification.
The final build uses stable PDFPulito identity and 1.1.0 preference location. Close all instances and back up preferences, sessions and profiles. Preview PDFPulito-dev data remains untouched, with no automatic merge. Open explicitly saved session JSON files to recover them. Do not edit checkpoints.
Extract the entire portable folder into a new directory. Do not bypass security restrictions. No official release, tag, public download page or signing claim until author approval.

## Publication gate
- Verify final CI, SHA-256, licenses, and manual upgrade/Acrobat tests.
- Microsoft analysis of 1.1.0 and SignPath remain distinct from these new unsigned binaries.
- Include corresponding dependency sources: https://github.com/petrus1982/PDFPulito/releases/download/v1.0.0-rc.1/PDFPulito_1.0.0_Dipendenze_Sorgenti.zip (SHA-256 f3d4be4685bfddb398562c9854451b9823fea50401d241e76d5d6abf9c79a108).
- Await explicit authorization for release publication. No paid services.
