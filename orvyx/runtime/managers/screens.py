"""ScreenManager : pile d'écrans (titre, jeu, pause, options).

« Continuer » (menu titre) et « Sauvegarder » (pause) passent par le
SaveManager (:mod:`.saves`).

L'écran du dessus reçoit les entrées. Un écran qui « met le jeu en pause »
(tous sauf :class:`GameScreen`) arrête les managers ``pausable`` : le monde
se fige sous le menu. L'UIManager dessine le menu de l'écran du dessus.

Navigation des menus : ``move_up`` / ``move_down`` choisissent, ``confirm``
valide, ``move_left`` / ``move_right`` règlent une valeur (langue, volume),
``cancel`` (ou ``pause``, donc Échap) revient en arrière, sauf au menu titre.

Les textes des menus sont traduits par le LanguageManager (:mod:`.language`).

Le menu titre n'est montré que si le projet l'active (``"title_screen": true``
dans la section ``engine`` du manifeste) : sinon F5 mène droit au jeu.

**Défaite** : quand le joueur tombe à 0 (``health.dead``), le menu ``defeat``
s'ouvre après :data:`DEFEAT_DELAY` secondes (le temps de voir sa chute) :
reprendre la sauvegarde (action ``load_game``), recommencer la scène
(``restart``), menu principal ou quitter. Un ``menus/defeat.json`` du projet
le remplace.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from orvyx.core import controls as controls_format
from orvyx.runtime import actions as actions_format
from orvyx.runtime import menus, roles
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.input import PAD
from orvyx.runtime.managers.language import builtin_text
from orvyx.runtime.texts import format_text

#: Dossier des menus, dans le projet.
MENUS_FOLDER = "menus"

#: Délai entre la chute du joueur et le menu de défaite (secondes).
DEFEAT_DELAY = 1.0
#: Menu ouvert quand le joueur tombe.
DEFEAT_MENU = "defeat"
#: Menu de l'inventaire (touche ``inventory``, ou depuis la pause).
INVENTORY_MENU = "inventory"
#: Menu de la boutique (action ``shop``).
SHOP_MENU = "shop"
#: Journal de quêtes (touche ``quests``, ou depuis la pause).
QUESTS_MENU = "quests"
#: Touches du joueur (depuis les options).
CONTROLS_MENU = "controls"
#: Meilleurs scores (depuis le menu titre).
SCORES_MENU = "scores"
#: Couleur de la ligne du dernier score enregistré.
LATEST_SCORE_COLOR = "#ffd966"

log = logging.getLogger(__name__)


@dataclass
class MenuItem:
    """Une ligne de menu.

    Attributes:
        label: texte, ou fonction qui le donne (valeur qui change : « Plein écran : oui »).
        action: appelée quand la ligne est validée.
        adjust: appelée avec -1 ou +1 par ``move_left`` / ``move_right``
            (valeur réglable), ``None`` sinon.
    """

    label: str | Callable[[], str]
    action: Callable[[], None]
    adjust: Callable[[int], None] | None = None

    @property
    def text(self) -> str:
        """Texte affiché."""
        return self.label() if callable(self.label) else self.label


class Screen:
    """Un écran de la pile.

    Attributes:
        name: identifiant (``"game"``, ``"pause"``…).
        title_key: clé du titre (traduit par :attr:`title`).
        pauses_game: fige le monde tant qu'il est au-dessus de la pile.
        opaque: cache entièrement le jeu (sinon il reste visible, assombri).
        items: lignes du menu (vide : pas de menu).
        selected: ligne choisie.
    """

    name = "screen"
    title_key = ""
    pauses_game = True
    opaque = False
    can_go_back = True

    def __init__(self, manager: ScreenManager) -> None:
        self.manager = manager
        self.engine = manager.engine
        self.items: list[MenuItem] = []
        self.selected = 0

    @property
    def title(self) -> str:
        """Titre affiché au-dessus du menu (traduit)."""
        return self.text(self.title_key) if self.title_key else ""

    def text(self, key: str, **values) -> str:
        """Texte ``key`` dans la langue du jeu."""
        language = getattr(self.engine, "language", None)
        if language is None:
            return builtin_text(key, **values)
        return language.text(key, **values)

    def on_enter(self) -> None:
        """L'écran arrive au-dessus de la pile."""

    def update(self, dt: float) -> None:
        """Parcourt le menu avec les actions de l'InputManager."""
        if not self.items:
            return
        inp = self.engine.input
        events = self.engine.events
        item = self.items[self.selected]
        if inp.pressed("move_down"):
            self.selected = (self.selected + 1) % len(self.items)
            events.emit("menu.moved", self)
        elif inp.pressed("move_up"):
            self.selected = (self.selected - 1) % len(self.items)
            events.emit("menu.moved", self)
        elif item.adjust is not None and (inp.pressed("move_left") or inp.pressed("move_right")):
            item.adjust(1 if inp.pressed("move_right") else -1)
            events.emit("menu.moved", self)
        elif inp.pressed("confirm"):
            events.emit("menu.confirmed", self)
            item.action()
        elif (inp.pressed("cancel") or inp.pressed("pause")) and self.can_go_back:
            self.manager.pop()


