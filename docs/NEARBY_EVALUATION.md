# Återkommande test på andra SweDia-orter

Det fasta urvalet omfattar fyra publika SweDia-prover per ort från de 15 ytterligare orterna i inventeringen. 32 prover kommer från åtta namngivna närliggande orter. Övriga 28 kommer från sju orter i den regionala reserven. Samtliga 60 reserveras för utvärdering. Isof och Oremål ligger kvar i inventeringen för källgranskning. [Länkinventering](NEARBY_CLIPS.md) · [SweDias villkor](https://researchdata.se/sv/catalogue/dataset/ext0020-1)

Facit är källortens område enligt inventeringen. Bjuv räknas exempelvis till området kring Bara. Måttet beskriver hur ofta modellen väljer den förväntade av sina fyra områdesklasser. En exakt ort eller talarens uppväxtort kräver ett annat facit. De två urvalen redovisas separat eftersom avstånd och dialektvariation skiljer sig.

Varje klipp väger lika i resultatet. Varje modell beräknar medelpoäng över klippets featurefönster med sin egen skalning. De fyra modellernas medelpoäng vägs sedan lika. Testet kontrollerar exakta ljuddubbletter både inom testurvalet och mot pilotens ljud. Talaröverlapp och inslag av intervjuarröster förblir okända. Tidigare korsvalideringssiffror gäller ett annat urval och utvärderingssätt.

Baslinjen för 300 epoker är **24/60 rätt (40,0 %)** och macro-F1 0,384. På de närliggande orterna blev det **14/32 rätt (43,75 %)** och macro-F1 0,440. [Resultatlogg](nearby-evaluations.json)

I förväxlingsmatriserna visar raderna källortens område enligt facit och kolumnerna modellens val. Fetstil markerar rätt klassificerade klipp.

### Hela testurvalet (60 klipp)

| Facit ↓ / Modellens val → | Bara | Burträsk | Fole | Orsa |
|---|---:|---:|---:|---:|
| Bara | **7** | 4 | 7 | 2 |
| Burträsk | 0 | **4** | 0 | 4 |
| Fole | 4 | 0 | **3** | 1 |
| Orsa | 7 | 7 | 0 | **10** |

### Närliggande orter (32 klipp)

| Facit ↓ / Modellens val → | Bara | Burträsk | Fole | Orsa |
|---|---:|---:|---:|---:|
| Bara | **4** | 4 | 3 | 1 |
| Burträsk | 0 | **4** | 0 | 4 |
| Fole | 1 | 0 | **2** | 1 |
| Orsa | 3 | 1 | 0 | **4** |

## Körkommandon

Kör testet på den färdiga 300-epokskörningen från valfri katalog.

```bash
/Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/.venv/bin/python -u \
  /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/evaluate_nearby.py
```

För en framtida längre session kör följande kommando träning och därefter samma test. Välj antalet epoker för den sessionen.

```bash
/Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/.venv/bin/python -u \
  /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/evaluate_nearby.py --train-epochs 500
```

Testet kan också köras med `--run` mot en färdig fyrdelad körning på pilotens ursprungliga träningsunderlag. Loggen innehåller träffar, totalantal, macro-F1, förväxlingsmatriser och kontrollsummor för modell och testunderlag. Samma modeller och prov ger en enda loggpost. [Resultatlogg](nearby-evaluations.json)

Ljudproven läses ett i taget till RAM. Den första körningen använder cirka 118 MB hämtat ljud. Featurecache och låst manifest sparas under den Git-ignorerade katalogen `runs/nearby-evaluation-v1/` och återanvänds vid omkörning. Resultat från senare modellversioner kan jämföras med baslinjen genom testets kontrollsumma. Eftersom resultaten följs under modellutvecklingen fungerar urvalet som ett återkommande utvecklingstest.
