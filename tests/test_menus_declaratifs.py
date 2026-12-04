"""Ticket 9.7 : menus déclaratifs (``menus/*.json``) — éléments placés par
ancrage, actions sans script, textes traduits, menus du moteur remplaçables,
clavier, manette et souris."""

import json
import logging
import shutil
from pathlib import Path

import pytest
from pyglet.window import key
from test_runtime_dialog import _engine, _projet, _tape, _tick

from orvyx.runtime import menus
from orvyx.runtime.managers.screens import MenuScreen, PauseScreen, TitleScreen

DEMO = Path.home() / "Bureau" / "demo_rpg"


def _menu(root, nom, menu):
    (root / "menus").mkdir(exist_ok=True)
    (root / "menus" / f"{nom}.json").write_text(json.dumps(menu, ensure_ascii=False),
                                               encoding="utf-8")


def _image(root, chemin, taille=(40, 20)):
    from PIL import Image
    path = root / chemin
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGBA", taille, (200, 100, 50, 255)).save(path)


def _widgets(engine, kind):
    return [w for w in engine.render.owned(engine.ui._menu) if w.kind == kind]


def _clic(engine, placed):
    """Clic au centre d'un élément placé (coordonnées pyglet : y vers le haut)."""
    x, y = placed.center
    py = engine.view_size[1] - y
    engine.input.on_mouse_motion(x, py, 0, 0)
    engine.input.on_mouse_press(x, py, 1, 0)
    _tick(engine)
    engine.input.on_mouse_release(x, py, 1, 0)
    _tick(engine)


def _place(engine, element_id):
    return next(p for p in engine.ui.placed if p.element.get("id") == element_id)


# --- format -------------------------------------------------------------------------

def test_menus_par_defaut_valides():
    from orvyx.runtime import actions
    for name, menu in menus.DEFAULT_MENUS.items():
        assert menus.validate(menu, check_actions=actions.validate,
                              check_condition=actions.validate_condition) == [], name


def test_verification_d_un_menu():
    problemes = menus.validate({"couleur": 1, "elements": [
        {"type": "bouton"}, {"type": "image"}, {"type": "slider", "value": "vitesse"},
        {"type": "text", "anchor": "milieu"}, {"type": "button", "action": {"action": "voler"}},
        {"type": "text", "taille": 3}]},
        check_actions=__import__("orvyx.runtime.actions", fromlist=["validate"]).validate)
    assert len(problemes) == 7
    assert problemes[0] == "réglage inconnu : couleur"


def test_placement_par_ancrage_et_en_colonne():
    menu = {"flow": {"anchor": "top", "y": "50%", "spacing": 40}, "elements": []}
    shown = [
        (0, {"type": "image", "image": "logo.png", "anchor": "top", "y": 10}, ""),
        (1, {"type": "button", "text": "a"}, "Jouer"),
        (2, {"type": "button", "text": "b", "margin": 20}, "Options"),
        (3, {"type": "button", "text": "c"}, "Quitter"),
        (4, {"type": "text", "anchor": "bottom_right", "x": -10, "y": -10}, "v1"),
        (5, {"type": "image", "image": "logo.png", "anchor": "center", "width": 80}, ""),
    ]
    measure = lambda text, size, font: (len(text) * 10.0, 20.0)       # noqa: E731
    placed = menus.layout(menu, shown, (400, 300), measure, lambda path: (40.0, 20.0))
    logo, jouer, options, quitter, version, grand = placed
    assert (logo.x, logo.y, logo.width, logo.height) == (180, 10, 40, 20)
    assert jouer.center == (200, 150) and options.center == (200, 190)
    assert quitter.center == (200, 250)                      # 40 d'écart + 20 de marge
    assert (version.x + version.width, version.y + version.height) == (390, 290)
    assert (grand.width, grand.height) == (80, 40) and grand.center == (200, 150)
    assert menus.length("10%", 300) == 30 and menus.length(12, 300) == 12


def test_couleurs():
    assert menus.color("#ff8000") == (255, 128, 0, 255)
    assert menus.color("#ff800080") == (255, 128, 0, 128)
    assert menus.color("#fff") == (255, 255, 255, 255)
    assert menus.color([1, 2, 3]) == (1, 2, 3, 255)
    assert menus.color("rouge", (9, 9, 9, 9)) == (9, 9, 9, 9)


