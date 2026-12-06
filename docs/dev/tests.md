# Tests et contributions

## Installer l'environnement

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pip install -r docs/requirements.txt     # pour la documentation
```

## Lancer les tests

```bash
.venv/bin/python -m pytest
```

Les tests tournent sans affichage (`QT_QPA_PLATFORM=offscreen`) et n'écrivent
jamais dans la configuration de l'utilisateur : `tests/conftest.py` redirige
réglages, session et couleurs favorites vers un dossier temporaire, simule le
démarrage de pyright (un test à part lance le vrai serveur) et détruit les
widgets après chaque test.

Le test de bout en bout de `orvyx build` (`tests/test_export.py`, marqueur
`build`) construit un vrai exécutable de la démo avec PyInstaller (environ
30 secondes) ; il est ignoré si PyInstaller ou `~/Bureau/demo_rpg` manquent.
Pour le sauter : `.venv/bin/python -m pytest -m "not build"`.

Quelques tests veillent sur les règles du projet :

| Test | Vérifie |
|---|---|
| `test_aucune_couleur_en_dur` (par éditeur) | couleurs prises dans les rôles du thème |
| `test_i18n.py` | tous les textes extraits et traduits |
| `test_docstrings.py` | chaque élément public a une docstring |
| `test_raccourcis_*` | aucun raccourci ambigu |
| `test_le_paquet_contient_les_ressources` | le paquet pip contient ce que l'éditeur lit |

## Style

- Code vérifié par [ruff](https://docs.astral.sh/ruff/) : `.venv/bin/python -m ruff check orvyx tests`.
- Docstrings en **style Google** (`Args:`, `Returns:`, `Raises:`), textes en français.
- Commentaires et messages de commit en français.

## Documentation

```bash
mkdocs serve           # http://127.0.0.1:8000, rechargé à chaque modification
mkdocs build --strict  # construction complète, échoue au moindre avertissement
```

La référence de l'API est générée depuis les docstrings (mkdocstrings) : les
documenter suffit à la mettre à jour.
