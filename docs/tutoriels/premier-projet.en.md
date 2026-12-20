# First project

This tutorial creates a project, takes a tour of it, and runs the game.

## 1. Create the project {#1-creer-le-projet}

Start the editor (`orvyx open`). The **project launcher** opens: it lists the
recent projects and lets you create one.

1. Click **New**.
2. Give a **Project name** (for example `adventure`) and choose its
   **Location**: the project will be created in a folder with its name.
3. Choose a **Template**:
    - **Empty**: an empty scene;
    - **Platformer**: a first playable level, with gravity: a map
      (`maps/main.tmj`: ground, bricks, a pass-through plank, spikes, a
      checkpoint flag, a door), an animated hero who runs and jumps, its
      camera, coins, a slime to stomp, a sky and hills in parallax;
    - **Top-down**: a player and a camera, without gravity;
    - **Shoot'em up**: a level that scrolls by itself (`maps/main.tmj`:
      rock, fighter paths), a ship that stays on screen and fires with the
      attack key, drones, zigzagging fighters, turrets, a weapon upgrade, a
      heart, a boss at the end, stars in parallax and the score on the HUD;
    - **Tower defense**: a road (`maps/main.tmj`), six tower spots, goblins
      and orcs arriving in three waves, two towers to build and upgrade
      (entity templates, in `prefabs/`), a flag to call the next wave, and
      lives, money and wave on the HUD;
    - **Racing**: a track (`maps/main.tmj`: road, grass, sand, mud, ice,
      tyres), the player's car and three rivals, gates to cross in order,
      three laps, a countdown, and the timer, best lap and position on the
      HUD;
    - **Strategy**: two camps, each with a town center, villagers and a
      militiaman, trees, berries, gold and stone; you gather, build and train
      an army against a computer-led opponent, with fog of war and a minimap;
    - **RPG**: like Top-down, with a non-player character.
4. Choose the **View** (Empty, Top-down, RPG and Strategy; a platformer is
   always seen from the side):
    - **Orthogonal**: square tiles, seen from the side or from above;
    - **Isometric**: diamond tiles, seen at an angle. The project gets a
      starter map (`maps/main.tmj`, 16 × 16 cells of 64 × 32), its ground and
      scenery tiles, two terrains ready to paint ("Path" and "Water", see
      [Automatic tiles](../guide/editeur.md#tuiles-automatiques)), and,
      depending on the template, the player, its camera and a character,
      ready to play. See [Isometric
      maps](../guide/moteur.md#cartes-isometriques).
      The isometric **Strategy** template plays the same game on a 40 × 26
      diamond map: buildings, units, trees and mines are drawn in
      isometric, everything counts double (sizes, speeds, ranges) and
      rendering is smoothed.
5. If needed, set the **Resolution** of the game window, the frames per
   second, gravity, and the game's languages.
6. Click **Create and open**.

!!! tip
    The launcher can be reopened at any time with **Game → Project
    Launcher…** (++ctrl+alt+o++). You can also turn it off at startup: the
    editor then reopens the last project directly.

## 2. A tour of the project {#2-le-tour-du-projet}

The project is an ordinary folder:

```text
adventure/
├── adventure.orvyx     ← the project manifest (JSON)
├── main.py             ← the game's entry point
├── scenes/
│   └── main.scene      ← the main scene
├── assets/
│   ├── sprites/
│   ├── tilemaps/
│   └── sounds/
└── scripts/
```

In the editor, the left bar gives access to the seven editors. **ScenEd**
opens on the main scene; its **Project** panel shows these folders, and so
does **CodEd**'s explorer. The details are in
[Project format](../guide/format-projet.md).

## 3. Run the game {#3-lancer-le-jeu}

Click the ▶ button in the left bar, or **Game → Run game** (++f5++). The game
opens in its own window; the same button (now ■) stops it. The game's
messages and errors appear in ScenEd's console.

## 4. Save {#4-enregistrer}

- ++ctrl+s++ saves the document of the editor shown (the scene, the map…);
- the floppy disk button in the left bar, or **Game → Save all**
  (++ctrl+alt+s++), saves every editor and the project.

When closing, the editor offers to save what is not saved, and remembers the
layout of its panels and the open files for next time.

Next: [a sprite in a scene](sprite-dans-une-scene.md).
