"""Moteur, ticket 7.5 : dialogues, langues, sons."""

import json
import logging

import pytest
from pyglet.window import key

from orvyx.core import project as core_project
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime.engine import Engine
from orvyx.runtime.managers.dialog import dialogue_of
from orvyx.runtime.managers.language import builtin_text
from orvyx.runtime.project import Project

FR = {
    "language": "Français",
    "texts": {"Ancien": "Ancien"},
    "dialogues": {
        "ancien": ["Bonjour !", "Le coffre est dans la clairière."],
        "panneau": "← Forêt",
        "garde": ["Halte !"],
    },
}
EN = {
    "texts": {"Ancien": "Elder", "Jeu": "Game", "menu.resume": "Back to the game"},
    "dialogues": {"ancien": ["Hello!", "The chest is in the clearing."]},
}


# --- projet de test : un héros, un ancien, un panneau --------------------------------

def _heros(x, y):
    heros = EntityData.create("Héros", x, y)
    heros.tags = ["joueur"]
    heros.add_component("PlayerController").props["speed"] = 60.0
    heros.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    heros.add_component("BoxCollider").props.update(width=10.0, height=6.0, offset_y=5.0)
    return heros


def _musique(fichier):
    musique = EntityData.create("Musique")
    musique.add_component("AudioSource").props.update(asset=fichier, loop=True,
                                                       autoplay=True, volume=0.5)
    return musique


def _projet(tmp_path, *, langues=("fr",), titre=False, heros=(50, 100), sons=None,
            musiques=("assets/sounds/village.wav", "assets/sounds/village.wav")):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty",
                                          width=320, height=240, fps=60,
                                          languages=list(langues), default_lang=langues[0])
    carte = TilemapDocument(20, 15)
    carte.add_object_layer("Événements").add_object(
        TilemapObject(0, "Panneau", "rect", 200, 180, 20, 20, properties={"dialogue": "panneau"}))
    (root / "maps").mkdir()
    carte.save(root / "maps" / "village.tmj")
    (root / "scenes").mkdir(exist_ok=True)
    for nom, musique in zip(("village", "maison"), musiques, strict=True):
        scene = SceneDocument.blank(nom, 320, 240)
        entite = EntityData.create("Carte")
        entite.add_component("TilemapRenderer").props["asset"] = "maps/village.tmj"
        scene.add_entity(entite)
        scene.add_entity(_heros(*heros))
        ancien = EntityData.create("Ancien", 50, 70)
        ancien.tags = ["pnj", "dialogue:ancien"]
        scene.add_entity(ancien)
        if musique:
            scene.add_entity(_musique(musique))
        scene.save(root / "scenes" / f"{nom}.scene")
    (root / "lang").mkdir()
    (root / "lang" / "fr.json").write_text(json.dumps(FR), encoding="utf-8")
    (root / "lang" / "en.json").write_text(json.dumps(EN), encoding="utf-8")
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["scenes"] = ["scenes/village.scene", "scenes/maison.scene"]
    data["engine"]["title_screen"] = titre
    if sons is not None:
        data["engine"]["sounds"] = sons
    manifeste.write_text(json.dumps(data))
    return root


def _engine(root):
    engine = Engine(Project.load(str(root)))
    engine.start()
    return engine


def _tick(engine, n=1):
    for _ in range(n):
        engine.update(1 / 60)


def _tape(engine, symbole):
    engine.input.on_key_press(symbole, 0)
    _tick(engine)
    engine.input.on_key_release(symbole, 0)
    _tick(engine)


# --- langues --------------------------------------------------------------------------

def test_textes_du_moteur_integres():
    assert builtin_text("menu.resume", "fr") == "Reprendre"
    assert builtin_text("menu.resume", "en") == "Resume"
    assert builtin_text("menu.resume", "xx") == "Resume"                 # repli : anglais
    assert builtin_text("hud.health", "fr", current=3, maximum=6) == "PV 3 / 6"
    assert builtin_text("inconnu") == "inconnu"


