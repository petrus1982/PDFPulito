# PDFPulito 1.2.0 — Manuale italiano
Software desktop gratuito per la pulizia, il restauro, l'organizzazione, l'ottimizzazione e la preparazione alla stampa offline dei PDF.
Progetto gratuito e open source di Pietro Morena — licenza GNU AGPL v3. Questa versione stabile 1.2.0 pubblicata è bilingue. [English manual](README_EN.md).

## Windows 10/11 a 64 bit
**Portable:** estrai tutto lo ZIP, poi avvia PDFPulito.exe nella cartella estratta. Mantieni intatta la cartella python e i file del programma. Non è richiesta una precedente installazione di Python o una connessione a Internet. Per la diagnostica è incluso Diagnostica_PDFPulito.bat.

**Installabile:** avvia il file Setup.exe. Installa per il solo utente corrente in %LOCALAPPDATA%\Programs\PDFPulito, crea il collegamento nel menu Start e consente di aggiungere il collegamento sul desktop. Puoi disinstallarlo dalle impostazioni di Windows. Non salva automaticamente i documenti nella cartella di programma.

Gli eseguibili non sono ancora firmati: Windows potrebbe mostrare un avviso SmartScreen. Verifica nome, somma SHA-256 e origine del pacchetto; non aggirare blocchi di sicurezza aziendali. L'ambiente Python 3.12.16 e le dipendenze Windows x64 sono inclusi; OCR opzionale integrato: italiano e inglese inclusi, senza installare Tesseract separatamente.

## Novità 1.2.0 — Studio

Consulta [RC_NOTES.md](RC_NOTES.md) e GUIDA_RAPIDA.txt per temi, sessioni, anteprima, drag & drop, scorciatoie, suggerimenti di qualità, stima delle dimensioni e OCR migliorato. La build usa l'identità stabile 1.1.0. Chiudi tutte le istanze prima di installare, salva sessioni/profili e copia le preferenze. La cartella PDFPulito-dev resta intatta; nessuna fusione automatica. I capitoli seguenti documentano anche gli strumenti delle versioni precedenti.

## Novità della 1.1.0 — interfaccia Italiano/English

- **Lingua / Language** nella barra superiore: seleziona Sistema (automatico), Italiano o English. In automatico si usa la lingua dell’interfaccia Windows: italiano per Windows in italiano, inglese negli altri casi. In Linux si usa la locale. La preferenza è salvata nel profilo utente, in `%APPDATA%\PDFPulito\preferences.json` su Windows e in `$XDG_CONFIG_HOME/PDFPulito/preferences.json` (o ~/.config) su Linux.
- La nuova lingua può essere applicata subito, riavviando la sola interfaccia dopo conferma: coda e impostazioni non salvate vengono azzerate, mentre i file e i profili non vengono modificati. È anche possibile applicarla al prossimo avvio. Il cambio è disabilitato durante elaborazione o anteprima.
- Tradotti menu, pulsanti, schede, finestre, opzioni a scelta, didascalie, progressi, messaggi di convalida prodotti da PDFPulito, guida e diagnostica. I messaggi di librerie di terze parti e le finestre native di Windows possono usare la lingua del sistema. I dati dei documenti non vengono tradotti.
- Formato dei profili JSON e codici interni delle opzioni invariati. In inglese i campi intervallo accettano all/none; anche tutte/nessuna rimangono validi. Lingua dell'interfaccia e OCR sono indipendenti.
- Guide rapide separate: GUIDA_RAPIDA.txt e GUIDA_RAPIDA_EN.txt; manuale italiano qui e [English manual](README_EN.md). Setup bilingue e avviatore con messaggi di emergenza bilingui. Nessun servizio online o costo introdotto.
- La 1.0.0 RC 1 è stata pubblicata su GitHub e SourceForge e collaudata su Windows 11 dall’autore. La 1.2.0 è la release stabile pubblicata e collaudata dall’autore; le versioni precedenti restano disponibili. Gli eseguibili rimangono senza firma Authenticode.

## Novità della 1.0.0 — consolidamento

La 0.9.0 è stata collaudata su Windows dall'utente con esito positivo. La 1.0.0 mantiene gli strumenti precedenti e consolida stabilità e facilità di assistenza.

- **Guida (F1)**: guida rapida consultabile offline, con i flussi consigliati, le precauzioni e le limitazioni dei diversi strumenti. È anche inclusa come GUIDA_RAPIDA.txt.
- **Diagnostica…**: test effettivi su dati sintetici per runtime, scrittura temporanea, PDF con testo e rotazione, integrità dei modelli, OCR italiano e inglese, e opzionalmente generazione PDF/A-2b con validazione veraPDF. Nessun documento personale è aperto; nessun invio o telemetria. Il rapporto JSON è facoltativo e contiene esiti, tempi, versioni e spazio temporaneo libero, senza percorsi o nomi utente. In modalità rapida non esegue PDF/A. Le prove sono eseguibili anche con Diagnostica_PDFPulito.bat nel pacchetto Windows.
- **Ripresa robusta**: controllo di nomi/ordine dei chunk, contatori, numero pagine, percorso e SHA-256 dei blocchi. I checkpoint schema 4 provenienti dalle versioni precedenti vengono controllati strutturalmente (non possedevano hash dei chunk) e acquisiscono gli hash al primo riavvio. I nuovi blocchi vengono registrati con hash. Se il checkpoint è danneggiato, conserva la cartella e scegli una nuova destinazione; nessuna riparazione automatica o contenuto ricostruito. Gli eventuali file estranei nella cartella non vengono rimossi ricorsivamente. L'annullamento è controllato anche durante verifica SHA-256 e copia di pubblicazione.
- **Pulizia**: rifiuta i PDF con campi firma digitale rilevati, oltre ai documenti cifrati; usa una copia non firmata. Evita l'accesso concorrente dalla finestra principale durante il calcolo dell'anteprima e azzera l'anteprima se il documento selezionato non è leggibile.
- **Installazione/disinstallazione**: chiudi tutte le finestre di PDFPulito prima di aggiornare. L'installer cerca finestre con titolo esatto 0.9.0/1.0.0 come avviso aggiuntivo; non è una garanzia contro tutte le istanze in esecuzione. Il nuovo disinstallatore rimuove i soli file noti del payload e le directory rimaste vuote, senza cancellazioni ricorsive; eventuali file estranei e cache non riconosciute restano al loro posto. Non conservare comunque documenti nelle directory del programma. Gli eseguibili restano senza firma Authenticode.
- I motori e i runtime inclusi nella 0.9.0 sono riutilizzati senza nuovi servizi e senza costi. Prima della distribuzione generalizzata, collaudare installazione, disinstallazione, launcher, OCR e PDF/A anche su Windows 11.

