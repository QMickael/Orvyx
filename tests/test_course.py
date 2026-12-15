"""Course vue de dessus : conduite des véhicules et surfaces du sol."""

import math

import pytest

from orvyx.core import parallax, surfaces
from orvyx.core import project as core_project
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.surfaces import ICE, MUD, ROAD, Surface
from orvyx.core.tilemap import TilemapDocument, TilesetRef
from orvyx.runtime.engine import Engine
from orvyx.runtime.project import Project
from orvyx.runtime.vehicle import REVERSE, Vehicle

DT = 1 / 60


def _rouler(vehicule, secondes, gaz=1.0, volant=0.0, sol=None):
    for _ in range(round(secondes * 60)):
        vehicule.step(gaz, volant, DT, sol)


# ── Le véhicule, seul ───────────────────────────────────────────────────────

def test_il_accelere_jusqu_a_sa_vitesse_maximale():
    v = Vehicle(max_speed=100.0, acceleration=200.0)
    _rouler(v, 0.25)
    assert v.speed == pytest.approx(50.0, abs=1.0)
    _rouler(v, 2.0)
    assert v.speed == pytest.approx(100.0) and v.vx == pytest.approx(100.0)
    assert v.vy == pytest.approx(0.0, abs=1e-9)


def test_il_freine_recule_et_ralentit_seul():
    v = Vehicle(max_speed=100.0, acceleration=200.0)
    _rouler(v, 1.0)
    _rouler(v, 0.1, gaz=-1.0)                         # freinage : bien plus fort
    assert v.speed < 100.0 - 40.0
    _rouler(v, 2.0, gaz=-1.0)
    assert v.speed == pytest.approx(-100.0 * REVERSE)
    _rouler(v, 3.0, gaz=0.0)                           # roue libre : il s'arrête
    assert v.speed == 0.0


def test_il_tourne_en_roulant_et_pas_a_l_arret():
    v = Vehicle(max_speed=100.0, turn_speed=90.0)
    _rouler(v, 1.0, gaz=0.0, volant=1.0)
    assert v.heading == 0.0                            # à l'arrêt, le volant ne fait rien
    _rouler(v, 1.0)
    cap = v.heading
    _rouler(v, 0.5, volant=1.0)                        # à droite : le cap monte (sens horaire)
    assert v.heading - cap == pytest.approx(45.0, abs=1.0)
    assert v.vy > 0.0                                   # il descend à l'écran


def test_en_marche_arriere_le_volant_s_inverse():
    v = Vehicle(max_speed=100.0, acceleration=400.0, turn_speed=90.0)
    _rouler(v, 1.0, gaz=-1.0)
    _rouler(v, 0.5, gaz=-1.0, volant=1.0)
    assert 270.0 < v.heading < 360.0


def test_la_faible_adherence_fait_deraper():
    sur_rails, savonnette = Vehicle(grip=1.0), Vehicle(grip=0.1)
    for v in (sur_rails, savonnette):
        _rouler(v, 2.0)
        _rouler(v, 0.4, volant=1.0)
    assert abs(sur_rails.drift) < 5.0
    assert abs(savonnette.drift) > 4 * abs(sur_rails.drift) + 10.0


def test_les_surfaces_ralentissent_et_glissent():
    route, boue = Vehicle(max_speed=100.0), Vehicle(max_speed=100.0)
    _rouler(route, 2.0, sol=ROAD)
    _rouler(boue, 2.0, sol=MUD)
    assert boue.speed == pytest.approx(100.0 * MUD.speed)
    _rouler(route, 0.2, sol=MUD)                       # il entre dans la boue : il ralentit…
    assert 100.0 * MUD.speed < route.speed < 100.0     # …sans s'arrêter net
    glace = Vehicle(max_speed=100.0, grip=0.9)
    sec = Vehicle(max_speed=100.0, grip=0.9)
    for v, sol in ((glace, ICE), (sec, ROAD)):
        _rouler(v, 2.0, sol=sol)
        _rouler(v, 0.4, volant=1.0, sol=sol)
    assert abs(glace.drift) > 3 * abs(sec.drift)


