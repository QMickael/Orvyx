# Project format

An Orvyx project is a folder; no file is hidden or binary, everything can be
versioned with git.

## The `.orvyx` manifest {#le-manifeste-orvyx}

A JSON file at the root, named after the project:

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

`render_mode` is `nearest` (pixel art, the default for a new project) or
`linear` (smooth scaling, for detailed images); when absent: `linear`. In
`linear`, the engine gives the transparent pixels of each image the color of
their visible neighbor: no dark fringe around sprites and no seam between
adjacent tiles when the zoom is not a whole number.
`view` (optional) records the view chosen at creation: `orthogonal` (default)
or `isometric`; TileMapEd suggests it for new maps.
The first scene in `scenes` is the one the game loads. `transition` sets the
fade between scenes (see [Scene transitions](moteur.md#transitions-de-scene));
when absent, it is 0.3 s to black.

The optional `input` section sets the [controls](moteur.md#commandes): it
changes the keys of the engine's actions or adds new ones.

```json
"input": {
  "dash": {"keys": ["LSHIFT"], "buttons": ["b"], "label": "Foncer"},
  "attack": {"keys": ["K"]}
}
```

## Scenes `.scene` {#les-scenes-scene}

JSON: name, size, background color and tree of entities. Each entity has a
stable identifier (`uid`), a name, flags (visible, locked), components
(`type_id` + properties) and children.

File paths (a sprite's image…) are **relative to the project root** when the
file is in the project: `assets/sprites/player.png`.

## Maps `.tmj` {#les-cartes-tmj}

The JSON format of [Tiled](https://doc.mapeditor.org/en/latest/reference/json-map-format/),
readable by Tiled and by most engines. Tileset paths are **relative to the
map file** (`../tilesets/village.png`).

A scene's *Tilemap renderer* component reads `.tmj` files, Tiled's `.json`
files and the native `.omap` format.

## Sprites {#les-sprites}

SpritEd saves PNGs: one image, or a sheet for an animated sprite (see the
[tutorial](../tutoriels/sprite-dans-une-scene.md)). It also exports GIFs and
PNG sheets. The model also knows a native `.osprite` format (layers and
animation), which the editor does not use yet.

## Menus `menus/*.json` {#les-menus-menusjson}

Optional. Each file describes a game screen; `menus/title.json`,
`menus/pause.json`, `menus/options.json`, `menus/inventory.json`,
`menus/shop.json` and `menus/defeat.json` replace the engine's menus. The
format is described in [Your own menus](moteur.md#menus-a-soi); ScreenEd
builds them without writing JSON.

## Items `items/*.json` {#les-objets-itemsjson}

Optional. One file per game item; its file name is the item's identifier
(`items/potion.json` → `potion`):

```json
{"name": "item.potion", "description": "item.potion.desc",
 "icon": "assets/items/potion.png", "stack": true, "price": 10,
 "use": [{"action": "heal", "amount": 3}], "consume": true}
```

`name` and `description` are texts or keys of the language files; `stack`:
the player can hold several; `use`: actions when the player uses it;
`consume`: using it removes it. **Game → Game items…** edits them without
opening JSON (see [Inventory](moteur.md#inventaire)).

## Quests `quests/*.json` {#les-quetes-questsjson}

Optional. One file per quest; its file name is the quest's identifier
(`quests/pont.json` → `pont`):

```json
{"title": "quest.pont", "description": "quest.pont.desc",
 "steps": ["quest.pont.1", "quest.pont.2"]}
```

`title` (required), `description` and each step of `steps` are texts or keys
of the language files. **Game → Game quests…** edits them without opening JSON
(see [Quest log](moteur.md#journal-de-quetes)).

## `main.py` {#mainpy}

The game's entry point, created with the project: it loads the project and
opens the engine's window. It is what `orvyx run`, the **Run game** button and
the built executable start.
