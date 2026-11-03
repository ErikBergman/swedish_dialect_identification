# Överlämning till nästa Codexchatt

Senast uppdaterad: 2026-11-03, Europe/Stockholm.
Projekt: `/Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification`.

## Aktuellt delmål: ett startkommando för återupptagbar träning

Erik har beställt ett terminalkommando som startar träning och inte förlorar mer än små delsteg om terminalen avbryts. Koppling till koordinater ska vänta. Startkommandot är implementerat:

```bash
bash /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/train.sh
```

Se [pilotplan och avbrottsskydd](TRAINING_PILOT.md). Urvalet är 16 publika SweDia-talprov från Bara, Fole, Orsa och Burträsk, fyra källpersoner per ort, med fast split 8/4/4. Ortsetiketten följer källans lokala dialektprov; individuellt verifierad uppväxt och diarisation saknas och får inte påstås vara lösta. Användningen är en privat forskningspilot enligt katalogens forskning-/undervisningsvillkor; inga data eller modellvikter publiceras.

Import och features sparas per originalfil om högst 3 MiB. Modell, skalning och exakt nästa träningsposition sparas atomärt efter varje batch om högst åtta featurefönster. Kör samma kommando efter avbrott. En föregående checkpoint och processlås finns. Ändrad data, kod eller numeriska beroenden avvisas i en befintlig körning. Ingen full lokal ljudsamling lagras; original går via Koofr. Alla privata artefakter ligger under ignorerade `runs/`.

Python 3.14.4, NumPy 2.5.4, SciPy 1.18.1 och scikit-learn 1.9.1 är installerade i `.venv` via binärhjul. Alla sju beroenden är hash-låsta i `requirements-training.lock`. Miljön är cirka 203 MiB. Start kräver 8,5 GiB ledigt; fortsatta filsteg kontrollerar 8 GiB diskreserv. 28 tester passerar, inklusive verklig SIGKILL under checkpointskrivning, exakt modellidentitet efter återupptagning av osparad batch och lås mot samtidiga processer.

**Väntar på uttryckligt överföringsgodkännande:** automatisk godkännandegranskning avvisade kontrollkörningen eftersom de 16 SweDia-röstproven och Koofr-destinationen måste godkännas särskilt. En fråga har ställts i chatten om just `dialects_app_storage:swedish_dialect_identification/training/swedia-public-v1/`. Ingen verklig SweDia-import eller träning får påstås genomförd innan detta är löst. En full körning av startkommandot med syntetiska toner och lokal rclone-läsning är klar under `runs/training-smoke-synthetic/`: batch 1 och 2 sparades i separata processer, sedan återupptogs till 30 epoker och slutrapport. Detta använder inte mänskliga röster och är inte ett dialektresultat. RSS-övre gräns: 150 585 344 byte; syntetiska testartefakter cirka 1,56 MB.

## Aktuellt beslut: NST bortvalt helt

Erik har valt bort NST Swedish ASR helt eftersom tio breda uppväxtregioner, exempelvis ”Norrland”, inte ger tillräckligt detaljerad data för idén. Detta ersätter tidigare förslag om NST för grovträning följt av finjustering. Använd inte NST för träning, finjustering eller utvärdering och fortsätt inte import- eller metadataarbetet för den källan.

Nästa större källval ska prioritera dokumenterad uppväxtort eller ett tydligt avgränsat lokalt område kopplat till talaren. SweDias publika lokala dialektprov är valda för den lilla tekniska forskningspiloten ovan; fortsatt granskning av SweDia och Isof behövs före större träning. Klang och RixVox är kompletterande spår om geografin kan styrkas; postnummer eller valkrets ensam är inte verifierad uppväxtort.

Koofr/rclone-flödet och dess verifierade transportresultat återanvänds för nästa källa. Befintliga provfiler, kod och mätningar behålls som historik; detta beslut innebär ingen radering av lokala filer eller fjärrobjekt.

## Uppnått delmål: historiskt Koofr/rclone-POC

Transportprovets dåvarande avgränsning: välj en begränsad datakälla och få igång dataflöde från Koofr via rclone till MacBooken. Ingen fungerande app behövdes. **Detta transportdelmål är genomfört och verifierat.** Se [rapport, licensunderlag och syntetiska testkommandon](STREAMING_POC.md).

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
- Privata checkpoints: `runs/pilot/synthetic.json`, `runs/pilot/nst.json`. Båda är klara och sparas som historik. För ett nytt transporttest används det syntetiska manifestet; NST-provet ska inte byggas ut eller användas i modellförsök.
- Kod: `scripts/stream_poc.py`, `scripts/import_nst_poc.py`. Endast standardbibliotek och rclone; testat med Python 3.14.4, rclone 1.75.2. ffmpeg finns men behövs inte för detta POC.

