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

1. Étape 1 avec `-target-language de -ts orvyx/editor/i18n/orvyx_de.ts`.
2. Traduire, compiler en `orvyx_de.qm`.
3. Ajouter `"de": "Deutsch"` dans `LANGUAGES` (`orvyx/editor/i18n/language.py`).
