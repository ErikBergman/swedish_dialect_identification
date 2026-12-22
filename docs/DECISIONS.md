# Beslutslogg

## Nytt beslut: födelseort, iMac M1 och publicerad träningskod

- Erik väljer födelseort som geografisk etikett för större RixVox-träning och accepterar längre körning över natten eller flera dygn.
- Körningen är fristående från tidigare privata piloter och använder de entydiga personkopplingarna och födelseorterna i SWERIK, med exakta Wikidata-ID:n för koordinatuppslag.
- Behåll MFCC/SGD som första större koordinatbaslinje. Standard är alla 944 källfiler, kvalitetssållning, persondelning 70/15/15 och 30 epoker.
- Rich-variant 1 är vald. Varje träningsbatch sparas, med epokbokmärken och separata återstarter från valda bokmärken.
- Erik har uttryckligen beställt att uppdateringen ska pushas till GitHub. Ljud, individuella metadata och träningsartefakter hålls lokala.
- Se [installations- och körplanen](RIXVOX_BIRTHPLACE.md).

## 2026-11-02: Inriktning och arbetssätt

- Bygg ett avgränsat första ML-projekt med breda dialektområden. Exakta klasser avgörs av datatäckning och etikettkvalitet.
- Börja med en enkel akustisk referensmodell. Jämför senare med frysta talembeddingar och en enkel klassificerare.
- Talare hålls åtskilda mellan träning, validering och test.
- SR är en möjlig kompletterande källa, inte ett krav för projektets genomförande.
- Erik har mejlat SR om tillåtelse att använda API:et för ett open source-projekt. Tillstånd är ännu inte dokumenterat som beviljat.
- Använd befintlig Git-identitet och små commits. Ingen push är beställd.
- Kodlicens väljs innan publicering. Ingen licens för kod, data eller modeller antas automatiskt gälla för de andra.

## 2026-11-03: Koofr-anslutning verifierad och överlämning

- Koofr via rclone är valt fjärrlager med begränsad lokal buffert enligt planen. Längre körtid accepteras.
- Erik har skapat remoten `dialects_app_storage:` och delat en lyckad `rclone lsd`-körning. Mapplistning och inloggning fungerar; läsning av filinnehåll och skrivning är ännu inte verifierade.
- Resursbudget, isolerad lagringspilot och NST:s metadata är nästa steg. Status och fortsättningsprompt finns i [överlämningen](HANDOFF.md).

## 2026-11-03: Transport-POC genomfört

- Erik avgränsade delmålet till ett litet Koofr/rclone-POC utan fungerande app. Detta är verifierat med syntetiskt ljud och tre NST-klipp om totalt 432 132 byte och 13,5 sekunder.
- NST:s CC0 kontrollerades på nytt. Efter automatisk gransknings begäran godkände Erik uttryckligen uppladdning av de tre röstklippen till projektets privata Koofr-mapp och efterföljande streaming till RAM.
- 64 MiB lokal databudget, 8 GiB diskreserv, högst 4 MiB per objekt och mål 256 MiB RSS. Ingen lokal ljudcache eller full arkivhämtning. Inga nya Pythonberoenden installerades.
- Verifierat: avbrott/omstart, SHA-256, identiska enkla signalmått och inga dubblerade resultat. Detta är inte en MFCC-/embedding- eller träningspilot.
- NST:s motstridiga talar-/regionuppgifter ska utredas innan personer grupperas, klasser väljs eller split låses. Alla tre transportprov är exkluderade från träning.
- Se [resultat och körkommandon](STREAMING_POC.md) samt [uppdaterad överlämning](HANDOFF.md).

## 2026-11-03: NST väljs bort helt; mer detaljerad geografi krävs

- Erik beslutade att helt avstå från NST Swedish ASR. Tio breda uppväxtregioner, bland annat ”Norrland”, är för ospecifikt för idén. Volymen väger inte upp bristen på geografisk detalj.
- NST ska inte användas för grovträning, finjustering eller utvärdering. Tidigare förslag om NST följt av finjustering är avfört, liksom fortsatt NST-import och metadatautredning.
- Prioritera dokumenterad uppväxtort eller ett tydligt avgränsat lokalt område knutet till talaren. Representativa koordinater får inte skapa skenbar precision för grova etiketter.
- Granska i första hand SweDia 2000 och Isof för ortsanknytning, personnycklar och användningsvillkor. Klang och RixVox är kompletterande spår om geografins innebörd och detaljnivå kan styrkas. Ingen ersättningskälla är ännu vald.
- Det genomförda Koofr/rclone-POC:et, dess kod, provfiler och mätningar behålls som historik. Transportflödet återanvänds för nästa källa. Dokumentationsändringen innebär ingen radering lokalt eller på Koofr.
- Detta beslut ersätter tidigare NST-prioritering i loggen. Se [aktuell plan](PLAN.md) och [överlämning](HANDOFF.md).

## 2026-11-03: Startkommando och små checkpoints

- Erik beställde ett terminalkommando för träning och betonade små förluster vid terminalavbrott. Koordinatkopplingen ska vänta.
- En avgränsad privat forskningspilot har implementerats med 16 publika SweDia-talprov från fyra orter, MFCC och inkrementell logistisk klassificering. Full korpusåtkomst eller publiceringsrätt antas inte. NST används inte.
- Import och features sparas per fil om högst 3 MiB. Modell, optimerarräknare, skalning och nästa träningsposition sparas atomärt efter högst åtta featurefönster, med föregående generation som reserv.
- 28 tester och en full syntetisk körning av startkommandot har verifierat flödet och återupptagningen. Verklig SweDia-import stoppades först av automatisk granskning, men Erik godkände därefter uttryckligen lagring och lokal träning. Alla 16 filer/features och återupptagning mellan två riktiga träningsbatcher är nu verifierade; se [pilotplanen](TRAINING_PILOT.md) och [överlämningen](HANDOFF.md).