class _Counts(dict):
    """Nombre de chaque objet de l'inventaire (0 pour un objet qu'on n'a pas)."""

    def __missing__(self, key: str):
        return 0


class GameValues(dict):
    """Valeurs des ``{nom}`` d'un texte de menu : les variables de la partie
    (``{pieces}``, ``{argent}``), 0 pour une variable pas encore créée ;
    ``{items[cle]}`` : combien on a de l'objet ``cle``."""

    def __init__(self, engine) -> None:
        super().__init__()
        inventory = getattr(engine, "inventory", None)
        self["items"] = _Counts(inventory.contents if inventory is not None else {})
        scripts = getattr(engine, "scripts", None)
        for name, value in (scripts.game.items() if scripts is not None else ()):
            if isinstance(name, str) and isinstance(value, (int, float, str, bool)):
                self[name] = value

    def __missing__(self, key: str):
        return 0


class GameScreen(Screen):
    """Le jeu lui-même : toujours au fond de la pile ; ``pause`` ouvre la pause."""

    name = "game"
    pauses_game = False

    def update(self, dt: float) -> None:
        """Ouvre la pause sur l'action ``pause``, l'inventaire sur ``inventory``
        (pas pendant un dialogue)."""
        inp = self.engine.input
        if inp.pressed("pause"):
            self.manager.push(PauseScreen(self.manager))
        elif inp.pressed("inventory") or inp.pressed("quests"):
            dialog = getattr(self.engine, "dialog", None)
            if dialog is None or not dialog.active:
                self.manager.open_menu(INVENTORY_MENU if inp.pressed("inventory") else QUESTS_MENU)


