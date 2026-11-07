# Datakällor och tillstånd

Kontrollerat mot länkade primärkällor 2026-11-02. Detta är en källinventering, inte ett besked om att ljud har hämtats eller att alla användningsfrågor är lösta. Villkor och revision ska kontrolleras igen vid import.

Se även [den bredare källinventeringen](SOURCE_SURVEY.md) med NST, RixVox, arkiv och kreativa insamlingsspår. Aktuell prioritet är detaljerad geografisk metadata; NST är bortvalt enligt Eriks beslut 2026-11-03.

## Aktuellt källval: ortsanknytning före volym

- **Ny länkinventering 2026-11-03:** [ljud kring pilotorterna](NEARBY_CLIPS.md). 3 389 olika ljudadresser, varav 695 i namngivna närområden eller på ursprungsorterna. Bland kandidaterna finns 60 SweDia-talprov från 15 ytterligare orter. Endast metadata och HEAD kontrollerades; inga nya klipp godkändes för träning. Privata områdeslistor finns under `runs/nearby-clips-v1/`.
- **Utökningsgranskning 2026-11-03:** [rapport och metod](SOURCE_EXPANSION.md). SweDias metadata gav 17 ytterligare talarkoder för Bara och Fole; ljudåtkomst och projektets villkor behöver klarläggas. Orsa och Burträsk hittades inte i de granskade arkivlistorna. Isofs avgränsade ortsfrågor gav ännu inget godkänt fyrortsurval. Privata kontaktutkast finns, inget utskick eller ny ljudimport är gjort.
- SweDias publika Göteborgswebbplats är vald för en avgränsad privat forskningspilot: 16 talprov från fyra orter. Användningen begränsas till forskning enligt katalogvillkoren. Detta innebär inte tillstånd för en offentlig produkt, modellpublicering eller åtkomst till hela forskningsdatabasen. Se [pilotplanen](TRAINING_PILOT.md).
- Kräv dokumenterad uppväxtort eller ett tydligt avgränsat lokalt område kopplat till talaren. Kontrollera vad ortsetiketten faktiskt avser.
- Klang är valt för nästa datapilot. [Geografisk granskning av hela materialet](KLANG_EXPANSION.md) visar hur många talar-ID:n som finns i de fyra pilotorternas postnummerprefix. RixVox kräver komplettering med källbelagd talarbakgrund; valkrets ensam räcker inte.
- NST ska inte användas för grovträning, finjustering eller utvärdering. Inga fler NST-hämtningar eller metadatautredningar ingår i planen.

## NST: bortvald källa, historiskt transport-POC

