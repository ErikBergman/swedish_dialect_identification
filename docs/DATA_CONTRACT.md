# Datakontrakt för datapiloten

Planerat internt manifest: UTF-8 JSONL, en rad per ljudklipp eller segment. Implementationen ska validera fälten och rapportera fel; detta dokument är ännu ingen körbar validator. Manifesten lagras lokalt under `data/` och ingår inte i Git.

| Fält | Betydelse |
| --- | --- |
| `sample_id` | Unikt internt ID, med källprefix. |
| `source` | Till exempel `klang`; inga SR-poster före dokumenterat tillstånd. |
| `source_revision` | Exakt datasetrevision eller versionsatt insamlingsomgång. |
| `source_sample_id` | Ursprungligt klipp-ID. |
| `source_speaker_id` | Källans talar-ID, aldrig antaget globalt unikt. |
| `speaker_group_id` | Projektets grupp för samma eller misstänkt samma person; oklara fall flaggas. |
| `recording_group_id` | Ursprunglig inspelning och alla dess segment/härledningar. |
| `audio_path` | Valfri relativ sökväg till aktiv lokal buffert; null vid läsning direkt från Koofr. Ingen permanent lokal ljudfil krävs. |
| `audio_remote` | Exakt objektväg i projektets isolerade rclone-mapp på Koofr. |
| `audio_bytes` | Förväntad filstorlek, kontrollerad före godkänt resultat. |
| `audio_sha256` | Filhash för exakt dubblettkontroll; ersätter inte ljudlikhetskontroll. |
| `duration_seconds` | Positiv, uppmätt klipplängd. |
| `sample_rate_hz` | Uppmätt samplingsfrekvens. |
| `region_raw` | Källans regionvärde eller null; hålls lokalt. |
| `label` | Versionsmappad regionklass eller null; aldrig automatiskt ”rikssvenska” vid bortfall. |
| `label_type` | `self_reported_geography`, `channel_proxy` eller `reviewed_dialect`. |
| `label_mapping_version` | Version för klassdefinition och mappning, eller null om omappad. |
| `quality_flags` | Lista med exempelvis `multiple_speakers`, `missing_region`, `identity_uncertain`. |
| `rights_reference` | Referens till datasetlicens eller dokumenterad tillståndsomfattning. |
| `split` | `train`, `validation`, `test` eller `excluded`. |
| `exclusion_reason` | Dokumenterat skäl när en post utesluts; annars null. |

## Invarianter

- Håll ihop kopplade talargrupper, inspelningar, dubbletter och segment innan split skapas. Om kopplingarna bildar större grupper ska hela gruppen hållas samman.
- Hämta inte träningsetiketten från filnamn eller kanal utan dokumenterad mappning och korrekt `label_type`.
- Exkludera omappade etiketter från övervakad klassificering och redovisa bortfallet per källa. Kasta inte ljudet tyst.
- Skapa segment efter gruppindelning. Lägg aldrig överlappande fönster från samma original i olika splitar.
- Spara datasetrevision, transformationsinställningar, mappningsversion och seed så att manifestet kan återskapas. Pseudonyma ID:n ska inte beskrivas som säkert anonymiserade.
- Publicerade rapporter ska i första hand innehålla aggregerade antal och poäng. En faktisk person får inte betraktas som ny bara för att källans ID byts.

## Geografisk detalj vid källval

**Nytt beslut för den större RixVox-körningen:** Erik accepterar födelseort som geografisk proxy. Den separata körningen sparar `place_id`, ortskoordinater och Wikidata-revision per person. Den använder målet `birthplace_coordinates_wgs84`, behåller personerna inom samma split och redovisar bortfall. Födelseorten behandlas som en egen etikett. [Körplan och återupptagning](RIXVOX_BIRTHPLACE.md)

Beslut 2026-11-03: NST är bortvalt helt. Träningskällor ska ha dokumenterad uppväxtort eller ett tydligt avgränsat lokalt område knutet till talaren. Spara uppgiftens innebörd, geografiska upplösning och källa. Ett platsnamn eller en koordinat för inspelningsplats, postnummerområde eller valkrets styrker inte i sig uppväxtort. Om en representativ områdespunkt används ska den märkas som sådan; den får inte öka etikettens påstådda precision.

Det [separata koordinatdatasetet](GEOGRAPHY.md) ger `latitude` och `longitude` i WGS84 per ort, postnummer eller postnummerprefix. Vid en framtida koppling till ljudmanifestet ska nyckeltyp, källrevision och matchningsstatus följa med koordinatparet. Saknade eller tvetydiga matchningar lämnas utan koordinatetiketter. Prefixpunkter behåller sin grövre upplösning och källans stödantal.

## Separat transportformat i historiskt POC

`scripts/stream_poc.py` använder tills vidare ett enklare privat JSON-manifest, inte det fullständiga JSONL-kontraktet ovan. Varje objekt har `id`, `remote`, `bytes`, `sha256` och `local_control`. NST-importen lägger till källans arkivmedlem, revisions-/licensreferenser och valda metadata. Samtliga transportprov är `excluded`; NST är bortvalt även från framtida modellförsök. Detta format får inte användas som ett färdigt träningsmanifest. Fältens namn ska mappas explicit vid en senare pipelineutbyggnad.

Resultatfilen binds till SHA-256 för hela manifestet och skrivs atomärt efter verifierad överföring. Avbrutna objekt körs om från början; redan färdiga objekt dubbleras inte. Manifest, kontrollsummor kopplade till enskilda talprov och signalresultat förvaras utanför Git. Se [POC-rapporten](STREAMING_POC.md).
