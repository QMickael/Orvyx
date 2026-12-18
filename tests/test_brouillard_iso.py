"""Stratégie sur une carte isométrique : brouillard en losanges, minicarte en
losange, sélection et ordres à la souris."""

import pytest
from aide_iso_strategie import ecran, projet, unite
from test_strategie import _e

from orvyx.runtime.managers import fog as brouillard
from orvyx.runtime.managers.fog import CELL


def _clic(engine, x, y, bouton=1):
    px, py = ecran(engine, x, y)
    engine.input.on_mouse_motion(px, py, 0, 0)
    engine.input.on_mouse_press(px, py, bouton, 0)
    engine.update(1 / 60)
    engine.input.on_mouse_release(px, py, bouton, 0)
    engine.update(1 / 60)


def test_le_brouillard_couvre_la_carte_en_losanges(tmp_path):
    engine = projet(tmp_path, [unite("Moi", 200, 200), unite("Lui", 600, 600, 2)])
    fog = engine.fog
    assert engine.world.projection is not None and fog.active
    assert (fog.cols, fog.rows) == (768 // CELL, 768 // CELL)          # l'espace de la carte
    assert fog.visible_at(200, 200) and fog.state_at(600, 600) == brouillard.UNSEEN
    assert not fog.shown(_e(engine, "Lui"))
    case = engine.render.add_patch(object(), 0, 0, CELL, CELL, (0, 0, 0, 255))
    coins = case.corners()                                              # (y de pyglet)
    assert coins == [(0, 0), (CELL, -CELL / 2), (0, -CELL), (-CELL, -CELL / 2)]


def test_selection_et_ordres_a_la_souris(tmp_path):
    engine = projet(tmp_path, [unite("Moi", 200, 200, attaque=False),
                               unite("Toi", 230, 180, attaque=False)])
    moi, toi = _e(engine, "Moi", "Toi")
    _clic(engine, 200, 200)
    assert engine.units.selection == [moi]
    # Un rectangle tiré à l'écran autour des deux unités.
    xs, ys = zip(*(engine.camera.world_to_screen(e.x, e.y) for e in (moi, toi)))
    hauteur = engine.view_size[1]
    engine.input.on_mouse_motion(min(xs) - 12, hauteur - (min(ys) - 12), 0, 0)
    engine.input.on_mouse_press(min(xs) - 12, hauteur - (min(ys) - 12), 1, 0)
    engine.update(1 / 60)
    engine.input.on_mouse_drag(max(xs) + 12, hauteur - (max(ys) + 12), 0, 0, 1, 0)
    engine.update(1 / 60)
    engine.input.on_mouse_release(max(xs) + 12, hauteur - (max(ys) + 12), 1, 0)
    engine.update(1 / 60)
    assert {e.name for e in engine.units.selection} == {"Moi", "Toi"}
    engine.units.select([moi])
    _clic(engine, 280, 240, bouton=4)
    for _ in range(180):
        engine.update(1 / 60)
    assert moi.x == pytest.approx(280, abs=6) and moi.y == pytest.approx(240, abs=6)


def test_la_minicarte_montre_le_losange(tmp_path):
    engine = projet(tmp_path, [unite("Moi", 200, 200, attaque=False)])
    mini = engine.minimap
    a = mini.area
    assert (a.x1 - a.x0) == pytest.approx(2 * (a.y1 - a.y0))          # carte 2:1 à l'écran
    for point in ((0, 0), (768, 0), (0, 768), (300, 500)):
        assert mini.to_world(*mini.to_map(*point)) == pytest.approx(point)
    haut, droite = mini.to_map(0, 0), mini.to_map(768, 0)
    assert haut[1] == pytest.approx(a.y0) and droite[0] == pytest.approx(a.x1)
    assert all(0 <= v <= 768 for v in mini.to_world(a.x0, a.y0))       # hors du losange : gardé
    # Bandes du brouillard : sur une même ligne de l'écran, sans trou.
    bandes = [b for b in mini._fog_runs(engine.fog)]
    assert bandes and all(x1 > x0 and y1 > y0 for _, x0, y0, x1, y1 in bandes)
    hauteurs = {round(y1 - y0, 6) for _, _, y0, _, y1 in bandes}
    assert hauteurs == {round(CELL * mini._scale / 2, 6)}
    # Clic sur la minicarte : la vue va au point de la carte.
    sx, sy = mini.to_map(500, 300)
    engine.input.on_mouse_motion(sx, engine.view_size[1] - sy, 0, 0)
    engine.input.on_mouse_press(sx, engine.view_size[1] - sy, 1, 0)
    engine.update(1 / 60)
    engine.input.on_mouse_release(sx, engine.view_size[1] - sy, 1, 0)
    engine.update(1 / 60)
    left, top, w, h = engine.camera.view_rect()
    centre = engine.world.projection.to_map(left + w / 2, top + h / 2)
    assert centre == pytest.approx((500, 300), abs=4)


def test_le_brouillard_suit_les_unites(tmp_path):
    engine = projet(tmp_path, [unite("Moi", 200, 200, attaque=False),
                               unite("Lui", 520, 520, 2, attaque=False)])
    moi, lui = _e(engine, "Moi", "Lui")
    engine.units.order_move([moi], (470, 470))
    for _ in range(60 * 8):
        engine.update(1 / 60)
    assert engine.fog.shown(lui)
    engine.units.order_move([moi], (200, 200))
    for _ in range(60 * 8):
        engine.update(1 / 60)
    assert engine.fog.state_at(520, 520) == brouillard.EXPLORED and not engine.fog.shown(lui)


def test_une_unite_cachee_cache_aussi_son_ombre(tmp_path):
    engine = projet(tmp_path, [unite("Moi", 200, 200, attaque=False),
                               unite("Lui", 600, 600, 2, attaque=False)])
    moi, lui = _e(engine, "Moi", "Lui")
    engine.update(1 / 60)
    ombre = engine.entities.find(lui.uid).shadow
    assert ombre is not None and not ombre.visible                  # l'ennemi est dans le brouillard
    assert engine.entities.find(moi.uid).shadow.visible
    engine.units.order_move([moi], (550, 550))
    for _ in range(60 * 8):
        engine.update(1 / 60)
    assert engine.fog.shown(lui) and ombre.visible


def test_les_pieds_d_un_batiment_au_centre_de_son_emprise(tmp_path):
    """Réglage « pieds » du Sprite : l'image descend d'autant, la position (le
    centre de l'emprise) reste où elle est."""
    sol = unite("Au sol", 200, 200, attaque=False)
    haut = unite("Pieds", 200, 200, attaque=False)
    haut.get_component("Sprite").props["foot"] = 6.0
    engine = projet(tmp_path, [sol, haut])
    a, b = (engine.entities.find(e.uid).drawable for e in _e(engine, "Au sol", "Pieds"))
    (xa, ya), (xb, yb) = a.screen_position(), b.screen_position()
    assert xa == xb and yb == pytest.approx(ya + 6.0)
    assert (b.x, b.y) == (200, 200)


def test_la_barre_de_vie_au_dessus_de_l_image(tmp_path):
    """En isométrique, la barre de vie est centrée au-dessus de l'image posée
    sur ses pieds, pas sur les coins du losange de l'emprise."""
    moi = unite("Moi", 300, 300, attaque=False)
    engine = projet(tmp_path, [moi])
    moi = _e(engine, "Moi")
    engine.units.select([moi])
    engine.update(1 / 60)
    fond = engine.units._bars[moi.uid][0]
    x, pieds = engine.camera.world_to_screen(moi.x, moi.y)
    hauteur = 12 * engine.camera.zoom                       # l'image fait 8 × 12
    assert fond.x + fond.width / 2 == pytest.approx(x)
    assert fond.y < pieds - hauteur + 1


def _clic_ecran(engine, sx, sy, bouton=1):
    """Clic au point (sx, sy) de l'écran (pixels de l'interface, y vers le bas)."""
    px, py = sx, engine.view_size[1] - sy
    engine.input.on_mouse_motion(px, py, 0, 0)
    engine.input.on_mouse_press(px, py, bouton, 0)
    engine.update(1 / 60)
    engine.input.on_mouse_release(px, py, bouton, 0)
    engine.update(1 / 60)


def _grand(root):
    """Une unité haute de 40 px, plus étroite que son image (marges
    transparentes) ; sans minicarte (dans la petite vue des tests, elle
    couvrirait les clics)."""
    from PIL import Image

    from orvyx.core.scene import SceneDocument
    img = Image.new("RGBA", (20, 40), (0, 0, 0, 0))
    img.paste((40, 60, 200, 255), (6, 0, 14, 40))
    img.save(root / "assets" / "u.png")
    chemin = root / "scenes" / "plaine.scene"
    scene = SceneDocument.load(chemin)
    for e in scene.all_entities():
        if e.has_component("Camera"):
            e.get_component("Camera").props["minimap"] = False
    scene.save(chemin)


def test_on_choisit_une_unite_en_cliquant_sur_son_corps(tmp_path):
    from aide_iso_strategie import ecrire

    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    root = ecrire(tmp_path, [unite("Moi", 200, 200, attaque=False),
                             unite("Voisin", 240, 200, attaque=False)])
    _grand(root)
    engine = Engine(Project.load(str(root)))
    engine.start()
    engine.update(1 / 60)
    moi, voisin = _e(engine, "Moi", "Voisin")
    x0, y0, x1, y1 = engine.units.drawn_box(moi)
    fx, fy = engine.camera.world_to_screen(moi.x, moi.y)
    assert (x1 - x0) == pytest.approx(8, abs=0.6) and y1 == pytest.approx(fy, abs=0.6)
    _clic_ecran(engine, fx, fy - 32)                               # la tête, loin de l'emprise
    assert engine.units.selection == [moi]
    ring = engine.units._rings[moi.uid]
    assert (ring.x, ring.y) == (moi.x, moi.y)                       # l'anneau sous les pieds
    _clic_ecran(engine, fx + 7, fy - 20)                           # à côté du corps : rien
    assert engine.units.selection == []


def test_la_silhouette_devant_l_emporte(tmp_path):
    from aide_iso_strategie import ecrire

    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    # Même colonne à l'écran : « Devant » est plus bas, donc devant « Derriere ».
    root = ecrire(tmp_path, [unite("Derriere", 200, 200, attaque=False),
                             unite("Devant", 212, 212, attaque=False)])
    _grand(root)
    engine = Engine(Project.load(str(root)))
    engine.start()
    engine.update(1 / 60)
    derriere, devant = _e(engine, "Derriere", "Devant")
    a, b = engine.units.drawn_box(derriere), engine.units.drawn_box(devant)
    assert a[0] == pytest.approx(b[0]) and b[1] > a[1]
    _clic_ecran(engine, (b[0] + b[2]) / 2, b[1] + 2)                # là où les deux se recouvrent
    assert engine.units.selection == [devant]
    _clic_ecran(engine, (a[0] + a[2]) / 2, a[1] + 2)                # au-dessus : seul celui de derrière
    assert engine.units.selection == [derriere]
