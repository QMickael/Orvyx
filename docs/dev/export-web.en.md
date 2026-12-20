# Study: exporting a game for the browser

*Study for ticket 11.7 (December 2026). It describes the state of the tools
at that date: to be reviewed before starting the work.*

## In short {#en-bref}

**Yes, web export is worth it, with pyglet 3 and Pyodide.** It is the only
route that keeps a single engine: the game running in the browser is the same
code as the one in `orvyx run` and `orvyx build`. The other routes require
rewriting the rendering (pygbag) or the whole engine (another rendering
engine). The recommendation is to start with **a proof-of-concept ticket** (a
new project, then the demo, in Chromium) before building the
`orvyx export --platform web` command.

## What the engine needs {#ce-que-le-moteur-demande}

Orvyx's runtime (`orvyx/runtime`, `orvyx/core`) is pure Python. Its
dependencies:

| Dependency | Role | In the browser |
|---|---|---|
| pyglet 3 | window, rendering, sound, input | built-in Pyodide backend (WebGL 2, Web Audio, browser gamepads) |
| pymunk 7 | physics | wasm wheels for Pyodide published (7.2.0) |
| Pillow | images | official Pyodide package |
| platformdirs | player data folder | not needed: browser storage instead |

The runtime starts no threads or subprocesses. It only calls OpenGL directly
in `capture.py` (a test tool, irrelevant in a browser). It draws only through
pyglet's API (sprites, shapes, texts), which avoids rewriting shaders for
WebGL.

## The routes studied {#les-voies-etudiees}

### 1. pyglet 3 in Pyodide (recommended) {#1-pyglet-3-dans-pyodide-recommandee}

pyglet 3 contains a browser backend: window `pyglet.window.emscripten`,
rendering `pyglet.graphics.api.webgl`, asynchronous loop
`pyglet.app.async_app` (paced by `requestAnimationFrame`), sound
`pyglet.media.drivers.pyodide_js`, gamepads `pyglet.input.emscripten` and
persistent storage (`pyglet.storage`, synchronized with the browser). The
version pinned by Orvyx (3.0.dev13) already has it.

**Feasibility**: good on paper. No part of the engine is incompatible.

**Known limits**:

- pyglet 3 is still a pre-release, and its documentation says browser
  support is still under development. It is only tested automatically in
  Chromium.
- Pyodide must run on the page's main thread (not in a Web Worker): a long
  computation freezes the page.
- The game loop becomes asynchronous: `launch_project` needs an `async`
  variant (no blocking `pyglet.app.run()`).
- Heavy first load: the Pyodide interpreter, pymunk, Pillow and pyglet weigh
  15 to 25 MB to download before the game starts (the browser then keeps them
  in cache).
- CPython compiled to wasm is about 2 to 3 times slower than native. The
  demo's scenes are small, but AI and physics in large scenes will need to be
  measured.
- Sound only starts after a first player gesture (a browser rule), and so
  does fullscreen: the title menu naturally takes care of it.
- The player's saves and settings must go through `pyglet.storage` instead
  of `platformdirs` (`runtime/paths.game_user_dir`).
- The project's scripts are loaded from the game files: they work if the data
  is copied into Pyodide's file system. A script that imports a module
  missing from Pyodide fails.
- Hot reloading of scripts and the editor's state file make no sense in a
  browser: they stay disabled, as in an executable.

### 2. pygbag {#2-pygbag}

pygbag packages **pygame-ce** games for the browser (SDL2 compiled to wasm).
It does not handle pyglet: Orvyx's rendering, sound and input would have to be
rewritten for pygame, then two engines maintained. **Ruled out.**

### 3. Another rendering engine {#3-un-autre-moteur-de-rendu}

Translating Orvyx projects to a web engine (Phaser, Godot exported to
HTML5…) would lose the Python scripts, and every engine feature would have to
be written twice. **Ruled out.**

## Estimated effort (route 1) {#effort-estime-voie-1}

1. **Proof of concept**: an HTML page that loads Pyodide, installs pyglet,
   pymunk and Orvyx, copies a new project into the file system and starts an
   asynchronous loop. Measure the size, the load time and the frame rate of
   the demo. *One ticket.*
2. **Engine**: asynchronous `launch_project`, player data in
   `pyglet.storage`, paths of the game data. *One ticket.*
3. **Command**: `orvyx export PROJECT --platform web` writes a standalone
   folder (`index.html`, data archive, wheels) that can be opened with a
   simple HTTP server or published (itch.io, GitHub Pages). Menu **Game →
   Export for the web** in the editor. *One ticket.*
4. **Automatic test**: the same startup test as for `orvyx build`
   (`ORVYX_SELF_TEST`, see below), run in headless Chromium. *One ticket.*

That is about four tickets, the first of which decides what follows: if
performance or size are bad on the demo, we stop there.

## Recommendation {#recommandation}

- Do the web export with **pyglet 3 + Pyodide**, starting with the proof of
  concept.
- Schedule it **after isometric** (11.12, 11.13), so that the Sprint 12 demos
  can serve as benchmark games.
- Review the pyglet pin at the same time: web support improves with every
  pre-release.

## Testing the native build {#test-du-build-natif}

Ticket 11.7 also adds the end-to-end test of `orvyx build`
(`tests/test_export.py`, `build` marker). It builds a copy of the demo, checks
the package produced (executable, `.desktop`, all the game data) then runs the
executable with `ORVYX_SELF_TEST=1`: the game starts without a visible
window, draws one frame then quits, writing
`[Orvyx] Test de démarrage réussi`. It is skipped if PyInstaller or the demo
is missing. This test found two bugs, now fixed: the `items/` and `quests/`
folders were not bundled, and an Orvyx installed in editable mode
(`pip install -e`) produced an executable that crashed at startup
(`platformdirs` missing).
