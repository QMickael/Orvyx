# FAQ

**CodEd's completion does not work.**
Open a project (or **File → Open folder…**): pyright only analyzes the
working folder. The status bar shows its state ("LSP ✓ pyright").

**The game does not start, or stops right away.**
Look at ScenEd's console: the game's errors appear there with their file and
line (a double-click opens them). **Game → Check the project** also reports
the project's problems (scene not found, missing image…).

**"Build Game" fails.**
Install PyInstaller: `pip install "orvyx[build]"`, then check with `orvyx doctor`.

**My layers disappeared after saving a sprite.**
For now, SpritEd saves a PNG of the displayed image, with the layers merged.

**Where are my settings?**
In the user's configuration folder (`~/.config/orvyx` on Linux):
`settings.json` and `session.json`.
