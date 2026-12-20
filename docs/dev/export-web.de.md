# Studie: ein Spiel für den Browser exportieren

*Studie zu Ticket 11.7 (Dezember 2026). Sie beschreibt den Stand der
Werkzeuge zu diesem Zeitpunkt: vor Beginn der Arbeit zu überprüfen.*

## Kurz gesagt {#en-bref}

**Ja, der Web-Export lohnt sich, mit pyglet 3 und Pyodide.** Es ist der
einzige Weg, der eine einzige Engine behält: Das Spiel im Browser ist
derselbe Code wie der von `orvyx run` und `orvyx build`. Die anderen Wege
erfordern, das Rendering (pygbag) oder die ganze Engine (eine andere
Render-Engine) neu zu schreiben. Die Empfehlung lautet, mit **einem
Proof-of-Concept-Ticket** zu beginnen (ein neues Projekt, dann die Demo, in
Chromium), bevor der Befehl `orvyx export --platform web` gebaut wird.

## Was die Engine braucht {#ce-que-le-moteur-demande}

Die Laufzeit von Orvyx (`orvyx/runtime`, `orvyx/core`) ist reines Python.
Ihre Abhängigkeiten:

| Abhängigkeit | Rolle | Im Browser |
|---|---|---|
| pyglet 3 | Fenster, Rendering, Ton, Eingaben | eingebautes Pyodide-Backend (WebGL 2, Web Audio, Controller des Browsers) |
| pymunk 7 | Physik | wasm-Wheels für Pyodide veröffentlicht (7.2.0) |
| Pillow | Bilder | offizielles Pyodide-Paket |
| platformdirs | Ordner der Spielerdaten | unnötig: stattdessen Speicher des Browsers |

Die Laufzeit startet weder Threads noch Unterprozesse. Sie ruft OpenGL nur in
`capture.py` direkt auf (ein Testwerkzeug, im Browser ohne Belang). Sie
zeichnet nur über die API von pyglet (Sprites, Formen, Texte), sodass keine
Shader für WebGL neu geschrieben werden müssen.

## Die untersuchten Wege {#les-voies-etudiees}

### 1. pyglet 3 in Pyodide (empfohlen) {#1-pyglet-3-dans-pyodide-recommandee}

pyglet 3 enthält ein Browser-Backend: Fenster `pyglet.window.emscripten`,
Rendering `pyglet.graphics.api.webgl`, asynchrone Schleife
`pyglet.app.async_app` (getaktet durch `requestAnimationFrame`), Ton
`pyglet.media.drivers.pyodide_js`, Controller `pyglet.input.emscripten` und
persistenter Speicher (`pyglet.storage`, mit dem Browser synchronisiert). Die
von Orvyx festgelegte Version (3.0.dev13) hat es bereits.

**Machbarkeit**: auf dem Papier gut. Kein Baustein der Engine ist
inkompatibel.

**Bekannte Grenzen**:

- pyglet 3 ist noch eine Vorabversion, und seine Dokumentation sagt, dass
  die Browser-Unterstützung noch in Entwicklung ist. Sie wird nur in
  Chromium automatisch getestet.
- Pyodide muss im Hauptthread der Seite laufen (nicht in einem Web Worker):
  Eine lange Berechnung friert die Seite ein.
- Die Spielschleife wird asynchron: `launch_project` braucht eine
  `async`-Variante (kein blockierendes `pyglet.app.run()`).
- Schwerer erster Ladevorgang: Der Pyodide-Interpreter, pymunk, Pillow und
  pyglet sind 15 bis 25 MB groß, die vor dem Spielstart heruntergeladen
  werden müssen (der Browser behält sie danach im Cache).
- Nach wasm kompiliertes CPython ist etwa 2- bis 3-mal langsamer als nativ.
  Die Szenen der Demo sind klein, aber KI und Physik großer Szenen müssen
  gemessen werden.
- Der Ton startet erst nach einer ersten Geste des Spielers (Regel der
  Browser), ebenso der Vollbildmodus: Das Titelmenü übernimmt das von selbst.