class MenuScreen(Screen):
    """Un écran décrit par un menu (voir :mod:`orvyx.runtime.menus`).

    Les éléments qu'on peut choisir (boutons, curseurs, cases, choix)
    deviennent les lignes :attr:`items`, parcourues au clavier et à la
    manette ; la souris choisit l'élément qu'elle survole et le valide d'un
    clic (sur un curseur : règle la valeur à l'endroit du clic).

    Attributes:
        menu: la description du menu.
        shown: ``(index, élément)`` des éléments affichés (conditions vraies).
    """

    def __init__(self, manager: ScreenManager, name: str, menu: dict | None = None) -> None:
        super().__init__(manager)
        self.name = name
        self.menu = menu if menu is not None else manager.menu(name)
        opaque = self.menu.get("opaque", False)
        self.opaque = (manager.top is not None and manager.top.opaque) if opaque is None \
            else bool(opaque)
        self.pauses_game = bool(self.menu.get("pauses_game", True))
        self.can_go_back = self.menu.get("back", True) is not False
        self.shown: list[tuple[int, dict]] = []
        self._item_index: list[int] = []            # ligne → index de l'élément
        self._after: dict[int, bool] = {}           # résultat de la dernière action d'un bouton
        self._hidden: set[int] = set()
        self.refresh()

    # --- éléments -------------------------------------------------------------------

    @property
    def elements(self) -> list[dict]:
        """Les éléments du menu."""
        elements = self.menu.get("elements")
        return [e for e in elements if isinstance(e, dict)] if isinstance(elements, list) else []

    def refresh(self) -> None:
        """Relit les conditions des éléments (``if``) et refait les lignes."""
        keep = self._item_index[self.selected] if self._item_index and \
            self.selected < len(self._item_index) else None
        actions = getattr(self.engine, "actions", None)
        self.shown = []
        for index, element in enumerate(self.elements):
            if index in self._hidden:
                continue
            if "if" in element and actions is not None and not actions.test(
                    element["if"], source=f"menu {self.name}"):
                continue
            if element.get("type") == "bar" and self.bar_value(element) is None:
                continue                            # l'entité n'est pas là
            self.shown.append((index, element))
        focusable = [(i, e) for i, e in self.shown if e.get("type") in menus.FOCUSABLE]
        focusable.sort(key=lambda pair: (pair[1].get("order", pair[0]), pair[0]))
        self._item_index = [i for i, _ in focusable]
        self.items = [self._item(i, e) for i, e in focusable]
        self.selected = self._item_index.index(keep) if keep in self._item_index else 0

    def label(self, index: int) -> str:
        """Texte affiché de l'élément ``index`` (traduit, valeur comprise)."""
        element = self.elements[index]
        text = str(element.get("text", ""))
        after = element.get("after")
        if isinstance(after, dict) and index in self._after:
            text = str(after.get("ok" if self._after[index] else "failed", text))
        if element.get("type") == "bar":
            life = self.bar_value(element)
            return f"{life[0]}/{life[1]}" if life is not None else ""
        if not text:
            return ""
        values = GameValues(self.engine)
        values["title"] = self.text(self.engine.project.title)
        if element.get("type") in menus.BINDINGS:
            values["value"] = self._value_text(element)
        return format_text(self.text(text), values)

    def bar_value(self, element: dict) -> tuple[int, int] | None:
        """``(vie, maximum)`` de l'entité d'une barre (``bar``) ; ``None`` si
        elle n'est pas dans la scène, n'a pas de vie ou est morte."""
        name = str(element.get("entity") or "")
        scene, health = self.engine.scene, getattr(self.engine, "health", None)
        if not name or scene is None or health is None:
            return None
        if name == "player":
            entities = getattr(self.engine, "entities", None)
            actor = entities.player if entities is not None else None
            entity = actor.entity if actor is not None else None
        else:
            entity = next((e for e in scene.all_entities() if e.name == name), None)
        life = health.health(entity)
        return life if life is not None and life[0] > 0 else None

    def element_of(self, item: int) -> int:
        """Index de l'élément de la ligne ``item``."""
        return self._item_index[item]

    def _item(self, index: int, element: dict) -> MenuItem:
        kind = element.get("type")
        label = lambda i=index: self.label(i)  # noqa: E731
        if kind == "button":
            return MenuItem(label, lambda: self.press(index))
        if kind == "slider":
            step = float(element.get("step", VOLUME_STEP) or VOLUME_STEP)
            return MenuItem(label, lambda: self._set(element, _next_volume(self.value(element))),
                            lambda d: self._set(element, self.value(element) + d * step))
        if kind == "checkbox":
            return MenuItem(label, lambda: self._set(element, not self.value(element)),
                            lambda d: self._set(element, not self.value(element)))
        return MenuItem(label, lambda: self._cycle(element, 1),
                        lambda d: self._cycle(element, d))

    def press(self, index: int) -> bool:
        """Fait les actions du bouton ``index``."""
        element = self.elements[index]
        actions = getattr(self.engine, "actions", None)
        ok = True if actions is None else actions.run(element.get("action") or [],
                                                      source=f"menu {self.name}")
        if isinstance(element.get("after"), dict):
            self._after[index] = ok
        if not ok and element.get("hide_if_failed"):
            self._hidden.add(index)
            self.selected = 0
        self.refresh()
        return ok

    # --- valeurs (curseurs, cases, choix) ---------------------------------------------

    def value(self, element: dict) -> Any:
        """Valeur réglée par un curseur, une case ou un choix."""
        binding = element.get("value")
        sound = getattr(self.engine, "sound", None)
        if binding == "music_volume":
            return sound.music_volume if sound is not None else 1.0
        if binding == "sound_volume":
            return sound.sound_volume if sound is not None else 1.0
        if binding == "fullscreen":
            window = self.engine.window
            return bool(window is not None and window.fullscreen)
        if binding == "language":
            language = getattr(self.engine, "language", None)
            return language.current if language is not None else ""
        if binding == "rumble":
            return bool(self.engine.input.rumble_enabled)
        return None

    def _value_text(self, element: dict) -> str:
        value = self.value(element)
        kind = element.get("type")
        if kind == "slider":
            return str(round((value or 0) * 100))
        if kind == "checkbox":
            return self.text("common.yes" if value else "common.no")
        language = getattr(self.engine, "language", None)
        if element.get("value") == "language" and language is not None:
            return language.name_of(value)
        return str(value)

    def _set(self, element: dict, value: Any) -> None:
        binding = element.get("value")
        sound = getattr(self.engine, "sound", None)
        if binding == "music_volume" and sound is not None:
            sound.set_music_volume(value)
        elif binding == "sound_volume" and sound is not None:
            sound.set_sound_volume(value)
        elif binding == "fullscreen":
            window = self.engine.window
            if window is not None and bool(window.fullscreen) != bool(value):
                window.set_fullscreen(bool(value))
                self.engine.events.emit("window.fullscreen_changed", bool(window.fullscreen))
        elif binding == "rumble":
            self.engine.input.set_rumble(bool(value))

    def _cycle(self, element: dict, step: int) -> None:
        language = getattr(self.engine, "language", None)
        if element.get("value") == "language" and language is not None:
            language.cycle(step)

    def set_fraction(self, item: int, fraction: float) -> None:
        """Règle le curseur de la ligne ``item`` à ``fraction`` (0 à 1, souris)."""
        element = self.elements[self.element_of(item)]
        if element.get("type") == "slider":
            step = float(element.get("step", VOLUME_STEP) or VOLUME_STEP)
            self._set(element, round(max(0.0, min(1.0, fraction)) / step) * step)

    # --- entrées --------------------------------------------------------------------

    def update(self, dt: float) -> None:
        """Souris, puis clavier et manette."""
        if self.menu.get("close_on_pause") and self.engine.input.pressed("pause"):
            self.manager.pop()
            return
        if self._mouse():
            return
        super().update(dt)

    def _mouse(self) -> bool:
        """Survol et clic ; ``True`` si un clic a été traité."""
        inp = self.engine.input
        ui = getattr(self.engine, "ui", None)
        if ui is None or inp.mouse is None or ui.placed_screen is not self:
            return False
        hit = next((p for p in ui.placed if p.index in self._item_index
                    and p.contains(*inp.mouse)), None)
        if hit is None:
            return False
        item = self._item_index.index(hit.index)
        if inp.mouse_moved and item != self.selected:
            self.selected = item
            self.engine.events.emit("menu.moved", self)
        if not inp.clicked:
            return False
        self.selected = item
        self.engine.events.emit("menu.confirmed", self)
        if hit.element.get("type") == "slider":
            bar_x = hit.x + hit.width - menus.SLIDER_WIDTH
            self.set_fraction(item, (inp.mouse[0] - bar_x) / menus.SLIDER_WIDTH)
        else:
            self.items[item].action()
        return True


