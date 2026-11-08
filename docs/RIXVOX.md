# RixVox som underlag för koordinatmodellen

Vi vill använda en så stor del av RixVox-v2 som möjligt. Koordinatträningen kräver en lokalt avgränsad, belagd uppväxtort per talare. KBLab publicerar nära 23 000 timmar riksdagstal under ODC-BY och ger exempel på källhänvisning för tränade modeller. Källans talar-ID och anförande-ID används för koppling och gruppering. Valkrets används inte som uppväxtetikett. [Datasetkort och licens](https://huggingface.co/datasets/KBLab/rixvox-v2) · [SWERIKs personmetadata](https://github.com/swerik-project/riksdagen-persons)

## Indexering inför ett större träningsurval

```bash
cd /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification
.venv/bin/python -u scripts/audit_rixvox_upbringing.py && \
  .venv/bin/python -u scripts/index_rixvox.py
```

Första steget söker efter uppväxtbelägg i riksdagens 31 CSVT-arkiv från riksmötena 1993/94–2023/24. Textarkiven läses i RAM och delresultaten sparas per riksmöte. Rapporten anger hur många rader som hoppades över och hur ofta fältgränsen behövde återställas för äldre exporter. Ortuppslaget tar fram förslag som granskas mot protokollet. Källa är Sveriges riksdag. [Anföranden](https://www.riksdagen.se/sv/dokument-och-lagar/riksdagens-oppna-data/anforanden/) · [Användningsvillkor](https://www.riksdagen.se/sv/dokument-och-lagar/riksdagens-oppna-data/anvandarstod/anvandningsvillkor/)

Andra steget räknar segment och timmar från alla 944 filer i den låsta RixVox-revisionen. Det läser varaktighet och två ID-kolumner via HTTP-intervall. Talare länkas med exakta ID:n från RixVox och SWERIKs personregister. Motstridiga länkar utelämnas. Indexet läser inga ljudkolumner och kan användas igen efter ny etikettgranskning. [RixVox-v2:s källrevision](https://huggingface.co/datasets/KBLab/rixvox-v2/tree/1f5f37f5ec8740eae318eeae7bf190074454d0d1) · [SWERIKs ID-tabell](https://github.com/swerik-project/riksdagen-persons/blob/886131d8338105fac866866913bceb051b50fc4c/data/person.csv)

Rich visar takten för båda stegen. Kör samma kommando efter avbrott för att fortsätta från sparade riksmöten och filer. `runs/rixvox-upbringing-v1/report.json` innehåller textresultaten, `runs/rixvox-index-v1/report.json` innehåller de summerade ljudtimmarna och `runs/rixvox-index-v1/coverage-private.json` ger timunderlaget per kandidat för att kunna prioritera granskningen. Hela indexeringen är klar. Den omfattar 3 564 952 segment och kopplade de ursprungliga 38 kandidaterna till 53 294 segment på sammanlagt 357,773 timmar före granskning. Åttafilsprovet tog 80 sekunder med sex parallella läsare. Det verkliga tempot kan variera under en körning.

### Genomförd kontroll

| Steg | Omfattning | Resultat |
| --- | --- | --- |
| Riksdagstexter | 31 riksmöten, 400 331 anföranderader | 139 kandidater, varav 38 med minst ett föreslaget ortnamn |
| RixVox-index | 8 av 944 filer, 26 613 segment, 177,12 timmar | 15 matchade kandidater, 749 segment, 5,076 potentiella timmar |

De 5,076 timmarna avser enbart de åtta filerna, före kontroll av källbelägg och ljudkvalitet. Provet har större vikt på de senare filerna och används inte för att uppskatta hela korpusens andel. Båda körningarna återanvände samtliga sparade delresultat vid omkörning. Delresultaten tog tillsammans mindre än 1 MiB på disk.

Inför träning granskas varje belägg i sitt sammanhang, en entydig lokal koordinat väljs och anföranden med själva uppväxtbelägget undantas. Dela på talare före ljudströmning och utvärdera på andra talare samt på det fasta SweDia-testet. Äldre uppväxtbelägg kan sökas i SWERIKs historiska protokoll för att öka täckningen före 1993. [SWERIKs protokoll](https://github.com/swerik-project/riksdagen-records)

Om målet är att använda även ljud från personer utan belagd uppväxtort kan vi först träna en separat talencoder med självövervakning på strömmat RixVox-ljud. Därefter tränas koordinatdelen på det granskade urvalet. Den nuvarande koordinatmodellen använder fasta ljudfeatures och har ingen sådan encoder.

## Geografisk täckning kring pilotorterna

Granskning den 8 november 2026. Jag gick igenom utdragen för alla 139 textkandidater, öppnade 121 originalanföranden för 68 kandidater och verifierade talar-ID, anförandenummer och datum. Där ingick alla 38 tidigare indexerade kandidater. Jag kompletterade med riktade offentliga biografiska källor och kunde koppla fyra personer utanför de 139 textkandidaterna till RixVox med riksdagens talar-ID. Vid uppslag av stadsdelar användes även Malmö stads områdesindelning. [Sveriges riksdags anföranden](https://www.riksdagen.se/sv/dokument-och-lagar/riksdagens-oppna-data/anforanden/) · [Riksdagens användningsvillkor](https://www.riksdagen.se/sv/dokument-och-lagar/riksdagens-oppna-data/anvandarstod/anvandningsvillkor/) · [Malmö stads områdesindelning](https://malmo.se/Fakta-och-statistik/Statistik-for-Malmos-omraden/Vad-ar-delomraden-och-GeSO.html)

Avstånden är fågelvägen till de fyra pilotorternas GeoNames-punkter. **Närområde** betyder högst 50 km och **reserv** betyder över 50 till och med 100 km. Gränserna mäter geografisk täckning. Talarna räknas en gång och bara när källan beskriver deras egen uppväxt i en avgränsad plats. För vissa belägg är platsen en stad eller socken. Dess referenspunkt används då för avståndsberäkningen med den grövre precisionen uttryckligen angiven. Valkrets, födelseort ensam, skolgång, sommarvistelse och nuvarande bostadsort räcker inte som uppväxtbelägg. [Koordinatdatasetet](GEOGRAPHY.md) · [Pilotorternas referenspunkter](LIVE_DIALECT.md#ortspunkter-och-tolkning)

| Område | Talare högst 50 km | Råa ljudtimmar | Extra talare 50–100 km | Råa ljudtimmar |
| --- | ---: | ---: | ---: | ---: |
| Bara | 6 | 23,49 | 2 | 77,79 |
| Burträsk | 0 | 0 | 3 | 44,56 |
| Fole | 2 | 12,00 | 0 | 0 |
| Orsa | 0 | 0 | 1 | 8,43 |

Närområdena omfattar åtta talare och 35,49 timmar. Reserven omfattar ytterligare sex talare och 130,78 timmar. En talare står för cirka 77,6 av de 77,79 timmarna i Baras reserv. Fyra av de åtta nära talarna har belägg på nivån namngiven bebyggelsepunkt. Tre räknas på Malmö stads nivå och en på gotländsk sockennivå. Ljudtimmarna är summerade segmentlängder före borttagning av själva beläggsanförandena och före ljudkontroll. Ingen ny ljudströmning ingick i granskningen. Urvalet bygger på textträffar och en riktad komplettering, så ytterligare talare kan finnas i RixVox.

För fyrortsträning saknas i det granskade urvalet fortfarande lokal täckning kring Burträsk och Orsa. Reservmaterialet har större geografisk spridning och bör hållas separat vid träningsplanering. De aggregerade siffrorna ligger i `runs/rixvox-geography-review-v1/report.json`. Källänkar, precision, talar-ID och beslut ligger i den privata filen `runs/rixvox-geography-review-v1/reviews-private.json`.

## Första lokala träningskörningen med Klang och RixVox

```bash
cd "/Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification" &&
  .venv/bin/python -u scripts/train_rixvox_local.py
```

Körningen utgår från färdiga `klang-coordinates-v1` och `klang-augmented-v1` samt den lokala uppväxtgranskningen och det fulla RixVox-indexet. FFmpeg, PyArrow och projektets `.venv` används. Utdata ligger i `runs/rixvox-local-klang-v1/`. Lägg till `--metadata-only` för att förbereda det privata klippurvalet före ljudströmning och träning.

Urvalet utgår från de åtta granskade personerna inom 50 km. Det har sex talare kring Bara och två kring Fole. Burträsk och Orsa ingår i det fasta fyrortstestet. RixVox-exemplen får respektive belagd bebyggelsepunkt, stadsreferens eller sockenreferens som två koordinatetiketter. Reservtalarna ligger utanför den första körningen.

För varje person granskas upp till tre RixVox-filer med flest direkt länkade segment i indexet. Endast daterade anföranden med entydigt riksdags-ID och anförande-ID ingår. Alla segment på kända uppväxtbeläggsdatum för samma person gallras bort. Hela anförandet gallras bort om en uppväxtformulering hittas i de granskade segmenten. Anföranden på filgränser gallras också bort för att minska risken att bara en del av texten kontrollerats.

Varje vald segmentrad är 6–30 sekunder, har svenskt språkpoäng på minst 0,90, är markerad som tal och har högst 0,50 i Whisper-ordfel mot protokollet. Urvalet omfattar högst 12 segment, tre per anförande och två ljudradgrupper per talare. Ljudet kontrolleras också för minsta signalnivå och exakta dubbletter. Det här är automatisk gallring av protokollinpassning, språk och signalnivå. Talarröst och inspelningskvalitet har ännu inte verifierats med lyssning.

Endast ljudkolumner för valda radgrupper hämtas till RAM. Den valda radens talar-ID, anförande-ID och längd kontrolleras igen innan avkodning. Det sparas metadata per fil, MFCC-features per klipp och en atomär checkpoint per träningsbatch. Rich visar återstående tid per fas. Samma kommando fortsätter efter avbrott från sparat arbete. En pågående radgrupp kan behöva hämtas om.

Koordinatmodellen tränas från grunden i 30 epoker med samma Klang-klipp och augmentering som i Klang-kontrollen, plus de valda RixVox-originalen. Den färdiga `report.json` jämför modellerna på samma undanhållna rena och störda Klang-klipp. De cachade 60 SweDia-proven används också för träffar och förväxlingsmatriser när de finns lokalt. Den nya modellens SweDia-resultat sparas då i [resultatloggen](nearby-evaluations.json). Exakta ljuddubbletter mot Klang-testet och tillgängliga SweDia-källhashar filtreras. Rapporten mäter överföring till de fasta testen. Ett separat talartest inom RixVox ingår först när det finns fler lokalt märkta talare. [Datasetkort och attribution](https://huggingface.co/datasets/KBLab/rixvox-v2/tree/1f5f37f5ec8740eae318eeae7bf190074454d0d1)

## Ursprunglig fyrfilspilot

```bash
cd /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification
.venv/bin/python -u scripts/audit_rixvox.py
```

Skriptet läser text och fem metadatakolumner via HTTP-intervall från den låsta revisionen `1f5f37f5ec8740eae318eeae7bf190074454d0d1`. Fyra utspridda filer i korpusens senare del ingår som standard. [Källrevision](https://huggingface.co/api/datasets/KBLab/rixvox-v2/revision/1f5f37f5ec8740eae318eeae7bf190074454d0d1)

Första gallringen söker efter formuleringar som ”jag växte upp i” och föreslår matchande ortnamn från vårt geografiska uppslag. Varje träff behöver granskas i sitt protokoll för att kontrollera talare, citat, negationer, flera uppväxtorter och tvetydiga namn. Tidsuppskattningen gäller övriga anföranden i de valda filerna, efter att hela anföranden som innehåller beläggen räknats bort. Timmarna är summerade segmentlängder före ljudkvalitetskontroll.

Standardurvalet innehöll 14 800 segment och gav två talarkandidater. En kandidat hade cirka 15 minuter från övriga anföranden. Råvärdena i Parquet är millisekunder. Den första rapporten räknade dem som sekunder, vilket gav en felaktig timsumma. Sparade råvärden har återanvänts för den korrigerade rapporten.

Rich visar förlopp per färdig fil. Varje fils metadata sparas separat, så samma kommando återupptar från den senast sparade filen. Välj vid behov andra filer genom att upprepa `--shard` med filnummer 0–943, högst tolv per körning. `runs/rixvox-metadata-v1/report.json` ger totaler för aktuellt urval och `candidates-private.json` innehåller belägg och föreslagna orter för manuell granskning. Träningssteget behöver ett granskat talarurval med källbelagda koordinatetiketter.
