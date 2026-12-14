"""La démo shoot'em up « Escadrille » livrée avec Orvyx."""

import json
import math
from pathlib import Path

import pytest
from pyglet.window import key

import orvyx
from orvyx.core.checks import check_project
from orvyx.runtime.engine import Engine
from orvyx.runtime.managers.health import collider_box
from orvyx.runtime.project import Project

DEMO = Path(orvyx.__file__).parent / "examples" / "shmup"


@pytest.fixture
def engine():
    engine = Engine(Project.load(str(DEMO)))
    engine.start()
    assert engine.screens.top is not None                           # le menu titre…
    engine.screens.reset()                                          # …fermé : le jeu tourne
    yield engine
    engine.stop()


class Pilote:
    """Un joueur sans script : il tire sans arrêt et, à chaque image, choisit
    parmi les neuf directions celle qui l'éloigne le plus des tirs ennemis et
    des ennemis (prévus une demi-seconde à l'avance), en restant à hauteur de
    l'ennemi le plus proche ou de l'objet à ramasser."""

    STEP = 10.0

    def __init__(self, engine) -> None:
        self.engine, self.held, self.t = engine, set(), 0.0

    def keys(self, want: set) -> None:
        inp = self.engine.input
        for k in self.held - want:
            inp.on_key_release(k, 0)
        for k in want - self.held:
            inp.on_key_press(k, 0)
        self.held = set(want)

    def danger(self, x: float, y: float) -> float:
        """Plus petit écart prévu entre ``(x, y)`` et un danger (-1 : un mur)."""
        e = self.engine
        if e.physics.wall_in_box(x, y, 9, 7):
            return -1.0
        worst = math.inf
        for b in e.projectiles.bullets:
            if b.target == "player":
                for k in range(0, 31, 3):
                    t = k / 60
                    worst = min(worst, math.hypot(b.x + b.vx * t - x, b.y + b.vy * t - y) + t * 20)
        for a in e.entities.actors:
            if a.kind == "enemy" and not e.health.is_dead(a.entity):
                box = collider_box(a.entity)
                gap = math.hypot(max(box.x0 - x, x - box.x1, 0.0), max(box.y0 - y, y - box.y1, 0.0))
                worst = min(worst, gap * 0.8)
        return worst

    def choose(self) -> set:
        e = self.engine
        p = e.entities.player.entity
        left, top, width, height = e.camera.view_rect()
        foes = [a.entity for a in e.entities.actors if a.kind == "enemy"
                and not e.health.is_dead(a.entity) and a.entity.x > p.x + 8
                and e.camera.on_screen(a.entity.x, a.entity.y)]
        pickups = [n for n in e.scene.all_entities() if n.has_component("Pickup")
                   and e.camera.on_screen(n.x, n.y)]
        goal_y = pickups[0].y if pickups else min(foes, key=lambda f: f.x).y if foes else p.y
        goal_x = left + 70
        best, best_score = (0, 0), -math.inf
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                x, y = p.x + dx * self.STEP, p.y + dy * self.STEP
                if not (left + 6 < x < left + width - 6 and top + 6 < y < top + height - 6):
                    continue
                score = min(self.danger(x, y), 30) * 10 - abs(goal_y - y) * 0.5 \
                    - abs(goal_x - x) * 0.2
                if score > best_score:
                    best, best_score = (dx, dy), score
        want = {key.J}
        if best[0]:
            want.add(key.RIGHT if best[0] > 0 else key.LEFT)
        if best[1]:
            want.add(key.DOWN if best[1] > 0 else key.UP)
        return want

    def play(self, seconds: float, until) -> bool:
        while self.t < seconds:
            if until():
                return True
            player = self.engine.entities.player
            if player is None or self.engine.health.is_dead(player.entity):
                return False
            self.keys(set() if self.engine.paused else self.choose())
            self.engine.update(1 / 60)
            self.t += 1 / 60
        return False


def test_la_demo_est_livree_et_propre():
    manifeste = json.loads((DEMO / "shmup.orvyx").read_text(encoding="utf-8"))
    assert manifeste["scenes"] == ["scenes/level1.scene", "scenes/level2.scene"]
    assert manifeste["engine"]["title_screen"] and not manifeste["engine"]["gravity"]
    assert manifeste["title"] == "Escadrille"
    assert check_project(DEMO) == []
    for menu in ("hud", "victory"):
        assert (DEMO / "menus" / f"{menu}.json").is_file()


def test_les_ennemis_attendent_la_vue(engine):
    assert engine.camera.scrolling
    engine.update(1 / 60)
    endormis = [m for m in engine.movers.movers.values() if m.asleep]
    assert len(endormis) >= 10
    assert engine.projectiles.bullets == []                         # personne en vue ne tire


def test_les_deux_niveaux_et_le_boss_se_jouent_sans_script(engine):
    """Du premier niveau à la victoire contre le boss, avec un joueur automatique."""
    morts, niveaux = [], []
    engine.events.subscribe("health.dead", lambda e, _s: morts.append(e.name))
    engine.events.subscribe("level.changed", lambda scene, _spawn: niveaux.append(scene.name))
    pilote = Pilote(engine)
    assert pilote.play(60.0, lambda: niveaux == ["level2"]), f"niveau 1 non fini ({morts})"
    joueur = engine.entities.player.entity
    assert joueur.get_component("Shooter").props["count"] == 3     # amélioration gardée
    victoire = pilote.play(150.0, lambda: getattr(engine.screens.top, "name", "") == "victory")
    assert victoire, f"pas de victoire (morts : {morts})"
    assert "Boss" in morts and engine.scripts.game["score"] >= 5000
