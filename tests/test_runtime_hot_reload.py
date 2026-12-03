"""Moteur, ticket 8.5 : scripts (et fichiers de langue) rechargés à chaud."""

import json
import logging
import os
import shutil
import sys
import textwrap
from pathlib import Path

import pytest
from pyglet.window import key
from test_runtime_scripts import _engine, _objet, _projet, _tape, _tick

from orvyx.runtime.managers.scripts import WATCH_INTERVAL

DEMO = Path.home() / "Bureau" / "demo_rpg"

COMPTEUR = '''
from orvyx.runtime.script import Behaviour
from outils import CONTENU


class Compteur(Behaviour):
    VERSION = {version}

    def __init__(self, engine, entity):
        super().__init__(engine, entity)
        self.images = 0
        self.nouveau = "v{version}"

    def start(self):
        self.game["demarrages"] = self.game.get("demarrages", 0) + 1
        self.state["vu"] = True

    def update(self, dt):
        self.images += 1
        {update}

    def on_reload(self):
        self.game["rechargements"] = self.game.get("rechargements", 0) + 1

    def on_interact(self, player):
        self.say("Version {version} : " + CONTENU, speaker="")
        return True
'''


@pytest.fixture(autouse=True)
def _imports_propres(tmp_path):
    path = list(sys.path)
    yield
    sys.path[:] = path
    for name, module in list(sys.modules.items()):
        if str(getattr(module, "__file__", None) or "").startswith(str(tmp_path)):
            del sys.modules[name]


def _ecrire(path, texte):
    """Écrit ``texte`` et avance la date du fichier (même seconde, même taille…)."""
    old = path.stat().st_mtime_ns if path.exists() else 0
    path.write_text(texte, encoding="utf-8")
    later = max(path.stat().st_mtime_ns, old) + 1_000_000_000
    os.utime(path, ns=(later, later))


def _compteur(version=1, update="pass"):
    return textwrap.dedent(COMPTEUR).format(version=version, update=update)


def _attendre(engine):
    """Laisse passer un tour de surveillance."""
    _tick(engine, round(WATCH_INTERVAL * 60) + 1)


def _jeu(tmp_path):
    root = _projet(tmp_path, autres=[_objet("Coffre", 50, 75, "scripts/compteur.py")])
    _ecrire(root / "scripts" / "compteur.py", _compteur())
    engine = _engine(root)
    _tick(engine, 3)
    return root, engine


def _parler(engine):
    _tape(engine, key.RETURN)
    line = engine.dialog.line
    while engine.dialog.active:
        _tape(engine, key.RETURN)
    return line


# --- scripts ------------------------------------------------------------------------------

def test_script_modifie_recharge_en_gardant_l_etat(tmp_path):
    root, engine = _jeu(tmp_path)
    [ancien] = engine.scripts.behaviours
    assert _parler(engine) == "Version 1 : une épée"
    images = ancien.images
    reloaded = []
    engine.events.subscribe("script.reloaded", reloaded.append)

    _ecrire(root / "scripts" / "compteur.py", _compteur(2))
    _attendre(engine)
    [nouveau] = engine.scripts.behaviours
    assert nouveau is not ancien and type(nouveau).VERSION == 2
    assert reloaded == [root / "scripts" / "compteur.py"]
    assert nouveau.images >= images                         # attributs repris
    assert nouveau.nouveau == "v1"                          # l'ancienne valeur l'emporte
    assert nouveau.state == {"vu": True}
    assert engine.scripts.game["demarrages"] == 1           # start() pas rappelé
    assert engine.scripts.game["rechargements"] == 1        # on_reload() appelé
    assert _parler(engine) == "Version 2 : une épée"


def test_erreur_a_la_relecture_garde_l_ancienne_version(tmp_path, caplog):
    root, engine = _jeu(tmp_path)
    [ancien] = engine.scripts.behaviours
    with caplog.at_level(logging.ERROR):
        _ecrire(root / "scripts" / "compteur.py", "def (:\n")
        _attendre(engine)
    assert "ancienne version continue" in caplog.text
    assert "compteur.py" in caplog.text
    assert engine.scripts.behaviours == [ancien]
    assert _parler(engine) == "Version 1 : une épée"

    _ecrire(root / "scripts" / "compteur.py", _compteur(3))   # corrigé
    _attendre(engine)
    assert _parler(engine) == "Version 3 : une épée"


