"""
orvyx/editor/ui/common/icons.py
═══════════════════════════════
Point d'entrée unique des icônes de l'éditeur.

Une icône se demande par un **nom sémantique** (``"file.save"``,
``"tool.pencil"``) et un **rôle de couleur** du ThemeManager. Le jeu
d'icônes réel (qtawesome) n'apparaît qu'ici : changer une icône partout, ou
de jeu d'icônes, se fait dans :data:`ICONS`.

    icons = ThemeManager.instance().icons
    icons.get("file.save")                 # couleur du rôle "text"
    icons.get("run", "success")
    icons.get("fa5s.anchor")               # nom qtawesome brut : toléré
    icons.pixmap("tool.pencil", 16)

Les icônes sont mises en cache par (nom, couleur, options).
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtGui import QIcon, QPixmap

#: Nom sémantique → nom qtawesome.
ICONS: dict[str, str] = {
    # Fichiers
    "file.new":       "fa5s.file",
    "file.open":      "fa5s.folder-open",
    "file.save":      "fa5s.save",
    "file.copy":      "fa5s.copy",
    # Édition
    "edit.undo":      "fa5s.undo",
    "edit.redo":      "fa5s.redo",
    "edit.delete":    "fa5s.trash",
    "edit.clear":     "fa5s.broom",
    "edit.cut":       "fa5s.cut",
    "edit.paste":     "fa5s.paste",
    "file.export":    "fa5s.file-export",
    "file.folder":    "fa5s.folder",
    "file.generic":   "fa5s.file",
    "file.image":     "fa5s.file-image",
    "file.code":      "fa5s.file-code",
    "file.scene":     "fa5s.film",
    "file.prefab":    "fa5s.cube",
    "file.map":       "fa5s.map",
    "file.audio":     "fa5s.file-audio",
    "file.project":   "fa5s.cube",
    "file.new_folder": "fa5s.folder-plus",
    "file.copy_path": "fa5s.clipboard",
    "file.collapse":  "mdi.collapse-all-outline",
    "edit.find":      "fa5s.search",
    "edit.format":    "fa5s.broom",
    "view.outline":   "fa5s.stream",
    "hierarchy.group": "fa5s.layer-group",
    "group.world":    "fa5s.globe",
    "group.buildings": "fa5s.home",
    "group.units":    "fa5s.chess-knight",
    "group.resources": "fa5s.tree",
    "group.characters": "fa5s.user",
    "group.objects":  "fa5s.gem",
    "group.other":    "fa5s.cube",
    "group.camp":     "fa5s.flag",
    "group.run":      "fa5s.clone",
    "view.terminal":  "fa5s.terminal",
    "game.play":      "fa5s.play",
    "game.stop":      "fa5s.stop",
    "game.build":     "fa5s.hammer",
    "game.check":     "fa5s.clipboard-check",
    "game.items":     "fa5s.box-open",
    "project.settings": "fa5s.sliders-h",
    "game.quests":    "fa5s.scroll",
    "check.error":    "fa5s.times-circle",
    "check.warning":  "fa5s.exclamation-triangle",
    "file.save_all":  "fa5s.save",
    # Plan du code (CodEd)
    "outline.class":     "mdi.alpha-c-box-outline",
    "outline.function":  "mdi.function",
    "outline.method":    "mdi.function-variant",
    "outline.async":     "fa5s.bolt",
    "outline.constant":  "fa5s.thumbtack",
    "outline.decorator": "fa5s.at",
    # Listes, calques
    "list.add":       "fa5s.plus",
    "list.remove":    "fa5s.minus",
    "item.visible":   "fa5s.eye",
    "item.hidden":    "fa5s.eye-slash",
    "item.locked":    "fa5s.lock",
    "item.unlocked":  "fa5s.lock-open",
    "item.rename":    "fa5s.i-cursor",
    "item.up":        "fa5s.arrow-up",
    "item.down":      "fa5s.arrow-down",
    # Couches de carte
    "layer.tile":     "fa5s.th",
    "layer.object":   "fa5s.shapes",
    "layer.image":    "fa5s.image",
    # Jeu
    "run":            "fa5s.play",
    "dialog.line":    "fa5s.comment",
    "dialog.choices": "fa5s.list-ul",
    "dialog.branch":  "fa5s.code-branch",
    "dialog.actions": "fa5s.bolt",
    "dialog.graph":   "fa5s.project-diagram",
    "audio.volume":   "fa5s.volume-up",
    "ui.health":      "fa5s.heart",
    "media.pause":    "fa5s.pause",
    "media.restart":  "fa5s.redo-alt",
    "media.burst":    "fa5s.bahai",
    "particles":      "fa5s.magic",
    "stop":           "fa5s.stop",
    # Outils de dessin / scène
    "tool.select":    "fa5s.mouse-pointer",
    "tool.move":      "fa5s.arrows-alt",
    "tool.pan":       "fa5s.hand-paper",
    "tool.pencil":    "fa5s.pencil-alt",
    "tool.eraser":    "fa5s.eraser",
    "tool.fill":      "fa5s.fill-drip",
    "tool.picker":    "fa5s.eye-dropper",
    "tool.rect":      "fa5s.vector-square",
    "tool.stamp":     "fa5s.stamp",
    "tool.terrain":   "fa5s.magic",
    "tool.relief":    "fa5s.mountain",
    "tool.line":      "mdi.vector-line",
    "tool.rectangle": "mdi.square-outline",
    "tool.circle":    "mdi.circle-outline",
    "tool.point":     "mdi.map-marker-outline",
    "tool.polygon":   "mdi.vector-polygon",
    "tool.tile":      "mdi.image-plus",
    "layer.level":    "mdi.stairs-up",
    "tool.selection": "mdi.selection",
    "tool.dither":    "fa5s.chess-board",
    "sym.horizontal": "fa5s.arrows-alt-h",
    "sym.vertical":   "fa5s.arrows-alt-v",
    # Vue
    "view.grid":      "fa5s.th",
    "view.snap":      "fa5s.magnet",
    # Langues (LangEd)
    "lang.add":       "mdi.translate",
    "lang.missing":   "mdi.alert-circle-outline",
    "view.camera":    "fa5s.video",
    "view.eye":       "fa5s.eye",
    "entity.audio":   "fa5s.music",
    "entity.light":   "fa5s.lightbulb",
    "entity.ambience": "fa5s.adjust",
    "view.labels":    "fa5s.tag",
    "entity.brain":   "fa5s.brain",
    "entity.generic": "fa5s.dot-circle",
    "entity.race_gate": "fa5s.flag-checkered",
    "entity.race_driver": "fa5s.car",
    "view.collider":  "fa5s.vector-square",
    "tool.zoom":      "fa5s.search",
    "entity.add":     "fa5s.plus-circle",
    "entity.child":   "fa5s.level-down-alt",
    "zoom.in":        "fa5s.search-plus",
    "zoom.out":       "fa5s.search-minus",
    "zoom.fit":       "fa5s.compress-arrows-alt",
    "zoom.actual":    "mdi.numeric-1-box-outline",
    "view.onion":     "fa5s.clone",
    "view.tilegrid":  "fa5s.border-all",
    "view.preview":   "fa5s.play-circle",
    "search":         "fa5s.search",
    # Navigation
    "nav.close":      "fa5s.times",
    "nav.expand":     "fa5s.chevron-down",
    "nav.collapse":   "fa5s.chevron-right",
    "nav.prev":       "fa5s.chevron-left",
    "nav.next":       "fa5s.chevron-right",
    # Projets (lanceur)
    "project":            "fa5s.gamepad",
    "project.new":        "fa5s.folder-plus",
    "project.missing":    "fa5s.exclamation-triangle",
    "project.examples":   "fa5s.star",
    "template.empty":     "fa5s.file",
    "template.platformer": "fa5s.running",
    "template.top_down":  "fa5s.map",
    "template.shmup":     "fa5s.space-shuttle",
    "template.tower_defense": "fa5s.chess-rook",
    "template.racing": "fa5s.flag-checkered",
    "template.strategy": "fa5s.chess-rook",
    "template.rpg":       "fa5s.dragon",
    # Divers
    "github":         "fa5b.github",
}


def resolve_icon_name(name: str) -> str:
    """Nom sémantique → nom qtawesome. Un nom qtawesome (``"fa5s.x"``) passe tel quel.

    ``KeyError`` pour un nom sémantique inconnu (faute de frappe).
    """
    if name in ICONS:
        return ICONS[name]
    if "." in name and name.split(".", 1)[0] in _QTA_PREFIXES:
        return name
    raise KeyError(f"icône inconnue : {name!r} (voir ICONS)")


_QTA_PREFIXES = {"fa5s", "fa5r", "fa5b", "fa6s", "fa6r", "fa6b", "mdi", "mdi6",
                 "ph", "ri", "msc", "ei"}


class IconProvider:
    """Fabrique d'icônes colorées par rôle.

    Args:
        css_color: fonction rôle → couleur CSS (fournie par le ThemeManager,
            pour le thème courant).
    """

    def __init__(self, css_color: Callable[[str], str]):
        self._css_color = css_color
        self._cache: dict[tuple, QIcon] = {}

    def get(self, name: str, role: str = "text", **options) -> QIcon:
        """Icône ``name`` (sémantique ou qtawesome) dans la couleur du rôle ``role``.

        ``options`` est transmis à ``qta.icon`` (``scale_factor``, ``rotated``…).
        """
        qta_name = resolve_icon_name(name)
        color = self._css_color(role)
        # Action désactivée : icône estompée (sinon identique à l'icône active)
        options.setdefault("color_disabled", self._css_color("text.dim"))
        key = (qta_name, color, tuple(sorted(options.items())))
        icon = self._cache.get(key)
        if icon is None:
            import qtawesome as qta
            icon = self._cache[key] = qta.icon(qta_name, color=color, **options)
        return icon

    def pixmap(self, name: str, size: int, role: str = "text", **options) -> QPixmap:
        """Même chose en ``QPixmap`` carré de ``size`` px (labels, peinture)."""
        return self.get(name, role, **options).pixmap(size, size)

    def clear_cache(self) -> None:
        """Oublie les icônes déjà fabriquées (après un changement de thème)."""
        self._cache.clear()
