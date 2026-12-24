# PDFPulito 1.0.0 RC 1 — verifica tecnica delle dipendenze

Data: 24 dicembre 2026. Nessuna modifica al codice applicativo o alle build Windows già collaudate. Il titolare Pietro Morena ha confermato il funzionamento su Windows 11; non sono documentati i singoli passaggi del test manuale. I tre artefatti originali corrispondono ai checksum pubblicati nel file SHA-256 iniziale.

## Provenienza e sorgenti

- PyMuPDF 1.26.6 (AGPL v3): [release PyPI](https://pypi.org/project/PyMuPDF/1.26.6/). L'archivio ufficiale del sorgente è incluso in PDFPulito_1.0.0_Sorgenti.zip. SHA-256 verificato contro PyPI: `a2b4531cd4ab36d6f1f794bb6d3c33b49bda22f36d58bb1f3e81cbc10183bd2b`. Il setup.py indica MuPDF 1.26.11; [archivio esatto ufficiale](https://mupdf.com/downloads/archive/mupdf-1.26.11-source.tar.gz) scaricato e verificato come tar.gz, con sottoprogetti e relative licenze, incluso Tesseract. SHA-256 calcolato: `eee47fdb64de309124df21081d4a4da4ad0e917824ab2ed68fc8008f6b523979`. [Tag MuPDF](https://github.com/ArtifexSoftware/mupdf/tree/1.26.11), commit d189cc13194a1e32026b6161b543df02c120aac2.
- Python 3.12.16: [sorgente CPython](https://www.python.org/ftp/python/3.12.16/Python-3.12.16.tgz) e [ricetta build standalone 20261215](https://github.com/astral-sh/python-build-standalone/tree/20261215). Il checksum della distribuzione Windows corrisponde a quello fornito dalla release ufficiale. La ricetta è inclusa nel supplemento.
- Pillow 13.0.0 e NumPy 2.3.5: checksum dei wheel Windows confrontati con PyPI, esito positivo. Sorgenti ufficiali: [Pillow](https://pypi.org/project/Pillow/13.0.0/#files), [NumPy](https://pypi.org/project/numpy/2.3.5/#files). Le licenze originali e quelle delle librerie incorporate sono presenti nel runtime.
- veraPDF CLI 1.30.4: JAR originale, SHA-256 `61f833f6766ca277784fe70b2048161b2ca65ee0de2f3ba092b822ba883c63ac`. Verificati e scaricati i sorgenti dei 20 moduli Maven con metadati incorporati nel JAR, oltre a JCommander, Rhino, Saxon-HE, XML Resolver e StAX Utils identificati dai POM. Il supplemento include anche le quattro repository alla versione v1.30.4 (apps, library, parser, validation-profiles), con POM e licenze originali, e le fonti della build. Consultare SOURCE_LINKS.tsv e SHA256SUMS.txt nel supplemento.
- Eclipse Temurin Windows x64 21.0.13.1+2: [release ufficiale](https://github.com/adoptium/temurin21-binaries/releases/tag/jdk-21.0.13.1%2B2). Il file release incorporato identifica SOURCE 8799347eca78 e BUILD_SOURCE 8d9fd6fa96e5066571a13823b07c2934e5958d8b. [JDK source ufficiale](https://github.com/adoptium/temurin21-binaries/releases/download/jdk-21.0.13.1%2B2/OpenJDK21U-jdk-sources_21.0.13.1_2.tar.gz) scaricato e confrontato con SHA-256 ufficiale (427e3eaec042f61c93258b5a42c86f3ddbad45a2ba95132dd4a3e3c07414bc8c); incluso nel supplemento con [ricetta build esatta](https://github.com/adoptium/temurin-build/tree/8d9fd6fa96e5066571a13823b07c2934e5958d8b). La cartella legal e NOTICE del JRE originale è inclusa nei pacchetti Windows.
- NSIS 3.11: [sorgenti e release ufficiale](https://sourceforge.net/projects/nsis/files/NSIS%203/3.11/). Il setup e il launcher NSIS sono ricompilati con gli script applicativi distribuiti.
- Tesseract: sorgente nel tar ufficiale MuPDF; modelli tessdata_fast eng/ita ufficiali, hash SHA-256 verificati, licenza Apache 2.0 inclusa: [repository](https://github.com/tesseract-ocr/tessdata_fast).
- DejaVu Sans: font e licenza originali in assets/fonts; [progetto ufficiale](https://dejavu-fonts.github.io/).

## Licenze e integrità

Controllata la presenza nel portable di LICENSE AGPL v3, licenze PyMuPDF/Pillow/NumPy, PSF Python, licenze font e modelli OCR, NOTICE/legali del JRE e dei documenti di licenza/NOTICE conservati nel JAR veraPDF. I componenti originali non sono stati modificati. Questo è un controllo tecnico di provenienza, accessibilità dei sorgenti e integrità degli archivi, non una certificazione legale né una scansione esaustiva delle vulnerabilità. Conservare il supplemento affiancato ai binari pubblicati e mantenere disponibili i riferimenti ufficiali. Il codice applicativo è GNU AGPL v3; le dipendenze mantengono le proprie licenze.

## Pubblicazione

Non alterare installer e portable già verificati. La release resta candidata RC 1, con tag v1.0.0-rc.1, anche dopo il collaudo positivo. I pacchetti originali sono affiancati dal nuovo ZIP sorgenti delle dipendenze; usare la versione aggiornata del file RC SHA-256 per i quattro artefatti. Non caricare i documenti personali né credenziali.

## Riferimenti esatti PyPI

| File | SHA-256 | Sorgente ufficiale |
|---|---|---|
| pymupdf-1.26.6.tar.gz | `a2b4531cd4ab36d6f1f794bb6d3c33b49bda22f36d58bb1f3e81cbc10183bd2b` | [Download](https://files.pythonhosted.org/packages/ec/d7/a6f0e03a117fa2ad79c4b898203bb212b17804f92558a6a339298faca7bb/pymupdf-1.26.6.tar.gz) |
| pillow-13.0.0.tar.gz | `cdcd1ba258178f7356d74170c9a81ba4eab6a5d55748bc402a5a2a6fe6be3510` | [Download](https://files.pythonhosted.org/packages/ce/a4/9cc30690a394a8305e8be4c9036aa16d0dfddadd09079860b582f562496d/pillow-13.0.0.tar.gz) |
| numpy-2.3.5.tar.gz | `784db1dcdab56bf0517743e746dfb0f885fc68d948aba86eeec2cba234bdf1c0` | [Download](https://files.pythonhosted.org/packages/76/65/21b3bc86aac7b8f2862db1e808f1ea22b028e30a225a34a5ede9bf8678f2/numpy-2.3.5.tar.gz) |

## Supplemento predisposto

- `PDFPulito_1.0.0_Dipendenze_Sorgenti.zip`: 199,815,192 byte; 36 file; test ZIP senza errori.
- SHA-256: `f3d4be4685bfddb398562c9854451b9823fea50401d241e76d5d6abf9c79a108`.
- `PDFPulito_1.0.0-rc.1_SHA256.txt` contiene i quattro hash.
