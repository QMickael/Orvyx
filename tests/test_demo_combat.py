"""Sprint 12, ticket 12.1 : la démo beat'em up livrée avec Orvyx."""

import json
from pathlib import Path

import pytest
from pyglet.window import key

import orvyx
from orvyx.core.checks import check_project
from orvyx.runtime.engine import Engine
from orvyx.runtime.project import Project

DEMO = Path(orvyx.__file__).parent / "examples" / "brawler"


@pytest.fixture
def engine():
    engine = Engine(Project.load(str(DEMO)))
    engine.start()
    assert engine.screens.top is not None                           # le menu titre…
    engine.screens.reset()                                          # …fermé : le jeu tourne
    yield engine
    engine.stop()


class Joueur:
    """Un joueur sans script : il avance, va vers l'ennemi le plus proche,
    enchaîne les coups et se met en garde quand un ennemi proche arme le sien."""

    def __init__(self, engine) -> None:
        self.engine, self.held, self.t, self.last_hit = engine, set(), 0.0, -1.0

    def keys(self, want: set) -> None:
        inp = self.engine.input
        for k in self.held - want:
            inp.on_key_release(k, 0)
        for k in want - self.held:
            inp.on_key_press(k, 0)
        self.held = set(want)

    def choose(self) -> set:
        e = self.engine
        actor = e.entities.player
        p = actor.entity
        foes = [a.entity for a in e.entities.actors
                if a.kind == "enemy" and not e.health.is_dead(a.entity)]
        if e.waves.active is None or not foes:
            want = {key.RIGHT}
            if p.y > 205:
                want.add(key.UP)
            elif p.y < 195:
                want.add(key.DOWN)
            return want
        threats = [n for n in foes if e.health.is_winding_up(n)
                   and abs(n.y - p.y) < 12 and abs(n.x - p.x) < 44]
        if threats:
            m = threats[0]
            if (m.x > p.x) != (actor.facing == "right"):
                return {key.RIGHT if m.x > p.x else key.LEFT}
            return {key.V}                                           # en garde
        target = min(foes, key=lambda n: abs(n.x - p.x) + abs(n.y - p.y))
        if abs(target.y - p.y) < 6 and abs(target.x - p.x) < 30:
            want = set()
            if (target.x > p.x) != (actor.facing == "right"):
                want.add(key.RIGHT if target.x > p.x else key.LEFT)
            if self.t - self.last_hit > 0.24:
                want.add(key.J)
                self.last_hit = self.t
            return want
        side = -1 if target.x >= p.x else 1
        gx, gy = target.x + side * 22, target.y
        want = set()
        if abs(gx - p.x) > 3:
            want.add(key.RIGHT if gx > p.x else key.LEFT)
        if abs(gy - p.y) > 2:
            want.add(key.DOWN if gy > p.y else key.UP)
        return want

    def play(self, seconds: float, until) -> bool:
        while self.t < seconds:
            if until():
                return True
            if self.engine.entities.player is None \
                    or self.engine.health.is_dead(self.engine.entities.player.entity):
                return False
            self.keys(self.choose())
            self.engine.update(1 / 60)
            self.t += 1 / 60
            if key.J in self.held:
                self.engine.input.on_key_release(key.J, 0)
                self.held.discard(key.J)
        return False


def test_la_demo_est_livree_et_propre():
    manifeste = json.loads((DEMO / "brawler.orvyx").read_text(encoding="utf-8"))
    assert manifeste["scenes"] == ["scenes/rue.scene"] and manifeste["engine"]["title_screen"]
    assert not manifeste["engine"]["gravity"]
    assert check_project(DEMO) == []
    for menu in ("hud", "victory"):
        assert (DEMO / "menus" / f"{menu}.json").is_file()


def test_les_ennemis_attendent_leur_arene(engine):
    assert set(engine.waves.arenas) == {"Carrefour", "Marché", "Impasse"}
    assert not [a for a in engine.entities.actors if a.kind == "enemy"]
    joueur = engine.entities.player
    assert joueur.guard and joueur.sides


def test_une_vague_puis_le_boss_se_jouent_sans_script(engine):
    """Le critère du ticket : de la première vague à la victoire contre le boss."""
    morts = []
    engine.events.subscribe("health.dead", lambda e, _s: morts.append(e.name))
    joueur = Joueur(engine)
    assert joueur.play(30.0, lambda: engine.waves.arenas["Carrefour"].done)
    assert engine.scripts.game.get("score", 0) >= 400 and engine.scripts.game.get("go")
    victoire = joueur.play(150.0, lambda: getattr(engine.screens.top, "name", "") == "victory")
    assert victoire, f"pas de victoire (morts : {morts})"
    assert "Boss" in morts and engine.scripts.game["score"] == 2350
