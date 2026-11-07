# Kommando för längre träning

Använd det kombinerade kommandot för att köra det fasta ortstestet och logga resultatet efter varje ny session. [Träning med efterföljande test](NEARBY_EVALUATION.md)

Förberett på Eriks begäran 2026-11-03. Samma godkända 16 SweDia-källtalargrupper och samma fyrdelade split som i [korsvalideringen](CROSS_VALIDATION.md) återanvänds. Fyra modeller tränas från grunden till det valda antalet epoker; detta är en separat körning och tidigare modeller bevaras.

```bash
/Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/.venv/bin/python -u /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/train_long.py --epochs 300
```

Varje fold börjar från noll första gången; samma kommando fortsätter en avbruten körning från senast sparade batch. Högst åtta featurefönster behöver göras om vid processavbrott. Färdiga foldar återanvänds, och en färdig 300-epokskörning tränar inga fler batcher vid omkörning. SIGINT, SIGTERM och SIGHUP hanteras; en stängd terminal kan avsluta processen men sparade checkpoints finns kvar. Automatisk checkpointskrivning använder föregående generation, fsync och atomisk filersättning som tidigare.

Rich-stapeln visar sparade batcher för hela träningen, inklusive alla foldar. Efter cirka tre sekunders faktisk träning och checkpointsparning räknar den ut uppskattad totaltid för den aktuella starten och återstående tid. Mätningen uppdateras löpande. Vid återupptagning räknas redan sparade batcher som färdiga och den nya tidsuppskattningen använder takten på nya batcher. Förberedelser och efterföljande utvärdering ligger utanför uppskattningen. Kortare körningar visar uppmätt sluttid direkt.

På en äldre installation kan Rich läggas till från projektets låsfil. Det ordinarie `scripts/train.sh` hanterar installationen automatiskt.

```bash
.venv/bin/python -m pip install --only-binary=:all: --require-hashes --no-cache-dir -r requirements-training.lock
```

Privat utdata: `runs/swedia-long-300-v1/`, med fyra foldkataloger, `plan-private.json` och aggregerad `report.json`. Program-/featurebindningar och processlås kontrolleras. Om antalet epoker ändras, exempelvis till 1000, används en ny katalog `swedia-long-1000-v1/`. Antalet är total träning per fold, inte extra epoker på 60-epoksmodellen.

Inga nya ljud eller paket hämtas. Endast verifierade lokala features används, och skalning anpassas separat på respektive folds träningsgrupper. Samma 16 grupper testas exakt en gång vardera per epochpunkt av en modell som inte tränats på gruppen. Resultaten vid 35 och det valda antalet epoker redovisas utan modellval. Detta är fortsatt utforskande CV på tidigare använda personer; fler epoker ger inte fler personer eller ett nytt oberoende sluttest. De föregående 35/60-epoksresultaten var identiska, 5/16 rätt.

300 epoker kan fortfarande gå snabbt eftersom modellen och datamängden är mycket små. Körningen är ett experiment med fler genomgångar av samma data; ingen kvalitetsförbättring utlovas. Reservera minst 6 GiB ledigt. Ingen koordinatkoppling ingår.

Förkontroll utan träning:

```bash
/Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/.venv/bin/python /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/train_long.py --epochs 300 --check-only
```

46 tester passerar, inklusive tidigare batchåterupptagning och CV-kontroller samt ny poolning för valbart epochtal. Förkontrollen av det verkliga 16-gruppsurvalet har körts. Själva 300-epokskörningen lämnas till Erik; inget resultat för den påstås här.
