# Genomförandeplan

## Mål och avgränsning

Undersök om akustiska drag kan förutsäga bred regional anknytning i svenskt tal hos tidigare ohörda personer. Om underlaget bara har postnummeretiketter ska resultaten beskrivas som regional klassificering, inte verifierad dialektidentifiering.

Den första produktidén är ett lokalt verktyg för cirka 10–30 sekunder tal från en person. Datapiloten får använda kortare originalklipp; klipplängder ska redovisas och korta klipp får inte förlängas artificiellt för att motsvara produktmålet. Närliggande dialekter, blanddialekter och kartvisning är senare forskningsfrågor.

## Etapp 1: granska underlaget före modellval

**Nästa konkreta arbetsuppgift (uppdaterad efter bredare research):** granska först NST:s separata metadata enligt [källinventeringen](SOURCE_SURVEY.md). Välj därefter NST och/eller Klang `sv-clean` för en reproducerbar metadata- och ljudpilot enligt [datakällorna](DATA_SOURCES.md).

- Läs licens och attribution, välj exakt datasetrevision och dokumentera hämtningen.
- Inventera klipp, talar-ID:n, saknade regioner, klipplängder och antal talare per möjlig klass. Ljudhämtning ska vara ett uttryckligt körsteg med begränsat urval först.
- Lyssna på ett litet regionalt spritt urval: en talare, begripligt svenskt tal, musik, brus och eventuell förställning. Registrera urval och bedömningsgrund lokalt.
- Utred en dokumenterad och licensierad geografisk mappning. Postnummerprefix får inte direkt likställas med lingvistiska dialektgränser. Lämna tvetydiga prefix omappade.
- Granska dubbletter och återkommande personer över talar-ID:n. Spara osäkra fall för manuell kontroll; röstlikhet är inte ett säkert identitetsbevis.

**Leverans:** datarapport med bortfall, kandidatklasser, stöd per klass och bedömning av läckagerisk. Föreslå initialt 3–6 breda regioner om datan stödjer det. Ett preliminärt riktmärke är minst 30 oberoende talargrupper per klass, med minst 5 i vardera validering och test. Det räcker för en pilot, inte ett precist produktpåstående. Om underlaget är för tunt: minska antalet klasser med saklig geografisk motivering, komplettera data eller redovisa att försöket är utforskande.

**Klart när:** källan får användas, etikettens innebörd är tydlig och det finns en försvarbar uppdelning. Om bara ID-oberoende kan visas måste den begränsningen följa alla resultat.

## Etapp 2: skapa en liten reproducerbar Pythonpipeline

- Välj stödd Pythonversion efter bibliotekskontroll; skapa virtuell miljö, projektmetadata och låsta beroenden. Börja CPU-baserat och verifiera installationen lokalt.
- Implementera import till ett lokalt manifest enligt [datakontraktet](DATA_CONTRACT.md). Behåll originalen; härledda ljudfiler ska kunna återskapas.
- Skapa deterministiska tränings-, validerings- och testuppdelningar på talargruppsnivå. Spara ett versionsbundet splitmanifest.
- Kontrollera samplingsfrekvens, kanaler, tomma filer, varaktighet och dubbletter. Bestäm filtrering före experimenten.
- Testa särskilt att talare, originalklipp, dubbletter och segment inte läcker mellan uppdelningar. Testa att saknade etiketter inte gissas fram.

**Klart när:** en dokumenterad körning kan återskapa manifest, split och kvalitetsrapport utan SR eller manuella filändringar. Ljud och privata manifest ligger utanför Git.

## Etapp 3: enkel referensmodell

Kör majoritetsklass och MFCC med logistisk regression enligt [experimentplanen](EXPERIMENTS.md). MFCC sammanfattar ljudets spektrala egenskaper; en enkel klassificerare gör det lättare att förstå vad datan räcker till. Studera fel och klassobalans innan fler modeller läggs till.

**Klart när:** experimentet går att upprepa med samma datarevision och seed; resultat, förväxlingsmatris och begränsningar är dokumenterade. Ett svagt resultat är ett giltigt utfall och ska inte döljas genom ändrad testuppdelning.

## Etapp 4: jämför med förtränade talrepresentationer

Välj en specifik WavLM- eller Wav2Vec2-checkpoint först efter kontroll av modellkort, licens, språkstöd och lokal körbarhet. Extrahera frysta representationer och träna samma typ av enkel klassificerare. Jämför på identiska klipp och uppdelningar. Finjustering av hela modellen görs först om denna jämförelse motiverar kostnaden.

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