- Spielstände und Einstellungen des Spielers müssen über `pyglet.storage`
  statt über `platformdirs` laufen (`runtime/paths.game_user_dir`).
- Die Skripte des Projekts werden aus den Spieldateien geladen: Sie
  funktionieren, wenn die Daten in das Dateisystem von Pyodide kopiert
  werden. Ein Skript, das ein in Pyodide fehlendes Modul importiert, schlägt
  fehl.
- Das Neuladen von Skripten im laufenden Betrieb und die Zustandsdatei des
  Editors ergeben im Browser keinen Sinn: Sie bleiben deaktiviert, wie in
  einer ausführbaren Datei.

### 2. pygbag {#2-pygbag}

pygbag verpackt **pygame-ce**-Spiele für den Browser (SDL2 nach wasm
kompiliert). Es unterstützt pyglet nicht: Rendering, Ton und Eingaben von
Orvyx müssten für pygame neu geschrieben und dann zwei Engines gepflegt
werden. **Verworfen.**

### 3. Eine andere Render-Engine {#3-un-autre-moteur-de-rendu}

Orvyx-Projekte in eine Web-Engine zu übersetzen (Phaser, als HTML5
exportiertes Godot…) würde die Python-Skripte verlieren, und jede Funktion der
Engine müsste doppelt geschrieben werden. **Verworfen.**

## Geschätzter Aufwand (Weg 1) {#effort-estime-voie-1}

1. **Proof of Concept**: eine HTML-Seite, die Pyodide lädt, pyglet, pymunk
   und Orvyx installiert, ein neues Projekt ins Dateisystem kopiert und eine
   asynchrone Schleife startet. Größe, Ladezeit und Bildrate der Demo
   messen. *Ein Ticket.*
2. **Engine**: asynchrones `launch_project`, Spielerdaten in
   `pyglet.storage`, Pfade der Spieldaten. *Ein Ticket.*
3. **Befehl**: `orvyx export PROJEKT --platform web` schreibt einen
   eigenständigen Ordner (`index.html`, Datenarchiv, Wheels), den man mit
   einem einfachen HTTP-Server öffnen oder veröffentlichen kann (itch.io,
   GitHub Pages). Menü **Spiel → Für das Web exportieren** im Editor. *Ein
   Ticket.*
4. **Automatischer Test**: derselbe Starttest wie für `orvyx build`
   (`ORVYX_SELF_TEST`, siehe unten), in Chromium ohne Bildschirm ausgeführt.
   *Ein Ticket.*

Also etwa vier Tickets, wobei das erste über den Rest entscheidet: Sind
Leistung oder Größe bei der Demo schlecht, hört man dort auf.

## Empfehlung {#recommandation}

- Den Web-Export mit **pyglet 3 + Pyodide** umsetzen, beginnend mit dem
  Proof of Concept.
- Ihn **nach der Isometrie** (11.12, 11.13) einplanen, damit die Demos von
  Sprint 12 als Messspiele dienen können.
- Gleichzeitig die Festlegung von pyglet überprüfen: Die Web-Unterstützung
  verbessert sich mit jeder Vorabversion.

## Test des nativen Builds {#test-du-build-natif}

Ticket 11.7 fügt außerdem den End-to-End-Test von `orvyx build` hinzu
(`tests/test_export.py`, Marker `build`). Er erstellt eine Kopie der Demo,
prüft das erzeugte Paket (ausführbare Datei, `.desktop`, alle Spieldaten) und
startet dann die ausführbare Datei mit `ORVYX_SELF_TEST=1`: Das Spiel startet
ohne sichtbares Fenster, zeichnet ein Bild und beendet sich mit der Ausgabe
`[Orvyx] Test de démarrage réussi`. Er wird übersprungen, wenn PyInstaller
oder die Demo fehlt. Dieser Test hat zwei Fehler gefunden, inzwischen
behoben: Die Ordner `items/` und `quests/` wurden nicht mitgepackt, und ein im
bearbeitbaren Modus installiertes Orvyx (`pip install -e`) ergab eine
ausführbare Datei, die beim Start abstürzte (`platformdirs` fehlte).
