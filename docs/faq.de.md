# FAQ

**Die Vervollständigung von CodEd funktioniert nicht.**
Öffnen Sie ein Projekt (oder **Datei → Ordner öffnen…**): pyright analysiert
nur den Arbeitsordner. Die Statusleiste zeigt seinen Zustand an
(„LSP ✓ pyright“).

**Das Spiel startet nicht oder hält sofort an.**
Schauen Sie in die Konsole von ScenEd: Die Fehler des Spiels erscheinen dort
mit Datei und Zeile (ein Doppelklick öffnet sie). **Spiel → Projekt prüfen**
meldet außerdem die Probleme des Projekts (Szene nicht gefunden, fehlendes
Bild…).

**„Spiel erstellen“ schlägt fehl.**
Installieren Sie PyInstaller: `pip install "orvyx[build]"`, und prüfen Sie
dann mit `orvyx doctor`.

**Meine Ebenen sind nach dem Speichern eines Sprites verschwunden.**
SpritEd speichert vorerst ein PNG des angezeigten Bildes, mit
zusammengeführten Ebenen.

**Wo sind meine Einstellungen?**
Im Konfigurationsordner des Benutzers (`~/.config/orvyx` unter Linux):
`settings.json` und `session.json`.
