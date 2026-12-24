# PDFPulito 1.0.0 — rapporto di collaudo
Data: 24 dicembre 2026. Progetto Pietro Morena. Nessun costo.

## Base
Partenza dall'archivio sorgente e dalla portable 0.9.0, entrambi verificati con SHA-256. L'utente ha confermato il funzionamento della 0.9.0 su Windows. Python, librerie native, dati OCR, veraPDF e JRE Windows riutilizzati senza modificare i binari di terze parti.

## Suite
- Suite completa su Linux CPython 3.12.16: 246 casi, 238 passati, nessun errore, 8 test grafici saltati per display non disponibile. Vedi TEST_LOG_100.txt.
- Suite grafica su Tk 8.6/Xvfb con CPython 3.13, PyMuPDF 1.26.6 ABI3, Pillow 11.1.0, NumPy 2.2.4: 18 esiti positivi, di cui 8 precedentemente saltati, 5 nuovi casi GUI e 5 callback già contate nella suite primaria. Vedi TEST_GUI_100_LOG.txt.
- Totale distinti: 251 superati, nessun fallimento. Test nuovi: verifica degli hash dei chunk, ripresa schema 4, contatori e percorsi non validi, chunk alterati o mancanti, link simbolici, preservazione file estranei, annullamento, rifiuto campi firma, validazione effettiva diagnostica, guida, controlli grafici e visibilità dei pulsanti a 980×670, generazione lista disinstallatore non ricorsiva.
- Diagnostica completa: sei test reali superati (runtime/scrittura, PDF+rotazione, integrità modelli OCR, OCR ita, OCR eng, generazione e validazione PDF/A-2b). Vedi DIAGNOSTICA_100_LINUX.json.
- Stress: PDF sintetico non sparse 1.146.929.323 byte / 112 pagine, pulizia 96 DPI scala di grigi senza OCR, interrotto dopo 17 pagine, tre blocchi SHA-256 verificati, ripreso da 17, 112 pagine finali, nessuna eliminata, originale identico. 31,86 s (elaborazione incluse verifiche e ripresa), RSS Python di picco 485,08 MiB; tempi e RAM dipendono da macchina, DPI e filtri. Vedi STRESS_RESUME_100_LOG.txt.
- Verifica statica di installer e portable, risorse PE e confronto contenuto: INSTALLER_STATIC_TEST_100.txt.

## Limiti
Non è stato possibile collaudare la nuova 1.0.0 su Windows nativo. Restano da testare installazione/aggiornamento/disinstallazione, launcher, OCR e PDF/A in ambiente Windows. Nessuna firma digitale Authenticode. La 1.0.0 è candidata al rilascio stabile dopo verifica Windows. I dati dei vecchi checkpoint non includevano SHA-256 dei blocchi, quindi al primo riavvio il controllo è strutturale e gli hash vengono registrati da quel momento. Dopo arresto anomalo può rimanere lock, checkpoint e file temporanei; non rimuoverli alla cieca. La disinstallazione elimina solo i file noti della release (anche se modificati), e directory vuote: non salvare file personali dentro l'installazione. Il rilevamento finestre aperte in installer è best-effort; chiudere ogni istanza. Nessun nuovo servizio o abbonamento.


## Riscontro utente del 24 dicembre 2026

Pietro Morena ha confermato in chat che ha testato il programma 1.0.0 e che funziona. Il riscontro integra le verifiche statiche dei pacchetti e la suite Linux; non sono documentati i singoli passaggi del collaudo manuale. La release viene predisposta come pre-release RC 1, non stabile.
