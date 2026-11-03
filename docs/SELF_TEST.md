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

Utdata ligger privat under `runs/swedia-self-test-v1/`: `checkpoint.bin`, `continuation.json`, `report.json`, `comparison.json`, `post-check.json` och `predictions-private.json`. Endast aggregerade mått dokumenteras i Git. Detta ändrar inte den ordinarie träningskodens bindning eller regler för återupptagning.

## Resultat

Kört 2026-11-03 med program/plan från commit `85dc8e7`. Fortsättningen gick från 30 epoker/180 batcher till 35 epoker/210 batcher: exakt 30 nya batcher och 235 ytterligare featurefönsteruppdateringar. Koefficienterna ändrades och var finita. Inga andra inställningar eller splitar ändrades.

| Mått per källtalargrupp | Före, 30 epoker | Efter, 35 epoker |
|---|---:|---:|
| Träning | 8/8, 100 % | 8/8, 100 % |
| Validering | 2/4, 50 % | 3/4, 75 % |
| Test | 2/4, 50 % | 2/4, 50 % |
| Macro-F1 validering | 0,50 | 0,67 |
| Macro-F1 test | 0,33 | 0,33 |
| Majoritetsreferens test | 25 % | 25 % |

Fönsterträffsäkerheten var oförändrad: träning 47/47 (100 %), validering 10/22 (45,5 %) och test 12/23 (52,2 %). Gruppmåttet använder medelklasspoäng över gruppens fönster; det kan ändras även när antalet rätt klassificerade fönster är oförändrat.

Testets förväxlingar var oförändrade: Bara och Orsa rätt, Burträsk som Orsa och Fole som Bara. En valideringsgrupp för Bara bytte från Fole till rätt klass. Alla grupper har lika vikt i gruppmåttet.

**Tolkning:** den extra träningen gav ingen observerad förbättring på testdelen. 100 procent på träningspersonerna jämfört med 50 procent på testpersonerna visar ett stort gap i detta lilla urval. Det kan bero på överanpassning, person-/miljöskillnader eller svag ortssignal; orsaken är inte fastställd. Valideringsökningen gäller en enda grupp och ger inget stabilt kvalitetsbesked. Modellen har fortfarande bara ett diagnostiskt resultat om två rätt av fyra redan granskade testgrupper. Inget modellval gjordes utifrån utfallet, och originalmodellen ersattes inte.

Självkontrollerna reproducerade exakt originalets validerings-/testrapport, kontrollerade splitregler och ljuddubbletter, verifierade skalning på enbart träning och klasspoängens normalisering samt räknade om accuracy, macro-F1 och förväxlingsmatris separat. Originalets checkpoint och rapport var byteidentiska efter körningen. Tre nya tester verifierar bland annat att kopiering och återupptagning ger exakt samma modell som obruten träning till samma epoch, att ändrad data/körplan avvisas och att felaktig skalning upptäcks. Alla 39 tester passerade före sessionen.

Själva featureläsningen, fortsättningen och utvärderingen tog cirka 0,10 sekunder, exklusive Python-/biblioteksstart. Uppmätt högsta RSS var cirka 130 MiB. Noll ljudbyte hämtades och inga paket installerades. Diskkontrollen med 6 GiB reserv passerade (cirka 8,2 GiB ledigt före körningen). Checkpoint sparades efter varje batch. Ett nytt mer tillförlitligt kvalitetsbesked kräver fler oberoende personer och ett nytt förbestämt utvärderingsupplägg enligt [utökningsgranskningen](SOURCE_EXPANSION.md).