class TitleScreen(MenuScreen):
    """Menu titre (menu ``title``) : continuer, nouvelle partie, options, quitter."""

    def __init__(self, manager: ScreenManager) -> None:
        super().__init__(manager, "title")

    def new_game(self) -> None:
        """Lance une nouvelle partie (voir :meth:`ScreenManager.new_game`)."""
        self.manager.new_game()


class PauseScreen(MenuScreen):
    """Pause (menu ``pause``) : reprendre, sauvegarder, options, menu principal, quitter."""

    def __init__(self, manager: ScreenManager) -> None:
        super().__init__(manager, "pause")


class InventoryScreen(MenuScreen):
    """Inventaire (menu ``inventory``) : les objets du joueur.

    Dans le menu, l'élément d'``id`` ``items`` est remplacé par une ligne par
    objet (icône, nom, nombre) quand le sac n'est pas vide ; valider une ligne
    utilise l'objet (action ``use_item``). L'élément ``description`` montre
    celle de l'objet choisi. Un ``menus/inventory.json`` du projet peut donc
    changer la mise en page en gardant ces deux éléments.
    """

    def __init__(self, manager: ScreenManager) -> None:
        super().__init__(manager, INVENTORY_MENU)

    @property
    def elements(self) -> list[dict]:
        """Les éléments du menu, avec les objets du sac."""
        inventory = getattr(self.engine, "inventory", None)
        contents = inventory.contents if inventory is not None else {}
        elements: list[dict] = []
        description = None
        for element in super().elements:
            if element.get("id") == "items" and contents:
                for item, count in contents.items():
                    spec = inventory.items.get(item, {})
                    name = inventory.item_name(item)
                    line = {"type": "button", "id": f"item:{item}",
                            "text": f"{name}  ×{count}" if count > 1 or spec.get("stack") else name,
                            "action": {"action": "use_item", "item": item}
                            if inventory.can_use(item) else []}
                    if spec.get("icon"):
                        line["image"] = spec["icon"]
                    elements.append({**{k: v for k, v in element.items()
                                        if k not in ("type", "id", "text")}, **line})
            elif element.get("id") == "description":
                description = len(elements)
                elements.append(dict(element))
            elif element.get("id") == "money" and inventory is not None:
                elements.append({**element, "text": self.text(
                    str(element.get("text") or "menu.money"), value=inventory.money)})
            else:
                elements.append(element)
        if description is not None:
            chosen = self.chosen_item(elements)
            text = inventory.description(chosen) if chosen and inventory is not None else ""
            elements[description]["text"] = text
        return elements

    def chosen_item(self, elements: list[dict] | None = None) -> str | None:
        """Objet de la ligne choisie (``None`` : une autre ligne)."""
        elements = elements if elements is not None else self.elements
        index = getattr(self, "_item_index", None)
        selected = getattr(self, "selected", 0)
        if not index or selected >= len(index) or index[selected] >= len(elements):
            return None
        element_id = str(elements[index[selected]].get("id") or "")
        return element_id[5:] if element_id.startswith("item:") else None

    def update(self, dt: float) -> None:
        """La touche de l'inventaire le referme."""
        if self.engine.input.pressed("inventory"):
            self.manager.pop()
            return
        super().update(dt)