## Novità della 0.9.0 — Centro documenti

Apri **Centro documenti…** dal pannello Documenti. Aggiungi più PDF o una cartella, anche con sottocartelle (senza seguire collegamenti simbolici). I documenti elencati sono il lotto per le operazioni; per caricare metadati e segnalibri seleziona un solo PDF. Le copie vengono salvate con nomi non collidenti, senza sovrascrivere i sorgenti.

### Ricerca e testo
- Ricerca una parola o una frase letterale (non espressione regolare), con o senza distinzione di maiuscole, normalizzazione Unicode NFC e degli spazi. Risultati per pagina: file, numero pagina, occorrenze, origine del testo e estratto. Seleziona un risultato per leggere l'estratto o aprire l'anteprima della pagina del file attuale. Se ci sono più di 10.000 pagine corrispondenti, conteggio completo per i file terminati ma elenco limitato alle prime 10.000.
- Opzione OCR italiano, inglese o italiano+inglese sulle sole pagine **senza testo estraibile**. Non rileva automaticamente testo nelle immagini di pagine miste e l'OCR può commettere errori. Nessun indice persistente: risultati in memoria fino all'esportazione esplicita, JSON o CSV. Per impostazione predefinita i rapporti non contengono gli estratti.
- Estrazione TXT UTF-8 per ciascun PDF, con separatori e numeri pagina, OCR opzionale come sopra. Un documento vuoto o con scansioni senza OCR produrrà marcatori di pagina, non una trascrizione inventata.

### Inventario
- Analisi in sola lettura: numero pagine, byte, orientamento, formati ISO A0–A6 o misure personalizzate (tolleranza 2 mm), pagine con testo, pagine con immagini senza testo, altre pagine senza testo, segnalibri, allegati, presenza di XMP, cifratura e campi firma. La classificazione per testo/immagini è un indizio, non misura la qualità OCR né identifica con certezza una scansione.
- Calcolo opzionale SHA-256 e gruppi di duplicati esatti; non elimina o sposta alcun file. Metadati descrittivi solo su esplicita opzione. I PDF protetti sono indicati senza leggerne le pagine. Nessuna certificazione di firma o conformità PDF/A implicita; per PDF/A usa veraPDF in Archivio e sicurezza.
- Esporta JSON (completo con gruppi duplicati) o CSV separato da punto e virgola, compatibile con fogli di calcolo. Nome, percorso e valori dei metadati possono contenere dati personali; controlla prima di condividere.

