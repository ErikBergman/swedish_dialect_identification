# Swedish dialect identification

Ett första maskininlärningsprojekt för att undersöka regionala drag i svenskt tal. Målet är en reproducerbar modell som kan bedöma vilka breda dialektområden ett ljudklipp liknar, med tydligt redovisad osäkerhet.

## Första versionen

- En talare och cirka 10–30 sekunder svenskt tal per klipp.
- Ett litet antal breda regioner, fastställda efter granskning av dataunderlaget.
- En enkel referensmodell före tyngre modeller.
- Utvärdering på tidigare ohörda talare; geografiska metadata behandlas som osäkra etiketter.
- Ett lokalt demo först när modellen har utvärderats.

Ett litet Koofr/rclone-POC fungerar: tre NST-klipp (432 kB, 13,5 sekunder) har importerats till Koofr och lästs därifrån till RAM med verifierade kontrollsummor och signalmått. Avbrott och omstart är provade. Ingen modell är tränad.

Ingen lokal ljudcache eller full datasetsynkronisering används. Piloten behöver cirka 19 MiB lokalt för metadata och manifest och uppmättes till under 100 MiB sammanlagd RSS för Python/rclone. Se [körkommandon, gränser och mätningar](docs/STREAMING_POC.md) samt [överlämningen](docs/HANDOFF.md).

## Dokumentation

- [Genomförandeplan](docs/PLAN.md)
- [Körbart Koofr/rclone-POC](docs/STREAMING_POC.md)
- [Datakällor och tillstånd](docs/DATA_SOURCES.md)
- [Bred källinventering](docs/SOURCE_SURVEY.md)
- [Alla källor: klipp och träningsminuter](docs/SOURCE_VOLUMES.md)
- [Experiment och utvärdering](docs/EXPERIMENTS.md)
- [Datakontrakt](docs/DATA_CONTRACT.md)
- [Beslut](docs/DECISIONS.md)
- [Arbetssätt för kodassistenter](AGENTS.md)

## Struktur

POC-skripten finns under `scripts/` och testerna under `tests/`. De använder Pythons standardbibliotek och lokalt installerad rclone, utan nya Pythonberoenden. Python 3.14.4 och rclone 1.75.2 har verifierats. Lokala metadata/manifest ligger i ignorerade `data/` och resultat i `runs/`. Senare produktionskod kan flyttas till `src/swedish_dialect_identification/`.

## Nästa steg

Transportdelmålet är uppnått. Före ett ML-försök behöver NST:s motstridiga talar-/regionuppgifter utredas och ett större, fortfarande begränsat urval väljas. Inga klasser eller uppdelningar är låsta. SR-spåret väntar på svar från SR.
