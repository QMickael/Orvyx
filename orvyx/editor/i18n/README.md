# Traductions de l'éditeur Orvyx

L'éditeur utilise le système de traduction de Qt. Les textes sont écrits **en anglais**
dans le code, avec un *contexte* par éditeur :

```python
from orvyx.editor.i18n import translate, QT_TRANSLATE_NOOP

QLabel(translate("TileMapEd", "Add layer"))                  # traduit tout de suite
TOOLS = {"pencil": QT_TRANSLATE_NOOP("TileMapEd", "Pencil")}  # marque le texte…
btn.setToolTip(translate("TileMapEd", TOOLS["pencil"]))       # …et le traduit plus tard
translate("CodEd", "File {name} is not saved").format(name=n) # variables : .format() après
```

Contextes : `MainWindow`, `SceneEd`, `TileMapEd`, `SpritEd`, `CodEd`, `Components`,
`Settings`, `About`. Si un même texte anglais doit être traduit de deux façons dans
le même contexte, ajouter une désambiguïsation : `translate("CodEd", "Save", "menu")`.

Dans `orvyx/core` (sans Qt), utiliser la fonction `QT_TRANSLATE_NOOP` locale de
`orvyx/core/scene.py` : elle renvoie le texte, et `lupdate` la reconnaît par son nom.

## Mettre à jour après avoir modifié des textes

Depuis la racine du dépôt :

```bash
# 1. Extraire les textes du code vers orvyx_fr.ts (garde les traductions existantes)
.venv/bin/pyside6-lupdate $(git ls-files 'orvyx/*.py') \
    -source-language en -target-language fr -no-obsolete \
    -ts orvyx/editor/i18n/orvyx_fr.ts

# 2. Traduire les nouveaux textes (application graphique)
.venv/bin/pyside6-linguist orvyx/editor/i18n/orvyx_fr.ts

# 3. Compiler le fichier chargé par l'éditeur
.venv/bin/pyside6-lrelease orvyx/editor/i18n/orvyx_fr.ts -qm orvyx/editor/i18n/orvyx_fr.qm
```

Le test `tests/test_i18n.py` échoue si un texte du code n'est pas traduit ou si le
`.qm` n'a pas été recompilé.

## Ajouter une langue

1. Lancer l'étape 1 avec `-target-language de -ts orvyx/editor/i18n/orvyx_de.ts`.
2. Traduire, compiler en `orvyx_de.qm`.
3. Ajouter `"de": "Deutsch"` dans `LANGUAGES` (`orvyx/editor/i18n/i18n.py`).

Les textes de Qt lui-même (boutons standard, menus contextuels) sont traduits
automatiquement grâce aux fichiers `qtbase_<langue>.qm` fournis par PySide6.
