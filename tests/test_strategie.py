"""Stratégie, lot 1 : camps, sélection, ordres, combat entre camps, groupes,
vue libre, fin de partie par camp."""

import json

from PIL import Image
from pyglet.window import key
from test_degats_contact import _ecoute, _engine, _tick

from orvyx.core import project as core_project
from orvyx.core.scene import (ADDABLE_COMPONENTS, COMPONENT_DISPLAY_NAMES, ComponentData,
                              EntityData, SceneDocument)
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime import actions as fmt
from orvyx.runtime import camps, roles
from orvyx.runtime.managers.health import hurts
from orvyx.runtime.managers.units import formation


def _unite(nom, x, y, camp=1, *, vie=5, attaque=True, tir=False, vitesse=60.0, vue=80.0):
    unite = EntityData.create(nom, x, y)
    unite.add_component("Unit").props.update(camp=camp, speed=vitesse, sight=vue, size=10.0)
    unite.add_component("BoxCollider").props.update(width=10.0, height=10.0, is_sensor=True)
    unite.add_component("Health").props.update(maximum=vie, current=vie, invulnerable=0.0,
                                               blink=False)
    if attaque:
        unite.add_component("Attack").props.update(target="foes", amount=1, range=6.0,
                                                   width=12.0, cooldown=0.3, knockback=0.0,
                                                   stun=0.0)
    if tir:
        unite.add_component("Shooter").props.update(
            fire="actions", target="foes", aim=True, range=70.0, amount=1, speed=300.0,
            cooldown=0.4, walls=False, life=1.0)
    return unite


def _projet(tmp_path, entites, *, mur=None, menus=None, camera=None):
    """Projet sans gravité, carte de 40 × 30 cases de 16 px, un point « Ralliement »."""
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty", width=320,
                                          height=240, fps=60, languages=["fr"],
                                          default_lang="fr")
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["scenes"] = ["scenes/carte.scene"]
    data.setdefault("engine", {})["gravity"] = False
    manifeste.write_text(json.dumps(data))
    (root / "assets").mkdir(exist_ok=True)
    Image.new("RGBA", (8, 8), (200, 50, 50, 255)).save(root / "assets" / "u.png")
    carte = TilemapDocument(40, 30, 16, 16)
    carte.add_object_layer("Points").add_object(
        TilemapObject(1, "Ralliement", "point", 500, 300, 0, 0))
    if mur is not None:
        carte.add_object_layer("Collisions").add_object(TilemapObject(2, "Mur", "rect", *mur))
    (root / "maps").mkdir()
    carte.save(root / "maps" / "carte.tmj")
    scene = SceneDocument.blank("carte", 640, 480)
    fond = EntityData.create("Carte")
    fond.add_component("TilemapRenderer").props["asset"] = "maps/carte.tmj"
    scene.add_entity(fond)
    if camera is not None:
        scene.add_entity(camera)
    for e in entites:
        scene.add_entity(e)
    scene.save(root / "scenes" / "carte.scene")
    for nom, menu in (menus or {}).items():
        (root / "menus").mkdir(exist_ok=True)
        (root / "menus" / f"{nom}.json").write_text(json.dumps(menu))
    return root


def _ecran(engine, x, y):
    """Point du monde → coordonnées pyglet de la fenêtre (y vers le haut)."""
    sx, sy = engine.camera.world_to_screen(x, y)
    return sx, engine.view_size[1] - sy


def _clic(engine, x, y, bouton=1, *, maj=False):
    if maj:
        engine.input.on_key_press(key.LSHIFT, 0)
    px, py = _ecran(engine, x, y)
    engine.input.on_mouse_press(px, py, bouton, 0)
    engine.update(1 / 60)
    if bouton == 1:
        engine.input.on_mouse_release(px, py, bouton, 0)
        engine.update(1 / 60)
    if maj:
        engine.input.on_key_release(key.LSHIFT, 0)


def _rectangle(engine, a, b):
    ax, ay = _ecran(engine, *a)
    bx, by = _ecran(engine, *b)
    engine.input.on_mouse_press(ax, ay, 1, 0)
    engine.update(1 / 60)
    engine.input.on_mouse_drag(bx, by, bx - ax, by - ay, 1, 0)
    engine.update(1 / 60)
    assert engine.units._dragging
    engine.input.on_mouse_release(bx, by, 1, 0)
    engine.update(1 / 60)


def _e(engine, *noms):
    """Les entités du jeu (copies chargées par le moteur) de ces noms."""
    trouvees = [next(e for e in engine.scene.all_entities() if e.name == n) for n in noms]
    return trouvees[0] if len(trouvees) == 1 else trouvees


