"""Sprint 12, ticket 12.1 : arènes, vagues d'ennemis, entités ajoutées en jeu,
barre de vie d'un boss au HUD."""

import json

from pyglet.window import key
from test_degats_contact import _bete, _ecoute, _engine, _entite, _heros, _tick, _vie

from orvyx.core import project as core_project
from orvyx.core.checks import check_project
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime.managers.screens import MenuScreen

ARENE = (100, 0, 200, 480)                       # plus étroite que la vue (320)


def _ennemi(nom, x, y, vague=1, *, entree="here", delai=0.0, arene="Rue", vie=1):
    ennemi = _bete(nom, x, y, vie=vie)
    ennemi.add_component("Wave").props.update(arena=arene, wave=vague, enter=entree,
                                              delay=delai)
    return ennemi


def _projet(tmp_path, entites, *, fin=None, hud=None):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty", width=320,
                                          height=240, fps=60, languages=["fr"],
                                          default_lang="fr")
    carte = TilemapDocument(20, 15)
    proprietes = {"arene": True}
    if fin is not None:
        proprietes["fin"] = json.dumps(fin)
    carte.add_object_layer("Événements").add_object(
        TilemapObject(0, "Rue", "rect", *ARENE, properties=proprietes))
    (root / "maps").mkdir()
    carte.save(root / "maps" / "carte.tmj")
    scene = SceneDocument.blank("rue", 320, 240)
    entite = EntityData.create("Carte")
    entite.add_component("TilemapRenderer").props["asset"] = "maps/carte.tmj"
    scene.add_entity(entite)
    for e in entites:
        scene.add_entity(e)
    scene.save(root / "scenes" / "rue.scene")
    if hud is not None:
        (root / "menus").mkdir(exist_ok=True)
        (root / "menus" / "hud.json").write_text(json.dumps(hud))
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["scenes"] = ["scenes/rue.scene"]
    data["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(data))
    return root


def _dans_la_scene(engine, nom):
    return any(e.name == nom for e in engine.scene.all_entities())


def _vaincre(engine, nom):
    engine.health.hit(_entite(engine, nom), 99)
    _tick(engine, 0.05)


# ── Avant l'arène ───────────────────────────────────────────────────────────

def test_les_ennemis_de_vague_attendent_hors_du_jeu(tmp_path):
    root = _projet(tmp_path, [_heros(40, 200), _ennemi("Voyou", 250, 200)])
    engine = _engine(root)
    _tick(engine, 0.2)
    assert not _dans_la_scene(engine, "Voyou")
    assert engine.waves.active is None and "Rue" in engine.waves.arenas
    assert all(a.entity.name != "Voyou" for a in engine.entities.actors)


# ── L'arène ─────────────────────────────────────────────────────────────────

def test_entrer_ferme_l_arene_et_la_vague_arrive(tmp_path):
    root = _projet(tmp_path, [_heros(150, 200), _ennemi("Voyou", 250, 200)])
    engine = _engine(root)
    debuts = _ecoute(engine, "wave.started")
    _tick(engine, 0.05)
    assert engine.waves.active is not None and debuts == [("Rue", 1)]
    voyou = _entite(engine, "Voyou")
    assert engine.entities.find(voyou.uid) is not None              # un personnage
    assert engine.physics.body_of(voyou) is not None                 # un corps
    assert engine.camera.bounds[0] == ARENE[0] and engine.camera.bounds[2] == ARENE[2]


def test_les_murs_retiennent_le_joueur(tmp_path):
    root = _projet(tmp_path, [_heros(110, 200), _ennemi("Voyou", 250, 200)])
    engine = _engine(root)
    _tick(engine, 0.05)
    heros = _entite(engine, "Héros")
    engine.input.on_key_press(key.LEFT, 0)
    _tick(engine, 1.0)
    assert heros.x >= ARENE[0] + 4                                    # demi-largeur : 5


def test_vague_apres_vague_puis_l_arene_s_ouvre(tmp_path):
    fin = [{"action": "set", "var": "rue_finie", "value": True}]
    root = _projet(tmp_path, [_heros(150, 200), _ennemi("A", 250, 200),
                              _ennemi("B", 260, 220, 2), _ennemi("C", 240, 180, 2, delai=1.0)],
                   fin=fin)
    engine = _engine(root)
    bornes = engine.camera.bounds                                     # toute la carte
    _tick(engine, 0.05)
    assert engine.camera.bounds != bornes
    assert _dans_la_scene(engine, "A") and not _dans_la_scene(engine, "B")
    _vaincre(engine, "A")
    assert _dans_la_scene(engine, "B") and not _dans_la_scene(engine, "C")
    _tick(engine, 1.0)
    assert _dans_la_scene(engine, "C")                                # après son délai
    ouverte = _ecoute(engine, "arena.cleared")
    _vaincre(engine, "B")
    assert engine.waves.active is not None                            # C est encore là
    _vaincre(engine, "C")
    assert ouverte == [("Rue",)] and engine.waves.active is None
    assert engine.scripts.game.get("rue_finie") is True
    assert engine.camera.bounds == bornes                             # rendue
    heros = _entite(engine, "Héros")
    engine.input.on_key_press(key.LEFT, 0)
    _tick(engine, 2.0)
    assert heros.x < ARENE[0]                                         # les murs sont partis


def test_arrivee_par_le_bord_de_l_ecran(tmp_path):
    root = _projet(tmp_path, [_heros(200, 200), _ennemi("Gauche", 250, 150, entree="left"),
                              _ennemi("Droite", 150, 170, entree="right")])
    engine = _engine(root)
    _tick(engine, 0.05)
    cx, _cy = engine.camera.view_position
    vw, _vh = engine.camera.view_size()
    gauche, droite = _entite(engine, "Gauche"), _entite(engine, "Droite")
    assert abs(gauche.x - (cx - vw / 2 + 6)) < 2 and abs(droite.x - (cx + vw / 2 - 6)) < 2
    assert gauche.y == 150 and droite.y == 170                         # à leur hauteur


def test_une_arene_sans_personne_ne_se_ferme_pas(tmp_path):
    root = _projet(tmp_path, [_heros(150, 200)])
    engine = _engine(root)
    _tick(engine, 0.2)
    assert engine.waves.arenas["Rue"].done and engine.waves.active is None


# ── Entités ajoutées en jeu ─────────────────────────────────────────────────

def test_une_entite_ajoutee_en_jeu_agit(tmp_path):
    root = _projet(tmp_path, [_heros(150, 200)])
    engine = _engine(root)
    _tick(engine, 0.05)
    piege = _bete("Piège", 156, 200, degats={"amount": 2, "knockback": 0.0})
    ajoutees = _ecoute(engine, "entity.added")
    assert engine.add_entity(piege) and not engine.add_entity(piege)
    assert ajoutees == [(piege,)]
    _tick(engine, 0.1)
    assert _vie(_entite(engine, "Héros")) == 4                       # 6 - 2


# ── Vérification du projet ──────────────────────────────────────────────────

def test_une_arene_inconnue_est_signalee(tmp_path):
    root = _projet(tmp_path, [_heros(40, 200), _ennemi("Voyou", 250, 200, arene="Ailleurs")])
    assert any("arène de la vague introuvable" in p.message for p in check_project(root))


# ── Barre de vie au HUD ─────────────────────────────────────────────────────

def test_la_barre_du_boss_au_hud(tmp_path):
    hud = {"elements": [{"type": "bar", "entity": "Boss", "anchor": "top", "y": 20,
                         "width": 200}]}
    root = _projet(tmp_path, [_heros(150, 200), _ennemi("Boss", 250, 200, vie=8)], hud=hud)
    engine = _engine(root)
    hud_ecran = MenuScreen(engine.screens, "hud")
    assert hud_ecran.shown == []                                       # pas encore là
    _tick(engine, 0.05)
    hud_ecran.refresh()
    assert len(hud_ecran.shown) == 1 and hud_ecran.label(0) == "8/8"
    engine.health.hit(_entite(engine, "Boss"), 3)
    assert hud_ecran.label(0) == "5/8"
    _tick(engine, 1.0)                                                # fin de l'invulnérabilité
    _vaincre(engine, "Boss")
    hud_ecran.refresh()
    assert hud_ecran.shown == []
