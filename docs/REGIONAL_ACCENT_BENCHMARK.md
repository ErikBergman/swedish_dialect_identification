# Regional dialektklassificering

## Försöksplan

Använd publika forskningsprov från SweDia som huvudtest. Välj orter i sex geografiska kärnområden: Syd, Väst, Mellansverige, Dalarna, Gotland och Norr. Kategorierna är regionala proxyetiketter för repot. Ortens SweDia-etikett anger källans lokala dialektprov. [SweDias ortsmeny](https://swedia.ling.gu.se/snabbmeny.html) · [SweDias forskningsvillkor](https://researchdata.se/en/catalogue/dataset/ext0020-1) · [Isofs dialektområden](https://www.isof.se/dialekter/lar-dig-mer-om-svenska-dialekter/utforska-svenska-dialekter)

- Dela SweDia i tre delar före featureextraktion. Alla ljudprov från samma ort hamnar tillsammans. Varje modell testas på orter utanför sin träning.
- Använd samma första 20 sekunder per klipp i alla metoder. Jämför en klassificerare på MFCC, samma baslinje med tonhöjdsdrag och linjära klassificerare på frysta Whisper Tiny- och KB-Whisper Tiny-features. Jämför också de fasta MFCC- och KB-Whisper-varianterna med en mindre mängd svagt regionmärkta Klang-klipp tillagda vid träning.
- Använd Klangs befintliga talaruppdelning. Ta högst ett klipp per talar-ID, högst 30 tränings-ID:n per område och behåll alla test-ID:n som har entydig mappning. Räkna ut separat resultat på de undanhållna Klang-talarna. Klangs etikett är ett självrapporterat postnummerprefix och en geografisk proxy. [Klang](https://huggingface.co/datasets/KlangAI/klang-dialects)
- Kör också ett begränsat RixVox-tillskott med högst fyra talare per område, ett klipp per talare och entydig födelseortsproxy från SWERIK. Jämför MFCC och KB-Whisper med samma viktning och testdelar som i huvudförsöket. [RixVox-v2](https://huggingface.co/datasets/KBLab/rixvox-v2) · [SWERIK:s födelseortstabell](https://github.com/swerik-project/riksdagen-persons/blob/886131d8338105fac866866913bceb051b50fc4c/data/place_of_birth.csv)
- Rapportera träffsäkerhet, balanserad träffsäkerhet, macro-F1 och träffar per område. Majoritetsbaslinjen gissar alltid den största träningsklassen. Bearbeta ljudet i arbetsminnet och lägg cache samt privata kördata under `runs/`.

Encoderrevisionerna är versionslåsta i skriptet. [Whisper Tiny](https://huggingface.co/openai/whisper-tiny) · [KB-Whisper Tiny](https://huggingface.co/KBLab/kb-whisper-tiny)

## Resultat, 28 november 2026

SweDia-testet omfattar **212 prov från 53 orter**. Varje prov bedömdes av modellen vars träningsdel saknade den orten. Klang-testet omfattar **77 undanhållna talar-ID:n**, ett klipp per ID. Tillskottet med svaga Klang-etiketter använder **133 andra talar-ID:n**. Ett prefix användes när alla kända länskoder för dess femsiffriga postnummer föll inom samma valda område.

Balanserad träffsäkerhet är medelvärdet av träffsäkerheten per område. Slumpnivån är 16,7 %. Klassificeraren är logistisk regression med samma inställningar för alla ljudfeatures. I båda frysta encodrarna beräknas medelvärde och standardavvikelse över ljudramarna i det sista dolda lagret. Vid tillägg får de svaga exemplen tillsammans 25 % av SweDia-exemplens vikt inom varje klass. Klang-prediktionerna är medelvärdet av de tre modellernas sannolikheter.

| Metod | SweDia rätt | SweDia balanserad | SweDia macro-F1 | Klang rätt | Klang balanserad | Klang macro-F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Majoritet | 52/212 | 16,7 % | 6,6 % | 24/77 | 16,7 % | 7,9 % |
| MFCC | 60/212 | 24,5 % | 24,8 % | 12/77 | 8,3 % | 7,7 % |
| MFCC + tonhöjdsdrag | 57/212 | 22,2 % | 22,3 % | 13/77 | 9,0 % | 8,6 % |
| Whisper Tiny | 117/212 | 44,9 % | 43,5 % | 20/77 | 16,2 % | 14,4 % |
| KB-Whisper Tiny | 118/212 | 48,2 % | 49,6 % | 17/77 | 15,0 % | 9,8 % |
| MFCC + svagt märkt Klang | 61/212 | 25,9 % | 25,8 % | 16/77 | 12,5 % | 13,1 % |
| **KB-Whisper Tiny + svagt märkt Klang** | **130/212** | **55,1 %** | **56,1 %** | **31/77** | **28,7 %** | **27,9 %** |
| MFCC + svagt märkt RixVox | 58/212 | 24,3 % | 24,3 % | 13/77 | 10,2 % | 9,9 % |
| KB-Whisper Tiny + svagt märkt RixVox | 111/212 | 44,7 % | 46,0 % | 18/77 | 16,2 % | 8,9 % |

Den svenska encodern med Klang-tillskott gav högst resultat på båda proven. På SweDia gav Whisper och KB-Whisper utan tillskott en förbättring över MFCC på 20,4 respektive 23,7 procentenheter i balanserad träffsäkerhet. På Klang låg båda ensamma kring majoritetsreferensen. Tonhöjdsdragen gav ingen samstämmig förbättring.

Ett parat, explorativt bootstrapintervall för skillnaden med respektive utan Klang-tillskott till KB-Whisper var **+0,9 till +13,2 procentenheter på SweDia** och **+5,6 till +21,8 på Klang**. Intervallen bygger på 10 000 omdragningar inom varje klass, hela orter i SweDia och hela talar-ID:n i Klang, med de färdiga prediktionerna som underlag. De fångar variation i testurvalet givet dessa modeller. Dalarna och Gotland har bara ett prov vardera i Klang, och någon robust slutsats per område kan därför inte dras från det testet.

RixVox-provet omfattade **20 talare**, fyra vardera från fem områden. Gotland saknades i det avgränsade urvalet. Vi använde en entydig träff för det normaliserade födelseortsnamnet bland de valda regionerna och ett länkat, daterat anförandesegment per person. Tillskottet gav små blandade skillnader för MFCC och sänkte KB-Whispers resultat på SweDia med 3,5 procentenheter.

Som efterhandskontroll drog vi 30 uppsättningar Klang-prover med samma storlek och antal talare per område som RixVox-provet. Med KB-Whisper gav det **48,8 %** i median på SweDia (10:e–90:e percentilen 46,7–50,9 %) och **19,3 %** på Klang (16,2–23,9 %). Den här kontrollen jämför flera Klang-urval med ett enda RixVox-urval. Den skiljer varken inspelningsmiljö från etikettkvalitet eller visar effekten av ett större RixVox-urval.

### Träffar per område för KB-Whisper Tiny med Klang-tillskott

| Område | SweDia | Klang |
| --- | ---: | ---: |
| Syd | 30/36 | 13/24 |
| Väst | 25/40 | 6/18 |
| Mellansverige | 32/52 | 7/24 |
| Dalarna | 7/20 | 0/1 |
| Gotland | 3/12 | 0/1 |
| Norr | 33/52 | 5/9 |

Orterna och länskoderna i skriptet definierar provets geografi. SweDias intervjuer spelades in omkring år 2000, och vi har använt projektets etiketter utan individuell verifiering av uppväxt eller avskiljning av intervjuarröster. KBLab anger att dialektinspelningar från Isof användes vid dess ASR-arbete. Möjligt överlapp mellan encoderträning och SweDia-proven har inte fastställts. Klang-proven är uppläsningar med svaga geografiska etiketter. Metoder med Klang-tillskott tränades och testades på skilda talar-ID:n ur samma inspelningsprojekt. Modellvalet behöver ett nytt test på samtida spontantal från ytterligare en källa. [SweDia](https://researchdata.se/en/catalogue/dataset/ext0020-1) · [KBLabs träningsunderlag](https://www.isca-archive.org/interspeech_2025/vesterbacka25_interspeech.pdf) · [Klang](https://huggingface.co/datasets/KlangAI/klang-dialects)

## Reproduktion

Kör på CPU med Python 3.11 och FFmpeg från repots rot. Körmiljö för försöket:

```bash
python3.11 -m venv runs/regional-encoder-env
runs/regional-encoder-env/bin/python -m pip install \
  torch==2.7.1 transformers==4.52.4 numpy==2.4.6 scipy==1.15.3 \
  scikit-learn==1.6.1 rich==13.9.4 pyarrow==19.0.1
HF_HUB_DISABLE_XET=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  runs/regional-encoder-env/bin/python -B scripts/benchmark_regional_accents.py
HF_HUB_DISABLE_XET=1 OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 \
  runs/regional-encoder-env/bin/python -B scripts/benchmark_regional_rixvox.py
```

Klang-steget återanvänder metadata och dedupliceringsuppgifter från den slutförda körningen `runs/klang-coordinates-v1/`. Körningen ovan sparar aggregerade resultat och förväxlingsmatriser i `runs/regional-accents-v1/report.json`. `scripts/benchmark_regional_rixvox.py` återanvänder testfeatures från huvudkörningen och skriver sitt resultat under `runs/regional-accents-v1/rixvox-pilot/`. SWERIK-kopplingar och features ligger i Git-ignorerade körkataloger.
