# Första återupptagbara träningspiloten

Planerad och implementerad 2026-11-03. Målet är ett enda terminalkommando som förbereder data och tränar en liten CPU-modell, med små beständiga delsteg. Koordinatkoppling ingår inte. NST används inte.

## Avgränsat experiment innan körning

- Källa: SweDia 2000:s **publika Göteborgswebbplats**, inte det åtkomstbegränsade Lundarkivet. Bara, Fole, Orsa och Burträsk; fyra publika talarval per ort, totalt 16 WAV-filer. HEAD-inventering verifierade 1,27–2,39 MB per fil; sammanlagt cirka 28 MB. Varje fil begränsas hårt till 3 MiB.
- [Katalogens villkor](https://researchdata.se/sv/catalogue/dataset/ext0020-1) begränsar användningen till forskning och/eller undervisning. Detta är en privat forskningspilot. Inget ljud, individuellt manifest eller modell publiceras. Villkoren ska inte beskrivas som CC0 eller som tillstånd för en offentlig produkt. De publika talproven är åtkomliga enligt [åtkomsttestet](SOURCE_ACCESS_TEST.md).
- [SweDias inspelningsbeskrivning](https://swedia.ling.gu.se/info/info_inspelning.html) beskriver fyra publika talprov per ort och rekrytering av representativa dialekttalare via hembygdsföreningar. Informationen ligger som bilder på originalsidan och har lästs. Det är en bättre lokal etikett än en stor region, men varje persons uppväxt är inte individuellt verifierad.
- Klasser: de fyra ortsnamnen som kategorier. Ingen geokodning, koordinatregression eller konvertering till breda regioner görs.
- Grupper: källans ort + talarval (äldre/yngre man/kvinna). Två källpersoner per klass till träning, en till validering, en till test. Ålders-/könsvalet roteras mellan orterna. Manifest och split låses före bearbetning; alla fönster från en person hålls ihop.
- Ljud: mono, omprovning till 16 kHz, upp till 180 s per fil. Icke överlappande fönster om 10 s, minst 2 s; en kortare rest under 2 s används inte. Ingen diarisation utförs, så intervjuarens korta inpass kan finnas kvar och begränsar tolkningen.
- Features: 13 MFCC, medel och standardavvikelse per fönster, totalt 26 värden. 25 ms analysram, 10 ms steg, FFT 512, 40 melband, logenergi och DCT-II. Ingen stor förtränad modell laddas ned.
- Modell: skalning på enbart träningsdata och `SGDClassifier(loss="log_loss")`, 30 epoker, batchstorlek 8, seed 42, konstant inlärningstakt 0,01 och alpha 0,001. Detta är den inkrementella varianten av projektets enkla referensmodell. Hyperparametrarna är förbestämda, inte valda på testresultat.
- Slutrapport: accuracy och macro-F1 med lika vikt per källtalargrupp, förväxlingsmatris och majoritetsreferens. Validering och test rapporteras efter full träning. Ingen justering görs efter sluttestet i denna körning.

**Detta är en liten teknisk träningspilot.** Fyra källpersoner per ort är långt under planens riktmärke för en stabil modell. Den visar att flödet går att träna och återuppta; resultatet ska inte användas som produktnoggrannhet eller bevisad förmåga att identifiera en persons uppväxtort. Individuell personöverlappning mellan orter har inte kontrollerats, och orterna kan skilja sig i inspelningsmiljö.

## Startkommando

```bash
bash /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/train.sh
```

Kommandot fungerar oavsett terminalens aktuella katalog och kan köras igen efter avbrott. Det kontrollerar Python 3.14 och rclone, installerar vid behov de hash-låsta binärpaketen i projektets `.venv`, låser en körning, upptäcker det avgränsade urvalet, för över ljud via RAM till Koofr och verifierar kopiorna. Ljudet läses sedan från Koofr via rclone för featureextraktion. Färdiga features återanvänds vid senare starter; träningen fortsätter vid sparad position.

Rclone-remoten måste redan vara lokalt konfigurerad som `dialects_app_storage:`. Fjärrmappen är `swedish_dialect_identification/training/swedia-public-v1/`, med SHA-256 som objektnamn. Ingen spegling, montering eller radering görs. Ingen hel korpus hämtas. En avbruten uppladdning kan lämna ett projektobjekt; samma innehåll återförs till samma objektväg vid omstart.

```bash
# Status utan dataöverföring eller träning:
bash scripts/train.sh --status
# Endast import och features:
bash scripts/train.sh --prepare-only
# Kontrollera en ny träningsbatch och avsluta med en sparad checkpoint:
bash scripts/train.sh --max-new-batches 1
```

## Vad som bevaras vid avbrott

| Delsteg | Sparas | Arbete som högst behöver göras om vid terminalavbrott/SIGKILL |
| --- | --- | --- |
| Metadata | Efter varje talarval; manifest och split låses när urvalet är komplett | Pågående lilla metadatapost |
| Import till Koofr | Efter varje uppladdad och återläst, SHA-256-verifierad fil | Pågående fil, högst 3 MiB; redan verifierade objekt består |
| Features | Efter varje färdig originalfil | Pågående originalfil, högst 3 MiB ljud och högst 180 s signalberäkning |
| Modellträning | Efter **varje batch om högst 8 featurefönster** | Den pågående batchen; tidigare filimport och features påverkas inte |

En checkpoint innehåller modellvikter, optimerarens räknare, skalning, epoch, nästa position, seed och bindning till exakt data, kod och numeriska bibliotek. Den skrivs med flush, `fsync`, atomärt namnbyte och katalogsynkning. En verifierad föregående generation sparas också. Efter avbrott tränas ingen redan sparad batch på nytt. Vid separat filkorruption kan återgång till föregående generation kräva ytterligare en batch; kontrollsummor upptäcker skadade checkpoints. Trasigt innehåll utan fungerande backup ger fel i stället för tyst omstart.

`Ctrl-C`, `SIGTERM` och `SIGHUP` avslutar med besked om omstart. `SIGKILL` kan inte fångas, men den gamla eller nya hela checkpointen finns kvar. Kärnans processlås släpps när processen dör, så det behövs ingen manuell borttagning av låsfil. Två träningar kan inte skriva samtidigt till samma körkatalog. Detta skyddar processavbrott; det är inte en separat backup mot diskhaveri.

## Lagring och resurser

- Allt privat tillstånd ligger i Git-ignorerade `runs/swedia-four-towns-v1/`: upptäckt metadata, manifest, objektreferenser, featurefiler, `checkpoint.bin`, dess `.previous`-generation, `journal.json`, `resources.json` och slutligen `report.json`.
- Originalen ligger på Koofr. Ingen lokal ljudcache används. Lokala pilotartefakter budgeteras till högst 64 MiB; det låsta urvalet och små features håller dem långt under detta. `.pending`-filer efter avbrott ersätts vid nästa skrivning till samma delsteg.
- Minst 6 GiB diskreserv kontrolleras före nya filer/objekt. Om träningspaket behöver installeras krävs ytterligare 512 MiB, totalt 6,5 GiB. Den verifierade `.venv` är cirka 203 MiB, under installationsbudgeten 512 MiB. Reserven justerades från 8 GiB efter en ny resurskontroll med cirka 7,2 GiB ledigt, redan installerad miljö och denna pilots små RAM-buffertar. Körningen stannar om den nya reserven underskrids.
- En process, en ljudfil åt gången och en beräkningstråd. Målet är högst 512 MiB sammanlagd RSS för Python/rclone; individuella processmaxima summeras och rapporteras som en konservativ övre gräns efter featuresteget.
- Inga nya ljudanrop behövs när features är färdiga, så fortsatt modellträning kan köras utan nätverk. Under importen återförsöks tillfälliga HTTP-fel högst tre gånger med väntan. Misslyckade delsteg stoppas med fel och fortsätter vid nästa start; inga filer hoppas över tyst.
- Kod-, data- eller versionsändringar avvisas i en befintlig feature-/modellkörning för att undvika blandade experiment. En ny separat körkatalog under `runs/` behövs då. Öppna bara egna betrodda checkpointfiler; pickleformatet är inte säkert för okända filer.

## Kontroller före överlämning

Tester finns för verklig SIGKILL under checkpointskrivning, skadad senaste checkpoint, parallellt skrivlås, talarläckage, träningsbaserad skalning, ofullständigt ljud och avbrott mellan featurefiler. Ett avbrott efter lärd men ännu osparad batch ska ge exakt samma koefficienter, intercept och optimerarräknare efter återupptagning som en obruten syntetisk kontrollkörning.

```bash
OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 VECLIB_MAXIMUM_THREADS=1 \
  .venv/bin/python -m unittest discover -s tests -v
```

**Verifierat 2026-11-03:** 28 tester godkända. Hela startkommandot är dessutom provat med 16 syntetiska toner och verklig lokal rclone-läsning: en batch sparades, en ny process återupptog till nästa batch och en tredje process slutförde alla 30 epoker och skrev slutrapport. Detta är ett separat systemtest under `runs/training-smoke-synthetic/`, inte ett mänskligt dialektresultat.

**Överföringsgodkännande och verkliga förberedelser:** efter automatisk godkännandegransknings ursprungliga avslag godkände Erik uttryckligen lagring och lokal träning av just de 16 SweDia-talproven till `dialects_app_storage:swedish_dialect_identification/training/swedia-public-v1/`. `--prepare-only` har därefter slutförts: 16 verifierade Koofr-objekt och 16 lokala featurefiler, sammanlagt 27 989 668 byte källjud. Lokal ljudcache: 0 byte. RSS-övre gräns för Python/rclone: 252 985 344 byte (cirka 241 MiB). Två riktiga batcher har därefter sparats i separata processer med `--max-new-batches 1`. Den andra processen återupptog efter batch 1 och fortsatte till batch 2 utan ny ljudhämtning. Vid första överlämningen fortsatte ordinarie startkommando från steg 2. Erik har därefter slutfört 30 epoker och 180 batcher; full rapport och checkpoint är verifierade. Resultat och tolkning finns i [resultatrapporten](RESULTS_SWEDIA_PILOT.md).

Det verkliga urvalet gav 92 featurefönster och split 8/4/4 källpersoner. Vid den första överlämningen upptog hela den riktiga körkatalogen cirka 180 KiB lokalt, utöver miljön; checkpointen hade `step=2`, `epoch=0`, `offset=16` och ingen slutrapport fanns ännu. Dessa är kontrollkörningens statusvärden, inte framtida garantier om filstorlek eller modellresultat.
