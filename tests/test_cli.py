import sys

import pytest

from orvyx.cli import main as cli_main
from orvyx.cli.parser import create_parser
from orvyx.runtime.project import Project


def run_cli(monkeypatch, *args):
    monkeypatch.setattr(sys, "argv", ["orvyx", *args])
    cli_main.main()


@pytest.mark.parametrize("template, attendu", [
    ("empty", "Empty"), ("platformer", "Platformer"),
    ("top-down", "Top-down"), ("rpg", "RPG"), ("blank", "Empty"),
])
def test_init_cree_un_projet_lisible_par_le_runtime(tmp_path, monkeypatch, template, attendu):
    monkeypatch.chdir(tmp_path)
    run_cli(monkeypatch, "init", "MonJeu", "--template", template)

    projet = Project.load("MonJeu")
    assert projet.data["template"] == attendu
    assert (tmp_path / "MonJeu" / "main.py").is_file()


def test_init_template_par_defaut():
    args = create_parser().parse_args(["init", "X"])
    assert args.template == "empty"


def test_init_template_invalide():
    with pytest.raises(SystemExit):
        create_parser().parse_args(["init", "X", "--template", "shooter"])


def test_export_non_implemente_echoue(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    with pytest.raises(SystemExit) as exc:
        run_cli(monkeypatch, "export", "MonJeu")
    assert exc.value.code == 1
    assert "pas encore implémenté" in capsys.readouterr().out
    assert not (tmp_path / "MonJeu").exists()
