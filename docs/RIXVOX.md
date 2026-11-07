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

Rich visar takten för båda stegen. Kör samma kommando efter avbrott för att fortsätta från sparade riksmöten och filer. `runs/rixvox-upbringing-v1/report.json` innehåller textresultaten, `runs/rixvox-index-v1/report.json` innehåller de summerade ljudtimmarna och `runs/rixvox-index-v1/coverage-private.json` ger timunderlaget per kandidat för att kunna prioritera granskningen. Hela indexeringen är förberedd. Åttafilsprovet tog 80 sekunder med sex parallella läsare. Det verkliga tempot kan variera under en körning.

### Genomförd kontroll

| Steg | Omfattning | Resultat |
| --- | --- | --- |
| Riksdagstexter | 31 riksmöten, 400 331 anföranderader | 139 kandidater, varav 38 med minst ett föreslaget ortnamn |
| RixVox-index | 8 av 944 filer, 26 613 segment, 177,12 timmar | 15 matchade kandidater, 749 segment, 5,076 potentiella timmar |

De 5,076 timmarna avser enbart de åtta filerna, före kontroll av källbelägg och ljudkvalitet. Provet har större vikt på de senare filerna och används inte för att uppskatta hela korpusens andel. Båda körningarna återanvände samtliga sparade delresultat vid omkörning. Delresultaten tog tillsammans mindre än 1 MiB på disk.

Inför träning granskas varje belägg i sitt sammanhang, en entydig lokal koordinat väljs och anföranden med själva uppväxtbelägget undantas. Dela på talare före ljudströmning och utvärdera på andra talare samt på det fasta SweDia-testet. Äldre uppväxtbelägg kan sökas i SWERIKs historiska protokoll för att öka täckningen före 1993. [SWERIKs protokoll](https://github.com/swerik-project/riksdagen-records)

Om målet är att använda även ljud från personer utan belagd uppväxtort kan vi först träna en separat talencoder med självövervakning på strömmat RixVox-ljud. Därefter tränas koordinatdelen på det granskade urvalet. Den nuvarande koordinatmodellen använder fasta ljudfeatures och har ingen sådan encoder.

## Ursprunglig fyrfilspilot

```bash
cd /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification
.venv/bin/python -u scripts/audit_rixvox.py
```

Skriptet läser text och fem metadatakolumner via HTTP-intervall från den låsta revisionen `1f5f37f5ec8740eae318eeae7bf190074454d0d1`. Fyra utspridda filer i korpusens senare del ingår som standard. [Källrevision](https://huggingface.co/api/datasets/KBLab/rixvox-v2/revision/1f5f37f5ec8740eae318eeae7bf190074454d0d1)

Första gallringen söker efter formuleringar som ”jag växte upp i” och föreslår matchande ortnamn från vårt geografiska uppslag. Varje träff behöver granskas i sitt protokoll för att kontrollera talare, citat, negationer, flera uppväxtorter och tvetydiga namn. Tidsuppskattningen gäller övriga anföranden i de valda filerna, efter att hela anföranden som innehåller beläggen räknats bort. Timmarna är summerade segmentlängder före ljudkvalitetskontroll.

Standardurvalet innehöll 14 800 segment och gav två talarkandidater. En kandidat hade cirka 15 minuter från övriga anföranden. Råvärdena i Parquet är millisekunder. Den första rapporten räknade dem som sekunder, vilket gav en felaktig timsumma. Sparade råvärden har återanvänts för den korrigerade rapporten.

Rich visar förlopp per färdig fil. Varje fils metadata sparas separat, så samma kommando återupptar från den senast sparade filen. Välj vid behov andra filer genom att upprepa `--shard` med filnummer 0–943, högst tolv per körning. `runs/rixvox-metadata-v1/report.json` ger totaler för aktuellt urval och `candidates-private.json` innehåller belägg och föreslagna orter för manuell granskning. Träningssteget behöver ett granskat talarurval med källbelagda koordinatetiketter.
