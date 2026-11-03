# Koofr/rclone: litet streaming-POC

Datum: 2026-11-03. Endast transport, integritet och enkla signalmått; ingen app, modellträning eller klassindelning.

## Resurser och gränser

- MacBook Air M2, 16 GiB RAM. `memory_pressure` rapporterade 41 procent system-wide memory free; det är inte ett löfte om tillgängligt träningsminne.
- `df -k` visade 11 118 161 920 byte ledigt (10,35 GiB) vid start. Reserv: 8 GiB. Pilotens lokala databudget: 64 MiB, inklusive metadata. Kontrollera reserven före varje objekt. macOS och andra program kan samtidigt förbruka utrymme.
- Koofr `about --json`: totalt 1 110 249 046 016, använt 2 239 758 336, ledigt 1 108 009 287 680 byte.
- rclone 1.75.2, Python 3.14.4, ffmpeg tillgängligt. Inga nya beroenden installeras.
- Vid konsumtion: högst ett objekt om 4 MiB åt gången i RAM; importen håller tre objekt om högst 4 MiB vardera i RAM före uppladdning. 64 KiB läsblock och rclone-buffer, högst 1 MiB rclone-buffertar. Målet är högst 256 MiB sammanlagd RSS för Python och dess enda rclone-process. Summan av respektive process högsta RSS rapporteras som en konservativ övre gräns, inte en samtidig mätning eller en hård OS-gräns.
- Ingen montering, synkronisering, förhämtning eller lokal ljudcache. Resultat skrivs atomärt efter full storleks-, SHA-256- och signalkontroll. Manifest och resultat ligger i ignorerade `data/` respektive `runs/`.

## Körbar syntetisk pilot

Kör från reporoten. Välj en **ny unik projektundermapp** för varje import. `--immutable` begär skydd mot ändrat befintligt objekt; använd aldrig någon av användarens andra mappar.

```bash
mkdir -p data/pilot runs/pilot
python3 scripts/stream_poc.py synthetic data/pilot/synthetic.json \
  dialects_app_storage:swedish_dialect_identification/poc/NY-UNIK-KORNING/synthetic.wav
python3 scripts/stream_poc.py consume data/pilot/synthetic.json \
  runs/pilot/synthetic.json --interrupt-after 65536
# Föregående kommando ska ge InterruptedError och avslutas med kod 1.
python3 scripts/stream_poc.py consume data/pilot/synthetic.json runs/pilot/synthetic.json
python3 scripts/stream_poc.py consume data/pilot/synthetic.json runs/pilot/synthetic.json
python3 -m unittest discover -s tests -v
```

Avbrutet objekt börjar om från byte noll. Färdigverifierade objekt hoppas över enligt manifestets hash och resultatfilen; detta är återstart på objektnivå, inte bytevis fortsättning. En omkörning kontrollerar inte om ett redan färdigt fjärrobjekt senare har ändrats. Resultatfilen är en lokal betrodd checkpoint; radera/flytta den för att verifiera hela fjärrinnehållet igen.

