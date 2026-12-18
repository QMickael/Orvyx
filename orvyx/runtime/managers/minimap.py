"""MinimapManager : la minicarte d'un jeu de stratégie.

Avec « Minicarte » cochée sur la caméra principale (``minimap``), une petite
carte du monde est dessinée en haut à droite de l'écran : le sol (couleur de
fond de la caméra), les murs de la carte, les gisements (couleur de leur
ressource), les unités et bâtiments (couleur de leur camp), le brouillard de
guerre (voir :mod:`.fog`) et le cadre de la vue.

Un clic gauche (ou glissé) dessus y amène la vue ; un clic droit y envoie
les unités choisies. Sur une carte isométrique, la minicarte montre la carte
telle qu'on la voit, en losange. Les points sont recalculés toutes les
:data:`INTERVAL` secondes, le cadre de la vue à chaque image.
"""

from __future__ import annotations

import math

from orvyx.core.scene import SceneDocument
from orvyx.runtime import camps
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.fog import UNSEEN, VISIBLE
from orvyx.runtime.managers.health import Box
from orvyx.runtime.managers.units import body_box

#: Plus grand côté de la minicarte, et sa marge au bord de l'écran (pixels de l'écran).
SIZE = 170.0
MARGIN = 10.0
#: Dans une petite vue, la minicarte n'en prend pas plus que cette part
#: (de la largeur, de la hauteur).
MAX_SHARE = (0.25, 0.3)
#: Intervalle entre deux mises à jour des points (secondes).
INTERVAL = 0.15
#: Murs au-delà desquels on ne les dessine plus (cartes faites de tuiles solides).
MAX_WALLS = 400
#: Couleurs : cadre, murs, vue, gisements par ressource, brouillard.
BORDER = (230, 230, 230, 255)
WALL_COLOR = (40, 60, 90, 255)
VIEW_COLOR = (255, 255, 255, 255)
#: Signal d'une attaque : couleur, durée (secondes), et distance (pixels du
#: monde) sous laquelle un nouveau signal remplace l'ancien.
PING_COLOR = (255, 70, 60, 255)
PING_TIME = 4.0
PING_MERGE = 96.0
RESOURCE_COLORS = {"food": (220, 90, 120, 255), "wood": (30, 90, 40, 255),
                   "gold": (250, 210, 60, 255), "stone": (160, 160, 170, 255)}
FOG = {UNSEEN: (0, 0, 0, 255), 1: (0, 0, 0, 130)}
UI_LAYER = 20


