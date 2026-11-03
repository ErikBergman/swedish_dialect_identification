# Genomförandeplan

## Mål och avgränsning

**Status 2026-11-03:** ett separat transport-POC är genomfört med syntetiskt ljud och tre verkliga NST-klipp via Koofr/rclone. Se [körning och mätningar](STREAMING_POC.md). Avbrott/omstart, SHA-256 och enkla PCM-signalmått är verifierade inom liten disk-/minnesbudget. MFCC, embeddingar, personoberoende split och modellträning återstår; etappernas fulla acceptanskriterier är alltså inte uppfyllda. Det aktuella POC-delmålet kräver ingen fungerande app.

**Aktuellt källbeslut 2026-11-03:** NST Swedish ASR väljs bort helt, inklusive grovträning, finjustering och utvärdering. Inga fler NST-importer eller metadatautredningar planeras. Transportprovets kod och mätningar behålls som historik.

**Nytt delmål 2026-11-03:** ett terminalkommando ska starta en liten privat SweDia-forskningspilot och återuppta efter avbrott med små förluster. [Pilotplanen](TRAINING_PILOT.md) låser fyra orter, 16 publika talprov och MFCC/SGD på CPU. Import och features sparas per fil, modellen efter högst åtta featurefönster. Koordinatkopplingen väntar; inga nya kart- eller geokodningssteg ingår. Detta tekniska delmål ersätter inte kraven på datakvalitet före ett större experiment.

Undersök om akustiska drag kan förutsäga mer detaljerad geografisk anknytning i svenskt tal hos tidigare ohörda personer. Källvalet ska kräva dokumenterad uppväxtort eller ett tydligt avgränsat lokalt område; en etikett som ”Norrland” räcker inte. Om underlaget bara har postnummeretiketter ska resultaten beskrivas som regional klassificering, inte verifierad dialektidentifiering.

Den första produktidén är ett lokalt verktyg för cirka 10–30 sekunder tal från en person. Datapiloten får använda kortare originalklipp; klipplängder ska redovisas och korta klipp får inte förlängas artificiellt för att motsvara produktmålet. Metadatan ska redan från början stödja mer detaljerad ortsanknytning. Hur väl närliggande dialekter kan särskiljas, blanddialekter och kartvisning behöver utvärderas i senare steg.

## Lagringskrav: strömmande data från Koofr via rclone

Beslut 2026-11-02: datorn är en MacBook Air M2 (2022) med mycket begränsat ledigt diskutrymme. Koofr ska vara projektets fjärrlager för tillåtet ljud och större härledda artefakter. Data ska läsas bitvis via rclone till en begränsad lokal arbetsbuffert; hela dataset får inte laddas ned eller synkroniseras till datorn. Längre körtid accepteras. Träning och featureextraktion körs lokalt; fjärrlagring tillför inte RAM eller beräkningskraft.

Flöde: **Koofr → begränsad lokal buffert → MFCC/frysta talrepresentationer → återanvändbara features → klassificerare**.

- Kontrollera ledigt diskutrymme, RAM och tillgänglig Koofr-kvot innan pilot. Sätt en konfigurerbar lagringsbudget och en reserv för macOS/växlingsminne. Budgetera också modellvikter, beroenden, temporära filer, loggar och bibliotekens egna cachekataloger.
- Konfigurera en särskild rclone-remote för Koofr med applösenord lokalt. Inga lösenord, autentiseringsfiler eller hemliga anslutningsuppgifter i Git eller experimentloggar. Uppdatering 2026-11-03: remoten `dialects_app_storage:` är verifierad med uppladdning, läsning och avbrott/omstart i ett litet [transport-POC](STREAMING_POC.md); se [överlämningen](HANDOFF.md).
- Använd explicit rclone-baserad överföring av små datapaket eller strömning till läsaren. En monterad fjärrdisk får inte antas ge en hård cachegräns; diskbudgeten måste upprätthållas och kontrolleras av pipelinen.
- Börja med paket om cirka 100–250 MB som ett justerbart pilotvärde. Tillåt högst ett aktivt paket och, endast om budgeten räcker, ett förhämtat paket. Räkna även in uppackad/avkodad storlek och RAM-buffertar. Gör utrymmeskontroll före varje överföring och pausa innan reserven underskrids.
- Planera även första importen utan en full lokal kopia. Stora originalarkiv ska om möjligt läsas sekventiellt från källan och delas till Koofr i små paket, med samma lokala budget. Kontrollera att källformat och tillstånd medger detta; välj ett mindre urval eller annan källa om formatet kräver större arbetsutrymme.
- Behåll fjärrlagrade original oförändrade. Ta bort endast projektets färdigbehandlade, återskapningsbara lokala buffertfiler när resultat har sparats och verifierats. Använd inte speglande synkronisering som kan radera fjärroriginal.
- Spara paketindex, källrevision, kontrollsummor, transformationsversion och bearbetningsstatus. Skriv resultat atomärt, återförsök nätverksfel med väntetid och återuppta från senast verifierade delsteg. Saknade eller misslyckade paket får inte hoppas över tyst.
- Skapa talargrupper och lås split innan strömmande träning. Blanda paket och exempel reproducerbart med begränsad minnesbuffert inom respektive split; blanda aldrig ihop träning, validering och test.
- Beräkna MFCC eller frysta embeddingar en gång per versionsatt konfiguration. Återanvänd dem mellan klassificerarförsök för att undvika upprepad ljudhämtning. Lagra även features på Koofr om de inte ryms lokalt. Vid behov av träning i omgångar väljs en klassificerare med stöd för inkrementell träning; vanlig logistisk regression får inte antas stödja detta direkt.
- Koofr-uppladdning omfattas av respektive källas lagrings- och användningsvillkor. SR-spåret väntar fortsatt på dokumenterat tillstånd.

