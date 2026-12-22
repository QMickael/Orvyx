<div align="center">

```
 ██████╗ ██████╗ ██╗   ██╗██╗   ██╗██╗  ██╗
██╔═══██╗██╔══██╗██║   ██║╚██╗ ██╔╝╚██╗██╔╝
██║   ██║██████╔╝██║   ██║ ╚████╔╝  ╚███╔╝ 
██║   ██║██╔══██╗╚██╗ ██╔╝ ██╔██╗  ██╔██╗  
╚██████╔╝██║  ██║ ╚████╔╝ ██╔╝ ██╗██╔╝ ██╗
 ╚═════╝ ╚═╝  ╚═╝  ╚═══╝  ╚═╝  ╚═╝╚═╝  ╚═╝
```

**2D-Spiele-Engine und -Editor in Python**

[Français](https://github.com/QMickael/orvyx/blob/main/README.md) · [English](https://github.com/QMickael/orvyx/blob/main/README.en.md) · **Deutsch** · [Español](https://github.com/QMickael/orvyx/blob/main/README.es.md) · [Italiano](https://github.com/QMickael/orvyx/blob/main/README.it.md)

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![PySide6](https://img.shields.io/badge/Editor-PySide6-41CD52?style=flat-square&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![pyglet](https://img.shields.io/badge/Engine-pyglet_+_pymunk-7B2FBE?style=flat-square)](https://pyglet.org)
[![Documentation](https://img.shields.io/badge/Docs-readthedocs-8CA1AF?style=flat-square&logo=readthedocs&logoColor=white)](https://my-game-engine-with-python.readthedocs.io/fr/latest/)
[![Licence](https://img.shields.io/badge/Lizenz-MIT-22c55e?style=flat-square)](https://github.com/QMickael/orvyx/blob/main/LICENSE.md)
[![PyPI](https://img.shields.io/pypi/v/orvyx?style=flat-square&label=PyPI&color=f59e0b)](https://pypi.org/project/orvyx/)

</div>

---

## Was ist Orvyx?

Eine in Python geschriebene 2D-Spiele-Engine mit einem vollständigen Editor:
Man erstellt ein Projekt, zeichnet seine Sprites, setzt seine Szenen und
Kachelkarten zusammen, richtet Dialoge, Menüs und KI ein und startet dann das
Spiel — ohne den Editor zu verlassen und oft, ohne eine Zeile Code zu
schreiben.

![Der Editor, mit dem isometrischen Beispiel „Le Village“ in ScenEd geöffnet](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/editeur.png)

Die Engine (pyglet und pymunk) kümmert sich um Physik, Animationen,
Tiled-Karten (orthogonal, isometrisch und versetzt), Kollisionen, Kamera,
Dialoge mit Auswahl, Quests, Inventar, Laden, Menüs, Speichern, Partikel,
Wetter, Wegfindung, zustandsbasierte KI, Controller und frei belegbare
Steuerung. Das Spiel wird mit `orvyx build` zu einer eigenständigen
ausführbaren Datei.

> **Alpha-Version (0.2).** Alles oben Genannte funktioniert und ist getestet,
> aber Formate und API können sich vor 1.0 noch ändern.

## Acht Beispielspiele

Im Paket enthalten und ohne Spielskript gemacht: zu öffnen über den
Projektstarter des Editors (**Beispiele**) oder mit `orvyx example`.

| | |
|---|---|
| ![Hop Hop](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/platformer.png) **Hop Hop** — Jump'n'Run: drei Level, bewegliche Plattformen, Stacheln, Gegner zum Draufspringen | ![Baston !](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/brawler.png) **Baston !** — Beat 'em up: Kombos, Deckung, Gegnerwellen, Boss |
| ![Le Donjon](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/dungeon.png) **Le Donjon** — von oben: Schlüssel, Türen, Hebel, Schiebeblock, Boss | ![Le Village](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/village.png) **Le Village** — isometrisch: Quest, Hügel und Treppe, Innenraum als versetzte Karte |
| ![Escadrille](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/shmup.png) **Escadrille** — Shoot 'em up: automatisches Scrollen, Fächerschüsse, Spiral-Boss | ![Les Remparts](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/tower_defense.png) **Les Remparts** — Tower Defense: Türme bauen und verbessern, Wellen von Goblins und Orks |
| ![Grand Prix](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/racing.png) **Grand Prix** — Rennen von oben: Gegner, Runden und Zeiten, Gras, Schlamm und Eis | ![Deux Rives](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/strategy.png) **Deux Rives** — Echtzeitstrategie: Sammeln, Bauen, Armeen gegen den Computer, Nebel des Krieges |

## Der Editor

Sieben Editoren in einem Fenster:

| Editor | Wofür… |
|---|---|
| **ScenEd** | Szenen zusammensetzen: Entitäten, Komponenten (Sprite, Physik, Kamera, Dialog, KI…), Hierarchie |
| **TileMapEd** | Kachelkarten zeichnen (kompatibel mit [Tiled](https://www.mapeditor.org/)), automatische Kacheln, Objekte, isometrisch |
| **SpritEd** | Pixel-Art-Sprites zeichnen, mit Ebenen, Spritesheets und Animationen |
| **CodEd** | den Python-Code des Spiels schreiben: Autovervollständigung und Fehler (pyright), Formatierung (ruff), Terminal |
| **LangEd** | die Texte des Spiels übersetzen und seine Dialoge schreiben |
| **ScreenEd** | Menüs und Oberfläche des Spiels gestalten (Titel, Pause, Optionen, HUD) |
| **LogicEd** | Eingaben, Bereiche, Dialoge und KI mit Knotengraphen verbinden |

Die Editoren folgen dem geöffneten Projekt und teilen dasselbe Theme (14 zur
Auswahl, hell und dunkel) und dieselbe Sprache (Französisch, Englisch,
Deutsch, Spanisch oder Italienisch, beim ersten Start nach dem System
gewählt). Beim Start erscheint ein Projektstarter; die Sitzung (Projekt,
geöffnete Dateien, Anordnung der Bereiche) wird beim erneuten Öffnen
wiederhergestellt.

## Installation

```bash
pip install orvyx
orvyx open          # startet den Editor (oder: orvyx-editor)
orvyx doctor        # prüft die Installation
```

Python 3.10 oder neuer, unter Windows, macOS oder Linux. pyright bringt sein
eigenes Node.js mit: Sonst ist nichts zu installieren. Optionen:
`pip install "orvyx[terminal]"` (Terminal von CodEd, Linux und macOS),
`pip install "orvyx[build]"` (PyInstaller, für `orvyx build`).

## Kommandozeile

| Befehl | Wirkung |
|---|---|
| `orvyx open` | startet den Editor |
| `orvyx init NAME [--template VORLAGE]` | erstellt ein Projekt (`empty`, `platformer`, `top-down`, `shmup`, `tower-defense`, `racing`, `strategy`, `rpg`) |
| `orvyx example [NAME [ORDNER]]` | listet die Beispiele auf oder kopiert eines |
| `orvyx run PROJEKT [--scene SZENE]` | startet das Spiel |
| `orvyx check PROJEKT` | prüft die Verweise des Projekts |
| `orvyx build PROJEKT` | erstellt eine ausführbare Datei in `PROJEKT/dist/` |
| `orvyx clean PROJEKT` | löscht `build/` und `dist/` |
| `orvyx doctor` | prüft die Installation |
| `orvyx --version` | zeigt die Version an |

Die Meldungen des Befehls sind vorerst auf Französisch.

## Dokumentation

Alles steht auf **[my-game-engine-with-python.readthedocs.io](https://my-game-engine-with-python.readthedocs.io/fr/latest/de/)**,
auf Deutsch, Englisch, Französisch, Spanisch und Italienisch: Installation,
Tutorials (erstes Projekt, Sprite, Kachelkarte, Code), Editor-Handbuch,
Tastenkürzel, Projektformat, Entwicklerhandbuch und API-Referenz.

## Aufbau des Codes

```text
orvyx/
├── core/        gemeinsames Modell, ohne Qt: Projekt, Szene, Sprite, Karte, Rückgängig
├── runtime/     Spiel-Engine (pyglet + pymunk), in Managern
├── cli/         der Befehl `orvyx`
├── examples/    die acht Beispielspiele
└── editor/
    ├── app.py       OrvyxApp: die Anwendung und ihre Dienste
    ├── backend/     Einstellungen, Sitzung, Projekt, Dateien, Spielstart
    ├── commands/    Befehle (speichern, rückgängig, Spiel starten…)
    ├── i18n/        Übersetzungen (Qt)
    └── ui/          Design-System (common/), Fenster, Projektstarter, Dialoge, die 7 Editoren (tabs/)
```

`core/` hängt nicht von Qt ab: Kommandozeile, Engine und Editor lesen und
schreiben dieselben Formate mit demselben Code. Einzelheiten in [der
Architektur](https://my-game-engine-with-python.readthedocs.io/fr/latest/de/dev/architecture/).

## Mitwirken

```bash
git clone https://github.com/QMickael/orvyx
cd orvyx
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest                    # Tests (ohne Anzeige)

pip install -r docs/requirements.txt
mkdocs serve                        # Dokumentation lokal
```

Die Tests wachen auch über die Regeln des Projekts: keine fest eingetragene
Farbe (alles läuft über das Theme), übersetzte Texte, Docstrings
(Google-Stil) an jedem öffentlichen Element. Siehe [Tests und
Mitwirken](https://my-game-engine-with-python.readthedocs.io/fr/latest/de/dev/tests/). Der Code, seine
Kommentare und Docstrings sind auf Französisch geschrieben.

## Neuigkeiten

Siehe das [CHANGELOG](https://github.com/QMickael/orvyx/blob/main/CHANGELOG.md).

## Roadmap

Was fertig ist und was kommt: [ROADMAP.md](https://github.com/QMickael/orvyx/blob/main/orvyx/editor/assets/ROADMAP.md)
(auch im Editor: Hilfe → Über → Roadmap).

## Lizenz

MIT — siehe [LICENSE.md](https://github.com/QMickael/orvyx/blob/main/LICENSE.md).
