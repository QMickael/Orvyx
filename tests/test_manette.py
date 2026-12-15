"""Manette : branchée en jeu, gâchettes dosées, vibrations, boutons de la page
« Commandes », choix des entités cliquables au stick."""

import json

import pytest
from pyglet.window import key
from test_commandes import Manette, _choisir, _page_commandes
from test_runtime_dialog import _engine, _projet, _tape, _tick

from orvyx.core import controls as fmt
from orvyx.runtime.managers.input import KEYBOARD, MOUSE, PAD
from orvyx.runtime.managers.preferences import SETTINGS_FILE
from orvyx.runtime.project import Project


class Vraie(Manette):
    """Manette factice qu'on ouvre, ferme et fait vibrer."""

    def __init__(self, **etat):
        super().__init__(**etat)
        self.name = "Manette de test"
        self.ouverte = False
        self.vibrations: list[tuple] = []

    def open(self):
        self.ouverte = True

    def close(self):
        self.ouverte = False

    def rumble_play_strong(self, strength=1.0, duration=0.5):
        self.vibrations.append(("fort", strength, duration))

    def rumble_play_weak(self, strength=1.0, duration=0.5):
        self.vibrations.append(("faible", strength, duration))

    def rumble_stop_strong(self):
        self.vibrations.append(("stop",))

    def rumble_stop_weak(self):
        pass


def _ecoute(engine, nom):
    recus = []
    engine.events.subscribe(nom, lambda *args: recus.append(args))
    return recus


def _appuie(engine, manette, **etat):
    """Tient des boutons de ``manette`` pendant une image, puis les relâche."""
    for nom, valeur in etat.items():
        setattr(manette, nom, valeur)
    _tick(engine)
    for nom in etat:
        setattr(manette, nom, False)
    _tick(engine)


# --- manette branchée, débranchée ------------------------------------------------

def test_une_manette_branchee_en_jeu_est_lue(tmp_path):
    engine = _engine(_projet(tmp_path))
    branchees = _ecoute(engine, "input.pad_connected")
    manette = Vraie()
    engine.input.connect(manette)
    engine.input.connect(manette)                          # deux fois : une seule
    assert manette.ouverte and engine.input.controllers == [manette]
    assert branchees == [(manette,)]
    manette.attack = False
    manette.x = True
    _tick(engine)
    assert engine.input.pressed("attack") and engine.input.device == PAD


def test_une_manette_debranchee_met_le_jeu_en_pause(tmp_path):
    engine = _engine(_projet(tmp_path))
    manette = Vraie()
    engine.input.connect(manette)
    debranchees = _ecoute(engine, "input.pad_disconnected")
    engine.input.disconnect(manette)
    assert debranchees == [(manette,)] and not manette.ouverte
    assert engine.screens.names[-1] == "pause" and engine.paused
    engine.screens.pop()
    autre, encore = Vraie(), Vraie()                        # une autre reste : pas de pause
    engine.input.connect(autre)
    engine.input.connect(encore)
    engine.input.disconnect(autre)
    assert engine.screens.names == ["game"]


def test_dernier_appareil_utilise(tmp_path):
    engine = _engine(_projet(tmp_path))
    assert engine.input.device == KEYBOARD
    engine.input.on_mouse_motion(10, 10, 1, 1)
    assert engine.input.device == MOUSE
    engine.input.controllers.append(Manette(a=True))
    _tick(engine)
    assert engine.input.device == PAD
    engine.input.on_key_press(key.J, 0)
    assert engine.input.device == KEYBOARD


# --- gâchettes ------------------------------------------------------------------------

def test_les_gachettes_dosent_les_gaz_et_le_frein(tmp_path):
    engine = _engine(_projet(tmp_path))
    manette = Manette(righttrigger=0.6)
    engine.input.controllers.append(manette)
    _tick(engine)
    assert engine.input.driving() == (0.0, pytest.approx(0.6))
    assert engine.input.triggers() == (0.0, pytest.approx(0.6))
    manette.righttrigger, manette.lefttrigger = 0.05, 1.0       # 0,05 : ignorée
    _tick(engine)
    assert engine.input.driving() == (0.0, -1.0)
    manette.lefttrigger, manette.leftstick = 0.0, (0.5, 0.0)
    _tick(engine)
    assert engine.input.driving() == (pytest.approx(0.5), 0.0)


