# Överlämning till nästa Codexchatt

Senast uppdaterad: 2026-11-03, Europe/Stockholm.
Projekt: `/Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification`.

## Uppnått

- Repoet har plan, datakontrakt, experimentupplägg, källinventering och volymtabell med 36 källor/delmängder/insamlingsförslag. Ingen modell är tränad och inga projekt-dataset har hämtats i denna chatt.
- En MacBook Air M2 (2022) med mycket lite ledig lagring ska köra bearbetning och träning lokalt. Längre körtid accepteras. Data ska läsas bitvis från Koofr via rclone med begränsad lokal buffert; ingen full lokal datasetsynkronisering.
- **Koofr-inloggningen fungerar nu.** Erik konfigurerade lokalt remoten `dialects_app_storage`, med `type = koofr`, `provider = koofr` och ett Koofr-applösenord.
- Erik körde följande och delade ett lyckat resultat i chatten den 3 november 2026 cirka kl. 15:59:

```bash
rclone lsd dialects_app_storage:
```

Kommandot listade mappar i Koofr utan fel. Detta är evidens från Eriks terminalutskrift, inte en separat agentverifiering. Det tidigare 401-felet är löst i detta test. Läsning av filinnehåll, uppladdning, lagringskvot, genomströmning och avbrottsåterhämtning har ännu inte testats. Ingen projektmapp på Koofr har dokumenterats som skapad.

## Anslutningsuppgifter

- Remote: `dialects_app_storage:`.
- Lokal konfigurationssökväg från rclones ursprungliga terminalmeddelande: `/Users/erikbergman/.config/rclone/rclone.conf`.
- Konfigurationen hanteras lokalt. Läs eller skriv inte ut dess lösenordsfält och kopiera inte filen till repoet. Inga lösenord finns i dessa dokument. Be inte Erik dela dem i chatten.
- Erik kan konfigurera rclone i sin terminal även när aktuell katalog är ett annat repo. Remote-namnet är inte bundet till den terminalens arbetskatalog. Kör projektarbete i projektets egen katalog.

## Nästa konkreta steg

1. Läs `AGENTS.md`, denna överlämning och [planen](PLAN.md). Kontrollera Git-status och bevara eventuella nya användarändringar.
2. Kontrollera tillgång till rclone och den namngivna remoten utan att exponera hemligheter. Gör om den begränsade listningen vid behov; lista inte hela användarens moln rekursivt.
3. Mät ledigt lokalt diskutrymme och RAM samt undersök Koofrs tillgängliga kvot. Välj därefter cachebudget, reservutrymme och paketstorlek. 100–250 MB per paket är ett pilotförslag, inte en verifierad säker budget.
4. Förbered en isolerad projektmapp på Koofr och gör ett litet överföringsprov med syntetiskt testinnehåll. Kontrollera innehåll/kontrollsumma och återhämtning efter avbrott. Rör inte användarens andra mappar eller fjärroriginal.
5. Granska NST:s separata metadata innan ljudkälla och klasser väljs. Följ [källinventeringen](SOURCE_SURVEY.md) och [datakällornas villkor](DATA_SOURCES.md). Därefter liten NST- och/eller Klang-pilot via Koofr/rclone, utan full lokal nedladdning.
6. Implementera en liten reproducerbar Pythonpipeline: manifest, person-/inspelningsgrupper, låst split och återupptagbar bearbetning. Extrahera MFCC/frysta talembeddingar paketvis och återanvänd resultaten för klassificerarförsök. Beroenden installeras först efter kompatibilitetskontroll och utrymmesbudget.

## Beslut och begränsningar att ta med

- Gör små sammanhängande commits i Eriks befintliga Git-identitet; ändra inte globala Git-inställningar. Ingen push är beställd.
- Erik har mejlat SR om tillstånd för ett open source-projekt. Inget beviljat tillstånd har dokumenterats; ingen SR-insamling får startas på antagandet att mejlet räcker.
- NST är prioriterad för metadatagranskning. Klang är en liten modern kompletterande källa. Postnummer och valkrets är geografiska proxyetiketter, inte verifierade dialekter. Klang kan ha flera ID:n för samma person.
- Volymtabellens träningsminuter är ett illustrativt 70-procentsscenario före bortfall, inte uppmätt användbar träningsmängd. Summera inte överlappande källor.
- Kodlicens är ännu inte vald. Ljud, privata manifest, modellfiler, embeddings och hemligheter ska inte läggas i Git.
- Lokal Python/ffmpeg-inventering från 2026-11-02 finns i planen. RAM, exakt ledigt diskutrymme och ML-kompatibilitet är ännu inte verifierade. Koofr löser lagring men tillför inte RAM eller beräkningskraft.

## Fortsättningsprompt

> Fortsätt projektet i `/Users/erikbergman/Documents/Programmering/Repos/swedish_dialect_identification`. Läs `AGENTS.md` och `docs/HANDOFF.md`. Koofr-remoten `dialects_app_storage:` har fungerat i Eriks terminal. Börja med resurskontroll och en liten lagringspilot enligt planen, därefter NST:s metadata. Håll lokal lagring begränsad och gör små commits i mitt namn.