class ShopScreen(InventoryScreen):
    """Boutique (menu ``shop``), ouverte par l'action ``shop`` :

    .. code-block:: json

        {"action": "shop", "items": ["potion", {"item": "epee", "price": 8}],
         "sell": true, "title": "Chez Lise"}

    ``items`` : les objets proposés (au prix de leur fichier, ou à ``price``) ;
    ``sell`` : le joueur peut aussi vendre ses objets (la moitié de leur prix) ;
    ``title`` : le titre (un texte ou une clé). Acheter sans assez d'argent est
    refusé, avec un message.
    """

    def __init__(self, manager: ScreenManager, spec: dict | None = None) -> None:
        spec = spec or {}
        self.offers: list[tuple[str, int | None]] = []
        for entry in spec.get("items") or []:
            if isinstance(entry, dict) and entry.get("item"):
                price = entry.get("price")
                self.offers.append((str(entry["item"]), None if price is None else int(price)))
            elif isinstance(entry, str):
                self.offers.append((entry, None))
        self.can_sell = bool(spec.get("sell"))
        self.shop_title = str(spec.get("title") or "")
        self.selling = False
        self.message = ""
        MenuScreen.__init__(self, manager, SHOP_MENU)

    def _price(self, item: str, price: int | None) -> int:
        inventory = self.engine.inventory
        return inventory.price(item) if price is None else price

    @property
    def elements(self) -> list[dict]:
        """Les éléments du menu, avec les objets à acheter (ou à vendre)."""
        inventory = getattr(self.engine, "inventory", None)
        elements: list[dict] = []
        description = None
        for element in MenuScreen.elements.fget(self):
            kind = element.get("id")
            if kind == "items" and inventory is not None and self._lines(inventory):
                for line in self._lines(inventory):
                    elements.append({**{k: v for k, v in element.items()
                                        if k not in ("type", "id", "text")}, **line})
            elif kind == "title" and self.shop_title:
                elements.append({**element, "text": self.shop_title})
            elif kind == "money" and inventory is not None:
                elements.append({**element, "text": self.text(
                    str(element.get("text") or "menu.money"), value=inventory.money)})
            elif kind == "message":
                elements.append({**element, "text": self.message})
            elif kind == "mode":
                if self.can_sell:
                    elements.append({**element, "text": "menu.shop_buy" if self.selling
                                     else str(element.get("text") or "menu.shop_sell")})
            elif kind == "description":
                description = len(elements)
                elements.append(dict(element))
            else:
                elements.append(element)
        if description is not None:
            chosen = self.chosen_item(elements)
            elements[description]["text"] = inventory.description(chosen) \
                if chosen and inventory is not None else ""
        return elements

    def _lines(self, inventory) -> list[dict]:
        lines = []
        if self.selling:
            for item, count in inventory.contents.items():
                if inventory.price(item) <= 0:
                    continue                          # sans prix : ne se vend pas
                lines.append(self._line(inventory, item, f"{inventory.item_name(item)}  ×{count}",
                                        inventory.sell_price(item),
                                        {"action": "sell", "item": item}))
        else:
            for item, price in self.offers:
                if item not in inventory.items:
                    continue
                cost = self._price(item, price)
                action = {"action": "buy", "item": item}
                if price is not None:
                    action["price"] = price
                lines.append(self._line(inventory, item, inventory.item_name(item), cost, action))
        return lines

    @staticmethod
    def _line(inventory, item: str, name: str, price: int, action: dict) -> dict:
        line = {"type": "button", "id": f"item:{item}", "text": f"{name}  —  {price}",
                "action": action}
        icon = inventory.items.get(item, {}).get("icon")
        if icon:
            line["image"] = icon
        return line

    def press(self, index: int) -> bool:
        """Achète, vend, ou passe de l'achat à la vente ; le message dit ce qui s'est passé."""
        element = self.elements[index]
        inventory = self.engine.inventory
        if element.get("id") == "mode":
            self.selling = not self.selling
            self.message = ""
            self.selected = 0
            self.refresh()
            return True
        action = element.get("action")
        if isinstance(action, dict) and action.get("action") == "buy":
            item = action["item"]
            refused = inventory.can_buy(item, action.get("price"))
            if refused:
                self.message = self.text("menu.shop_full" if refused == "full"
                                         else "menu.shop_no_money")
                self.engine.events.emit("shop.refused", item, refused)
                self.refresh()
                return False
        ok = super().press(index)
        if isinstance(action, dict) and ok and action.get("action") in ("buy", "sell"):
            key = "menu.shop_bought" if action["action"] == "buy" else "menu.shop_sold"
            self.message = self.text(key, item=inventory.item_name(action["item"]))
            self.refresh()
        return ok

    def update(self, dt: float) -> None:
        """Comme un menu (la touche de l'inventaire ne la ferme pas)."""
        MenuScreen.update(self, dt)


class QuestsScreen(MenuScreen):
    """Journal de quêtes (menu ``quests``).

    L'élément d'``id`` ``active`` devient, pour chaque quête en cours, son titre
    et son étape (le texte de ``active`` reste quand il n'y en a pas) ;
    ``finished`` devient une ligne par quête terminée, sous ``finished_title``
    (tous deux cachés s'il n'y en a pas).
    """

    def __init__(self, manager: ScreenManager) -> None:
        super().__init__(manager, QUESTS_MENU)

    @property
    def elements(self) -> list[dict]:
        """Les éléments du menu, avec les quêtes du journal."""
        quests = getattr(self.engine, "quests", None)
        active = quests.active() if quests is not None else []
        finished = quests.finished() if quests is not None else []
        elements: list[dict] = []
        for element in super().elements:
            kind = element.get("id")
            rest = {k: v for k, v in element.items() if k not in ("id", "text")}
            if kind == "active" and active:
                for quest in active:
                    elements.append({**rest, "id": f"quest:{quest}", "text": quests.title(quest)})
                    step = quests.step_text(quest)
                    if step:
                        elements.append({**rest, "id": f"step:{quest}", "text": f"→ {step}",
                                         "size": 16, "margin": 8})
            elif kind in ("finished_title", "finished") and not finished:
                continue
            elif kind == "finished":
                elements.extend({**rest, "id": f"done:{quest}", "text": f"✓ {quests.title(quest)}"}
                                for quest in finished)
            else:
                elements.append(element)
        return elements

    def update(self, dt: float) -> None:
        """La touche du journal le referme."""
        if self.engine.input.pressed("quests"):
            self.manager.pop()
            return
        super().update(dt)


