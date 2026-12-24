# Contribuire a PDFPulito

Sono graditi test riproducibili, suggerimenti, documentazione e correzioni.

1. Indica versione e tipo di pacchetto (installer o portable), Windows e architettura.
2. Descrivi il problema, i passaggi per riprodurlo, ciò che ti aspettavi e ciò che è accaduto.
3. Per OCR/PDF-A, esegui la diagnosi integrata e riporta gli esiti pertinenti. Prima di allegare qualsiasi rapporto, controlla il contenuto.
4. Usa esclusivamente campioni sintetici o materiale che puoi condividere pubblicamente. Non allegare PDF personali, credenziali, indirizzi, documenti riservati o chiavi.
5. Per modifiche al codice: crea un fork, usa Python 3.12, installa le dipendenze in ambiente virtuale e verifica `python -B -m unittest discover -s tests -v`. Per l'archiviazione PDF/A occorre Java 21 e il JAR incluso. I test grafici richiedono un display.
6. Le aggiunte sono proposte nel rispetto della GNU AGPL v3 e delle licenze dei componenti. Non includere codici, modelli o materiali di terze parti senza i relativi diritti e licenze.

Per il collaudo pubblico iniziale sono particolarmente utili: installazione/portable, guida e diagnostica, recupero dopo annullamento, OCR italiano/inglese, generazione PDF/A-2b e prove di stampa. Non caricare file di grandi dimensioni o dati reali in un issue; usa i generatori sintetici del repository.