def test_script_arrete_par_une_erreur_reprend_une_fois_corrige(tmp_path, caplog):
    root, engine = _jeu(tmp_path)
    with caplog.at_level(logging.ERROR):
        _ecrire(root / "scripts" / "compteur.py", _compteur(2, update="1 / 0"))
        _attendre(engine)
    assert engine.scripts.behaviours == []                  # arrêté par l'erreur
    assert "ZeroDivisionError" in caplog.text

    _ecrire(root / "scripts" / "compteur.py", _compteur(3))
    _attendre(engine)
    [repris] = engine.scripts.behaviours
    assert type(repris).VERSION == 3
    images = repris.images
    _tick(engine, 2)
    assert repris.images == images + 2


def test_module_voisin_modifie(tmp_path):
    root, engine = _jeu(tmp_path)
    _ecrire(root / "scripts" / "outils.py", "CONTENU = 'un bouclier'\n")
    _attendre(engine)
    assert _parler(engine) == "Version 1 : un bouclier"


def test_script_casse_au_lancement_puis_corrige(tmp_path):
    root = _projet(tmp_path, autres=[_objet("Coffre", 50, 75, "scripts/compteur.py")])
    _ecrire(root / "scripts" / "compteur.py", "def (:\n")
    engine = _engine(root)
    _tick(engine)
    assert engine.scripts.behaviours == []
    _ecrire(root / "scripts" / "compteur.py", _compteur(4))
    _attendre(engine)
    [cree] = engine.scripts.behaviours
    _tick(engine)
    assert engine.scripts.game["demarrages"] == 1           # jamais démarré : start()
    assert _parler(engine) == "Version 4 : une épée"


def test_pas_de_surveillance_dans_un_jeu_exporte(tmp_path):
    root, engine = _jeu(tmp_path)
    engine.scripts.watch = False
    _ecrire(root / "scripts" / "compteur.py", _compteur(2))
    _attendre(engine)
    assert _parler(engine) == "Version 1 : une épée"


# --- fichiers de langue --------------------------------------------------------------------

def test_fichier_de_langue_relu(tmp_path, caplog):
    root = _projet(tmp_path, autres=[_objet("Garde", 50, 75, dialogue="garde")])
    engine = _engine(root)
    lang = root / "lang" / "fr.json"
    assert _parler(engine) == "Halte !"
    _ecrire(lang, json.dumps({"dialogues": {"garde": ["Qui va là ?"]}}))
    _attendre(engine)
    assert _parler(engine) == "Qui va là ?"

    with caplog.at_level(logging.WARNING):
        _ecrire(lang, '{"dialogues": {"garde": ["Pas fini')      # en cours d'écriture
        _attendre(engine)
    assert "ancienne version continue" in caplog.text
    assert _parler(engine) == "Qui va là ?"


# --- critère d'acceptation : la démo ---------------------------------------------------------

def test_demo_replique_du_coffre_modifiee_pendant_le_jeu(tmp_path):
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    engine = _engine(root)
    _tick(engine)
    _tape(engine, key.RETURN)                                   # Nouvelle partie
    coffre = next(e for e in engine.scene.all_entities() if e.name == "Coffre")
    heros = engine.entities.player.entity
    from orvyx.runtime.tree import translate
    translate(heros, coffre.x - heros.x, coffre.y + 20 - heros.y)
    _tick(engine, 2)

    script = root / "scripts" / "coffre.py"
    code = script.read_text(encoding="utf-8")
    ancien = 'self.say("coffre.vide", speaker="")'
    assert ancien in code
    _parler(engine)                                             # ouvert
    _ecrire(script, code.replace(ancien, 'self.say("Il n\'y a plus rien.", speaker="")'))
    _attendre(engine)
    _tick(engine, 30)
    assert _parler(engine) == "Il n'y a plus rien."             # sans relancer
