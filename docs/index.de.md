# Orvyx

**Orvyx** ist eine in Python geschriebene 2D-Spiel-Engine mit einem
vollständigen Editor: Sie erstellen ein Projekt, zeichnen seine Sprites, bauen
seine Szenen und Kachelkarten, richten Dialoge, Menüs und KI ein und starten
dann das Spiel — ohne den Editor zu verlassen und oft ohne eine einzige Zeile
Code zu schreiben.

!!! warning "Alpha-Version"
    Orvyx befindet sich in Entwicklung: Formate und Einstellungen können sich
    von einer Version zur nächsten noch ändern.

## Der Editor {#lediteur}

Sieben Editoren, vereint in einem einzigen Fenster:

| Editor | Um… |
|---|---|
| **ScenEd** | Szenen zu bauen: Entitäten, Komponenten (Sprite, Collider, Kamera, KI…), Hierarchie |
| **TileMapEd** | Kachelkarten zu zeichnen, orthogonal oder isometrisch (Format kompatibel mit [Tiled](https://www.mapeditor.org/)) |
| **SpritEd** | Pixel-Art-Sprites zu zeichnen, mit Ebenen und Animation |
| **CodEd** | den Python-Code des Spiels zu schreiben (Vervollständigung, Fehler, Formatierung) |
| **LangEd** | die Texte und Dialoge des Spiels zu übersetzen |
| **ScreenEd** | die Menüs des Spiels zu gestalten (Titel, Pause, Optionen…) |
| **LogicEd** | die Logik des Spiels als Knotengraphen zu beschreiben, ohne Code |

Alle folgen dem geöffneten Projekt und teilen dasselbe Design (14 zur Auswahl,
hell und dunkel) und dieselbe Sprache (Englisch, Französisch, Deutsch,
Spanisch oder Italienisch).

## Die Engine {#le-moteur}

Die Engine führt das Spiel aus: Sie zeichnet Szenen und Karten und kümmert
sich um Physik, Kollisionen, Animationen, Beleuchtung und visuelle Effekte,
Töne, die KI der Figuren, Dialoge, Menüs, Spielstände und Controller. Dieselben
Komponenten dienen Jump'n'Runs, Action-Spielen von oben, Shoot 'em ups, Tower
Defense, Rennspielen und Echtzeitstrategie; die [Beispiele](exemples.md)
zeigen von jedem eines.

## Erste Schritte {#par-ou-commencer}

- [Orvyx installieren](installation.md)
- [Ein erstes Projekt erstellen](tutoriels/premier-projet.md)
- [Die Tastenkürzel](guide/raccourcis.md)
- Mitwirken: [die Architektur des Codes](dev/architecture.md)

## Unter der Haube {#sous-le-capot}

- Editor: [PySide6](https://doc.qt.io/qtforpython-6/) (Qt 6)
- Engine: [pyglet](https://pyglet.org/) (Fenster, Rendering) und [pymunk](https://www.pymunk.org/) (Physik)
- Code-Analyse in CodEd: [pyright](https://github.com/microsoft/pyright); Formatierung: [ruff](https://docs.astral.sh/ruff/)
