# Tests und Beiträge

## Die Umgebung einrichten {#installer-lenvironnement}

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pip install -r docs/requirements.txt     # für die Dokumentation
```

## Die Tests ausführen {#lancer-les-tests}

```bash
.venv/bin/python -m pytest
```

Die Tests laufen ohne Anzeige (`QT_QPA_PLATFORM=offscreen`) und schreiben nie
in die Konfiguration des Benutzers: `tests/conftest.py` leitet Einstellungen,
Sitzung und Lieblingsfarben in einen temporären Ordner um, simuliert den
Start von pyright (ein eigener Test startet den echten Server) und zerstört
die Widgets nach jedem Test.

Der End-to-End-Test von `orvyx build` (`tests/test_export.py`, Marker
`build`) erstellt mit PyInstaller eine echte ausführbare Datei der Demo (etwa
30 Sekunden); er wird übersprungen, wenn PyInstaller oder `~/Bureau/demo_rpg`
fehlt. Zum Überspringen: `.venv/bin/python -m pytest -m "not build"`.

Einige Tests wachen über die Regeln des Projekts:

| Test | Prüft |
|---|---|
| `test_aucune_couleur_en_dur` (pro Editor) | Farben stammen aus den Rollen des Designs |
| `test_i18n.py` | alle Texte extrahiert und übersetzt |
| `test_docstrings.py` | jedes öffentliche Element hat einen Docstring |
| `test_raccourcis_*` | kein mehrdeutiges Tastenkürzel |
| `test_le_paquet_contient_les_ressources` | das pip-Paket enthält, was der Editor liest |

## Stil {#style}

- Code geprüft mit [ruff](https://docs.astral.sh/ruff/): `.venv/bin/python -m ruff check orvyx tests`.
- Docstrings im **Google-Stil** (`Args:`, `Returns:`, `Raises:`), Texte auf Französisch.
- Kommentare und Commit-Nachrichten auf Französisch.

## Dokumentation {#documentation}

```bash
mkdocs serve           # http://127.0.0.1:8000, bei jeder Änderung neu geladen
mkdocs build --strict  # vollständiger Build, schlägt bei der kleinsten Warnung fehl
```

Die API-Referenz wird aus den Docstrings erzeugt (mkdocstrings): Es genügt,
sie zu dokumentieren, um sie zu aktualisieren.