def test_langues_du_manifeste(tmp_path):
    project = Project.load(str(_projet(tmp_path, langues=("fr", "en"))))
    assert project.languages == ["fr", "en"] and project.default_language == "fr"
    project.data["i18n"] = {"default": "de", "languages": ["fr"]}
    assert project.languages == ["de", "fr"] and project.default_language == "de"
    project.data.pop("i18n")
    assert project.languages == ["en"] and project.default_language == "en"


def test_traduire_et_changer_de_langue(tmp_path):
    engine = _engine(_projet(tmp_path, langues=("fr", "en")))
    language = engine.language
    changements = []
    engine.events.subscribe("language.changed", changements.append)
    assert language.text("menu.resume") == "Reprendre"
    assert language.text("Ancien") == "Ancien"
    assert language.text("Texte sans traduction") == "Texte sans traduction"
    assert language.lines("panneau") == ["← Forêt"]                     # une chaîne : une réplique
    assert language.name_of("fr") == "Français" and language.name_of("en") == "English"

    assert language.set_language("en") and changements == ["en"]
    assert language.text("menu.resume") == "Back to the game"            # remplacé par le projet
    assert language.text("menu.quit") == "Quit"                          # texte du moteur
    assert language.text("Ancien") == "Elder"
    assert language.lines("ancien") == ["Hello!", "The chest is in the clearing."]
    assert language.lines("garde") == ["Halte !"]                        # repli : langue par défaut
    assert language.lines("personne") == []
    assert not language.set_language("de") and language.current == "en"
    language.cycle()
    assert language.current == "fr" and changements == ["en", "fr"]


def test_fichier_de_langue_abime(tmp_path, caplog):
    root = _projet(tmp_path)
    (root / "lang" / "fr.json").write_text("{ pas du json", encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        engine = _engine(root)
    assert "illisible" in caplog.text
    assert engine.language.text("menu.resume") == "Reprendre"            # le moteur, lui, parle


def test_menus_traduits_et_langue_dans_les_options(tmp_path):
    engine = _engine(_projet(tmp_path, langues=("en", "fr"), titre=True))
    _tick(engine)
    assert engine.ui.menu_lines == ["New game", "Options", "Quit"]
    _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)                                             # Options
    assert engine.ui.menu_lines == ["Fullscreen: off", "Language: English", "Music: 100%",
                                    "Sounds: 100%", "Controls", "Back"]
    _tape(engine, key.DOWN)
    _tape(engine, key.RIGHT)                                              # Langue → français
    assert engine.language.current == "fr"
    assert engine.ui.menu_lines == ["Plein écran : non", "Langue : Français", "Musique : 100 %",
                                    "Sons : 100 %", "Commandes", "Retour"]
    _tape(engine, key.RETURN)                                             # valider : langue suivante
    assert engine.language.current == "en"


def test_volumes_dans_les_options(tmp_path):
    engine = _engine(_projet(tmp_path, titre=True))
    _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)                                             # Options
    _tape(engine, key.DOWN)                                               # Musique
    for _ in range(3):
        _tape(engine, key.LEFT)
    assert engine.sound.music_volume == pytest.approx(0.7)
    assert engine.ui.menu_lines[1] == "Musique : 70 %"
    for _ in range(5):
        _tape(engine, key.RIGHT)
    assert engine.sound.music_volume == 1.0                               # borné
    _tape(engine, key.RETURN)                                             # 100 % → 0 %
    assert engine.sound.music_volume == 0.0
    _tape(engine, key.DOWN)                                               # Sons
    _tape(engine, key.LEFT)
    assert engine.sound.sound_volume == pytest.approx(0.9)


# --- dialogues ------------------------------------------------------------------------

def test_qui_parle():
    pnj = EntityData.create("Garde du pont")
    assert dialogue_of(pnj) is None
    pnj.tags = ["pnj", "Dialogue:garde"]
    assert dialogue_of(pnj) == ("garde", "Garde du pont")
    pnj.add_component("Dialogue").props.update(key="ancien", speaker="Ancien")
    assert dialogue_of(pnj) == ("ancien", "Ancien")                      # le composant d'abord


