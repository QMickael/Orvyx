"""``orvyx build`` : ce qui est embarqué dans l'exécutable."""

import importlib.util
import subprocess
import types
from pathlib import Path

from orvyx.cli.commands import build


def test_le_build_embarque_cartes_langues_et_scripts(tmp_path, monkeypatch):
    for dossier in ("assets", "scenes", "scripts", "maps", "lang"):
        (tmp_path / dossier).mkdir()
    (tmp_path / "main.py").write_text("")
    (tmp_path / "jeu.orvyx").write_text("{}")
    commandes = []
    monkeypatch.setattr(importlib.util, "find_spec", lambda nom: object())
    monkeypatch.setattr(subprocess, "run",
                        lambda cmd, cwd: commandes.append(cmd) or types.SimpleNamespace(returncode=0))
    monkeypatch.setattr(build.sys, "platform", "darwin")              # pas de .desktop
    build.build_cmd(str(tmp_path))
    [cmd] = commandes
    embarques = {cmd[i + 1].rsplit(":", 1)[1] for i, a in enumerate(cmd) if a == "--add-data"}
    assert embarques == {"assets", "scenes", "scripts", "maps", "lang", "."}


def _commande(tmp_path, monkeypatch) -> list[str]:
    (tmp_path / "main.py").write_text("")
    commandes = []
    monkeypatch.setattr(importlib.util, "find_spec",
                        lambda nom: None if nom == "module_absent" else object())
    monkeypatch.setattr(subprocess, "run",
                        lambda cmd, cwd: commandes.append(cmd) or types.SimpleNamespace(returncode=0))
    monkeypatch.setattr(build.sys, "platform", "darwin")
    build.build_cmd(str(tmp_path))
    return commandes[0]


def test_le_build_embarque_les_objets_et_les_quetes(tmp_path, monkeypatch):
    for dossier in ("items", "quests", "menus"):
        (tmp_path / dossier).mkdir()
    cmd = _commande(tmp_path, monkeypatch)
    embarques = {cmd[i + 1].rsplit(":", 1)[1] for i, a in enumerate(cmd) if a == "--add-data"}
    assert {"items", "quests", "menus"} <= embarques


def test_le_build_voit_orvyx_meme_installe_en_mode_editable(tmp_path, monkeypatch):
    import orvyx
    cmd = _commande(tmp_path, monkeypatch)
    paquet = Path(orvyx.__file__).resolve().parent.parent
    assert cmd[cmd.index("--paths") + 1] == str(paquet)
    collectes = {cmd[i + 1] for i, a in enumerate(cmd) if a.startswith("--collect-")}
    assert "orvyx" not in collectes                     # l'éditeur et Qt resteraient dedans
    exclus = {cmd[i + 1] for i, a in enumerate(cmd) if a == "--exclude-module"}
    assert {"orvyx.editor", "PySide6"} <= exclus


def test_le_build_embarque_les_modules_importes_par_les_scripts(tmp_path, monkeypatch, capsys):
    scripts = tmp_path / "scripts"
    (scripts / "outils").mkdir(parents=True)
    (scripts / "outils" / "__init__.py").write_text("")
    (scripts / "aide.py").write_text("X = 1\n")
    (scripts / "ia.py").write_text(
        "from __future__ import annotations\n"
        "import random, json.decoder\n"
        "from orvyx.runtime.script import Behaviour\n"
        "from . import voisin\n"
        "import aide\n"
        "from outils import truc\n"
        "def f():\n    import module_absent\n")
    (scripts / "casse.py").write_text("def (:\n")
    cmd = _commande(tmp_path, monkeypatch)
    caches = {cmd[i + 1] for i, a in enumerate(cmd) if a == "--hidden-import"}
    assert caches == {"random", "json.decoder", "orvyx.runtime.script"}
    assert "module_absent" in capsys.readouterr().out
