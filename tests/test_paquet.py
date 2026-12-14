"""Sprint 12, ticket 12.5 : le paquet publié s'installe et démarre.

Construit la wheel (``python -m build``), l'installe dans un environnement
virtuel neuf, puis lance les commandes installées depuis un dossier vide :
``orvyx --version``, ``orvyx init``, ``orvyx example`` et ``orvyx check``.
Les dépendances (PySide6, pyglet…) ne sont pas retéléchargées : le nouvel
environnement voit celles de l'environnement des tests, mais Orvyx y vient
bien de la wheel. Quelques secondes : la wheel est pure Python.
"""

import importlib.util
import os
import site
import subprocess
import sys
import venv
from pathlib import Path

import pytest

import orvyx

ROOT = Path(__file__).resolve().parents[1]


def _run(args, cwd, **kw):
    env = {k: v for k, v in os.environ.items() if k not in ("PYTHONPATH", "VIRTUAL_ENV")}
    env["QT_QPA_PLATFORM"] = "offscreen"
    result = subprocess.run(args, cwd=cwd, capture_output=True, text=True, env=env,
                            timeout=600, **kw)
    assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-3000:]
    return result.stdout


@pytest.fixture(scope="module")
def installe(tmp_path_factory):
    """(dossier de travail vide, dossier ``bin`` du venv où la wheel est installée)."""
    if importlib.util.find_spec("build") is None:
        pytest.skip("le paquet « build » n'est pas installé (pip install -e .[dev])")
    tmp = tmp_path_factory.mktemp("paquet")
    _run([sys.executable, "-m", "build", "--wheel", "-o", str(tmp / "dist"), str(ROOT)], ROOT)
    wheel = next((tmp / "dist").glob("orvyx-*.whl"))
    venv.create(tmp / "venv", with_pip=False)
    bindir = tmp / "venv" / ("Scripts" if os.name == "nt" else "bin")
    python = bindir / ("python.exe" if os.name == "nt" else "python")
    _run([sys.executable, "-m", "pip", "--python", str(python), "install", "--no-deps",
          "--no-index", str(wheel)], tmp)
    # Les dépendances : celles de l'environnement des tests, après la wheel dans sys.path.
    purelib = Path(_run([str(python), "-c", "import sysconfig; print(sysconfig.get_path('purelib'))"],
                        tmp).strip())
    (purelib / "zz_dependances_des_tests.pth").write_text(
        "\n".join(site.getsitepackages()), encoding="utf-8")
    travail = tmp / "travail"
    travail.mkdir()
    return travail, bindir, python


def test_la_wheel_installee_est_celle_du_venv(installe):
    travail, bindir, python = installe
    chemin = _run([str(python), "-c", "import orvyx; print(orvyx.__file__)"], travail).strip()
    assert Path(chemin).is_relative_to(bindir.parent), chemin
    assert (bindir / ("orvyx-editor.exe" if os.name == "nt" else "orvyx-editor")).exists()


def test_orvyx_version_et_init(installe):
    travail, bindir, _ = installe
    orvyx_cmd = str(bindir / "orvyx")
    assert _run([orvyx_cmd, "--version"], travail).strip() == f"orvyx {orvyx.__version__}"
    _run([orvyx_cmd, "init", "MonJeu", "--template", "platformer"], travail)
    assert list((travail / "MonJeu").glob("*.orvyx")) and (travail / "MonJeu" / "main.py").is_file()
    _run([orvyx_cmd, "check", str(travail / "MonJeu")], travail)


def test_les_ressources_du_paquet_sont_la(installe):
    travail, bindir, python = installe
    code = ("from pathlib import Path; import orvyx; r = Path(orvyx.__file__).parent; "
            "need = ['editor/assets/ROADMAP.md', 'editor/assets/icons/orvyx_256.png', "
            "'editor/i18n/orvyx_fr.qm', 'cli/templates/main.py.tpl']; "
            "print([n for n in need if not (r / n).is_file()]); "
            "from orvyx.core.examples import list_examples; print(len(list_examples())); "
            "import orvyx.editor.main")
    sortie = _run([str(python), "-c", code], travail).split()
    assert sortie[:2] == ["[]", "6"], sortie
    _run([str(bindir / "orvyx"), "example", "village", str(travail)], travail)
    _run([str(bindir / "orvyx"), "check", str(travail / "village")], travail)
