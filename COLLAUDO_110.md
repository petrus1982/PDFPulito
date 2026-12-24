# PDFPulito 1.1.0 — rapporto di collaudo (24 dicembre 2026)

Base verificata: sorgenti e portable della 1.0.0 RC 1, con SHA-256 coincidenti con gli allegati GitHub. Dipendenze binarie e dati OCR della 1.0.0 riutilizzati senza modifiche; nessuna nuova libreria runtime. Il codice resta GNU AGPL v3.

## Verifiche svolte
- Linux CPython 3.12.16; PyMuPDF 1.26.6, Pillow 13.0.0, NumPy 2.3.5, Java 21.
- Suite preesistente: 251 test rilevati; 238 superati, 13 saltati perché display grafico non disponibile.
- Suite specifica localizzazione: 12 test rilevati; 10 superati, 2 saltati perché display non disponibile. Inclusi preferenze, scelta automatica, conversione di valori a schermo su Tcl, profili italiani compatibili, traduzione messaggi e diagnostica reale rapida con OCR italiano/inglese.
- Totale: 263 test rilevati, 248 superati, 15 saltati, nessun errore nelle prove eseguite.
- I test del motore includono PDF/A reale validato con veraPDF, protezione, OCR, stampa, ottimizzazione, gestione pagine, recupero e verifica dei sorgenti. Nessuna prova del programma eseguibile su Windows reale disponibile in questo ambiente.
- I 15 test con display richiedono un ambiente GUI; Xvfb non ha potuto avviarsi. La verifica grafica Windows, delle finestre native, del setup e del cambio lingua immediato è da completare dall'utente.
- Il catalogo copre testi e messaggi specifici dell'applicazione; messaggi di librerie di terze parti, etichette delle finestre native di Windows e codici tecnici nei rapporti possono mantenere la lingua del sistema o la forma originale. Non dichiarare una traduzione esaustiva delle librerie esterne.
- È una build candidata, non firmata e non pubblicata. La release 1.0.0 RC 1 non è stata modificata.

## Checklist Windows 10/11 x64 (da eseguire)
1. Verificare SHA-256 dei pacchetti; avviare setup e selezionare Italiano, quindi installare. Aprire il programma e verificare titolo 1.1.0.
2. Avviare portable estraendo tutto. Provare la lingua System, Italiano e English; chiudere e riaprire per verificare la preferenza. Provare applicazione immediata e successivo avvio.
3. In ciascuna lingua aprire tutte le finestre (pulizia/rotazione, organizzazione, ottimizzazione, stampa, archivio/sicurezza, centro documenti, guida, diagnostica). Verificare le opzioni a discesa, il corretto passaggio della selezione al motore e che nessun controllo sia tagliato.
4. Caricare un vecchio profilo JSON; elaborare una copia di prova con OCR italiano e inglese, rotazione, salvataggio, ripresa, PDF/A, composizione e stampa. Verificare l'originale invariato.
5. Eseguire Diagnostica completa in entrambe le lingue, esportare il rapporto JSON, verificare gli esiti e la lingua delle descrizioni.
6. Disinstallare l'installabile, ripetere il setup in inglese. Verificare che disinstallazione non elimini documenti estranei e che la portable continui a funzionare.
7. Segnalare problemi con schermate e documenti sintetici/non sensibili. Verificare Windows prima di pubblicare su GitHub e SourceForge.

Costi: €0. Nessun servizio a pagamento attivato. Versione 1.1.0 candidata.

## Verifica dei pacchetti compilati
- Setup NSIS 3.11 Unicode: 2 tabelle linguistiche per l'installazione e 2 per la disinstallazione.
- L'installer supera il test di integrità di 7-Zip, ed è stato estratto e confrontato tramite SHA-256 con tutti i 4.370 file del payload: nessuna differenza.
- Portable: CRC ZIP validi, 4.370 file con SHA-256 identici al payload.
- Entrambi gli eseguibili Windows (setup e launcher) hanno intestazione PE e risorsa versione 1.1.0.0 valide.
- Confronto con la portable 1.0.0 RC 1: 3.981 file del runtime Python, 5 asset, 4 dati OCR e 318 file del validatore identici byte per byte.
- Nessuna firma Authenticode applicata. Le prove storiche sulle versioni precedenti incluse nei sorgenti non sono risultati della 1.1.0.