def test_parler_a_un_pnj(tmp_path):
    engine = _engine(_projet(tmp_path))
    dialog = engine.dialog
    heros = engine.entities.player.entity
    evenements = []
    for nom in ("dialog.started", "dialog.line", "dialog.ended"):
        engine.events.subscribe(nom, lambda *a, n=nom: evenements.append(n))

    _tape(engine, key.RETURN)                                             # l'ancien est à 30 px
    assert dialog.active and dialog.current.speaker == "Ancien"
    assert dialog.current.entity.name == "Ancien"
    _tick(engine, 3)
    assert dialog.line == "Bonjour !" and not dialog.complete
    assert 0 < len(dialog.visible_text) < len("Bonjour !")                # s'écrit peu à peu

    x, y = heros.x, heros.y
    engine.input.on_key_press(key.RIGHT, 0)
    _tick(engine, 20)
    engine.input.on_key_release(key.RIGHT, 0)
    assert (heros.x, heros.y) == (x, y)                                   # il écoute
    assert dialog.complete

    _tape(engine, key.RETURN)                                             # réplique suivante
    assert dialog.line == "Le coffre est dans la clairière."
    _tape(engine, key.RETURN)                                             # la finir d'un coup
    assert dialog.complete and dialog.active
    _tape(engine, key.RETURN)                                             # fin
    assert not dialog.active
    assert evenements == ["dialog.started", "dialog.line", "dialog.line", "dialog.ended"]

    engine.input.on_key_press(key.RIGHT, 0)
    _tick(engine, 20)
    assert heros.x > x                                                    # il repart


def test_annuler_un_dialogue_et_langue_anglaise(tmp_path):
    engine = _engine(_projet(tmp_path, langues=("fr", "en")))
    engine.language.set_language("en")
    _tape(engine, key.RETURN)
    assert engine.dialog.current.speaker == "Elder" and engine.dialog.line == "Hello!"
    _tape(engine, key.BACKSPACE)
    assert not engine.dialog.active


def test_trop_loin_pour_parler(tmp_path):
    engine = _engine(_projet(tmp_path, heros=(150, 100)))
    _tape(engine, key.RETURN)
    assert not engine.dialog.active


def test_lire_un_panneau(tmp_path):
    engine = _engine(_projet(tmp_path, heros=(210, 190)))                 # dans la zone
    _tick(engine, 2)
    _tape(engine, key.SPACE)
    assert engine.dialog.active and engine.dialog.line == "← Forêt"
    assert engine.dialog.current.entity is None and engine.dialog.current.speaker == ""


def test_nouvelle_partie_n_ouvre_pas_de_dialogue(tmp_path):
    engine = _engine(_projet(tmp_path, titre=True))
    _tape(engine, key.RETURN)                                             # Nouvelle partie
    assert engine.screens.names == ["game"] and not engine.dialog.active


def test_dialogue_sans_repliques_et_texte_direct(tmp_path, caplog):
    engine = _engine(_projet(tmp_path, langues=("fr", "en")))
    with caplog.at_level(logging.WARNING):
        assert not engine.dialog.start("personne")
    assert "personne" in caplog.text
    engine.language.set_language("en")
    engine.dialog.say("Ancien", speaker="Ancien")                         # traduit s'il est connu
    assert engine.dialog.line == "Elder" and engine.dialog.current.speaker == "Elder"
    engine.load_scene(0)                                                  # changer de scène ferme
    assert not engine.dialog.active


def test_la_pause_fige_le_dialogue(tmp_path):
    engine = _engine(_projet(tmp_path))
    _tape(engine, key.RETURN)
    _tape(engine, key.ESCAPE)                                             # pause
    shown = engine.dialog.shown
    _tick(engine, 30)
    assert engine.dialog.shown == shown and engine.dialog.active
    _tape(engine, key.RETURN)                                             # Reprendre
    assert engine.screens.names == ["game"]
    assert engine.dialog.active and engine.dialog.index == 0              # pas avancé par Entrée


