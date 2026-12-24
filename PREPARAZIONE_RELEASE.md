# Preparazione pubblicazione 1.0.0 RC 1

Il repository contiene il codice applicativo, le istruzioni, i test, le licenze e le immagini. Non è ancora una distribuzione installabile. I pacchetti Windows 1.0.0 sono compilati e verificati staticamente; è in attesa il test funzionale nativo su Windows 11.

## Componenti necessari prima del build completo e della pubblicazione

I file indicati sotto sono temporaneamente assenti dal repository pubblico. Il kit sorgente della build contiene questi file, ma la loro pubblicazione e quella dei binari sono in attesa del controllo finale di licenze, NOTICE e disponibilità del sorgente corrispondente. Non usare dati OCR o JAR di versione arbitraria.

```
57f73e11f51999432bf7ab22ce55b6f945d5eca1bf824404cfa9ec2e3718c84e  assets/fonts/DejaVuSans.ttf
7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2  tessdata/eng.traineddata
b8f89e1e785118dac4d51ae042c029a64edb5c3ee42ef73027a6d412748d8827  tessdata/ita.traineddata
61f833f6766ca277784fe70b2048161b2ca65ee0de2f3ba092b822ba883c63ac  validator/cli-1.30.4.jar
```

Per origine, licenza e versioni esatte consultare [THIRD_PARTY.md](THIRD_PARTY.md), [tessdata/PROVENIENZA.txt](tessdata/PROVENIENZA.txt), [windows/VALIDATOR_PROVENANCE.txt](windows/VALIDATOR_PROVENANCE.txt) e [windows/BUILD.md](windows/BUILD.md).

La lista di disinstallazione `windows/uninstall_payload.nsh` deve essere rigenerata dal payload effettivo con `windows/uninstall_manifest.py`, come indicato nelle istruzioni. Il workflow Windows manuale sarà aggiunto dopo il completamento dei componenti.

## Checklist

- [x] Sorgente applicativo 1.0.0 predisposto.
- [x] 251 test distinti superati in ambiente Linux.
- [x] Verificata integrità dei pacchetti Windows e dei loro checksum.
- [ ] Disponibilità verificata dei sorgenti corrispondenti delle dipendenze, prima di distribuire i binari.
- [ ] Caricamento e verifica dei quattro allegati di release.
- [ ] Pubblicazione come pre-release con tag v1.0.0-rc.1 (versione interna 1.0.0).
- [ ] Collaudo nativo Windows 11, diagnostica completa, avvio installato e portable.
- [ ] Soltanto dopo il collaudo, valutare una release stabile.

Nessun servizio a pagamento richiesto. Gli eseguibili non sono ancora firmati digitalmente. Usare campioni sintetici e non dati personali nei test.