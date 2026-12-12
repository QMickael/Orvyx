"""Sprint 12, ticket 12.3 : la démo isométrique « Le Village » livrée avec Orvyx."""

import json
import math
from pathlib import Path

import pytest
from pyglet.window import key

import orvyx
from orvyx.core.checks import check_project
from orvyx.core.tilemap import TilemapDocument
from orvyx.runtime.engine import Engine
from orvyx.runtime.managers.health import collider_box
from orvyx.runtime.project import Project

DEMO = Path(orvyx.__file__).parent / "examples" / "village"
TH = 32


@pytest.fixture
def engine():
    engine = Engine(Project.load(str(DEMO)))
    engine.start()
    assert engine.screens.top is not None                           # le menu titre…
    engine.screens.reset()                                          # …fermé : le jeu tourne
    yield engine
    engine.stop()


class Joueur:
    """Un joueur sans script : il va à la souris (clic pour aller), parle avec
    Entrée, et frappe le loup qui l'approche."""

    #: Touches qui mènent le long d'un axe de la carte (les touches suivent l'écran).
    AXES = {"right": {key.RIGHT, key.DOWN}, "down": {key.LEFT, key.DOWN},
            "left": {key.LEFT, key.UP}, "up": {key.RIGHT, key.UP}}

    def __init__(self, engine) -> None:
        self.engine, self.held, self.t, self.last_hit = engine, set(), 0.0, -1.0

    def keys(self, want: set) -> None:
        inp = self.engine.input
        for k in self.held - want:
            inp.on_key_release(k, 0)
        for k in want - self.held:
            inp.on_key_press(k, 0)
        self.held = set(want)

    def step(self, want: set = frozenset()) -> bool:
        e = self.engine
        player = e.entities.player
        if player is None or e.health.is_dead(player.entity):
            return False
        self.keys(set(want))
        e.update(1 / 60)
        self.t += 1 / 60
        for k in (key.J, key.ENTER):
            if k in self.held:
                e.input.on_key_release(k, 0)
                self.held.discard(k)
        return True

    @property
    def joueur(self):
        return self.engine.entities.player.entity

    def cliquer(self, x: float, y: float) -> None:
        inp, world = self.engine.input, self.engine.world
        lift = dict(world.floor_lifts()).get(world.floor_at(x, y), 0.0) if world.has_levels else 0.0
        inp._mouse_in = self.engine.camera.world_to_screen(x, y, lift)   # le dessus de l'estrade
        inp._clicked_in = True

    def loup(self):
        e = self.engine
        for actor in e.entities.actors:
            if actor.kind == "enemy" and not e.health.is_dead(actor.entity) \
                    and abs(e.world.floor_of(actor.entity) - e.world.floor_of(self.joueur)) <= 1:
                a, b = collider_box(actor.entity).center, collider_box(self.joueur).center
                if math.hypot(a[0] - b[0], a[1] - b[1]) < 44:
                    return actor.entity
        return None

    def combattre(self, loup) -> set:
        (lx, ly), (px, py) = collider_box(loup).center, collider_box(self.joueur).center
        dx, dy = lx - px, ly - py
        toward = ("right" if dx > 0 else "left") if abs(dx) >= abs(dy) \
            else ("down" if dy > 0 else "up")
        if self.engine.entities.player.facing != toward or max(abs(dx), abs(dy)) > 28:
            return self.AXES[toward]
        if self.t - self.last_hit > 0.32:
            self.last_hit = self.t
            return {key.J}
        return set()

    def aller(self, x: float, y: float, limite: float = 30.0, pres: float = 4.0) -> bool:
        """Va au point ``(x, y)`` du monde en cliquant (et se bat en route)."""
        fin, clic = self.t + limite, -1.0
        scene = self.engine.scene_path
        while self.t < fin:
            if self.engine.scene_path != scene:
                return False
            loup = self.loup()
            if loup is not None:
                if not self.step(self.combattre(loup)):
                    return False
                clic = -1.0
                continue
            px, py = self.joueur.x, self.joueur.y
            if math.hypot(px - x, py - y) <= pres:
                return True
            if self.t - clic > 1.0:
                self.cliquer(x, y)
                clic = self.t
            if not self.step():
                return False
        return False

    def marcher(self, sens: str, until, limite: float = 5.0) -> bool:
        fin = self.t + limite
        while self.t < fin:
            if until():
                return True
            if not self.step(self.AXES[sens]):
                return False
        return until()

    def parler(self, limite: float = 15.0) -> None:
        """Entrée pour parler, puis pour chaque réplique, jusqu'à la fin."""
        dialog = self.engine.dialog
        self.step({key.ENTER})
        fin = self.t + limite
        while dialog.active and self.t < fin:
            for _ in range(20):
                self.step()
            self.step({key.ENTER})
        for _ in range(5):
            self.step()