# --- moteur -------------------------------------------------------------------------

def test_les_menus_du_moteur_sont_des_menus_declaratifs(tmp_path):
    engine = _engine(_projet(tmp_path, titre=True))
    _tick(engine)
    top = engine.screens.top
    assert isinstance(top, TitleScreen) and isinstance(top, MenuScreen)
    assert top.menu == menus.DEFAULT_MENUS["title"]
    textes = [w.text for w in _widgets(engine, "text")]
    assert textes[0] == "Jeu" and "›  Nouvelle partie  ‹" in textes     # {title} : titre du jeu


def test_un_menu_du_projet_remplace_celui_du_moteur(tmp_path):
    root = _projet(tmp_path, titre=True)
    _image(root, "assets/ui/fond.png", (32, 24))
    _image(root, "assets/ui/logo.png", (40, 20))
    _menu(root, "title", {"opaque": True, "back": False,
                          "background": {"color": "#102030", "image": "assets/ui/fond.png"},
                          "elements": [
        {"type": "image", "image": "assets/ui/logo.png", "anchor": "top", "y": 8, "width": 120},
        {"type": "button", "id": "jouer", "text": "Jouer", "action": {"action": "new_game"}},
        {"type": "button", "id": "credits", "text": "Crédits",
         "action": {"action": "open_menu", "menu": "credits"}},
        {"type": "button", "id": "quitter", "text": "menu.quit", "action": {"action": "quit"}},
    ]})
    _menu(root, "credits", {"elements": [
        {"type": "text", "text": "Un jeu fait avec Orvyx"},
        {"type": "button", "text": "menu.back", "action": {"action": "close_menu"}}]})
    engine = _engine(root)
    _tick(engine)
    assert engine.ui.menu_lines == ["Jouer", "Crédits", "Quitter"]
    images = _widgets(engine, "image")
    assert [(w.image.name, w.width) for w in images] == [("fond.png", 320), ("logo.png", 120)]
    assert images[1].height == 60 and images[1].x == 100                   # 320 / 2 - 60
    _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)                                              # Crédits
    assert engine.screens.names == ["game", "title", "credits"]
    assert engine.ui.menu_lines == ["Retour"]
    _tape(engine, key.BACKSPACE)                                           # retour
    assert engine.screens.names == ["game", "title"]
    _tape(engine, key.UP)
    _tape(engine, key.RETURN)                                              # Jouer
    assert engine.screens.names == ["game"]
    _tape(engine, key.ESCAPE)                                              # la pause d'origine
    assert isinstance(engine.screens.top, PauseScreen) and engine.ui.menu_lines[0] == "Reprendre"


def test_la_souris_choisit_et_valide(tmp_path):
    engine = _engine(_projet(tmp_path, titre=True))
    _tick(engine)
    options = _place(engine, "options")
    x, y = options.center
    engine.input.on_mouse_motion(x, engine.view_size[1] - y, 0, 0)
    _tick(engine)
    assert engine.screens.top.selected == 1                               # survol
    _clic(engine, options)
    assert engine.screens.names == ["game", "title", "options"]
    _tick(engine)
    musique = _place(engine, "music")
    barre = musique.x + musique.width - menus.SLIDER_WIDTH
    engine.input.on_mouse_press(barre + menus.SLIDER_WIDTH * 0.3,
                                engine.view_size[1] - musique.center[1], 1, 0)
    _tick(engine)
    assert engine.sound.music_volume == pytest.approx(0.3)
    assert engine.ui.menu_lines[1] == "Musique : 30 %"
    _tick(engine)
    fond, rempli = [w for w in _widgets(engine, "rect")
                    if w.y == musique.center[1] - menus.SLIDER_HEIGHT / 2][:2]
    assert rempli.width == pytest.approx(menus.SLIDER_WIDTH * 0.3)
    engine.input.on_mouse_leave(0, 0)
    _tick(engine)
    assert engine.input.mouse is None


