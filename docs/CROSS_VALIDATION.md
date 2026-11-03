# Mer träning och fler testgrupper

Förbestämd körplan 2026-11-03 på Eriks begäran om mer träning och fler testgrupper. Den godkända datamängden innehåller fortfarande 16 källtalargrupper från fyra orter. Nytt arkivljud är inte åtkomst-/användningsklarlagt; inga nya personer kan påstås ha tillkommit.

## Upplägg före körning

- Fyrdelad korsvalidering på de befintliga personerna. Varje fold har åtta träningsgrupper, fyra valideringsgrupper och fyra testgrupper, med samtliga fyra orter i varje del.
- Varje person hålls helt utanför träningen och skalningen i den fold där personen testas. Alla 16 personer får exakt en testprediktion per jämförd epoch. Det finns alltså 16 poolade testgrupper, fördelade på fyra modeller; ingen enskild modell får ett test med 16 nya personer.
- Fold 0 återskapar originalets split. Fold 1 testar originalets valideringsgrupper; fold 2 och 3 testar originalets träningsgrupper som då tas ur just den foldens träning. Ursprungliga testgrupper får användas till träning i andra foldar; det tidigare sluttestets roll är därmed avslutad för detta experiment.
- Foldarnas modeller och skalning tränas från grunden. Befintliga modeller får inte användas som startvikter för roterade splitar eftersom de redan sett några av dessa nya testpersoner.
- Jämför exakt 35 och 60 epoker, med samma seed, MFCC, batchstorlek åtta, inlärningstakt och regularisering som tidigare. Varje modell tränas till 60 epoker med en snapshot vid 35, utan modellval från resultaten. Fold 0:s 35-epokssnapshot ska matcha den faktiska tidigare 35-epoksmodellens vikter, skalning och optimerarräknare exakt.
- Alla fyra foldar och båda epochpunkterna redovisas, inklusive försämringar. Huvudmått är accuracy och macro-F1 per källtalargrupp; fönster räknas inte som oberoende personer. Majoritetsreferens redovisas.
- Materialet och tidigare test är redan använda/granskade. Detta är utforskande korsvalidering, inte ett nytt oberoende sluttest eller ett jämförbart byte från fyra till sexton helt nya testpersoner. Träningsmängderna överlappar mellan foldar; statistisk säkerhet påstås inte.
- Separat körkatalog, lås, SHA-256-bindningar och atomiska batchcheckpoints med föregående generation bevarar små avbrottsförluster. Originalets 30- och 35-epoksartefakter ska förbli byteidentiska. Ingen ljudhämtning, uppladdning, installation eller koordinatkoppling.

```bash
/Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/.venv/bin/python /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/cross_validate.py
```

Privata artefakter under `runs/swedia-cross-validation-v2/`: plan och splitmanifest, fyra foldkataloger med checkpoints och individuella prediktioner samt aggregerad `report.json`. Samma kommando återupptar avbruten fold och återanvänder färdiga foldar.

Första körningen (`v1`, commit `0580a96`) tränade alla fyra modeller till 60 epoker men stoppades vid diagnostiken för den sista folden. Skalningskontrollen jämförde ett float64-medelvärde med ett avrundat float32-medel; differensen var cirka 0,0000194. Kontrollreferensen ändrades till float64, samma precision som skalningen använder, utan ändring av data, träning, seed eller tolerans. En ny katalog används för omkörningen med samma plan och programhash enligt återupptagningsreglerna. De tidigare checkpointarna bevaras för jämförelse. Ett regressionstest verifierar kontrollprecisionen och att featurevärdena lämnas oförändrade.

## Resultat

Slutfört 2026-11-03 med commit `6f4f4ae`, efter kontrollrättningen ovan. Fyra modeller tränades från grunden till 60 epoker. Varje modell hade åtta träningsgrupper, fyra valideringsgrupper och fyra testgrupper. Varje grupp fick exakt en testprediktion per epochpunkt från en modell som inte hade tränats eller skalats på gruppen.

