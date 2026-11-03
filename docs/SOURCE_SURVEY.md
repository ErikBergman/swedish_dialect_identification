# Bred inventering: tal och geografisk anknytning

Grundinventering: 2026-11-02. Prioritering uppdaterad 2026-11-03 efter Eriks beslut att välja bort NST. Ett litet historiskt NST-transportprov är genomfört; övriga källor är fortfarande researchspår. En katalogträff är inte en verifierad import. Uppskattningar om användbarhet nedan är våra bedömningar.

Se [volymtabellen](SOURCE_VOLUMES.md) för samtliga förslag, uppskattade klipp och ljud-/träningsminuter.

Uppföljning 2026-11-03: ett litet [åtkomsttest av SweDia och Isof](SOURCE_ACCESS_TEST.md) har verifierat publik läsning av tre ljudprefix och två Isof-metadataposter. Full korpusåtkomst och träningsurval återstår att bedöma. En testad Folke-post har uttrycklig CC BY-licens, men ortskoordinaterna i båda Isof-posterna anger insamlingsplats.

## Viktigaste nya fynd och prioritet

1. **SweDia 2000 och Isof:** SweDias publika lokala dialektprov är valda för en liten privat forskningspilot enligt [pilotplanen](TRAINING_PILOT.md). Prioritera fortsatt granskning av ortsanknytning, personnycklar och villkor före större träning och modellpublicering. Isof är ett kompletterande spår.
2. **Klang:** möjlig liten komplettering, under förutsättning att postnummeruppgiftens innebörd och detaljnivå räcker för uppgiften. Den är inte verifierad uppväxtort.
3. **RixVox-v2:** stor volym med identifierade talare. Kräver källbelagd uppväxtort eller lokal bakgrund; valkrets får inte ersätta detta.
4. **Nordic Dialect Corpus, Talko och lokala arkiv:** möjliga ortsanknutna kompletteringar. Kontrollera tillstånd och överlappning med andra samlingar.
5. **SLS på Wikimedia Commons:** inventera uttryckligt licensierade ortsmärkta exempel, framför allt för finlandssvenska.

**NST Swedish ASR är bortvalt helt**, även för grovträning, finjustering och utvärdering. De tio breda uppväxtregionerna ger otillräcklig geografisk detalj. Transport-POC:et behålls som historik; inga fler NST-importer eller metadatautredningar planeras.

Vi kan inte utlova fullständig täckning. Svenska här omfattar också finlandssvenskt material; det ska inte automatiskt slås ihop till en enda klass. Älvdalska hanteras separat om det förekommer.

## Verifierade resurser

### NST Swedish ASR Database: bortvald, historisk inventering

