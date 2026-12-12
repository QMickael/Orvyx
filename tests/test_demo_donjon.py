"""Sprint 12, ticket 12.2 : la démo donjon (vue de dessus) livrée avec Orvyx,
et le modèle Top-down dont elle part."""

import json
from collections import deque
from pathlib import Path

import pytest
from pyglet.window import key

import orvyx
from orvyx.core import project as core_project
from orvyx.core import topdown_template as td
from orvyx.core.autotile import EDGE, edge_template, edge_wangid
from orvyx.core.checks import check_project
from orvyx.core.scene import SceneDocument
from orvyx.core.solid_tiles import solid_cells
from orvyx.core.tilemap import TilemapDocument
from orvyx.runtime.engine import Engine
from orvyx.runtime.managers.health import collider_box
from orvyx.runtime.project import Project

DEMO = Path(orvyx.__file__).parent / "examples" / "dungeon"
T = td.TILE


@pytest.fixture
def engine():
    engine = Engine(Project.load(str(DEMO)))
    engine.start()
    assert engine.screens.top is not None                           # le menu titre…
    engine.screens.reset()                                          # …fermé : le jeu tourne
    yield engine
    engine.stop()


def _carte(root=DEMO, nom="donjon") -> TilemapDocument:
    return TilemapDocument.load(root / "maps" / f"{nom}.tmj")


# ── Le joueur automatique ───────────────────────────────────────────────────

DIRECTIONS = {(0, -1): key.UP, (0, 1): key.DOWN, (-1, 0): key.LEFT, (1, 0): key.RIGHT}


