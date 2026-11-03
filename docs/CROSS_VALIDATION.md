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

Planen dokumenterades före körningen. Resultaten läggs till efter den förbestämda jämförelsen.
