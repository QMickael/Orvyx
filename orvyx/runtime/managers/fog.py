"""FogManager : le brouillard de guerre d'un jeu de stratégie.

Avec « Brouillard de guerre » coché sur la caméra principale (``fog``), la
carte est couverte de cases de :data:`CELL` pixels :

- **jamais vues** : noires ;
- **déjà vues** : assombries ; on y voit le terrain, les gisements et les
  bâtiments adverses tels qu'ils étaient, pas les unités adverses ;
- **en vue** : claires ; une case est en vue quand elle est à portée de vue
  d'une unité (``sight`` de l'Unité) ou d'un bâtiment (``sight`` du
  Bâtiment) du joueur.

Les unités adverses hors de vue ne sont pas dessinées (ni leur barre de vie).
La minicarte (voir :mod:`.minimap`) suit le même brouillard. Le brouillard
est recalculé toutes les :data:`INTERVAL` secondes. Sur une carte
isométrique, les cases restent carrées dans l'espace de la carte : elles
sont dessinées en losanges.
"""

from __future__ import annotations

import math

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime import camps
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.units import body_box

#: Côté d'une case du brouillard (pixels du monde).
CELL = 32.0
#: Intervalle entre deux calculs (secondes).
INTERVAL = 0.2
#: États d'une case.
UNSEEN, EXPLORED, VISIBLE = 0, 1, 2
#: Opacité du brouillard sur une case jamais vue, déjà vue.
ALPHA = {UNSEEN: 255, EXPLORED: 140}
#: Ordre de dessin : au-dessus des images et des tirs.
LAYER = 2_000_000
#: Vue d'un bâtiment sans réglage (pixels).
BUILDING_SIGHT = 128.0


