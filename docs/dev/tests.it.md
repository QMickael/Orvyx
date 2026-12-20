# Test e contributi

## Preparare l'ambiente {#installer-lenvironnement}

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pip install -r docs/requirements.txt     # per la documentazione
```

## Eseguire i test {#lancer-les-tests}

```bash
.venv/bin/python -m pytest
```

I test girano senza schermo (`QT_QPA_PLATFORM=offscreen`) e non scrivono mai
nella configurazione dell'utente: `tests/conftest.py` reindirizza
impostazioni, sessione e colori preferiti in una cartella temporanea, simula
l'avvio di pyright (un test a parte avvia il vero server) e distrugge i
widget dopo ogni test.

Il test end-to-end di `orvyx build` (`tests/test_export.py`, marcatore
`build`) costruisce un vero eseguibile della demo con PyInstaller (circa 30
secondi); viene saltato se mancano PyInstaller o `~/Bureau/demo_rpg`. Per
saltarlo: `.venv/bin/python -m pytest -m "not build"`.

Alcuni test vigilano sulle regole del progetto:

| Test | Verifica |
|---|---|
| `test_aucune_couleur_en_dur` (per editor) | colori presi dai ruoli del tema |
| `test_i18n.py` | tutti i testi estratti e tradotti |
| `test_docstrings.py` | ogni elemento pubblico ha una docstring |
| `test_raccourcis_*` | nessuna scorciatoia ambigua |
| `test_le_paquet_contient_les_ressources` | il pacchetto pip contiene ciò che l'editor legge |

## Stile {#style}

- Codice verificato con [ruff](https://docs.astral.sh/ruff/): `.venv/bin/python -m ruff check orvyx tests`.
- Docstring in **stile Google** (`Args:`, `Returns:`, `Raises:`), testi in francese.
- Commenti e messaggi di commit in francese.

## Documentazione {#documentation}

```bash
mkdocs serve           # http://127.0.0.1:8000, ricaricato a ogni modifica
mkdocs build --strict  # costruzione completa, fallisce al minimo avviso
```

Il riferimento dell'API è generato dalle docstring (mkdocstrings): basta
documentarle per aggiornarlo.
