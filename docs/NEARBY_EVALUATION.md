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

## Diagnostisk jämförelse med Klang-koordinatmodellen

På Klangs testdel med 309 klipp från 107 talar-ID:n var medelfelet **251,5 km** mot **259,3 km** för träningsmängdens medelkoordinat. Skillnaden var 7,8 km till modellens fördel. Ett parat bootstrapintervall med 10 000 omdragningar av hela talar-ID-grupper var −2,0 till 17,5 km. Facit är uppskattade prefixpunkter.

På samma 60 SweDia-klipp som ovan tog vi medelvärdet av varje klipps MFCC-fönster, förutsade en punkt med Klang-modellen och valde den av pilotorternas GeoNames-punkter som låg närmast enligt storcirkelavstånd. Detta är en diagnostisk omvandling till områdesklasser.

| Modell | Hela urvalet | Macro-F1 | Närområdet |
|---|---:|---:|---:|
| Dialektlyssnarens SweDia-modell, 300 epoker | 24/60 | 0,384 | 14/32 |
| Klang-koordinatmodell, närmaste pilotort | 24/60 | 0,204 | 9/32 |

| Facit ↓ / Klang-modellens val → | Bara | Burträsk | Fole | Orsa |
|---|---:|---:|---:|---:|
| Bara | **0** | 0 | 12 | 8 |
| Burträsk | 0 | **0** | 1 | 7 |
| Fole | 0 | 0 | **2** | 6 |
| Orsa | 0 | 0 | 2 | **22** |

## Ljudkänslighet i Klang-modellen

Den 8 november 2026 kördes Dialektlyssnarens tre tiousekundersblock på ett referensklipp från Fårö, som hör till Foles jämförelseområde. Klippet valdes med lägsta manifestfingeravtryck bland närområdesprover med minst fyra cachade MFCC-fönster. WAV-filens kontrollsumma matchade det fasta testurvalet. De första 30 sekunderna av varje variant analyserades separat vid 16 kHz. Varianternas RMS-nivå matchades mot referensen. Ljudet bearbetades i RAM.

| Variant | Förflyttning från originalets uppskattade punkt | Närmaste referensort |
| --- | ---: | --- |
| Original | 0 km | Fole |
| −2 halvtoner | 158,8 km | Fole |
| +2 halvtoner | 21,2 km | Orsa |
| Telefonbandbredd, 300–3 400 Hz | 21,3 km | Orsa |
| Vitt brus, cirka 20 dB signal/brus | 70,6 km | Orsa |
| Opus, 16 kbit/s | 12,5 km | Fole |
| Eko, 80 ms och 22 procent amplitud | 3,8 km | Fole |

Tonhöjden ändrades med FFmpegs Rubber Band-filter, bibehållet tempo och formantbevarande läge. Fole låg 235,3 km från modellens uppskattade punkt för originalet. Provet mäter känslighet för en inspelning och en uppsättning inställningar. Robust träning kan jämföras med originalträningen på samma talaruppdelning, med original och förändrade varianter från varje talare samlade i samma del. Testa både rena och störda klipp och jämför koordinatfel, förväxlingsmatris och förflyttning från det rena originalet.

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
