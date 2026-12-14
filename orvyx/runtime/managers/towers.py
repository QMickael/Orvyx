"""TowerManager : emplacements et tours (tower defense).

- Un **emplacement** (composant ``BuildSpot``, « Emplacement de tour ») est
  un endroit où l'on peut construire : un clic dessus ouvre le menu
  ``build``, qui propose ses tours (``tower_1`` à ``tower_4`` : des modèles
  d'entités, voir :mod:`orvyx.core.prefab`) avec leur prix.
- Une **tour** est un modèle d'entité avec un composant ``Tower`` (« Tour ») :
  son prix (``cost``), la tour qui la remplace quand on l'améliore
  (``upgrade``, un autre modèle, à son propre prix), et la part rendue quand
  on la vend (``sell``, en pour cent de ce qu'elle a coûté en tout). Elle tire
  avec son composant ``Shooter`` (portée ``range``, cible ``priority``).
  Un clic sur une tour construite ouvre le même menu : améliorer ou vendre.

L'argent est celui de l'inventaire (variable de partie ``argent``, élément
``money`` des menus) : construire ou améliorer sans assez d'argent est
refusé, avec un message. Les actions ``build``, ``upgrade_tower`` et
``sell_tower`` font la même chose sans menu.

Publie ``"tower.built"`` (tour, emplacement), ``"tower.upgraded"`` (nouvelle
tour, ancienne), ``"tower.sold"`` (tour, argent rendu) et ``"tower.refused"``
(modèle, raison : ``"money"``, ``"taken"``, ``"unknown"``).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from orvyx.core.scene import EntityData
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.screens import MenuScreen, ScreenManager

log = logging.getLogger(__name__)

#: Réglages d'un emplacement qui donnent les tours proposées.
SPOT_KEYS = ("tower_1", "tower_2", "tower_3", "tower_4")
#: Nom du menu de construction.
BUILD_MENU = "build"
#: Part rendue à la vente quand la tour ne le dit pas (pour cent).
DEFAULT_SELL = 50


@dataclass
class Built:
    """Une tour construite.

    Attributes:
        entity: la tour en jeu.
        spot: l'emplacement où elle est (``None`` : posée sans emplacement).
        spent: argent dépensé pour elle, améliorations comprises.
        prefab: le modèle dont elle est la copie.
    """

    entity: EntityData
    spot: EntityData | None
    spent: int
    prefab: str


class TowerManager(Manager):
    """Emplacements et tours (``engine.towers``)."""

    name = "towers"
    pausable = False            # le menu de construction met le jeu en pause

    def __init__(self, engine) -> None:
        super().__init__(engine)
        #: Tours construites, par uid de la tour.
        self.built: dict[str, Built] = {}

    def setup(self) -> None:
        """Suit les clics, les scènes et les tours qui quittent le jeu."""
        events = self.engine.events
        events.subscribe("entity.clicked", self._on_clicked)
        events.subscribe("scene.loaded", lambda scene: self.built.clear())
        events.subscribe("entity.removed", lambda e: self.built.pop(e.uid, None))

    # --- prix -------------------------------------------------------------

    def cost(self, prefab: str) -> int | None:
        """Prix de la tour ``prefab`` (``None`` : modèle introuvable)."""
        spawns = getattr(self.engine, "spawns", None)
        template = spawns.template(prefab) if spawns is not None and prefab else None
        if template is None:
            return None
        component = template.get_component("Tower")
        return max(0, int(component.props.get("cost", 0) or 0)) if component is not None else 0

    def offers(self, spot: EntityData) -> list[str]:
        """Tours proposées par l'emplacement ``spot`` (modèles)."""
        component = spot.get_component("BuildSpot")
        props = component.props if component is not None else {}
        return [str(props[k]) for k in SPOT_KEYS if props.get(k)]

    def tower_at(self, spot: EntityData) -> Built | None:
        """La tour construite sur ``spot`` (``None`` : l'emplacement est libre)."""
        return next((b for b in self.built.values() if b.spot is spot), None)

    def upgrade_of(self, tower: EntityData) -> str:
        """Modèle de l'amélioration de ``tower`` (vide : aucune)."""
        component = tower.get_component("Tower")
        return str(component.props.get("upgrade") or "") if component is not None else ""

    def refund(self, tower: EntityData) -> int:
        """Argent rendu si l'on vend ``tower``."""
        built = self.built.get(tower.uid)
        component = tower.get_component("Tower")
        part = int(component.props.get("sell", DEFAULT_SELL)) if component is not None else DEFAULT_SELL
        return (built.spent if built is not None else 0) * max(0, part) // 100

    # --- construire, améliorer, vendre -----------------------------------------------

    def build(self, spot: EntityData | None, prefab: str, *, at: tuple[float, float] | None = None,
              free: bool = False) -> EntityData | None:
        """Construit la tour ``prefab`` sur ``spot`` (ou en ``at`` sans emplacement).

        Args:
            spot: l'emplacement (libre).
            prefab: le modèle de la tour.
            at: position sans emplacement.
            free: sans payer (une tour donnée au départ).

        Returns:
            La tour, ou ``None`` (refusé : ``"tower.refused"``).
        """
        if spot is not None and self.tower_at(spot) is not None:
            return self._refuse(prefab, "taken")
        cost = self.cost(prefab)
        if cost is None:
            return self._refuse(prefab, "unknown")
        cost = 0 if free else cost
        inventory = getattr(self.engine, "inventory", None)
        if cost and (inventory is None or inventory.money < cost):
            return self._refuse(prefab, "money")
        x, y = (spot.x, spot.y) if spot is not None else (at or (0.0, 0.0))
        tower = self.engine.spawns.spawn(prefab, x, y)
        if tower is None:
            return self._refuse(prefab, "unknown")
        if cost:
            inventory.add_money(-cost)
        self.built[tower.uid] = Built(tower, spot, cost, prefab)
        self.engine.events.emit("tower.built", tower, spot)
        return tower

    def upgrade(self, tower: EntityData) -> EntityData | None:
        """Remplace ``tower`` par son amélioration, à son prix.

        Returns:
            La nouvelle tour, ou ``None`` (pas d'amélioration, pas assez d'argent).
        """
        built = self.built.get(tower.uid)
        prefab = self.upgrade_of(tower)
        if built is None or not prefab:
            return None
        cost = self.cost(prefab)
        inventory = getattr(self.engine, "inventory", None)
        if cost is None:
            return self._refuse(prefab, "unknown")
        if cost and (inventory is None or inventory.money < cost):
            return self._refuse(prefab, "money")
        new = self.engine.spawns.spawn(prefab, tower.x, tower.y)
        if new is None:
            return self._refuse(prefab, "unknown")
        if cost:
            inventory.add_money(-cost)
        self.built.pop(tower.uid, None)
        self.engine.remove_entity(tower, forever=False)
        self.built[new.uid] = Built(new, built.spot, built.spent + cost, prefab)
        self.engine.events.emit("tower.upgraded", new, tower)
        return new

    def sell(self, tower: EntityData) -> int | None:
        """Vend ``tower`` : elle quitte le jeu, son emplacement est libre.

        Returns:
            L'argent rendu, ou ``None`` si ce n'est pas une tour construite.
        """
        if tower.uid not in self.built:
            return None
        value = self.refund(tower)
        self.built.pop(tower.uid, None)
        self.engine.remove_entity(tower, forever=False)
        inventory = getattr(self.engine, "inventory", None)
        if value and inventory is not None:
            inventory.add_money(value)
        self.engine.events.emit("tower.sold", tower, value)
        return value

    def open_menu(self, entity: EntityData) -> MenuScreen | None:
        """Ouvre le menu de construction de l'emplacement (ou de la tour) ``entity``."""
        screens = getattr(self.engine, "screens", None)
        if screens is None:
            return None
        built = self.built.get(entity.uid)
        spot = built.spot if built is not None else entity
        screen = BuildScreen(screens, self, spot, built.entity if built is not None else None)
        screens.push(screen)
        return screen

    # --- interne ----------------------------------------------------------

    def _refuse(self, prefab: str, reason: str) -> None:
        self.engine.events.emit("tower.refused", prefab, reason)
        return None

    def _on_clicked(self, entity: EntityData) -> None:
        if entity.uid in self.built:
            self.open_menu(entity)
        elif entity.has_component("BuildSpot"):
            built = self.tower_at(entity)
            self.open_menu(built.entity if built is not None else entity)