def _noms(entites):
    return sorted(e.name for e in entites)


def _vie(entite):
    return entite.get_component("Health").props["current"]


# ── Format ──────────────────────────────────────────────────────────────────

def test_composant_cibles_action_et_test():
    assert "Unit" in ADDABLE_COMPONENTS and "Unit" in COMPONENT_DISPLAY_NAMES
    champs = {f["key"] for f in ComponentData.REGISTRY["Unit"]}
    assert champs >= {"camp", "speed", "sight", "size"}
    for composant in ("Damage", "Attack", "Shooter"):
        cible = next(f for f in ComponentData.REGISTRY[composant] if f["key"] == "target")
        assert "foes" in [c for c, _ in cible["choices"]]
    assert "send_units" in fmt.ACTIONS and "camp_defeated" in fmt.CHECKS
    assert fmt.validate({"action": "send_units"})                    # « to » obligatoire
    from orvyx.editor.ui.tabs.language_editor.dialogue_editor import ACTION_LABELS
    assert "send_units" in ACTION_LABELS


def test_camps_et_roles():
    a, b, sans = _unite("A", 0, 0, 1), _unite("B", 0, 0, 2), EntityData.create("Rien")
    assert camps.camp_of(a) == 1 and camps.camp_of(b) == 2 and camps.camp_of(sans) == 0
    assert camps.foes(1, b) and not camps.foes(1, a) and not camps.foes(1, sans)
    assert hurts("foes", b, 1) and not hurts("foes", a, 1) and not hurts("foes", sans, 1)
    assert roles.kind(a) == "unit" and roles.is_actor(a)
    assert camps.color(1) != camps.color(2)


def test_formation():
    places = formation((100, 100), 5, 10)
    assert len(places) == 5 and len(set(places)) == 5
    assert abs(sum(p[0] for p in places) / 5 - 100) < 6
    assert formation((0, 0), 0, 10) == []


# ── Sélection ───────────────────────────────────────────────────────────────

def test_clic_et_maj(tmp_path):
    a, b, ennemi = _unite("A", 300, 240), _unite("B", 330, 240), _unite("E", 200, 240, 2)
    engine = _engine(_projet(tmp_path, [a, b, ennemi]))
    choisis = _ecoute(engine, "units.selected")
    _clic(engine, 300, 240)
    assert _noms(engine.units.selection) == ["A"]
    _clic(engine, 330, 240, maj=True)
    assert _noms(engine.units.selection) == ["A", "B"]
    _clic(engine, 300, 240, maj=True)                                 # Maj : retire
    assert _noms(engine.units.selection) == ["B"]
    _clic(engine, 200, 240)                                           # adversaire : pas choisi
    assert engine.units.selection == []
    assert choisis


def test_rectangle(tmp_path):
    unites = [_unite(f"U{i}", 280 + i * 15, 240) for i in range(3)]
    loin, ennemi = _unite("Loin", 400, 300), _unite("E", 300, 250, 2)
    engine = _engine(_projet(tmp_path, [*unites, loin, ennemi]))
    _rectangle(engine, (270, 225), (320, 260))
    assert _noms(engine.units.selection) == ["U0", "U1", "U2"]       # ni loin ni adversaire


# ── Ordres ──────────────────────────────────────────────────────────────────

def test_aller_en_carre(tmp_path):
    unites = [_unite(f"U{i}", 260 + i * 12, 240, attaque=False) for i in range(4)]
    engine = _engine(_projet(tmp_path, unites))
    unites = _e(engine, *(u.name for u in unites))
    engine.units.select(unites)
    ordres = _ecoute(engine, "units.ordered")
    px, py = _ecran(engine, 340, 300)
    engine.input.on_mouse_press(px, py, 4, 0)                         # clic droit
    _tick(engine, 3.0)
    assert ordres and ordres[0][0] == "move"
    for u in unites:
        assert abs(u.x - 340) < 20 and abs(u.y - 300) < 20
        assert engine.units.unit(u).order == "idle"
    positions = {(round(u.x), round(u.y)) for u in unites}
    assert len(positions) == 4                                       # rangées, pas empilées


def test_contourne_un_mur(tmp_path):
    unite = _unite("U", 100, 240, attaque=False)
    engine = _engine(_projet(tmp_path, [unite], mur=(160, 120, 32, 240)))
    unite = _e(engine, "U")
    engine.units.order_move([unite], (240, 240))
    _tick(engine, 6.0)
    assert abs(unite.x - 240) < 6 and abs(unite.y - 240) < 6


