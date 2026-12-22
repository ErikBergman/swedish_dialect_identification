# Swedish dialect identification

Ett maskininlärningsprojekt för att undersöka regionala drag i svenskt tal. Nästa större RixVox-körning använder födelseort som geografisk proxy enligt Eriks beslut. Faktisk geografisk precision och osäkerhet ska utvärderas. De tidigare piloterna med uppväxtort och lokala dialektprov finns kvar för jämförelse.

## Träna födelseortsmodellen på iMac M1

[Installation, start, resurser och bokmärken](docs/RIXVOX_BIRTHPLACE.md). Efter installation från en ren klon:

```bash
bash scripts/train_birthplace.sh
```

Samma kommando återupptar efter ett avbrott. Rich visar faserna och återstående tid. Träningen sparar efter varje batch och skapar namngivna bokmärken efter varje epok. Hela flödet bygger sina egna metadata och features från offentliga källor.

## Första versionen

- En talare och cirka 10–30 sekunder svenskt tal per klipp.
- Geografiska etiketter med tillräcklig detalj för ortsanknytning; klassindelning fastställs efter datagranskning. Enbart stora regioner som ”Norrland” räcker inte.
- En enkel referensmodell före tyngre modeller.
- Utvärdering på tidigare ohörda talare; geografiska metadata behandlas som osäkra etiketter.
- Ett lokalt demo för den utvärderade fyrortsmodellen.

**Beslut 2026-11-03:** NST Swedish ASR väljs bort helt som datakälla, även för grovträning. Nästa källval ska prioritera detaljerad geografisk metadata.

Ett tidigare Koofr/rclone-POC fungerar: tre NST-klipp (432 kB, 13,5 sekunder) har importerats till Koofr och lästs därifrån till RAM med verifierade kontrollsummor och signalmått. Avbrott och omstart är provade.

Ingen lokal ljudcache eller full datasetsynkronisering används. Piloten behöver cirka 19 MiB lokalt för metadata och manifest och uppmättes till under 100 MiB sammanlagd RSS för Python/rclone. Se [körkommandon, gränser och mätningar](docs/STREAMING_POC.md) samt [överlämningen](docs/HANDOFF.md).

## Lyssna på systemljud i macOS

```bash
bash /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/listen.sh
```

Öppna Dialektlyssnaren, tryck på **Start** och spela svenskt tal. Demon visar modellens gissning bland Bara, Burträsk, Fole och Orsa. Se [behörighet, självtest och begränsningar](docs/LIVE_DIALECT.md).

## Starta träningspiloten

```bash
bash /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/train.sh
```

Kommandot förbereder ett begränsat publikt SweDia-urval från Bara, Fole, Orsa och Burträsk och tränar en liten MFCC/SGD-modell lokalt. Kör samma kommando igen efter avbrott: färdiga filer och features återanvänds, modellen fortsätter från senast sparade batch. Högst en pågående ljudfil om 3 MiB eller en batch om åtta featurefönster behöver göras om. Ingen koordinatkoppling ingår. Se [urval, forskningsvillkor, resurser och avbrottsskydd](docs/TRAINING_PILOT.md).

Detta är en privat teknisk forskningspilot med bara fyra källpersoner per ort. Den är inte en färdig produktmodell eller ett belägg för tillförlitlig ortsbestämning.

## Dokumentation

- [Genomförandeplan](docs/PLAN.md)
- [Körbart Koofr/rclone-POC](docs/STREAMING_POC.md)
- [Åtkomsttest: SweDia och Isof](docs/SOURCE_ACCESS_TEST.md)
- [Startkommando och återupptagbar träning](docs/TRAINING_PILOT.md)
- [Resultat från första SweDia-piloten](docs/RESULTS_SWEDIA_PILOT.md)
- [Kort fortsättning och självtest](docs/SELF_TEST.md)
- [Mer träning och 16 testgrupper genom korsvalidering](docs/CROSS_VALIDATION.md)
- [Kommando för längre träning](docs/LONG_TRAINING.md)
- [Fler talare: granskning och åtkomstvägar](docs/SOURCE_EXPANSION.md)
- [Ljudlänkar kring de fyra pilotorterna](docs/NEARBY_CLIPS.md)
- [Datakällor och tillstånd](docs/DATA_SOURCES.md)
- [Bred källinventering](docs/SOURCE_SURVEY.md)
- [Alla källor: klipp och träningsminuter](docs/SOURCE_VOLUMES.md)
- [Experiment och utvärdering](docs/EXPERIMENTS.md)
- [Datakontrakt](docs/DATA_CONTRACT.md)
- [Beslut](docs/DECISIONS.md)
- [Arbetssätt för kodassistenter](AGENTS.md)

## Struktur

Skripten finns under `scripts/` och testerna under `tests/`. Transport-POC:et använder standardbiblioteket och rclone. Träningen använder en separat `.venv` med hash-låsta paket i `requirements-training.lock`; Python 3.14.4 på macOS arm64 är verifierat. Lokala metadata/manifest ligger i ignorerade `data/` och resultat i `runs/`. Senare produktionskod kan flyttas till `src/swedish_dialect_identification/`.

## Resultat och nästa steg

Första SweDia-träningen är klar: 30 epoker och 180 sparade batcher. Testresultatet är två rätt av fyra källtalargrupper (50 procent, majoritetsreferens 25 procent), vilket är för litet underlag för ett säkert kvalitetsbesked. Se [resultat och begränsningar](docs/RESULTS_SWEDIA_PILOT.md).

En [separat femepoksfortsättning och självtest](docs/SELF_TEST.md) är också klar: träning 100 procent, validering 75 procent och test oförändrat 50 procent (2/4). Originalmodellen är bevarad. Detta är diagnostik på samma redan granskade testgrupper, ingen ny oberoende utvärdering.

Senaste [fyrdelade korsvalideringen](docs/CROSS_VALIDATION.md) testar alla 16 befintliga grupper en gång vardera med en modell som inte tränats på gruppen. Resultatet är 5/16 (31,25 procent) efter både 35 och 60 epoker; ingen observerad förbättring av extra träning. Den gamla fyrgruppssplitten ligger kvar på 50 procent. Detta är ett bredare utforskande test på samma personer, inte 16 nya personer eller ett nytt oberoende sluttest.

[Nästa datagranskning är genomförd](docs/SOURCE_EXPANSION.md): SweDias metadata visar 17 ytterligare talarkoder för Bara och Fole. Åtkomst till ljud och användningsvillkor behöver klarläggas. Isof gav inget färdigt fyrortsurval med styrkt talaranknytning och klarlagda ljudvillkor. Två privata mejlutkast är förberedda; inget är skickat.

Det granskade sluttestet ska inte användas för ytterligare modellval och sedan beskrivas som oberoende. Kopplingen till koordinater väntar. SR-spåret väntar på svar från SR.
