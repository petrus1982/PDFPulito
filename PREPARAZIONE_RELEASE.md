# Preparazione pubblicazione 1.0.0 RC 1

Il repository contiene il codice applicativo, le istruzioni, i test, le licenze e le immagini. La distribuzione installabile e portable è disponibile nella [pre-release pubblica](https://github.com/petrus1982/PDFPulito/releases/tag/v1.0.0-rc.1). I pacchetti Windows 1.0.0 sono compilati e verificati staticamente; l'autore ha confermato il funzionamento della nuova build su Windows 11 il 24 dicembre 2026.

## Componenti necessari prima del build completo e della pubblicazione

I file indicati sotto non sono inclusi nell'albero Git. Il kit sorgente della build pubblicato tra gli allegati contiene questi file. È stato predisposto un supplemento dei sorgenti e un [rapporto di verifica](docs/VERIFICA_DIPENDENZE_1.0.0.md). Non usare dati OCR o JAR di versione arbitraria.

```
57f73e11f51999432bf7ab22ce55b6f945d5eca1bf824404cfa9ec2e3718c84e  assets/fonts/DejaVuSans.ttf
7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2  tessdata/eng.traineddata
b8f89e1e785118dac4d51ae042c029a64edb5c3ee42ef73027a6d412748d8827  tessdata/ita.traineddata
61f833f6766ca277784fe70b2048161b2ca65ee0de2f3ba092b822ba883c63ac  validator/cli-1.30.4.jar
```

Per origine, licenza e versioni esatte consultare [THIRD_PARTY.md](THIRD_PARTY.md), [tessdata/PROVENIENZA.txt](tessdata/PROVENIENZA.txt), [windows/VALIDATOR_PROVENANCE.txt](windows/VALIDATOR_PROVENANCE.txt) e [windows/BUILD.md](windows/BUILD.md).

La lista di disinstallazione `windows/uninstall_payload.nsh` deve essere rigenerata dal payload effettivo con `windows/uninstall_manifest.py`, come indicato nelle istruzioni. Il [workflow Windows](.github/workflows/windows-build.yml) e [windows/build_ci.py](windows/build_ci.py) sono predisposti per una ricompilazione verificabile da Git e input hash-pinned; controllare l'esito nei log Actions. La pre-release precedente non viene modificata.

## Checklist

- [x] Sorgente applicativo 1.0.0 predisposto.
- [x] 251 test distinti superati in ambiente Linux.
- [x] Verificata integrità dei pacchetti Windows e dei loro checksum.
- [x] Verificata accessibilità dei sorgenti delle dipendenze principali; scaricati MuPDF, JDK Temurin e sorgenti veraPDF; supplemento pronto.
- [x] Caricamento e verifica dei cinque allegati (tre artefatti originali, supplemento e checksum RC 1) di release.
- [x] Pubblicazione come pre-release con tag v1.0.0-rc.1 (versione interna 1.0.0).
- [x] Funzionamento della 1.0.0 su Windows 11 confermato dall'autore; dettagli dei singoli test manuali non documentati.
- [ ] Valutare una release stabile dopo gli ulteriori collaudi manuali e i riscontri degli utenti.

Tutti e cinque gli allegati sono stati verificati per dimensione e digest SHA-256; i cinque URL di download hanno risposto HTTP 200. Nessun servizio a pagamento richiesto. Gli eseguibili non sono ancora firmati digitalmente. Usare campioni sintetici e non dati personali nei test.