class ControlsScreen(MenuScreen):
    """Commandes (menu ``controls``) : le joueur change ses touches et ses boutons.

    L'élément d'``id`` ``actions`` devient une ligne par action (« Attaque :
    J, C », suivi de « · X » quand une manette est branchée) ; valider une
    ligne attend la nouvelle touche, ou le nouveau bouton de la manette (Échap,
    ou le bouton de ``pause`` de la manette, annule). Une touche déjà prise par une autre
    action du jeu est refusée, avec un message (élément ``message``) ; le
    bouton ``reset`` rend les commandes du jeu. Les choix sont gardés dans les
    préférences du joueur (InputManager, PreferencesManager).

    Attributes:
        waiting: action qui attend sa touche (``None`` : aucune).
        message: dernier message affiché.
    """

    def __init__(self, manager: ScreenManager) -> None:
        self.waiting: str | None = None
        self.message = ""
        super().__init__(manager, CONTROLS_MENU)

    def action_label(self, action: str) -> str:
        """Nom de ``action`` pour le joueur (son ``label``, sa clé ``input.<action>``,
        sinon son nom)."""
        control = self.engine.input.controls.get(action)
        key = (control.label if control is not None else "") or controls_format.label_key(action)
        text = self.text(key)
        if text == key and key == controls_format.label_key(action):
            return action.replace("_", " ").capitalize()
        return text

    def key_text(self, name: str) -> str:
        """Nom d'une touche pour le joueur, dans la langue du jeu (texte ``key.<NOM>``)."""
        text = self.text(f"key.{name}")
        return controls_format.key_label(name) if text == f"key.{name}" else text

    @property
    def elements(self) -> list[dict]:
        """Les éléments du menu, avec une ligne par action."""
        inp = self.engine.input
        elements: list[dict] = []
        for element in super().elements:
            kind = element.get("id")
            if kind == "actions":
                rest = {k: v for k, v in element.items() if k not in ("type", "id", "text")}
                pad = bool(inp.controllers)
                for action in inp.actions():
                    if action == self.waiting:
                        keys = self.text("controls.press_button" if inp.device == PAD
                                         else "controls.press_key")
                    else:
                        keys = ", ".join(map(self.key_text, inp.key_names(action))) or "—"
                        buttons = ", ".join(controls_format.input_label(f, n)
                                            for f, n in inp.pad_names(action))
                        if pad and buttons:
                            keys = f"{keys}  ·  {buttons}"
                    elements.append({**rest, "type": "button", "id": f"action:{action}",
                                     "text": f"{self.action_label(action)}  :  {keys}"})
            elif kind == "message":
                elements.append({**element, "text": self.message})
            else:
                elements.append(element)
        return elements

    def press(self, index: int) -> bool:
        """Une action : attend sa touche ; ``reset`` : commandes du jeu."""
        element = self.elements[index]
        element_id = str(element.get("id") or "")
        inp = self.engine.input
        if element_id.startswith("action:"):
            self.waiting = element_id[7:]
            self.message = ""
            inp.capture(self.key_chosen)
            inp.capture_pad(self.button_chosen)
            self.refresh()
            return True
        if element_id == "reset":
            inp.reset_controls()
            self.message = self.text("controls.reset_done")
            self.refresh()
            return True
        return super().press(index)

    def key_chosen(self, name: str | None) -> bool:
        """La touche ``name`` a été appuyée pour l'action attendue.

        Returns:
            ``True`` si elle lui est maintenant liée.
        """
        action, self.waiting = self.waiting, None
        inp = self.engine.input
        ok = False
        if action is None or name == "ESCAPE":
            self.message = ""
        elif name is None:
            self.message = self.text("controls.unknown_key")
        else:
            users = inp.users_of(name, besides=action)
            if users:
                self.message = self.text("controls.in_use", input=self.key_text(name),
                                         action=", ".join(self.action_label(a) for a in users))
            else:
                ok = inp.set_keys(action, [name])
                self.message = ""
        self.refresh()
        return ok

    def button_chosen(self, field_name: str, name: str) -> bool:
        """Le bouton (ou l'axe) ``name`` de la manette a été appuyé pour l'action
        attendue ; le bouton de la pause annule.

        Returns:
            ``True`` s'il lui est maintenant lié.
        """
        action, self.waiting = self.waiting, None
        inp = self.engine.input
        ok = False
        pause = inp.controls.get("pause")
        if action is None or (pause is not None and name in getattr(pause, field_name)
                              and action != "pause"):
            self.message = ""
        else:
            users = inp.pad_users_of(field_name, name, besides=action)
            if users:
                self.message = self.text(
                    "controls.in_use", input=controls_format.input_label(field_name, name),
                    action=", ".join(self.action_label(a) for a in users))
            else:
                ok = inp.set_pad(action, field_name, [name])
                self.message = ""
        self.refresh()
        return ok

    def update(self, dt: float) -> None:
        """Pendant l'attente d'une touche ou d'un bouton, rien d'autre ne compte."""
        if self.waiting is not None:
            inp = self.engine.input
            if not inp.capturing or inp.pressed("cancel"):
                inp.cancel_capture()
                self.waiting = None
                self.refresh()
            return
        super().update(dt)


def date_text(iso: str, language: str) -> str:
    """Date ``AAAA-MM-JJ`` pour le joueur : ``JJ/MM/AAAA`` en français,
    telle quelle sinon."""
    parts = iso.split("-")
    if language == "fr" and len(parts) == 3:
        return "/".join(reversed(parts))
    return iso


