# Kort fortsättning och diagnostiskt självtest

Förbestämd körplan 2026-11-03, på Eriks begäran om en kort träningssession och kontroll av aktuell träffsäkerhet.

- Utgå från den färdiga 30-epoksmodellen i `runs/swedia-four-towns-v1/` och verifiera dess data-/kodbindning. Kopiera modell, skalning och optimerartillstånd till en separat körkatalog.
- Fortsätt exakt fem epoker till totalt 35, samma träningspersoner, split, seed och övriga inställningar. Ingen parametersökning eller val av bästa epoch görs.
- Använd endast redan verifierade lokala features. Ingen ny ljudhämtning, uppladdning, installation eller koordinatkoppling.
- Räkna om den ursprungliga modellens rapport och kontrollera identiskt resultat. Jämför före/efter på träning, validering och test. Kontrollera måtten separat från förväxlingsmatrisen och att skalningen bara bygger på träning.
- Det befintliga testet är redan granskat och omfattar fyra källtalargrupper. Jämförelsen är diagnostisk och får inte beskrivas som ett nytt oberoende sluttest eller bevis på förbättrad generalisering.
- Originalets checkpoint och rapport ska ha oförändrade SHA-256 efter körningen. Fortsättningskopian sparas atomärt efter varje batch om högst åtta fönster och kan återupptas med samma kommando.

```bash
/Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/.venv/bin/python /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/self_test.py
```

Utdata ligger privat under `runs/swedia-self-test-v1/`: `checkpoint.bin`, `continuation.json`, `report.json`, `comparison.json` och `predictions-private.json`. Endast aggregerade mått dokumenteras i Git. Detta ändrar inte den ordinarie träningskodens bindning eller regler för återupptagning.

## Resultat

Ej kört när denna plan skrevs; resultat läggs till efter den enda förbestämda sessionen.
