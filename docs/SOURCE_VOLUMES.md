# Volymöversikt över samtliga datakällor och insamlingsspår

Grundinventering 2026-11-02; NST:s status uppdaterad 2026-11-03. Tabellen kompletterar [källinventeringen](SOURCE_SURVEY.md). Antal och minuter avser källornas råmaterial, inte redan nedladdad eller godkänd projektdata. Ett litet NST-transportprov har genomförts, men NST är nu bortvalt helt. Övriga rader är källinventering, inte importerad träningsdata.

**Träningsminuter** betyder ljudets längd, inte datorns träningstid. Där en totalsiffra finns för en avgränsad korpus visar kolumnen ett **illustrativt 70-procentsscenario före bortfall**, med 15 procent vardera till validering och test. Det är ingen prognos över användbar mängd: rättigheter, regionetiketter, talaruppdelning, tystnad, flera röster och kvalitetsfilter kan minska mängden kraftigt. Gruppindelning ger inte exakt 70 procent av ljudtiden. För öppna flöden och oavgränsade arkiv anges okänt i stället för påhittade totaler.

Klipp kan här betyda kort segment, yttrande eller hel intervju. Enheterna anges när de är kända och ska inte jämföras som likvärdiga observationer. Antal talare behöver inventeras separat.

| Källa / förslag | Uppskattat antal klipp / inspelningar | Ljudminuter, brutto | Träningsminuter, 70 %-scenario | Begränsning / status |
| --- | ---: | ---: | ---: | --- |
| [NST ASR, omorganiserad träningsdel](https://www.nb.no/sbfil/dok/nst_taledat_se.pdf) | 309 347 metadataförtecknade klipp¹ | Okänt | Ej aktuellt | Bortvald helt: tio breda uppväxtregioner räcker inte; historiskt transportprov |
| [NST ASR, originalets testdel](https://www.nb.no/sbfil/dok/nst_taledat_se.pdf) | 78 960 yttranden¹ | Okänt | Ej aktuellt | Bortvald helt, även som testkälla; separat från omorganiserad leverans |
| [Klang sv-clean](https://huggingface.co/datasets/KlangAI/klang-dialects) | 1 804 | 309 | ≈216 | Före bortfall av saknad region och kvalitetsfilter; CC BY 4.0 |
| [Klang sv-raw (alternativ)](https://huggingface.co/datasets/KlangAI/klang-dialects) | 1 883 | 325,8 | ≈228 | Överlappar sv-clean; får inte adderas |
| [RixVox-v2 / riksdagstal](https://huggingface.co/datasets/KBLab/rixvox-v2) | 3 564 952 segment | ≈1 380 000 | ≈966 000 | Regionalt användbar del okänd; valkrets är proxy; ODC-BY |
| [SweDia 2000](https://researchdata.se/sv/catalogue/dataset/ext0020-1) | ≈1 300 talarinspelningar² | ≈39 000–52 000² | ≈27 300–36 400² | Grov beräkning; begränsad åtkomst |
| [Isofs samlade inspelningsarkiv](https://www.isof.se/dialekter/lyssna-pa-dialekter) | Okänt | ≈1 500 000 | Okänt | Hela arkivet, inte en avgränsad träningskorpus; delmängd användbar |
| [Isof Dialektkartan](https://www.isof.se/dialekter/lyssna-pa-dialekter) | Hundratals korta klipp | Okänt | Okänt | Delmängd av arkiv; villkor per material |
| [Isof Folke](https://www.isof.se/folkminnen/folke) | Okänt | Okänt | Okänt | Fullängdsinspelningar; överlappar andra arkivingångar |
| [Isof Svenska från olika håll](https://www.isof.se/dialekter/lyssna-pa-dialekter) | Okänt | Okänt | Okänt | Moderna regionala talprov; villkor ej klarlagda |
| [Isofs kunskapsbank med ljudprov](https://www.isof.se/dialekter/lyssna-pa-dialekter) | Okänt | Okänt | Okänt | Ljudprov och transkriptioner; kan överlappa Dialektkartan |
| [Nordic Dialect Corpus, svensk del](https://tekstlab.uio.no/nota/scandiasyn/) | Okänt | Okänt | Okänt | Svensk del måste avgränsas; överlapp med SweDia |
| [Talko, finlandssvenska](https://tekstlab.uio.no/brukerveiledninger/talko/) | Okänt | Okänt | Okänt | Forskningsåtkomst; export/ML behöver klargöras |
| [SLS/Finna och SLS-klipp på Commons](https://commons.wikimedia.org/wiki/File:Finland_Swedish_Malax_Österbotten_dialect_young_woman_SLS_2098_2006_344.ogg) | Minst 1 konkret öppet exempel | Minst 1,95 i exemplet | Okänt | Exempel från Malax; CC BY 4.0; samlingens total okänd |
| [Kville Hembygdsarkiv](https://kvillehembygdsarkiv.se/intervjuer) | Okänt | Okänt | Okänt | Lokala intervjuer; fråga om användning |
| [Hölö–Mörkö Hembygdsförening](https://holomorkohbf.se/hbf/?page_id=243) | Okänt | Okänt | Okänt | Intervjuer och biografisk lokal anknytning |
| [Stockholmskällan](https://stockholmskallan.stockholm.se/vad-ar-stockholmskallan/ljud/) | Okänt | Okänt | Okänt | Urval av tal måste skiljas från musik och övrigt ljud |
| Övriga hembygdsarkiv, museer och muntlig historia | Okänt | Okänt | Okänt | Insamlingsspår; överlappar exemplen ovan |
| [Kommun- och regionfullmäktige](https://www.trelleborg.se/kommun-politik/politikerhandbok/politiker-i-kommunfullmaktige/) | Okänt | Okänt | Okänt | Trelleborg/Göteborg är exempel; bestäm urval och tidsperiod |
| [SR / P4 lokalradio](https://www.sverigesradio.se/artikel/api-villkor) | Okänt | Okänt | Okänt; inväntar tillstånd | Ingen godkänd insamlingsvolym; fortlöpande källa |
| [SVT:s lokala nyheter](https://www.svtplay.se/kategori/lokala-nyheter) | Okänt | Okänt | Okänt | Regional indelning; ML/hämtning ej verifierade |
| Övriga lokalmedier, tidningsvideo och lokal-tv | Okänt | Okänt | Okänt | Insamlingsspår med producentberoende villkor |
| Lokala poddar och närradio | Okänt | Okänt | Okänt | Kräver programurval och kontroll av gästbakgrund |
| [Församlingssändningar](https://www.svenskakyrkan.se/ljusnan/stream) | Okänt | Okänt | Okänt | Känt sändningsställe; talarens ursprung ofta okänt |
| [Idrottsintervjuer + spelarbiografier](https://www.vskfotboll.nu/spelarportrattet-sean-sabetkar/) | Okänt | Okänt | Okänt | Länkningsidé; färdigt ljuddataset ej verifierat |
| Lokala företag och hantverkare | Okänt | Okänt | Okänt | Länkningsidé; skilj egen röst från reklamspeaker |
| Bibliotek och författarsamtal | Okänt | Okänt | Okänt | Länkningsidé med biografisk uppväxtort |
| Lokala föreningar och bygdemöten | Okänt | Okänt | Okänt | Länkningsidé; lokal anknytning måste styrkas |
| Universitet, föreläsningar och alumnintervjuer | Okänt | Okänt | Okänt | Länkningsidé; lärosätets ort är otillräcklig |
| Videobloggar och poddar om dialekt | Okänt | Okänt | Okänt | Länkningsidé; granska imitation och självrapport |
| Ljudguider och turistfilmer | Okänt | Okänt | Okänt | Länkningsidé; berättaren kan vara inhyrd |
| Egen frivillig insamling | 0 insamlade | 0 insamlade | 0 i nuläget | Skalbar framtida källa; ingen insamling har startats |
| Kommersiella talkorpusar | Okänt | Okänt | Okänt | Beställnings-/avtalsspår; regional leverans ej verifierad |
| [Common Voice, svenska v16.1](https://www.isca-archive.org/interspeech_2025/vesterbacka25_interspeech.pdf) | Okänt | ≈3 240³ | Okänt | Historisk mängduppgift; regionalt etiketterad del okänd |
| FLEURS, svenska | Okänt | Okänt | Okänt | Svensk regional metadata ej verifierad; inte prioriterat |
| [UCLA:s svenska fonetiska arkiv](https://archive.phonetics.ucla.edu/Language/SWE/swe.html) | 7 listade poster | Okänt | Okänt | Några har orts-/dialektuppgift; rättigheter behöver kontrolleras |

## Beräkningsunderlag och osäkerheter

- **NST¹:** vår genomgång av den omorganiserade CSV-leveransen gav 309 347 rader med unika kanal-1-filnamn. Det är metadataförtecknade klipp, inte en fullständig inventering av ljudarkivet. Originaldokumentationen anger 287 040 yttranden i träningsdelen och 78 960 i testdelen; skillnaden mot aktuell metadata är inte utredd. Två mikrofonkanaler får inte dubblera mängden tal. Källan är bortvald helt och ingen fortsatt volym-/metadatautredning planeras. Se det historiska [transportprovet](STREAMING_POC.md).
- **Klang:** 5,15 × 60 = 309 minuter och 5,43 × 60 = 325,8 minuter. Därefter × 0,70 och avrundning. `sv-clean` ingår i `sv-raw`; använd inte båda som oberoende data.
- **RixVox:** cirka 23 000 × 60 = 1 380 000 minuter; × 0,70 = 966 000. Detta inkluderar material utan användbar regional etikett. Datasetkortets radantal används för segmentantal, inte för antal personer.
- **SweDia²:** ett räkneexempel med cirka 1 300 talarinspelningar × typisk längd 30–40 minuter = cirka 39 000–52 000 minuter; × 0,70 = 27 300–36 400. Källan anger talare, inte exakt filantal; flera talare kan förekomma i samma intervju. Intervallet är varken uppmätt total eller statistiskt osäkerhetsintervall.
- **Isof:** 25 000 × 60 = 1 500 000 minuter i hela inspelningsarkivet. Detta är inte mängden tillgängligt, svenskt, dialektmärkt och tillåtet träningsljud. Arkivets undergrupper får inte adderas till denna totalsiffra.
- **SLS-exemplet:** 1 minut 57 sekunder = 1,95 minuter. Ett enda exempel kan inte ge en meningsfull talaroberoende tränings-/testuppdelning.
- **Common Voice³:** KBLabs artikel från 2025 anger 54 timmar för svenska v16.1, alltså 3 240 minuter. Det är en historisk release, inte en uppgift om aktuell svensk volym eller regionalt annoterad mängd.
- **Överlapp:** SweDia/Nordic Dialect Corpus och eventuellt arkivkopior behöver matchas; SLS/Finna/Talko/Commons kan återge samma original. SR och närradio, samt arkiv och museer, kan också överlappa. Ingen totalsumma är därför meningsfull ännu.

Alla övriga ”okänt” betyder att en försvarbar mängd inte har fastställts i vår granskning, inte att material saknas. Idéer utan länk är insamlingsförslag, inte verifierade dataset. Chalmersarbetet och KB-Whisper är forskning/modeller och räknas inte som separata ljudkällor; deras underliggande datakällor ska räknas där de hör hemma.
