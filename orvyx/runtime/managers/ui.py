"""UIManager : interface du jeu, par-dessus le monde.

- **Barre de vie** : en haut à gauche, si le joueur a un composant ``Health``
  (``current`` sur ``maximum``) ; elle suit sa valeur à chaque image.
- **Menus** : le menu de l'écran du dessus (voir :mod:`.screens`), centré,
  la ligne choisie en surbrillance ; le jeu reste visible, assombri, sauf
  sous un écran opaque (menu titre).

Tout est dessiné par le RenderManager (:meth:`~.render.RenderManager.add_rect`,
:meth:`~.render.RenderManager.add_text`), en pixels de la fenêtre.
"""

from __future__ import annotations

from orvyx.runtime.managers.base import Manager

#: Couleurs de l'interface (r, g, b, a).
TEXT_COLOR = (240, 240, 240, 255)
SELECTED_COLOR = (255, 217, 102, 255)
DIM_COLOR = (0, 0, 0, 160)
OPAQUE_COLOR = (20, 24, 32, 255)
BAR_BACK = (20, 20, 20, 200)
BAR_FILL = (214, 58, 58, 255)

#: Barre de vie : marge, largeur, hauteur (pixels).
BAR_MARGIN, BAR_WIDTH, BAR_HEIGHT = 16, 200, 18

#: Calques de l'interface.
HUD_LAYER, MENU_LAYER = 0, 10


class UIManager(Manager):
    """Barre de vie et menus.

    Attributes:
        menu_lines: textes du menu affiché (vide : pas de menu).
        health: ``(current, maximum)`` affichés, ``None`` sans barre de vie.
    """

    name = "ui"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.menu_lines: list[str] = []
        self.health: tuple[int, int] | None = None
        self._hud = object()            # propriétaires des éléments dessinés
        self._menu = object()
        self._menu_key = None
        self._hud_size = None
        self._bar = None
        self._fill = None
        self._label = None

    def update(self, dt: float) -> None:
        """Met la barre de vie et le menu à jour."""
        size = self.engine.view_size
        self._update_hud(size)
        self._update_menu(size)

    def shutdown(self) -> None:
        """Retire l'interface."""
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self._hud)
            render.remove_owner(self._menu)
        self._menu_key = self._hud_size = None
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
        visible = health is not None and not (top is not None and top.opaque)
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

    # --- menus ------------------------------------------------------------

    def _update_menu(self, size) -> None:
        screens = getattr(self.engine, "screens", None)
        top = screens.top if screens is not None else None
        lines = [item.text for item in top.items] if top is not None else []
        key = (id(top), top.selected if top else 0, tuple(lines), top.title if top else "",
               size)
        if key == self._menu_key:
            return
        self._menu_key = key
        render = self.engine.render
        render.remove_owner(self._menu)
        self.menu_lines = lines
        if not lines:
            return
        width, height = size
        render.add_rect(self._menu, 0, 0, width, height,
                        OPAQUE_COLOR if top.opaque else DIM_COLOR, layer=MENU_LAYER)
        y = height * 0.3
        if top.title:
            render.add_text(self._menu, top.title, width / 2, y, font_size=32, color=TEXT_COLOR,
                            anchor_x="center", anchor_y="center", layer=MENU_LAYER + 1)
            y += 80
        for i, line in enumerate(lines):
            chosen = i == top.selected
            render.add_text(self._menu, f"›  {line}  ‹" if chosen else line, width / 2, y,
                            font_size=20, color=SELECTED_COLOR if chosen else TEXT_COLOR,
                            anchor_x="center", anchor_y="center", layer=MENU_LAYER + 1)
            y += 44