# --- vibrations ----------------------------------------------------------------------

def test_vibrer_et_couper_les_vibrations(tmp_path):
    root = _projet(tmp_path)
    engine = _engine(root)
    assert not engine.input.rumble()                          # pas de manette
    manette = Vraie()
    engine.input.connect(manette, announce=False)
    assert engine.actions.run([{"action": "rumble", "strength": 0.5, "duration": 0.2}])
    assert manette.vibrations == [("fort", 0.5, 0.2), ("faible", 0.5, 0.2)]
    engine.input.set_rumble(False)
    assert ("stop",) in manette.vibrations
    manette.vibrations.clear()
    assert not engine.input.rumble() and manette.vibrations == []
    fichier = Project.load(str(root)).user_dir / SETTINGS_FILE
    assert json.loads(fichier.read_text(encoding="utf-8"))["rumble"] is False
    engine.stop()
    engine = _engine(root)                                     # relu à la relance
    assert engine.input.rumble_enabled is False


def test_le_joueur_touche_fait_vibrer(tmp_path):
    engine = _engine(_projet(tmp_path))
    manette = Vraie()
    engine.input.connect(manette, announce=False)
    heros = engine.entities.player.entity
    engine.events.emit("health.hit", heros, 1, None)
    assert manette.vibrations and manette.vibrations[0][0] == "fort"
    manette.vibrations.clear()
    autre = next(e for e in engine.scene.all_entities() if e.name == "Ancien")
    engine.events.emit("health.hit", autre, 1, None)
    assert manette.vibrations == []


def test_la_case_vibrations_n_apparait_qu_avec_une_manette(tmp_path):
    engine = _engine(_projet(tmp_path))
    engine.screens.open_menu("options")
    _tick(engine)
    textes = [engine.screens.top.label(i) for i in engine.screens.top._item_index]
    assert not any(t.startswith("Vibrations") for t in textes)
    engine.screens.pop()
    engine.input.connect(Vraie(), announce=False)
    engine.screens.open_menu("options")
    _tick(engine)
    textes = [engine.screens.top.label(i) for i in engine.screens.top._item_index]
    assert "Vibrations : oui" in textes


# --- page « Commandes » ---------------------------------------------------------------

def test_la_page_commandes_montre_et_change_les_boutons(tmp_path):
    root = _projet(tmp_path)
    engine = _engine(root)
    manette = Vraie()
    engine.input.connect(manette, announce=False)
    screen = _page_commandes(engine)
    textes = [screen.label(i) for i in screen._item_index]
    assert "Attaque  :  J, C  ·  X" in textes
    _choisir(screen, "attack")
    _appuie(engine, manette, a=True)                           # A valide la ligne
    assert screen.waiting == "attack"
    assert "Appuie sur un bouton" in screen.label(screen.element_of(screen.selected))
    _appuie(engine, manette, y=True)                           # Y : inventaire, refusé
    assert screen.message == "« Y » sert déjà à : Inventaire"
    assert engine.input.controls["attack"].buttons == ["x"]
    _choisir(screen, "attack")
    _appuie(engine, manette, a=True)
    _appuie(engine, manette, leftshoulder=True)
    assert screen.waiting is None and screen.message == ""
    assert engine.input.controls["attack"].buttons == ["leftshoulder"]
    assert engine.screens.top is screen                         # LB n'a rien fait d'autre
    fichier = Project.load(str(root)).user_dir / SETTINGS_FILE
    assert json.loads(fichier.read_text(encoding="utf-8"))["controls"] == \
        {"attack": {"buttons": ["leftshoulder"], "axes": []}}