# ── Les surfaces des tuiles ─────────────────────────────────────────────────

def _carte():
    """Carte 20 × 10 de cases de 16 : route, une bande de boue (colonnes 8 et
    9), de la glace à partir de la colonne 14."""
    doc = TilemapDocument(20, 10, 16, 16)
    doc.add_tileset(TilesetRef(1, "sols", "../assets/tilemaps/sols.png", 16, 16,
                               image_width=48, image_height=16))
    jeu = doc.tilesets[0]
    surfaces.set_surface(jeu, 1, MUD)
    surfaces.set_surface(jeu, 2, ICE)
    for j in range(10):
        for i in range(20):
            doc.layers[0].set(i, j, 1 + (1 if i in (8, 9) else 2 if i >= 14 else 0))
    return doc


def test_proprietes_de_surface_au_format_de_tiled():
    doc = _carte()
    jeu = doc.tilesets[0]
    assert surfaces.surface(jeu, 0) is None
    assert surfaces.surface(jeu, 1) == MUD
    brut = jeu.to_tiled()["tiles"]
    assert {"name": "vitesse", "type": "float", "value": MUD.speed} in brut[0]["properties"]
    assert {"name": "glisse", "type": "float", "value": ICE.slip} in brut[1]["properties"]
    jeu.extra["tiles"].append({"id": 0, "properties": [{"name": "speed", "value": "0,5"}]})
    assert surfaces.surface(jeu, 0) == Surface(speed=0.5)
    surfaces.set_surface(jeu, 1, None)
    assert surfaces.surface(jeu, 1) is None
    cases = surfaces.surface_cells(_carte())
    assert cases[(8, 3)] == MUD and cases[(15, 0)] == ICE and (0, 0) not in cases