def test_case_a_cocher_et_choix(tmp_path):
    class Fenetre:
        fullscreen = False

        def set_fullscreen(self, on):
            self.fullscreen = on

        def get_size(self):
            return 320, 240

    engine = _engine(_projet(tmp_path, langues=("fr", "en"), titre=True))
    engine.window = Fenetre()
    engine.screens.open_menu("options")
    _tick(engine)
    assert engine.ui.menu_lines[:2] == ["Plein écran : non", "Langue : Français"]
    _tape(engine, key.RETURN)                                              # case
    assert engine.window.fullscreen and engine.ui.menu_lines[0] == "Plein écran : oui"
    assert len([w for w in _widgets(engine, "rect") if w.width == menus.CHECK_SIZE - 8]) == 1
    _tape(engine, key.DOWN)
    _tape(engine, key.RIGHT)                                               # choix : langue
    assert engine.language.current == "en" and engine.ui.menu_lines[1] == "Language: English"


def test_conditions_ordre_et_textes_apres_l_action(tmp_path, caplog):
    root = _projet(tmp_path, titre=True)
    _menu(root, "test", {"elements": [
        {"type": "button", "id": "b", "text": "B", "order": 2, "action": {"action": "set",
                                                                           "var": "vu"}},
        {"type": "button", "id": "a", "text": "A", "order": 1,
         "action": {"action": "continue"}, "hide_if_failed": True},
        {"type": "button", "id": "c", "text": "C", "if": "vu",
         "action": {"action": "voler"}, "after": {"ok": "C fait", "failed": "C raté"}},
    ]})
    engine = _engine(root)
    engine.screens.open_menu("test")
    _tick(engine)
    assert engine.ui.menu_lines == ["A", "B"]                              # ordre, condition
    with caplog.at_level(logging.WARNING):
        _tape(engine, key.RETURN)                                          # A : pas de sauvegarde
    assert engine.ui.menu_lines == ["B"]                                   # A disparaît
    _tape(engine, key.RETURN)                                              # B : vu = vrai
    assert engine.ui.menu_lines == ["B", "C"]
    _tape(engine, key.DOWN)
    with caplog.at_level(logging.WARNING):
        _tape(engine, key.RETURN)
    assert engine.ui.menu_lines == ["B", "C raté"] and "voler" in caplog.text


def test_menu_illisible_ou_inconnu_signale(tmp_path, caplog):
    root = _projet(tmp_path, titre=True)
    (root / "menus").mkdir()
    (root / "menus" / "casse.json").write_text("{pas du json", encoding="utf-8")
    _menu(root, "drole", {"elements": [{"type": "bouton"}]})
    with caplog.at_level(logging.WARNING):
        engine = _engine(root)
        assert not engine.actions.run({"action": "open_menu", "menu": "nulle_part"})
    assert "casse.json" in caplog.text and "type inconnu" in caplog.text
    assert "menu inconnu" in caplog.text
    assert engine.screens.names == ["game", "title"]


def test_textes_traduits_par_la_langue_du_jeu(tmp_path):
    root = _projet(tmp_path, langues=("fr", "en"), titre=True)
    data = json.loads((root / "lang" / "en.json").read_text(encoding="utf-8"))
    data["texts"]["Crédits"] = "Credits"
    (root / "lang" / "en.json").write_text(json.dumps(data), encoding="utf-8")
    _menu(root, "title", {"elements": [
        {"type": "button", "text": "Crédits", "action": {"action": "quit"}},
        {"type": "button", "text": "menu.options", "action": {"action": "quit"}}]})
    engine = _engine(root)
    _tick(engine)
    assert engine.ui.menu_lines == ["Crédits", "Options"]
    engine.language.set_language("en")
    _tick(engine)
    assert engine.ui.menu_lines == ["Credits", "Options"]


# --- critère d'acceptation ----------------------------------------------------------

@pytest.fixture
def demo(tmp_path):
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    return root


def test_demo_menu_titre_a_soi(demo):
    """Le menu titre de la démo : un fond, un logo, trois boutons (menus/title.json)."""
    assert (demo / "menus" / "title.json").is_file()
    engine = _engine(demo)
    _tick(engine)
    top = engine.screens.top
    assert top.name == "title" and top.menu["background"]["image"] == "assets/ui/fond_titre.png"
    assert engine.ui.menu_lines == ["Nouvelle partie", "Options", "Quitter"]
    images = {w.image.name: w for w in _widgets(engine, "image")}
    assert set(images) == {"fond_titre.png", "logo.png"}
    assert (images["fond_titre.png"].width, images["fond_titre.png"].height) == engine.view_size
    assert images["logo.png"].width == 600
    _clic(engine, _place(engine, "new_game"))                             # à la souris
    assert engine.screens.names == ["game"]
