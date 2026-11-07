# Arbetssätt

- Läs `docs/HANDOFF.md` vid fortsatt arbete i en ny chatt för aktuell status och nästa steg.

- Projektägare: Erik Bergman. Använd befintlig Git-identitet; ändra inte globala Git-inställningar.
- Gör små, sammanhängande commits vid färdiga delsteg. Granska diffen och kontrollera berörda funktioner innan commit. Lägg endast till filer som hör till delsteget. Pusha inte utan instruktion.
- Skriv projektdokumentation på svenska och kodidentifierare på engelska.
- Börja med enkla, reproducerbara metoder. Dokumentera experiment innan större träningskörningar.
- Hämta eller bearbeta inte SR-material innan ett dokumenterat tillstånd täcker användningen. Projektägaren har skickat en förfrågan; svar inväntas.
- Verifiera datasetvillkor, modelllicenser och metadata innan hämtning eller användning. Påståenden från den ursprungliga konversationen är researchspår, inte verifierade fakta.
- Publicera inte ljud, personuppgifter, embeddings eller modellvikter utan att först kontrollera vad tillstånden medger.
- Håll talare och härledda klipp inom samma datasplit. Kanal eller inspelningsort är inte en verifierad dialektetikett.
- Lägg aldrig ljud, hemligheter eller stora modellfiler i Git. Undvik identifierande talarmetadata i versionshanteringen.
- Kör relevanta kontroller vid kodändringar. Dokumentationsändringar kräver granskning av innehåll och länkar, inte nya tester.
- Visa träningsförlopp med Rich i alla träningskommandon. Uppskatta total och återstående träningstid från de första sekundernas verkliga batcher och räkna redan sparat arbete vid återupptagning.
