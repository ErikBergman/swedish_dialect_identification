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
| `audio_path` | Relativ sökväg under lokal datarot; inga privata absoluta sökvägar. |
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