def _projet(tmp_path, corps=False, **controleur):
    root, _ = core_project.create_project("course", tmp_path, template="Empty",
                                          width=320, height=160, languages=["fr"],
                                          default_lang="fr")
    parallax.write_png(root / "assets" / "tilemaps" / "sols.png", 48, 16,
                       lambda x, y: ((90, 90, 90, 255), (110, 80, 40, 255),
                                     (200, 230, 255, 255))[x // 16])
    _carte().save(root / "maps" / "piste.tmj")
    scene = SceneDocument.blank(name="main", width=320, height=160)
    carte = EntityData.create("Map", 0, 0)
    carte.add_component("TilemapRenderer").props["asset"] = "maps/piste.tmj"
    voiture = EntityData.create("Voiture", 24, 80)
    voiture.add_component("PlayerController").props.update(
        steering="vehicle", speed=100.0, acceleration=200.0, **controleur)
    if corps:
        voiture.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
        voiture.add_component("CircleCollider").props.update(radius=5.0)
        mur = EntityData.create("Mur", 100, 80)
        mur.add_component("RigidBody").props.update(is_static=True)
        mur.add_component("BoxCollider").props.update(width=8.0, height=160.0)
        scene.entities.append(mur)
    scene.entities += [carte, voiture]
    scene.save(root / core_project.MAIN_SCENE)
    return root


def _engine(root):
    engine = Engine(Project.load(str(root)))
    engine.start()
    return engine


def _tick(engine, secondes):
    for _ in range(round(secondes * 60)):
        engine.update(DT)


def test_le_monde_donne_la_surface_sous_un_point(tmp_path):
    engine = _engine(_projet(tmp_path))
    world = engine.world
    assert world.surface_at(24, 80) == ROAD
    assert world.surface_at(8 * 16 + 1, 80) == MUD
    assert world.surface_at(15 * 16, 10) == ICE
    assert world.surface_at(-50, -50) == ROAD           # hors de la carte
    engine.stop()


def test_le_joueur_conduit_sa_voiture(tmp_path):
    from pyglet.window import key
    engine = _engine(_projet(tmp_path, turn_speed=90.0))
    voiture = engine.entities.player
    assert voiture.vehicle is not None and voiture.vehicle.max_speed == 100.0
    engine.input.on_key_press(key.UP, 0)
    _tick(engine, 0.4)
    depart = voiture.entity.x
    assert depart > 24 + 10 and voiture.entity.y == pytest.approx(80)
    # La boue (colonnes 8 et 9) la ralentit.
    while voiture.entity.x < 8 * 16 + 4:
        _tick(engine, DT)
    _tick(engine, 0.3)
    assert voiture.vehicle.speed < 100.0 * 0.8
    # Elle tourne, et son image avec elle.
    engine.input.on_key_press(key.RIGHT, 0)
    _tick(engine, 0.5)
    rotation = voiture.entity.get_component("Transform").props["rotation"]
    assert 10.0 < rotation < 90.0 and math.isclose(rotation, voiture.vehicle.heading, abs_tol=0.01)
    engine.input.on_key_release(key.RIGHT, 0)
    engine.input.on_key_release(key.UP, 0)
    _tick(engine, 3.0)
    assert not voiture.moving
    engine.stop()


def test_un_mur_arrete_la_voiture(tmp_path):
    from pyglet.window import key
    engine = _engine(_projet(tmp_path, corps=True))
    voiture = engine.entities.player
    engine.input.on_key_press(key.UP, 0)
    _tick(engine, 1.5)
    assert voiture.entity.x < 100 - 4                  # contre le mur, pas au travers
    assert abs(voiture.vehicle.speed) < 100.0 * 0.5    # le choc lui a pris sa vitesse
    engine.input.on_key_release(key.UP, 0)
    engine.input.on_key_press(key.DOWN, 0)             # marche arrière : il se dégage
    _tick(engine, 1.0)
    assert voiture.entity.x < 80
    engine.stop()


# ── TileMapEd : la surface d'une tuile ──────────────────────────────────────

def test_surface_d_une_tuile_dans_tilemaped(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import TilemapEditorTab
    from orvyx.editor.ui.tabs.tilemap_editor.tileset_panel import SURFACE_PRESETS
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    app = OrvyxApp([])
    root = _projet(tmp_path)
    tab = TilemapEditorTab(app)
    try:
        doc = TilemapDocument.load_file(root / "maps" / "piste.tmj")
        doc.file_path = str(root / "maps" / "piste.tmj")
        tab._load_doc(doc)
        panneau = tab._tileset_panel
        # Libellés posés dès la création, sans attendre un changement de langue.
        assert panneau.solid_check.text() and panneau.surface_label.text()
        assert panneau.surface_combo.itemText(0)
        cles = [k for k, _ in SURFACE_PRESETS]
        panneau.select_gid(1)                                   # la route : rien
        assert panneau.surface_combo.currentData() == "road"
        panneau.select_gid(2)
        assert panneau.surface_combo.currentData() == "mud"
        panneau.select_gid(1)
        panneau.surface_combo.setCurrentIndex(cles.index("grass"))
        jeu = doc.tilesets[0]
        assert surfaces.surface(jeu, 0) == surfaces.GRASS and doc.modified
        tab._on_undo()
        assert surfaces.surface(jeu, 0) is None
        assert panneau.surface_combo.currentData() == "road"
        jeu.extra["tiles"].append({"id": 0, "properties": [{"name": "vitesse", "value": 0.7}]})
        panneau.refresh_solid()                                  # réglée dans Tiled
        assert panneau.surface_combo.currentData() == "custom"
        assert not panneau.grab().isNull()
    finally:
        tab.shutdown()
        tab.deleteLater()
        app.set_language("en")


# ── Tours de piste ──────────────────────────────────────────────────────────

def _porte(nom, x, y, ordre, **props):
    porte = EntityData.create(nom, x, y)
    porte.add_component("RaceGate").props.update(order=ordre, width=16.0, height=40.0, **props)
    return porte


def _circuit(tmp_path, tours=2, depart="auto", rotation=0.0, compte=0):
    """Ligne en (60, 80), passages 1 en (160, 20) et 3 en (260, 80) (un trou
    dans la suite : 2 manque) ; la voiture part en (24, 80)."""
    root = _projet(tmp_path)
    scene = SceneDocument.load(root / core_project.MAIN_SCENE)
    ligne = _porte("Ligne", 60, 80, 0)
    ligne.add_component("Race").props.update(
        laps=tours, start=depart, countdown=compte,
        on_lap=[{"action": "set", "var": "bip", "value": 1}],
        on_finish=[{"action": "set", "var": "arrivee", "value": 1}])
    un = _porte("Passage 1", 160, 20, 1)
    if rotation:
        un.get_component("Transform").props["rotation"] = rotation
    scene.entities += [ligne, un, _porte("Passage 3", 260, 80, 3)]
    scene.save(root / core_project.MAIN_SCENE)
    return root


def _aller(engine, x, y):
    voiture = engine.entities.player.entity
    voiture.x, voiture.y = x, y
    _tick(engine, 0.1)


def _un_tour(engine):
    for x, y in ((160, 20), (300, 20), (260, 80), (300, 140), (60, 80), (100, 80)):
        _aller(engine, x, y)


def test_format_du_chrono():
    from orvyx.runtime.managers.race import format_time
    assert format_time(65.326) == "1:05.32" and format_time(0) == "0:00.00"
    assert format_time(600.0) == "10:00.00"


def test_un_tour_compte_seulement_dans_l_ordre(tmp_path):
    engine = _engine(_circuit(tmp_path))
    course, jeu = engine.race, engine.scripts.game
    assert course.active and course.running and course.checkpoints == [1, 3]
    tours, arrivees = [], []
    engine.events.subscribe("race.lap", lambda e, n, t: tours.append(n))
    engine.events.subscribe("race.finished", lambda e, t, p: arrivees.append(p))
    assert (jeu["tour"], jeu["tours"], jeu["meilleur_tour"]) == (1, 2, "-")
    _aller(engine, 60, 80)                     # la ligne, sans avoir fait le tour : rien
    _aller(engine, 260, 80)                    # le passage 3 avant le 1 : rien
    _aller(engine, 60, 120)
    _aller(engine, 60, 80)
    assert tours == [] and course.racer(engine.entities.player.entity).next == 1
    _aller(engine, 100, 80)
    _un_tour(engine)
    assert tours == [1] and jeu["tour"] == 2 and jeu.get("bip") == 1
    assert jeu["meilleur_tour"] != "-" and jeu["chrono"] > jeu["chrono_tour"]
    _un_tour(engine)
    assert tours == [1, 2] and arrivees == [1] and jeu.get("arrivee") == 1
    assert course.finished() and jeu["tour"] == 2
    chrono = jeu["chrono"]
    _tick(engine, 1.0)                         # arrivé : son chrono ne bouge plus
    assert jeu["chrono"] == chrono
    engine.stop()


def test_course_lancee_par_action_et_porte_tournee(tmp_path):
    engine = _engine(_circuit(tmp_path, tours=1, depart="actions", rotation=90.0))
    course = engine.race
    assert not course.running
    _tick(engine, 0.5)
    assert engine.scripts.game["chrono"] == "0:00.00"
    assert engine.actions.run({"action": "race"}) and course.running
    # Tournée d'un quart de tour, la porte 1 est couchée : 40 de large, 16 de haut.
    _aller(engine, 160 + 15, 20)
    assert course.racer(engine.entities.player.entity).next == 3
    for x, y in ((260, 80), (60, 120), (60, 80)):
        _aller(engine, x, y)
    assert course.finished()
    assert engine.actions.run({"if": {"check": "race_finished"},
                               "then": [{"action": "set", "var": "ok", "value": 1}]})
    assert engine.scripts.game.get("ok") == 1
    engine.actions.run({"action": "race", "run": False})
    assert not course.running
    engine.stop()


def test_classement(tmp_path):
    engine = _engine(_circuit(tmp_path))
    course = engine.race
    rival = EntityData.create("Rival", 24, 80)
    engine.add_entity(rival)
    course.join(rival)
    _aller(engine, 100, 80)
    assert course.place_of(engine.entities.player.entity) == 1 and course.place_of(rival) == 2
    rival.x, rival.y = 160, 20                  # il passe le 1 : devant
    _tick(engine, 0.1)
    assert course.place_of(rival) == 1
    engine.stop()


def test_verifications_de_la_course(tmp_path):
    from orvyx.core.checks import WARNING, check_project
    root = _circuit(tmp_path)
    assert [p for p in check_project(root) if p.where != "i18n"] == []
    scene = SceneDocument.load(root / core_project.MAIN_SCENE)
    ligne = next(e for e in scene.all_entities() if e.name == "Ligne")
    ligne.get_component("RaceGate").props["order"] = 2
    ligne.get_component("Race").props["on_finish"] = [{"action": "inconnue"}]
    autre = EntityData.create("Autre", 0, 0)
    autre.add_component("Race")
    scene.entities.append(autre)
    scene.save(root / core_project.MAIN_SCENE)
    messages = [(p.severity, p.message) for p in check_project(root)]
    assert any(s == WARNING and "ligne d'arrivée" in m for s, m in messages)
    assert any(s == WARNING and "plusieurs réglages" in m for s, m in messages)
    assert any("on_finish" in m for _, m in messages)


# ── Départ et adversaires ───────────────────────────────────────────────────

def test_compte_a_rebours_puis_depart(tmp_path):
    from pyglet.window import key
    engine = _engine(_circuit(tmp_path, compte=3))
    course, jeu = engine.race, engine.scripts.game
    comptes = []
    engine.events.subscribe("race.countdown", lambda n: comptes.append(n))
    assert course.holding and not course.running and jeu["depart"] == "3"
    engine.input.on_key_press(key.UP, 0)
    _tick(engine, 1.5)
    voiture = engine.entities.player
    assert voiture.entity.x == pytest.approx(24) and jeu["depart"] == "2"   # sur la grille
    assert jeu["chrono"] == "0:00.00"
    _tick(engine, 1.6)
    assert course.running and jeu["depart"] == "Partez !" and comptes == [2, 1]
    assert voiture.entity.x > 24
    _tick(engine, 1.2)
    assert jeu["depart"] == ""
    engine.stop()


def _piste(tmp_path, pilotes=1):
    """Boucle : ligne en (60, 80), passages 1 (290, 80), 2 (290, 25), 3 (30, 25)."""
    root = _projet(tmp_path)
    scene = SceneDocument.load(root / core_project.MAIN_SCENE)
    ligne = _porte("Ligne", 60, 80, 0)
    ligne.add_component("Race").props.update(laps=2, countdown=0)
    scene.entities += [ligne]
    for i, (x, y) in enumerate(((290, 80), (290, 25), (30, 25)), 1):
        porte = _porte(f"Passage {i}", x, y, i)
        porte.get_component("RaceGate").props.update(width=40.0, height=40.0)
        scene.entities.append(porte)
    for i in range(pilotes):
        rival = EntityData.create(f"Rival {i + 1}", 30, 70 + 20 * i)
        rival.add_component("RaceDriver").props.update(speed=90.0 + 10 * i)
        scene.entities.append(rival)
    scene.save(root / core_project.MAIN_SCENE)
    return root


def test_un_adversaire_fait_la_course_seul(tmp_path):
    engine = _engine(_piste(tmp_path, pilotes=2))
    course, jeu = engine.race, engine.scripts.game
    assert len(course.drivers) == 2 and jeu["coureurs"] == 3
    arrivees = []
    engine.events.subscribe("race.finished", lambda e, t, p: arrivees.append((e.name, p)))
    for _ in range(60 * 60):
        engine.update(DT)
        if len(arrivees) == 2:
            break
    assert [n for n, _ in arrivees] == ["Rival 2", "Rival 1"], arrivees   # le plus rapide d'abord
    rival = next(e for e in engine.scene.all_entities() if e.name == "Rival 1")
    assert rival.get_component("Transform").props["rotation"] != 0.0
    assert jeu["place"] == 3                    # le joueur n'a pas bougé : dernier
    engine.stop()


def test_un_adversaire_bloque_recule(tmp_path):
    root = _piste(tmp_path)
    scene = SceneDocument.load(root / core_project.MAIN_SCENE)
    rival = next(e for e in scene.all_entities() if e.name == "Rival 1")
    rival.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    rival.add_component("CircleCollider").props.update(radius=5.0)
    mur = EntityData.create("Mur", 120, 80)                 # en travers, devant lui
    mur.add_component("RigidBody").props.update(is_static=True)
    mur.add_component("BoxCollider").props.update(width=8.0, height=60.0)
    scene.entities.append(mur)
    scene.save(root / core_project.MAIN_SCENE)
    engine = _engine(root)
    pilote = next(iter(engine.race.drivers.values()))
    recule = False
    for _ in range(60 * 6):
        engine.update(DT)
        recule = recule or pilote.reverse > 0.0
    assert recule
    engine.stop()


# ── Modèle de projet Course ─────────────────────────────────────────────────

def _modele(tmp_path):
    root, data = core_project.create_project("course", tmp_path, template="Racing",
                                             width=1280, height=720, languages=["fr"],
                                             default_lang="fr")
    return root, data


def conduire(engine, secondes, fini):
    """Pilote le joueur au clavier : il vise le prochain passage, lève le
    pied dans les virages serrés ; rend vrai dès que ``fini()``."""
    from pyglet.window import key
    inp = engine.input
    tenues: set = set()
    for _ in range(round(secondes * 60)):
        joueur = engine.entities.player
        coureur = engine.race.racer(joueur.entity)
        voulues = set()
        cible = engine.race._target(coureur) if coureur is not None else None
        if cible is not None and not coureur.finished:
            v = joueur.vehicle
            angle = math.degrees(math.atan2(cible[1] - joueur.entity.y, cible[0] - joueur.entity.x))
            ecart = (angle - v.heading + 180.0) % 360.0 - 180.0
            if ecart > 6:
                voulues.add(key.RIGHT)
            elif ecart < -6:
                voulues.add(key.LEFT)
            voulues.add(key.UP if abs(ecart) < 70 or v.speed < 40 else key.DOWN)
        for k in tenues - voulues:
            inp.on_key_release(k, 0)
        for k in voulues - tenues:
            inp.on_key_press(k, 0)
        tenues = voulues
        engine.update(DT)
        if fini():
            return True
    return False


def test_modele_course(tmp_path):
    from orvyx.core import race_template
    from orvyx.core.checks import ERROR, check_project
    root, data = _modele(tmp_path)
    assert data["engine"]["gravity"] is False
    assert not [p for p in check_project(root) if p.severity == ERROR]
    scene = SceneDocument.load(root / core_project.MAIN_SCENE)
    portes = {e.get_component("RaceGate").props["order"]: e for e in scene.all_entities()
              if e.has_component("RaceGate")}
    assert sorted(portes) == list(range(8))
    ligne = portes[0].get_component("RaceGate").props
    assert (ligne["width"], ligne["height"]) == (16.0, 48.0)       # en travers de la route
    sept = portes[7].get_component("RaceGate").props
    assert (sept["width"], sept["height"]) == (48.0, 16.0)
    assert len([e for e in scene.all_entities() if e.has_component("RaceDriver")]) == 3
    carte = TilemapDocument.load_file(root / "maps" / "main.tmj")
    jeu = carte.tilesets[0]
    assert surfaces.surface(jeu, race_template.MUD) == surfaces.MUD
    assert race_template.gate_rect(list(race_template.STARTER_TRACK), 12, 4) == \
        (12.5 * 16, 4.5 * 16, 16.0, 48.0)


def test_le_modele_se_court_jusqu_a_l_arrivee(tmp_path):
    root, _ = _modele(tmp_path)
    engine = _engine(root)
    jeu = engine.scripts.game
    assert engine.race.holding and jeu["depart"] == "3" and jeu["coureurs"] == 4
    arrivees = []
    engine.events.subscribe("race.finished", lambda e, t, p: arrivees.append(e.name))
    assert conduire(engine, 150.0, lambda: "finish" in engine.screens.names), arrivees
    assert "Player" in arrivees
    assert jeu["meilleur_tour"] != "-" and 1 <= jeu["place"] <= 4
    engine.stop()
