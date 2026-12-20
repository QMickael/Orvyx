# Projektformat

Ein Orvyx-Projekt ist ein Ordner; keine Datei ist versteckt oder binär,
alles lässt sich mit git versionieren.

## Das Manifest `.orvyx` {#le-manifeste-orvyx}

Eine JSON-Datei im Hauptordner, nach dem Projekt benannt:

```json
{
  "name": "aventure",
  "title": "aventure",
  "author": "",
  "version": "0.1",
  "template": "Platformer",
  "icon": "",
  "engine": {
    "width": 1280, "height": 720, "fps": 60,
    "fullscreen": false, "render_mode": "nearest", "gravity": true,
    "transition": {"duration": 0.3, "color": "#000000"}
  },
  "i18n": {"default": "en", "languages": ["en"]},
  "scenes": ["scenes/main.scene"],
  "assets": {"sprites": [], "tilemaps": [], "sounds": []}
}
```

`render_mode` ist `nearest` (Pixel-Art, Standard für ein neues Projekt) oder
`linear` (glatte Skalierung, für detailreiche Bilder); fehlt es: `linear`. Bei
`linear` gibt die Engine den transparenten Pixeln jedes Bildes die Farbe
ihres sichtbaren Nachbarn: kein dunkler Saum um die Sprites und keine Fuge
zwischen benachbarten Kacheln, wenn der Zoom nicht ganzzahlig ist.
`view` (optional) hält die beim Erstellen gewählte Ansicht fest: `orthogonal`
(Standard) oder `isometric`; TileMapEd schlägt sie für neue Karten vor.
Die erste Szene in `scenes` lädt das Spiel. `transition` regelt die
Überblendung beim Szenenwechsel (siehe
[Szenenübergänge](moteur.md#transitions-de-scene)); fehlt es, sind es 0,3 s
nach Schwarz.

Der optionale Abschnitt `input` regelt die [Steuerung](moteur.md#commandes):
Er ändert die Tasten der Engine-Aktionen oder fügt neue hinzu.

```json
"input": {
  "dash": {"keys": ["LSHIFT"], "buttons": ["b"], "label": "Foncer"},
  "attack": {"keys": ["K"]}
}
```

## Die Szenen `.scene` {#les-scenes-scene}

JSON: Name, Größe, Hintergrundfarbe und Baum der Entitäten. Jede Entität hat
eine stabile Kennung (`uid`), einen Namen, Flags (sichtbar, gesperrt),
Komponenten (`type_id` + Eigenschaften) und Kinder.

Dateipfade (Bild eines Sprites…) sind **relativ zum Hauptordner des
Projekts**, wenn die Datei im Projekt liegt: `assets/sprites/spieler.png`.

## Die Karten `.tmj` {#les-cartes-tmj}

Das JSON-Format von [Tiled](https://doc.mapeditor.org/en/latest/reference/json-map-format/),
lesbar von Tiled und den meisten Engines. Die Pfade der Tilesets sind
**relativ zur Kartendatei** (`../tilesets/village.png`).

Die Komponente *Tilemap-Renderer* einer Szene liest `.tmj`-Dateien, die
`.json`-Dateien von Tiled und das native Format `.omap`.

## Die Sprites {#les-sprites}

SpritEd speichert PNG-Dateien: ein Bild oder ein Spritesheet für ein
animiertes Sprite (siehe das [Tutorial](../tutoriels/sprite-dans-une-scene.md)).
Es exportiert auch GIFs und PNG-Spritesheets. Das Modell kennt außerdem ein
natives Format `.osprite` (Ebenen und Animation), das der Editor noch nicht
verwendet.

## Die Menüs `menus/*.json` {#les-menus-menusjson}

Optional. Jede Datei beschreibt einen Bildschirm des Spiels;
`menus/title.json`, `menus/pause.json`, `menus/options.json`,
`menus/inventory.json`, `menus/shop.json` und `menus/defeat.json` ersetzen die
Menüs der Engine. Das Format ist unter [Eigene Menüs](moteur.md#menus-a-soi)
beschrieben; ScreenEd baut sie, ohne dass man JSON schreibt.

## Die Gegenstände `items/*.json` {#les-objets-itemsjson}

Optional. Eine Datei pro Gegenstand des Spiels; der Dateiname ist die
Kennung des Gegenstands (`items/potion.json` → `potion`):

```json
{"name": "item.potion", "description": "item.potion.desc",
 "icon": "assets/items/potion.png", "stack": true, "price": 10,
 "use": [{"action": "heal", "amount": 3}], "consume": true}
```

`name` und `description` sind Texte oder Schlüssel der Sprachdateien;
`stack`: man kann mehrere davon haben; `use`: Aktionen, wenn der Spieler ihn
benutzt; `consume`: Benutzen entfernt ihn. **Spiel → Gegenstände des
Spiels…** bearbeitet sie, ohne JSON zu öffnen (siehe
[Inventar](moteur.md#inventaire)).

## Die Quests `quests/*.json` {#les-quetes-questsjson}

Optional. Eine Datei pro Quest; der Dateiname ist die Kennung der Quest
(`quests/pont.json` → `pont`):

```json
{"title": "quest.pont", "description": "quest.pont.desc",
 "steps": ["quest.pont.1", "quest.pont.2"]}
```

`title` (Pflicht), `description` und jeder Schritt von `steps` sind Texte
oder Schlüssel der Sprachdateien. **Spiel → Quests des Spiels…** bearbeitet
sie, ohne JSON zu öffnen (siehe [Questlog](moteur.md#journal-de-quetes)).

## `main.py` {#mainpy}

Einstiegspunkt des Spiels, mit dem Projekt erstellt: Es lädt das Projekt und
öffnet das Fenster der Engine. Diese Datei starten `orvyx run`, die
Schaltfläche **Spiel starten** und die erstellte ausführbare Datei.
