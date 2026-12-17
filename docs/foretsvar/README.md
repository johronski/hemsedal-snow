# Företsvar: så sätter du upp Google-arket

Tar ungefär tio minuter. Gör det på en dator, med ditt privata Google-konto.

1. Öppna arket **Företsvar** i Google Drive, i en webbläsare på datorn (Apps Script finns inte i telefonens app). Finns det inte: https://sheets.new.
2. Välj **Tillägg → Apps Script**. Ta bort koden som står där och klistra in hela `Kod.gs`. Spara.
3. Välj funktionen **prova** i listan överst och tryck på **Kör**. Godkänn behörigheten.
   - Google varnar för att appen inte är verifierad. Det är väntat, eftersom det är ditt eget skript: välj **Avancerat** och fortsätt.
   - Skriptet får bara läsa och ändra det här arket, inget annat i din Drive.
4. Gå till arket. Fliken **Svar** ska ha en provrad. Ta bort raden.
5. Tillbaka i Apps Script: **Implementera → Ny implementering**, kugghjulet, **Webbapp**.
   - Kör som: **Mig**
   - Vem har åtkomst: **Alla** (inte "Alla med Google-konto", då måste vännerna logga in)
6. Tryck på **Implementera** och kopiera webbappens adress. Den slutar på `/exec`.
7. Öppna adressen i ett privat fönster. Det ska stå `{"ok":true,"info":"Företsvar är igång"}`.
8. Skicka adressen till Claude, som lägger den i `SVAR_URL` på grenen.

Menyernas namn kan skilja sig något. Dela inte ut själva arket: adressen kan bara ta emot svar, inte visa dem.

## Prova innan det publiceras

Skicka ett svar från testlänken i Safari på iPhone och i Chrome på Android, och kontrollera att raden kommer i arket och att sidan säger "Tack!".

## Ändra koden senare

**Implementera → Hantera implementeringar → pennan → Version: Ny version**. Då behålls adressen. En *ny* implementering får en ny adress.

## Stänga av

**Hantera implementeringar → Arkivera**. Sidan säger då att det inte gick att skicka. Töm `SVAR_URL` för att dölja rutan.