| Poolat testmått, samma 16 grupper | 35 epoker | 60 epoker |
|---|---:|---:|
| Rätt källtalargrupper | 5/16 | 5/16 |
| Accuracy | 31,25 % | 31,25 % |
| Macro-F1 | 0,236 | 0,236 |
| Majoritetsreferens | 25 % | 25 % |

Ingen grupp gick från fel till rätt eller från rätt till fel mellan 35 och 60 epoker. Alla fyra slutmodellers koefficienter och optimerartillstånd ändrades efter epoch 35; utebliven förbättring beror alltså inte på att ingen ny träning kördes.

| Testdel | Grupper | 35 epoker | 60 epoker |
|---|---:|---:|---:|
| Fold 0, originalets test | 4 | 2/4, 50 % | 2/4, 50 % |
| Fold 1 | 4 | 0/4, 0 % | 0/4, 0 % |
| Fold 2 | 4 | 2/4, 50 % | 2/4, 50 % |
| Fold 3 | 4 | 1/4, 25 % | 1/4, 25 % |

På originalsplitten var träning 8/8 och validering 3/4 vid båda epochpunkterna. Det bredare måttet 31,25 procent kan inte jämföras som en försämring från tidigare 50 procent: utvärderingspersonerna och modellerna skiljer sig. Den tidigare fyrgruppssplitten ger fortfarande 50 procent; korsvalideringen visar att det utfallet varierar kraftigt med urvalet.

Förväxlingsmatris, poolade testprediktioner vid båda epochpunkterna:

| Källans ort → modellens klass | Bara | Burträsk | Fole | Orsa |
|---|---:|---:|---:|---:|
| Bara | 3 | 0 | 1 | 0 |
| Burträsk | 1 | 0 | 0 | 3 |
| Fole | 4 | 0 | 0 | 0 |
| Orsa | 0 | 1 | 1 | 2 |

**Bedömning:** mer träning gav ingen observerad förbättring med dessa features och inställningar. Modellen träffade bara en grupp mer än majoritetsreferensens fyra av sexton. Det är ett svagt utforskande resultat på ett mycket litet material; ingen stabil fördel eller statistisk säkerhet påstås. Testpersonen hålls undan i sin egen fold, men de fyra träningsmängderna överlappar och inga nya personer har tillkommit. Ortsetiketter, intervjuarröster och inspelningsmiljö har samma begränsningar som tidigare.

## Kontroller och resurser

44 tester passerar, inklusive varje grupp testad exakt en gång, splitseparation, avvisning av extra klipp från samma grupp, poolning utan dubbelräkning, återupptagning precis vid baselinesnapshot och rätt numerisk kontrollprecision. Fold 0:s snapshot vid 35 återgav den tidigare 35-epoksmodellens koefficienter, intercept, skalningsmedel och optimerarräknare exakt. Tidigare 30-/35-epoksartefakter, features och metadata var SHA-256-identiska efter körningen.

En separat kontroll jämförde alla fyra slutmodeller före och efter rättningen av kontrollprecisionen: koefficienter och intercept var exakt identiska. Det bekräftar att rättningen endast påverkade diagnostiken. Kontrollresultat finns privat i `post-check.json`; de misslyckade körningarnas artefakter bevaras utan att användas för modellval.

Den lyckade körningen tog cirka 2,56 sekunder exklusive biblioteksstart, med högsta RSS cirka 139 MiB. Cirka 8,1 GiB disk var ledigt före körningen och skrivkontrollen reserverade 6 GiB. Inga paket installerades eller ljudbyte hämtades/laddades upp. Samtliga modellbatcher sparades atomärt. Ingen modell har automatiskt ersatt den tidigare pilotmodellen. Nästa kvalitetsförsök bör använda fler oberoende personer och ett nytt förbestämt upplägg; undvik fortsatt modellval mot dessa redan använda grupper.
