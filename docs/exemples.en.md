# Examples

Orvyx comes with eight small complete games, made without any game script:
everything goes through the project's components, maps, dialogues, quests and
menus. They are there to be played, and above all to see how a game of each
genre is built.

## Opening them {#les-ouvrir}

- **In the editor**: the project launcher → **Examples**; choose a game, then
  **Copy and open…** and a folder. The example is copied there (`village`,
  then `village 2`… if it is already there) and opened; **F5** runs it.
- **From the command line**: `orvyx example` lists the examples;
  `orvyx example village ~/games` copies "Le Village" into `~/games/village`,
  then `orvyx run ~/games/village` runs it.

The examples installed with the package (`orvyx/examples/`) are never
modified: you always work on a copy. No network needed.

## The games {#les-jeux}

| Folder | Game | Genre | What it shows |
|---|---|---|---|
| `platformer` | Hop Hop | platformer | three levels, moving platforms, spikes, slimes to stomp, coins, checkpoint flags — [details](guide/moteur.md#la-demo-hop-hop) |
| `brawler` | Baston ! | beat'em up | side scrolling, combos, guard, enemy waves in arenas, a boss with states — [details](guide/moteur.md#la-demo-baston) |
| `shmup` | Escadrille | shoot'em up | auto-scrolling, spread and aimed shots, enemies that wait for the screen, a weapon upgrade, a spiralling boss — [details](guide/moteur.md#la-demo-escadrille) |
| `tower_defense` | Les Remparts | tower defense | two maps, towers to build, upgrade and sell, waves of goblins and orcs, a flag to call the next wave — [details](guide/moteur.md#la-demo-les-remparts) |
| `racing` | Grand Prix | top-down racing | two tracks, rivals, laps, lap times and best lap, grass, mud and ice, a countdown — [details](guide/moteur.md#la-demo-grand-prix) |
| `strategy` | Deux Rives | real-time strategy | two maps, gathering, building, training, computer-led opponents, fog of war, minimap — [details](guide/moteur.md#la-demo-deux-rives) |
| `dungeon` | Le Donjon | top-down | keys and doors, levers and pressure plates, chests, a block to push, a boss — [details](guide/moteur.md#la-demo-le-donjon) |
| `village` | Le Village | isometric | a quest, a hill and stairs, tile objects sorted and faded, an interior on a staggered map, mouse control — [details](guide/moteur.md#la-demo-le-village) |

Each example is checked by the repository's tests (`tests/test_exemples.py`):
`orvyx check` without problems, a few seconds of play without a window and a
screenshot compared with a reference image; on top of that, an automatic
player finishes each game from start to end (`tests/test_demo_*.py`). The
examples are written by the repository's `tools/examples/*.py` tools.
