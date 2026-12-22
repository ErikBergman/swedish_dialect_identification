# Överlämning till nästa Codexchatt

Senast uppdaterad: 2026-11-08, Europe/Stockholm.
Projekt: `/Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification`.

## Aktuellt: större RixVox-körning med födelseort

Erik har valt födelseort som geografisk proxy, kompakt Rich-förlopp (variant 1) och uttryckligen beställt GitHub-push. `bash scripts/setup_imac.sh` installerar de låsta träningsberoendena på Apple Silicon. `bash scripts/train_birthplace.sh` bygger egna personkopplingar, koordinater, metadata och features och tränar MFCC/SGD-regressorer för latitud och longitud. Den behöver inga privata Klang-/SweDia-körningar. Samma kommando återupptar efter avbrott. Epokbokmärken och batchbokmärken kan användas med `--resume-from`, som får en separat återstartskatalog. [Installations- och körinstruktioner](RIXVOX_BIRTHPLACE.md)

Födelseortsbeslutet gäller den här nya körningen och ersätter kravet på belagd uppväxt för dess etiketter. Äldre resultat och äldre körkatalogers datakontrakt behålls som historik. Kör inte en full datapreparering eller nattträning automatiskt här. Erik startar den större körningen på iMacen.

## Första lokala Klang- och RixVox-träningen

