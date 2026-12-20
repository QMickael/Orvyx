# Übersetzungen

Der Editor nutzt das Übersetzungssystem von Qt. Die Texte stehen **auf
Englisch** im Code, mit einem Kontext pro Editor (`SceneEd`, `TileMapEd`,
`SpritEd`, `CodEd`, `MainWindow`, `Components`…):

```python
from orvyx.editor.i18n import translate, QT_TRANSLATE_NOOP

QLabel(translate("TileMapEd", "Add layer"))                  # sofort übersetzt
TOOLS = {"pencil": QT_TRANSLATE_NOOP("TileMapEd", "Pencil")}  # markiert, später übersetzt
translate("CodEd", "File {name} is not saved").format(name=n) # Variablen: .format() danach
```

!!! warning "Fallstricke von `lupdate`"
    Es erkennt `translate` und `QT_TRANSLATE_NOOP` nur unter genau diesen
    Namen (kein Alias), mit **wörtlichem** Kontext und Text. Sonst wird der
    Text stillschweigend übergangen.

## Sprachen {#langues}

Englisch (Sprache der Texte im Code, ohne Datei), Französisch (`orvyx_fr`),
Deutsch (`orvyx_de`), Spanisch (`orvyx_es`) und Italienisch (`orvyx_it`).
Anrede: „Sie“ auf Deutsch, „tú“ auf Spanisch, „tu“ auf Italienisch. Beim
ersten Start übernimmt der Editor die Systemsprache (`system_language()` in
`orvyx/editor/backend/settings.py`), sonst Englisch.

Die Texte, die die Engine in Spielen anzeigt (Menüs, Optionen, Tastennamen),
stehen in `orvyx/runtime/texts.py` (`BUILTIN_TEXTS`), ein Eintrag pro
Sprache.

## Die Übersetzungen aktualisieren {#mettre-a-jour-les-traductions}

```bash
# 1. Die Texte aus dem Code extrahieren (vorhandene Übersetzungen bleiben)
.venv/bin/pyside6-lupdate $(git ls-files 'orvyx/*.py') \
    -source-language en -target-language fr -no-obsolete \
    -ts orvyx/editor/i18n/orvyx_fr.ts
# 2. Übersetzen (grafische Anwendung)
.venv/bin/pyside6-linguist orvyx/editor/i18n/orvyx_fr.ts
# 3. Die vom Editor geladene Datei kompilieren
.venv/bin/pyside6-lrelease orvyx/editor/i18n/orvyx_fr.ts -qm orvyx/editor/i18n/orvyx_fr.qm
```

Die drei Schritte für jede Sprache wiederholen (`de`, `es`, `it`).

`tests/test_i18n.py` schlägt fehl, wenn ein Text im Code nicht übersetzt ist
oder die `.qm`-Datei nicht neu kompiliert wurde.

## Eine Sprache hinzufügen {#ajouter-une-langue}

Zum Beispiel Portugiesisch:

1. Schritt 1 mit `-target-language pt -ts orvyx/editor/i18n/orvyx_pt.ts`.
2. Übersetzen, nach `orvyx_pt.qm` kompilieren.
3. `"pt": "Português"` zu `LANGUAGES` hinzufügen (`orvyx/editor/i18n/language.py`).
4. Den Eintrag `"pt"` in `BUILTIN_TEXTS` hinzufügen (`orvyx/runtime/texts.py`).
5. Für die Dokumentation: die Sprache in `mkdocs.yml` (Erweiterung `i18n`)
   und die Seiten `*.pt.md` neben den französischen Seiten.

## Die Dokumentation {#la-documentation}

Die Website ist auf Französisch geschrieben (`page.md`) und Seite für Seite
übersetzt (`page.en.md`, `page.de.md`, `page.es.md`, `page.it.md`), dank
[mkdocs-static-i18n](https://ultrabug.github.io/mkdocs-static-i18n/). Eine
nicht übersetzte Seite wird auf Französisch angezeigt. Die Menütitel werden in
`mkdocs.yml` übersetzt (`nav_translations`). Die Bildschirmfotos teilen sich
alle Sprachen, und die API-Referenz übernimmt die Docstrings des Codes, auf
Französisch.
