# Translations

The editor uses Qt's translation system. Texts are written **in English** in
the code, with one context per editor (`SceneEd`, `TileMapEd`, `SpritEd`,
`CodEd`, `MainWindow`, `Components`…):

```python
from orvyx.editor.i18n import translate, QT_TRANSLATE_NOOP

QLabel(translate("TileMapEd", "Add layer"))                  # translated right away
TOOLS = {"pencil": QT_TRANSLATE_NOOP("TileMapEd", "Pencil")}  # marked, translated later
translate("CodEd", "File {name} is not saved").format(name=n) # variables: .format() afterwards
```

!!! warning "`lupdate` pitfalls"
    It only recognizes `translate` and `QT_TRANSLATE_NOOP` under these exact
    names (no alias), with a **literal** context and text. Otherwise the text
    is silently ignored.

## Languages {#langues}

English (the language of the texts in the code, no file), French
(`orvyx_fr`), German (`orvyx_de`), Spanish (`orvyx_es`) and Italian
(`orvyx_it`). Tone: "Sie" in German, "tú" in Spanish, "tu" in Italian. On
first launch, the editor takes the system language (`system_language()` in
`orvyx/editor/backend/settings.py`), otherwise English.

The texts the engine shows in games (menus, options, key names) are in
`orvyx/runtime/texts.py` (`BUILTIN_TEXTS`), one entry per language.

## Updating the translations {#mettre-a-jour-les-traductions}

```bash
# 1. Extract the texts from the code (keeps existing translations)
.venv/bin/pyside6-lupdate $(git ls-files 'orvyx/*.py') \
    -source-language en -target-language fr -no-obsolete \
    -ts orvyx/editor/i18n/orvyx_fr.ts
# 2. Translate (graphical application)
.venv/bin/pyside6-linguist orvyx/editor/i18n/orvyx_fr.ts
# 3. Compile the file loaded by the editor
.venv/bin/pyside6-lrelease orvyx/editor/i18n/orvyx_fr.ts -qm orvyx/editor/i18n/orvyx_fr.qm
```

Repeat the three steps for each language (`de`, `es`, `it`).

`tests/test_i18n.py` fails if a text in the code is not translated or if the
`.qm` has not been recompiled.

## Adding a language {#ajouter-une-langue}

For example Portuguese:

1. Step 1 with `-target-language pt -ts orvyx/editor/i18n/orvyx_pt.ts`.
2. Translate, compile to `orvyx_pt.qm`.
3. Add `"pt": "Português"` to `LANGUAGES` (`orvyx/editor/i18n/language.py`).
4. Add the `"pt"` entry of `BUILTIN_TEXTS` (`orvyx/runtime/texts.py`).
5. For the documentation: the language in `mkdocs.yml` (`i18n` plugin) and
   the `*.pt.md` pages next to the French pages.

## The documentation {#la-documentation}

The site is written in French (`page.md`) and translated page by page
(`page.en.md`, `page.de.md`, `page.es.md`, `page.it.md`), thanks to
[mkdocs-static-i18n](https://ultrabug.github.io/mkdocs-static-i18n/). An
untranslated page is shown in French. Menu titles are translated in
`mkdocs.yml` (`nav_translations`). Screenshots are shared by all languages,
and the API reference uses the docstrings of the code, in French.
