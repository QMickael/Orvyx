# Riga di comando

Il comando `orvyx` viene installato con il pacchetto.

| Comando | Effetto |
|---|---|
| `orvyx open` | avvia l'editor |
| `orvyx init NOME [--template MODELLO]` | crea un progetto nella cartella corrente (modelli: `empty`, `platformer`, `top-down`, `shmup`, `tower-defense`, `racing`, `strategy`, `rpg`) — stesso formato dell'editor |
| `orvyx run PROGETTO [--scene SCENA] [--scale N]` | avvia il gioco di un progetto; con `--scene scenes/casa.scene`, direttamente in quella scena, senza menu del titolo; con `--scale 2`, in una finestra due volte più grande (da 1 a 4, pixel nitidi) |
| `orvyx check PROGETTO` | verifica i riferimenti del progetto (scene, immagini, suoni, dialoghi, menu, oggetti della mappa, azioni, script) e scrive i problemi; codice 1 se c'è un errore |
| `orvyx build PROGETTO` | compila un eseguibile autonomo in `PROGETTO/dist/` (PyInstaller: `pip install "orvyx[build]"`) |
| `orvyx clean PROGETTO` | elimina le cartelle `build/` e `dist/` |
| `orvyx example [NOME [CARTELLA]]` | senza nome, elenca gli [esempi](../exemples.md); con il nome, copia l'esempio in `CARTELLA/NOME` (cartella corrente per impostazione predefinita) |
| `orvyx doctor` | verifica l'installazione |
| `orvyx version`, `orvyx --version` | mostra la versione |
| `orvyx export PROGETTO` | non ancora disponibile (usare `build`) |

`orvyx build` include il manifesto e le cartelle `assets/`, `scenes/`,
`scripts/`, `maps/`, `lang/`, `menus/`, `items/` e `quests/`, oltre ai
moduli importati dagli script del progetto; l'editor e Qt non ci sono mai. Su
Linux scrive anche un file `.desktop`. Esce con il codice 1 in caso di errore
(`main.py` assente, PyInstaller mancante, compilazione fallita). Nell'editor,
**Gioco → Compila il gioco** salva tutto poi avvia la stessa compilazione in
background, con l'output in diretta.

Per verificare un eseguibile senza aprire finestre, avvialo con la variabile
`ORVYX_SELF_TEST=1`: il gioco disegna un fotogramma, scrive
`[Orvyx] Test de démarrage réussi` ed esce con il codice 0 (codice diverso da
zero in caso di errore). L'esportazione per il browser non esiste ancora: vedi
[lo studio](../dev/export-web.md).

`orvyx check` fa la stessa verifica di **Gioco → Verifica il progetto**
nell'editor. Ogni riga indica il file, il punto e il problema:

```text
✖ maps/village.tmj (objet « Sortie ouest » (calque Événements)) : erreur : la porte mène à une scène absente : scenes/foret.scene

1 erreur(s), 0 avertissement(s)
```

(Per ora i messaggi del comando sono in francese.) I soli avvisi (traduzione
mancante, stato dell'IA mai raggiunto…) non fanno fallire il comando: lo si
può usare prima di `orvyx build`, o in un'integrazione continua.
