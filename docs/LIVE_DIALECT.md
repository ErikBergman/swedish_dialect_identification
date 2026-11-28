# Dialektlyssnaren

Dialektlyssnaren använder Klang-koordinatmodellen för att jämföra datorns uppspelningsljud med Bara, Burträsk, Fole och Orsa. Appen visar modellens uppskattade punkt och avståndet i kilometer till de fyra orterna. Den markerar den närmaste av dem.

```bash
bash /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/listen.sh
```

Avsluta en redan öppen Dialektlyssnare med **⌘Q** före första starten efter uppdateringen. Skriptet bygger appen i `~/Library/Application Support/Dialektlyssnaren/` vid behov. Appen kräver macOS 14.2 eller nyare, Apples kommandoradsverktyg för bygget, projektets `.venv`, den slutförda körningen i `runs/klang-coordinates-v1/` och det lokala [koordinatdatasetet](GEOGRAPHY.md).

1. Välj **Brusreducering** om du vill dämpa jämnt bakgrundsbrus före analysen. Tryck på **Start** och tillåt åtkomst till systemljud om macOS frågar. Behörigheten finns i Systeminställningar under **Integritet och säkerhet**. Öppna appen igen om macOS ber om det.
2. Spela upp tydligt svenskt tal från en källa som får användas i projektet. Använd en talare åt gången och pausa annan uppspelning.
3. Första bedömningen visas tidigast efter 30 sekunder. Appen använder de tre senaste tiousekundersblocken med tillräcklig ljudnivå och uppdaterar bedömningen när nästa användbara block kommer. Korta pauser hoppas över. Efter en längre paus samlas nytt underlag, medan senaste bedömning och tidpunkt ligger kvar.
4. Tryck på **Stopp** eller stäng fönstret för att avsluta lyssningen.

Appen läser uppspelningsljud via [Core Audio-tappar](https://developer.apple.com/documentation/coreaudio/capturing-system-audio-with-core-audio-taps). Ljudet bearbetas lokalt i arbetsminnet. Ljud och bedömningar sparas inte.

## Brusreducering

Filtret uppskattar brusets frekvensinnehåll från den tystaste femtedelen av ljudramarna i varje block. Det dämpar liknande frekvensinnehåll före ljudnivåkontrollen och MFCC-analysen. Reglaget är av från början och kan ändras mellan lyssningssessioner.

Båda lägena fick samma åtta fulla tiousekundersblock från reportagets ljudmix i mono vid 48 kHz. Medianavståndet till Burträsk ökade från 704 km till 783 km med filtret. Fole var närmast i alla sex bedömningar i båda lägena. [SVT:s reportage från Burträsk](https://www.svt.se/nyheter/lokalt/vasterbotten/tufft-for-grisbonder-i-norra-sverige-fredrik-i-burtrask-lagger-ner)

## Ortspunkter och tolkning

| Ort | Kommun | Latitud | Longitud | GeoNames-ID |
| --- | --- | ---: | ---: | ---: |
| Bara | Svedala (1263) | 55,58155 | 13,17862 | 2723489 |
| Burträsk | Skellefteå (2482) | 64,51667 | 20,65000 | 606363 |
| Fole | Gotland (0980) | 57,65282 | 18,54878 | 2714165 |
| Orsa | Orsa (2034) | 61,12034 | 14,61550 | 2686380 |

Referenserna är GeoNames bebyggelsepunkter i WGS84. Modellen tränades på självrapporterade postnummerprefix från Klang Dialects. Avstånden mäts från modellens uppskattade punkt till varje referenspunkt. Medianfelet mot prefixpunkterna i Klangs testdel var cirka 220 km. Längre stapel betyder längre avstånd. Närmaste ort kan fortfarande ligga långt bort. Ljudnivåkontrollen kan släppa igenom musik och annat ljud. [Klang Research Team, Klang Dialects](https://huggingface.co/datasets/KlangAI/klang-dialects) · [GeoNames](https://www.geonames.org/) · [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)

## Självtest

```bash
bash /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/listen.sh --self-test
```

Självtestet skickar syntetisk tystnad och en ton genom appens lokala modellprocess med brusreducering på. Det kontrollerar att första bedömningen väntar på tre användbara block, att modellen returnerar fyra avstånd och att en paus lämnar den senaste bedömningen och dess tidpunkt kvar. Behörighet och ljudinfångning provas genom att trycka **Start** i appen.
