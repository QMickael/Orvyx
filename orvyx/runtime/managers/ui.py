"""UIManager : interface du jeu, par-dessus le monde.

- **Barre de vie** : en haut à gauche, si le joueur a un composant ``Health``
  (``current`` sur ``maximum``) ; elle suit sa valeur à chaque image.
- **HUD du projet** : si le projet a un menu ``menus/hud.json``, ses textes
  et ses images sont dessinés par-dessus le jeu, sans le mettre en pause ni
  prendre les touches. Ses textes citent les variables de la partie
  (``"Pièces : {pieces}"``) et sont mis à jour quand elles changent ;
  ``"health_bar": false`` y cache la barre de vie.
- **Notifications** : messages courts en haut au centre (« Nouvelle quête :
  … »), :meth:`UIManager.notify` ; chacun reste :data:`NOTE_TIME` secondes.
- **Menus** : le menu de l'écran du dessus (voir :mod:`.screens` et
  :mod:`orvyx.runtime.menus`) : fond, textes, images, boutons, curseurs et
  cases placés par ancrage, l'élément choisi en surbrillance ; le jeu reste
  visible, assombri, sauf sous un écran opaque (menu titre).

Tout est dessiné par le RenderManager (:meth:`~.render.RenderManager.add_rect`,
:meth:`~.render.RenderManager.add_text`), en pixels de la fenêtre.
"""

from __future__ import annotations

from orvyx.runtime import menus
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.screens import MenuScreen

#: Couleurs de l'interface (r, g, b, a).
TEXT_COLOR = (240, 240, 240, 255)
SELECTED_COLOR = (255, 217, 102, 255)
DIM_COLOR = (0, 0, 0, 160)
OPAQUE_COLOR = (20, 24, 32, 255)
BAR_BACK = (20, 20, 20, 200)
BAR_FILL = (214, 58, 58, 255)
SLIDER_BACK = (255, 255, 255, 60)

#: Barre de vie : marge, largeur, hauteur (pixels).
BAR_MARGIN, BAR_WIDTH, BAR_HEIGHT = 16, 200, 18

#: Calques de l'interface.
HUD_LAYER, MENU_LAYER = 0, 10
#: Nom du menu dessiné par-dessus le jeu (``menus/hud.json``).
HUD_MENU = "hud"

#: Notifications : durée (secondes), taille du texte, marge intérieure, écart.
NOTE_TIME, NOTE_SIZE, NOTE_PADDING, NOTE_GAP = 3.0, 14, 8, 6
NOTE_BACK = (20, 24, 32, 210)


