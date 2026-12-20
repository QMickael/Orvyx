# A tile map

**TileMapEd** draws maps made of tiles, in the JSON format of
[Tiled](https://www.mapeditor.org/) (`.tmj`): a map created in Orvyx opens in
Tiled, and the other way round.

## 1. Create the map {#1-creer-la-carte}

1. Open **TileMapEd**.
2. **File → New map…** (++ctrl+n++): width and height in tiles, size of a
   tile in pixels (suggested from the "Tile size" setting).

## 2. Add a tileset {#2-ajouter-un-jeu-de-tuiles}

A tileset is an image cut into cells. In the **Tilesets** panel, the **+**
button imports a PNG image; its tiles appear in the panel.

Click a tile to choose it. By dragging over several tiles, you choose a
**pattern** to place in one go with the **Stamp** (++t++).

## 3. Draw {#3-dessiner}

| Tool | Shortcut | Effect |
|---|---|---|
| Pencil | ++b++ | places the chosen tile |
| Eraser | ++e++ | erases |
| Fill | ++f++ | fills the contiguous area |
| Selection | ++s++ | rectangular selection |
| Eyedropper | ++i++ | picks the tile under the cursor |
| Stamp | ++t++ | places the chosen pattern |

To move around the map: middle click, or ++space++ + left click. The mouse
wheel zooms around the cursor; ++g++ shows or hides the grid.

## 4. Layers {#4-les-calques}

The **Layers** panel stacks them: tile layers, object layers (areas, points)
and image layers. Each layer has its visibility, its lock and its opacity; a
double-click renames it, a right click duplicates or deletes it. The tools
draw on the active layer.

## 4 bis. Walls, doors and areas: objects {#4-bis-murs-portes-et-zones-les-objets}

Object layers are not drawn in the game: they tell the engine where the walls
are (layer named "Collisions") and the areas (the other layers). Add an
object layer (**+** in the Layers panel), then:

| Tool | Shortcut | Gesture |
|---|---|---|
| Rectangle, ellipse object | ++r++, ++c++ | drag; one click = one tile |
| Point object | ++p++ | click (in the middle of the tile) |
| Polygon object | ++o++ | one click per vertex; double-click or ++enter++ to finish |
| Object selection | ++v++ | click to choose, drag to move |

With the selection: the corner squares resize, the circle above rotates the
object around its center (++shift++: by 15°), ++delete++ deletes it, the
arrow keys nudge it by one pixel (++shift++: by one tile). Objects snap to the
grid (magnet button; hold ++ctrl++: without).

The **Object** panel shows the name, position, size, rotation and
**properties** of the chosen object. The **+** in its header offers the ones
the engine reads:

- `cible` and `arrivee`: a **door** (destination scene, name of the object
  where the player appears);
- `dialogue`: a sign read with the Action key;
- `particules` (and `debit`): an effect, for example `fumée` (smoke) on a
  chimney;
- `meteo` (and `intensite`, `fondu`): an area that changes the weather when
  the player enters it, for example `pluie` (rain) at the edge of a forest;
- `action` and `action_sortie`: actions when the player enters and leaves;
  `graphe`: the same with a LogicEd node graph (`enter` and `exit` events).

"Other property…" adds a free one, which your scripts can read.

!!! note
    Property names and values are the engine's keywords: they are written
    as they are, whatever the language of the editor.

## 5. Save and export {#5-enregistrer-et-exporter}

- **File → Save** (++ctrl+s++) / **Save as…** (++ctrl+shift+s++): a `.tmj`
  file, for example in `assets/tilemaps/`;
- **File → Export**: a PNG image of the map, or JSON.

**Map → Resize…** changes the size of the map (tiles outside the new size are
lost).

## 6. Place the map in a scene {#6-placer-la-carte-dans-une-scene}

In ScenEd, add an entity, then the **Tilemap renderer** component in the
inspector; choose the `.tmj` file (or drag it from the Project panel onto the
field). The map appears in the view, **top-left corner on the entity's
position**, at the Transform's scale, behind the other entities. It updates
when you save it in TileMapEd.

Only tile and image layers are drawn: object layers (collisions, events) are
not visible in the game.

!!! tip
    Lock the map's entity (padlock in the hierarchy): a click in the view
    will then select the entities placed on it, not the map.
