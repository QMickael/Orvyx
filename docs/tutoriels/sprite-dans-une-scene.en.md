# A sprite in a scene

We draw a coin in **SpritEd**, then place it in the scene with **ScenEd**.

## 1. Draw the sprite {#1-dessiner-le-sprite}

1. Open **SpritEd** (left bar).
2. **File → New sprite…** (++ctrl+n++): choose a size (the 8×8 to 128×128
   buttons fill it in one click), the number of animation frames, and a
   transparent background.
3. Draw with the **Pencil** (++p++): left click for the main color, right
   click for the secondary color; ++x++ swaps them. **Fill** (++f++),
   **Line** (++l++), **Rectangle** (++r++) and **Circle** (++c++) are in the
   toolbar.
4. The mouse wheel zooms; **Fit to view** (++ctrl+0++) reframes the sprite.

Colors you reuse often can be stored in the **Favorite colors** panel (click
an empty square to fill it).

## 2. Save it in the project {#2-lenregistrer-dans-le-projet}

**File → Save** (++ctrl+s++) and choose `assets/sprites/coin.png` in the
project folder. After that, ++ctrl+s++ rewrites this file without asking;
**File → Save as…** (++ctrl+shift+s++) creates another one.

!!! warning "What is saved"
    Saving produces a **PNG with all layers merged**: layers are not kept. A
    single-frame sprite gives a PNG of that frame; an animated sprite gives a
    **sprite sheet** (all the frames side by side, on the same grid as the
    imported sheet if it came from one).

### Retouching an existing sheet {#retoucher-une-planche-existante}

**File → Open** opens an image as a single-frame sprite. For a sheet (for
example 3 frames × 4 directions of 16 px), **File → Import sprite sheet…**
asks for the size of a frame — guessed from the size of the sheet — and cuts
it into animation frames, from left to right then top to bottom. ++ctrl+s++
then rewrites the sheet with the same layout, and SpritEd cuts it again the
next time the editor opens.

## 3. Place it in the scene {#3-le-placer-dans-la-scene}

Open **ScenEd**. In the **Project** panel (below the hierarchy), expand
`assets/sprites`:

- **drag** `coin.png` into the view: a "coin" entity is created where you
  drop it, with a **Sprite** component that shows the image;
- or **double-click** it: the entity is created in the middle of the scene.

To change the image of an existing entity, drag a file onto the **Asset**
field of its Sprite component, in the **Inspector**, or use its "…" button.
The path is saved relative to the project (`assets/sprites/coin.png`), so the
project can be moved.

## 4. Adjust {#4-ajuster}

In the Inspector:

- **Transform**: position, rotation, scale (a 16 px coin at scale 3 measures
  48 px in the scene);
- **Sprite**: opacity and tint;
- **Add component**: collider, rigid body, script…

In the view, the **Select** tool (++q++) moves the entity; its handles resize
it (if it has a collider) or rotate it. Turn on the **magnet** to snap
positions to the grid. ++ctrl+z++ undoes.

Save the scene with ++ctrl+s++.