[Nasjonalbibliotekets katalog, omorganiserad version](https://www.nb.no/sprakbanken/ressurskatalog/en/oai-nb-no-sbr-56/) anger CC0 och erbjuder separata metadataarkiv i JSON/CSV. En ljudkanal är cirka 30 GB; separat metadata användes för det historiska transportprovet. [Originaldokumentationen](https://www.nb.no/sbfil/dok/nst_taledat_se.pdf) beskriver tio svenska dialektområden, bland annat Västergötland, Göteborgsområdet, Östergötland, Dalarna och Norrland.

[Omorganiseringsdokumentationen](https://www.nb.no/sbfil/talegjenkjenning/16kHz_2020/se_2020/se-16khz_reorganized.pdf) beskriver manusläst tal, sessionsmetadata och när-/fjärrmikrofon för samma inspelning. Den omorganiserade versionen omfattar ursprungliga träningsdelen, inte originaltestet. Stationsnummer i filnamn och metadata kan skilja sig.

**Utfall av granskningen:** metadata innehåller tio breda uppväxtregioner, inklusive ”Norrland”, och motstridiga regionuppgifter för vissa talar-ID:n. Erik valde bort källan 2026-11-03 eftersom geografins detaljnivå inte räcker. Ingen fortsatt granskning eller träning med NST planeras. Se det historiska [transportprovet](STREAMING_POC.md).

### RixVox-v2 och Riksdagen

[KBLabs datasetkort](https://huggingface.co/datasets/KBLab/rixvox-v2) beskriver omkring 23 000 timmar, talar-ID, anförande-ID och `district`, som avser valkretsar representerade under personens karriär. Kortet anger ODC-BY och exempel på attribution för modeller. Hela leveransen är cirka 2,72 TB; använd ett begränsat urval.

**Möjlig länk:** ljud → talar-ID → källbelagd uppväxtort eller regional bakgrund. Valkrets är en separat, svag etikett och kan inte behandlas som uppväxtort, särskilt inte när fältet innehåller flera valkretsar. Föreslagen biografisk komplettering har inte genomförts. Ämnen, partier, ålder och tidsperiod kan förväxlas med dialekt. Många timmar från få personer ger inte många oberoende röster.

### Isof: Dialektkartan, Folke och Svenska från olika håll

[Isofs översikt](https://www.isof.se/dialekter/lyssna-pa-dialekter) länkar till ortsanknutna dialektklipp, fullängdsinspelningar i Folke och moderna talprov i Svenska från olika håll. Dessa är olika ingångar och ska inte antas vara oberoende dataset.

**Möjlig länk:** inspelning → arkivpost → informantens ort/biografi. Kontrollera om orten gäller talaren eller inspelningen. [Användningsinformationen](https://www.isof.se/folkminnen/vanliga-fragor-om-folkminnen/fragor-och-svar-folkminnen/hur-far-arkivmaterialet-anvandas) visar att villkor varierar; ingen generell öppen ML-licens har verifierats. Historiska inspelningar kan komplettera geografisk täckning men kräver separat analys av ålder, tidsperiod och ljudteknik.

### Nordic Dialect Corpus

[Universitetet i Oslos projektsida](https://tekstlab.uio.no/nota/scandiasyn/) beskriver transkriberat spontant tal med ljud/video, kartfunktion och svensk del. Resursen är avsedd för forskning och undervisning. Delar har ursprung i SweDia2000, så den ska inte utan kontroll bli ett ”oberoende” test mot SweDia. ML-användning och exportvillkor återstår att kontrollera.

### Talko och SLS/Finna

[Talkos handledning](https://tekstlab.uio.no/brukerveiledninger/talko/) beskriver sociolingvistiska intervjuer från de svenska områdena i Finland. [UiO:s åtkomstsida](https://www.hf.uio.no/humit/ressurser/talko/index.html) anger forskningsåtkomst via inloggning eller kontakt. Möjlig länk är informant → region/ort; batchhämtning och ML-villkor är inte verifierade.

Det finns också uttryckligt öppna enskilda klipp: [SLS-inspelning från Malax på Commons](https://commons.wikimedia.org/wiki/File:Finland_Swedish_Malax_Österbotten_dialect_young_woman_SLS_2098_2006_344.ogg) har ort, arkivreferens och CC BY 4.0. Detta belägger ett användbart exempel, inte att hela SLS-arkivet har samma licens. Kontrollera originalpost och licens per fil; håll intervjuare och informant isär. SLS/Finna, Commons och Talko kan återge samma original.

### Hembygdsarkiv och muntlig historia

[Kville Hembygdsarkiv](https://kvillehembygdsarkiv.se/intervjuer) publicerar lokala intervjuer och utskrifter. [Hölö Mörkö Hembygdsförening](https://holomorkohbf.se/hbf/?page_id=243) beskriver inspelningar med äldre Hölöbor och biografisk ortsinformation. [Stockholmskällan](https://stockholmskallan.stockholm.se/vad-ar-stockholmskallan/ljud/) har bland annat intervjuer med stockholmare.

**Möjlig länk:** klipp → intervjuad person → dokumenterad långvarig lokal anknytning. Intressant som underlag för en riktad förfrågan till arkivägaren; ingen generell ML-licens är verifierad för dessa samlingar. Intervjuare ska inte ärva den intervjuades ortsetikett.

### Kommun- och regionfullmäktige

[Trelleborg](https://www.trelleborg.se/kommun-politik/politikerhandbok/politiker-i-kommunfullmaktige/) och [Göteborg](https://goteborg.se/wps/portal/start/kommun-och-politik/kommunens-organisation/kommunfullmaktige/om-kommunfullmaktige) dokumenterar webb-tv och möjligheten att följa möten i efterhand.

**Föreslagen länk:** anförande → talarlista/protokoll → person → kommun, eventuellt kompletterad med källbelagd uppväxtort. Kommunetikett är svag och ska inte ersätta biografisk bakgrund. Talartidsmetadata, export och tillstånd måste undersökas per kommun. Fördelen att samma talare återkommer kan användas för gruppering; det ökar inte antalet oberoende talare.

### Lokalmedier och andra geografiskt förankrade sändningar

[SVT Play](https://www.svtplay.se/kategori/lokala-nyheter) har regionalt indelade nyheter. En intervjuad lokalbo med känd bakgrund kan vara mer användbar än redaktionens ankare, men det måste granskas. ML- och hämtningsvillkor är inte verifierade. SR kvarstår som separat tillståndsspår.

[Svenska kyrkans Ljusnans pastorat](https://www.svenskakyrkan.se/ljusnan/stream) har församlingsanknutna sändningar. Detta visar en annan sorts platsanknytning, men prästens arbetsort säger lite om uppväxtort. Tal ska skiljas från musik. Ingen ML-licens är verifierad.

### Mindre fonetiska referenser

[UCLA:s svenska fonetiska arkiv](https://archive.phonetics.ucla.edu/Language/SWE/swe.html) listar exempel från Stockholm, Helsingborg och Ångermanland. Litet referensmaterial, inte en stor träningskälla; återanvändningsvillkor återstår att kontrollera.

## Kreativa spår att undersöka vidare

Tabellen nedan är förslag på insamlingsstrategier, inte färdigverifierade dataset eller beviljade användningar.

| Situation | Hur tal kan kopplas till geografi | Svaghet eller nästa kontroll |
| --- | --- | --- |
| Lokala poddar och närradio | Gästpresentation, programbeskrivning och egen uppgift om uppväxt | Värd och gäst kan ha helt olika bakgrund; fråga producenten om material. |
| Idrottsintervjuer | Namngiven spelare + klubbporträtt om uppväxt/moderklubb | Nuvarande klubb är en dålig etikett; moderklubb är inte säkert uppväxtort. |
| Regionala museer och arbetslivsmuseer | Muntlig historia med katalogiserad person och ort | Skilj historisk berättelseplats från talarens bakgrund. |
| Lokala företag och hantverkare | Intervjuer med egen uppgift om långvarig lokal anknytning | Företagsadress är svag; reklam kan ha professionell speaker. |
| Bibliotek och författarsamtal | Namngiven talare + biografiskt källbelagd uppväxt | Bibliotekets plats säger inget om besökande författare. |
| Lokala föreningar och bygdemöten | Presentation av talare och dokumenterad hembygdsanknytning | Ingen automatisk etikett för samtliga i publiken. |
| Universitet, föreläsningar och alumnintervjuer | Identifierad föreläsare + uttrycklig bakgrundsuppgift | Universitetets ort är ofta missvisande. |
| Videobloggar och poddar om dialekt | Personen berättar själv var hen växt upp | Kontrollera om uttalet är spelat, överdrivet eller imiterat. |
| Ljudguider och turistfilmer | Ort och namngiven lokal berättare | Inspelningsplats och manusets ämne räcker inte; inhyrd speaker är vanlig risk. |
| Frivilliga insamlingar via lokala föreningar | Be deltagaren ange uppväxtorter och flyttar samt läsa gemensamma meningar och tala fritt | Kräver eget tydligt upplägg, men ger bättre metadata och möjlighet till balanserat urval. |
| Kommersiella talkorpusar | Begär regional metadata och uttryckliga villkor för modellpublicering | Kostnad och kontrakt kan göra dem olämpliga för öppet projekt. |
| Common Voice | Undersök självrapporterade accentfält i svensk release | Svensk regional täckning har inte verifierats; anta inte att språkfältet ger position. |

Som konkret stöd för biografispåret beskriver [VSK:s spelarporträtt](https://www.vskfotboll.nu/spelarportrattet-sean-sabetkar/) uppväxtort. Det verifierar att sådana metadata finns, inte att ett färdigt länkat och licensierat ljuddataset har hittats.

FLEURS och andra flerspråkiga dataset ska inte räknas som geografiskt etiketterat svenskt material enbart för att de har språk eller kön. Engelskt tal av svenskar, sång, syntetiskt tal och skådespelad dialekt hålls utanför huvuduppgiften.

## Etiketter och nästa steg

Spara separat: `recording_location`, `residence_region`, `birth_region`, `upbringing_regions`, `represented_region` och `reviewed_dialect`. Varje uppgift behöver källreferens, datum, geografisk upplösning och status (direkt uppgift eller proxy). Exakta privatadresser behövs inte. En person kan ha flera anknytningar och dialekten kan skifta över tid och situation.

1. Granska SweDia och Isof för dokumenterad ortsanknytning, personnycklar och tillåten användning. Prioritera geografisk detalj före ljudvolym.
2. Välj därefter en liten pilot från en godkänd källa med tillräckligt detaljerad geografi. Återanvänd Koofr/rclone-flödet; NST ska inte importeras igen.
3. Inventera ett litet öppet SLS-urval och ett begränsat RixVox-urval med dokumenterad biografisk region för att bedöma nyttan.
4. Förbered möjliga förfrågningar till Isof eller hembygdsarkiv. Skicka inget utan Eriks instruktion.
5. Behåll ett oberoende, mer noggrant annoterat test. Låt inte en viss källa eller inspelningsapparat vara ensam representant för en klass.
