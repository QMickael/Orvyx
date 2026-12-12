"""Ticket 5.1 : chaque module, classe, méthode et fonction publique a une docstring.

Style Google (``Args:``, ``Returns:``, ``Raises:``, voir ``pyproject.toml``),
textes en français. Les ``__init__`` sont documentés dans la docstring de la
classe (convention Google), les méthodes magiques en sont dispensées.
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent


def test_tout_le_code_est_documente():
    if shutil.which("ruff") is None and subprocess.run(
            [sys.executable, "-m", "ruff", "--version"], capture_output=True).returncode != 0:
        pytest.skip("ruff introuvable")
    r = subprocess.run([sys.executable, "-m", "ruff", "check", "orvyx", "--select", "D1",
                        "--ignore", "D105,D107", "--output-format", "json", "-q",
                        "--extend-exclude", "orvyx/examples"],     # jeux d'exemple, pas le moteur
                       cwd=RACINE, capture_output=True, text=True)
    manquants = [f"{Path(e['filename']).relative_to(RACINE)}:{e['location']['row']} {e['code']}"
                 for e in json.loads(r.stdout or "[]")]
    assert manquants == []