class FogManager(Manager):
    """Brouillard de guerre (``engine.fog``).

    Attributes:
        active: la scène a-t-elle un brouillard ?
        cols: colonnes de cases ; ``rows`` : lignes.
        cells: état de chaque case (:data:`UNSEEN`, :data:`EXPLORED`,
            :data:`VISIBLE`), ligne par ligne.
        version: augmente à chaque changement (la minicarte s'en sert).
    """

    name = "fog"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.active = False
        self.origin = (0.0, 0.0)
        self.cols = self.rows = 0
        self.cells = bytearray()
        self.version = 0
        self._patches: list = []
        self._drawn: list = []
        self._wait = 0.0
        self._hidden: set[str] = set()

    def setup(self) -> None:
        """Suit les scènes (après les cartes : leurs limites sont connues)."""
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)
        self.engine.events.subscribe("entity.removed",
                                     lambda e: self._hidden.discard(e.uid))

    def shutdown(self) -> None:
        """Retire le brouillard."""
        self._clear()

    def update(self, dt: float) -> None:
        """Recalcule ce qui est en vue, à intervalle régulier."""
        if not self.active:
            return
        self._wait -= dt
        if self._wait > 0.0:
            return
        self._wait = INTERVAL
        self.refresh()

    # --- API --------------------------------------------------------------

    def export_state(self) -> dict | None:
        """Ce qui a déjà été vu (voir :mod:`.saves`) ; ``None`` sans brouillard."""
        if not self.active:
            return None
        return {"cols": self.cols, "rows": self.rows,
                "seen": "".join("0" if s == UNSEEN else "1" for s in self.cells)}

    def import_state(self, state: dict) -> None:
        """Reprend ce qui avait été vu (une carte d'une autre taille : ignoré)."""
        seen = str(state.get("seen", ""))
        if not self.active or (state.get("cols"), state.get("rows")) != (self.cols, self.rows) \
                or len(seen) != len(self.cells):
            return
        self.cells = bytearray(max(s, EXPLORED if c == "1" else UNSEEN)
                               for s, c in zip(self.cells, seen))
        self.version += 1
        self.refresh()
        self._draw()

    def state_at(self, x: float, y: float) -> int:
        """État de la case du point ``(x, y)`` (sans brouillard : en vue)."""
        if not self.active:
            return VISIBLE
        c = math.floor((x - self.origin[0]) / CELL)
        r = math.floor((y - self.origin[1]) / CELL)
        if 0 <= c < self.cols and 0 <= r < self.rows:
            return self.cells[r * self.cols + c]
        return UNSEEN

    def visible_at(self, x: float, y: float) -> bool:
        """Le point ``(x, y)`` est-il en vue ?"""
        return self.state_at(x, y) == VISIBLE

    def shown(self, entity: EntityData) -> bool:
        """``entity`` est-elle montrée au joueur ? (Les siennes toujours ; un
        bâtiment ou un gisement déjà vu ; une unité adverse en vue.)"""
        if not self.active or camps.camp_of(entity) == camps.PLAYER_CAMP:
            return True
        x, y = body_box(entity).center
        state = self.state_at(x, y)
        if entity.has_component("Unit"):
            return state == VISIBLE
        return state != UNSEEN

    def reveal_all(self) -> None:
        """Tout est vu (une fin de partie, un script de triche)."""
        if self.active:
            self.cells = bytearray([VISIBLE]) * (self.cols * self.rows)
            self.version += 1
            self._draw()
            self._hide_foes()

    def refresh(self) -> None:
        """Recalcule ce qui est en vue tout de suite."""
        cells = bytearray(EXPLORED if s != UNSEEN else UNSEEN for s in self.cells)
        scene = self.engine.scene
        for entity in scene.all_entities() if scene is not None else ():
            if camps.camp_of(entity) != camps.PLAYER_CAMP or not self._alive(entity):
                continue
            component = entity.get_component("Unit") or entity.get_component("Building")
            try:
                sight = float(component.props.get("sight", BUILDING_SIGHT))
            except (TypeError, ValueError):
                sight = BUILDING_SIGHT
            self._see(cells, *body_box(entity).center, sight)
        if cells != self.cells:
            self.cells = cells
            self.version += 1
            self._draw()
        self._hide_foes()

    # --- interne ----------------------------------------------------------

    def _see(self, cells: bytearray, x: float, y: float, sight: float) -> None:
        ox, oy = self.origin
        c0 = max(0, math.floor((x - sight - ox) / CELL))
        c1 = min(self.cols - 1, math.floor((x + sight - ox) / CELL))
        r0 = max(0, math.floor((y - sight - oy) / CELL))
        r1 = min(self.rows - 1, math.floor((y + sight - oy) / CELL))
        reach = (sight + CELL * 0.5) ** 2
        for r in range(r0, r1 + 1):
            cy = oy + (r + 0.5) * CELL - y
            for c in range(c0, c1 + 1):
                cx = ox + (c + 0.5) * CELL - x
                if cx * cx + cy * cy <= reach:
                    cells[r * self.cols + c] = VISIBLE

    def _draw(self) -> None:
        render = getattr(self.engine, "render", None)
        if render is None or not render.active:
            return
        if not self._patches:                        # (coins partagés : ni joint ni recouvrement)
            ox, oy = self.origin
            self._patches = [render.add_patch(self, ox + (i % self.cols) * CELL,
                                              oy + (i // self.cols) * CELL, CELL, CELL,
                                              (0, 0, 0, 255), layer=LAYER)
                             for i in range(self.cols * self.rows)]
            self._drawn = [(255,) * 4] * len(self._patches)
        corners = self._corners()
        width = self.cols + 1
        for i in range(len(self.cells)):
            c, r = i % self.cols, i // self.cols
            k = r * width + c
            alphas = (corners[k], corners[k + 1], corners[k + width + 1], corners[k + width])
            if alphas == self._drawn[i]:
                continue
            self._drawn[i] = alphas
            patch = self._patches[i]
            if not any(alphas):
                patch.hide()
            else:
                patch.set_corners([(0, 0, 0, a) for a in alphas])

    def _corners(self) -> list[int]:
        """Opacité à chaque coin des cases : la moyenne des cases qui le
        touchent. D'une case à l'autre, le brouillard se fond (bords adoucis)."""
        cols, rows, cells = self.cols, self.rows, self.cells
        alpha = [0 if s == VISIBLE else ALPHA[s] for s in cells]
        out = []
        for r in range(rows + 1):
            above, below = (r - 1) * cols, r * cols
            for c in range(cols + 1):
                total = count = 0
                for row, ok in ((above, r > 0), (below, r < rows)):
                    if not ok:
                        continue
                    if c > 0:
                        total += alpha[row + c - 1]
                        count += 1
                    if c < cols:
                        total += alpha[row + c]
                        count += 1
                out.append(total // count if count else 255)
        return out

    def _hide_foes(self) -> None:
        """Cache les unités adverses hors de vue (et les montre en vue)."""
        entities = getattr(self.engine, "entities", None)
        objects = getattr(self.engine, "objects", None)
        scene = self.engine.scene
        for entity in scene.all_entities() if scene is not None else ():
            if not camps.camp_of(entity) and not entity.has_component("Deposit"):
                continue
            shown = self.shown(entity)
            if shown == (entity.uid not in self._hidden):
                continue
            found = entities.find(entity.uid) if entities is not None else None
            if found is None and objects is not None:
                found = objects.find(entity.uid)
            drawable = getattr(found, "drawable", None)
            if drawable is None:
                continue
            drawable.set_style(visible=shown)
            shadow = getattr(found, "shadow", None)
            if shadow is not None:
                shadow.set_visible(shown)
            if shown:
                self._hidden.discard(entity.uid)
            else:
                self._hidden.add(entity.uid)

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self._clear()
        camera = getattr(self.engine, "camera", None)
        world = getattr(self.engine, "world", None)
        bounds = getattr(world, "bounds", None)
        if camera is None or not camera.fog or bounds is None:
            return
        bx, by, bw, bh = bounds
        self.origin = (float(bx), float(by))
        self.cols, self.rows = max(1, math.ceil(bw / CELL)), max(1, math.ceil(bh / CELL))
        self.cells = bytearray([UNSEEN]) * (self.cols * self.rows)
        self.active = True
        self.refresh()

    def _clear(self) -> None:
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self)
        self._patches, self._drawn = [], []
        self.active = False
        self.cols = self.rows = 0
        self.cells = bytearray()
        self._hidden.clear()
        self._wait = 0.0
        self.version += 1

    def _alive(self, entity: EntityData) -> bool:
        units = getattr(self.engine, "units", None)
        return units is None or units._alive(entity)
