# Fler talare: granskning av SweDia och Isof

Kontrollerat 2026-11-03 efter den avslutade fyrortspiloten. Målet var fler oberoende personer per ort inför nästa modellförsök. Endast publik metadata har lästs; inget nytt ljud har hämtats, laddats upp eller använts för träning. Koordinatkopplingen väntar.

## SweDia: 17 ytterligare talarkoder hittade

Lunds arkiv granskades via samlingshierarkin för de fyra pilotorterna. Bara och Fole hade läsbara `Public`- och `Spontaneous`-samlingar. Alla listade sessioner följdes, inklusive listornas paginering. Endast aktörer med rollen `Consultant` räknades; upprepade koder inom samlingen räknades en gång.

| Ort | Publika talarkoder | Spontantalets talarkoder | Ytterligare koder utanför Public |
|---|---:|---:|---:|
| Bara | 4 | 13 | 9 |
| Fole | 4 | 12 | 8 |
| Orsa | Ej hittad i granskad samlingslista | Ej räknat | Ej räknat |
| Burträsk | Ej hittad i granskad samlingslista | Ej räknat | Ej räknat |

För Bara och Fole återfanns alla fyra publika koder i spontantalet; ingen granskad session saknade konsultkod. De extra 17 koderna är kandidater till fler personer, inte en färdig garanti om 17 oberoende individer. Kodernas koppling till pilotens personer och eventuell återanvändning över inspelningar måste kontrolleras före split.

Orsa saknades i den granskade Dalarna-listan och Burträsk i Västerbotten-listan. Det betyder inte att material saknas i hela SweDia eller hos andra förvaltare. Fullkorpusens volym för dessa orter har inte verifierats här.

Det tidigare ljudåtkomsttestet i Lund gav 403. Inga skyddade ljudlänkar har prövats igen. [Lunds åtkomstinformation](https://www.humlab.lu.se/equipment-expertise/archive-server/user-information/) skiljer uttryckligen publik metadata från dataåtkomst: deponenten bestämmer villkoren, och ett konto ger inte automatiskt tillgång till alla samlingar. Nästa konkreta steg är därför en förfrågan om detta begränsade urval, rätt förvaltare för de två övriga orterna och användningsvillkor för projektet.

## Isof: katalogträffar är inte träningspersoner

Folkes publika API granskades med ortssökningarna Bara, Fole, Orsa och Burträsk. Alla rapporterade träffar lästes inom gränsen 150 poster per ort. Sökningen använde `type=arkiv`, `categorytypes=tradark`, `publishstatus=published`, `has_media=true` och `recordtype=one_accession_row`, tio poster per sida. `has_media` omfattar även annat än ljud; ljud räknades separat från postens mediefält.

| Ortsfråga | Katalogposter | Informant-ID:n | Poster med ljudkälla | Ljudposter med granskad CC-licens | ID:n med exakt en informant i sådan ljudpost |
|---|---:|---:|---:|---:|---:|
| Bara | 118 | 19 | 8 | 5 | 4 |
| Fole | 0 | 0 | 0 | 0 | 0 |
| Orsa | 40 | 7 | 4 | 0 | 0 |
| Burträsk | 40 | 56 | 14 | 0 | 0 |

Informant-ID:n räknas över samtliga träffposter och kan därför avse personer utan ljud. Antalen är per ortsfråga och ska inte summeras till ett antal unika människor. En post kan ha flera ljudkällor och flera informanter; olika källadresser är inte verifierat olika inspelningar. Noll träffar för Fole gäller denna fråga i denna tjänst, inte hela Isofs samlingar.

Licensgranskningen accepterade endast uttryckliga postfält för CC BY 2.5 SE, CC BY 4.0 eller CC0. De fem funna ljudposterna i Bara-frågan är ett första urval för fortsatt kontroll. Postlicens, rättigheter till respektive ljud, attribution, blandade röster och personidentitet behöver fortfarande granskas. Tomt licensfält betyder att användningen inte är klarlagd.

Detaljprofiler hämtades för samtliga informant-ID:n. Ingen av de fyra licensmärkta kandidaterna hade ifyllt `birthplace` eller `places`. Två hade biografitext. Manuell läsning visade att en av dem hade livslång anknytning till Tottarp, vilket inte styrker etiketten Bara; den andra texten gav ingen användbar uppväxtanknytning. Fritext måste alltså granskas även när geografifälten är tomma. Inga individer har godkänts för det nya fyrortsurvalet.

[Isofs Göteborgsavdelning](https://www.isof.se/om-oss/om-myndigheten/organisation/avdelningar/avdelningen-for-arkiv-och-forskning-i-goteborg) förvaltar även samlingarna i Lund. Ett förberett utkast efterfrågar ett litet urval med styrkt talaranknytning och tydliga ljudvillkor, samt hänvisning till rätt förvaltare för övriga orter.

## Körning, resurser och avbrott

```bash
python3 /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/audit_source_expansion.py
```

Skriptet använder endast standardbiblioteket och projektets befintliga atomiska skrivning/processlås. Tillåtna adresser är begränsade till Lunds metadatasidor och Isofs dokument-/person-API; ljud-/datastream-adresser och otillåtna omdirigeringar avvisas. Högst 200 nya HTTP-försök per start, 4 MiB per svar och 32 MiB indexerade svar totalt. Temporära nätfel återförsöks högst tre gånger; 403 återförsöks inte. Index och svar sparas efter varje färdig sida med SHA-256. Samma kommando återanvänder verifierad cache efter avbrott. Högst det pågående svaret behöver hämtas om; en samlingslista som inte kan tolkas markeras ofullständig.

Den genomförda granskningen sparade 151 svar, totalt 6 325 511 byte. En omkörning använde cachen utan nya HTTP-anrop och gav samma antal. Cirka 8,2 GiB disk var ledigt; befintlig skrivkontroll med 6 GiB reserv används. Ingen ny installation eller Koofr-överföring behövdes. Åtta nya tester täcker bland annat omstart utan nät, bytegräns, 403, omdirigering till ljud, paginering och kodavdubblering. Hela testsamlingen har 36 tester.

Privata artefakter i ignorerade `runs/source-expansion-v1/`:

- `cache/`: råmetadata, kontrollsummor och observationstid per sida.
- `swedia-private.json`, `isof-private.json`: talarkoder och granskningsspår.
- `manual-review-private.json`: biografigranskning med referenser till sparade profilsvar.
- `summary.json`: aggregerade antal, programhash och cachebudget.
- `requests/swedia-access.txt`, `requests/isof-data-and-rights.txt`: färdiga mejlutkast. Inget har skickats.

## Beslut inför nästa experiment

Prioritera SweDias extra talare i Bara och Fole och klarlägg åtkomst till de två övriga orterna. Isof är ett kompletterande spår där arkivets hjälp behövs för ett sammanhållet urval. Ett större antal klipp från samma personer löser inte bristen på oberoende talare.

Nästa träningskörning kräver ett nytt granskat manifest med personnycklar, källbelagd ortsanknytning, rättigheter och kontroll av intervjuarröster. Fastställ därefter ett nytt utvärderingsupplägg före modellval och använd en separat körkatalog. Pilotens redan granskade sluttest ska inte återanvändas som ett nytt oberoende sluttest. Befintlig modell, kodbindning, features och Koofr-objekt har bevarats.
