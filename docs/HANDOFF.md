# Överlämning till nästa Codexchatt

Senast uppdaterad: 2026-11-03, Europe/Stockholm.
Projekt: `/Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification`.

## Uppnått delmål: Koofr/rclone-POC

Eriks senaste avgränsning: välj en begränsad datakälla och få igång dataflöde från Koofr via rclone till MacBooken. Ingen fungerande app behövs. **Detta transportdelmål är genomfört och verifierat.** Se [rapport, licensunderlag och körkommandon](STREAMING_POC.md).

- Syntetisk PCM WAV (2 048 044 byte) skapades i RAM och laddades upp till en isolerad projektmapp. Verklig läsning avbröts efter 64 KiB, återstartades och verifierades utan dubblerade resultat.
- Verklig källa: tre deterministiskt valda NST Swedish ASR-klipp, kanal 1, 432 132 byte och 13,5 sekunder; ett talar-ID och en session. Källan anger CC0. Erik godkände uttryckligen just dessa röstklipp till Koofr-destinationen nedan och streaming till RAM efter att automatisk godkännandegranskning begärt detta. Uppladdningen blev därefter godkänd och genomförd.
- Första importen läste endast 393 226 komprimerade byte från ett högst 8 MiB HTTP-intervall i 30,2 GiB-arkivet. Inget helt ljudarkiv eller lokal ljudfil sparades. Metadatazip på 19 735 371 byte sparades lokalt; dess 239,8 MB CSV lästes radvis utan uppackning.
- NST-strömmen klarade avbrott/omstart, full SHA-256-kontroll och identiska längd-/samplings-/RMS-/peakmått mot lokal kontroll i RAM. Komplett läsning: 432 132 byte på 1,87 s. Ny körning: 0 byte och exakt tre kvarvarande resultat.
- Högsta rapporterade RSS-övre gräns för verklig import/läsning: cirka 95,1 MiB (summan av Python/rclones individuella maxima). Lokal data/resultat: cirka 18,86 MiB. Ingen lokal ljudcache. Ingen modell eller ML-featureextraktion har körts.
- 13 tester godkända med `python3 -m unittest discover -s tests -v`. Testerna täcker transportfel, avbrott, checkpoints, begränsad källäsning och urval. Inga nya beroenden installerade.

## Befintliga objekt och lokal körning

- Remote: `dialects_app_storage:`; konfiguration hanteras lokalt under `/Users/erikbergman/.config/rclone/rclone.conf`. Läs/skriv inte ut lösenord eller kopiera konfigurationen till repoet.
- Isolerad fjärrmapp: `dialects_app_storage:swedish_dialect_identification/poc/2026-11-03-a1/`.
- Fjärrinnehåll skapat av piloten: `synthetic.wav` samt `nst/clip-001.wav`, `nst/clip-002.wav`, `nst/clip-003.wav`. Användarens andra mappar/original har inte berörts. Inget raderas automatiskt.
- Privata lokala manifest: `data/pilot/synthetic.json`, `data/pilot/nst.json`; metadata: `data/pilot/metadata_se_csv.zip`. Kandidat från läsande kontroll: `data/pilot/nst-candidate.json` (`uploaded: false`).
- Privata checkpoints: `runs/pilot/synthetic.json`, `runs/pilot/nst.json`. Båda är klara. Kör `python3 scripts/stream_poc.py consume data/pilot/nst.json runs/pilot/nst.json` för en omkörning som återanvänder checkpointen. Välj en ny resultatfil för att faktiskt läsa fjärrobjekten igen.
- Kod: `scripts/stream_poc.py`, `scripts/import_nst_poc.py`. Endast standardbibliotek och rclone; testat med Python 3.14.4, rclone 1.75.2. ffmpeg finns men behövs inte för detta POC.

## Resurser och viktiga begränsningar

- MacBook Air M2, 16 GiB RAM. Vid start 10,35 GiB ledigt lokalt; Koofr cirka 1,01 TiB ledigt. Kontrollera igen före nästa körning.
- POC-budget: 64 MiB lokala data, 8 GiB ledig diskreserv, 4 MiB per objekt, mål 256 MiB RSS. Inga stora modeller/installationer. Lagrings-/minnesbudget för träning är ännu inte fastställd.
- Läsning sker objektvis till RAM med 64 KiB block; avbrutet objekt börjar om från noll. Färdigt objekt hoppas över enligt betrodd lokal checkpoint. Ingen bytevis fortsättning eller ny fjärrverifiering av redan färdig checkpoint. En körning per manifest/resultatfil; inga samtidighetslås.
- Importen håller högst tre små ljudobjekt i RAM och återstartas helt vid fel. Använd en ny unik fjärrundermapp vid ny import. Lämnade partiella fjärrimporter raderas inte automatiskt.
- RMS/peak är signalprov, inte MFCC eller talembeddingar. Planens fulla lagrings-/ML-acceptanskriterier är inte uppfyllda bara för att transport-POC:et lyckats.

## Metadatafynd inför ett eventuellt ML-steg

NST:s CSV har 309 347 rader, 931 olika `Speaker_ID`, tio uppväxtregioner och separata `Region_of_Birth`/`Region_of_Youth`. 51 talar-ID:n har motstridiga regionpar; station + talar-ID ger 985 nycklar, varav tio fortfarande har motsägelser. Orsaken är inte fastställd. Välj ingen personnyckel eller klassfördelning utifrån okontrollerade ID:n. Stationsmetadata och stationsnummer i filnamn kan enligt källdokumentationen skilja sig.

Urvalet av tre klipp är endast ett transportprov och ligger utanför träning/validering/test. Ingen regionalt representativ lyssningskontroll, geografisk klassmappning, personoberoende split eller modellträning är gjord.

## Nästa steg när Erik vill gå vidare

1. Läs `AGENTS.md` och denna överlämning, kontrollera Git-status och aktuella resurser. Bevara användarändringar och använd befintlig Git-identitet. Små commits, ingen push utan instruktion.
2. Transport-POC:et behöver inte byggas om. Vid behov: återläs befintliga tre fjärrobjekt till en ny resultatfil och jämför.
3. Utred NST:s person-/sessionsnycklar och metadataavvikelser före större urval. Därefter välj ett litet spritt urval och kontrollera faktiskt innehåll/regioner. Klang är en möjlig senare komplettering.
4. Först därefter: låst split, MFCC eller frysta representationer och en enkel klassificerare enligt [planen](PLAN.md). Kontrollera kompatibilitet och resursbudget innan beroenden installeras.

SR-material får fortfarande inte hämtas eller bearbetas: Erik väntar på tillstånd. Kodlicens är inte vald. Inget ljud, identifierande manifest, embeddings, modellvikter eller hemligheter ska in i Git eller publiceras utan kontroll av villkoren.
