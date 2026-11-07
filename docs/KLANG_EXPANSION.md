# Klang Dialects för fortsatt träning

Klang är valt för nästa datapilot. Inventeringen läste radmetadata från båda konfigurationerna i Hugging Faces Dataset Viewer. Källans huvudrevision och taggen `v1.0` pekade båda på `4117db6f1c53f5c1ca03309ce2a8060b96653708` vid kontrollen. Ljud och individrader sparades inte. [Revisionsmetadata](https://huggingface.co/api/datasets/KlangAI/klang-dialects/revision/v1.0)

| Urval | Klipp-ID:n | Talar-ID:n | Klipp med tresiffrigt prefix | Talar-ID:n med minst ett prefix |
|---|---:|---:|---:|---:|
| `sv-clean` | 1 804 | 656 | 1 492 | 539 |
| `sv-raw` | 1 883 | 658 | 1 553 | 541 |

`sv-raw` innehåller samtliga 1 804 klipp-ID:n från `sv-clean` och 79 ytterligare. För ett experiment med hela ljudunderlaget används `sv-raw` en gång. Ljudet ligger i två `clean`-filer och en `raw-only`-fil, tillsammans 224 167 644 byte i Parquet. Klangs CC BY 4.0-licens kräver attribution. Talar-ID:n kan överräkna personer som lämnat bidrag vid flera tillfällen. [Datasetkort](https://huggingface.co/datasets/KlangAI/klang-dialects)

## Geografisk täckning för fyrortsmodellen

Räkningen nedan gäller exakta matchningar mot prefix från offentliga postadresser på pilotorterna. Prefixen används som söknycklar. De täcker andra platser än pilotorten och exemplen utgör ingen fullständig kartläggning av närområdena. Klangs frivilliga, självrapporterade fält styrker ingen uppväxtort. [Bara bibliotek](https://bibliotek.svedala.se/-/bara-bibliotek) · [Fole skola](https://revet.gotland.se/forskola-skola-och-utbildning/grundskola/grundskolor-pa-gotland/fole-skola-f-6/kontakta-fole-skola) · [Orsa kommun](https://www.orsa.se/kommun-och-politik/kommunens-organisation/hur-fungerar-en-kommun/kontakta-kommunen.html) · [Burträsk bibliotek](https://skelleftea.se/invanare/startsida/uppleva-och-gora/kultur-och-bibliotek/bibliotek/vara-bibliotek-och-oppettider/burtrask-bibliotek)

| Referensort | Prefix | Klipp i `sv-raw` | Talar-ID:n |
|---|---|---:|---:|
| Bara | 233 | 3 | 1 |
| Fole | 621 | 11 | 4 |
| Orsa | 794 | 0 | 0 |
| Burträsk | 937 | 0 | 0 |

Prefixgruppen `62x` gav totalt 20 klipp och 7 talar-ID:n. De 79 extra klippen i `sv-raw` ändrade ingen av träffarna för de fyra exakta prefixen. En fortsatt kartläggning kan leta efter kandidater i grannorter. Träffarna är för svaga för att direkt märka hela Klang som Bara, Fole, Orsa eller Burträsk.

## Fortsätta från befintliga vikter

Dialektlyssnaren använder fyra tränade `SGDClassifier`-modeller med fyra klasser och 26 MFCC-features per modell. Fortsatt övervakad träning kan börja från kopior av de sparade klassificerarna och behålla respektive modells skalare. `partial_fit` uppdaterar vikterna när nya batcher har samma featureformat och etiketter ur samma fyra klasser. Ett nytt försök ska ha en egen körkatalog med checkpoints och samma återkommande SweDia-test för jämförelse. [scikit-learn om SGDClassifier](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.SGDClassifier.html) · [SweDia-testet](NEARBY_EVALUATION.md)

För att använda hela Klang utan fyrortsetiketter krävs en separat uppgift, exempelvis att anpassa en förtränad talencoder med oetiketterat ljud och därefter träna en dialektklassificerare på ortsmärkt material. Encoderns features innebär en ny klassificerare. Den befintliga fyrortsmodellen kan fungera som baslinje för fyrortsuppgiften.

## Strömmad koordinatträning

```bash
cd /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification
.venv/bin/python -u scripts/train_klang.py
```

Kommandot förutsätter projektets träningsmiljö med Apache Arrow från `requirements-klang.lock`, FFmpeg på PATH och ett byggt [koordinatdataset](GEOGRAPHY.md). På en ny Mac-miljö med Python 3.14 på arm64 kan extra paketet installeras med `.venv/bin/python -m pip install --only-binary=:all: --require-hashes --no-cache-dir -r requirements-klang.lock`.

Skriptet granskar alla 1 883 källrader och läser de tre versionslåsta Parquet-filerna direkt från Hugging Face i HTTP-intervall om högst 4 MiB. PyArrow läser en radgrupp åt gången. FFmpeg avkodar varje utvalt klipp i RAM och skriptet sparar en MFCC-vektor per klipp. Bara klipp med en matchad prefixpunkt och konsekvent talarmetadata används. Den geografiska etiketten är en uppskattad prefixpunkt. Dubblettkontroll sker på det avkodade ljudets kontrollsumma. Samma talar-ID hamnar i samma split. [Hugging Face om Parquet-strömning](https://github.com/huggingface/hub-docs/blob/main/docs/hub/datasets-streaming.md) · [Datasetkort och licens](https://huggingface.co/datasets/KlangAI/klang-dialects)

Första försöket tränar två linjära regressorer för latitud och longitud i 30 epoker. Testet håller ut cirka 20 procent av talar-ID:na och loggar avstånd till de uppskattade målkoordinaterna i kilometer. Baslinjen gissar alltid träningsmängdens medelkoordinat. Den befintliga fyrortsmodellens testresultat mäter en annan uppgift.

Kör samma kommando efter ett avbrott. Färdiga features återanvänds. En påbörjad Parquet-radgrupp om högst 100 klipp kan behöva läsas om och högst en träningsbatch om åtta klipp behöver göras om. Rich visar förlopp och beräknad tid separat för metadata, strömning med featureextraktion och modellträning. Featurestapeln börjar på antalet klipp som redan finns i cachen. `runs/klang-coordinates-v1/checkpoint.bin` innehåller modeller och skalning, och `report.json` innehåller aggregerade resultat. Lokalt lagras enbart metadata, features och modellresultat. Använd `--check-only` för att prova metadata och avkodning av ett klipp.
