# Formato di un progetto

Un progetto Orvyx è una cartella; nessun file è nascosto o binario, tutto si
può versionare con git.

## Il manifesto `.orvyx` {#le-manifeste-orvyx}

File JSON nella radice, con il nome del progetto:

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

`render_mode` vale `nearest` (pixel art, predefinito per un nuovo progetto) o
`linear` (ridimensionamento morbido, per immagini dettagliate); se assente:
`linear`. In `linear`, il motore dà ai pixel trasparenti di ogni immagine il
colore del loro vicino visibile: niente bordo scuro attorno agli sprite né
giunture tra tessere adiacenti quando lo zoom non è intero.
`view` (facoltativo) ricorda la vista scelta alla creazione: `orthogonal`
(predefinita) o `isometric`; TileMapEd la propone per le nuove mappe.
La prima scena di `scenes` è quella che carica il gioco. `transition` regola
la dissolvenza dei cambi di scena (vedi [Transizioni di
scena](moteur.md#transitions-de-scene)); se assente, è 0,3 s al nero.

La sezione facoltativa `input` regola i [comandi](moteur.md#commandes):
cambia i tasti delle azioni del motore o ne aggiunge altre.

```json
"input": {
  "dash": {"keys": ["LSHIFT"], "buttons": ["b"], "label": "Foncer"},
  "attack": {"keys": ["K"]}
}
```

## Le scene `.scene` {#les-scenes-scene}

JSON: nome, dimensione, colore di sfondo e albero delle entità. Ogni entità
ha un identificatore stabile (`uid`), un nome, dei flag (visibile, bloccata),
dei componenti (`type_id` + proprietà) e dei figli.

I percorsi dei file (immagine di uno sprite…) sono **relativi alla radice del
progetto** quando il file è nel progetto: `assets/sprites/giocatore.png`.

## Le mappe `.tmj` {#les-cartes-tmj}

Formato JSON di [Tiled](https://doc.mapeditor.org/en/latest/reference/json-map-format/),
leggibile da Tiled e dalla maggior parte dei motori. I percorsi dei tileset
sono **relativi al file della mappa** (`../tilesets/village.png`).

Il componente *Renderer della tilemap* di una scena legge i `.tmj`, i `.json`
di Tiled e il formato nativo `.omap`.

## Gli sprite {#les-sprites}

SpritEd salva dei PNG: un'immagine, oppure uno spritesheet per uno sprite
animato (vedi il [tutorial](../tutoriels/sprite-dans-une-scene.md)). Esporta
anche GIF e spritesheet PNG. Il modello conosce anche un formato nativo
`.osprite` (livelli e animazione), che l'editor non usa ancora.

## I menu `menus/*.json` {#les-menus-menusjson}

Facoltativi. Ogni file descrive una schermata del gioco; `menus/title.json`,
`menus/pause.json`, `menus/options.json`, `menus/inventory.json`,
`menus/shop.json` e `menus/defeat.json` sostituiscono i menu del motore. Il
formato è descritto in [Menu propri](moteur.md#menus-a-soi); ScreenEd li
costruisce senza scrivere JSON.

## Gli oggetti `items/*.json` {#les-objets-itemsjson}

Facoltativi. Un file per oggetto del gioco; il nome del file è
l'identificatore dell'oggetto (`items/potion.json` → `potion`):

```json
{"name": "item.potion", "description": "item.potion.desc",
 "icon": "assets/items/potion.png", "stack": true, "price": 10,
 "use": [{"action": "heal", "amount": 3}], "consume": true}
```

`name` e `description` sono testi o chiavi dei file di lingua; `stack`: se ne
possono avere più di uno; `use`: azioni quando il giocatore lo usa;
`consume`: usarlo lo toglie. **Gioco → Oggetti del gioco…** li modifica senza
aprire JSON (vedi [Inventario](moteur.md#inventaire)).

## Le missioni `quests/*.json` {#les-quetes-questsjson}

Facoltative. Un file per missione; il nome del file è l'identificatore della
missione (`quests/pont.json` → `pont`):

```json
{"title": "quest.pont", "description": "quest.pont.desc",
 "steps": ["quest.pont.1", "quest.pont.2"]}
```

`title` (obbligatorio), `description` e ogni passaggio di `steps` sono testi
o chiavi dei file di lingua. **Gioco → Missioni del gioco…** le modifica
senza aprire JSON (vedi [Diario delle missioni](moteur.md#journal-de-quetes)).

## `main.py` {#mainpy}

Punto di ingresso del gioco, creato con il progetto: carica il progetto e
apre la finestra del motore. È ciò che avviano `orvyx run`, il pulsante
**Avvia il gioco** e l'eseguibile compilato.
