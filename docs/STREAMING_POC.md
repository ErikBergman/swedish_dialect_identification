# Koofr/rclone: litet streaming-POC

Datum: 2026-11-03. Endast transport, integritet och enkla signalmått; ingen app, modellträning eller klassindelning.

## Resurser och gränser

- MacBook Air M2, 16 GiB RAM. `memory_pressure` rapporterade 41 procent system-wide memory free; det är inte ett löfte om tillgängligt träningsminne.
- `df -k` visade 11 118 161 920 byte ledigt (10,35 GiB) vid start. Reserv: 8 GiB. Pilotens lokala databudget: 64 MiB, inklusive metadata. Kontrollera reserven före varje objekt. macOS och andra program kan samtidigt förbruka utrymme.
- Koofr `about --json`: totalt 1 110 249 046 016, använt 2 239 758 336, ledigt 1 108 009 287 680 byte.
- rclone 1.75.2, Python 3.14.4, ffmpeg tillgängligt. Inga nya beroenden installeras.
- Högst ett objekt om 4 MiB åt gången i RAM; 64 KiB läsblock och rclone-buffer, högst 1 MiB rclone-buffertar. Målet är högst 256 MiB sammanlagd RSS för Python och dess enda rclone-process. Summan av respektive process högsta RSS rapporteras som en konservativ övre gräns, inte en samtidig mätning eller en hård OS-gräns.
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

## Avgränsning

RMS och peak är enkla integritets-/signalprov, inte MFCC eller talembeddingar. Datapipelinen med personoberoende split, geografisk mappning och återanvändbara ML-features återstår. Inget ljud eller identifierande talarmanifest versionshanteras. Fjärrprov sparas isolerade tills projektägaren väljer att städa dem.
