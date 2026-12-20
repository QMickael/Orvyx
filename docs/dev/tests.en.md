# Tests and contributions

## Setting up the environment {#installer-lenvironnement}

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pip install -r docs/requirements.txt     # for the documentation
```

## Running the tests {#lancer-les-tests}

```bash
.venv/bin/python -m pytest
```

The tests run without a display (`QT_QPA_PLATFORM=offscreen`) and never write
to the user's configuration: `tests/conftest.py` redirects settings, session
and favorite colors to a temporary folder, simulates pyright starting (a
separate test launches the real server) and destroys widgets after each test.

The end-to-end test of `orvyx build` (`tests/test_export.py`, `build` marker)
builds a real executable of the demo with PyInstaller (about 30 seconds); it
is skipped if PyInstaller or `~/Bureau/demo_rpg` is missing. To skip it:
`.venv/bin/python -m pytest -m "not build"`.

A few tests watch over the project's rules:

| Test | Checks |
|---|---|
| `test_aucune_couleur_en_dur` (per editor) | colors taken from the theme's roles |
| `test_i18n.py` | all texts extracted and translated |
| `test_docstrings.py` | every public element has a docstring |
| `test_raccourcis_*` | no ambiguous shortcut |
| `test_le_paquet_contient_les_ressources` | the pip package contains what the editor reads |

## Style {#style}

- Code checked by [ruff](https://docs.astral.sh/ruff/): `.venv/bin/python -m ruff check orvyx tests`.
- Docstrings in **Google style** (`Args:`, `Returns:`, `Raises:`), texts in French.
- Comments and commit messages in French.

## Documentation {#documentation}

```bash
mkdocs serve           # http://127.0.0.1:8000, reloaded on every change
mkdocs build --strict  # full build, fails on the slightest warning
```

The API reference is generated from the docstrings (mkdocstrings):
documenting them is enough to update it.