def test_bulle_au_dessus_du_pnj_et_cadre_en_bas(tmp_path):
    engine = _engine(_projet(tmp_path))
    _tape(engine, key.RETURN)
    x, y, w, h, tail, _ = engine.dialog._layout()
    ancien_x, ancien_haut = engine.camera.world_to_screen(50, 70 - 8)
    _, ancien_bas = engine.camera.world_to_screen(50, 70 + 8)
    assert x <= ancien_x <= x + w and tail is not None and 0 <= x and x + w <= 320
    if ancien_haut - h - 8 >= 8:
        assert y + h <= ancien_haut                                       # au-dessus de lui…
    else:
        assert y >= ancien_bas                                            # …ou dessous, faute de place
    assert engine.dialog._text.text == engine.dialog.visible_text
    engine.dialog.say("Une voix résonne…")
    x, y, w, h, tail, _ = engine.dialog._layout()
    assert tail is None and y + h > 240 / 2                               # cadre en bas
    engine.dialog.close()
    assert engine.render.owned(engine.dialog._owner) == []


# --- sons -----------------------------------------------------------------------------

def test_musique_de_scene_continue_d_une_scene_a_l_autre(tmp_path):
    engine = _engine(_projet(tmp_path))
    musique = engine.project.root / "assets/sounds/village.wav"
    assert engine.sound.music == musique
    engine.load_scene(1)                                                  # même musique
    assert engine.sound.music == musique


def test_scene_sans_musique_la_coupe(tmp_path):
    engine = _engine(_projet(tmp_path, musiques=("assets/sounds/village.wav", "")))
    engine.load_scene(1)
    assert engine.sound.music is None


def test_sons_de_l_interface(tmp_path):
    sons = {"menu": "assets/sounds/menu.wav", "dialog": "assets/sounds/bip.wav"}
    engine = _engine(_projet(tmp_path, titre=True, sons=sons))
    _tape(engine, key.DOWN)
    assert engine.sound.last_sound.name == "menu.wav"
    _tape(engine, key.UP)
    _tape(engine, key.RETURN)                                             # pas de son « confirm »
    assert engine.sound.last_sound.name == "menu.wav"
    _tick(engine)
    _tape(engine, key.RETURN)                                             # parler à l'ancien
    assert engine.sound.last_sound.name == "bip.wav"


def test_volumes_bornes(tmp_path):
    engine = _engine(_projet(tmp_path))
    engine.sound.set_music_volume(3)
    engine.sound.set_sound_volume(-1)
    assert (engine.sound.music_volume, engine.sound.sound_volume) == (1.0, 0.0)


# --- pyglet ---------------------------------------------------------------------------

@pytest.fixture
def fenetre():
    """Fenêtre pyglet invisible ; test ignoré sans affichage OpenGL."""
    pyglet = pytest.importorskip("pyglet")
    try:
        window = pyglet.window.Window(320, 240, visible=False)
    except Exception as e:  # noqa: BLE001
        pytest.skip(f"Pas de contexte OpenGL : {e}")
    yield window
    window.close()


def test_texte_sur_plusieurs_lignes_pyglet(tmp_path, fenetre):
    engine = Engine(Project.load(str(_projet(tmp_path))))
    engine.window = fenetre
    engine.start()
    render = engine.render
    w1, h1 = render.measure_text("Le coffre est dans la clairière.", 14)
    w2, h2 = render.measure_text("Le coffre est dans la clairière.", 14, 100)
    assert w2 <= 100 < w1 and h2 > h1                                    # passé à la ligne
    texte = render.add_text(engine, "Un long texte qui passe à la ligne", 0, 0, width=100)
    assert texte.shape.multiline and texte.shape.width == 100
    texte.set(width=0)
    assert not texte.shape.multiline
    _tape(engine, key.RETURN)                                             # bulle dessinée
    assert engine.dialog._text.shape is not None
    engine.draw()
    engine.stop()


def test_police_du_jeu(tmp_path, caplog):
    root = _projet(tmp_path)
    engine = Engine(Project.load(str(root)))
    assert engine.project.font == ""
    render = engine.render
    assert render._load_font("") is None
    assert render._load_font("DejaVu Sans") == "DejaVu Sans"              # police du système
    (root / "assets" / "police.ttf").write_bytes(b"pas une police")
    with caplog.at_level(logging.WARNING):
        assert render._load_font("assets/police.ttf") is None             # repli : par défaut
    assert "Police illisible" in caplog.text
