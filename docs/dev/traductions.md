# Traductions

L'éditeur utilise le système de traduction de Qt. Les textes sont écrits **en
anglais** dans le code, avec un contexte par éditeur (`SceneEd`, `TileMapEd`,
`SpritEd`, `CodEd`, `MainWindow`, `Components`…) :

```python
from orvyx.editor.i18n import translate, QT_TRANSLATE_NOOP

QLabel(translate("TileMapEd", "Add layer"))                  # traduit tout de suite
TOOLS = {"pencil": QT_TRANSLATE_NOOP("TileMapEd", "Pencil")}  # marqué, traduit plus tard
translate("CodEd", "File {name} is not saved").format(name=n) # variables : .format() après
```

!!! warning "Pièges de `lupdate`"
    Il ne reconnaît `translate` et `QT_TRANSLATE_NOOP` que sous ces noms exacts
    (pas d'alias), avec un contexte et un texte **littéraux**. Sinon le texte
    est ignoré sans prévenir.

## Langues

Anglais (langue des textes du code, sans fichier), français (`orvyx_fr`),
allemand (`orvyx_de`), espagnol (`orvyx_es`) et italien (`orvyx_it`). Ton :
« Sie » en allemand, « tú » en espagnol, « tu » en italien. Au premier
lancement, l'éditeur prend la langue du système (`system_language()` dans
`orvyx/editor/backend/settings.py`), sinon l'anglais.

Les textes que le moteur affiche dans les jeux (menus, options, noms des
touches) sont dans `orvyx/runtime/texts.py` (`BUILTIN_TEXTS`), une entrée par
langue.

## Mettre à jour les traductions

```bash
# 1. Extraire les textes du code (garde les traductions existantes)
.venv/bin/pyside6-lupdate $(git ls-files 'orvyx/*.py') \
    -source-language en -target-language fr -no-obsolete \
    -ts orvyx/editor/i18n/orvyx_fr.ts
# 2. Traduire (application graphique)
.venv/bin/pyside6-linguist orvyx/editor/i18n/orvyx_fr.ts
# 3. Compiler le fichier chargé par l'éditeur
.venv/bin/pyside6-lrelease orvyx/editor/i18n/orvyx_fr.ts -qm orvyx/editor/i18n/orvyx_fr.qm
```

Refaire les trois étapes pour chaque langue (`de`, `es`, `it`).

`tests/test_i18n.py` échoue si un texte du code n'est pas traduit ou si le
`.qm` n'a pas été recompilé.

## Ajouter une langue

Par exemple le portugais :

1. Étape 1 avec `-target-language pt -ts orvyx/editor/i18n/orvyx_pt.ts`.
2. Traduire, compiler en `orvyx_pt.qm`.
3. Ajouter `"pt": "Português"` dans `LANGUAGES` (`orvyx/editor/i18n/language.py`).
4. Ajouter l'entrée `"pt"` de `BUILTIN_TEXTS` (`orvyx/runtime/texts.py`).
5. Pour la documentation : la langue dans `mkdocs.yml` (extension `i18n`) et
   les pages `*.pt.md` à côté des pages françaises.

## La documentation

Le site est écrit en français (`page.md`) et traduit page par page
(`page.en.md`, `page.de.md`, `page.es.md`, `page.it.md`), grâce à
[mkdocs-static-i18n](https://ultrabug.github.io/mkdocs-static-i18n/). Une page
non traduite s'affiche en français. Les titres du menu se traduisent dans
`mkdocs.yml` (`nav_translations`). Les captures d'écran sont partagées par
toutes les langues, et la référence de l'API reprend les docstrings du code,
en français.
