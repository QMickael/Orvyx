"""``orvyx build`` : ce qui est embarqué dans l'exécutable."""

import importlib.util
import subprocess
import types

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