## 2026-11-03: Resursjustering och överlämning av riktig körning

- Vid återstart hade ledigt utrymme minskat till cirka 7,2 GiB och den ursprungliga 8,5 GiB-startgränsen stoppade körningen före hämtning. Träningsmiljön var redan installerad och ingen lokal ljudcache behövs. Reserven för denna lilla pilot justerades därför till 6 GiB, med extra 512 MiB endast vid paketinstallation.
- 28 tester passerade efter justeringen. Förberedelserna verifierade alla 16 Koofr-objekt och 16 lokala featurefiler; källjud 27 989 668 byte, uppmätt RSS-övre gräns cirka 241 MiB.
- En första riktig batch sparades och en ny process återupptog till batch två. Ordinarie startkommando lämnas till Erik för resten av träningen. Sluttestresultat har inte granskats och koordinatkopplingen väntar.

## 2026-11-03: Första SweDia-träningen slutförd

- Erik körde startkommandot till slut: 30 epoker, 180 sparade batcher. Modell/checkpoint och slutrapport matchar; ingen ny träning behövdes för resultatgranskningen.
- Test: två rätt av fyra källtalargrupper (50 procent), macro-F1 0,33; majoritetsreferens 25 procent. Validering: två av fyra, macro-F1 0,50. Det lilla underlaget medger inget stabilt kvalitetsbesked.
- Det tekniska träningsdelmålet är uppnått. Nästa modellförsök behöver fler oberoende personer och granskning av talaranknytning, intervjuarinpass och miljöeffekter, med ett nytt förbestämt utvärderingsupplägg eftersom sluttestet nu är granskat. Koordinatkopplingen väntar.
- Endast aggregerade resultat dokumenteras i [resultatrapporten](RESULTS_SWEDIA_PILOT.md); rådata, talar-ID:n och modellvikter förblir privata.

## 2026-11-03: Fler talare granskas före nästa modellförsök

- På Eriks begäran om nästa steg granskades enbart publik SweDia-/Isof-metadata, med beständig sidcache och små anrops-/bytebudgetar. Ingen ny ljudimport, träning eller koordinatkoppling gjordes.
- SweDia gav 17 ytterligare konsultkoder i Bara/Fole. Orsa och Burträsk saknades i de granskade samlingslistorna. Koderna är kandidater till fler personer; oberoende och ortsanknytning behöver verifieras. Den tidigare 403-gränsen för Lunds ljud har inte prövats igen.
- Isofs sökträffar visade varför insamlingsplats och ortssökning inte får användas som personetikett. Inget komplett nytt fyrortsurval godkändes. Licensmärkta kandidater finns endast i Bara-frågan i denna granskning.
- Prioritera ett begränsat åtkomst-/metadataärende hos SweDias förvaltare, med Isof som komplement. Två privata mejlutkast är färdiga; inget skickas utan Eriks instruktion. Full metod, räknade volymer och nästa beroenden finns i [utökningsrapporten](SOURCE_EXPANSION.md).

## 2026-11-03: Kort fortsättning på uttrycklig begäran

- Erik bad om en kort träningssession och självtest av aktuell träffsäkerhet. Fem extra epoker kördes på en separat modellkopia, från 30/180 till 35/210 epoker/batcher, med samma data och inställningar. Inget nytt ljud eller modellval ingick.
- Test: fortsatt 2/4 rätt (50 procent, macro-F1 0,33). Validering: 3/4 (75 procent). Träning: 8/8 (100 procent). Ingen observerad testförbättring. Det redan granskade testet användes diagnostiskt och får inte beskrivas som ett nytt oberoende sluttest.
- Originalcheckpoint och rapport bevarades byteidentiska; tre nya tester verifierar fortsättning, återupptagning och skydd mot ändrade förutsättningar. Hela sviten har 39 passerande tester. Se [körplan, självkontroller och resultat](SELF_TEST.md).

## 2026-11-03: Mer träning och bredare utforskande utvärdering

- Erik beställde mer träning och fler testgrupper. Fyra gruppseparerade foldar gav 16 poolade testgrupper från det redan godkända materialet. Inga nya personer eller extra segment räknades som nya individer. Varje testperson hölls undan från den aktuella modellens träning och skalning; modellerna tränades från grunden.
- Förbestämd jämförelse 35/60 epoker: 5/16 rätt (31,25 procent, macro-F1 0,236) vid båda punkterna, mot majoritetsreferens 25 procent. Originalsplitten låg kvar på 50 procent. Extra träning gav ingen observerad förbättring och ingen bästa modell valdes.
- Den första rapporteringen stoppades av olika numerisk precision i skalningskontrollen. Kontrollreferensen rättades till float64 och samma plan kördes om separat; alla fyra slutmodellers koefficienter och intercept var exakt identiska före/efter rättningen. 44 tester passerar och tidigare modeller/data är byteverifierat bevarade.
- Materialet är nu återanvänt för utforskande korsvalidering; framtida oberoende sluttest behöver nya personer. [Full rapport, kontroller och begränsningar](CROSS_VALIDATION.md).