def test_attaquer_un_adversaire(tmp_path):
    a, b = _unite("A", 200, 240), _unite("B", 220, 240)
    ennemi = _unite("E", 400, 240, 2, vie=3, attaque=False)
    engine = _engine(_projet(tmp_path, [a, b, ennemi]))
    a, b, ennemi = _e(engine, "A", "B", "E")
    engine.units.select([a, b])
    _clic(engine, 400, 240, bouton=4)
    assert engine.units.unit(a).order == "attack"
    _tick(engine, 6.0)
    assert ennemi not in engine.scene.all_entities()
    assert engine.units.unit(a).order == "idle"


def test_un_ordre_sans_attaque_ne_poursuit_pas(tmp_path):
    ouvrier = _unite("O", 200, 240, attaque=False)
    ennemi = _unite("E", 260, 240, 2)
    engine = _engine(_projet(tmp_path, [ouvrier, ennemi]))
    ouvrier, ennemi = _e(engine, "O", "E")
    engine.units.order_attack([ouvrier], ennemi)
    _tick(engine, 0.1)
    assert engine.units.unit(ouvrier).order == "idle"


def test_riposte_au_repos_puis_retour_au_poste(tmp_path):
    garde = _unite("Garde", 200, 240, vue=60.0)
    intrus = _unite("Intrus", 250, 240, 2, vie=50, attaque=False, vitesse=80.0)
    engine = _engine(_projet(tmp_path, [garde, intrus]))
    garde, intrus = _e(engine, "Garde", "Intrus")
    _tick(engine, 1.0)
    assert engine.units.unit(garde).target is intrus
    assert _vie(intrus) < 50                                         # il frappe
    engine.units.order_move([intrus], (560, 240))                     # l'intrus s'enfuit
    _tick(engine, 6.0)
    assert engine.units.unit(garde).target is None
    assert abs(garde.x - 200) < 8                                    # revenu à son poste


def test_un_archer_tire_de_loin(tmp_path):
    archer = _unite("Archer", 200, 240, attaque=False, tir=True)
    cible = _unite("Cible", 300, 240, 2, vie=20, attaque=False)
    engine = _engine(_projet(tmp_path, [archer, cible]))
    archer, cible = _e(engine, "Archer", "Cible")
    tirs = _ecoute(engine, "projectile.fired")
    engine.units.order_attack([archer], cible)
    _tick(engine, 3.0)
    assert tirs and _vie(cible) < 20
    assert 70 - 12 < abs(archer.x - cible.x) <= 70 + 12              # resté à portée


def test_tirs_entre_camps_hors_de_la_vue(tmp_path):
    archer = _unite("Archer", 560, 440, attaque=False, tir=True)
    cible = _unite("Cible", 610, 440, 2, vie=20, attaque=False)
    engine = _engine(_projet(tmp_path, [archer, cible]))
    archer, cible = _e(engine, "Archer", "Cible")
    assert not engine.camera.on_screen(560, 440)
    engine.units.order_attack([archer], cible)
    _tick(engine, 1.5)
    assert _vie(cible) < 20


def test_avancer_en_attaquant_et_envoyer_un_camp(tmp_path):
    soldats = [_unite(f"S{i}", 100, 200 + i * 20, 2) for i in range(2)]
    poste = _unite("Poste", 300, 220, 1, vie=2, attaque=False)
    loin = _unite("Loin", 600, 40, 1, attaque=False)               # le joueur n'a pas perdu
    engine = _engine(_projet(tmp_path, [*soldats, poste, loin]))
    soldats, poste = _e(engine, "S0", "S1"), _e(engine, "Poste")
    assert engine.actions.run({"action": "send_units", "to": "Ralliement"})
    assert all(engine.units.unit(s).order == "attack_move" for s in soldats)
    _tick(engine, 8.0)
    assert poste not in engine.scene.all_entities()                  # rencontré en chemin
    assert any(abs(s.x - 500) < 30 for s in soldats)                 # puis ils continuent


def test_les_unites_s_ecartent(tmp_path):
    a, b = _unite("A", 200, 240, attaque=False), _unite("B", 200, 240, attaque=False)
    engine = _engine(_projet(tmp_path, [a, b]))
    a, b = _e(engine, "A", "B")
    _tick(engine, 1.0)
    assert abs(a.x - b.x) >= 8


# ── Groupes, vue libre ──────────────────────────────────────────────────────