class UIManager(Manager):
    """Barre de vie et menus.

    Attributes:
        menu_lines: textes des éléments qu'on peut choisir dans le menu
            affiché, dans l'ordre de navigation (vide : pas de menu).
        placed: éléments du menu affiché, placés (voir :func:`orvyx.runtime.menus.layout`).
        placed_screen: l'écran dont :attr:`placed` est la mise en page.
        health: ``(current, maximum)`` affichés, ``None`` sans barre de vie.
        notes: notifications affichées : ``[texte, secondes restantes]``.
    """

    name = "ui"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.menu_lines: list[str] = []
        self.placed: list[menus.Placed] = []
        self.placed_screen: MenuScreen | None = None
        self.health: tuple[int, int] | None = None
        self._hud = object()            # propriétaires des éléments dessinés
        self._menu = object()
        self._menu_key = None
        self._hud_size = None
        self._bar = None
        self._fill = None
        self._label = None
        self.notes: list[list] = []
        #: Haut des notifications (pixels) ; ``None`` : en haut de l'écran.
        #: Un jeu de stratégie les met sous sa barre des ressources.
        self.notes_top: float | None = None
        self._notes = object()
        self._notes_key = None
        #: Éléments du HUD du projet, placés (vide : pas de HUD).
        self.hud_placed: list[menus.Placed] = []
        self._overlay: MenuScreen | None = None
        self._overlay_owner = object()
        self._overlay_key = None

    def update(self, dt: float) -> None:
        """Met la barre de vie, les notifications et le menu à jour."""
        size = self.engine.view_size
        self._update_hud(size)
        self._update_overlay(size)
        self._update_notes(dt, size)
        self._update_menu(size)

    def notify(self, text: str, seconds: float = NOTE_TIME) -> None:
        """Affiche ``text`` en haut au centre pendant ``seconds`` secondes."""
        self.notes.append([str(text), float(seconds)])

    def _update_notes(self, dt: float, size) -> None:
        top = getattr(getattr(self.engine, "screens", None), "top", None)
        if not (top is not None and top.pauses_game):      # le temps passe en jeu seulement
            for note in self.notes:
                note[1] -= dt
            self.notes = [n for n in self.notes if n[1] > 0]
        hidden = top is not None and top.opaque
        key = (tuple(n[0] for n in self.notes), size, hidden, self.notes_top)
        if key == self._notes_key:
            return
        self._notes_key = key
        render = self.engine.render
        render.remove_owner(self._notes)
        if hidden:
            return
        y = BAR_MARGIN if self.notes_top is None else self.notes_top
        for text, _left in self.notes:
            w, h = render.measure_text(text, NOTE_SIZE)
            box_w, box_h = w + 2 * NOTE_PADDING, h + 2 * NOTE_PADDING
            x = (size[0] - box_w) / 2
            render.add_rect(self._notes, x, y, box_w, box_h, NOTE_BACK, layer=HUD_LAYER)
            render.add_text(self._notes, text, size[0] / 2, y + box_h / 2, font_size=NOTE_SIZE,
                            color=SELECTED_COLOR, anchor_x="center", anchor_y="center",
                            layer=HUD_LAYER + 1)
            y += box_h + NOTE_GAP

    def shutdown(self) -> None:
        """Retire l'interface."""
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self._hud)
            render.remove_owner(self._menu)
            render.remove_owner(self._notes)
            render.remove_owner(self._overlay_owner)
        self._overlay, self._overlay_key, self.hud_placed = None, None, []
        self._menu_key = self._hud_size = self._notes_key = None
        self.notes = []
        self._bar = self._fill = self._label = None
        self.menu_lines = []
        self.health = None

    # --- barre de vie -----------------------------------------------------

    def _player_health(self) -> tuple[int, int] | None:
        entities = getattr(self.engine, "entities", None)
        actor = entities.player if entities is not None else None
        component = actor.entity.get_component("Health") if actor is not None else None
        if component is None:
            return None
        maximum = max(1, int(component.props.get("maximum", 10)))
        current = max(0, min(maximum, int(component.props.get("current", maximum))))
        return current, maximum

    def _update_hud(self, size) -> None:
        render = self.engine.render
        health = self._player_health()
        top = getattr(getattr(self.engine, "screens", None), "top", None)
        hud = getattr(getattr(self.engine, "screens", None), "menus", {}).get(HUD_MENU)
        hidden = isinstance(hud, dict) and hud.get("health_bar") is False
        visible = health is not None and not hidden and not (top is not None and top.opaque)
        if self._bar is None or size != self._hud_size:
            render.remove_owner(self._hud)
            m, w, h = BAR_MARGIN, BAR_WIDTH, BAR_HEIGHT
            self._bar = render.add_rect(self._hud, m, m, w, h, BAR_BACK, layer=HUD_LAYER)
            self._fill = render.add_rect(self._hud, m + 2, m + 2, w - 4, h - 4, BAR_FILL,
                                         layer=HUD_LAYER + 1)
            self._label = render.add_text(self._hud, "", m + w / 2, m + h / 2, font_size=10,
                                          color=TEXT_COLOR, anchor_x="center",
                                          anchor_y="center", layer=HUD_LAYER + 2)
            self._hud_size = size
        self.health = health if visible else None
        for widget in (self._bar, self._fill, self._label):
            widget.set(visible=visible)
        if visible:
            current, maximum = health
            self._fill.set(width=(BAR_WIDTH - 4) * current / maximum)
            language = getattr(self.engine, "language", None)
            text = (language.text("hud.health", current=current, maximum=maximum)
                    if language is not None else f"{current} / {maximum}")
            self._label.set(text=text)

    # --- HUD du projet ------------------------------------------------------

    def _update_overlay(self, size) -> None:
        """Dessine le menu ``hud`` du projet par-dessus le jeu (voir le module)."""
        screens = getattr(self.engine, "screens", None)
        render = self.engine.render
        if screens is None or HUD_MENU not in screens.menus:
            if self._overlay_key is not None:
                render.remove_owner(self._overlay_owner)
            self._overlay, self._overlay_key, self.hud_placed = None, None, []
            return
        if self._overlay is None:
            self._overlay = MenuScreen(screens, HUD_MENU)
        else:
            self._overlay.refresh()                       # conditions « if »
        overlay = self._overlay
        top = screens.top
        visible = not (top is not None and top.opaque)
        shown = [(i, e, overlay.label(i)) for i, e in overlay.shown]
        key = (tuple(label for _i, _e, label in shown), tuple(i for i, _e, _l in shown),
               size, visible)
        if key == self._overlay_key:
            return
        self._overlay_key = key
        render.remove_owner(self._overlay_owner)
        if not visible:
            self.hud_placed = []
            return
        resources = self.engine.resources
        self.hud_placed = menus.layout(
            overlay.menu, shown, size,
            lambda text, font_size, font: render.measure_text(text, font_size, 0, font),
            lambda path: render.image_size(resources.resolve(path)))
        for placed in self.hud_placed:
            self._draw_element(overlay.menu, placed, False, overlay,
                               owner=self._overlay_owner, layer=HUD_LAYER + 3)

    # --- menus ------------------------------------------------------------

    def _update_menu(self, size) -> None:
        screens = getattr(self.engine, "screens", None)
        top = screens.top if screens is not None else None
        if not isinstance(top, MenuScreen):
            if self._menu_key is not None:
                self.engine.render.remove_owner(self._menu)
            self._menu_key = None
            self.menu_lines, self.placed, self.placed_screen = [], [], None
            return
        shown = [(i, e, top.label(i)) for i, e in top.shown]
        values = tuple(top.value(e) for _i, e, _l in shown if e.get("type") in menus.BINDINGS)
        self.menu_lines = [item.text for item in top.items]
        key = (id(top), top.selected, tuple(label for _i, _e, label in shown), values, size)
        if key == self._menu_key:
            return
        self._menu_key = key
        render = self.engine.render
        render.remove_owner(self._menu)
        resources = self.engine.resources
        self.placed = menus.layout(
            top.menu, shown, size,
            lambda text, font_size, font: render.measure_text(text, font_size, 0, font),
            lambda path: render.image_size(resources.resolve(path)))
        self.placed_screen = top
        self._draw_background(top, size)
        chosen = top.element_of(top.selected) if top.items else None
        for placed in self.placed:
            self._draw_element(top.menu, placed, placed.index == chosen, top)

    def _draw_background(self, top: MenuScreen, size) -> None:
        render, (width, height) = self.engine.render, size
        background = top.menu.get("background")
        spec = background if isinstance(background, dict) else {"color": background}
        default = OPAQUE_COLOR if top.opaque else DIM_COLOR
        fill = menus.color(spec.get("color"), default) if spec.get("color") else default
        render.add_rect(self._menu, 0, 0, width, height, fill, layer=MENU_LAYER)
        if spec.get("image"):
            render.add_ui_image(self._menu, self.engine.resources.resolve(spec["image"]), 0, 0,
                                width, height, layer=MENU_LAYER)

    def _draw_element(self, menu: dict, placed: menus.Placed, chosen: bool,
                      top: MenuScreen, *, owner: object | None = None,
                      layer: int = MENU_LAYER + 1) -> None:
        render, element = self.engine.render, placed.element
        owner = self._menu if owner is None else owner
        kind = element.get("type")
        if kind == "image":
            render.add_ui_image(owner, self.engine.resources.resolve(str(element["image"])),
                                placed.x, placed.y, placed.width, placed.height, layer=layer)
            return
        if kind == "bar":
            life = top.bar_value(element)
            ratio = life[0] / life[1] if life is not None else 0.0
            render.add_rect(owner, placed.x, placed.y, placed.width, placed.height,
                            menus.color(element.get("back"), menus.BAR_BACK), layer=layer)
            render.add_rect(owner, placed.x, placed.y, placed.width * ratio, placed.height,
                            menus.color(element.get("color"), menus.BAR_COLOR), layer=layer + 1)
            return
        size = float(menus.style(menu, element, "size", menus.TEXT_SIZE))
        font = menus.style(menu, element, "font", None)
        normal = menus.color(menus.style(menu, element, "color", None), TEXT_COLOR)
        selected = menus.color(menus.style(menu, element, "selected_color", None), SELECTED_COLOR)
        color = selected if chosen else normal
        cx, cy = placed.center
        label = placed.label
        if kind == "button" and element.get("image"):          # icône, puis le texte
            icon = menus.icon_size(size)
            render.add_ui_image(owner, self.engine.resources.resolve(str(element["image"])),
                                placed.x, cy - icon / 2, icon, icon, layer=layer)
            text_left = placed.x + icon + menus.ICON_GAP
            if chosen:                           # les repères encadrent l'icône et le texte
                for mark, x, anchor in (("›", placed.x - menus.ICON_GAP, "right"),
                                        ("‹", placed.x + placed.width + menus.ICON_GAP, "left")):
                    render.add_text(owner, mark, x, cy, font_size=size, color=color,
                                    anchor_x=anchor, anchor_y="center", layer=layer, font=font)
            render.add_text(owner, label, (text_left + placed.x + placed.width) / 2, cy,
                            font_size=size, color=color, anchor_x="center", anchor_y="center",
                            layer=layer, font=font)
            return
        if kind in ("text", "button", "choice"):
            if chosen and kind != "text":
                label = f"›  {label}  ‹"
            render.add_text(owner, label, cx, cy, font_size=size, color=color,
                            anchor_x="center", anchor_y="center", layer=layer, font=font)
            return
        render.add_text(owner, label, placed.x + (menus.CHECK_SIZE + menus.CHECK_GAP
                                                  if kind == "checkbox" else 0), cy,
                        font_size=size, color=color, anchor_x="left", anchor_y="center",
                        layer=layer, font=font)
        if kind == "slider":
            value = max(0.0, min(1.0, float(top.value(element) or 0)))
            bx = placed.x + placed.width - menus.SLIDER_WIDTH
            by = cy - menus.SLIDER_HEIGHT / 2
            render.add_rect(owner, bx, by, menus.SLIDER_WIDTH, menus.SLIDER_HEIGHT,
                            SLIDER_BACK, layer=layer)
            render.add_rect(owner, bx, by, menus.SLIDER_WIDTH * value, menus.SLIDER_HEIGHT,
                            color, layer=layer + 1)
        elif kind == "checkbox":
            box, by = menus.CHECK_SIZE, cy - menus.CHECK_SIZE / 2
            render.add_rect(owner, placed.x, by, box, box, color, layer=layer)
            render.add_rect(owner, placed.x + 2, by + 2, box - 4, box - 4, OPAQUE_COLOR,
                            layer=layer + 1)
            if top.value(element):
                render.add_rect(owner, placed.x + 4, by + 4, box - 8, box - 8, color,
                                layer=layer + 2)