def test_start_annule_et_une_direction_garde_le_stick(tmp_path):
    engine = _engine(_projet(tmp_path))
    manette = Vraie()
    engine.input.connect(manette, announce=False)
    screen = _page_commandes(engine)
    _choisir(screen, "attack")
    _appuie(engine, manette, a=True)
    _appuie(engine, manette, start=True)
    assert screen.waiting is None and engine.input.controls["attack"].buttons == ["x"]
    # Un bouton pour « haut » garde le stick et la croix.
    assert engine.input.set_pad("move_up", "buttons", ["leftshoulder"])
    haut = engine.input.controls["move_up"]
    assert haut.buttons == ["leftshoulder"] and haut.axes == ["leftstick_up", "dpad_up"]
    assert engine.input.set_pad("move_up", "axes", ["rightstick_up"])
    assert engine.input.controls["move_up"].axes == ["rightstick_up"]
    assert not engine.input.set_pad("move_up", "buttons", ["truc"])
    assert not engine.input.set_pad("inconnue", "buttons", ["a"])


def test_le_clavier_reste_possible_pendant_l_attente(tmp_path):
    engine = _engine(_projet(tmp_path))
    engine.input.connect(Vraie(), announce=False)
    screen = _page_commandes(engine)
    _choisir(screen, "attack")
    _tape(engine, key.RETURN)
    assert "Appuie sur une touche" in screen.label(screen.element_of(screen.selected))
    _tape(engine, key.K)
    assert engine.input.key_names("attack") == ["K"] and not engine.input.capturing


# --- entités cliquables au stick ------------------------------------------------------

def _td(tmp_path):
    from test_tower_defense import _emplacement
    from test_tower_defense import _td as projet_td
    socles = [_emplacement("Gauche", 100, 100), _emplacement("Droite", 200, 100),
              _emplacement("Bas", 110, 200)]
    return projet_td(tmp_path, socles)


def test_le_stick_choisit_et_clique_les_emplacements(tmp_path):
    from test_degats_contact import _engine as engine_td
    from test_degats_contact import _tick as tick_td

    from orvyx.runtime.managers.towers import BuildScreen
    engine = engine_td(_td(tmp_path))
    assert engine.clicks.navigates()
    manette = Manette()
    engine.input.controllers.append(manette)
    focus = _ecoute(engine, "click.focused")

    def appuie(**etat):
        for nom, valeur in etat.items():
            setattr(manette, nom, valeur)
        tick_td(engine, 1 / 60)
        for nom in etat:
            setattr(manette, nom, (0.0, 0.0) if nom == "dpad" else False)
        tick_td(engine, 1 / 60)

    appuie(dpad=(1.0, 0.0))                                   # premier appui : le plus proche du centre
    premier = engine.clicks.focus
    assert premier is not None and focus[-1] == (premier,)
    gauche = next(e for e in engine.scene.all_entities() if e.name == "Gauche")
    engine.clicks.set_focus(gauche)
    appuie(dpad=(1.0, 0.0))
    assert engine.clicks.focus.name == "Droite"
    appuie(dpad=(1.0, 0.0))                                   # rien plus à droite : reste
    assert engine.clicks.focus.name == "Droite"
    appuie(dpad=(0.0, -1.0))                                  # vers le bas
    assert engine.clicks.focus.name == "Bas"
    appuie(a=True)
    menu = engine.screens.top
    assert isinstance(menu, BuildScreen) and menu.spot.name == "Bas"
    assert menu.selected == 0                                 # A n'a pas aussi choisi la ligne
    engine.screens.pop()
    engine.input.on_mouse_motion(5, 5, 1, 1)                  # la souris reprend la main
    tick_td(engine, 1 / 60)
    assert engine.clicks.focus is None


def test_pas_de_choix_au_stick_avec_un_joueur(tmp_path):
    engine = _engine(_projet(tmp_path))
    assert not engine.clicks.navigates()


def test_condition_manette(tmp_path):
    engine = _engine(_projet(tmp_path))
    assert not engine.actions.test({"check": "controller"})
    engine.input.connect(Vraie(), announce=False)
    assert engine.actions.test({"check": "controller"})


def test_l_action_vibrer_est_connue():
    from orvyx.editor.ui.tabs.language_editor.dialogue_editor import ACTION_LABELS
    from orvyx.runtime import actions
    assert "rumble" in actions.ACTIONS and "rumble" in ACTION_LABELS
    assert "controller" in actions.CHECKS
    assert fmt.BUTTONS                                        # module des commandes importé
