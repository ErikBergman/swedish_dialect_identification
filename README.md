# Swedish dialect identification

Ett första maskininlärningsprojekt för att undersöka regionala drag i svenskt tal. Målet är en reproducerbar modell som kan bedöma vilka breda dialektområden ett ljudklipp liknar, med tydligt redovisad osäkerhet.

## Första versionen

- En talare och cirka 10–30 sekunder svenskt tal per klipp.
- Ett litet antal breda regioner, fastställda efter granskning av dataunderlaget.
- En enkel referensmodell före tyngre modeller.
- Utvärdering på tidigare ohörda talare; geografiska metadata behandlas som osäkra etiketter.
- Ett lokalt demo först när modellen har utvärderats.

Projektet är i planeringsfasen. Ingen modell är tränad och inga dataset har hämtats.

Koofr-remoten `dialects_app_storage:` är konfigurerad och mapplistning har fungerat i Eriks terminal (2026-11-03). Se [status och överlämning till nästa chatt](docs/HANDOFF.md).

## Dokumentation

- [Genomförandeplan](docs/PLAN.md)
- [Datakällor och tillstånd](docs/DATA_SOURCES.md)
- [Bred källinventering](docs/SOURCE_SURVEY.md)
- [Alla källor: klipp och träningsminuter](docs/SOURCE_VOLUMES.md)
- [Experiment och utvärdering](docs/EXPERIMENTS.md)
- [Datakontrakt](docs/DATA_CONTRACT.md)
- [Beslut](docs/DECISIONS.md)
- [Arbetssätt för kodassistenter](AGENTS.md)

## Struktur

Planerad kodstruktur: `src/swedish_dialect_identification/` för Pythonkod och `tests/` för tester. Lokala data och modellartefakter ska ligga i ignorerade kataloger. Installation och beroenden läggs till tillsammans med den första körbara datapiloten, så att de kan verifieras i praktiken.

## Nästa steg

Granska först NST:s separata metadata. Välj därefter NST och/eller Klang `sv-clean` för en begränsad datapilot; kontrollera regiontäckning och talargrupper. Välj klasser och uppdelning först efter granskningen. Se etapp 1 i planen. SR-spåret väntar på svar från SR.