def _centre(i, j):
    return (i + 0.5) * TH, (j + 0.5) * TH


def _entite(engine, nom):
    return next(e for e in engine.scene.all_entities() if e.name == nom)


def test_la_demo_est_livree_et_propre():
    manifeste = json.loads((DEMO / "village.orvyx").read_text(encoding="utf-8"))
    assert manifeste["scenes"] == ["scenes/village.scene", "scenes/maison.scene"]
    assert manifeste["engine"]["view"] == "isometric" and manifeste["engine"]["title_screen"]
    assert check_project(DEMO) == []
    assert [p.name for p in DEMO.rglob("*.py")] == ["main.py"]
    village = TilemapDocument.load(DEMO / "maps" / "village.tmj")
    maison = TilemapDocument.load(DEMO / "maps" / "maison.tmj")
    assert village.orientation == "isometric" and maison.orientation == "staggered"
    noms = [layer.name for layer in village.layers]
    assert {"Sol", "Colline", "Décor", "Bâtiments"} <= set(noms)


def test_le_village_trie_et_estompe(engine):
    """Le héros passe derrière une maison (objet tuile), devant en redescendant ;
    la maison s'estompe quand elle le cache, pas quand il est au-dessus de son toit."""
    world, joueur = engine.world, engine.entities.player
    dessin, (fx, fy, fw, fh), _, _ = next(f for f in world.footprints if f[1][2] == 2 * TH)
    cas = (((fx - 8, fy + fh / 2), False, True),            # derrière : caché, estompée
           ((fx + fw + 8, fy + fh / 2), True, False),       # devant
           ((fx - 100, fy - 67), False, False))             # au-dessus du toit, à l'écran
    for (x, y), devant, estompee in cas:
        joueur.entity.x, joueur.entity.y = x, y
        for _ in range(40):
            engine.update(1 / 60)
        assert (joueur.drawable.layer > dessin.layer) == devant, (x, y)
        assert (dessin.opacity < 0.9) == estompee, (x, y, dessin.opacity)


def test_le_loup_poursuit_le_heros(engine):
    loup, heros = _entite(engine, "Loup"), engine.entities.player.entity
    heros.x, heros.y = loup.x + 3 * TH, loup.y
    avant = heros.x - loup.x
    for _ in range(60):
        engine.update(1 / 60)
    assert heros.x - loup.x < avant - TH / 2                         # il s'est approché


def test_le_village_se_joue_sans_script(engine):
    """Le critère du ticket : la quête du début à la fin, au clavier et à la souris."""
    j = Joueur(engine)
    inv, quetes = engine.inventory, engine.quests
    # 1. L'Ancienne donne la quête.
    ancienne = _entite(engine, "Ancienne")
    assert j.aller(ancienne.x + 20, ancienne.y)
    j.parler()
    assert quetes.is_active("medaillon")
    # 2. La colline, par l'escalier : le coffre de la clé.
    coffre = _entite(engine, "Coffre de la colline")
    assert j.aller(coffre.x + 18, coffre.y, limite=40.0)
    assert engine.world.floor_of(j.joueur) == 2                      # sur l'estrade
    j.step({key.ENTER})
    assert inv.has("cle_maison")
    # 3. La porte s'ouvre avec la clé ; la maison (carte décalée).
    porte = _entite(engine, "Porte")
    assert j.aller(porte.x + 30, porte.y, limite=40.0)
    assert j.marcher("left", lambda: engine.scene_path.name == "maison.scene", limite=6.0)
    for _ in range(30):
        j.step()
    coffre = _entite(engine, "Coffre de l'Ancienne")
    assert j.aller(coffre.x + 16, coffre.y + 16)
    j.step({key.ENTER})
    assert inv.has("medaillon")
    # 4. On ressort, on rapporte le médaillon.
    sortie = engine.level.spawn_point("Sortie")
    j.aller(*sortie, limite=15.0)
    for _ in range(40):
        j.step()
    assert engine.scene_path.name == "village.scene"
    ancienne = _entite(engine, "Ancienne")
    assert j.aller(ancienne.x + 20, ancienne.y, limite=40.0)
    j.parler()
    assert quetes.is_done("medaillon") and not inv.has("medaillon")
    assert getattr(engine.screens.top, "name", "") == "victory"
