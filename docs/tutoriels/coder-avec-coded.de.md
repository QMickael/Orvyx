# Programmieren mit CodEd

**CodEd** ist der Code-Editor des Orvyx-Editors, ausgelegt für Python.

## Der Explorer {#lexplorateur}

Links zeigt der **Explorer** den Ordner des geöffneten Projekts. Ein Klick
öffnet eine Datei; ein Rechtsklick erstellt eine Datei oder einen Ordner,
benennt um, löscht oder kopiert den Pfad. Geöffnete Dateien sind
hervorgehoben.

Ohne Projekt können Sie mit **Datei → Ordner öffnen…** (++ctrl+k++, dann
++ctrl+o++) an einem beliebigen Ordner arbeiten; **Ordner schließen** kehrt
zum Projekt zurück.

## Code schreiben {#ecrire-du-code}

CodEd stützt sich auf [pyright](https://github.com/microsoft/pyright), das
den Arbeitsordner analysiert (sein Zustand steht in der Statusleiste:
„LSP ✓ pyright“):

- **Vervollständigung** beim Tippen;
- **Fehler** unterstrichen, mit der Meldung beim Überfahren;
- **Hilfe beim Überfahren** eines Namens;
- **Zur Definition springen**: ++f12++.

Der Editor schließt Klammern und Anführungszeichen automatisch, kommentiert
die Auswahl ein oder aus (++ctrl+slash++) und rückt mit ++tab++ /
++shift+tab++ ein.

## Suchen, formatieren {#rechercher-formater}

- ++ctrl+f++: suchen und ersetzen (Groß-/Kleinschreibung, reguläre
  Ausdrücke);
- ++ctrl+shift+f++: die Datei mit [ruff](https://docs.astral.sh/ruff/)
  formatieren (geschieht auch bei jedem Speichern).

## Die Dateistruktur {#la-structure-du-fichier}

Der Bereich **Dateistruktur** (++ctrl+shift+o++) listet die Klassen,
Funktionen, Methoden und Konstanten der angezeigten Datei auf; ein Klick
setzt den Cursor dorthin.