def test_groupes(tmp_path):
    a, b = _unite("A", 200, 240), _unite("B", 600, 440)
    camera = EntityData.create("Caméra", 160, 120)
    camera.add_component("Camera").props.update(is_main=True, free=True)
    engine = _engine(_projet(tmp_path, [a, b], camera=camera))
    a, b = _e(engine, "A", "B")
    engine.units.select([b])
    engine.input.on_key_press(key.LCTRL, 0)
    engine.input.on_key_press(key._1, 0)
    engine.input.on_key_release(key._1, 0)
    engine.update(1 / 60)
    engine.input.on_key_release(key.LCTRL, 0)
    engine.units.select([a])
    for _ in range(2):                                               # deux fois : la vue y va
        engine.input.on_key_press(key._1, 0)
        engine.input.on_key_release(key._1, 0)
        engine.update(1 / 60)
    assert engine.units.selection == [b]
    x, y = engine.camera.view_position
    assert x > 400 and y > 300


def test_vue_libre(tmp_path):
    camera = EntityData.create("Caméra", 160, 120)
    camera.add_component("Camera").props.update(is_main=True, free=True, pan_speed=300.0)
    engine = _engine(_projet(tmp_path, [_unite("A", 200, 240)], camera=camera))
    assert engine.camera.free
    depart = engine.camera.view_position
    engine.input.on_key_press(key.RIGHT, 0)
    _tick(engine, 0.5)
    engine.input.on_key_release(key.RIGHT, 0)
    assert engine.camera.view_position[0] > depart[0] + 100
    engine.input.on_mouse_motion(160, 239, 0, 0)                      # en haut de la fenêtre
    avant = engine.camera.view_position
    _tick(engine, 0.3)
    assert engine.camera.view_position[1] <= avant[1]
    assert not engine.clicks.navigates()                             # les flèches : la vue


def test_vue_libre_zoom_a_la_molette(tmp_path):
    camera = EntityData.create("Caméra", 160, 120)
    camera.add_component("Camera").props.update(is_main=True, free=True, zoom=1.0)
    engine = _engine(_projet(tmp_path, [_unite("A", 200, 240)], camera=camera))
    cam = engine.camera
    engine.input.on_mouse_motion(250, 60, 0, 0)                       # la souris, pas au centre
    _tick(engine, 0.05)
    mx, my = engine.input.mouse
    vise = cam.screen_to_world(mx, engine.view_size[1] - my)
    engine.input.on_mouse_scroll(250, 60, 0, 2)                       # deux crans vers l'avant
    _tick(engine, 0.05)
    assert cam.zoom > 1.25
    apres = cam.screen_to_world(mx, engine.view_size[1] - my)
    assert abs(apres[0] - vise[0]) < 1.0 and abs(apres[1] - vise[1]) < 1.0   # même point sous la souris
    for _ in range(20):                                               # borné : deux fois le zoom réglé
        engine.input.on_mouse_scroll(250, 60, 0, 1)
        _tick(engine, 0.02)
    assert cam.zoom == 2.0
    for _ in range(40):
        engine.input.on_mouse_scroll(250, 60, 0, -1)
        _tick(engine, 0.02)
    assert cam.zoom == 0.5


# ── Fin de partie ───────────────────────────────────────────────────────────

VICTOIRE = {"elements": [{"type": "text", "text": "Victoire"}]}


def test_victoire_quand_les_adversaires_tombent(tmp_path):
    heros = _unite("H", 200, 240)
    ennemi = _unite("E", 215, 240, 2, vie=2, attaque=False)
    engine = _engine(_projet(tmp_path, [heros, ennemi], menus={"victory": VICTOIRE}))
    vaincus = _ecoute(engine, "camp.defeated")
    _tick(engine, 1.0)
    assert vaincus == [(2,)]
    assert engine.actions.test({"check": "camp_defeated", "camp": 2})
    _tick(engine, 2.0)
    assert engine.screens.names[-1] == "victory"


def test_defaite_quand_le_joueur_n_a_plus_rien(tmp_path):
    heros = _unite("H", 200, 240, vie=1, attaque=False)
    ennemi = _unite("E", 215, 240, 2)
    engine = _engine(_projet(tmp_path, [heros, ennemi]))
    defaites = _ecoute(engine, "game.defeat")
    _tick(engine, 3.0)
    assert defaites and engine.screens.names[-1] == "defeat"


def test_sans_adversaire_pas_de_fin(tmp_path):
    engine = _engine(_projet(tmp_path, [_unite("H", 200, 240)]))
    _tick(engine, 2.0)
    assert engine.screens.names == ["game"]
