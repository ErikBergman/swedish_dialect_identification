# Dialektlyssnaren

Dialektlyssnaren är ett lokalt macOS-demo för de fyra modellklasserna Bara, Burträsk, Fole och Orsa. Den läser datorns uppspelningsljud när du trycker på **Start**. Tryck på **Stopp** eller stäng fönstret för att avsluta lyssningen.

```bash
bash /Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification/scripts/listen.sh
```

Första körningen bygger och öppnar appen från `~/Library/Application Support/Dialektlyssnaren/`. Följande körningar öppnar den befintliga appen så länge källkoden är oförändrad. Appen behöver macOS 14.2 eller nyare, Apples kommandoradsverktyg för första bygget, projektets `.venv`, de lokala träningsfeaturesen och de fyra färdiga modellerna i `runs/swedia-long-300-v1/`.

1. Tryck på **Start** och tillåt åtkomst till systemljud om macOS frågar. Behörigheten finns i Systeminställningar under **Integritet och säkerhet**, bland behörigheterna för skärm- och systemljudinspelning. Öppna appen igen om macOS ber om det.
2. Spela upp tydligt svenskt tal från en källa som får användas i projektet. Använd en talare åt gången och pausa annan uppspelning. SR-material väntar fortfarande på tillstånd.
3. Läs gissningen och de fyra modellpoängen efter cirka tio sekunder. Ett nytt resultat visas för varje helt ljudfönster med tillräcklig ljudnivå.

Appen använder [Core Audio-tappar](https://developer.apple.com/documentation/coreaudio/capturing-system-audio-with-core-audio-taps) för uppspelningsljud. Mikrofonen används aldrig. Uppspelningen fortsätter som vanligt medan ljudet bearbetas lokalt i arbetsminnet. Ljud och gissningar sparas inte och skickas inte vidare.

Klassificeringen använder samma MFCC-extraktion och samma fyra lika viktade SweDia-modeller som [områdestestet](NEARBY_EVALUATION.md), där 24 av 60 klipp hamnade i förväntat område. Det finns ingen motsvarande träffsäkerhetsmätning för systemljud. Modellpoängen är inte kalibrerade sannolikheter. Appen avstår vid låg ljudnivå, men musik, andra språk och dialekter utanför de fyra områdena kan också få en gissning.

## Självtest

```bash
bash scripts/listen.sh --self-test
```

Självtestet skickar syntetisk tystnad och en ton från appen till den riktiga modellprocessen. Det kontrollerar att tystnaden hoppas över och att modellen returnerar fyra poäng. För att prova behörighet och ljudinfångning, kör appen från startkommandot och spela upp tal enligt stegen ovan.
