# The editor

## The window {#la-fenetre}

- **Project launcher** (at startup, or **Game → Project Launcher…**,
  Ctrl+Alt+O): recent projects, new project, open a folder, and the bundled
  [examples](../exemples.md), to copy then open.
- **Game menu**: projects (launcher, new, import, close), save all, run,
  check, game items, game quests, build and export the game, quit.
- **Settings → Preferences menu**: see [Preferences](#preferences).
- **Left bar**: the seven editors; below them, **Save all**, **Run game** /
  **Stop game** and **Build Game** (the hammer: an executable, see [the
  command line](ligne-de-commande.md)).

Each editor has its own menus, toolbar and status bar. Its **panels**
(hierarchy, layers, explorer…) can be moved, detached as windows or closed;
the editor's **View** menu reopens them. The layout is remembered from one
session to the next, as are the open files, the tab shown and the window
size.

### Choice lists {#listes-de-choix}

Fields that name something in the project offer a list instead of a name to
type: scenes, menus, sounds, dialogue and text keys, variables already used,
entities of the scene, map objects (wander area, patrol path, arrival
point). You can always type a name; the list filters as you go.

| Where | Fields |
|---|---|
| ScenEd inspector | Brain: wander area, patrol path; Dialogue: key |
| AI states | area, patrol, entry and exit actions, transition conditions |
| Actions (everywhere) | `var`, `entity`, `scene`, `spawn` (objects of the chosen scene), `path` (sounds), `key` (dialogues), `menu`, `to`, `effect`, `item`, `quest` |
| Conditions (everywhere) | variable, scene, area, item, quest |
| TileMapEd, properties | `cible`, `arrivee` (objects of the target scene), `dialogue`, `particules`, `meteo`, `graphe` |
| LogicEd, events | input actions (`pressed:dash`…), areas (`enter:Pont`) |
| ScreenEd | an element's text (text keys), actions, "Shown if" condition |

An **unknown** value is written in red, with a tooltip: a scene, a dialogue
or an object that does not exist, or a variable read by a condition while no
action or script gives it a value (the condition would always be false).
Writing a new variable (`set`) is not flagged, and a menu text is only
flagged if it looks like a key (`menu.credits`). The lists are reread when a
project file changes; LangEd and ScenEd add what is not saved yet
(dialogues, entities, maps of the open scene).

### Game items {#objets-du-jeu}

**Game → Game Items…** opens the list of items (`items/*.json`): ＋ creates
one (its identifier becomes the file name), － deletes it. For the chosen
item: name and description (a text, or a key of the language files, with its
translation below), icon (an image of the project, with its preview),
stackable, price, used up when used, and the actions when used (the same
editor as in LangEd). Every change is saved right away. See
[Inventory](moteur.md#inventaire).

### Game settings {#parametres-du-jeu}

**Game → Game Settings** opens the manifest's settings. The **Controls** tab
shows one row per action: the engine's (`move_up`, `attack`, `pause`…), then
the project's, with their keys and gamepad. ＋ adds a project action (`dash`,
`interact`…), － removes it; **Default bindings** gives an engine action its
original keys back. For the chosen action:

- **Name shown to the player**: the one on the "Controls" page of the options
  (a text, or a key of the language files);
- **Keys**: **Add a key…** waits for you to press the wanted key (Esc
  cancels); **Remove the key** removes the chosen one;
- **Gamepad**: the buttons and axes (directions of the sticks and the d-pad,
  triggers) to tick.

A key or button bound to several game actions is written in red, with the
list of conflicts below the table. "Cancel" (`cancel`) is only used in menus:
it may share a key with a game action. Every change is saved right away in
the manifest (`input` section).

### Game quests {#quetes-du-jeu}

**Game → Game Quests…** opens the list of quests (`quests/*.json`): ＋ creates
one (its identifier becomes the file name), － deletes it. For the chosen
quest: title and description (a text, or a key of the language files, with
its translation below), then the list of steps: ＋ adds a step after the
chosen one, － removes it, ↑ and ↓ move it; a double-click edits its text.
Every change is saved right away. The actions `quest_start`, `quest_step`,
`quest_done` and the conditions `quest_active`, `quest_done` are chosen in
the action editor (LangEd, ScreenEd, AI states), with the list of the
project's quests. See [Quest log](moteur.md#journal-de-quetes).

### Check the project {#verifier-le-projet}

**Game → Check the project** saves everything, then looks for broken
references, which would otherwise only show up in the game:

- a door (`cible`, `goto` action) to a missing scene, or an arrival point that
  does not exist in that scene's map;
- an image, sound, font, map or script that cannot be found (manifest,
  components, tilesets, menus);
- an unknown dialogue (Dialogue component, `dialogue` property, `dialog`
  action, a dialogue's `goto`), an unknown menu (`open_menu`), an unknown
  particle or weather effect;
- an AI wander area or patrol path not found in the scene's maps, an invalid
  AI state;
- a badly written action or condition (invalid JSON, missing setting), or an
  entity, map object, game item or quest it names that does not exist;
- an unreadable or malformed game item or quest (a quest without a title,
  steps that are not texts);
- an unreadable node graph, an invalid node, an impossible link, a loop, or a
  started graph (`graph` action) that is missing or lacks the wanted event;
- a syntax error in a script.

These are **errors**. **Warnings** rather point out something forgotten:
missing translation, AI state never reached, impossible dialogue branch, node
that no event runs, menu text that looks like an unknown key.

A double-click on a problem opens its file at the right place: the entity in
ScenEd (and the faulty state in the AI states panel), the object in
TileMapEd, the dialogue or text in LangEd, the element in ScreenEd, the node
in LogicEd, the line in CodEd. **Check again** reruns the check after fixing.
The same check exists on the command line: `orvyx check`.

## ScenEd {#scened}

Composes the game's scenes.

- **Hierarchy**: the tree of entities. By default, it **groups them by
  kind**: World (camera, map, camps, ambience), Buildings, Units, Resources,
  Characters, Objects, Others; buildings and units by camp when the scene has
  several; three or more entities with the same name followed by a number
  ("Tree 1", "Tree 2"…) are gathered, collapsed ("Tree ×120"). A group's eye
  shows or hides the whole group; right click on a group: **Select the whole
  group**. The layers button in the header switches back to **scene order**,
  where you drag and drop to change the parent or the order. A click on the
  eye or the padlock hides or locks an entity; double-click or ++f2++ to
  rename; right click to add a child, duplicate, delete.
- **View**: the scene and its entities (maps, sprites, colliders, cameras).
  Select, Move, Pan and Zoom tools; grid, magnet, display of colliders,
  cameras and names. An animated entity (Animation component) is drawn with
  its first idle frame, as the game shows it, not with its whole sheet. An
  entity without an image (music, weather, particles, group…) is a round
  **badge** with the icon of its type; badges placed at the same spot line up
  side by side. A camera shows the frame of its view, with its badge in the
  corner: it no longer hides the player it follows, and is selected by its
  badge. Each name is placed where it overlaps neither another name nor a
  badge; **View → Show all names**, unticked, only shows the name of the
  hovered entity and of the selection.

    ![The demo's village scene in ScenEd](images/scened-village.png)
- **Inspector**: the components of the selected entity — Transform, Sprite,
  Rigid body, Box or circle collider, Camera, Script, Logic (a [node
  graph](#logiced) plugged into the entity), Audio source, Tilemap renderer,
  Particles (**Preview…** button: the animated effect, adjusted with sliders,
  see [Particles](moteur.md#apercu)).
- **Project**: the project's files. Double-click a scene to open it; drag an
  image into the view to create a Sprite entity.
- **AI states** (below the view): the state machine of the selected entity's
  Brain component, as nodes (states, entry and exit actions) and links
  (transitions), in the same graph editor as [LogicEd](#logiced) (see [States
  and transitions](moteur.md#etats-et-transitions)).

Every change can be undone (++ctrl+z++) and redone (++ctrl+y++ or
++ctrl+shift+z++), in a single list for the whole scene: view, hierarchy,
inspector and AI states. Three changes made in three panels are undone in
reverse order, whatever panel the cursor is in, even in an input field. A
continuous change (dragging an entity or a state, typing a value, moving a
slider) is undone in one go. The **Edit** menu and the tooltip say what will
be undone ("Undo: Move state Patrol"); the status bar confirms what was.

### Seeing the AI {#voir-lia}

When the selected entity has a Brain, the view draws what it does:

| Drawing | Color | What |
|---|---|---|
| dashed circle | yellow | sight range (chase, flee, "sees the player" test) |
| dotted circle | red | distance at which a chase is given up |
| translucent area | green | wander area (map object); without an area, circle of the wander radius |
| numbered, linked points | accent | patrol path, in order (the patrol returns to the first) |
| dash-dot circle | orange | a transition's distance: "→ Halt: player closer than 40 px" |

With a state chosen in the "AI states" panel, only what that state does;
otherwise, everything its states do.

**In game**: while the game started from the editor (++f5++, ++shift+f5++)
runs on the open scene, the state each AI is in is surrounded by a green halo
in the panel, with "● in game": you see the guard go from "Patrol" to "Halt"
when the hero approaches. The game writes this state to a temporary file
(`ORVYX_STATUS_FILE` variable) that the editor reads back; an exported game
does not write it.

### Seeing shots {#voir-les-tirs}

When the selected entity has a Shooter (see [Shots and
scrolling](moteur.md#tirs-et-defilement)), the view draws one arrow per
projectile, starting from the muzzle (shot origin X and Y): a spread volley
is visible as is. A dotted line extends the middle arrow up to the range
(speed × lifetime). When the direction turns with each shot, the next three
shots are drawn paler and paler: the spiral can be guessed before running
the game.

The color says whom the projectiles hurt: red the player, green the enemies,
orange everyone. The label sums up the rest: when the entity shoots, the
range, "aims at its target" (the arrow then shows the direction without a
target), the rotation.

**Scene → Run from this scene** (++shift+f5++) runs the game directly in the
scene shown, without the title menu: handy to try a room without going
through the whole game. The scene is saved first if it was modified. ++f5++
always runs the game from its start.

### Console {#console}

The **Console** panel, in a tab next to the AI states, shows what the game
run with ▶ says: its `print`s, its errors and its log (level, module,
message). Errors are red, warnings orange; their number is shown on the tab
("Console (2)"). The log stays readable once the game is closed.

- The list at the top left chooses the levels shown (all, warnings and
  errors, errors only); the field next to it searches the messages.
- **Clear on run** (ticked by default) empties the console at each run;
  unticked, runs add up. The broom in the header empties it right away.
- **Double-click** on a message that mentions a file: a script error (its
  Python traceback), `scripts/coffre.py:12`… The file opens at the right
  line: a script in CodEd, a map in TileMapEd. In a traceback, the project's
  line is the one that counts (the faulty script), not the engine's.
- You also read there the errors of a script changed while the game runs
  (the old version keeps going), and the warnings of actions with what
  triggered them: "Action (zone Puits): unknown action…", "Scene change
  impossible (door Sortie)…".

The console only reads: it sends nothing to the game.

When the scene contains an **isometric map**, the view shows it as diamonds
and entities are placed **in map coordinates**: an entity has its feet on its
position, its colliders are diamonds, the grid follows the map's cells and the
magnet places entities in the middle of a cell. Entities are drawn from back
to front, as in the game, and a camera's frame stays inside the map, as in
the game.

## TileMapEd {#tilemaped}

Draws tile maps in Tiled format (`.tmj`): **Layers** panel (tiles, objects,
images), **Tilesets** panel (images cut into tiles), pencil, eraser, fill,
selection, eyedropper and stamp tools; object tools (walls, doors, areas,
points, tile objects) and an **Object** panel for their properties. See the
[tutorial](../tutoriels/carte-de-tuiles.md).

### Isometric maps {#cartes-isometriques}

**New map** offers the orientation: **Orthogonal** (square tiles),
**Isometric** (diamond tiles, twice as wide as they are tall; the project's
view is suggested by default) or **Staggered isometric** (see below). On an
isometric map, everything is done in diamonds, as in Tiled: the grid, the
hovered cell, the selection rectangle, the stamp, the eraser and the fill.
Tiles keep their size and are aligned with the bottom of their diamond: a
64 × 96 tree sticks out upwards.

Objects (walls, doors, areas, points) stay in **map space**, the game's
space: a cell there is a square with a side of one "tile height". A rectangle
is therefore drawn as a diamond, and the magnet snaps objects to cells.
Automatic tiles are painted the same way. The saved map remains an ordinary
Tiled map, which reopens as is in Tiled. **Export to PNG** gives the whole
map, including the tall tiles of the first row.

**Staggered isometric** (Tiled's *staggered*): diamonds in a staggered
pattern, a rectangular map. Everything is also done in diamonds, but objects
are in screen pixels, as in Tiled: the magnet snaps them half a cell at a
time. A staggered map made in Tiled (staggered rows or columns, even or odd)
opens and saves as is.

### Solid tiles {#tuiles-solides}

Below the **Tilesets** panel, **Solid** makes the chosen tile impassable:
just paint it, no wall to draw beneath it in the "Collisions" layer. The
percentage sets its **footprint**: 100 % blocks the whole cell (water, a
stone block), less is a centered square (a tree trunk, 40 %). Solid tiles
are marked with a colored corner in the tileset; on the map, their walls are
drawn as dotted lines (diamonds in isometric). Can be undone; it is Tiled's
`solide` tile property, which can also be set in Tiled.

**Top** sets **cliffs and high walls**: how many pixels the top of the tile
is drawn above its cell (a 44 px cliff block: 44). On screen, this top hides
the ground behind it; the engine extends the wall there, so that no unit
stands there looking as if it walked on the plateau. The extension goes
towards the top of the screen (north and west in isometric) and stops
against a neighboring cell that is just as high: a plateau made of these
tiles is only extended along its back edges. The tile also becomes solid. It
is Tiled's `falaise` tile property.

### Surfaces {#surfaces}

Next to it, the **Surface** list says what the chosen tile does to the
vehicles of a race: **Road** (nothing), **Grass** (slower), **Sand** (slower,
slides a little), **Mud** (much slower), **Ice** (slides). Tiles that have a
surface are marked with a colored corner at the bottom left. Can be undone;
these are Tiled's `vitesse` (multiplies the top speed) and `glisse` (0 to 1)
tile properties: set by hand in Tiled, the list shows **Custom** and keeps
them. What it changes in the game: see [Top-down
racing](moteur.md#course-vue-de-dessus).

### Platforms and stairs {#estrades-et-escaliers}

Right click on a tile layer, **Level…**: 0 for the ground, 1 and above for a
**platform** (each painted cell of the layer is ground at that height); the
level is shown next to the layer's name. Below **Tilesets**, **Stairs** turns
the chosen tile into stairs, which link the level of its layer to the one
above. Both can be undone, and they are Tiled's `niveau` (layer) and
`escalier` (tile) properties. What it changes in the game: see [Platforms and
stairs](moteur.md#cartes-isometriques).

### Relief {#relief}

On an isometric map, the **Relief** tool (`H`, a mountain) shapes hills: it
acts on the **corners** of the cells, and the dot shows the level of the
targeted corner.

- click: raises the corners under the brush by one level; right click:
  lowers them;
- Shift + click: flattens to the level of the first corner touched (a
  plateau);
- Ctrl + click: smooths (each corner takes the average of its neighbors).

When dragging, each corner is touched only once per brush stroke; the
neighbors follow so that the slope stays gentle (at most one level between
two neighboring corners). A brush stroke is undone in one go. TileMapEd and
ScenEd show the relief as the game does (ground tiles deformed and lit, grid
laid on the ground). What it changes in the game: see
[Relief](moteur.md#cartes-isometriques).

### Tile objects {#objets-tuiles}

The **Tile object** tool (`J`) places the tile chosen in **Tilesets** on the
active object layer, freely, outside the grid of the tile layers: a house, a
rock, a tree several tiles tall. With the magnet, the bottom of the image
snaps to the clicked cell (its front corner in isometric); without it
(Ctrl), it is placed to the pixel. You select it by clicking its image, and
move it by dragging it or with the arrow keys.

Its **footprint** is drawn as a dotted line when it is selected: it is what
sorts it with the characters in the game, and what makes its wall if its
tile is solid. In isometric, it is by default as many cells wide as the
image is tiles wide (a 128 px house: 2 × 2 cells); the `emprise` object
property sets it by hand (`3x1`). These are Tiled's tile objects, which
reopen as is in Tiled; ScenEd shows them too.

### Automatic tiles {#tuiles-automatiques}

The **Terrains** panel (a tab next to "Object") places edge and corner tiles
by itself: you paint a path, a river, and the transitions with the grass
follow.

1. Draw in the tileset a block of 4 × 4 tiles of the **16-tile template**:
   the tile in row *r*, column *c* of the block has the terrain at the
   corners of mask 4*r* + *c* (1 top left, 2 top right, 4 bottom right,
   8 bottom left). The first tile is all background, the last all terrain.
   In isometric, the corners are the diamond's vertices: top left is the top
   one, top right the right one, bottom right the bottom one and bottom left
   the left one. An isometric project already has two terrains in its
   ground, "Path" and "Water" (with a sandy shore): go straight to step 4.
   If you enlarge the tileset image, TileMapEd sees the new tiles when it
   reopens.
2. Choose the first tile of the block in **Tilesets**, then `+` in
   **Terrains**: name the set ("Path"), the background ("Grass") and the
   terrain ("Dirt").
3. So that the brush recognizes tiles already placed, choose a terrain, then
   a tile of the tileset (the map's grass), and **Chosen tile: full tile of
   this terrain**.
4. Click a terrain: the **Terrain** tool (`A`) paints it. Each painted cell
   and its neighbors get the right tile; tiles outside the set (a bridge,
   another tile) are not touched. Painting the background erases.

A **Top-down** project already has two terrains of the **"edges" template**,
"Walls" and "Water": a wall (or water) cell has all four edges of the
terrain, its neighbors a ledge on the wall's side (a shore on the water's
side). Painting "Walls" on the ground makes a one-cell wall or pillar; a
one-cell corridor stays a corridor. Full wall and full water are solid tiles.
This template's block has the tile of mask 4*r* + *c* (1 top, 2 right,
4 bottom, 8 left); the function `orvyx.core.autotile.edge_template` builds
the set.

Sets are saved in the map in Tiled's format (*wang sets*): those made in
Tiled (corners, edges, edges and corners) can also be painted in Orvyx, and
the map reopened in Tiled keeps its tiles and terrains.

## SpritEd {#sprited}

Draws pixel art: **Layers** (visibility, opacity, order), animation
**Frames** (speed in frames per second, onion skin), **Favorite colors**,
symmetry, dithering, tile grid for sheets, animated preview. Imports a PNG
sheet, cut into animation frames: in a regular grid (size of a frame), or as
**separate figures** when the frames are not aligned (each group of pixels on
the background, transparent or textured like grass, becomes a frame; they are
arranged by row, feet aligned, in a new sprite to save); exports as GIF or PNG
sheet. Image → **Make ruins…** makes the ruin of the drawn building (the
bottom of its walls, charred, on burnt ground, with debris), of the same
size, for the "Remains image" setting of the Health component. See the
[tutorial](../tutoriels/sprite-dans-une-scene.md).

### Animations {#animations}

The **Animations** panel (a tab next to "Frames") makes a sheet's animations
and saves them in a `.oanim` file, which an entity's **Animation** component
reads ("Sheet" field).

- **Sheet**: the PNG image, cut into cells; set the size of a **cell**, the
  **margin** around the grid and the **spacing** between cells. The grid is
  drawn on the sheet.
- **Animations**: `+` adds `idle`, then `walk`, then `attack` (the names the
  game plays: standing still, walking, attacking); rename them, tick **Loop**
  or not (an attack plays once).
- **Directions**: choose **Down**, **Left**, **Right** or **Up**, then click
  the cells of the sheet in order: each one becomes a frame of the animation
  for that direction. The frames of **All** are used for directions that
  have none of their own. Directions in bold have their frames.
- **Frames**: each has its **duration** (in milliseconds); **For all frames**
  gives the whole animation the same duration. The arrows change the order,
  `−` removes the chosen frame.
- **Preview**: the chosen animation plays in the chosen direction.

Undo / redo (Ctrl+Z, Ctrl+Y) applies to the panel when it has the focus. The
buttons in the title create, open and save the `.oanim`; the sheet is
recorded in it relative to the file: keep them together.

## CodEd {#coded}

Code editor with a project explorer, file outline, completion, errors and
definitions (pyright), formatting (ruff), find and replace. See the
[tutorial](../tutoriels/coder-avec-coded.md).

Highlighting and indentation depend on the file:

| File | Highlighting | Enter |
|---|---|---|
| Python (`.py`) | keywords, strings, functions, classes, comments… | keeps the indentation, one more level after `:` or an opening bracket |
| JSON (`.json`) | keys, strings, numbers, `true` / `false` / `null` | one more level after `{` or `[`; between `{}`, the closing brace moves to its own line; typing `}` or `]` at the start of a line removes a level |
| YAML (`.yml`, `.yaml`) | keys, values, lists, comments, anchors and tags | one more level after a key without a value (`nav:`), `|` or `>` |
| Markdown (`.md`) | headings, bold, italics, code, links, lists, quotes | a list continues (`- `, `1. ` → `2. `); Enter on an empty item ends the list |

In JSON and YAML, a level is the file's own (2 spaces by default); elsewhere,
the one of the **Tab size** setting. A JSON file that cannot be read is
underlined in red where the error is (a forgotten comma: at the end of the
item before it), with the message in the status bar.

### Images {#images}

An image (`.png`, `.jpg`, `.gif`, `.bmp`, `.webp`…) opened from the explorer
is shown in a tab, read-only, on a checkerboard that shows transparency. It
first fills the view (a small image is enlarged with sharp pixels: × 2,
× 3…). The **mouse wheel** zooms around the pointer, **dragging** moves the
image, **double-click** goes back to "fill the view". The status bar gives
its size and the zoom. Changed elsewhere (in SpritEd, for example), it
updates by itself. To retouch it, open it in SpritEd.

### Terminal {#terminal}

**View › Terminal** (``Ctrl+` ``, or the button on the right of the toolbar)
opens a real terminal at the bottom of CodEd: your shell, in the project
folder, with the project's virtual environment activated if it has one
(`.venv`, `venv` or `env`). Interactive programs work there as anywhere else:
`python`, `git log` and its pager, `pytest` and its colors, `vim`…

- The **+** in the header opens another terminal, in a new tab; `exit` or
  the tab's cross closes it.
- **Ctrl+Shift+C** copies the selection (made with the mouse; double-click: a
  word), **Ctrl+Shift+V** pastes. Other keys go to the program: Ctrl+C
  interrupts it, Ctrl+Z suspends it, Tab completes.
- The mouse wheel, the scroll bar and **Shift+Page Up / Down** scroll back
  through the history (5,000 lines); typing brings you back to the bottom.
- Enlarging or shrinking the panel changes the terminal's size: the program
  redraws itself at the new width.

The font is the code font (its size can differ: **Terminal text size**
setting), the colors are the theme's. The **Terminal shell** setting starts
another program than your usual shell. The terminal needs the `pyte` package
(installed with the `orvyx[terminal]` extra) and a POSIX system (Linux,
macOS); otherwise, the panel says what is missing. Terminals stop with the
editor.

## LangEd {#langed}

The game's texts and dialogues (`lang/*.json`), all languages side by side.
One column per language; the default language comes first.

- **Texts**: one row per key (a character's name, a script's text).
  Double-click a cell to fill it, the key to rename it.
- **Dialogues**: on the left the dialogues (`garde`, `ancien`…). On the
  right, at the top, the dialogue's **tree of steps**; at the bottom, its
  texts in each language, one row per text, to translate. For a dialogue
  without choices, **Add a line** (++ctrl+enter++) inserts a row after the
  chosen one, in every language.

### Dialogues with choices {#dialogues-a-choix}

The tree's bar adds, after the chosen step (or in the chosen branch or
choice):

| Button | Adds |
|---|---|
| Line | a line |
| Choice | a question and two answers; ▸ **Add a choice** adds one more |
| Condition (if / else) | a fork, with its **Then** and **Else** branches |
| Actions | actions without a line |

Move up, Move down and Remove act on the chosen step. On the right, its
settings:

- **Text** (in the default language) and **Displayed name**;
- **Condition**, chosen from a list: always, variable true or false (of the
  game or of this character), comparison (`pieces ≥ 10`), scene, area, save,
  or another condition written in JSON;
- **Actions**, chosen from the list of the engine's actions (`set`, `add`,
  `goto`, `move`…), with one field per setting;
- **End of the dialogue**, and **Then the dialogue** (continue with another
  one).

A step that can never be reached (after an end, or whose condition is always
false at that point, like "not seen" in the "seen" branch) is marked with an
alert, with the reason in a tooltip.

**Play the dialogue** (▶) reads it as the game does: you click the choices,
the log records the lines, the choices and the actions. The game's variables
are set in the table; `set`, `add` and `toggle` change them, the other
actions are only recorded. **Replay** starts again from the beginning while
keeping the variables: after a purchase, a merchant who "no longer talks"
shows nothing more. The list at the top chooses the language.

The structure is the same in every language; a new text is empty in the
other languages, and flagged as a missing translation.

**Show as a node graph** (a button in the bar) shows the same dialogue as
nodes, in [LogicEd](#logiced)'s graph editor: a **Start** node, then the
lines, the **Choices** (one output per answer, towards one node per answer
whose output leads to what follows), the **Conditions** ("true" and "false"
outputs) and the **Actions**; each step's "then" output leads to the next.
Nodes place themselves. A click chooses the step, which is set in the same
form; dragging an output to a step's input **moves** that step to that place
(after a line, at the start of a branch or of an answer's follow-up), in
every language. The language file does not change: the tree view and the
graph view are two ways of seeing the same dialogue, and switching from one
to the other changes nothing.
- **Missing translations**: an empty cell while another language has the text
  is highlighted; an incomplete dialogue has an alert icon. The status bar
  counts them, and the alert button shows only them. In the default
  language, an empty cell is not missing: the game shows the key ("Ancien").
- **Add a language** (++ctrl+n++): its code (`es`, `pt-BR`…). The file
  `lang/<code>.json` is created and the manifest updated on save.

Every change can be undone (++ctrl+z++). **Save** writes all the files;
**Reload the files** takes back those on disk (changed by hand or by another
tool). The running game rereads them by itself (see the
[engine](moteur.md)).

## ScreenEd {#screened}

The game's menus (`menus/*.json`, see [your own menus](moteur.md#menus-a-soi)),
built with the mouse.

- **Menus** (on the left): the project's, and the engine's (title, pause,
  options, marked "engine"); double-click to open one. Saving an engine menu
  creates the project file that replaces it. **New menu** (++ctrl+n++)
  creates one, for example `credits`.
- **Elements**: the palette (text, image, button, slider, check box,
  choice); double-click to add an element after the chosen one.
- **Layout area**: the menu at the game's resolution (the project's window),
  texts in the default language. A click chooses an element (on the
  background: the menu), dragging moves it; ++ctrl+1++ actual size,
  ++ctrl+0++ fit.
- **Inspector** (on the right): text, size, colors, font; a button's
  **action** and the display condition, chosen from lists (as in LangEd's
  dialogues); anchoring and position. With no element chosen: the
  background, the column and the style of the whole menu.
- **Navigation order**: the order in which up and down go through the
  elements in the game; the arrows change it.
- The status bar counts the **problems** the game would report (unknown
  action, image without a file…); the tooltip details them.

Every change can be undone (++ctrl+z++). **Preview in the game** (▶, or
++shift+f5++ when ScreenEd is shown) saves the menu and runs the game
directly on it.

## LogicEd {#logiced}

The game's logic **as nodes**, without scripts: `logic/*.graph` graphs,
built with the mouse. A graph translates into
[actions](moteur.md#actions-sans-script): it does exactly what the same list
written by hand would do, and both can be used side by side. The `graph`
action starts a graph from an area, a menu, a dialogue or a script (see
[Node graphs](moteur.md#graphes-de-nuds)).

- **Graphs** (on the left): the project's; double-click to open one. **New
  graph** (++ctrl+n++) creates one, with a `start` event.
- **Nodes**: the palette, by category (events, flow, actions, conditions),
  with a **search** (++ctrl+f++); ++enter++ adds the first node found, a
  double-click the chosen one. If a single node is chosen, the new one is
  placed to its right and linked to its first free output: you chain a
  sequence of actions from the keyboard. A right click on the background adds
  a node at that spot.
- **The graph**: dragging a node moves it; dragging from one port to another
  creates a link. **Triangle** ports are the execution order (an output leads
  to a single node), **round** ones are conditions (true or false) that you
  link to the "if" of a Condition node. A link between two different kinds
  of ports is refused. Rectangle on the background or ++ctrl++ + click:
  multiple selection; wheel: zoom; middle button, or ++space++ + drag: move
  the view; ++ctrl+0++ shows the whole graph.
- **Comment frames** (++c++): around the chosen nodes; moving a frame takes
  the nodes inside it along, its corner resizes it.
- **Inspector** (on the right): the settings of the chosen node (event;
  action and settings, with the project's lists as in LangEd; condition;
  duration; number of outputs). With no node chosen: the graph's
  **problems** (double-click: go to the node) and its **translation** into
  actions, event by event.
- An **invalid** node (unknown action, missing setting, loop…) has a red
  border and a ⚠; its tooltip says why. A node that nothing runs has a
  yellow border. [Checking the project](#verifier-le-projet) also reads the
  graphs and opens the right node.

++ctrl+c++, ++ctrl+x++, ++ctrl+v++ (in the middle of the view), ++ctrl+d++
(duplicate), ++delete++; every change can be undone (++ctrl+z++). The
clipboard holds JSON: you can paste nodes from one graph to another.

**Input and areas.** An event is of one of these kinds (inspector, or
directly in the palette):

| Kind | Name in the file | Fires |
|---|---|---|
| Named event | `start`, `ouvrir`… | `start`: when the scene loads; otherwise through the `graph` action |
| Action pressed / held / released | `pressed:dash`, `held:dash`, `released:dash` | when the player presses the input action (list of the game's controls) |
| The player enters / leaves an area | `enter`, `exit`, `enter:Pont` | without a name: the area that carries the graph; with a name: that area of the scene |

A graph is plugged into an entity with the **Logic** component of ScenEd's
inspector (its input events, named area events and `start`), or into a
TileMapEd area with the **`graphe`** property (its `enter` and `exit`
events), see [Node graphs](moteur.md#graphes-de-nuds).

**The game live.** While the game run with ++f5++ is going, each node that
runs **lights up** with a halo that fades in one second: you see the path
taken (the "true" or "false" branch, the wait…). Nothing is written in the
exported game.

## Preferences {#preferences}

**Settings → Preferences**, by section; **Save** applies everything,
**Defaults** restores those of the section shown. A tooltip explains the
settings that need it.

- **General**: projects folder, launcher at startup; **autosave** (off by
  default) every *N* minutes: changed documents that already have a file are
  saved, without any dialog (an "Untitled" file waits to be saved); **ask
  before deleting** entities and layers (otherwise, these deletions are
  undone with Ctrl+Z); **check for updates** (off by default): at most once
  a day, Orvyx asks PyPI for its latest version and announces, only once, a
  newer version with the command to install it. Nothing else is sent.
- **Interface**: language, theme, text size, **interface scale** (automatic,
  or from 100 % to 200 % for a high-density screen; applied at the next
  launch — the `QT_SCALE_FACTOR` environment variable, if set, wins).
- **Run the game**: **before running**, save everything (default), ask, or
  save nothing — the game reads the files; **check the project** first (if
  there is an error, the problems are shown instead of the game); **show the
  console** at launch; **game window size** (× 1 to × 4): the window is
  enlarged, pixels stay sharp, the game keeps its size.
- **ScenEd**: grid (display, step, color), magnet, colliders, cameras, all
  names — the same as the buttons of its toolbar, kept from one session to
  the next —, background around the scene.
- **TileMapEd**: tile size of a new map, grid and its color, objects snapped
  to the grid, tool at startup, **opacity of the other layers** (the layer
  being edited stands out).
- **SpritEd**: size of a new sprite, zoom when opening (fill the view, or
  × 1 to × 16), pixel grid and its color, transparency checkerboard (size,
  colors), number of favorite colors (10 to 40).
- **CodEd**: font and size, tabs, line numbers, highlighting, line wrap,
  visible spaces and tabs, **ruler column** (0: none), **format Python on
  save** (ruff), **Python analysis** (pyright: completion, errors,
  definitions; to turn off on a small machine), terminal shell and text size.

- **Keyboard shortcuts**: see [Keyboard shortcuts](raccourcis.md).

**Wheel zoom** (General) sets the zoom speed of ScenEd and TileMapEd. An
"Auto" color follows the theme.

## Themes and language {#themes-et-langue}

Fourteen themes (Dracula, Nord, Monokai, One Dark, GitHub, Catppuccin…): the
whole editor follows them, drawing views included. The interface exists in
English, French, German, Spanish and Italian (Settings → Language); the
change applies without restarting. On first launch, the editor takes the
system language if it is one of these, otherwise English.
