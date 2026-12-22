# RixVox-träning med födelseort på iMac M1

Erik har valt födelseort som geografisk proxy för nästa större träning. Det fristående kommandot använder alla 944 RixVox-filer i den låsta revisionen. Födelseorten hämtas från SWERIK och kopplas via ortens Wikidata-ID till en entydig jordkoordinat. Modellen predikterar födelseortens latitud och longitud. Avståndsfel mäts mot denna etikett. [RixVox-v2](https://huggingface.co/datasets/KBLab/rixvox-v2) · [SWERIK](https://github.com/swerik-project/riksdagen-persons)

## Installation på iMac

Använd en vanlig Terminal på Apple Silicon. Homebrews aktuella stödda installation kräver macOS 15 eller senare. Klistra in hela blocket i Terminal. Installation av Homebrew kan begära datorns administratörslösenord. Repot är publikt och kan klonas direkt. [Homebrew](https://docs.brew.sh/Installation)

```bash
(
  set -e
  if [ ! -x /opt/homebrew/bin/brew ]; then
    /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
  fi
  eval "$(/opt/homebrew/bin/brew shellenv)"
  brew install git python@3.14
  mkdir -p "$HOME/Projects"
  git clone https://github.com/ErikBergman/swedish_dialect_identification.git \
    "$HOME/Projects/swedish_dialect_identification"
  cd "$HOME/Projects/swedish_dialect_identification"
  bash scripts/setup_imac.sh
)
```

Installationen skapar en lokal `.venv` med Python 3.14. Alla Pythonpaket installeras från de två befintliga hash-låsta beroendefilerna med enbart binärhjul. Körningen använder standardbibliotekets SQLite och WAV-läsare samt NumPy, SciPy, scikit-learn, PyArrow och Rich. Alla källor hämtas av träningskommandot. Befintliga privata körkataloger, rclone, Koofr, FFmpeg och tidigare modeller behövs inte för detta flöde.

## Starta och fortsätta

```bash
cd "$HOME/Projects/swedish_dialect_identification" && bash scripts/train_birthplace.sh
```

Samma kommando återupptar efter ett avbrott. Startskriptet håller datorn vaken med `caffeinate` under körningen. Låt Terminal vara öppen. Om programmet avbryts, nätverket slutar fungera eller datorn startas om kan kommandot köras igen. Slutförd träning rapporteras som klar vid omkörning.

Standard är 30 epoker, batchstorlek 256 och seed 42. CPU används med högst fyra trådar för numeriska bibliotek. Modellen återanvänder repots 26 MFCC-drag och två inkrementella linjära SGD-regressorer. Ingen ny encoder tränas. Den här baslinjens kvalitet behöver bedömas i resultatrapporten.

## Databearbetning och resurser

1. Hämta versionslåsta SWERIK-tabeller och skapa entydiga kopplingar mellan RixVox-ID:n, riksdags-ID:n och personer. Namnmatchning används inte.
2. Spara Wikidata-svar med kontrollsummor och entiteternas revisioner. Saknade eller flera födelseorter, motstridiga ID:n samt saknade eller flera koordinater lämnas utan träningsetikett. Koordinaterna kan avse en stad eller ett större administrativt område.
3. Dela personerna deterministiskt i cirka 70/15/15 procent träning/validering/test. Samma person behåller sin split i alla klipp.
4. Läs metadata i HTTP-intervall från alla 944 Parquet-filer. Välj 6–30 sekunder långa segment markerade som tal, med svenskt språkpoäng minst 0,9 och Whisper-ordfel högst 0,5.
5. Strömma en ljudradgrupp med högst 100 klipp åt gången till RAM. Beräkna MFCC och spara features i SQLite. Inga ljudfiler sparas av det här kommandot.
6. Ta bort exakta dubbletter efter avkodning. Ljud som kopplats till flera personer utesluts helt. Exportera separata minnesmappade featurefiler för varje split.
7. Anpassa skalning enbart på träningsdelen, träna de två regressorerna och utvärdera efter sista epoken. Rapportera avståndsfel i kilometer, inklusive ett mått där alla testtalare har lika vikt, och jämför med träningsdelens medelkoordinat.

De tidigare cirka 77 procenten beskriver klipp kopplade till någon födelseortsuppgift före koordinatkontroll, kvalitetssållning och deduplicering. Den verkliga mängden redovisas i `coverage.json` och `dataset.json`.

Hela RixVox-leveransen är cirka 2,72 TB. HTTP-intervall begränsar den lokala lagringen men den första featureextraktionen kan överföra en stor del av detta, eftersom en hel ljudradgrupp läses när den innehåller valda klipp. Databearbetningen kan därför ta flera dygn beroende på nätverk och CPU. Senare epoker återanvänder lokala features. Uppskattningarna mäts per fas under körningen. Träningens ETA visas när den fasen börjar.

Planera för minst 15 GB ledig disk vid start. Programmet kräver hela tiden minst 6 GiB ledig reserv. Features och metadata kan ta några GB. RAM används för en ljudgrupp och mindre batcher. Den exakta minnesåtgången på en iMac M1 är ännu inte uppmätt.

## Bokmärken och avbrott

- Metadata sparas efter varje färdig Parquet-fil. Färdiga filer återanvänds.
- Ljudfeatures och radgruppens färdigmarkering skrivs i samma SQLite-transaktion med `synchronous=FULL`. Högst den pågående gruppen om 100 klipp behöver bearbetas igen efter ett avbrott.
- Skalning sparas efter varje block om 4 096 träningsklipp.
- Modell, skalare, optimerarnas räknare och nästa batchposition sparas tillsammans efter varje träningsbatch. Föregående verifierade checkpoint behålls som reserv. Batchordningen återskapas från seed och epok.
- Namngivna bokmärken sparas efter varje epok och var 10 000:e batch. En avbruten bokmärkesskrivning vid en batchgräns återskapas vid återupptagning från den sparade modellen.
- Kod, paketversioner, datakällor, koordinater, features och inställningar binds till körningen. Ändringar avvisas i en redan påbörjad körkatalog. Gör inga paketuppgraderingar eller koduppdateringar under en pågående körning.
- Ett processlås förhindrar två samtidiga körningar mot samma katalog.

För att starta om från ett specifikt bokmärke:

```bash
cd "$HOME/Projects/swedish_dialect_identification" && \
  bash scripts/train_birthplace.sh --resume-from epok-003
```

Den återstarten använder samma features och splitar och skriver sin modell under `runs/rixvox-birthplace-v1/restarts/epok-003/`. Kör samma kommando inklusive flaggan för att fortsätta den återstarten. Ordinarie `checkpoint.bin` behålls.

Visa sparat läge och bokmärken utan nätåtkomst:

```bash
cd "$HOME/Projects/swedish_dialect_identification" && \
  .venv/bin/python scripts/train_rixvox_birthplace.py --status
```

En valfri förkontroll läser metadata och högst en ny ljudgrupp:

```bash
bash scripts/train_birthplace.sh --check-only
```

Fortsätt därefter med standardkommandot. För ett litet separat åtkomstprov kan `--shards 551,777 --run-dir runs/birthplace-probe --check-only` användas. Ändrad shardmängd kräver en egen körkatalog.

## Rich, variant 1

Varje fas har en kompakt stapel med antal, procent och uppmätt återstående tid. Träningsfasen visar sammanlagt förlopp och aktuell epok. Nyss sparade bokmärken skrivs som korta rader. Följande siffror illustrerar endast utseendet.

```text
RixVox-metadata       ━━━━━━━━━━━━━━━━━━━━ 100%     944/944   Klart
Ljudfeatures · grupper━━━━━━━━━━━━━━━━━━━━ 100%   35000/35000 Klart
Träning totalt       ━━━━━━━╸━━━━━━━━━━━━━  34%  102400/300000 Kvar ~2:42:00
Epok 11/30           ━━━━━╸━━━━━━━━━━━━━━━  24%    2400/10000  Sparat · batch 102400
Bokmärke sparat · epok-010 · batch 100000
```

Utanför en interaktiv terminal skrivs läsbara statusrader med längre mellanrum.

## Resultat och rättigheter

Alla artefakter ligger under Git-ignorerade `runs/rixvox-birthplace-v1/`. `checkpoint.bin` är modellen, `bookmarks/` innehåller valbara återstartspunkter och `report.json` innehåller validerings- och testmått. Rapporten mäter förutsägelse av födelseort med denna datadelning. Uppväxtort och faktisk dialekt har egna betydelser.

RixVox-v2 publiceras av KBLab under ODC-BY, med originalmaterial från Sveriges riksdag. Källhänvisningar sparas i körplanen. SWERIK bygger på Wikidata, vars strukturerade fakta och koordinater tillhandahålls under CC0. Ljud, personregister, features och modellvikter hålls utanför Git. [RixVox-licens och attribution](https://huggingface.co/datasets/KBLab/rixvox-v2#license) · [SWERIKs datainsamling](https://swerik-project.github.io/blog/2024/The-Swerik-MP-catalog-is-now-available/) · [Wikidatas licens](https://www.wikidata.org/wiki/Wikidata:Licensing)

## Verifiering inför leverans

Installationen har körts i en separat ren klon med ny virtuell Python 3.14-miljö på macOS arm64. Alla 79 tester passerar där. Testerna omfattar hela det nya kommandot med syntetiska Parquet-/WAV-data, återstart mitt i träning och skalning, korrupt senaste checkpoint, återstart från namngivet bokmärke, avbrott mellan sparad epok och bokmärke, dubbletter över person- och splitgränser samt oförändrad modell vid omkörning av färdig träning.

Ett verkligt begränsat nätprov har hämtat de båda SWERIK-tabellerna och Wikidatas koordinatsvar. Registret gav 5 213 personer med entydiga koordinater. Två RixVox-filer gav 7 445 metadatarader, varav 2 216 kandidater efter person-, koordinat- och kvalitetskontroll. En ljudgrupp gav verifierade features för 51 klipp från åtta personer. Detta verifierar dataflödet, medan full datavolym, iMac M1-prestanda och modellens slutliga kvalitet återstår att mäta på den större körningen.