**Acceptanskriterier för lagringspiloten:** en liten körning via Koofr/rclone håller den uppmätta disk- och minnesbudgeten, kan återupptas efter avbrott utan dubblerade resultat och ger samma urval och features som en lokal kontrollkörning. Logga maximalt lokalt utrymme och överförd datamängd. Kontrollera att inga dolda helhetsnedladdningar sker.

Tekniska referenser: [rclones Koofr-stöd](https://rclone.org/koofr/) och [Koofrs krav på applösenord för rclone](https://koofr.eu/help/koofr_with_webdav/why-does-my-rclone-connection-not-work/). Exakt överföringssätt och bibliotek verifieras i piloten.

## Etapp 1: granska underlaget före modellval

**Utökningsgranskning genomförd 2026-11-03:** [SweDia och Isof](SOURCE_EXPANSION.md). 17 ytterligare SweDia-talarkoder har hittats i Bara/Fole, men ljudåtkomst och villkor återstår. De granskade Isof-posterna gav inget färdigt fyrortsurval. Nästa beroende är förvaltarens besked och kompletterad person-/ortsmetadata; privata mejlutkast är färdiga och oskickade. Ny träning väntar på ett granskat urval.

**Avslutad teknisk pilot:** SweDias publika urval med fyra orter är färdigtränat efter 30 epoker och 180 batcher. [Resultatet](RESULTS_SWEDIA_PILOT.md) är två rätt av fyra testgrupper, mot en majoritetsreferens på en av fyra. Träning och återupptagning är verifierade, men underlaget är för litet för ett stabilt kvalitetsbesked. Inför större experiment behöver SweDia och Isof granskas vidare för individuell ortsanknytning, fler oberoende personer och användningsvillkor. Klang kräver kontroll av vad postnummeruppgiften avser; RixVox kräver källbelagd talarbakgrund.

**Delsteg klart 2026-11-03:** [tekniskt åtkomsttest](SOURCE_ACCESS_TEST.md) lyckades för ett publikt SweDia-ljudprov och ljud/metadata via Dialektkartan och Folke. Hela SweDias forskningskorpus är inte åtkomstverifierad. Isofs prov visade redan ortskoordinater, men de gällde insamlingsplats; nästa steg är att belägga talaranknytning och tillåten användning för ett konkret urval.

- Läs licens och attribution, välj exakt datasetrevision och dokumentera hämtningen.
- Inventera klipp, talar-ID:n, saknade regioner, klipplängder och antal talare per möjlig klass. Ljudhämtning ska vara ett uttryckligt körsteg med begränsat urval först.
- Lyssna på ett litet regionalt spritt urval: en talare, begripligt svenskt tal, musik, brus och eventuell förställning. Registrera urval och bedömningsgrund lokalt.
- Utred en dokumenterad och licensierad geografisk mappning. Spara originaluppgift, källreferens, geografisk upplösning och matchningsstatus. Postnummer, valkrets och inspelningsplats styrker inte automatiskt uppväxtort. Lämna tvetydiga uppgifter omappade; en representativ koordinat får inte göra en grov region till en skenbart exakt ort.
- Granska dubbletter och återkommande personer över talar-ID:n. Spara osäkra fall för manuell kontroll; röstlikhet är inte ett säkert identitetsbevis.

**Leverans:** datarapport med bortfall, kandidatklasser, stöd per klass och bedömning av läckagerisk. Föreslå geografiska klasser utifrån verifierade orter eller tydligt avgränsade lokala områden. Ett förenklat pilotförsök med färre klasser får inte ersätta kravet på detaljerad källmetadata. Ett preliminärt riktmärke är minst 30 oberoende talargrupper per klass, med minst 5 i vardera validering och test. Det räcker för en pilot, inte ett precist produktpåstående. Om underlaget är för tunt: minska antalet klasser med saklig geografisk motivering, komplettera data eller redovisa att försöket är utforskande.

**Klart när:** källan får användas, etikettens innebörd är tydlig och det finns en försvarbar uppdelning. Om bara ID-oberoende kan visas måste den begränsningen följa alla resultat.

## Etapp 2: skapa en liten reproducerbar Pythonpipeline

- Välj stödd Pythonversion efter bibliotekskontroll; skapa virtuell miljö, projektmetadata och låsta beroenden. Börja CPU-baserat och verifiera installationen lokalt.
- Implementera Koofr/rclone-flödet och lagringspiloten ovan. Utöka [datakontraktet](DATA_CONTRACT.md) med fjärrobjekt/paket, kontrollsumma och lokal buffertsökväg; permanent lokal ljudfil ska inte krävas. Behåll ett litet lokalt manifest och splitindex. Originalen på Koofr bevaras och härledningar ska kunna återskapas.
- Skapa deterministiska tränings-, validerings- och testuppdelningar på talargruppsnivå. Spara ett versionsbundet splitmanifest.
- Kontrollera samplingsfrekvens, kanaler, tomma filer, varaktighet och dubbletter. Bestäm filtrering före experimenten.
- Testa särskilt att talare, originalklipp, dubbletter och segment inte läcker mellan uppdelningar. Testa att saknade etiketter inte gissas fram.

**Klart när:** en dokumenterad körning kan återskapa manifest, split och kvalitetsrapport utan SR eller manuella filändringar. Lagringspilotens acceptanskriterier ska också vara uppfyllda. Ljud och privata manifest ligger utanför Git.

## Etapp 3: enkel referensmodell

Kör majoritetsklass och MFCC med logistisk regression enligt [experimentplanen](EXPERIMENTS.md). MFCC sammanfattar ljudets spektrala egenskaper; en enkel klassificerare gör det lättare att förstå vad datan räcker till. Återanvänd sparade MFCC-features och välj inkrementell klassificering om featuremängden inte ryms i minnet. Studera fel och klassobalans innan fler modeller läggs till.

**Klart när:** experimentet går att upprepa med samma datarevision och seed; resultat, förväxlingsmatris och begränsningar är dokumenterade. Ett svagt resultat är ett giltigt utfall och ska inte döljas genom ändrad testuppdelning.

## Etapp 4: jämför med förtränade talrepresentationer

Välj en specifik WavLM- eller Wav2Vec2-checkpoint först efter kontroll av modellkort, licens, språkstöd och lokal körbarhet. Extrahera frysta representationer paketvis via Koofr/rclone och spara dem för återanvändning. Träna samma typ av enkel klassificerare. Jämför på identiska klipp och uppdelningar. Finjustering av hela modellen görs först om denna jämförelse motiverar kostnaden.

**Klart när:** förbättring eller avsaknad av förbättring har redovisats tillsammans med beräkningstid, minnesbehov och felanalys.

## Etapp 5: pröva SR-spåret om tillståndet medger det

När villkoren är dokumenterade: bygg en separat, begränsad källadapter. Separera enskilda talare och undvik att använda hela inslag med blandade röster som en dialektobservation. Jämför regionalt märkt radio med referensdata och en kombination av källor. Håll ett separat test med starkare dialektetiketter och utan SR-talare när sådant material finns.

**Klart när:** experimenten har samma utvärderingsmål, jämförbar datamängd redovisas och möjliga förbättringar inte enbart förklaras av käll- eller röstigenkänning. Om tillstånd nekas fortsätter projektet med andra källor.

## Etapp 6: lokalt demo och publicering

Bygg ett enkelt Gradio-gränssnitt när den bästa modellen har utvärderats. Visa modellens klasser, begränsningar och ett osäkerhetsbesked för otillräckligt ljud. Visa inte modellpoäng som andelar av en persons dialekt. Bearbeta uppladdat ljud lokalt utan bestående lagring som standard.

Före offentlig publicering: välj kodlicens tillsammans med Erik, skriv modellkort och datasetbeskrivning, kontrollera attribution och vad som får distribueras. Kod, modellvikter och data har separata villkor. Hosting och push ingår inte i nuvarande uppdrag.

## Lokal utgångspunkt och arbetsordning

Kontroll 2026-11-02: maskinen är `arm64`, `python3` är 3.14.4 och `ffmpeg` finns på PATH. `uv` hittades inte på PATH. Inga ML-bibliotek har installerats och RAM/GPU-kapacitet har inte verifierats. Välj därför inte biblioteksversioner eller stora träningsjobb utifrån antagen kompatibilitet.

Gör en liten commit per färdigt delsteg, exempelvis datarapport, manifestimport, splitkontroller, referensmodell och experimentrapport. Använd Eriks befintliga Git-identitet och granska diffen före commit. Den här planen innebär inte att insamling eller träning redan har startats.
