# RixVox som underlag för koordinatmodellen

RixVox-v2 är valt för en första metadatapilot. KBLab publicerar nära 23 000 timmar riksdagstal under ODC-BY och ger exempel på källhänvisning för tränade modeller. Källans talar-ID och anförande-ID används för koppling och gruppering. Valkrets används inte som uppväxtetikett. [Datasetkort och licens](https://huggingface.co/datasets/KBLab/rixvox-v2) · [SWERIKs personmetadata](https://github.com/swerik-project/riksdagen-persons)

```bash
cd /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification
.venv/bin/python -u scripts/audit_rixvox.py
```

Skriptet läser text och fem metadatakolumner via HTTP-intervall från den låsta revisionen `1f5f37f5ec8740eae318eeae7bf190074454d0d1`. Fyra utspridda filer i korpusens senare del ingår som standard. [Källrevision](https://huggingface.co/api/datasets/KBLab/rixvox-v2/revision/1f5f37f5ec8740eae318eeae7bf190074454d0d1)

Första gallringen söker efter formuleringar som ”jag växte upp i” och föreslår matchande ortnamn från vårt geografiska uppslag. Varje träff behöver granskas i sitt protokoll för att kontrollera talare, citat, negationer, flera uppväxtorter och tvetydiga namn. Tidsuppskattningen gäller övriga anföranden i de valda filerna, efter att hela anföranden som innehåller beläggen räknats bort. Timmarna är summerade segmentlängder före ljudkvalitetskontroll.

Standardurvalet innehöll 14 800 segment och gav två talarkandidater. En kandidat hade cirka 15 minuter från övriga anföranden. Råvärdena i Parquet är millisekunder. Den första rapporten räknade dem som sekunder, vilket gav en felaktig timsumma. Sparade råvärden har återanvänts för den korrigerade rapporten.

Rich visar förlopp per färdig fil. Varje fils metadata sparas separat, så samma kommando återupptar från den senast sparade filen. Välj vid behov andra filer genom att upprepa `--shard` med filnummer 0–943, högst tolv per körning. `runs/rixvox-metadata-v1/report.json` ger totaler för aktuellt urval och `candidates-private.json` innehåller belägg och föreslagna orter för manuell granskning. Träningssteget behöver ett granskat talarurval med källbelagda koordinatetiketter.