Återkontrollerat 2026-11-03: [Nasjonalbibliotekets NST-katalogpost](https://www.nb.no/sprakbanken/ressurskatalog/en/oai-nb-no-sbr-56/) anger CC0 för ljud och metadata. Tre kanal-1-klipp, 432 132 byte och 13,5 sekunder, valdes deterministiskt från arkivets början. Erik godkände uttryckligen privat lagring av detta rösturval i projektets Koofr-mapp och efterföljande streaming. Ingen publicering eller modellträning har skett. Revision, licensunderlag, resursgränser och metadatafynd finns i [POC-rapporten](STREAMING_POC.md).

Metadata innehåller bara tio breda födelse-/uppväxtregioner, exempelvis ”Norrland”, och uppfyller inte projektets krav på geografisk detalj. Talar-ID:n visar dessutom motsägelser. Det genomförda transportprovet behålls som historik; materialet ska inte gå vidare till träning eller utvärdering.

## Klang Dialects: valt för nästa datapilot

[Klangs datasetkort](https://huggingface.co/datasets/KlangAI/klang-dialects) anger CC BY 4.0. `sv-clean` innehåller 1 804 klipp, 656 talar-ID:n och 5,15 timmar. `region` är ett frivilligt, självrapporterat tresiffrigt postnummerprefix. Geografisk täckning är starkast i söder. Samma person kan ha flera talar-ID:n. `sv-raw` överlappar `sv-clean`; båda är publicerade som `test`.

För ett experiment med hela materialet används `sv-raw` en gång, eftersom det inkluderar `sv-clean`. Revision och metadatautfall finns i [Klang-granskningen](KLANG_EXPANSION.md). Skapa egna uppdelningar för uppgiften. Talar-ID är en grupperingsnyckel, och samma person kan förekomma under flera ID:n. Kontrollera dubbletter och möjliga återkommande personer innan resultaten beskrivs som talaroberoende. Regionfältet ger en svag geografisk etikett.

Vid import: spara attribution, licensreferens, revision och ändringsbeskrivning. Kontrollera metadata utan att oavsiktligt hämta ljud; ljudet ingår i Parquetfilerna.

## Sveriges Radio: väntar på svar

Erik har mejlat SR om API-användning för ett open source-projekt. Inget beviljat tillstånd är dokumenterat här.

[API-villkoren](https://www.sverigesradio.se/artikel/api-villkor) begränsar lagring, nedladdning och ändring i punkt 1 och kräver föregående godkännande för ML i punkt 8. Sidan säger att API:t inte längre underhålls. [SR:s tekniska support](https://teknisk-support.sverigesradio.se/org/teknisk-support/d/sveriges-radios-apier/) beskriver även planerad avveckling utan ett fast datum.

När svar kommer, dokumentera vad som uttryckligen tillåts:

- Vilka program, kanaler, inslag och tidsperioder som omfattas samt eventuella volymgränser.
- Hämtning, lokal lagring, klippning och annan bearbetning samt lagringstid/radering.
- Träning, utvärdering och eventuell modellpublicering.
- Publicering av kod, metadata, ljud och härledda artefakter var för sig.
- Hur röster och andra personuppgifter får hanteras, inklusive berörda medverkande.

Förvara mejl och kontaktuppgifter privat. Versionshantera en saklig sammanfattning av omfattning, datum och begränsningar. Ett allmänt API-godkännande ska inte antas täcka alla punkter ovan. Ingen SR-insamling byggs i första etappen.

## SweDia 2000: prioriterad kandidat för geografisk granskning

[Researchdata.se:s katalogpost](https://researchdata.se/sv/catalogue/dataset/ext0020-1) beskriver drygt 1 300 talare från 107 orter, kontrollerat och spontant tal samt begränsad åtkomst. Användningen anges vara för forskning och/eller undervisning.

Undersök om ett fristående hobbyprojekt kan få tillgång och vad som gäller för modeller och publicering. Anta inte att åtkomst innebär fri återpublicering. Granska även hur talarens ortsanknytning är dokumenterad och hur många oberoende talare varje ort har. SweDia är en prioriterad kandidat för träning och/eller utvärdering, men åtkomst och projektets tillåtna användning återstår att klarlägga.

**Avgränsat pilotval 2026-11-03:** nästa träningskommando använder endast de publika talproven från Bara, Fole, Orsa och Burträsk, fyra källpersoner per ort. Katalogen anger forskning/undervisning som tillåtet ändamål även för den publika delen. Pilotens modell och data hålls privata. [Inspelningsbeskrivningen](https://swedia.ling.gu.se/info/info_inspelning.html) anger rekrytering av representativa lokala dialekttalare via hembygdsföreningar. Etiketten beskriver källans dialektort, inte en individuellt verifierad uppväxtort. Talarurvalet och begränsningarna sparas i manifestet; inga koordinater kopplas på. Se [plan och startkommando](TRAINING_PILOT.md).

**Åtkomsttest 2026-11-03:** ett publikt WAV-prov från Göteborgs webbplats svarade utan inloggning med HTTP 206 och 4 096 byte. Lunds arkiv visade orts-/sessionsmetadata öppet, men en testad WAV-länk gav 403. Katalogens äldre länk `swedat.ling.su.se` gav DNS-fel. Tillgång till hela forskningskorpusen och projektets användningar är inte verifierade. Se [testprotokollet](SOURCE_ACCESS_TEST.md).

## Isof: teknisk åtkomst verifierad för enstaka exempel

**Åtkomsttest 2026-11-03:** Dialektkartan och Folke gav vardera en publik metadatapost och ett MP3-prov via HTTP Range, 206 och 4 096 byte per fil. Folkes testpost angav CC BY 2.5 SE; Dialektkartans testpost hade tomt licensfält. Detta gäller enskilda poster och ska inte generaliseras till hela samlingen.

Båda posterna hade ortskoordinater med relationen `place_collected`. Koordinaterna avser därmed insamlingsplats i dessa exempel och styrker inte i sig talarens uppväxtort. Nästa granskning behöver belägga talaranknytning och licens för ett konkret litet urval. Ingen träning eller Koofr-uppladdning har startats. Metod, källor och begränsningar finns i [testprotokollet](SOURCE_ACCESS_TEST.md).

## Tidigare forskning och andra researchspår

[Blomqvist, Chalmers 2017](https://odr.chalmers.se/items/164f1cb1-ed1a-4195-97b8-faa3a31ae9bd) studerar sju dialekter med SweDia2000. Sammanfattningen rapporterar 61,3 procent för enstaka ord och omkring 80 procent med tolv ord. Detta är bakgrund, inte en jämförbar referenspoäng för vårt upplägg.

Ytterligare kandidater finns i [källinventeringen](SOURCE_SURVEY.md). Det finns inget verifierat underlag här för att hävda att projektet är först med sin lösning.
