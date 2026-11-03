# Åtkomsttest: SweDia och Isof

Testdatum: 2026-11-03, Europe/Stockholm. Faktiska HTTP-anrop från projektets Pythonmiljö på MacBooken, utan inloggning, cookies eller åtkomsttoken. Testet gäller teknisk åtkomst till ett fåtal publika exempel. Ingen modellträning, full datasetimport, ljudpublicering eller Koofr-uppladdning genomfördes.

## Resultat

| Ingång | Metadata/webbsida | Ljudtest | Slutsats |
| --- | --- | --- | --- |
| SweDias publika webbplats, Göteborg | HTTP 200, ort- och talarval för Bara | HTTP 206, 4 096 byte ur en WAV-fil, giltig RIFF/WAVE-signatur | Ett publikt ljudprov kan läsas utan inloggning |
| SweDia i LU Humanities Lab Archive | HTTP 200, samlingshierarki och detaljerad sessionsmetadata | HTTP 403 på en uttryckligen länkad WAV-nedladdning i delmängden Public | Öppen metadata innebär inte öppen ljudåtkomst från denna ingång |
| Äldre SweDia-länk från Researchdata: `swedat.ling.su.se` | DNS-uppslagning misslyckades | Ej testat | Länken gick inte att nå; detta är inget bevis om hela korpusens åtkomst |
| Isof Dialektkartan | HTTP 200, en metadatapost via webbklientens API | HTTP 206, 4 096 byte MP3 | Metadata och ett ljudexempel kan läsas utan inloggning |
| Isof Folke | HTTP 200, en metadatapost via webbklientens API | HTTP 206, 4 096 byte MP3 | Metadata och ett ljudexempel kan läsas utan inloggning |

Sammanlagt konsumerades **12 288 byte ljud** från de tre lyckade proven. Ljudet hölls endast i RAM. Svaren angav `Content-Length: 4096` och `Content-Range: bytes 0-4095/...`; ingen fullständig ljudfil hämtades eller avkodades. Metadata, HTML, Javascript och små statusloggar sparades separat under Git-ignorerade `runs/access-probe/`.

## SweDia: konkret åtkomst och begränsningar