class Joueur:
    """Un joueur sans script : il suit un chemin sur la grille (cases sans mur,
    sans eau, sans obstacle), se bat contre l'ennemi proche, pousse, ouvre."""

    def __init__(self, engine) -> None:
        self.engine, self.held, self.t, self.last_hit = engine, set(), 0.0, -1.0
        doc = _carte()
        self.size = (doc.width, doc.height)
        self.walls = {(i, j) for i, j, f in solid_cells(doc) if f >= 1.0}

    # entrées ---------------------------------------------------------------
    def keys(self, want: set) -> None:
        inp = self.engine.input
        for k in self.held - want:
            inp.on_key_release(k, 0)
        for k in want - self.held:
            inp.on_key_press(k, 0)
        self.held = set(want)

    def step(self, want: set) -> bool:
        """Une image avec les touches ``want`` ; ``False`` si le joueur est mort."""
        e = self.engine
        if e.entities.player is None or e.health.is_dead(e.entities.player.entity):
            return False
        self.keys(want)
        e.update(1 / 60)
        self.t += 1 / 60
        for k in (key.J, key.ENTER):
            if k in self.held:
                e.input.on_key_release(k, 0)
                self.held.discard(k)
        return True

    # où l'on est -------------------------------------------------------------
    @property
    def pieds(self) -> tuple[float, float]:
        return collider_box(self.engine.entities.player.entity).center

    def case(self) -> tuple[int, int]:
        x, y = self.pieds
        return int(x // T), int(y // T)

    def obstacles(self) -> set:
        p = self.engine.puzzles
        cells = set()
        for entity in [*p.locks, *p.chests, *p.blocks,
                       *(s for s in p.switches if s.has_component("BoxCollider"))]:
            cells.add((int(entity.x // T), int(entity.y // T)))
        return cells

    def chemin(self, but: tuple[int, int]) -> list[tuple[int, int]] | None:
        bloque = self.walls | self.obstacles()
        depart = self.case()
        avant = {depart: None}
        file = deque([depart])
        while file:
            c = file.popleft()
            if c == but:
                break
            for dx, dy in DIRECTIONS:
                n = (c[0] + dx, c[1] + dy)
                if n not in avant and n not in bloque and 0 <= n[0] < self.size[0] \
                        and 0 <= n[1] < self.size[1]:
                    avant[n] = c
                    file.append(n)
        if but not in avant:
            return None
        route = [but]
        while route[-1] != depart:
            route.append(avant[route[-1]])
        return route[::-1]

    # combat ------------------------------------------------------------------
    def ennemi_proche(self, rayon: float = 60.0):
        e = self.engine
        x, y = self.pieds
        foes = [a.entity for a in e.entities.actors
                if a.kind == "enemy" and not e.health.is_dead(a.entity)]
        foes = [f for f in foes if abs(collider_box(f).center[0] - x) < rayon
                and abs(collider_box(f).center[1] - y) < rayon
                and e.physics.line_of_sight((x, y), collider_box(f).center)]
        return min(foes, key=lambda f: abs(f.x - x) + abs(f.y - y), default=None)

    def combattre(self, foe) -> set:
        """Se met dans l'axe de ``foe``, à portée d'épée, le regarde et frappe."""
        actor = self.engine.entities.player
        x, y = self.pieds
        box, me = collider_box(foe), collider_box(actor.entity)
        fx, fy = box.center
        dx, dy = fx - x, fy - y
        horizontal = abs(dx) >= abs(dy)
        cross = abs(dy) if horizontal else abs(dx)
        # écart entre les boîtes, dans l'axe : l'épée porte à 14 px
        along = max(box.x0 - me.x1, me.x0 - box.x1) if horizontal \
            else max(box.y0 - me.y1, me.y0 - box.y1)
        reach = 12.0
        toward = (("right" if dx > 0 else "left") if horizontal
                  else ("down" if dy > 0 else "up"))
        away = {"right": "left", "left": "right", "up": "down", "down": "up"}[toward]
        keys = {"right": key.RIGHT, "left": key.LEFT, "down": key.DOWN, "up": key.UP}
        if cross >= 5:                              # s'aligner, sans se laisser toucher
            want = {keys[("down" if dy > 0 else "up") if horizontal
                         else ("right" if dx > 0 else "left")]}
            if along < reach - 4:
                want.add(keys[away])
            return want
        if along > reach + 6:
            return {keys[toward]}
        if actor.facing != toward:
            return {keys[toward]}
        if along <= reach and self.t - self.last_hit > 0.32:
            self.last_hit = self.t
            return {key.J}
        return set()

    # buts --------------------------------------------------------------------
    def aller(self, but: tuple[int, int], limite: float = 60.0, combat: bool = True) -> bool:
        """Va au centre de la case ``but`` (en se battant en route)."""
        fin = self.t + limite
        while self.t < fin:
            foe = self.ennemi_proche() if combat else None
            if foe is not None:
                if not self.step(self.combattre(foe)):
                    return False
                continue
            route = self.chemin(but)
            if route is None:                       # une porte qui s'ouvre, un bloc qui glisse
                if not self.step(set()):
                    return False
                continue
            x, y = self.pieds
            if len(route) == 1 and abs(x - (but[0] + .5) * T) < 2 and abs(y - (but[1] + .5) * T) < 2:
                return True
            cx, cy = route[0]
            nx, ny = route[1] if len(route) > 1 else route[0]
            gx, gy = (nx + .5) * T, (ny + .5) * T
            want = set()
            if ny == cy and abs(y - (cy + .5) * T) > 2:          # se recentrer, puis tourner
                want.add(key.DOWN if (cy + .5) * T > y else key.UP)
            elif nx == cx and abs(x - (cx + .5) * T) > 2:
                want.add(key.RIGHT if (cx + .5) * T > x else key.LEFT)
            elif abs(gx - x) > 1.5:
                want.add(key.RIGHT if gx > x else key.LEFT)
            elif abs(gy - y) > 1.5:
                want.add(key.DOWN if gy > y else key.UP)
            if not self.step(want):
                return False
        return False

    def pousser(self, direction: int, until, limite: float = 10.0) -> bool:
        """Marche dans une direction jusqu'à ``until()``."""
        fin = self.t + limite
        while self.t < fin:
            if until():
                return True
            if not self.step({direction}):
                return False
        return until()

    def ouvrir(self, direction: int) -> None:
        """Se tourne vers ``direction`` puis appuie sur Entrée."""
        for _ in range(4):
            self.step({direction})
        self.step({key.ENTER})
        for _ in range(5):
            self.step(set())


# ── La démo ─────────────────────────────────────────────────────────────────

def test_la_demo_est_livree_et_propre():
    manifeste = json.loads((DEMO / "dungeon.orvyx").read_text(encoding="utf-8"))
    assert manifeste["scenes"] == ["scenes/donjon.scene"] and manifeste["engine"]["title_screen"]
    assert manifeste["template"] == "Top-down" and not manifeste["engine"]["gravity"]
    assert check_project(DEMO) == []
    assert not list(DEMO.rglob("*.py")) or [p.name for p in DEMO.rglob("*.py")] == ["main.py"]
    for menu in ("hud", "victory"):
        assert (DEMO / "menus" / f"{menu}.json").is_file()


def test_les_murs_et_l_eau_sont_des_tuiles_automatiques():
    """Chaque case porte la tuile que le pinceau de terrain y mettrait."""
    doc = _carte()
    tileset = doc.tilesets[0]
    sets = {w.name: w for w in tileset.wangsets}
    assert set(sets) == {"Murs", "Eau"} and all(w.type == EDGE for w in sets.values())
    sol = doc.layers[0]
    local = {(i, j): tileset.gid_to_local(sol.get(i, j))
             for j in range(doc.height) for i in range(doc.width)}

    def terrain(i, j, plein):
        return local.get((i, j), td.WALL) == plein if (i, j) in local else plein == td.WALL

    bordures = 0
    for (i, j), tuile in local.items():
        if tuile in (td.WALL, td.WATER, td.STAIRS):
            continue
        murs = sum(bit for bit, (di, dj) in ((1, (0, -1)), (2, (1, 0)), (4, (0, 1)), (8, (-1, 0)))
                   if terrain(i + di, j + dj, td.WALL))
        if murs:
            bordures += 1
            assert sets["Murs"].wangid(tuile) == edge_wangid(murs, 1, 2) or murs == 15, (i, j)
    assert bordures > 100
    eau = [c for c, t in local.items() if t == td.WATER]
    assert len(eau) > 50 and all(solid for i, j, solid in solid_cells(doc) if (i, j) in eau)


def test_les_briques_du_donjon_sont_la(engine):
    p = engine.puzzles
    assert len(p.chests) == 3 and len(p.blocks) == 1
    assert {s.get_component("Switch").props["mode"] for s in p.switches} == {"lever", "plate"}
    portes = {e.name: e.get_component("Lock").props for e in p.locks}
    assert portes["Porte du gardien"]["key"] == td.BIG_KEY
    assert portes["Grille de l'escalier"]["variable"] == "gardien"
    assert sum(1 for v in portes.values() if v["key"] == td.KEY) == 2


def test_le_donjon_se_finit_sans_script(engine):
    """Le critère du ticket : de l'entrée à l'escalier, par les composants seuls."""
    j = Joueur(engine)
    game, inv = engine.scripts.game, engine.inventory
    # 1. L'entrée : le coffre, puis la porte.
    assert j.aller((33, 42))
    j.ouvrir(key.UP)
    assert inv.count(td.KEY) == 1
    assert j.aller((38, 37))
    assert j.pousser(key.UP, lambda: inv.count(td.KEY) == 0)
    # 2. Le bassin : le levier ouvre la grille de l'est.
    assert j.aller((26, 21))
    j.ouvrir(key.UP)
    assert game.get("levier") is True
    # 3. L'énigme : le bloc jusqu'à la dalle, puis le coffre du réduit.
    assert j.aller((65, 30))
    assert j.pousser(key.RIGHT, lambda: game.get("dalle") is True, limite=15.0)
    assert j.aller((72, 22))
    j.ouvrir(key.UP)
    assert inv.count(td.KEY) == 1
    # 4. La crypte : la porte, le coffre de la grande clé.
    assert j.aller((25, 27))
    assert j.pousser(key.LEFT, lambda: inv.count(td.KEY) == 0)
    assert j.aller((11, 27))
    j.ouvrir(key.UP)
    assert inv.has(td.BIG_KEY)
    # 5. Le gardien.
    assert j.aller((38, 19))
    assert j.pousser(key.UP, lambda: not inv.has(td.BIG_KEY))
    assert j.aller((38, 12), limite=90.0)
    vaincu = False
    fin = j.t + 90.0
    while j.t < fin and not vaincu:
        foe = j.ennemi_proche(160.0)
        assert j.step(j.combattre(foe) if foe is not None else set())
        vaincu = game.get("gardien") is True
    assert vaincu
    # 6. L'escalier.
    assert j.aller((38, 2))
    assert j.pousser(key.UP, lambda: getattr(engine.screens.top, "name", "") == "victory")


# ── Le modèle Top-down ──────────────────────────────────────────────────────

def test_le_modele_top_down(tmp_path):
    root, data = core_project.create_project("Cachot", tmp_path, template="Top-down")
    assert not data["engine"]["gravity"]
    assert [p.message for p in check_project(root) if p.severity == "error"] == []
    scene = SceneDocument.load(root / "scenes" / "main.scene")
    noms = [e.name for e in scene.entities]
    assert noms[0] == "Map" and noms[-1] == "Player"
    assert {"Coffre", "Porte", "Gelée", "Cœur"} <= set(noms)
    joueur = scene.entities[-1]
    assert [c.name for c in joueur.children] == ["Camera"]
    assert (root / "items" / "cle.json").is_file() and (root / td.TILESET_IMAGE).is_file()
    doc = _carte(root, "main")
    assert [w.name for w in doc.tilesets[0].wangsets] == ["Murs", "Eau"]


def test_une_scene_neuve_top_down():
    doc = SceneDocument.from_template("Top-down", name="s", width=320, height=180)
    joueur = doc.entities[0]
    assert joueur.has_component("PlayerController") and joueur.children[0].name == "Camera"


def test_modele_de_tuiles_bords():
    tuiles = edge_template(4, 4, masks=range(1, 15))
    assert len(tuiles) == 14 and 4 not in tuiles and 19 not in tuiles
    assert tuiles[5] == edge_wangid(1, 1, 2) == (2, 0, 1, 0, 1, 0, 1, 0)
    assert tuiles[4 + 10] == (1, 0, 2, 0, 1, 0, 2, 0)                   # droite et gauche


def test_le_hud_compte_les_cles(engine):
    from orvyx.runtime.managers.screens import GameValues
    assert GameValues(engine)["items"]["cle"] == 0
    engine.inventory.give(td.KEY, 2)
    assert GameValues(engine)["items"]["cle"] == 2
    from orvyx.runtime.texts import format_text
    assert format_text("× {items[cle]}", GameValues(engine)) == "× 2"