class ScoresScreen(MenuScreen):
    """Meilleurs scores (menu ``scores``).

    L'élément d'``id`` ``table`` devient une ligne par score (texte
    ``menu.scores_line`` : ``{rank}``, ``{score}``, ``{date}``) ; la ligne du
    dernier score enregistré est en couleur. Sans score, le texte de
    ``table`` reste. ``board`` (réglage du menu) choisit la table.
    """

    def __init__(self, manager: ScreenManager) -> None:
        super().__init__(manager, SCORES_MENU)

    @property
    def elements(self) -> list[dict]:
        """Les éléments du menu, avec la table."""
        score = getattr(self.engine, "score", None)
        board = str(self.menu.get("board") or "main")
        table = score.table(board) if score is not None else []
        latest = score.last if score is not None else None
        language = getattr(self.engine, "language", None)
        code = language.current if language is not None else ""
        elements: list[dict] = []
        for element in super().elements:
            if element.get("id") != "table" or not table:
                elements.append(element)
                continue
            rest = {k: v for k, v in element.items() if k not in ("id", "text")}
            for rank, entry in enumerate(table, start=1):
                line = {**rest, "id": f"score:{rank}",
                        "text": self.text("menu.scores_line", rank=rank, score=entry["score"],
                                          date=date_text(entry["date"], code))}
                if latest == (board, rank):
                    line["color"] = LATEST_SCORE_COLOR
                elements.append(line)
        return elements


class OptionsScreen(MenuScreen):
    """Options (menu ``options``) : plein écran, langue, volumes."""

    def __init__(self, manager: ScreenManager) -> None:
        super().__init__(manager, "options")


#: Écrans des menus du moteur (les autres menus sont des :class:`MenuScreen`).
SCREEN_CLASSES: dict[str, type[MenuScreen]] = {
    "title": TitleScreen, "pause": PauseScreen, "options": OptionsScreen,
    "inventory": InventoryScreen, "shop": ShopScreen, "quests": QuestsScreen,
    "controls": ControlsScreen, "scores": ScoresScreen,
}


#: Pas de réglage des volumes.
VOLUME_STEP = 0.1


def _next_volume(volume: float) -> float:
    """Volume suivant quand la ligne est validée : +10 %, puis retour à 0 après 100 %."""
    return 0.0 if volume >= 1.0 - 1e-6 else volume + VOLUME_STEP