### Metadati e segnalibri
- Modifica titolo, autore, oggetto e parole chiave nella sezione Info. Opzione svuota tutti i campi Info e rimuovi XMP; non è una funzione di anonimizzazione: testo, immagini, annotazioni e allegati possono conservare dati. Se non selezioni la rimozione XMP, eventuali metadati XMP restano separati e potrebbero non corrispondere al nuovo Info.
- Carica e modifica l'albero dei segnalibri con righe **livello | pagina | titolo**; comincia da livello 1 e non saltare livelli. Quando selezioni Sostituisci, viene ricreato l'albero con destinazioni alle pagine interne, non stili, zoom o collegamenti esterni. Per conservare esattamente i segnalibri originali non attivare la sostituzione. Le modifiche non rasterizzano le pagine: verifica della geometria, testo, resa grafica ridotta e allegati prima della pubblicazione.
- Divisione alle pagine dei segnalibri interni del livello scelto: conserva la prefazione se presente, ordina e deduplica i punti di taglio, crea nuove parti. La divisione (come nell'organizzatore) non conserva riferimenti interattivi, segnalibri, metadati globali o stato PDF/A. I risultati restano PDF normali.
- Il salvataggio dei metadati rifiuta PDF cifrati, PDF con campi firma e PDF che dichiarano PDF/A. Per i PDF protetti con sola password proprietario, anche se si aprono senza password utente, usa prima la rimozione autorizzata della protezione.

### Coda di lavoro
- Combina in ordine fisso pulizia/restauro (profilo standard o profilo JSON dalla finestra principale), compressione senza perdita e PDF/A-2b (DPI e OCR regolabili). Seleziona una o più fasi. La compressione è senza perdita rispetto al file ricevuto dalla fase precedente; pulizia o PDF/A possono ricostruire pagine, perdere interattività e metadati. PDF/A usa veraPDF realmente e viene pubblicato solo se supera la verifica.
- Una copia finale per ogni PDF riuscito. I file intermedi sono temporanei, non vengono pubblicati. In caso di errore prosegue con il PDF successivo; in caso di annullamento conserva solo i PDF già completati, senza checkpoint di ripresa del singolo workflow. I PDF protetti o con campi firma sono esclusi.
- Rapporto dell'ultimo batch (anche estrazione TXT), con conteggi, fasi, dimensioni ed errori. Il progetto non salva documenti nelle proprie cartelle; scegli una destinazione con spazio sufficiente.

### Migliorie e collaudo
- Chiusura dei timer delle finestre gestita in modo esplicito, per evitare callback dopo la chiusura.
- Controllo uniforme della cifratura negli strumenti precedenti, anche quando il PDF ha password utente vuota e restrizioni proprietario.
- CLI: python productivity_cli.py --help (nel pacchetto Windows: python\python.exe productivity_cli.py --help). Comandi search, extract, inventory, workflow, document-info, document-edit, split-bookmarks. Il parametro query della CLI può essere registrato dalla cronologia della shell; per ricerche sensibili preferisci l'interfaccia.
- Funzionamento offline con le stesse dipendenze incluse nella 0.8.0; nessun servizio, account o abbonamento nuovo.

## Novità della 0.8.0 — Archivio, sicurezza e conversioni

Apri **Archivio e sicurezza…** dal pannello Documenti. Nella nuova finestra trovi cinque schede:

- **PDF/A**: genera PDF/A-2b da tutte le pagine o da una selezione, da 72 a 600 DPI, con OCR integrato facoltativo italiano/inglese. La conformità viene controllata realmente con veraPDF 1.30.4 (Java 21 incluso nel pacchetto Windows). Il file viene pubblicato solamente se il profilo 2b è superato. È anche possibile controllare un PDF/A già esistente. L'archivio riproduce le pagine rasterizzate: conservazione dell'aspetto, non dei vettori, firme, moduli, allegati o testo originale; l'OCR ricostruisce un livello ricercabile, non garantisce trascrizione perfetta. A 20 megapixel per pagina la risoluzione può essere ridotta automaticamente e viene segnalata.
- **Password**: cifratura AES-256 R6 con password apertura e password proprietario diverse (8–40 caratteri), conferma dei valori, permessi di stampa/copia/modifica/annotazione. Protezione e rimozione producono una nuova copia. Per PDF cifrati è richiesta l'autorizzazione del proprietario. Restrizioni PDF non equivalgono a DRM. Le password non vengono salvate in profili, rapporti o file di log; non esiste funzione di recupero. Non usare per modificare documenti firmati.
- **Oscuramento**: carica il file, mostra la pagina, disegna rettangoli o cerca una parola/frase nel testo estraibile. Verifica visivamente tutte le occorrenze (la ricerca non legge automaticamente testo dentro immagini), rimuovi eventuali selezioni sbagliate e usa Esporta copia oscurata. Tutte le pagine sono ricostruite esclusivamente dai pixel bonificati, senza copiare oggetti, testo, annotazioni, link, allegati, metadati o livelli nascosti originari. Il risultato perde il testo selezionabile e non modifica il file originale. Controlla sempre che ogni informazione sensibile sia coperta.
- **Confronto**: confronto pagina per pagina (posizionale, non riallinea inserimenti/spostamenti), con risoluzione e soglia pixel regolabili, testo estraibile e misure. Anteprima A/B/differenze in rosso. Report JSON con numeri ed esiti, senza contenuto testuale. Un risultato uguale alla soglia non è una prova di identità digitale.
- **Conversioni**: PDF verso PNG, JPEG o TIFF separato per ogni pagina, selezione pagine e DPI; immagini JPEG/PNG/TIFF anche multipagina verso nuovo PDF, ordine modificabile, rispetto orientamento EXIF e trasparenza su bianco. La risoluzione di importazione determina le dimensioni fisiche delle pagine.

I nuovi strumenti lavorano offline e non sovrascrivono gli originali o le destinazioni già esistenti. Le copie sono verificate prima di essere pubblicate; il lavoro su pagine procede per blocchi e può essere annullato (la scrittura di un singolo PDF cifrato può richiedere tempo). Non salvare i propri documenti all'interno della cartella del programma. Consigliato spazio libero adeguato alla dimensione dei sorgenti e delle copie temporanee.

CLI opzionale: `python security_cli.py --help` (nel pacchetto Windows, `python\python.exe security_cli.py --help`). Le password sono chieste in modo interattivo, non passate nella riga di comando. L'oscuramento usa l'interfaccia per la selezione visiva.

## Novità della 0.7.0 — Stampa professionale

La nuova finestra **Stampa professionale…** crea un nuovo PDF pronto per la stampa: geometrie fisiche in millimetri, impaginazione e segni vettoriali. Non invia direttamente alla stampante e non modifica o rasterizza le pagine sorgenti. Sono mantenute le funzionalità della 0.6.0.

### Impaginazione e misure
- Formato foglio A0–A6 o personalizzato (10–2000 mm), verticale/orizzontale, fino a 8 righe × 8 colonne, margini e distanza tra celle configurabili. La coda contiene uno o più PDF nell'ordine mostrato; puoi riordinarli con le frecce. Gli intervalli (es. 1,3-5) si riferiscono alla sequenza globale delle pagine: selezione crescente, prima di creare coppie e fascicoli.
- **Sequenziale**: riempie i riquadri da sinistra a destra, dall'alto in basso. Con duplex crea facciate alternate e aggiunge un retro bianco se necessario.
- **Ripetizione**: ripete ciascuna pagina selezionata il numero di copie indicato. L'impaginato può contenere elementi di pagine diverse. Per ripetere una coppia fronte-retro usa la modalità dedicata.
- **Adatta al riquadro**: ridimensiona e centra mantenendo le proporzioni. **Dimensione reale**: 100%, rifiuta una pagina che non entra. **Formato personalizzato**: riquadro di taglio a misure esatte (ad esempio 85 × 55 mm per un biglietto); adatta il contenuto proporzionalmente, senza deformare. Lo spazio residuo è bianco. La rotazione opzionale sceglie 90° se permette un migliore adattamento (non corregge il contenuto come la rotazione OCR).
- **Riferimenti di taglio**: otto segmenti vettoriali neri da 0,35 pt agli angoli del riquadro di taglio (o dell'elemento reale), esterni di 0,5 mm e di lunghezza regolabile. I margini e gli spazi minimi sono convalidati per evitare di invadere il riquadro; non sono riferimenti di registro, abbondanze o separazioni colore. Verifica l'anteprima e le dimensioni effettive prima della stampa.

### Fronte-retro e fascicolazione
- **Fronte-retro abbinato**: accoppia le pagine selezionate successive (1-2, 3-4, ecc.); se manca un retro, lascia quella posizione bianca. Le copie replicano la coppia. La facciata posteriore rispecchia le posizioni dei riquadri ma non il testo.
- Ribaltamento **Lato lungo** o **Lato corto**: su foglio verticale il lato lungo è verticale, su foglio orizzontale è orizzontale. In base al lato scelto vengono scambiate colonne o righe. Le misure di taglio delle coppie sono allineate: con Dimensione reale, eventuali discrepanze >0,1 mm vengono rifiutate.
- **Taglio in pile**: distribuisce la sequenza affinché, mantenendo i fogli in ordine, il taglio della griglia e la raccolta delle pile da sinistra a destra e dall'alto in basso ricostruiscano l'ordine originale. Con duplex tratta coppie fronte-retro e applica il ribaltamento scelto. Per una rubrica fronte-retro, carica pagine alternate e scegli la griglia 2×2.
- **Libretto**: 2 pagine per facciata, foglio orizzontale e lato corto, ordine classico (es. 8 pagine: 8-1, 2-7, 6-3, 4-5). Inserisce bianchi fino a multipli di 4; è possibile suddividere in fascicoli specificando il numero massimo di fogli per fascicolo (0: tutti insieme). Il margine di rilegatura è applicato ai due lati della piega centrale, in aggiunta allo spazio fra celle. Negli altri modi il margine di rilegatura è sul bordo del ribaltamento, specchiato sul retro.
- **Solo fronti / Solo retri**: esporta le rispettive facciate nell'ordine dei fogli, per una stampa manuale; conserva i bianchi necessari. L'ordine di reinserimento nel vassoio e la stampa fronte-retro effettiva dipendono dal modello della stampante. Prima di stampare l'intera tiratura, fai una prova su un foglio e verifica registro, lato e orientamento.

### Numerazione, filigrana, timbri
- **Pagina logica**: numero progressivo della pagina nella selezione, ripetuto sulle copie e mantenuto nell'ordine del libretto. **Facciata**: numero complessivo della facciata prima dell'eventuale separazione fronti/retri. Numero iniziale, prefisso, dimensione e posizione regolabili; numero pagina nell'elemento, numero facciata nel margine superiore o inferiore (Centro per facciata equivale a Basso centro).
- **Filigrana**: testo centrato sugli elementi non vuoti, angolo da -90° a +90°, colore, dimensione e opacità. **Timbro**: testo posizionabile con colore e dimensione.
- **Logo**: PNG o JPEG fino a 40 MB e 20 megapixel; il logo è ridimensionato al massimo a 1800 pixel per lato, mantiene proporzioni e trasparenza, posizione e dimensione configurabili. Si sovrappone al contenuto. Verificare eventuali sovrapposizioni e la leggibilità.
- I testi aggiunti sono testo PDF vettoriale ricercabile con il font DejaVu Sans incluso. Sono supportati caratteri presenti in tale font (ad es. lettere accentate e simbolo euro); i caratteri non disponibili generano un messaggio di errore. Non è un sistema di firma digitale né una filigrana di sicurezza non rimovibile.

### Utilizzo
1. Premi **Stampa professionale…**. I PDF presenti nella finestra principale vengono aggiunti alla coda; puoi aggiungerne altri, rimuoverli e riordinarli.
2. Scegli uno dei sette profili: 4 pagine su A4, 2 pagine A5 su A4, 8 biglietti 85×55 su A4, 8 biglietti fronte-retro, 4 pile fronte-retro, Libretto A4 → A5 e Numerazione A4. Regola le opzioni nelle schede **Foglio**, **Elementi** e **Aggiunte**. I profili JSON sono salvabili e ricaricabili, distinti da quelli di pulizia e ottimizzazione; il file logo non è incluso nel profilo e va selezionato nuovamente.
3. Premi **Aggiorna anteprima**: la facciata è renderizzata dallo stesso motore PDF dell'esportazione. Il contatore indica foglio, fronte/retro, formato e disposizione delle pagine logiche. Usa le frecce per ispezionare ogni facciata.
4. Premi **Esporta PDF per la stampa…** e scegli un nuovo nome. L'output preserva testo, OCR, immagini originali e grafica vettoriale tramite moduli PDF. Annotazioni e moduli visibili vengono appiattiti quando possibile; segnalibri, link, metadati globali, allegati, firme digitali e altre proprietà interattive non sono trasferiti. PDF cifrati non supportati. Il PDF deriva dal sorgente, non rappresenta una copia con firma valida. Non è una cancellazione sicura dei contenuti fuori ritaglio.
5. Il motore elabora facciate in piccoli lotti, verifica le sorgenti con SHA-256 prima/dopo, crea un temporaneo e pubblica il risultato completo senza sovrascrivere. In caso di interruzione ordinaria nessun output parziale viene pubblicato; dopo arresto anomalo può rimanere una cartella temporanea. Non riprende a metà fascicolo. Lascia spazio libero adeguato (spesso quanto i sorgenti o più, soprattutto ripetendo immagini tra lotti).
6. Apri il nuovo PDF nel lettore e stampa a **dimensioni effettive / 100%**, selezionando carta e ribaltamento corretti. Disattiva adattamento, impaginazione multipla e modalità libretto del driver perché sono già state applicate. Verifica prima un foglio fisico; le tolleranze della stampante e del taglio non vengono simulate.

### Riga di comando
```
python print_cli.py documento.pdf -o libretto.pdf --preset "Libretto A4 → A5"
python print_cli.py fronte.pdf retro.pdf -o biglietti.pdf --preset "8 biglietti fronte-retro"
python print_cli.py documento.pdf -o impaginato.pdf --profile mio_profilo.json --logo logo.png
```
Il risultato è un rapporto JSON su stdout, progressi su stderr. La cartella di destinazione deve esistere.

## Novità della 0.6.0 — Ottimizzazione e profili personalizzati

La nuova finestra **Ottimizza PDF…** è indipendente dai filtri della pulizia e dall'organizzatore. Lavora sui PDF originali aggiunti nella coda e può combinare ritaglio, adattamento di formato e compressione in questo ordine. Tutte le funzioni sono offline, senza nuove dipendenze o servizi a pagamento.

### Compressione regolabile
- **Senza perdita**: comprime gli stream PDF, le immagini non compresse e i font con codifica senza perdita; impacchetta gli oggetti PDF. Non modifica risoluzione e qualità delle immagini e non rasterizza il testo. Conserva normalmente la struttura (segnalibri, metadati ecc.) se non si usa anche il cambio formato.
- **Immagini JPEG**: qualità JPEG da 40 a 95 e DPI obiettivo da 72 a 600. Il riscrittore immagine nativo ricomprime le immagini compatibili, ridimensionando quelle con risoluzione superiore alla soglia (obiettivo + 15 dpi o 10%); alcuni formati, immagini bitonali, maschere e casi complessi non sono ricompressi. Non rende le pagine in immagini: testo digitale, OCR e vettori rimangono oggetti PDF. Qualità e risoluzione inferiori possono degradare immagini e scansioni.
- **Nessuna**: applica soltanto le modifiche geometriche.
- Se il PDF ricompresso è più grande del documento di partenza (o di quello ritagliato/formattato), manteniamo la versione non ricompressa come copia indipendente. Nessuna percentuale è garantita. Il cambio formato può comunque aumentare la dimensione totale.

### Ritaglio automatico e manuale
- **Automatico**: rileva l'estensione del contenuto osservando una miniatura RGB fino a 144 dpi; conservativo sui fondi quasi bianchi (rileva pixel con almeno un canale sotto 250) e include i nomi/box di testo digitale estratto. Lascia un bordo di sicurezza regolabile; non modifica le pagine completamente bianche. Fondi colorati/scuri o bordi dello scanner potrebbero impedire il ritaglio: usa il restauro o il manuale in questi casi. Segni molto chiari o sottili potrebbero non essere rilevati.
- **Manuale**: inserisci i millimetri da rimuovere sui quattro lati visibili oppure trascina un rettangolo sull'anteprima originale; i margini vengono calcolati automaticamente. È valido anche per PDF con rotazione o CropBox esistente. Applica i medesimi margini a tutte le pagine richieste.
- Usa **Pagine** (tutte, oppure ad esempio 1,3-5) per applicare ritaglio e formato a pagine specifiche. L'intervallo è relativo al singolo documento e deve essere valido per ciascun PDF; la compressione riguarda tutto il documento.
- **Attenzione:** il ritaglio modifica la CropBox, non oscura o cancella informazioni in modo sicuro. Contenuto fuori dall'area visibile può essere recuperabile. Verifica le anteprime prima dell'esportazione; non usare il ritaglio per dati riservati.

### Uniformazione dimensioni
- A0, A1, A2, A3, A4, A5, A6 e personalizzato (10–2000 mm), orientamento automatico (basato sulla geometria dopo il ritaglio) / verticale / orizzontale, margine bianco in millimetri. Il contenuto viene centrato e scalato proporzionalmente senza deformazione o rasterizzazione.
- Quando si cambia formato, il documento viene ricostruito in lotti di otto pagine. Le annotazioni e i campi modulo delle pagine formattate vengono appiattiti; la struttura interattiva (link, segnalibri, allegati e metadati globali) non viene conservata. Le pagine non selezionate sono copiate senza adattamento, ma i link globali vengono omessi. Per documenti interattivi conserva e preferisci l'originale.
- PDF protetti da password o con campo firma rilevato vengono rifiutati in questa finestra; non usare documenti firmati per produrre copie con firma valida.

### Interfaccia e batch
1. Premi **Ottimizza PDF…** nella finestra principale. I PDF già caricati sono importati nella nuova coda.
2. **Aggiungi PDF** o **Aggiungi cartella…**, opzionalmente includendo le sottocartelle. Le cartelle nascoste e i collegamenti simbolici non vengono seguiti. Seleziona un PDF e il numero di pagina: l'anteprima mostra il contorno mantenuto e il formato geometrico di uscita, non simula gli artefatti JPEG.
3. Scegli una modalità di compressione, il ritaglio e il formato; puoi combinare o applicare separatamente le operazioni. Per il ritaglio manuale visualizza prima una pagina e trascina il rettangolo mantenuto.
4. Scegli una cartella di destinazione e premi **Avvia ottimizzazione**. La coda viene congelata prima di iniziare. Il suffisso _ottimizzato e, se necessario, _2, _3, ecc. evita conflitti tra nomi uguali. I file vengono elaborati uno alla volta in background; il registro mostra esito, dimensioni e pagine modificate. Un errore non blocca gli altri documenti.
5. Gli originali non vengono sovrascritti: SHA-256 prima e dopo, risultato preparato in temporanea e pubblicato solo quando validato. Durante le chiamate native di compressione/salvataggio l'annullamento attende la fine della fase in corso. I file completati rimangono salvati, il documento in corso non viene pubblicato se annullato prima del commit; una chiusura anomala può lasciare file temporanei. Non c'è ripresa all'interno del singolo PDF ottimizzato; le funzioni di pulizia continuano a usare i propri checkpoint. Lascia spazio libero sufficiente per risultati e intermedi, soprattutto quando cambi formato.
6. Anche la finestra principale di pulizia permette ora di aggiungere tutti i PDF di una cartella e delle sottocartelle, mantenendo le impostazioni e la ripresa della pulizia esistenti.

### Profili personalizzati
Cinque profili di ottimizzazione predefiniti: compressione conservativa, archivio compatto, invio e-mail, scansioni da stampare e solo ritaglio automatico. **Salva profilo…** esporta tutte le impostazioni correnti in un file JSON portabile; **Carica profilo…** le ripristina. I profili di pulizia e ottimizzazione sono distinti, con schema, tipi e valori verificati. Non contengono i documenti o i percorsi della coda. I file profilo già esistenti non vengono sovrascritti: salva con un nuovo nome. Per la portable puoi conservare i profili in una cartella a tua scelta (non dentro la directory di installazione).

### Riga di comando
Con Python e le dipendenze disponibili:

```
python optimize_cli.py documento.pdf -o risultati --preset "Archivio compatto"
python optimize_cli.py cartella -o risultati --recursive --profile mio_profilo.json
```
L'output JSON riporta l'esito dei singoli file; i progressi sono su stderr. La cartella di uscita deve esistere.

## Novità della 0.5.0 — Organizzazione dei PDF

La versione 0.4.0 è stata scaricata e collaudata dall'utente su Windows 11 con esito positivo. La 0.5.0 mantiene il motore di pulizia, rotazione, OCR e restauro e aggiunge una finestra indipendente **Organizza pagine…**.

- Unisci più PDF nell'ordine di caricamento o in un ordine personalizzato (anche alternando pagine di documenti diversi).
- Riordina le pagine trascinando una o più righe prima o dopo un'altra. Per spostamenti lontani usa **Sposta a posizione…**; la posizione è quella iniziale del blocco nel nuovo ordine.
- Miniature e anteprima ingrandita di ogni pagina. Visualizzazione a gruppi di 36 pagine con navigazione e salto a posizione; la selezione si conserva tra le schermate. **Deseleziona** azzera anche le selezioni fuori dalla schermata.
- Seleziona pagine non consecutive con Ctrl/Shift o **Seleziona intervalli…** (es. 1,3-5). **Estrai selezionate** esporta nell'ordine corrente; **Salva PDF completo** esporta tutta la composizione.
- **Dividi ogni N pagine** crea parti sequenziali della lunghezza indicata (anche una pagina per PDF). **Dividi dopo selezionate** crea una parte dopo ogni posizione selezionata: l'ultima pagina non produce un file vuoto.
- **Cerca duplicati** raggruppa pagine con identica resa RGB renderizzata fino a 144 dpi (limite 3 milioni di pixel), dimensioni fisiche e testo estratto. Non cerca copie soltanto simili; pagine con link, annotazioni o moduli sono escluse. Le copie successive sono evidenziate e selezionate, ma nessuna pagina viene rimossa automaticamente. **Confronta gruppo** mostra la prima pagina e una copia; **Rimuovi copie rilevate…** richiede conferma e mantiene la prima occorrenza. È un confronto conservativo alla risoluzione di analisi, non la prova che due oggetti PDF siano identici a qualsiasi zoom.
- **Rimuovi selezionate** rimuove soltanto dalla composizione; **Annulla modifica** ripristina fino a dieci modifiche di caricamento, rimozione o riordino.
- Copia diretta degli oggetti PDF, senza applicare filtri o rasterizzare: preserva il testo ricercabile, le immagini e la grafica vettoriale. Vengono copiate annotazioni e campi modulo supportati dal motore, ma i link vengono omessi deliberatamente perché potrebbero puntare a pagine rimosse o riordinate. Segnalibri, firme, allegati, metadati globali e altri elementi interattivi complessi non sono garantiti; conserva sempre il sorgente.
- I PDF vengono copiati in lotti, i risultati sono preparati in file temporanei nella cartella di destinazione e pubblicati solo dopo controllo di integrità dei sorgenti (SHA-256 prima e dopo). I file esistenti non vengono sovrascritti; in caso di annullamento ordinario o errore vengono eliminati i risultati parziali creati dall'operazione. Un arresto improvviso del sistema potrebbe lasciare file temporanei o alcune parti già pubblicate. Lascia spazio libero almeno pari ai PDF di uscita, con ulteriore margine soprattutto per volumi grandi. L'organizzatore è distinto dai checkpoint del motore di pulizia; in caso di interruzione è necessario riavviare l'esportazione.

### Utilizzo dell'organizzatore
1. Aggiungi i documenti nella finestra principale e premi **Organizza pagine…**, oppure apri l'organizzatore e aggiungili direttamente. La nuova composizione usa le pagine originali, non applica le selezioni o i filtri di pulizia della finestra principale.
2. Trascina le pagine nel nuovo ordine, eventualmente selezionando più righe. Le miniature sono caricate progressivamente. Usa le frecce o **Vai a pagina…** oltre la schermata corrente.
3. Per cercare copie, premi **Cerca duplicati**, controlla le pagine evidenziate e confrontale; solo dopo verifica conferma **Rimuovi copie rilevate…**. Puoi anche scegliere singolarmente le righe da rimuovere.
4. Scegli **Salva PDF completo**, **Estrai selezionate** o una delle modalità **Dividi**. Scegli una nuova destinazione; i sorgenti non sono toccati.
5. Se vuoi applicare pulizia, OCR o restauro al documento organizzato, apri il PDF esportato nella finestra principale.

### Riga di comando per l'organizzatore
Con Python e le dipendenze disponibili:
```
python organizer_cli.py unisci risultato.pdf primo.pdf secondo.pdf
python organizer_cli.py estrai input.pdf estratto.pdf 1,3-5
python organizer_cli.py dividi input.pdf destinazione --pages-per-file 20 --prefix Documento
python organizer_cli.py duplicati primo.pdf secondo.pdf
```
L'ultimo comando mostra soltanto i gruppi candidati, senza rimuoverli. Le destinazioni esistenti vengono rifiutate. I risultati di collaudo sono nei log e nella checklist del sorgente.

## Novità della 0.4.0 — Restauro avanzato

- **Ritaglia bordi scuri dello scanner:** individua bande quasi uniformemente scure, sottili e contigue ai bordi esterni. Ne verifica la transizione verso la pagina chiara; non ritaglia bande più larghe del 12% di ciascun lato. Conserva il contenuto rimanente e aggiorna la dimensione fisica. È diverso dal ritaglio generico dei margini bianchi.
- **Correzione ombre e fondo irregolare (0–100):** stima a risoluzione ridotta la variazione lenta dell’illuminazione, corregge il fondo in fasce di memoria limitata, limita l’amplificazione nelle aree scure e attenua la correzione sui colori saturi.
- **Riduci puntini scuri isolati:** interviene solo su piccolissimi punti scuri neutri distanti da altri segni scuri e su fondo chiaro. La soglia dipende dai dpi. Non è un algoritmo per cancellare grandi macchie, timbri, firme o segni a contatto col testo.
- **Formato di uscita:** Originale (default), A3, A4, A5, con orientamento verticale, orizzontale o automatico in base alla pagina dopo la rotazione; margine minimo da 0 a 30 mm (default 5 mm). Il contenuto viene centrato e adattato proporzionalmente, senza tagliare o stirare, su sfondo bianco. Si applica a tutte le pagine conservate, anche digitali e non selezionate per la pulizia; con Originale la pipeline precedente resta invariata.
- **Confronto prima/dopo:** vista affiancata già disponibile, ora anche vista alternata in un pannello più grande, scala fisica comune (disattivabile), dimensioni fisiche prima e dopo e indicazione dei filtri applicati. Se cambiano pagina o impostazioni, premi F5 per ricalcolare. L’anteprima è ridotta e le analisi sui pixel possono differire dal PDF finale.
- **Profilo Restauro avanzato:** abilita bordi, ombre, puntinatura, raddrizzamento e filtri moderati; conserva le scelte di formato e rotazione. I nuovi filtri sono disattivati nel profilo standard.
- Coda di più PDF: elaborazione sequenziale per evitare utilizzo eccessivo di RAM; puoi ora saltare i risultati già esistenti solo dopo conferma e riprendere gli altri file senza sovrascrivere. Riepilogo di bordi ritagliati, pagine filtrate per ombre, pagine con punti rimossi e pagine formattate.
- Checkpoint schema 4: termina i lavori della 0.3.0-beta.3 nella versione precedente o usa una destinazione nuova.
- Base di partenza: beta.3, collaudata dall'utente sul suo PC Windows 11 con esito positivo. La 0.4.0 è stata successivamente collaudata dall'utente con esito positivo su Windows 11.

### Utilizzo consigliato

1. Aggiungi un PDF di prova. Per scansioni testuali scegli “Restauro avanzato” dalla lista profili; per documenti fotografici usa il profilo leggero e lascia disattivati i filtri di restauro aggressivi.
2. Regola singolarmente i tre nuovi controlli. Fai attenzione a punteggiatura isolata, note a matita, timbri e immagini a piena pagina: gli algoritmi sono euristici, non infallibili. Il filtro dei bordi riconosce soprattutto bande uniformi attaccate all'esterno; bande interne, irregolari, molto larghe o bordi scuri di foto possono non essere riconosciuti o essere scambiati per bordi dello scanner.
3. Per uniformare tutte le pagine, scegli A3/A4/A5 e orientamento fisso e margine minimo. Auto mantiene l’orientamento di ciascuna pagina (quindi possono esserci formati verticali e orizzontali diversi). Per applicare soltanto la formattazione, imposta “Pagine da pulire: nessuna”: il testo e la grafica restano vettoriali se presenti, e l’impaginazione avviene mediante una copia PDF. L'impaginazione su un nuovo formato può appiattire annotazioni e campi modulo, non conserva collegamenti o firme; conserva sempre l'originale.
4. Aggiorna l'anteprima, alterna originale/risultato o usa la vista affiancata a scala comune. Completa l'elaborazione e controlla il documento finale.

## Novità della 0.3.0-beta.3
- Opzione indipendente **Rotazione automatica di tutte le pagine** (disattivata per impostazione predefinita). Per le scansioni confronta le quattro direzioni tramite OCR nativo italiano/inglese su un'anteprima a risoluzione limitata. Per il testo digitale usa la direzione dominante delle righe, senza rasterizzare le pagine conservate.
- Comandi manuali per la pagina corrente: 90° in senso orario o antiorario, 180°, Mantieni 0° (blocca l'auto), Ripristina (elimina il vincolo manuale). La rotazione manuale è relativa alla pagina originale visualizzata e ha precedenza sull'automatica.
- Il dialogo Seleziona pagine consente di specificare rotazioni per più pagine, per esempio 2:90,4:180,5:0.
- Anteprima comparativa e riepilogo delle pagine ruotate automaticamente, manualmente e di quelle con orientamento incerto.
- I nuovi pacchetti sono ricompilati con NSIS 3.11. L'utente ha riferito di aver installato e collaudato con esito positivo sia la beta 0.3.0-beta.2 sia la beta.3.

## Novità della 0.3.0-beta.2
- OCR nativo di MuPDF/Tesseract, eseguito dentro il processo, senza avviare un programma esterno.
- Modelli ufficiali tessdata_fast italiano e inglese inclusi in entrambe le distribuzioni, con verifica SHA-256 prima dell’elaborazione. È possibile scegliere ita, eng o ita+eng.
- Avviatore e installer Windows ricompilati con NSIS 3.11 e metadati 0.3.0-beta.2.
- I pacchetti sono candidati beta: collaudati sul motore Linux; il nuovo OCR e l’installer devono ancora essere collaudati su Windows reale. L’utente ha riferito esito preliminare positivo della precedente portable 0.3.0-beta.1.

## Novità della 0.3.0-beta.1
- Selezione distinta per ciascun PDF: pulizia di tutte le pagine, nessuna o intervalli (es. 1,3-5), più eliminazione manuale.
- Le pagine non selezionate sono copiate senza filtri. L’eliminazione manuale prevale e richiede conferma nell’interfaccia; è vietato eliminare manualmente tutte le pagine.
- L’anteprima indica anche se una pagina è esclusa dalla pulizia o destinata all’eliminazione.
- Profilo opzionale “Stampa: fondo bianco” e regolazione dello sbiancamento dei toni chiari quasi neutri, da usare con prudenza su note a matita e disegni sbiaditi.
- Verifica SHA-256 integrale del documento sorgente all’avvio e prima della scrittura del risultato; il salvataggio viene bloccato se il sorgente è cambiato.
- Riepilogo distinto fra pagine eliminate manualmente, bianche rimosse, non elaborate, digitali conservate e dpi ridotti.



## Novità della beta precedente
- Logo originale, icona Windows multirisoluzione.
- Interfaccia italiana con palette blu petrolio e verde acqua, anteprime affiancate di uguale larghezza, zoom e barre di scorrimento.
- Navigazione precedente/successiva e tasti Ctrl+O / F5.
- Dimensione dei file, conteggio pagine, barra con percentuale e modalità colore in italiano.
- Installabile e portable con runtime incluso, senza abbonamenti o licenze a pagamento.

## Uso
- Aggiungi uno o più PDF e scegli una pagina nell'anteprima.
- Per ciascun PDF selezionato, usa “Seleziona pagine…” per indicare gli intervalli da pulire o eliminare; “nessuna” nel primo campo consente di eliminare pagine senza applicare filtri.
- Scegli un profilo o regola singolarmente contrasto, nitidezza e pulizia del fondo.
- Aggiorna l'anteprima e verifica soprattutto pagine sbiadite, fotografie, note a margine e timbri.
- Scegli una cartella di destinazione (se non indicata, viene utilizzata la cartella di ciascun originale).
- Avvia l'elaborazione. Il risultato ha suffisso _pulito.pdf. L'originale non viene sovrascritto; un file di destinazione già esistente blocca l'operazione.
- L'interruzione è cooperativa: attende la pagina in corso. Il programma salva l'avanzamento; per riprendere scegli gli stessi file, gli stessi parametri, le stesse selezioni di pagine e la stessa destinazione. I checkpoint delle versioni precedenti non sono compatibili con la 0.4.0 (schema 4). Termina i lavori nella vecchia beta o scegli una nuova destinazione. I risultati completati possono essere saltati previa conferma senza modificarli.
- Il checkpoint è una cartella temporanea nascosta con nome .NOME_pulito.pdf.pdfpulito accanto all'output. Non cancellarla se desideri riprendere. Se il file lock è rimasto dopo un arresto anomalo e non è possibile verificare il processo, conserva la cartella del checkpoint e scegli una nuova destinazione. Non rimuovere i dati di ripresa alla cieca.

## Rotazione delle pagine
La rotazione è indipendente dai filtri di pulizia: si applica anche alle pagine non selezionate per la pulizia, tranne quelle eliminate. Se vuoi soltanto ruotare il PDF, imposta “Pagine da pulire: nessuna” in Seleziona pagine; le pagine vengono copiate con rotazione PDF, conservando il contenuto vettoriale e il testo nei limiti del motore di copia. Se applichi filtri alla scansione, la rotazione dell'immagine viene eseguita prima del raddrizzamento e dell'OCR; la dimensione fisica viene adeguata a 90°/270°.
I pulsanti della pagina corrente accumulano angoli in senso orario rispetto all'originale; Mantieni 0° impedisce l'automatismo su quella pagina e Ripristina rimuove l'impostazione manuale. Le rotazioni sono distinte per ciascun PDF.
L'automatismo è prudente: testo scarso, direzioni miste, fotografie o disegni senza testo affidabile possono restare invariati. Non è una garanzia contro ogni errore, specialmente per scansioni deteriorate o lingue diverse dall'italiano e dall'inglese. Controlla l'anteprima e imposta manualmente le correzioni in caso di dubbio. La ricerca OCR su quattro direzioni può rallentare sensibilmente PDF molto lunghi; il controllo è pagina per pagina, in memoria limitata.
La rotazione automatica non richiede di attivare l'OCR ricercabile, né installare software esterno. Il controllo fine delle inclinazioni (raddrizzamento) rimane distinto.

## OCR integrato (opzionale)
Attiva il segno di spunta “OCR integrato (testo ricercabile, offline)” e scegli italiano (ita), inglese (eng) o entrambe le lingue (ita+eng). Non serve alcuna installazione aggiuntiva né una connessione a Internet. Mantieni intatta la cartella tessdata.
Il riconoscimento si applica alle pagine rasterizzate; con “Conserva pagine con testo digitale” attivo, quelle riconosciute come digitali sono copiate senza OCR aggiuntivo. Le pagine non selezionate sono copiate senza OCR. Per forzare l’OCR sulle scansioni selezionate, verifica le impostazioni.
Con OCR abilitato, l’immagine è incorporata dal motore nativo e la qualità JPEG non controlla direttamente la dimensione finale. L’interruzione è cooperativa: attende la conclusione della pagina in corso. Controlla il testo ricercabile e la leggibilità del risultato. Il riconoscimento può contenere errori, in particolare su scansioni sbiadite.
Per altre lingue (CLI), fornisci una cartella compatibile via TESSDATA_PREFIX contenente tutti i modelli della combinazione richiesta. I modelli inclusi sono verificati prima dell’uso.
Documentazione: https://pymupdf.readthedocs.io/en/latest/classes/pixmap.html#Pixmap.pdfocr_tobytes
Fonte dei modelli: https://github.com/tesseract-ocr/tessdata_fast

## Documenti grandi
- Elaborazione pagina per pagina e checkpoint in gruppi di 15 pagine, senza mantenere tutte le immagini in RAM.
- Limite di default: circa 20 milioni di pixel per pagina; per formati enormi i dpi sono abbassati automaticamente e il report indica quante pagine hanno subito la riduzione.
- La composizione finale usa salvataggi PDF incrementali. La RAM dipende comunque dalla complessità delle strutture interne, dal motore PDF e dalle dimensioni delle singole pagine.
- Lascia spazio libero sufficiente per sorgente, parti temporanee e risultato finale (prudenzialmente diversi GB per documenti voluminosi).
- Collaudato con un file sintetico reale da 1.146.929.323 byte (1,068 GiB), 112 pagine; i risultati dipendono da risoluzione e complessità delle scansioni. Il test non è un benchmark generale delle prestazioni su Windows.

## Limitazioni attuali
- I PDF protetti da password devono essere sbloccati mediante un metodo autorizzato prima dell'importazione.
- La pulizia delle scansioni comporta la rasterizzazione e può alterare colori, simboli, scritte deboli o elementi grafici. Conserva sempre l'originale.
- Rimozione pagine bianche e ritaglio sono opzionali e possono essere imprecisi; verifica il risultato. Il ritaglio cambia il formato fisico. Il raddrizzamento lavora su inclinazioni leggere, non capovolgimenti o deformazioni prospettiche.
- Il riconoscimento delle pagine digitali è euristico. Le pagine contenenti disegni vettoriali senza testo possono essere rasterizzate. Anche per le pagine copiate senza filtri, le firme digitali, i moduli, i segnalibri, i collegamenti interni, gli allegati, i livelli e i metadati non sono garantiti; le annotazioni rasterizzate possono diventare parte dell'immagine. Non usare il file per sostituire originali firmati o archivi a valore legale.
- L'anteprima usa risoluzione ridotta e non mostra il livello testuale OCR.
- L’avviatore e l’installer NSIS della nuova beta sono ricompilati ma non ancora firmati o collaudati su Windows reale.
- AGPL v3 scelta per rispettare la licenza del motore PyMuPDF. Il codice sorgente è incluso. Le librerie esterne mantengono le proprie licenze (PyMuPDF AGPL, Pillow HPND, NumPy BSD-3-Clause). La release 1.0.0 RC 1 è pubblicata su GitHub e SourceForge; la 1.1.0 è stabile e pubblicata.

## Riga di comando (facoltativa)
Con Python e le dipendenze disponibili:
```
python cli.py input.pdf output.pdf --dpi 300 --deskew --clean 60 --ocr --language ita
python cli.py input.pdf output.pdf --pages 1,3-5 --delete-pages 2 --whiten 50
python cli.py input.pdf output.pdf --pages nessuna --auto-rotate --rotate-pages 2:90,5:0
python cli.py input.pdf output.pdf --border-crop --shadow 80 --spot-remove --paper-size A4 --format-orientation Verticale --margin-mm 5 --ocr --language ita
python cli.py input.pdf output.pdf --pages nessuna --paper-size A5 --format-orientation Orizzontale --margin-mm 10
```
Per riprendere ripeti lo stesso comando. Per avere tutte le opzioni:
```
python cli.py --help
```
Per eseguire i test:
```
python -m unittest discover -s tests -v
```

## Collaudi della versione precedente (Linux, 21 dicembre 2026)
- 7 test automatici superati, inclusi ripresa, protezione dei file esistenti, pulizia, ritaglio, OCR inglese e limitazione dei dpi.
- PDF sintetico misto da 240 pagine (80 digitali e 160 scansioni): 240 pagine in uscita, 12,25 s a 72 dpi.
- PDF sintetico da 138.291.550 byte (12 pagine): 12 pagine in uscita, 5,96 s a 150 dpi; risultato 43.709.320 byte.
- Tempi misurati sul sistema di test, esclusa la generazione dei PDF sorgente; non sono una promessa di prestazioni su Windows. Il test a 138 MB usa immagini casuali e misura soprattutto il carico dei byte, non la leggibilità.
- I registri dei test sono inclusi nel pacchetto.

## Collaudo precedente oltre 1 GiB (motore, Linux, beta 0.2)
- Sorgente: 1.146.929.323 byte, 112 pagine scansione sintetica, non sparse.
- Impostazioni: 150 DPI, scala di grigi, pulizia 45, contrasto 10, nitidezza 25.
- Tempo di elaborazione: 49,07 s, picco RSS del processo di prova 349,98 MiB (include generazione del documento).
- Risultato: 38.013.589 byte, tutte le 112 pagine presenti, controllate prima, centrale e ultima tramite rendering. SHA-256 della sorgente verificato identico.
- Test riproducibile: STRESS_GIGABYTE.py e STRESS_GIGABYTE_LOG.txt inclusi nel sorgente. Questo risultato riguarda un PDF sintetico; non dimostra risultati identici per tutti i PDF reali.

## Collaudo interfaccia beta
GUI avviata su Linux/Tkinter con display virtuale Xvfb; caricamento, anteprima comparativa e zoom verificati. Il tentativo di usare Wine nell'ambiente Linux si è interrotto per errore interno di Wine; i pacchetti Windows sono stati compilati ma non ancora eseguiti su un sistema Windows reale.

## Collaudo della nuova beta 0.3
Vedere TEST_LOG_030_BETA.txt, STRESS_GIGABYTE_030_LOG.txt e CHECKLIST_030.md nel pacchetto sorgente.

## Collaudo beta 0.3.0-beta.2
Vedere CHECKLIST_032.md e TEST_LOG_032_BETA.txt.

## Collaudo beta 0.3.0-beta.3
Vedere CHECKLIST_033.md, TEST_LOG_033_BETA.txt, STRESS_GIGABYTE_033_LOG.txt, INSTALLER_STATIC_TEST_033.txt nel sorgente.

## Collaudo 0.4.0
Vedere CHECKLIST_040.md, TEST_LOG_040.txt, STRESS_GIGABYTE_040_LOG.txt e i log di compilazione e verifica statica nel pacchetto sorgente. La verifica del motore avviene su Linux; il collaudo visuale GUI e l'esecuzione di Windows nativo rimangono da eseguire sul PC dell'utente.

## Collaudo 0.5.0
Vedere CHECKLIST_050.md, TEST_LOG_050.txt, STRESS_ORGANIZER_050_LOG.txt e i log di compilazione e verifica statica. L'esecuzione nativa della nuova versione su Windows rimane da verificare sul PC dell'utente; il motore è stato collaudato su Linux.
