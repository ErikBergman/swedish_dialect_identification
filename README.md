# Swedish dialect identification

Ett första maskininlärningsprojekt för att undersöka regionala drag i svenskt tal. Målet är en reproducerbar modell som kan bedöma vilka breda dialektområden ett ljudklipp liknar, med tydligt redovisad osäkerhet.

## Första versionen

- En talare och cirka 10–30 sekunder svenskt tal per klipp.
- Ett litet antal breda regioner, fastställda efter granskning av dataunderlaget.
- En enkel referensmodell före tyngre modeller.
- Utvärdering på tidigare ohörda talare; geografiska metadata behandlas som osäkra etiketter.
- Ett lokalt demo först när modellen har utvärderats.

Projektet är i planeringsfasen. Ingen modell är tränad och inga dataset har hämtats.

## Dokumentation

- [Genomförandeplan](docs/PLAN.md)
- [Datakällor och tillstånd](docs/DATA_SOURCES.md)
- [Experiment och utvärdering](docs/EXPERIMENTS.md)
- [Beslut](docs/DECISIONS.md)
- [Arbetssätt för kodassistenter](AGENTS.md)

## Struktur

`src/swedish_dialect_identification/` reserveras för Pythonkod och `tests/` för tester. Lokala data och modellartefakter ska ligga i ignorerade kataloger. Installation och beroenden läggs till tillsammans med den första körbara datapiloten, så att de kan verifieras i praktiken.
