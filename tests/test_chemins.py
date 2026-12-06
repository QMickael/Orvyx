"""Recherche de chemin (Sprint 10, ticket 10.10) : grille et A* purs, grille tirée
des murs des cartes et mise en cache, contournement par le Brain (poursuite,
retour au poste, ronde), repli sur l'évitement, tracé de débogage."""

import json
import math

import pytest
from test_ia_comportements import _aller, _bete, _distance, _engine, _entite, _tick

from orvyx.core import project as core_project
from orvyx.core.scene import ComponentData, EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime import pathfinding as pf

# Mur en U autour de (200, 120), ouvert à droite : x 170-240, y 80-160, 8 px d'épaisseur.
U = ((170, 80, 8, 80), (170, 80, 70, 8), (170, 152, 70, 8))


def _carte(texte):
    """Grille depuis un dessin : ``#`` bloqué, ``.`` libre (cases de 10 px)."""
    lignes = texte.strip().splitlines()
    murs = {(c, r) for r, ligne in enumerate(lignes) for c, ch in enumerate(ligne) if ch == "#"}
    return pf.Grid.build((0, 0, 10 * len(lignes[0]), 10 * len(lignes)), 10,
                         lambda x, y: (int(x // 10), int(y // 10)) in murs)


# ── Grille et A* ────────────────────────────────────────────────────────────

def test_grille():
    g = _carte("""
.....
.##..
.....
""")
    assert (g.cols, g.rows) == (5, 3)
    assert g.free((0, 0)) and not g.free((1, 1)) and not g.free((5, 0)) and not g.free((-1, 0))
    assert g.cell_of((15, 25)) == (1, 2) and g.center((1, 2)) == (15, 25)
    assert g.nearest_free((1, 1)) in ((1, 0), (1, 2), (0, 1))
    assert g.nearest_free((1, 1), radius=0) is None
    assert g.clear_line((0, 0), (4, 0)) and not g.clear_line((0, 1), (4, 1))


def test_astar_contourne_et_ne_coupe_pas_les_coins():
    g = _carte("""
.....
.###.
.#...
.#.#.
.....
""")
    chemin = pf.astar(g, (2, 2), (0, 0))
    assert chemin[0] == (2, 2) and chemin[-1] == (0, 0)
    assert all(g.free(c) for c in chemin)
    for (ax, ay), (bx, by) in zip(chemin, chemin[1:]):
        assert max(abs(bx - ax), abs(by - ay)) == 1                  # des pas voisins
        if ax != bx and ay != by:                                    # diagonale : coins libres
            assert g.free((bx, ay)) and g.free((ax, by))
    longueur = sum(math.hypot(bx - ax, by - ay) for (ax, ay), (bx, by) in zip(chemin, chemin[1:]))
    assert longueur == pytest.approx(8)                              # le plus court (8 pas droits)
    assert pf.astar(g, (0, 0), (0, 0)) == [(0, 0)]
    assert pf.astar(g, (1, 1), (0, 0)) is None                       # départ dans un mur


def test_pas_de_chemin():
    g = _carte("""
..#..
..#..
..#..
""")
    assert pf.astar(g, (0, 0), (4, 0)) is None
    assert pf.find_path(g, (5, 5), (45, 5)) is None
    assert pf.astar(_carte("." * 50 + "\n" + "." * 50), (0, 0), (49, 1), max_visited=5) is None


def test_lissage_et_points_du_monde():
    g = _carte("""
..........
..........
..........
""")
    assert pf.find_path(g, (5, 5), (95, 25)) == [(95, 25)]           # tout droit : le but seul
    g = _carte("""
....#.....
....#.....
..........
""")
    chemin = pf.find_path(g, (5, 5), (95, 5))
    assert chemin[-1] == (95, 5) and len(chemin) <= 3
    cases = [g.cell_of(p) for p in [(5, 5), *chemin]]
    assert all(g.clear_line(a, b) for a, b in zip(cases, cases[1:]))
    # Un but dans un mur : ramené à la case libre la plus proche.
    chemin = pf.find_path(g, (5, 5), (45, 5))
    assert g.free(g.cell_of(chemin[-1])) and chemin[-1] != (45, 5)


# ── Moteur ──────────────────────────────────────────────────────────────────

def _projet(tmp_path, betes, heros=(60, 120), murs=U):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty", width=320,
                                          height=240, fps=60, languages=["fr"],
                                          default_lang="fr")
    carte = TilemapDocument(20, 15)
    calque = carte.add_object_layer("Collisions")
    for i, mur in enumerate(murs):
        calque.add_object(TilemapObject(0, f"Mur {i}", "rect", *mur))
    events = carte.add_object_layer("Événements")
    for i, (x, y) in enumerate(((205, 120), (290, 120)), 1):
        events.add_object(TilemapObject(0, f"Ronde {i}", "point", x, y))
    (root / "maps").mkdir()
    carte.save(root / "maps" / "carte.tmj")
    scene = SceneDocument.blank("village", 320, 240)
    entite = EntityData.create("Carte")
    entite.add_component("TilemapRenderer").props["asset"] = "maps/carte.tmj"
    scene.add_entity(entite)
    h = EntityData.create("Héros", *heros)
    h.tags = ["joueur"]
    h.add_component("PlayerController").props["speed"] = 60.0
    h.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    h.add_component("BoxCollider").props.update(width=10.0, height=6.0)
    scene.add_entity(h)
    for bete in betes:
        scene.add_entity(bete)
    scene.save(root / "scenes" / "village.scene")
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["scenes"] = ["scenes/village.scene"]
    data["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(data))
    return root


def _loup(**reglages):
    return _bete("Loup", 200, 120, **{"behaviour": "chase", "calm": "idle", "sight": 400,
                                      "give_up": 500, "run_speed": 60, **reglages})


def test_le_composant_a_une_taille_de_case():
    assert ComponentData.make("Brain").props["grid"] == 8.0


def test_grille_du_monde_en_cache(tmp_path):
    engine = _engine(_projet(tmp_path, [_loup()]))
    grille = engine.ai.grid(8, (3, 3))
    assert (grille.cols, grille.rows) == (40, 30)
    assert not grille.free(grille.cell_of((173, 120)))               # le mur
    assert grille.free(grille.cell_of((164, 124)))                   # à 6 px du mur…
    assert not engine.ai.grid(8, (7, 3)).free(grille.cell_of((164, 124)))  # …trop large
    assert engine.ai.grid(8, (3, 7)).free(grille.cell_of((164, 124)))      # la hauteur, non
    assert grille.free(grille.cell_of((200, 120)))                   # dans le U
    assert engine.ai.grid(8, (3, 3)) is grille                       # en cache
    assert engine.ai.grid(16, (3, 3)) is not grille
    engine.level.change("scenes/village.scene")                      # le monde est rechargé
    _tick(engine, 0.05)
    assert engine.ai.grid(8, (3, 3)) is not grille


def test_le_loup_contourne_un_mur_en_u(tmp_path):
    """Critère : un loup placé derrière un mur en U rejoint le héros en le
    contournant."""
    engine = _engine(_projet(tmp_path, [_loup()]))
    loup, heros = _entite(engine, "Loup"), _entite(engine, "Héros")
    engine.ai.brain(loup).mode = "chase"
    xs = []
    for _ in range(10 * 60):
        engine.update(1 / 60)
        xs.append(loup.x)
        if _distance(loup, heros) < 20:
            break
    assert _distance(loup, heros) < 20
    assert max(xs) > 240                                             # sorti par l'ouverture du U


def test_sans_recherche_de_chemin_il_reste_coince(tmp_path):
    """``grid`` à 0 : l'évitement seul ne sort pas du U (ce que corrige le ticket)."""
    engine = _engine(_projet(tmp_path, [_loup(grid=0)]))
    loup, heros = _entite(engine, "Loup"), _entite(engine, "Héros")
    engine.ai.brain(loup).mode = "chase"
    _tick(engine, 6)
    assert _distance(loup, heros) > 40 and not engine.ai.brain(loup).route


def test_la_poursuite_suit_le_joueur_qui_bouge(tmp_path):
    engine = _engine(_projet(tmp_path, [_loup()]))
    loup, heros = _entite(engine, "Loup"), _entite(engine, "Héros")
    brain = engine.ai.brain(loup)
    brain.mode = "chase"
    _tick(engine, 0.5)
    assert brain.route and brain.route_goal == pytest.approx((60, 120))
    _aller(engine, heros, 60, 210)                                   # le héros descend
    _tick(engine, 0.5)
    assert brain.route_goal == pytest.approx((60, 210))              # chemin recalculé
    _tick(engine, 8)
    assert _distance(loup, heros) < 20


def test_retour_au_poste_par_le_chemin(tmp_path):
    engine = _engine(_projet(tmp_path, [_loup(behaviour="return")], heros=(20, 20)))
    loup = _entite(engine, "Loup")
    _aller(engine, loup, 120, 120)                                   # de l'autre côté du U
    _tick(engine, 10)
    assert _distance(loup, EntityData.create("Poste", 200, 120)) < 8


def test_ronde_qui_passe_derriere_le_mur(tmp_path):
    engine = _engine(_projet(tmp_path, [_loup(behaviour="patrol", path="Ronde", pause=0.1,
                                              speed=60)], heros=(20, 20)))
    loup = _entite(engine, "Loup")
    _aller(engine, loup, 120, 120)                                   # hors du U
    brain = engine.ai.brain(loup)
    brain.step, brain.target = 0, None                               # vers « Ronde 1 », dans le U
    vus = set()
    for _ in range(12 * 60):
        engine.update(1 / 60)
        if _distance(loup, EntityData.create("p", 205, 120)) < 8:
            vus.add(1)
        if _distance(loup, EntityData.create("p", 290, 120)) < 8:
            vus.add(2)
    assert vus == {1, 2}


def test_repli_sans_chemin(tmp_path):
    """Héros enfermé : aucun chemin, le loup reprend l'évitement sans planter."""
    boite = ((30, 90, 60, 8), (30, 150, 60, 8), (30, 90, 8, 68), (82, 90, 8, 68))
    engine = _engine(_projet(tmp_path, [_loup()], murs=boite))
    loup = _entite(engine, "Loup")
    brain = engine.ai.brain(loup)
    brain.mode = "chase"
    assert engine.ai.find_path(brain, (60, 120)) is None
    _tick(engine, 2)
    assert brain.route == [] and loup.x < 200                        # il s'approche quand même


def test_trace_de_debogage(tmp_path):
    engine = _engine(_projet(tmp_path, [_loup()]))
    engine.debug = {"ai"}
    loup = _entite(engine, "Loup")
    engine.ai.brain(loup).mode = "chase"
    _tick(engine, 0.2)
    points = engine.render.owned(engine.ai._routes_owner)
    assert len(points) > len(engine.ai.brain(loup).route) >= 2
    engine.ai.brain(loup).mode = "calm"
    engine.ai._drop_route(engine.ai.brain(loup))
    engine.update(1 / 60)
    assert engine.render.owned(engine.ai._routes_owner) == []
