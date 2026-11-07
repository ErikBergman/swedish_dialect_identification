# Svenskt koordinatdataset

Det fristående uppslagsdatasetet `data/geography-v1/locations.csv` har två numeriska målvariabler, `latitude` och `longitude` i decimalgrader enligt WGS84 (EPSG:4326). Det innehåller geografi. Talar- och ljudmetadata hör till separata manifest.

| `kind` | Uppslagsnyckel `key` | Vad koordinaten avser |
|---|---|---|
| `place` | Ortnamn, normaliserat för uppslag | Namngiven bebyggelsepunkt. `name` bevarar stavningen och `municipality_code` hjälper vid tvetydiga namn. |
| `postcode` | Fem siffror | GeoNames uppskattade postnummerpunkt. `name` anger postort och `source_accuracy` är källans kvalitetskod där den finns. |
| `postal_prefix` | Tre siffror | En representativ punkt som beräknats från postnummer med samma prefix. |

Postnummer och kommunkoder ska läsas som text så att eventuella inledande nollor bevaras. Filen innehåller **28 450 ortspunkter, 18 887 postnummerrader och 668 prefixpunkter**. Samma namn kan ge flera rader. Uppslag lämnar tillbaka samtliga träffar vid tvetydighet.

Prefixpunkten är medelvärdet av unika källpunkter för entydiga postnummer med GeoNames kvalitetskod 4 eller högre. `supporting_postcodes` räknar postnummer och `distinct_points` räknar de olika koordinaterna. `source_spread_km` är avståndet till den mest avlägsna av källpunkterna. Fältet lämnas tomt om källan bara ger en unik punkt och beskriver spridningen i källans punkter. GeoNames hade totalt 685 prefix. De 17 prefix som saknade entydiga postnummerpunkter med tillräcklig kvalitetskod utelämnades ur prefixtabellen.

Exempelvis har Fole sin egen ortpunkt. Fole skolas `621 75` har däremot postorten Visby. GeoNames 70 stödposter för `621` pekar alla på samma koordinat i Visby. En sådan prefixpunkt har okänd geografisk spridning och bör särredovisas vid användning som träningsetikett. Klang-prefixen beskriver självrapporterad geografi med grov upplösning. [Fole skola](https://revet.gotland.se/forskola-skola-och-utbildning/grundskola/grundskolor-pa-gotland/fole-skola-f-6/kontakta-fole-skola) · [Klang-granskning](KLANG_EXPANSION.md)

En provmatchning av metadatan för alla 1 883 klipp i Klang `sv-raw` gav 1 544 prefixträffar. Av dessa hade 739 klipp prefix med flera olika källpunkter och 805 klipp prefix med bara en källpunkt. Ytterligare 330 klipp saknade ett användbart tresiffrigt värde och 9 klipp fördelade på två prefix saknade uppslag. Provmatchningen redovisar bara aggregerade antal.

## Bygg och slå upp

```bash
cd /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification
python3 scripts/build_geography.py build
python3 scripts/build_geography.py lookup --place Bara --municipality 1263
python3 scripts/build_geography.py lookup --postcode '621 75'
python3 scripts/build_geography.py lookup --prefix 621
```

`build` återanvänder lokala källfiler och hämtar filerna från GeoNames om de saknas. `build --download` hämtar en ny ögonblicksbild. Manifestet anger båda källarkivens och CSV-filens SHA-256. Behåll källarkiven under `data/geography-v1/sources/` om exakt samma ögonblicksbild ska byggas igen. Datasetet med källfiler tar cirka 5 MiB lokalt.

Källa för orter och postnummer är GeoNames, bearbetad under CC BY 4.0. [Ortnamnsfilens dokumentation](https://download.geonames.org/export/dump/readme.txt) · [Postnummerfilens dokumentation](https://download.geonames.org/export/zip/readme.txt)
