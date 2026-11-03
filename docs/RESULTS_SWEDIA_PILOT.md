# Resultat: första SweDia-piloten

Kontrollerat 2026-11-03. Erik körde det ordinarie startkommandot till slut. Den lokala rapporten anger `status=complete` och matchar checkpointens bindning och installerade programversioner. Checkpointen har 30 avslutade epoker, 180 sparade batcher och nästa position 0. Inga nya träningsbatcher kördes vid denna resultatgranskning.

## Upplägg

Privat forskningspilot med fyra orter: Bara, Burträsk, Fole och Orsa. Totalt 16 publika SweDia-källtalargrupper, fyra per ort. Split: åtta till träning, fyra till validering och fyra till test. Samtliga fönster från en källtalargrupp ligger i samma split. MFCC med 26 sammanfattningsvärden, skalning på träningsdata och inkrementell logistisk klassificering. Se [låst experimentupplägg och begränsningar](TRAINING_PILOT.md).

- Träning: 47 featurefönster, åtta källtalargrupper.
- Validering: 22 featurefönster, fyra källtalargrupper.
- Test: 23 featurefönster, fyra källtalargrupper.
- Modell: SGD med log loss, alpha 0,001, konstant inlärningstakt 0,01, seed 42, batchstorlek 8 och 30 epoker. Detta ger sex batcher per epoch och totalt 180.
- Körningens Git-commit och starttid finns i den privata `journal.json`. NumPy 2.5.4, SciPy 1.18.1 och scikit-learn 1.9.1 användes; rapportens programfingeravtryck har verifierats mot aktuell kod.

## Resultat

Källtalargruppens prediktion är medelvärdet av modellens klasspoäng över dess fönster, följt av klassen med högst poäng. Varje källtalargrupp får därmed samma vikt.

| Mått | Validering | Test |
| --- | ---: | ---: |
| Rätt klassificerade källtalargrupper | 2 av 4 | 2 av 4 |
| Accuracy per källtalargrupp | 50 % | 50 % |
| Macro-F1 per källtalargrupp | 0,50 | 0,33 |
| Majoritetsreferens per källtalargrupp | 25 % | 25 % |
| Accuracy per featurefönster | 45,5 % | 52,2 % |

På testdelen klassificerades Bara och Orsa rätt. Burträsk klassificerades som Orsa och Fole som Bara. Varje rad nedan innehåller bara en testgrupp:

| Källans ort → modellens klass | Bara | Burträsk | Fole | Orsa |
| --- | ---: | ---: | ---: | ---: |
| Bara | 1 | 0 | 0 | 0 |
| Burträsk | 0 | 0 | 0 | 1 |
| Fole | 1 | 0 | 0 | 0 |
| Orsa | 0 | 0 | 0 | 1 |

## Tolkning och nästa experiment

Det tekniska delmålet är uppnått: ljudimport via Koofr, återanvändbara features, sparad modell och en komplett utvärderingsrapport fungerar tillsammans. Två kontrollbatcher kördes i separata processer före Eriks fullständiga körning; återupptagningen prövades även med processavbrott i testerna.

50 procent mot majoritetsreferensens 25 procent är ett observerat utfall på **fyra testgrupper**, inte belägg för en stabil förbättring eller produktnoggrannhet. Ett enda ytterligare rätt/fel svar ändrar accuracy med 25 procentenheter. De 23 fönstren är inte 23 oberoende testpersoner. Ingen bootstrap eller påstådd statistisk signifikans redovisas för detta lilla underlag.

Etiketterna är källans lokala dialektprov, inte individuellt verifierad uppväxtort. Intervjuarinpass är inte separerade, eventuell personöverlappning mellan käll-ID:n är inte kontrollerad och inspelningsmiljö kan påverka utfallet. Nästa modellförsök behöver fler oberoende personer och granskning av dessa faktorer. Eftersom sluttestet nu är granskat ska ytterligare modellval följa ett nytt förbestämt utvärderingsupplägg; optimera inte mot detta tests fyra svar och presentera sedan dem som ett nytt oberoende sluttest. Koordinatkopplingen väntar fortsatt.

Privat modell och full rapport ligger kvar under `runs/swedia-four-towns-v1/`. Detta dokument innehåller aggregerade resultat; ljud, individuella prediktioner, talar-ID:n och modellvikter versionshanteras inte.

## Senare kort självtest

Erik beställde därefter en kort träningssession. En separat kopia fortsattes från 30 till 35 epoker; testresultatet var oförändrat 2/4 (50 procent) och valideringen steg till 3/4 (75 procent). Originalet och denna ursprungliga rapport är bevarade. Se [förbestämd körplan, före/efter och kontroller](SELF_TEST.md). Samma redan granskade test användes diagnostiskt och resultatet är ingen ny oberoende utvärdering.
