# Beslutslogg

## 2026-11-02: Inriktning och arbetssätt

- Bygg ett avgränsat första ML-projekt med breda dialektområden. Exakta klasser avgörs av datatäckning och etikettkvalitet.
- Börja med en enkel akustisk referensmodell. Jämför senare med frysta talembeddingar och en enkel klassificerare.
- Talare hålls åtskilda mellan träning, validering och test.
- SR är en möjlig kompletterande källa, inte ett krav för projektets genomförande.
- Erik har mejlat SR om tillåtelse att använda API:et för ett open source-projekt. Tillstånd är ännu inte dokumenterat som beviljat.
- Använd befintlig Git-identitet och små commits. Ingen push är beställd.
- Kodlicens väljs innan publicering. Ingen licens för kod, data eller modeller antas automatiskt gälla för de andra.

## 2026-11-03: Koofr-anslutning verifierad och överlämning

- Koofr via rclone är valt fjärrlager med begränsad lokal buffert enligt planen. Längre körtid accepteras.
- Erik har skapat remoten `dialects_app_storage:` och delat en lyckad `rclone lsd`-körning. Mapplistning och inloggning fungerar; läsning av filinnehåll och skrivning är ännu inte verifierade.
- Resursbudget, isolerad lagringspilot och NST:s metadata är nästa steg. Status och fortsättningsprompt finns i [överlämningen](HANDOFF.md).