Rclones [`cat`](https://rclone.org/commands/rclone_cat/) läser ett exakt fjärrobjekt till stdout. [`rcat --size`](https://rclone.org/commands/rclone_rcat/) laddar upp ett begränsat minnesobjekt utan diskfil. Hela objektet återförsöks vid omkörning; rcat kan inte själv återskapa en förbrukad indataström. Testerna använder riktiga rclone-processer mot temporära lokala filer för avbrott, omstart, dubblettskydd, storleksfel och felaktig hash.

## Uppmätt syntetiskt resultat

Isolerad mapp: `dialects_app_storage:swedish_dialect_identification/poc/2026-11-03-a1/`.

- 2 048 044 byte syntetisk PCM WAV uppladdad från RAM.
- Verklig rclone-läsning avbruten efter 65 536 konsumerade byte; ingen checkpoint sparades. Transporten kan ha läst mer i nätverks-/pipebuffertar.
- Omstart: 2 048 044 byte lästa på 1,26 s; SHA-256, RMS, peak, längd, kanaler och samplingsfrekvens identiska med lokal kontroll i RAM.
- RSS-övre gräns: 93 044 736 byte (88,73 MiB). Lokal ljudcache: 0 byte.
- Ny körning med samma checkpoint: 0 överförda byte och fortfarande exakt ett resultat.

## Vald verklig källa och verifierat importunderlag

NST Swedish ASR, omorganiserad 16 kHz-version, kanal 1. Den fulla ljudleveransen är stor; **vår datakälla för transportprovet är ett deterministiskt urval om tre WAV-klipp, sammanlagt 432 132 byte och 13,5 sekunder**. Urvalet är de första tre reguljära WAV-medlemmarna i tar-ordning och säger inget om regional representativitet. Varje klipp har matchats entydigt mot separat metadata och kontrollerats som 16 kHz, mono, 16-bitars PCM.

Kontrollerat 2026-11-03 mot primärkällor:

- [Nasjonalbibliotekets katalogpost](https://www.nb.no/sprakbanken/ressurskatalog/en/oai-nb-no-sbr-56/) länkar både ljud och metadata och anger **CC Zero**, med National Library of Norway som rättighetsinnehavare.
- Den länkade [CC0 1.0-texten](https://creativecommons.org/publicdomain/zero/1.0/) medger kopiering, bearbetning och distribution utan upphovsrättsligt tillstånd. CC0 undanröjer inte integritetsrättigheter. Här avses endast privat projektlagring av tre redan offentligt tillgängliga talprov på Eriks uttryckligen valda Koofr-lager, utan publicering, identifiering eller modellträning.
- [Leveransdokumentationen](https://www.nb.no/sbfil/talegjenkjenning/16kHz_2020/se_2020/se-16khz_reorganized.pdf) beskriver manusläst tal, anonymiserade metadata, närmikrofon i kanal 1 och stationsavvikelser. Pseudonyma talar-ID:n betraktas ändå inte som garanterat anonyma.
- Uppdraget i denna chatt är att välja en begränsad datakälla och försöka strömma den från Koofr via rclone. Planen och överlämningen anger NST-pilot efter syntetiskt prov. Ingen annan extern destination används.

Automatisk godkännandegranskning avvisade först uppladdningen på grund av otillräckligt belagd licens/destinationsauktorisation, och därefter även med licensunderlaget eftersom röstinnehållet ansågs kräva uttryckligt destinationsgodkännande. Erik godkände sedan i chatten exakt dessa tre klipp till `dialects_app_storage:swedish_dialect_identification/poc/2026-11-03-a1/nst/` och efterföljande läsning till RAM. Körningen godkändes och genomfördes därefter. Inget återstår blockerat för detta POC.

### Läsande kontroll, utan Koofr-uppladdning

`scripts/import_nst_poc.py ... --inspect-only` begär ett HTTP-intervall om högst 8 MiB och kräver svar 206, rätt Content-Range och oförändrad ETag. Ett ignorerat intervall avbryts före läsning av kropp. Tar/gzip läses sekventiellt med ytterligare 32 MiB gräns för dekomprimerade byte, utan arkivextraktion till disk.

- Konsumerat från komprimerad källa: 393 226 byte; dekomprimerat: 440 320 byte. HTTP-/systembuffertar kan överföra mer än konsumerat, dock är det begärda svaret begränsat till 8 MiB.
- Importkontrollens RSS: 38 207 488 byte (36,44 MiB), ingen underprocess i detta läsande prov.
- Metadatazip: 19 735 371 byte, SHA-256 `94993f25e3cc9415a465dbdb1529a300aca3dc24e0a29cdfb112d153be06f1bc`. CSV: 239 784 348 byte, läst radvis direkt från zip och aldrig uppackad till disk.
- Ljudarkivets HTTP ETag: `"5f74742c-78ef96595"`, Content-Length: 32 463 480 213 byte. Ingen SHA-256 för hela ljudarkivet beräknas; urvalets individuella hashvärden sparas privat i manifestet. ETag är revisionskontroll, inte ett kryptografiskt integritetsbevis.
- Lokal disk vid kontroll: 19 292 KiB under `data/pilot` och 4 KiB under `runs/pilot`, under budgeten 64 MiB. Ingen ljudfil på lokal disk.

### Metadatafynd och kvarstående personnyckelproblem

309 347 rader, 931 olika `Speaker_ID` och tio uppväxtregioner. 51 talar-ID:n har fler än ett par av födelse-/uppväxtregioner. Kombinationen station + talar-ID ger 985 nycklar, varav tio fortfarande har motstridiga regionpar. Ingen av dessa nycklar är därför fastställd som personnyckel. Antal per region ska inte beskrivas som antal säkert oberoende personer. Någon slutsats om orsaken till motsägelserna är ännu inte dragen.

Ingen split eller dialektklass tilldelas: samtliga tre transportprov märks `excluded`. Nästa ML-steg kräver separat utredning av ID:n, sessioner, geografins innebörd och läckagerisk.

## Verifierat resultat med NST

| Kontroll | Resultat |
| --- | --- |
| Import via RAM till Koofr | 3 klipp, 432 132 byte, 13,5 s, ett talar-ID och en session |
| RSS-övre gräns vid import inklusive rclone | 99 729 408 byte (95,11 MiB) |
| Avsiktligt avbrott | Efter 65 536 konsumerade byte, ingen checkpoint |
| Omstart och komplett Koofr → rclone → Python | 432 132 byte på 1,87 s (cirka 226 KiB/s inklusive process-/API-start) |
| Integritet och signalmått | Alla tre SHA-256 samt signalmått identiska med lokal kontroll i RAM |
| RSS-övre gräns vid komplett läsning | 87 408 640 byte (83,36 MiB) |
| Ny körning med färdig checkpoint | 0 överförda byte, fortfarande exakt tre resultat |
| Lokal databudget efter prov | `data/pilot`: 19 300 KiB, `runs/pilot`: 8 KiB, totalt cirka 18,86 MiB |
| Lokal ljudcache / fullt ljudarkiv | 0 byte / aldrig hämtat |

Överföringsmåtten avser konsumerad nyttolast. Avbrott kan medföra mer transport i nätverksbuffertar. Tiderna gäller mycket små filer och ska inte extrapoleras till stora dataset. Budgeten för lokala data är kontrollerad med `du` efter delstegen; de enda bestående stora lokala filerna är det storleksbegränsade metadataarkivet. RSS följs som processmaxima efter körningen och är ingen hård minnesbegränsare.

### Återskapa eller kontrollera körningen

Detta kräver den lokalt konfigurerade remoten och nätverksåtkomst. Metadata och resultat är privata och ska fortsätta vara Git-ignorerade. Ingen konfigurationsfil eller lösenordsuppgift ska kopieras.

```bash
# Befintlig verifierad körning: läser checkpointen och överför 0 byte.
python3 scripts/stream_poc.py consume data/pilot/nst.json runs/pilot/nst.json
# Ny resultatfil tvingar ny läsning av alla tre befintliga fjärrobjekt.
python3 scripts/stream_poc.py consume data/pilot/nst.json runs/pilot/nst-recheck.json

# Förbered en ny import med en ny unik fjärrundermapp.
curl --fail --location --max-time 90 --max-filesize 25165824 \
  --output data/pilot/metadata_se_csv.zip \
  https://www.nb.no/sbfil/talegjenkjenning/16kHz_2020/se_2020/metadata_se_csv.zip
python3 scripts/import_nst_poc.py data/pilot/metadata_se_csv.zip \
  data/pilot/nst-new-candidate.json \
  dialects_app_storage:swedish_dialect_identification/poc/NY-UNIK-KORNING/nst --inspect-only
# Nästa kommando laddar upp de tre granskade klippen.
python3 scripts/import_nst_poc.py data/pilot/metadata_se_csv.zip \
  data/pilot/nst-new.json \
  dialects_app_storage:swedish_dialect_identification/poc/NY-UNIK-KORNING/nst
python3 scripts/stream_poc.py consume data/pilot/nst-new.json runs/pilot/nst-new.json
python3 -m unittest discover -s tests -v
```

13 tester godkända på Python 3.14.4. Utöver syntetiska transporttester prövas avvisning av fulla HTTP-svar, ändrad källrevision och överstora svar, bytegränsen och exakt urval av tre WAV-filer. En senare objekts avbrott lämnar tidigare färdigt resultat intakt. Ett kandidatmanifest från `--inspect-only` kan inte användas som om objekten vore uppladdade.

Importen är avsiktligt liten och börjar om helt vid fel. Uppladdade klipp före ett eventuellt senare importfel kan finnas kvar i den unika fjärrmappen; inget raderas automatiskt. Använd inte samma mapp för en ny import och kör inte flera processer mot samma manifest/resultatfil samtidigt. POC:et har ingen låsmekanism.

## Avgränsning

RMS och peak är enkla integritets-/signalprov, inte MFCC eller talembeddingar. Datapipelinen med personoberoende split, geografisk mappning och återanvändbara ML-features återstår. Inget ljud eller identifierande talarmanifest versionshanteras. Fjärrprov sparas isolerade tills projektägaren väljer att städa dem.