- [Researchdata:s katalogpost](https://researchdata.se/sv/catalogue/dataset/ext0020-1) anger begränsad åtkomst till forskningsdatabasen och användning för forskning och/eller undervisning. Den äldre datalänken gick inte att slå upp i DNS i detta test.
- [Umeå universitets projektbeskrivning](https://www.umu.se/forskning/projekt/swedia-2000---de-svenska-dialekternas-fonetik-och-fonologi-runt-ar-2000/) beskriver forskningsdatabasen och en separat publik databas. Vi hittade fungerande ortsval via [SweDias snabbmeny](https://swedia.ling.gu.se/snabbmeny.html).
- På [Bara-sidan](https://swedia.ling.gu.se/Gotaland/Skane/Bara/index.html) följdes en befintlig talarlänk och därefter den uttryckligt länkade WAV-filen. Dess storlek enligt Content-Range var 1 476 246 byte; endast de första 4 096 byten lästes.
- [Lunds samling](https://archive.humlab.lu.se/flat/islandora/object/lat:10050_00_0000_0000_0000_0FF8_E) gick att navigera till landskap, ort, delmängd och session. Testad metadata innehöll platsen Bara och separat deltagar-/sessionsstruktur. Den testade WAV-länken gav 403 även i delmängden Public. Inga alternativa adresser provades för att kringgå avslaget.
- **Inte verifierat:** åtkomst till hela forskningskorpusen, batchhämtning, tillräckligt många oberoende talare per ort eller att projektets ML-användning, privata molnlagring och eventuell modellpublicering omfattas av villkoren. Ett publikt lyssningsprov avgör inte dessa frågor.

## Isof: metadata, koordinater och licensfält

Officiella ingångar: [Dialektkartan](https://www.isof.se/dialekter/vara-dialektsamlingar/dialektkartan) och [Folke](https://www.isof.se/folkminnen/folke). Deras vanliga publika Javascript-klienter anger samma metadata-API. Följande läsande sökningar testades med `size=1`:

```text
https://ull.isof.se/folkeservice/api/es/documents/?type=inspelning&size=1&from=0
https://ull.isof.se/folkeservice/api/es/documents/?type=arkiv&categorytypes=tradark&publishstatus=published&has_media=true&add_aggregations=false&recordtype=one_accession_row&size=1&from=0
```

- Båda gav exakt en post, med medielänkar, personmetadata och ortskoordinater. Det ena söksvaret var cirka 606 kB eftersom det också innehöll transkriptioner; ett litet radantal garanterar alltså inte ett litet svar.
- De valda orterna var Holms socken respektive Södra Unnaryds socken. **Platsrelationen var `place_collected` i båda fallen**, vilket anger insamlingsplats i dessa poster. Det styrker inte automatiskt talarens uppväxtort. Koordinater finns således redan i materialet, men deras innebörd måste bevaras.
- Dialektkartans vanliga ljudbas och Folkes publika ljudbas följdes med respektive posts `media.source`. Inga URL:er gissades för privata filer. Båda valda MP3-filerna svarade med 206 och en MP3-ramheader. Full filstorlek enligt respektive Content-Range: 1 971 931 och 20 098 360 byte.
- Dialektkartans testade post hade tomt `copyrightlicense`. Folkes testade post angav **CC BY 2.5 SE** i detta fält. Det är ett fynd för just den posten, inte ett licensbesked för hela Folke eller Isofs samlingar.
- [CC BY 2.5 SE](https://creativecommons.org/licenses/by/2.5/se/) medger delning och bearbetning med erkännande. Kontrollera licensens omfattning för filen, attribution och eventuella övriga rättigheter före ett konkret träningsurval. [Isofs användningsinformation](https://www.isof.se/folkminnen/vanliga-fragor-om-folkminnen/fragor-och-svar-folkminnen/hur-far-arkivmaterialet-anvandas) beskriver att villkor kan variera.

## Reproducerbar metod

1. Öppna de officiella ingångarna och följ deras befintliga orts-, sessions- och medielänkar. För Isof användes de publika API-anrop som webbklienterna själva bygger; inget administrativt API eller autentiseringsflöde användes.
2. Läs metadata med en explicit svarsstorleksgräns (2 MiB i detta test) och högst en sökträff per Isof-ingång. Spara råmetadata privat eftersom svaren kan innehålla personuppgifter.
3. Skicka `Range: bytes=0-4095` och `Accept-Encoding: identity` till exakt den länkade ljudfilen. Läs högst 4 096 byte till RAM och stäng svaret. Logga status, Content-Type, Content-Length och Content-Range; spara inte ljudet.
4. Vid 401/403: logga utfallet och avsluta provet för filen. Vid DNS-fel: skilj länken från andra publika ingångar. Förändrade API:er, länkar och resultatordning kan ge andra exempel vid en senare körning.

Privata råloggar: `runs/access-probe/*-audio-probe.json` samt de två `*-one.json`-svaren. Dessa innehåller de exakta testadresserna och ska inte versionshanteras med person-/talaruppgifter eller kontrollsummor knutna till ljudproven.

## Vad testet motiverar härnäst

Tekniskt finns fungerande vägar till verkligt ljud från **båda källorna**, men ingen är ännu vald som träningskälla. För Isof är nästa konkreta fråga om ett litet urval med uttrycklig licens också har verifierbar talaranknytning till orten. För SweDia behöver vi klarlägga åtkomst och användningsvillkor för mer än de publika utdragen. Skicka inga förfrågningar och starta ingen batchimport utan ett nytt avgränsat uppdrag. NST förblir bortvalt.
