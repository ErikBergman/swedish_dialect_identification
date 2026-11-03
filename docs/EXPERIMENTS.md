# Experiment och utvärdering

## Frågor

1. Innehåller tillgängligt ljud en regional signal som generaliserar till nya talare?
2. Ger frysta förtränade talrepresentationer en förbättring jämfört med enkla akustiska drag?
3. Kan svagt etiketterat radio förbättra resultat på ett oberoende referensmaterial? Den frågan väntar på tillstånd och lämpligt testmaterial.

Geografiska proxyetiketter kan bara direkt utvärdera förutsägelse av dessa etiketter. Goda resultat mot postnummer eller radiokanaler bevisar inte dialektidentifiering.

## Källkrav efter beslut 2026-11-03

NST Swedish ASR är bortvalt helt och ingår inte i grovträning, finjustering eller utvärdering. Förslaget att grovträna på NST och sedan finjustera på andra källor är därmed avfört. Det tidigare NST-transportprovet är enbart historik.

Välj en källa med dokumenterad uppväxtort eller tydligt avgränsat lokalt område kopplat till talaren. Granska i första hand SweDia och Isof enligt [källinventeringen](SOURCE_SURVEY.md); åtkomst och användning är ännu inte klarlagda för ett konkret urval. Bevara geografisk upplösning och originaluppgifter även om ett första experiment har färre klasser. Enbart stora regionetiketter uppfyller inte projektets datakrav.

## Första experimentserien

**Avgränsad teknisk pilot 2026-11-03:** [SweDia-piloten](TRAINING_PILOT.md) har fyra ortsklasser och totalt 16 publika källpersoner, fördelade 8/4/4 på träning/validering/test. MFCC med inkrementell logistisk klassificering (`SGDClassifier`, log loss) används för att kunna spara efter varje batch. Denna lilla körning prövar träning och återupptagning, med tydlig begränsning till källans ortsetiketter och utan koordinatkoppling. Planens riktmärke för en stabil modell är inte uppfyllt. Ett större experiment kräver mer datagranskning och får inte motiveras med denna pilots testresultat ensamma.

| ID | Data | Representation och modell | Syfte |
| --- | --- | --- | --- |
| E00 | Godkänd pilotkälla med dokumenterad ortsanknytning | Majoritetsklass | Visa den enklaste jämförelsen. |
| E01 | Samma klipp och split som E00 | MFCC, medelvärde och spridning per klipp; skalning och logistisk regression | Första akustiska modellen. |
| E02 | Samma klipp och split som E01 | Fryst WavLM eller Wav2Vec2; enkel pooling och logistisk regression | Mäta nyttan av förtränade representationer. |
| E03 | Tillåten SR-data, om tillgänglig | Samma representation som vald referensmodell | Undersöka kanalproxy och överföring till separat referenstest. |
| E04 | Referensdata plus tillåten SR-data | Först gemensam klassificerarträning, senare eventuell anpassning | Undersöka effekten av extra svagt etiketterad data. |

E03/E04 kräver ett gemensamt, dokumenterat klassystem och ett separat referenstest som inte används för modellval. En datamängd med verifierade dialektetiketter får inte antas finnas. Om den saknas skjuts påståenden om dialektförbättring upp. Vid jämförelse av datakällor ska även datamängd och talartäckning beaktas; använd ett storleksmatchat försök när det är möjligt.

## Uppdelning och modellval

- Lås klassdefinitionerna efter datagranskning och före modellsökning.
- Sikta på cirka 70/15/15 procent träning/validering/test, grupperat efter person och sammanhörande inspelningar. Justera för att få klassrepresentation; redovisa faktiska antal och avvikelser. Procenttal är inte viktigare än läckagekontroll.
- Alla poster från samma person ska hållas samman även över källor när kopplingen är känd. Okänd identitetsöverlappning redovisas som en begränsning.
- Anpassa skalning, imputering, klassvikter och andra lärda transformationer enbart på träningsdata. Förtränade modeller hålls frysta i E02.
- Använd endast träning och validering för hyperparametrar, kalibrering och eventuell avståendetröskel. Vid mycket små klasser: använd gruppindelad korsvalidering inom utvecklingsmaterialet och håll sluttestet låst.
- Håll sökningen liten: välj i förväg några regulariseringsvärden för logistisk regression, exempelvis `C` i 0,1, 1 och 10 samt med/utan balanserade klassvikter. Spara alla prövade konfigurationer.
- Granska sluttestet först när modellvalet är klart. Använd det inte för nya justeringar. Ytterligare utveckling efteråt kräver ett tydligt redovisat nytt utvärderingsupplägg.

## Mått och felanalys

Huvudmått är macro-F1, som väger klasser lika. Rapportera också balanced accuracy, vanlig accuracy, precision/recall per klass, förväxlingsmatris samt antal klipp och talargrupper per klass. Visa både klippresultat och resultat med lika vikt per talargrupp så att personer med många klipp inte dominerar.

Beskriv osäkerhet genom bootstrap på talargrupper där underlaget räcker. Fler klipp från samma person ger inte fler oberoende testpersoner. Undvik ett godtyckligt krav som ”80 procent” före datagranskningen; jämför med E00 och redovisa hur stabil skillnaden är.

Kontrollera särskilt:

- Läckage mellan talare, originalklipp och datasetvarianter, inklusive möjliga personer med flera ID:n.
- Korta klipp, brus, mikrofoner och inspelningsmiljö; modellen kan lära sig sådana skillnader.
- Återkommande upplästa meningar och ortnamn. Gör om möjligt ett separat försök med nya talare och andra promptar för att pröva innehållsberoende.
- Klassobalans, saknade regioner och att postnummer inte anger talarens dialekt eller uppväxtort.
- Överföring mellan källor. Om källa och klass sammanfaller kan en kanaligenkännare ge missvisande goda resultat.

Modellpoäng är inte andelar av en persons dialekt. En enkel classifier har ingen bevisad förmåga att känna igen okända dialekter. Avstående och kalibrering måste utvärderas på separat utvecklingsmaterial innan de presenteras som tillförlitliga funktioner.

## Experimentjournal

Varje körning ska lokalt spara:

- Experiment-ID, datum, Git-commit, seed och exakt körkommando.
- Datasetrevision, manifest-/splitfingeravtryck, klassmappning och bortfall.
- Beroendeversioner, modell/checkpointrevision, konfiguration och använda beräkningsresurser.
- Mått, antal per klass, förväxlingsmatris, körtid och felanalys.

Små aggregerade rapporter kan versionshanteras under `docs/`. Ljud, individuella prediktioner, checkpoints och stora körloggar hålls lokalt under ignorerade kataloger. Den första lilla SweDia-piloten är slutförd; se [aggregerade resultat och begränsningar](RESULTS_SWEDIA_PILOT.md). Sluttestet är nu granskat och får inte användas för fortsatt modellval och sedan beskrivas som oberoende.

På Eriks begäran genomfördes därefter [fyrdelad korsvalidering](CROSS_VALIDATION.md) med fast jämförelse 35/60 epoker. Alla 16 befintliga grupper testades en gång vardera, utan träning eller skalning på testpersonen i den aktuella folden. Utfallet var 5/16 (31,25 procent) vid båda punkterna. Inget modellval gjordes och inga nya personer tillkom. Det tidigare sluttestets personer ingår nu i träning i andra foldar; framtida oberoende sluttest kräver nya personer och ny förbestämd utvärdering.