class MinimapManager(Manager):
    """Minicarte (``engine.minimap``).

    Attributes:
        active: la scène a-t-elle une minicarte ?
        area: rectangle de la minicarte à l'écran (``None`` : aucune).
    """

    name = "minimap"
    pausable = False            # en pause, il se cache sous les écrans opaques (menu titre)

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.active = False
        self.area: Box | None = None
        self._bounds = (0.0, 0.0, 1.0, 1.0)
        self._display = self._bounds
        self._projection = None
        self._scale = 1.0
        self._walls: list[tuple[float, float, float, float]] = []
        self._static: list = []
        self._dots: list = []
        self._fog: list = []
        self._view: list = []
        self._wait = 0.0
        self._fog_version = -1
        self._dragging = False
        self._view_width = 0.0
        self._covered = False
        #: Signaux en cours (une attaque) : ``[x, y, temps restant]`` dans le monde.
        self.pings: list[list[float]] = []
        self._ping_rects: list = []

    def setup(self) -> None:
        """Suit les cartes (leurs murs) et les scènes."""
        self.engine.events.subscribe("world.loaded", self._on_world_loaded)
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)

    def shutdown(self) -> None:
        """Retire la minicarte."""
        self._clear()

    def update(self, dt: float) -> None:
        """Clics sur la minicarte, points, brouillard et cadre de la vue."""
        if not self.active:
            return
        top = getattr(getattr(self.engine, "screens", None), "top", None)
        covered = top is not None and bool(top.opaque)
        if covered != self._covered:                       # sous le menu titre : cachée
            self._covered = covered
            if covered:
                render = getattr(self.engine, "render", None)
                if render is not None:
                    render.remove_owner(self)
                self._static, self._dots, self._fog, self._view = [], [], [], []
                self._ping_rects = []
                self._fog_version = -1
            else:
                self._place()
        if covered:
            return
        if self.engine.view_size[0] != self._view_width:   # plein écran : à droite de l'écran
            self._place()
        if self.engine.paused:                             # menu de pause : figée
            return
        self._read_input()
        self._draw_pings(dt)
        self._wait -= dt
        if self._wait <= 0.0:
            self._wait = INTERVAL
            self._draw_dots()
            self._draw_fog()
        self._draw_view()

    # --- API --------------------------------------------------------------

    def ping(self, x: float, y: float, seconds: float = PING_TIME) -> None:
        """Fait clignoter le point ``(x, y)`` du monde sur la minicarte (une
        attaque) pendant ``seconds`` secondes."""
        self.pings = [p for p in self.pings if math.hypot(p[0] - x, p[1] - y) > PING_MERGE]
        self.pings.append([float(x), float(y), float(seconds)])

    def _draw_pings(self, dt: float) -> None:
        for ping in self.pings:
            ping[2] -= dt
        self.pings = [p for p in self.pings if p[2] > 0.0]
        render = getattr(self.engine, "render", None)
        if render is None or not render.active or self.area is None:
            return
        while len(self._ping_rects) < len(self.pings) * 4:
            self._ping_rects.append(render.add_rect(self, 0, 0, 1, 1, PING_COLOR,
                                                    layer=UI_LAYER + 7))
        for i, rect in enumerate(self._ping_rects):
            if i // 4 >= len(self.pings):
                rect.set(visible=False)
                continue
            x, y, left = self.pings[i // 4]
            mx, my = self.to_map(x, y)
            r = 3.0 + 7.0 * ((left * 1.5) % 1.0)                # un carré qui s'ouvre
            edge = i % 4
            box = ((mx - r, my - r, 2 * r, 1.5), (mx - r, my + r - 1.5, 2 * r, 1.5),
                   (mx - r, my - r, 1.5, 2 * r), (mx + r - 1.5, my - r, 1.5, 2 * r))[edge]
            rect.set(x=box[0], y=box[1], width=box[2], height=box[3], visible=True)

    def contains(self, mouse: tuple[float, float] | None) -> bool:
        """La souris (pixels de l'écran, y vers le bas) est-elle sur la minicarte ?"""
        area = self.area
        return (self.active and area is not None and mouse is not None
                and area.x0 <= mouse[0] <= area.x1 and area.y0 <= mouse[1] <= area.y1)

    def to_world(self, sx: float, sy: float) -> tuple[float, float]:
        """Point de la minicarte (écran) → point du monde (gardé dans la carte)."""
        dx, dy, _dw, _dh = self._display
        x, y = dx + (sx - self.area.x0) / self._scale, dy + (sy - self.area.y0) / self._scale
        if self._projection is not None:
            x, y = self._projection.to_map(x, y)
        bx, by, bw, bh = self._bounds
        return min(max(x, bx), bx + bw), min(max(y, by), by + bh)

    def to_map(self, x: float, y: float) -> tuple[float, float]:
        """Point du monde → point de la minicarte (écran)."""
        if self._projection is not None:
            x, y = self._projection.to_screen(x, y)
        dx, dy, _dw, _dh = self._display
        return self.area.x0 + (x - dx) * self._scale, self.area.y0 + (y - dy) * self._scale

    def _from_display(self, x: float, y: float) -> tuple[float, float]:
        """Point affiché du monde (projeté en isométrique) → point de la minicarte."""
        dx, dy, _dw, _dh = self._display
        return self.area.x0 + (x - dx) * self._scale, self.area.y0 + (y - dy) * self._scale

    # --- interne ----------------------------------------------------------

    def _read_input(self) -> None:
        inp = getattr(self.engine, "input", None)
        camera = getattr(self.engine, "camera", None)
        if inp is None or camera is None:
            return
        if inp.clicked and self.contains(inp.mouse):
            self._dragging = True
        if not inp.mouse_down:
            self._dragging = False
        if self._dragging and inp.mouse is not None and self.area is not None:
            mx = min(max(inp.mouse[0], self.area.x0), self.area.x1)
            my = min(max(inp.mouse[1], self.area.y0), self.area.y1)
            camera.center_on(*self.to_world(mx, my))
        if inp.right_clicked and self.contains(inp.mouse):
            units = getattr(self.engine, "units", None)
            if units is not None and units.selected_units:
                units.order_move(units.selected_units, self.to_world(*inp.mouse))

    def _on_world_loaded(self, bounds) -> None:
        physics = getattr(self.engine, "physics", None)
        walls = physics.wall_bounds() if physics is not None else []
        self._walls = walls if len(walls) <= MAX_WALLS else []

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self._clear()
        self._covered = False                              # revu à la prochaine mise à jour
        camera = getattr(self.engine, "camera", None)
        world = getattr(self.engine, "world", None)
        bounds = getattr(world, "bounds", None)
        if camera is None or not camera.minimap or bounds is None:
            return
        self._bounds = tuple(float(v) for v in bounds)
        self._projection = getattr(world, "projection", None)
        display = world.display_bounds if self._projection is not None else bounds
        self._display = tuple(float(v) for v in display)
        self._place()

    def _place(self) -> None:
        """Pose la minicarte en haut à droite de l'écran (de nouveau quand sa
        largeur change), à sa taille : :data:`SIZE`, moins dans une petite
        vue (:data:`MAX_SHARE`)."""
        self._clear()
        _dx, _dy, dw, dh = self._display
        view_w, view_h = self.engine.view_size
        self._view_width = view_w
        side = min(SIZE, view_w * MAX_SHARE[0], view_h * MAX_SHARE[1])
        self._scale = side / max(dw, dh, 1.0)
        width, height = dw * self._scale, dh * self._scale
        self.area = Box(view_w - MARGIN - width, MARGIN, view_w - MARGIN, MARGIN + height)
        self.active = True
        self._draw_static(self.engine.camera)
        self._wait = 0.0

    def _draw_static(self, camera) -> None:
        render = getattr(self.engine, "render", None)
        if render is None or not render.active:
            return
        a = self.area
        add = self._static.append
        add(render.add_rect(self, a.x0 - 1, a.y0 - 1, a.x1 - a.x0 + 2, a.y1 - a.y0 + 2, BORDER,
                            layer=UI_LAYER))
        add(render.add_rect(self, a.x0, a.y0, a.x1 - a.x0, a.y1 - a.y0,
                            (*camera.background, 255), layer=UI_LAYER + 1))
        for left, y_a, right, y_b in self._walls:      # (en iso : le rectangle englobant)
            corners = [self.to_map(x, y) for x in (left, right) for y in (y_a, y_b)]
            x0, x1 = min(c[0] for c in corners), max(c[0] for c in corners)
            y0, y1 = min(c[1] for c in corners), max(c[1] for c in corners)
            x0, x1 = max(a.x0, x0), min(a.x1, x1)
            y0, y1 = max(a.y0, y0), min(a.y1, y1)
            if x1 > x0 and y1 > y0:
                add(render.add_rect(self, x0, y0, max(1.0, x1 - x0), max(1.0, y1 - y0),
                                    WALL_COLOR, layer=UI_LAYER + 2))

    def _pool(self, pool: list, index: int, layer: int):
        render = self.engine.render
        while len(pool) <= index:
            pool.append(render.add_rect(self, 0, 0, 1, 1, (0, 0, 0, 0), layer=layer))
        return pool[index]

    def _draw_dots(self) -> None:
        render = getattr(self.engine, "render", None)
        scene = self.engine.scene
        if render is None or not render.active or scene is None:
            return
        fog = getattr(self.engine, "fog", None)
        units = getattr(self.engine, "units", None)
        count = 0
        for entity in scene.all_entities():
            deposit = entity.get_component("Deposit")
            camp = camps.camp_of(entity)
            if deposit is None and not camp:
                continue
            if units is not None and not units._alive(entity):
                continue
            if fog is not None and not fog.shown(entity):
                continue
            box = body_box(entity)
            x, y = self.to_map(*box.center)
            if deposit is not None:
                color, size = RESOURCE_COLORS.get(str(deposit.props.get("resource")),
                                                  (200, 200, 200, 255)), 2.0
            else:
                color = (*camps.color(camp), 255)
                size = max(2.0, (box.x1 - box.x0) * self._scale) \
                    if entity.has_component("Building") else 2.5
            dot = self._pool(self._dots, count, UI_LAYER + 4)
            dot.set(x=x - size / 2, y=y - size / 2, width=size, height=size, color=color,
                    visible=True)
            count += 1
        for dot in self._dots[count:]:
            dot.set(visible=False)

    def _draw_fog(self) -> None:
        """Brouillard de la minicarte : une bande par suite de cases semblables."""
        fog = getattr(self.engine, "fog", None)
        render = getattr(self.engine, "render", None)
        if fog is None or not fog.active or render is None or not render.active \
                or fog.version == self._fog_version:
            return
        self._fog_version = fog.version
        count = 0
        a = self.area
        for state, x0, y0, x1, y1 in self._fog_runs(fog):
            x0, x1 = max(a.x0, x0), min(a.x1, x1)
            y0, y1 = max(a.y0, y0), min(a.y1, y1)
            if x1 <= x0 or y1 <= y0:
                continue
            band = self._pool(self._fog, count, UI_LAYER + 5)
            band.set(x=x0, y=y0, width=max(0.5, x1 - x0), height=max(0.5, y1 - y0),
                     color=FOG[state], visible=True)
            count += 1
        for band in self._fog[count:]:
            band.set(visible=False)

    def _fog_runs(self, fog):
        """Bandes ``(état, x0, y0, x1, y1)`` (minicarte) des cases pas en vue, par
        suites de cases semblables : sur une même ligne de la carte, ou, en
        isométrique, sur une même ligne de l'écran (des losanges côte à côte,
        couverts chacun par une bande de leur largeur et de la moitié de leur
        hauteur : les bandes de deux lignes voisines s'emboîtent)."""
        from orvyx.runtime.managers.fog import CELL

        ox, oy = fog.origin
        cols, rows, cells = fog.cols, fog.rows, fog.cells
        if self._projection is None:
            lines = ([(c, r) for c in range(cols)] for r in range(rows))
        else:
            lines = ([(i, k - i) for i in range(max(0, k - rows + 1), min(cols - 1, k) + 1)]
                     for k in range(cols + rows - 1))
        for line in lines:
            n = 0
            while n < len(line):
                state = cells[line[n][1] * cols + line[n][0]]
                end = n
                while end + 1 < len(line) and \
                        cells[line[end + 1][1] * cols + line[end + 1][0]] == state:
                    end += 1
                if state != VISIBLE:
                    first, last = line[n], line[end]
                    if self._projection is None:
                        x0, y0 = self.to_map(ox + first[0] * CELL, oy + first[1] * CELL)
                        x1, y1 = self.to_map(ox + (last[0] + 1) * CELL, oy + (last[1] + 1) * CELL)
                    else:
                        half_w = CELL * self._projection.ratio * self._scale
                        quarter_h = CELL * self._scale / 4
                        fx, fy = self.to_map(ox + (first[0] + 0.5) * CELL,
                                             oy + (first[1] + 0.5) * CELL)
                        lx, _ = self.to_map(ox + (last[0] + 0.5) * CELL,
                                            oy + (last[1] + 0.5) * CELL)
                        x0, x1 = fx - half_w, lx + half_w
                        y0, y1 = fy - quarter_h, fy + quarter_h
                    yield state, x0, y0, x1, y1
                n = end + 1

    def _draw_view(self) -> None:
        render = getattr(self.engine, "render", None)
        camera = getattr(self.engine, "camera", None)
        if render is None or not render.active or camera is None:
            return
        left, top, width, height = camera.view_rect()      # (affichée : projetée en iso)
        x0, y0 = self._from_display(left, top)
        x1, y1 = self._from_display(left + width, top + height)
        a = self.area
        x0, x1 = max(a.x0, x0), min(a.x1, x1)
        y0, y1 = max(a.y0, y0), min(a.y1, y1)
        if not self._view:
            self._view = [render.add_rect(self, 0, 0, 1, 1, VIEW_COLOR, layer=UI_LAYER + 6)
                          for _ in range(4)]
        w, h = max(1.0, x1 - x0), max(1.0, y1 - y0)
        top_edge, bottom_edge, left_edge, right_edge = self._view
        top_edge.set(x=x0, y=y0, width=w, height=1)
        bottom_edge.set(x=x0, y=y1 - 1, width=w, height=1)
        left_edge.set(x=x0, y=y0, width=1, height=h)
        right_edge.set(x=x1 - 1, y=y0, width=1, height=h)

    def _clear(self) -> None:
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self)
        self._static, self._dots, self._fog, self._view = [], [], [], []
        self.pings, self._ping_rects = [], []
        self.active, self.area = False, None
        self._fog_version = -1
        self._dragging = False

