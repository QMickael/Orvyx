# Studio: esportare un gioco per il browser

*Studio del ticket 11.7 (dicembre 2026). Descrive lo stato degli strumenti a
quella data: da rivedere prima di avviare il lavoro.*

## In breve {#en-bref}

**Sì, l'esportazione web vale la pena, con pyglet 3 e Pyodide.** È l'unica
via che mantiene un solo motore: il gioco che gira nel browser è lo stesso
codice di `orvyx run` e `orvyx build`. Le altre vie impongono di riscrivere
il rendering (pygbag) o tutto il motore (un altro motore di rendering). La
raccomandazione è di cominciare con **un ticket di prova di concetto** (un
progetto nuovo, poi la demo, in Chromium) prima di costruire il comando
`orvyx export --platform web`.

## Cosa richiede il motore {#ce-que-le-moteur-demande}

Il runtime di Orvyx (`orvyx/runtime`, `orvyx/core`) è Python puro. Le sue
dipendenze:

| Dipendenza | Ruolo | Nel browser |
|---|---|---|
| pyglet 3 | finestra, rendering, suono, input | backend Pyodide integrato (WebGL 2, Web Audio, controller del browser) |
| pymunk 7 | fisica | wheel wasm per Pyodide pubblicate (7.2.0) |
| Pillow | immagini | pacchetto ufficiale di Pyodide |
| platformdirs | cartella dei dati del giocatore | inutile: al suo posto lo spazio di archiviazione del browser |

Il runtime non avvia thread né sottoprocessi. Chiama OpenGL direttamente solo
in `capture.py` (strumento di test, senza senso in un browser). Disegna solo
tramite l'API di pyglet (sprite, forme, testi), il che evita di dover
riscrivere shader per WebGL.

## Le vie studiate {#les-voies-etudiees}

### 1. pyglet 3 in Pyodide (raccomandata) {#1-pyglet-3-dans-pyodide-recommandee}

pyglet 3 contiene un backend per browser: finestra
`pyglet.window.emscripten`, rendering `pyglet.graphics.api.webgl`, ciclo
asincrono `pyglet.app.async_app` (scandito da `requestAnimationFrame`),
suono `pyglet.media.drivers.pyodide_js`, controller
`pyglet.input.emscripten` e archiviazione persistente (`pyglet.storage`,
sincronizzata con il browser). La versione fissata da Orvyx (3.0.dev13) lo ha
già.

**Fattibilità**: buona sulla carta. Nessun elemento del motore è
incompatibile.

**Limiti noti**:

- pyglet 3 è ancora in anteprima, e la sua documentazione dice che il
  supporto del browser è ancora in sviluppo. È testato automaticamente solo
  in Chromium.
- Pyodide deve girare sul thread principale della pagina (non in un Web
  Worker): un calcolo lungo blocca la pagina.
- Il ciclo di gioco diventa asincrono: `launch_project` deve avere una
  variante `async` (niente `pyglet.app.run()` bloccante).
- Primo caricamento pesante: l'interprete Pyodide, pymunk, Pillow e pyglet
  pesano da 15 a 25 MB da scaricare prima che il gioco parta (poi il browser
  li tiene in cache).
- CPython compilato in wasm è circa 2-3 volte più lento del nativo. Le scene
  della demo sono piccole, ma l'IA e la fisica di scene grandi saranno da
  misurare.
- Il suono parte solo dopo un primo gesto del giocatore (regola dei
  browser), come lo schermo intero: il menu del titolo se ne occupa in modo
  naturale.
- I salvataggi e le impostazioni del giocatore devono passare per
  `pyglet.storage` invece di `platformdirs` (`runtime/paths.game_user_dir`).
- Gli script del progetto sono caricati dai file del gioco: funzionano se i
  dati vengono copiati nel file system di Pyodide. Uno script che importa un
  modulo assente in Pyodide fallisce.
- Il ricaricamento a caldo degli script e il file di stato dell'editor non
  hanno senso in un browser: restano disattivati, come in un eseguibile.

### 2. pygbag {#2-pygbag}

pygbag impacchetta giochi **pygame-ce** per il browser (SDL2 compilato in
wasm). Non gestisce pyglet: bisognerebbe riscrivere il rendering, il suono e
gli input di Orvyx per pygame, poi mantenere due motori. **Scartato.**

### 3. Un altro motore di rendering {#3-un-autre-moteur-de-rendu}

Tradurre i progetti Orvyx verso un motore web (Phaser, Godot esportato in
HTML5…) farebbe perdere gli script Python, e ogni funzione del motore
andrebbe scritta due volte. **Scartato.**

## Sforzo stimato (via 1) {#effort-estime-voie-1}

1. **Prova di concetto**: una pagina HTML che carica Pyodide, installa
   pyglet, pymunk e Orvyx, copia un progetto nuovo nel file system e avvia un
   ciclo asincrono. Misurare la dimensione, il tempo di caricamento e i
   fotogrammi al secondo della demo. *Un ticket.*
2. **Motore**: `launch_project` asincrono, dati del giocatore in
   `pyglet.storage`, percorsi dei dati del gioco. *Un ticket.*
3. **Comando**: `orvyx export PROGETTO --platform web` scrive una cartella
   autonoma (`index.html`, archivio dei dati, wheel) che si può aprire con un
   semplice server HTTP o pubblicare (itch.io, GitHub Pages). Menu **Gioco →
   Esporta per il web** nell'editor. *Un ticket.*
4. **Test automatico**: lo stesso test di avvio di `orvyx build`
   (`ORVYX_SELF_TEST`, vedi sotto), eseguito in Chromium senza schermo.
   *Un ticket.*

Cioè circa quattro ticket, il primo dei quali decide il seguito: se le
prestazioni o la dimensione sono cattive sulla demo, ci si ferma lì.

## Raccomandazione {#recommandation}

- Fare l'esportazione web con **pyglet 3 + Pyodide**, cominciando dalla
  prova di concetto.
- Collocarla **dopo l'isometrico** (11.12, 11.13), perché le demo dello
  Sprint 12 possano servire da giochi di misura.
- Rivedere la versione fissata di pyglet nello stesso momento: il supporto
  web migliora a ogni anteprima.

## Test della compilazione nativa {#test-du-build-natif}

Il ticket 11.7 aggiunge anche il test end-to-end di `orvyx build`
(`tests/test_export.py`, marcatore `build`). Costruisce una copia della demo,
verifica il pacchetto prodotto (eseguibile, `.desktop`, tutti i dati del
gioco) poi avvia l'eseguibile con `ORVYX_SELF_TEST=1`: il gioco parte senza
finestra visibile, disegna un fotogramma poi esce scrivendo
`[Orvyx] Test de démarrage réussi`. Viene saltato se mancano PyInstaller o la
demo. Questo test ha trovato due bug, ora corretti: le cartelle `items/` e
`quests/` non venivano incluse, e un Orvyx installato in modalità modificabile
(`pip install -e`) dava un eseguibile che si bloccava all'avvio (mancava
`platformdirs`).
