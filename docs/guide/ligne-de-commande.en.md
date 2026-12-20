# Command line

The `orvyx` command is installed with the package.

| Command | Effect |
|---|---|
| `orvyx open` | starts the editor |
| `orvyx init NAME [--template TEMPLATE]` | creates a project in the current folder (templates: `empty`, `platformer`, `top-down`, `shmup`, `tower-defense`, `racing`, `strategy`, `rpg`) — same format as the editor |
| `orvyx run PROJECT [--scene SCENE] [--scale N]` | runs a project's game; with `--scene scenes/house.scene`, directly in that scene, without the title menu; with `--scale 2`, in a window twice as large (from 1 to 4, sharp pixels) |
| `orvyx check PROJECT` | checks the project's references (scenes, images, sounds, dialogues, menus, map objects, actions, scripts) and prints the problems; exit code 1 if there is an error |
| `orvyx build PROJECT` | builds a standalone executable in `PROJECT/dist/` (PyInstaller: `pip install "orvyx[build]"`) |
| `orvyx clean PROJECT` | deletes the `build/` and `dist/` folders |
| `orvyx example [NAME [FOLDER]]` | without a name, lists the [examples](../exemples.md); with one, copies the example into `FOLDER/NAME` (current folder by default) |
| `orvyx doctor` | checks the installation |
| `orvyx version`, `orvyx --version` | shows the version |
| `orvyx export PROJECT` | not available yet (use `build`) |

`orvyx build` bundles the manifest and the `assets/`, `scenes/`,
`scripts/`, `maps/`, `lang/`, `menus/`, `items/` and `quests/` folders,
as well as the modules imported by the project's scripts; the editor and Qt
are never included. On Linux, it also writes a `.desktop` file. It exits with
code 1 on error (`main.py` absent, PyInstaller missing, build failed). In the
editor, **Game → Build Game** saves everything then runs the same build in the
background, with its output live.

To check an executable without opening a window, run it with the variable
`ORVYX_SELF_TEST=1`: the game draws one frame, writes
`[Orvyx] Test de démarrage réussi` and exits with code 0 (non-zero on error).
Export for the browser does not exist yet: see
[the study](../dev/export-web.md).

`orvyx check` does the same check as **Game → Check the project** in the
editor. Each line gives the file, the place and the problem:

```text
✖ maps/village.tmj (objet « Sortie ouest » (calque Événements)) : erreur : la porte mène à une scène absente : scenes/foret.scene

1 erreur(s), 0 avertissement(s)
```

(The command's messages are in French for now.) Warnings alone (missing
translation, AI state never reached…) do not make the command fail: you can
use it before `orvyx build`, or in continuous integration.