`.venv/bin/python -u scripts/train_rixvox_local.py` kompletterar den befintliga Klang-augmenteringen med ett tak på tolv klipp per granskad RixVox-talare inom 50 km. Bara och Fole tillför talare. Uppväxtbelägg, textmetadata och ljudnivå gallras före träning. Utdata och återupptagning ligger i `runs/rixvox-local-klang-v1/`. [Kommando och jämförelsetest](RIXVOX.md#första-lokala-träningskörningen-med-klang-och-rixvox)

## RixVox och geografisk täckning

Helindexeringen är klar för alla 944 RixVox-filer. En granskning av riksdagstexter och kompletterande offentliga uppväxtuppgifter hittade sex talare inom 50 km från Bara och två inom 50 km från Fole. Inom samma avstånd hittades inga kring Burträsk eller Orsa i det granskade urvalet. Ytterligare sex talare ligger 50–100 km från en pilotort. Timtalen bygger på ljudmetadata. Beläggsanföranden och ljudkvalitet behöver kontrolleras inför träning. Aggregerad rapport och privata källbeslut ligger i `runs/rixvox-geography-review-v1/`. [Metod och täckning](RIXVOX.md#geografisk-täckning-kring-pilotorterna)

## Klang med dataaugmentering

`.venv/bin/python -u scripts/train_klang_augmented.py` startar den nya körningen med sex ljudvarianter och samma talaruppdelning som originalet. Träning och featureextraktion kan återupptas. Utdata ligger i `runs/klang-augmented-v1/`. Rapporten jämför båda modellerna på rena och störda Klang-klipp samt på det fasta SweDia-testet när dess lokala featurecache finns. [Kommando, inställningar och mått](KLANG_EXPANSION.md#träning-med-dataaugmentering)

## Strömmad Klang-träning

`.venv/bin/python -u scripts/train_klang.py` startar en separat koordinatmodell på `sv-raw`. Den läser tre versionslåsta Parquet-filer i HTTP-intervall från Hugging Face, använder matchade prefix som koordinatetiketter och återupptar från sparade features och batcher. [Startkommando och utvärdering](KLANG_EXPANSION.md#strömmad-koordinatträning)

## Separat koordinatdataset

Erik har nu startat koordinatspåret. `data/geography-v1/locations.csv` kopplar ortnamn, femsiffriga postnummer och tresiffriga prefix till de två målvariablerna `latitude` och `longitude`. Bygg och slå upp med `scripts/build_geography.py`. Prefixpunkter har eget typfält och källstöd. Namnkollisioner kräver kontroll av kommunkod. [Dataset, uppslag och källor](GEOGRAPHY.md)

## Klang valt för nästa datapilot

Erik vill försöka använda hela Klang. `sv-raw` har 1 883 klipp-ID:n, varav 1 804 också finns i `sv-clean`. De fyra exakta referensprefixen har 1 talar-ID kring 233, 4 kring 621 och 0 vardera kring 794 och 937. En kopia av de fyra befintliga SGD-modellerna kan tränas vidare med tillförlitligt etiketterade batcher. Att använda hela Klang kräver en träningsuppgift som kan ta emot klipp utan fyrortsetikett. [Revision, täckning och modellalternativ](KLANG_EXPANSION.md)

## Träningsindikator

Alla träningskommandon använder en gemensam Rich-stapel. Den extrapolerar tränings- och checkpointtid efter cirka tre sekunder med nya batcher. Fyrdelade körningar visar en sammanlagd uppskattning. Vid återupptagning mäts takten på nytt. Befintliga checkpoints och features kan fortfarande läsas. [Träning och tidsuppskattning](LONG_TRAINING.md)

## Lokalt gränssnitt för systemljud

`bash scripts/listen.sh` bygger och öppnar [Dialektlyssnaren](LIVE_DIALECT.md) på macOS. Appen startar vilande. Efter **Start** läser den uppspelningsljud via en Core Audio-tapp och använder den slutförda Klang-modellen för att visa avstånd till Bara, Burträsk, Fole och Orsa. Första bedömningen kräver tre användbara tiousekundersblock. Under pauser ligger det senaste resultatet kvar. `bash scripts/listen.sh --self-test` provar den lokala modellkopplingen och pauslogiken med syntetiskt ljud.

## Återkommande test kring pilotorterna

Det fasta SweDia-urvalet reserverar 60 prover från 15 andra orter för utvärdering. Testet jämför modellens fyra områdesklasser med inventeringens områdesindelning och särredovisar 32 prover från namngivna närområden. Använd `scripts/evaluate_nearby.py --train-epochs N` för en ny längre session med efterföljande test. [Metod och kommandon](NEARBY_EVALUATION.md) · [Resultatlogg](nearby-evaluations.json)

## Senast genomfört: länkinventering runt de fyra orterna

Erik bad att hitta så många ljudklipp som möjligt runt Bara, Fole, Orsa och Burträsk och därefter invänta vidare instruktioner. [Inventeringen](NEARBY_CLIPS.md) gav 3 389 olika ljudadresser: 672 i namngivna närområden, 23 på ursprungsorterna och 2 694 i separat regional reserv. 693 av 695 nära/ursprungsortslänkar fick positiv HEAD. 60 SweDia-talprov från 15 andra orter har positiv HEAD; Isof och Oremål kompletterar. Antalen gäller adresser, inte unika personer eller godkänt träningsunderlag. Behåll varje källort separat; `place_collected` är inte uppväxtort.

Öppna `runs/nearby-clips-v1/index.md` och områdeslistorna där. Privata källpost-/ljudlänkar, HEAD och metadata finns i samma ignorerade katalog; aggregerad rapport och inventeringsverktyg versionshanteras. Inga ljudbyte, Koofr-uppladdningar, mejl, koordinatkopplingar eller träningssteg ingick. Invänta Eriks vidare instruktioner före import eller nya experiment.

## Senast förberett: kommando för längre träning

Erik bad om ett kommando för längre träning. [Kommando och plan](LONG_TRAINING.md): `.venv/bin/python -u scripts/train_long.py --epochs 300`. Fyra modeller tränas från grunden med samma 16-gruppsurval och fyrdelade split, snapshot vid 35 och slutpunkt vid 300. Tidigare modeller bevaras; nytt utdata ligger i `runs/swedia-long-300-v1/`. Samma kommando återupptar batchvis efter avbrott; annat epochtal får separat katalog. Detta är fortsatt utforskande CV på samma personer och ingen ny oberoende testmängd. Ingen större körning har startats av Codex; bara verklig förkontroll utan träning. 46 tester passerar.

Eriks egen 300-epokskörning har därefter verifierats som färdig i den privata rapporten: 6/16 rätt (37,5 %, macro-F1 0,275) mot 5/16 vid 35 epoker. Bara och Orsa 3/4 vardera, Fole och Burträsk 0/4. Resultatet gäller samma tidigare använda 16 grupper och är inte en ny oberoende utvärdering.

## Senaste körning: 60 epoker och 16 poolade testgrupper

Erik bad sedan om mer träning och fler testgrupper. [Förbestämd korsvalidering](CROSS_VALIDATION.md) är klar: fyra modeller med åtta träningsgrupper/fyra valideringsgrupper/fyra testgrupper vardera. Alla befintliga 16 källtalargrupper testas en gång per epochpunkt, alltid utanför just den modellens träning och skalning. Inga nya personer eller ljud har hämtats. Modellerna tränades från grunden till 60 epoker med snapshot vid 35; gamla vikter användes inte för roterade splitar.

Poolad accuracy är 5/16 (31,25 procent) vid både 35 och 60 epoker, macro-F1 0,236; majoritetsreferens 25 procent. Foldarnas accuracy är 50/0/50/25 procent vid båda punkterna, utan någon rätt/fel-förändring mellan dem. Originalsplitten har fortsatt 50 procent test och 75 procent validering. Det bredare resultatet är ingen direkt försämring från 50 procent eftersom testurval/modeller skiljer sig. Ingen observerad förbättring av extra träning. Alla 16 grupper har nu använts även för träning i andra foldar; detta är utforskande CV och inget nytt oberoende sluttest.

Kommando: `.venv/bin/python scripts/cross_validate.py`. Lyckad körning under `runs/swedia-cross-validation-v2/`, med fyra foldkataloger, plan/splitar, privata prediktioner, `report.json` och `post-check.json`. Första körningen (`v1`) tränade klart men stoppades av en precisionstillblandning i kontrollberäkningen av skalningsmedel. Rättningen ändrade endast kontrollreferensen till float64; omkörningens fyra slutmodeller är exakt identiska med de första. Ingen hyperparameter eller tolerans ändrades. Följ den nya katalogen, inte den avbrutna rapporteringen i v1.

44 tester passerar, inklusive CV-splitar, dubbelräkning, återupptagning vid snapshot och numerisk kontrollprecision. Originalets 30- och 35-epoksartefakter var byteidentiska efteråt; träningskodens ursprungliga bindning är orörd. Fold 0 vid 35 återgav den faktiska tidigare modellens vikter och optimerarräknare exakt. Fortsatt modellval behöver nya personer och ett nytt förbestämt upplägg. Koordinatkopplingen väntar.

## Senast genomförda körning: kort fortsättning och självtest

Erik bad därefter uttryckligen om en kort träningssession och aktuell träffsäkerhet. [Körplan och resultat](SELF_TEST.md): en kopia av den färdiga modellen fortsattes exakt fem epoker till 35 epoker och 210 batcher, med oförändrat urval, split och övriga inställningar. Träning 8/8 rätt (100 %), validering 3/4 (75 %, före 50 %), test oförändrat 2/4 (50 %, macro-F1 0,33). Det redan granskade testet användes bara diagnostiskt, utan sökning eller val av bästa modell. Originalet på 30 epoker är bevarat och byteverifierat; inget nytt ljud hämtades eller laddades upp. De fem extra epokerna gav ingen observerad testförbättring.

Verktyg: `.venv/bin/python scripts/self_test.py`. Separata privata artefakter under `runs/swedia-self-test-v1/`; samma kommando återupptar kopian vid behov, och den slutförda kopian får inga fler batcher vid omkörning. `continuation.json` binder ursprunglig checkpoint och den förbestämda körplanen; `comparison.json` har före/efter, måttkontroller och resurser; `post-check.json` visar ändrade vikter och exakt 235 tillagda optimeraruppdateringar. Tre nya tester och hela sviten, 39 tester, passerar. Den ordinarie träningskoden ändrades inte. Koordinatkopplingen väntar fortfarande. Gör inga fler epoker automatiskt; nästa kvalitetssteg kräver bättre underlag enligt avsnittet nedan.

## Senast genomförda steg: fler talare och åtkomstvägar

Erik bad att köra nästa steg efter resultatgranskningen. En begränsad, återupptagbar metadatagranskning är nu genomförd; se [rapporten](SOURCE_EXPANSION.md). SweDias Lundsarkiv visar 13 konsultkoder för spontantal i Bara och 12 i Fole, totalt 17 ytterligare koder utanför de publika fyrpersonsurvalen. Orsa och Burträsk hittades inte i de granskade samlingslistorna; detta är inte bevis om hela korpusens täckning. Det tidigare ljudtestets 403 har inte prövats igen. Arkivets tillgång och projektets användningar behöver klarläggas med förvaltaren/deponenten.

Isofs samtliga träffar i de avgränsade ortsfrågorna granskades: Bara 118, Fole 0, Orsa 40, Burträsk 40 poster. Endast Bara gav uttryckligt CC-märkta ljudposter, fem poster med fyra kandidat-ID:n i poster med en informant. Kandidaterna saknade strukturerade geografifält; två hade biografier, varav en visade livslång anknytning till en annan ort. Ingen ny individ har godkänts för fyrortsträning. Tomt licensfält och katalogens platsmatchning får inte fyllas ut med antaganden.

Kod: `scripts/audit_source_expansion.py`. Kör om samma kommando för verifierad cacheåteranvändning; 151 svar, 6 325 511 byte, inga nya paket. Privata metadata och färdiga mejlutkast finns under `runs/source-expansion-v1/`, utkasten i `requests/swedia-access.txt` och `requests/isof-data-and-rights.txt`. **Inga mejl har skickats; Erik har inte beställt utskick.** Ingen ny ljudhämtning, Koofr-uppladdning, träning eller koordinatkoppling har gjorts. Ursprunglig träningskod/checkpoint är orörd. Hela testsamlingen har 36 passerande tester.

Nästa beroende är besked om SweDia-åtkomst/användning och kompletterad talarmetadata, med Isof som kompletterande spår. Presentera de konkreta utkasten om Erik vill ta kontakten. Bygg inte fler epoker eller extra segment av samma personer som ersättning för fler oberoende talare. Ett nytt experiment behöver separat körkatalog och nytt förbestämt utvärderingsupplägg.

## Uppnått delmål: återupptagbar träning och första resultat

Erik har kört startkommandot till slut. Den verkliga SweDia-modellen är färdigtränad med 30 epoker och 180 sparade batcher; rapport och checkpoint har verifierats. Test: två rätt av fyra källtalargrupper (50 procent), macro-F1 0,33 och majoritetsreferens 25 procent. Validering: två av fyra, macro-F1 0,50. Se [resultat och tolkning](RESULTS_SWEDIA_PILOT.md). Underlaget är för litet för ett stabilt kvalitetsbesked. Koordinatkopplingen ska fortfarande vänta. Befintligt kommando:

```bash
bash /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/train.sh
```

Se [pilotplan och avbrottsskydd](TRAINING_PILOT.md). Urvalet är 16 publika SweDia-talprov från Bara, Fole, Orsa och Burträsk, fyra källpersoner per ort, med fast split 8/4/4. Ortsetiketten följer källans lokala dialektprov; individuellt verifierad uppväxt och diarisation saknas och får inte påstås vara lösta. Användningen är en privat forskningspilot enligt katalogens forskning-/undervisningsvillkor; inga data eller modellvikter publiceras.

Import och features sparas per originalfil om högst 3 MiB. Modell, skalning och exakt nästa träningsposition sparas atomärt efter varje batch om högst åtta featurefönster. Kör samma kommando efter avbrott. En föregående checkpoint och processlås finns. Ändrad data, kod eller numeriska beroenden avvisas i en befintlig körning. Ingen full lokal ljudsamling lagras; original går via Koofr. Alla privata artefakter ligger under ignorerade `runs/`.

Python 3.14.4, NumPy 2.5.4, SciPy 1.18.1 och scikit-learn 1.9.1 är installerade i `.venv` via binärhjul. Alla sju beroenden är hash-låsta i `requirements-training.lock`. Miljön är cirka 203 MiB. Efter ny resurskontroll med cirka 7,2 GiB ledigt används 6 GiB diskreserv för den lilla RAM-baserade körningen. Bara om paket behöver installeras krävs ytterligare 512 MiB, totalt 6,5 GiB. 28 tester passerar, inklusive verklig SIGKILL under checkpointskrivning, exakt modellidentitet efter återupptagning av osparad batch och lås mot samtidiga processer.

**Godkännande och verklig kontrollkörning klara:** Erik svarade uttryckligen ”Ja, godkänn lagring och lokal träning” för just de 16 SweDia-talproven och `dialects_app_storage:swedish_dialect_identification/training/swedia-public-v1/`. Automatisk granskning godkände därefter förberedelserna. Alla 16 källfiler, totalt 27 989 668 byte, är verifierade på Koofr och 16 lokala featurefiler är klara. Ingen lokal ljudcache finns. Förberedelsekörningens RSS-övre gräns var 252 985 344 byte (cirka 241 MiB).

Två riktiga träningsbatcher har körts i separata processer med `--max-new-batches 1`; den andra återupptog efter den första utan ny ljudhämtning. Erik fortsatte därefter till steg 180 och alla 30 epoker. Ordinarie `runs/swedia-four-towns-v1/checkpoint.bin` och `report.json` matchar varandra och aktuell programversion. Featurefönster per split: 47/22/23, källtalargrupper 8/4/4. `--status` visar att körningen är klar. En omkörning med samma kod/data tränar inga nya batcher. Ge inte ett nytt syntetiskt eller större experiment samma körkatalog.

En separat full syntetisk körning finns under `runs/training-smoke-synthetic/`: batch 1 och 2 sparades i separata processer, sedan återupptogs till 30 epoker och slutrapport. Detta är inte ett dialektresultat. Den körningen föregick den senare diskreservjusteringen och ska inte återupptas med ändrad kod; behov av ny syntetisk kontroll hanteras i en ny separat testkatalog.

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
- POC-budget: 64 MiB lokala data, 8 GiB ledig diskreserv, 4 MiB per objekt, mål 256 MiB RSS. Inga stora modeller/installationer. Detta är den historiska transportbudgeten; aktuell träningsbudget beskrivs överst och i pilotplanen.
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
2. Originalträningen, femepoksfortsättningen och fyrdelad korsvalidering till 60 epoker är klara; gör inte om importen eller träningen och be inte om samma godkännande igen. Läs [korsvalideringen](CROSS_VALIDATION.md), [originalresultatet](RESULTS_SWEDIA_PILOT.md) och [självtestet](SELF_TEST.md). Inga koordinater ska kopplas på.
3. Läs [den genomförda utökningsgranskningen](SOURCE_EXPANSION.md); gör inte om hela inventeringen. Åtkomstförfrågningar är förberedda privat men inte skickade. Före nästa modellförsök krävs fler oberoende talare, individuell ortsanknytning, intervjuarinpass och källvillkor. Sluttestet har nu granskats; ett nytt förbestämt utvärderingsupplägg behövs för fortsatt modellval. Produkt- och modellpublicering är inte klarlagda. Skicka inga externa förfrågningar utan instruktion.
4. Nytt dataurval eller ny modellkonfiguration ska använda en separat körkatalog. Färdiga features kan återanvändas bara med kontrollerad käll-/konfigurationsbindning. Inget nytt NST-arbete ska startas.

SR-material får fortfarande inte hämtas eller bearbetas: Erik väntar på tillstånd. Kodlicens är inte vald. Inget ljud, identifierande manifest, embeddings, modellvikter eller hemligheter ska in i Git eller publiceras utan kontroll av villkoren.
