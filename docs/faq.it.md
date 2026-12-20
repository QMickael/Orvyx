# FAQ

**Il completamento di CodEd non funziona.**
Apri un progetto (o **File → Apri cartella…**): pyright analizza solo la
cartella di lavoro. La barra di stato ne indica lo stato («LSP ✓ pyright»).

**Il gioco non parte, o si ferma subito.**
Guarda la console di ScenEd: gli errori del gioco compaiono lì con il file e
la riga (un doppio clic li apre). **Gioco → Verifica il progetto** segnala
anche i problemi del progetto (scena non trovata, immagine mancante…).

**«Compila il gioco» non riesce.**
Installa PyInstaller: `pip install "orvyx[build]"`, poi verifica con
`orvyx doctor`.

**I miei livelli sono spariti dopo aver salvato uno sprite.**
Per ora SpritEd salva un PNG dell'immagine visualizzata, con i livelli uniti.

**Dove sono le mie impostazioni?**
Nella cartella di configurazione dell'utente (`~/.config/orvyx` su Linux):
`settings.json` e `session.json`.