class ScreenManager(Manager):
    """Pile d'écrans ; l'écran du dessus est actif.

    Événements : écoute ``"health.dead"`` (défaite du joueur) ; publie
    ``"screen.changed"`` (top) quand la pile change, ``"game.defeat"`` quand
    le menu de défaite s'ouvre et ``"game.restart"`` quand la scène recommence.

    Attributes:
        stack: les écrans, du fond (le jeu) au dessus.
        played: une partie a-t-elle déjà été lancée depuis le menu titre ?
    """

    name = "screens"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.stack: list[Screen] = []
        self.played = False
        self.menus: dict[str, dict] = {}
        self._defeat: float | None = None           # temps avant le menu de défaite

    def setup(self) -> None:
        """Lit les menus, pose le jeu au fond de la pile, et le menu titre
        par-dessus si le projet l'active (sauf départ sur une scène choisie :
        « Lancer depuis cette scène »)."""
        self.menus = self.load_menus()
        self.stack = [GameScreen(self)]
        self.engine.events.subscribe("health.dead", self._on_dead)
        start_menu = getattr(self.engine, "start_menu", None)
        if start_menu:                       # aperçu d'un menu (ScreenEd)
            self.played = True
            try:
                self.open_menu(start_menu)
                return
            except KeyError:
                log.warning("Menu de départ inconnu : %s", start_menu)
        if self.engine.project.title_screen and not getattr(self.engine, "start_scene", None):
            self.push(TitleScreen(self))
        else:
            self.played = True
            self._changed()

    def update(self, dt: float) -> None:
        """Fait réagir l'écran du dessus, puis règle la pause du moteur."""
        top = self.top
        if top is not None:
            top.update(dt)
            if top.pauses_game:                 # ce qu'il a lu ne sert pas aussi au jeu
                self.engine.input.consume()
        if self._defeat is not None and not self.engine.paused:
            self._defeat -= dt
            if self._defeat <= 0.0:
                self._defeat = None
                self._open_defeat()
        self._apply_pause()

    def shutdown(self) -> None:
        """Vide la pile."""
        self.stack.clear()
        self.engine.paused = False

    # --- API --------------------------------------------------------------

    @property
    def top(self) -> Screen | None:
        """L'écran actif."""
        return self.stack[-1] if self.stack else None

    def push(self, screen: Screen) -> None:
        """Pose ``screen`` au-dessus de la pile."""
        self.stack.append(screen)
        screen.on_enter()
        self._changed()

    def pop(self) -> Screen | None:
        """Retire l'écran du dessus (jamais le jeu, au fond)."""
        if len(self.stack) <= 1:
            return None
        screen = self.stack.pop()
        self.stack[-1].on_enter()
        self._changed()
        return screen

    def reset(self) -> None:
        """Retire tous les menus : retour au jeu."""
        del self.stack[1:]
        self._changed()

    def show_title(self) -> None:
        """Revient au menu titre."""
        del self.stack[1:]
        self.push(TitleScreen(self))

    def menu(self, name: str) -> dict:
        """Le menu ``name`` (celui du projet, sinon celui du moteur).

        Raises:
            KeyError: ce menu n'existe pas.
        """
        if name in self.menus:
            return self.menus[name]
        default = menus.default_menu(name)
        if default is None:
            raise KeyError(name)
        return default

    def open_menu(self, name: str) -> MenuScreen:
        """Ouvre le menu ``name`` par-dessus (``title`` : revient au menu titre).

        Raises:
            KeyError: ce menu n'existe pas.
        """
        if name == "title":
            self.show_title()
            return self.top
        self.menu(name)
        screen = SCREEN_CLASSES[name](self) if name in SCREEN_CLASSES else MenuScreen(self, name)
        self.push(screen)
        return screen

    def open_pause(self) -> MenuScreen | None:
        """Ouvre la pause si l'on est en train de jouer (aucun menu ouvert)
        — une manette débranchée, par exemple.

        Returns:
            L'écran de pause, ``None`` si un menu était déjà ouvert.
        """
        if len(self.stack) != 1 or not isinstance(self.stack[0], GameScreen):
            return None
        screen = PauseScreen(self)
        self.push(screen)
        return screen

    def open_shop(self, spec: dict | None = None) -> MenuScreen:
        """Ouvre la boutique décrite par ``spec`` (voir :class:`ShopScreen`)."""
        screen = ShopScreen(self, spec)
        self.push(screen)
        return screen

    def new_game(self) -> None:
        """Lance le jeu ; après une partie, repart de la première scène (au
        noir d'un fondu)."""
        if not self.played:
            self.played = True
            self.reset()
            return

        def start() -> None:
            level = getattr(self.engine, "level", None)
            if level is not None:
                level.goto(0, carry=False)
            self.engine.events.emit("game.new")
            self.reset()

        self._fade(start)

    def continue_game(self, slot: str | None = None) -> bool:
        """Reprend la sauvegarde (``slot`` : celle-là, sinon la partie).

        Returns:
            ``False`` si elle est absente ou illisible.
        """
        saves = getattr(self.engine, "saves", None)
        if saves is None or not (saves.load(slot) if slot else saves.load()):
            return False
        self._defeat = None
        self.played = True
        self._fade(self.reset)            # la reprise se fait une fois l'écran couvert
        return True

    def restart(self) -> bool:
        """Recommence la scène courante, telle qu'elle est enregistrée (le
        joueur y retrouve sa vie) ; la mémoire de la partie est gardée.

        Returns:
            ``False`` s'il n'y a pas de scène en cours.
        """
        path = getattr(self.engine, "scene_path", None)
        level = getattr(self.engine, "level", None)
        if path is None or level is None:
            return False
        self._defeat = None
        self.played = True

        def again() -> None:
            level.goto(str(path), carry=False)
            self.reset()
            self.engine.events.emit("game.restart")

        self._fade(again)
        return True

    def load_menus(self) -> dict[str, dict]:
        """Menus du moteur, remplacés ou complétés par ceux du projet (``menus/*.json``)."""
        found = {name: menus.default_menu(name) for name in menus.DEFAULT_MENUS}
        folder = Path(self.engine.project.root) / MENUS_FOLDER
        for path in sorted(folder.glob("*.json")) if folder.is_dir() else ():
            try:
                menu = menus.read(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                log.warning("Menu illisible (%s) : %s", path.name, e)
                continue
            for problem in menus.validate(menu, check_actions=actions_format.validate,
                                          check_condition=actions_format.validate_condition):
                log.warning("Menu %s : %s", path.name, problem)
            found[path.stem] = menu
        return found

    @property
    def names(self) -> list[str]:
        """Noms des écrans, du fond au dessus."""
        return [s.name for s in self.stack]

    # --- interne ----------------------------------------------------------

    def _on_dead(self, entity, _source=None) -> None:
        if roles.is_player(entity):
            self._defeat = DEFEAT_DELAY

    def _open_defeat(self) -> None:
        """Ouvre le menu de défaite si le joueur est toujours à terre, en jeu."""
        entities = getattr(self.engine, "entities", None)
        health = getattr(self.engine, "health", None)
        player = entities.player if entities is not None else None
        if player is None or health is None or not health.is_dead(player.entity) \
                or self.names != ["game"]:
            return
        try:
            self.menu(DEFEAT_MENU)
        except KeyError:
            return

        def show() -> None:
            if self.names == ["game"]:
                self.open_menu(DEFEAT_MENU)
                self.engine.events.emit("game.defeat")

        self._fade(show)

    def _fade(self, then) -> None:
        """Fait ``then`` au noir d'un fondu (tout de suite sans TransitionManager)."""
        transition = getattr(self.engine, "transition", None)
        if transition is None:
            then()
        else:
            transition.fade(then)

    def _apply_pause(self) -> None:
        top = self.top
        self.engine.paused = bool(top is not None and top.pauses_game)

    def _changed(self) -> None:
        self._apply_pause()
        log.debug("Écrans : %s", self.names)
        self.engine.events.emit("screen.changed", self.top)