class BuildScreen(MenuScreen):
    """Menu de construction (``build``) d'un emplacement, ou d'une tour construite.

    Éléments par ``id`` : ``title`` (le nom de l'emplacement ou de la tour),
    ``money`` (l'argent), ``towers`` (une ligne par tour proposée, « nom —
    prix » ; pour une tour construite : « Améliorer — prix » et « Vendre —
    +argent rendu »), ``message`` (refus), et les autres éléments tels quels.
    Une construction ou une amélioration réussie ferme le menu.
    """

    def __init__(self, manager: ScreenManager, towers: TowerManager, spot: EntityData | None,
                 tower: EntityData | None) -> None:
        self.towers = towers
        self.spot = spot
        self.tower = tower
        self.message = ""
        MenuScreen.__init__(self, manager, BUILD_MENU)

    @property
    def elements(self) -> list[dict]:
        """Les éléments du menu, avec les tours (ou les choix d'une tour)."""
        inventory = getattr(self.engine, "inventory", None)
        elements: list[dict] = []
        for element in MenuScreen.elements.fget(self):
            kind = element.get("id")
            rest = {k: v for k, v in element.items() if k not in ("type", "id", "text")}
            if kind == "towers":
                lines = self._lines()
                elements.extend({**rest, **line} for line in lines)
                if not lines:
                    elements.append(element)
            elif kind == "title":
                owner = self.tower or self.spot
                elements.append({**element, "text": owner.name if owner is not None
                                 else str(element.get("text") or "")})
            elif kind == "money":
                money = inventory.money if inventory is not None else 0
                elements.append({**element, "text": self.text(
                    str(element.get("text") or "menu.money"), value=money)})
            elif kind == "message":
                elements.append({**element, "text": self.message})
            else:
                elements.append(element)
        return elements

    def _lines(self) -> list[dict]:
        towers = self.towers
        if self.tower is not None:
            lines = []
            upgrade = towers.upgrade_of(self.tower)
            if upgrade:
                cost = towers.cost(upgrade)
                lines.append({"type": "button", "id": "upgrade",
                              "text": self.text("menu.build_upgrade", cost=cost or 0),
                              "action": {"action": "upgrade_tower"}})
            lines.append({"type": "button", "id": "sell",
                          "text": self.text("menu.build_sell", value=towers.refund(self.tower)),
                          "action": {"action": "sell_tower"}})
            return lines
        if self.spot is None:
            return []
        lines = []
        spawns = getattr(self.engine, "spawns", None)
        for prefab in towers.offers(self.spot):
            template = spawns.template(prefab) if spawns is not None else None
            if template is None:
                continue
            lines.append({"type": "button", "id": f"tower:{prefab}",
                          "text": f"{template.name}  —  {towers.cost(prefab)}",
                          "action": {"action": "build", "prefab": prefab}})
        return lines

    def press(self, index: int) -> bool:
        """Construit, améliore ou vend ; ferme le menu quand c'est fait."""
        element = self.elements[index]
        action = element.get("action")
        name = action.get("action") if isinstance(action, dict) else None
        if name not in ("build", "upgrade_tower", "sell_tower"):
            return super().press(index)
        refused: list[str] = []

        def on_refused(_prefab: str, reason: str) -> None:
            refused.append(reason)

        self.engine.events.subscribe("tower.refused", on_refused)
        try:
            if name == "build":
                done = self.towers.build(self.spot, str(action["prefab"])) is not None
            elif name == "upgrade_tower":
                done = self.towers.upgrade(self.tower) is not None
            else:
                done = self.towers.sell(self.tower) is not None
        finally:
            self.engine.events.unsubscribe("tower.refused", on_refused)
        if done:
            if self.manager.top is self:
                self.manager.pop()
            return True
        self.message = self.text("menu.build_no_money" if "money" in refused
                                 else "menu.build_refused")
        self.refresh()
        return False
