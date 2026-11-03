# Ljudlänkar kring Bara, Fole, Orsa och Burträsk

Inventerat 2026-11-03 på Eriks begäran. **3 389 olika ljudadresser** sparades. Av dem gäller **672 namngivna närliggande orter** och 23 de ursprungliga orterna. Ytterligare 2 694 finns i en separat reserv från samma landskap. Endast katalogmetadata och HTTP-rubriker lästes.

| Utgångsort | Namngivet närområde | Samma ort/socken | Regional reserv | Totalt | Positiv HEAD för närområde och ursprungsort |
|---|---:|---:|---:|---:|---:|
| Bara | 315 | 0 | 2 423 | 2 738 | 315/315 |
| Fole | 38 | 0 | 13 | 51 | 38/38 |
| Orsa | 113 | 7 | 195 | 315 | 119/120 |
| Burträsk | 206 | 16 | 63 | 285 | 221/222 |
| Summa | **672** | **23** | **2 694** | **3 389** | **693/695** |

Närområde betyder träff mot en förvald lista över namngivna grannorter och socknar, inte en uppmätt radie. Hela landskapet räknas inte som närområde. Varje post behåller källans ortsnamn och relation; exempelvis `place_collected` är insamlingsplats och styrker inte uppväxtort. Inga klipp har märkts om till pilotorternas klasser. Ingen koordinatkoppling har gjorts.

## Vad som hittades

| Källa | Baraområdet | Foleområdet | Orsaområdet | Burträskområdet | Totalt |
|---|---:|---:|---:|---:|---:|
| SweDia | 20 | 8 | 24 | 8 | 60 |
| Dialektkartan | 1 103 | 41 | 85 | 32 | 1 261 |
| Folke | 1 615 | 2 | 200 | 245 | 2 062 |
| Oremål | 0 | 0 | 6 | 0 | 6 |

Tabellen inkluderar den regionala reserven. Exempel på faktiska träfforter i närområdet: **Dalby, Genarp, Svedala och Tottarp** kring Bara; **Gothem, Vallstena och Fårö** kring Fole; **Mora, Våmhus, Sollerön och Ore** kring Orsa; **Bureå, Lövånger, Nysätra och Skellefteå** kring Burträsk. Andra delar av samma landskap, såsom Össjö, Sproge, Grangärde och Särna, redovisas i reserven för respektive område.

**SweDia:** [snabbmenyn](https://swedia.ling.gu.se/snabbmeny.html) gav 15 orter utöver de fyra redan använda. Fyra talarval per ort gav 60 talprov; WAV valdes där samma talarsida hade både WAV och MP3. Samtliga 60 gav positiv HEAD, och deras adresser överlappar inte de 16 tidigare importerade SweDia-adresserna. Sammanlagd Content-Length var 117 815 812 byte; sex filer överskrider den gamla importörens gräns på 3 MiB. [Katalogposten](https://researchdata.se/sv/catalogue/dataset/ext0020-1) anger forskning och undervisning som användningsändamål. Det gamla godkännandet för 16 klipp omfattar inte automatiskt lagring eller träning med detta nya urval.

- **Skåne:** Bjuv, Broby, Löderup, Norra Rörum och Össjö.
- **Gotland:** Fårö och Sproge.
- **Dalarna:** Grangärde, Husby, Leksand, Malung, Särna och Älvdalen.
- **Västerbotten:** Vindeln och Ånäset (Nysätra).

**Isof:** [Dialektkartan](https://www.isof.se/dialekter/vara-dialektsamlingar/dialektkartan) har kortare utdrag ur äldre inspelningar; [Folke](https://www.isof.se/folkminnen/folke) innehåller också längre inspelningar. Flera adresser kan avse olika delar av samma inspelning eller återpublicerat material. Endast exakta URL-dubbletter togs bort; antal ljudadresser är varken antal unika inspelningar eller antal personer. Originalets medietyp och orter har kontrollerats i metadata, men talinnehåll, kvalitet, längd i sekunder, intervjuarröster och individuella uppväxtorter har inte verifierats. 292 ljudlänkar har en av de granskade CC-licenserna på sin **katalogpost**, varav 55 i Baras närområde. Det är en uppgift att kontrollera per fil, inte ett tillstånd för hela samlingen. Se [Isofs användningsinformation](https://www.isof.se/folkminnen/vanliga-fragor-om-folkminnen/fragor-och-svar-folkminnen/hur-far-arkivmaterialet-anvandas).

**Ore socken:** [Oremåls inspelningssida](https://oremal.se/inspelningar/) innehöll sex direktlänkade ljudfiler, varav fem gav positiv HEAD. Den sjätte svarade 200 med `text/plain` och är inte ljudverifierad. [Projektet](https://oremal.se/) uppger också omkring 150 inspelade ordfraser i ordlistorna. De är inte verifierade som individuella ljudlänkar här och ingår inte i totalsumman. Användningsvillkor för ljudet behöver klarläggas; källans plats och antal filer säger inte hur många personer som talar.

## Kontroll och åtkomst

- Samtliga 3 832 rapporterade poster i åtta avgränsade Isof-frågor granskades: 206 Dialektkartan-poster och 3 626 Folke-poster. Frågorna använde `place` för Skåne, Gotland, Dalarna och Västerbotten. För Folke användes de publika filtren `type=arkiv`, `categorytypes=tradark`, `publishstatus=published`, `has_media=true`, `recordtype=one_accession_row`; för Dialektkartan `type=inspelning`. Faktiska ljudlänkar filtrerades ur `media.type=audio` och platsens landskap kontrollerades separat. Bilder och textträffar räknas inte som ljud.
- 746 adresser fick en HEAD-kontroll. 744 svarade 200 med ljudtyp eller binär innehållstyp, däribland 693 av 695 adresser på ursprungsorterna och i de namngivna närområdena. En Folke-adress gav 404 och en Oremål-adress gav `text/plain`. Ett tillfälligt DNS-fel gick igenom vid ett enda återförsök. HEAD är teknisk rubrikverifiering, inte avlyssning eller bekräftelse av fullständigt innehåll. Merparten av den regionala reserven har fortfarande bara katalogstatus.
- Cirka 104 MiB privat metadata och länkkataloger sparades lokalt. Isof-cachen innehåller 212 svar om totalt 100 608 273 byte. Skriptet använder högst 4 MiB per Isof-svar, 384 MiB indexerad Isof-cache och 600 metadataförsök per start; HTML-svar har en gräns på 256 KiB. Sidor och HEAD-resultat sparas atomärt, med 6 GiB diskreserv. Ingen omdirigering från HEAD till GET tillåts för ljud. Inga paket behövde installeras.

## Listor att använda vid fortsatt granskning

Den privata innehållsförteckningen är `runs/nearby-clips-v1/index.md`. Varje områdeslista (`Bara.md`, `Fole.md`, `Orsa.md`, `Burträsk.md`) har källpost, direkt ljudlänk, ort, år där det finns, uppgivet licensläge och HEAD-status. Närområdet står före regional reserv. Det maskinläsbara underlaget finns i `candidate-clips-private.json`; `summary.json` innehåller aggregerade antal. Råmetadata, informant-ID:n och exakta individanknutna länkar ligger utanför Git.

Återskapa översikt från den redan sparade katalogen utan nätanrop:

```bash
python3 /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/find_nearby_clips.py --head-only --head-limit 0
```

För detta uppdrag har inget ljud hämtats, laddats upp, avlyssnats eller använts till träning. Inga källförfrågningar har skickats. Katalogen lämnas för Eriks vidare instruktioner.