## Resurser och viktiga begränsningar

- MacBook Air M2, 16 GiB RAM. Vid start 10,35 GiB ledigt lokalt; Koofr cirka 1,01 TiB ledigt. Kontrollera igen före nästa körning.
- POC-budget: 64 MiB lokala data, 8 GiB ledig diskreserv, 4 MiB per objekt, mål 256 MiB RSS. Inga stora modeller/installationer. Lagrings-/minnesbudget för träning är ännu inte fastställd.
- Läsning sker objektvis till RAM med 64 KiB block; avbrutet objekt börjar om från noll. Färdigt objekt hoppas över enligt betrodd lokal checkpoint. Ingen bytevis fortsättning eller ny fjärrverifiering av redan färdig checkpoint. En körning per manifest/resultatfil; inga samtidighetslås.
- Den historiska NST-importen höll högst tre små ljudobjekt i RAM och återstartades helt vid fel. Återanvänd resursprinciperna för nästa godkända källa; starta inga nya NST-importer.
- RMS/peak är signalprov, inte MFCC eller talembeddingar. Planens fulla lagrings-/ML-acceptanskriterier är inte uppfyllda bara för att transport-POC:et lyckats.

## Historiska metadatafynd: varför NST inte används

NST:s CSV har 309 347 rader, 931 olika `Speaker_ID`, tio uppväxtregioner och separata `Region_of_Birth`/`Region_of_Youth`. 51 talar-ID:n har motstridiga regionpar; station + talar-ID ger 985 nycklar, varav tio fortfarande har motsägelser. Orsaken är inte fastställd. Dessa fynd sparas som historik och ska inte utredas vidare inom den aktuella planen. Stationsmetadata och stationsnummer i filnamn kan enligt källdokumentationen skilja sig.

Urvalet av tre klipp är endast ett transportprov och ligger utanför träning/validering/test. Ingen regionalt representativ lyssningskontroll, geografisk klassmappning, personoberoende split eller modellträning är gjord.

## Nästa steg när Erik vill gå vidare

**Genomfört åtkomsttest 2026-11-03:** se [testprotokollet](SOURCE_ACCESS_TEST.md). Utan inloggning lästes 4 096 byte vardera från ett publikt SweDia-WAV-prov, en MP3 via Dialektkartan och en MP3 via Folke; alla tre svarade 206. Ingen ljudfil sparades, inget laddades upp till Koofr och ingen träning kördes. Lunds SweDia-metadata var läsbar men testad WAV-nedladdning gav 403; katalogens äldre SweDia-domän gav DNS-fel. Full forskningskorpusåtkomst är inte verifierad.

Isofs två testposter innehöll ortskoordinater men relationen var `place_collected`, inte verifierad uppväxtort. Folkes testpost angav CC BY 2.5 SE, medan Dialektkartans licensfält var tomt. Licensfyndet gäller bara den posten. Privata råloggar och metadata, totalt cirka 3 MB, ligger i ignorerade `runs/access-probe/`. Starta inte om hela åtkomstundersökningen; nästa steg är att belägga användningsvillkor och talaranknytning för ett litet konkret urval.

1. Läs `AGENTS.md` och denna överlämning, kontrollera Git-status och aktuella resurser. Bevara användarändringar och använd befintlig Git-identitet. Små commits, ingen push utan instruktion.
2. Slutför vid behov den konkreta överföringsfrågan ovan. När den är godkänd: kör `bash scripts/train.sh --prepare-only`, följt av `bash scripts/train.sh --max-new-batches 1` för att verifiera en riktig sparad träningsbatch. Inga koordinater ska kopplas på.
3. Lämna det vanliga startkommandot till Erik för att starta/fortsätta den fulla lilla körningen. Färdiga features återanvänds och träning efter förberedelser kräver inget nätverk. Inget nytt NST-arbete ska startas.
4. Före större experiment: granska fler oberoende talare, individuell ortsanknytning, intervjuarinpass och källvillkor. Produkt- och modellpublicering är inte klarlagda. Skicka inga externa förfrågningar utan instruktion.

SR-material får fortfarande inte hämtas eller bearbetas: Erik väntar på tillstånd. Kodlicens är inte vald. Inget ljud, identifierande manifest, embeddings, modellvikter eller hemligheter ska in i Git eller publiceras utan kontroll av villkoren.
