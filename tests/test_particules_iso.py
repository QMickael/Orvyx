"""Sprint 19 : particules en isométrique (hauteur d'un émetteur de carte, montée à l'écran)."""

from orvyx.core import iso_template
from orvyx.core import project as core_project
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime.engine import Engine
from orvyx.runtime.project import Project


def _jeu(tmp_path, hauteur):
    root, _ = core_project.create_project("Iso", tmp_path, template="RPG", view="isometric")
    carte = TilemapDocument.load(root / iso_template.MAP_FILE)
    calque = next(layer for layer in carte.layers if getattr(layer, "name", "") == "Événements")
    calque.add_object(TilemapObject(0, "Cheminée", "point", 200, 200, properties={
        "particules": "fumée", "hauteur": hauteur, "debit": 30}))
    carte.save(root / iso_template.MAP_FILE)
    engine = Engine(Project.load(str(root)))
    engine.particles.rng.seed(2)
    engine.start()
    return engine


def test_la_cheminee_fume_au_dessus_du_toit(tmp_path):
    engine = _jeu(tmp_path, 40)
    [cheminee] = [e for e in engine.particles.emitters if not e.screen]
    assert (cheminee.x, cheminee.y) == (160, 160)           # 40 px plus haut à l'écran
    proj = engine.render.projection
    assert proj.to_screen(160, 160)[1] == proj.to_screen(200, 200)[1] - 40


def test_la_fumee_monte_a_l_ecran(tmp_path):
    engine = _jeu(tmp_path, 0)
    for _ in range(90):
        engine.update(1 / 60)
    proj = engine.render.projection
    depart = proj.to_screen(200, 200)
    dots = [d for d in engine.render.owned(engine.particles) if getattr(d, "x", None) is not None]
    assert dots
    hauts = [proj.to_screen(d.x, d.y) for d in dots]
    # la fumée monte (y de l'écran plus petit) et ne file pas loin sur le côté
    assert all(sy <= depart[1] + 1 for _, sy in hauts)
    assert max(abs(sx - depart[0]) for sx, _ in hauts) < 40
