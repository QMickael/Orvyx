"""
orvyx/editor/ui/tabs/scene_editor/scene_editor_tab.py

Onglet ScenEd — éditeur de scène visuel d'Orvyx.

Architecture (fenêtre interne, pour les panneaux ancrables) :
  ┌──────────────────────────────────────────────────────────────┐
  │ Menu bar : Scène, Édition, Vue                               │
  │ OrvyxToolBar : scène │ outils │ entités │ annuler │ … │ zoom │
  ├──────────────┬────────────────────────────┬──────────────────┤
  │  Hiérarchie  │   SceneCanvasWidget        │   Inspecteur     │
  │   (dock)     │   (vue de la scène)        │   (dock)         │
  │  Projet      │                            │                  │
  │   (dock)     │                            │                  │
  ├──────────────┴────────────────────────────┴──────────────────┤
  │ OrvyxStatusBar : position, zoom, outil, scène                │
  └──────────────────────────────────────────────────────────────┘

Apparence : composants communs et rôles du ThemeManager (aucune couleur en
dur) ; textes traduits dans le contexte « SceneEd ».
"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtWidgets import QMainWindow, QMenuBar, QMessageBox, QVBoxLayout

from orvyx.core import prefab as prefab_format
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.editor.backend.session import decode_bytes, encode_bytes
from orvyx.editor.ui.common.confirm import confirm_delete
from orvyx.editor.ui.common.undo_keys import UndoKeys
from orvyx.editor.backend.settings import WHEEL_ZOOM
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.statusbar import OrvyxStatusBar
from orvyx.editor.ui.common.toolbar import OrvyxToolBar
from orvyx.editor.ui.tabs.base import BaseEditorTab
from orvyx.editor.ui.tabs.scene_editor.brain_panel import BrainPanel
from orvyx.editor.ui.tabs.scene_editor.console_panel import ConsolePanel
from orvyx.editor.ui.tabs.scene_editor.hierarchy_panel import HierarchyPanel
from orvyx.editor.ui.tabs.scene_editor.inspector_panel import InspectorPanel
from orvyx.editor.ui.tabs.scene_editor.project_panel import ProjectPanel
from orvyx.editor.ui.tabs.scene_editor.scene_canvas import SceneCanvasWidget

log = logging.getLogger(__name__)

#: Outil → (texte source, icône, raccourci)
TOOLS = {
    "select": (QT_TRANSLATE_NOOP("SceneEd", "Select"), "tool.select", "Q"),
    "move":   (QT_TRANSLATE_NOOP("SceneEd", "Move"),   "tool.move",   "W"),
    "pan":    (QT_TRANSLATE_NOOP("SceneEd", "Pan"),    "tool.pan",    "H"),
    "zoom":   (QT_TRANSLATE_NOOP("SceneEd", "Zoom"),   "tool.zoom",   "Z"),
}

#: Options d'affichage : action → (méthode du canevas, réglage de l'éditeur).
#: Le réglage est la seule source : la barre d'outils et les Préférences le
#: changent, ScenEd le suit.
VIEW_OPTIONS = {
    "view.grid":      ("set_grid",            "scened.show_grid"),
    "view.snap":      ("set_snap",            "scened.snap"),
    "view.colliders": ("set_show_colliders",  "scened.show_colliders"),
    "view.cameras":   ("set_show_cameras",    "scened.show_cameras"),
    "view.labels":    ("set_show_all_labels", "scened.show_all_names"),
}
#: Réglage → action de la barre d'outils.
VIEW_SETTINGS = {key: action for action, (_setter, key) in VIEW_OPTIONS.items()}


#: Durée du message « Annulé : … » dans la barre d'état (ms).
UNDO_MESSAGE_MS = 3000


class SceneStatusBar(OrvyxStatusBar):
    """Barre d'état commune, avec les champs de ScenEd."""

    def __init__(self, parent=None):
        super().__init__("SceneEd", parent)
        self.add_field("coords", "—", min_width=90,
                       tooltip=QT_TRANSLATE_NOOP("SceneEd", "Position under the cursor"))
        self.add_field("zoom", "", min_width=50, tooltip=QT_TRANSLATE_NOOP("SceneEd", "Zoom"))
        self.add_field("tool", "")
        self.add_field("scene", "", tooltip=QT_TRANSLATE_NOOP("SceneEd", "Scene"))


# ══════════════════════════════════════════════════════════════════════════════
#  SceneEditorTab
# ══════════════════════════════════════════════════════════════════════════════

class SceneEditorTab(BaseEditorTab):
    """
    Onglet principal de ScenEd.

    Reçoit ``app`` (OrvyxApp) comme les autres onglets ; barre d'outils,
    barre d'état et panneaux suivent seuls le thème et la langue.
    """

    session_key = "scened"
    tr_context = "SceneEd"

    # Signal émis quand la sélection change (uid ou None)
    entity_selected = Signal(object)

    def __init__(self, app) -> None:
        super().__init__(app)

        self._doc: SceneDocument | None = None
        self._scene_path: str | None = None    # fichier de la scène, une fois chargée ou enregistrée
        self._selected_uid: str | None = None
        self._selected_uids: list[str] = []
        self._current_tool: str = "select"
        self._debug_ai = False                 # option « Afficher l'état des IA en jeu »

        # Écoute l'ouverture ou la fermeture d'un projet
        app.project_manager.project_opened.connect(self._on_project_opened)
        app.project_manager.project_closed.connect(self._on_project_closed)

        self._setup_ui()
        # Ctrl+Z / Ctrl+Y défont la scène, même depuis un champ de l'inspecteur
        self._undo_keys = UndoKeys(self, self._on_undo, self._on_redo)
        self._set_tool("select")
        settings = app.settings
        for action_id, (_setter, key) in VIEW_OPTIONS.items():
            self._show_view_option(action_id, settings.get(key))
        for key in ("scened.grid_size", "scened.grid_color", "scened.background", "editor.wheel_zoom"):
            self._on_setting_changed(key, settings.get(key))
        settings.changed.connect(self._on_setting_changed)
        self._refresh_toolbar_state()
        self._update_scene_label()
        self.apply_theme()

    # ──────────────────────────────────────────────────────────────────────────
    #  Construction UI
    # ──────────────────────────────────────────────────────────────────────────

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.menu_bar = QMenuBar()
        self.menu_bar.setNativeMenuBar(False)
        root.addWidget(self.menu_bar)

        self._window = QMainWindow()
        self._window.setWindowFlags(Qt.WindowType.Widget)
        self._window.setDockOptions(QMainWindow.DockOption.AnimatedDocks |
                                    QMainWindow.DockOption.AllowTabbedDocks)
        root.addWidget(self._window, 1)

        self._canvas = SceneCanvasWidget()
        self._canvas.setMinimumSize(300, 200)
        self._window.setCentralWidget(self._canvas)

        self._toolbar = self._build_toolbar()
        self._window.addToolBar(Qt.ToolBarArea.TopToolBarArea, self._toolbar)

        self._hierarchy = HierarchyPanel(self._window)
        self._hierarchy.setMinimumWidth(170)
        self._window.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self._hierarchy)

        self._project = ProjectPanel(self._window)
        self._window.splitDockWidget(self._hierarchy, self._project, Qt.Orientation.Vertical)
        self._window.resizeDocks([self._hierarchy, self._project], [300, 260], Qt.Orientation.Vertical)

        self._inspector = InspectorPanel(self._window)
        self._inspector.view_size_provider = self.game_view_size
        self._inspector.catalog_provider = self.catalog
        self._inspector.scene_image_provider = lambda: self._canvas.grab().toImage()
        self._inspector.setMinimumWidth(230)
        self._window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self._inspector)
        self._window.resizeDocks([self._hierarchy, self._inspector], [220, 280],
                                 Qt.Orientation.Horizontal)

        self._brain = BrainPanel(self._window)      # états de l'IA, sous la vue
        self._brain.catalog_provider = self.catalog
        self._canvas.ai_state_provider = lambda: self._brain.graph.current
        self._brain.graph.state_selected.connect(lambda _n: self._canvas.update())
        self._window.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self._brain)
        self._window.resizeDocks([self._brain], [280], Qt.Orientation.Vertical)

        self.console = ConsolePanel(self._window)  # journal du jeu, en onglet avec les états
        self.console.open_location.connect(self._open_location)
        self._window.tabifyDockWidget(self._brain, self.console)
        self._brain.raise_()

        self._status = SceneStatusBar()
        self._window.setStatusBar(self._status)
        self._canvas.zoom_changed.connect(self._on_zoom_changed)
        self._on_zoom_changed(self._canvas.zoom)

        self._connect_panel_signals()
        self._build_menu()
        pm = self.app.project_manager
        self._set_asset_root(pm.root if pm.is_open else None)

    def _build_toolbar(self) -> OrvyxToolBar:
        """Barre d'outils commune ; ses actions servent aussi aux menus."""
        tb = OrvyxToolBar("SceneEd", self._window)
        tb.setObjectName("scene.toolbar")
        cmd = self.app.commands                  # ouvrir, enregistrer, annuler : commandes

        tb.add_action("file.new", QT_TRANSLATE_NOOP("SceneEd", "New scene"), "file.new",
                      self._on_new_scene, shortcut="Ctrl+N")
        tb.add_action("file.open", QT_TRANSLATE_NOOP("SceneEd", "Open scene…"), "file.open",
                      cmd.slot("file.open", self), shortcut="Ctrl+O")
        tb.add_action("file.save", QT_TRANSLATE_NOOP("SceneEd", "Save scene"), "file.save",
                      cmd.slot("file.save", self), shortcut="Ctrl+S")
        tb.add_separator()

        tools = tb.add_group([(f"tool.{tid}", text, icon, sc)
                              for tid, (text, icon, sc) in TOOLS.items()])
        tools.triggered.connect(lambda a: self._set_tool(a.data().removeprefix("tool.")))
        tb.add_separator()

        tb.add_action("entity.add", QT_TRANSLATE_NOOP("SceneEd", "Add entity"), "entity.add",
                      self._on_add_entity, shortcut="Ctrl+A")
        tb.add_action("entity.duplicate", QT_TRANSLATE_NOOP("SceneEd", "Duplicate entity"),
                      "file.copy", self._on_duplicate_entity, shortcut="Ctrl+D")
        tb.add_action("entity.delete", QT_TRANSLATE_NOOP("SceneEd", "Delete entity"),
                      "edit.delete", self._on_delete_entity, shortcut="Delete")
        tb.add_separator()
        tb.add_action("edit.undo", QT_TRANSLATE_NOOP("SceneEd", "Undo"), "edit.undo",
                      cmd.slot("edit.undo", self), shortcut="Ctrl+Z")
        tb.add_action("edit.redo", QT_TRANSLATE_NOOP("SceneEd", "Redo"), "edit.redo",
                      cmd.slot("edit.redo", self), shortcut="Ctrl+Y")

        tb.add_stretch()
        tb.add_action("view.grid", QT_TRANSLATE_NOOP("SceneEd", "Show / hide grid"), "view.grid",
                      lambda on: self._set_view_option("view.grid", on), shortcut="G",
                      checkable=True)
        tb.add_action("view.snap", QT_TRANSLATE_NOOP("SceneEd", "Snap to grid"), "view.snap",
                      lambda on: self._set_view_option("view.snap", on), checkable=True)
        tb.add_action("view.colliders", QT_TRANSLATE_NOOP("SceneEd", "Show colliders"),
                      "view.collider", lambda on: self._set_view_option("view.colliders", on),
                      checkable=True)
        tb.add_action("view.cameras", QT_TRANSLATE_NOOP("SceneEd", "Show cameras"), "view.camera",
                      lambda on: self._set_view_option("view.cameras", on), checkable=True)
        tb.add_action("view.labels", QT_TRANSLATE_NOOP("SceneEd", "Show all names"), "view.labels",
                      lambda on: self._set_view_option("view.labels", on), checkable=True,
                      tooltip=QT_TRANSLATE_NOOP(
                          "SceneEd", "Show the name of every entity (otherwise: hovered and selected only)"))
        tb.add_separator()
        tb.add_action("zoom.actual", QT_TRANSLATE_NOOP("SceneEd", "Actual size"), "zoom.actual",
                      lambda: self._canvas.zoom_reset(), shortcut="Ctrl+1")
        tb.add_action("zoom.fit", QT_TRANSLATE_NOOP("SceneEd", "Fit scene in view"), "zoom.fit",
                      lambda: self._canvas.zoom_fit(), shortcut="Ctrl+0")

        # Raccourcis valables dans tout l'onglet, pas seulement dans la barre
        for action_id in tb.action_ids():
            self.addAction(tb.action(action_id))
        return tb

    def _build_menu(self) -> None:
        self.reset_menu_actions()       # actions de menu : recréées à chaque traduction
        tb, mb = self._toolbar, self.menu_bar

        fm = mb.addMenu(translate("SceneEd", "Scene"))
        for action_id in ("file.new", "file.open", "file.save"):
            fm.addAction(tb.action(action_id))
        fm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("SceneEd", "Save as…"),
                                          self.app.commands.slot("file.save_as", self),
                                          "Ctrl+Shift+S"))
        fm.addSeparator()
        fm.addAction(self.app.commands.action("game.play_scene"))   # Maj+F5 (fenêtre)

        em = mb.addMenu(translate("SceneEd", "Edit"))
        em.addAction(tb.action("edit.undo"))
        em.addAction(tb.action("edit.redo"))
        em.addSeparator()
        em.addAction(tb.action("entity.add"))
        self._act_add_child = self.add_menu_action(QT_TRANSLATE_NOOP("SceneEd", "Add child entity"),
                                                self._on_add_child_to_selection)
        em.addAction(self._act_add_child)
        em.addAction(tb.action("entity.duplicate"))
        em.addAction(tb.action("entity.delete"))

        vm = mb.addMenu(translate("SceneEd", "View"))
        vm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("SceneEd", "Zoom in"),
                                       lambda: self._canvas.zoom_in(), "Ctrl+="))
        vm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("SceneEd", "Zoom out"),
                                       lambda: self._canvas.zoom_out(), "Ctrl+-"))
        vm.addAction(tb.action("zoom.actual"))
        vm.addAction(tb.action("zoom.fit"))
        vm.addSeparator()
        for action_id in VIEW_OPTIONS:
            vm.addAction(tb.action(action_id))
        vm.addSeparator()
        for dock in (self._hierarchy, self._project, self._inspector, self._brain, self.console):
            vm.addAction(dock.toggleViewAction())   # rouvrir un panneau fermé ou détaché
        vm.addSeparator()
        self._act_debug_ai = self.add_menu_action(
            QT_TRANSLATE_NOOP("SceneEd", "Show AI states in game"), self._set_debug_ai,
            checkable=True)
        self._act_debug_ai.setChecked(self._debug_ai)
        vm.addAction(self._act_debug_ai)
        self._refresh_toolbar_state()

    def _connect_panel_signals(self) -> None:
        h, c, i = self._hierarchy, self._canvas, self._inspector
        # Hiérarchie → onglet
        h.selection_changed.connect(self.on_selection_changed)
        h.entity_renamed.connect(self._on_hierarchy_entity_changed)
        h.entity_visibility_toggled.connect(self._on_hierarchy_entity_changed)
        h.entity_lock_toggled.connect(self._on_hierarchy_entity_changed)
        h.add_entity_requested.connect(self._on_add_entity)
        h.add_child_requested.connect(self._on_add_child)
        h.remove_entity_requested.connect(self._on_delete_entity_uid)
        h.duplicate_entity_requested.connect(self._on_duplicate_entity_uid)
        h.save_prefab_requested.connect(self._on_save_prefab)
        h.reparent_requested.connect(self._on_reparent_requested)

        # Projet → onglet
        self._project.scene_open_requested.connect(self._on_open_scene_path)
        self._project.asset_activated.connect(
            lambda path: self._doc and self._add_sprite_entity(path, self._doc.width / 2,
                                                               self._doc.height / 2))

        # Canevas → onglet
        c.selection_changed.connect(self.on_selection_changed)
        c.asset_dropped.connect(self._add_sprite_entity)
        c.entity_moved.connect(self._on_entity_moved)
        c.coords_changed.connect(self._on_canvas_coords_changed)

        # Inspecteur → onglet
        i.prop_changed.connect(self._on_inspector_changed)
        i.component_added.connect(self._on_inspector_changed)
        i.component_removed.connect(self._on_inspector_changed)
        i.entity_visible_changed.connect(self._on_inspector_entity_changed)
        i.entity_locked_changed.connect(self._on_inspector_entity_changed)
        i.entity_name_changed.connect(self._on_inspector_entity_changed)

        # États de l'IA → onglet
        self._brain.changed.connect(self._on_brain_changed)

    # ──────────────────────────────────────────────────────────────────────────
    #  Thème / langue
    # ──────────────────────────────────────────────────────────────────────────

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Barre d'outils, barre d'état et panneaux suivent le ThemeManager
        d'eux-mêmes ; restent le canevas et la barre de menus."""
        t = self.app.theme
        self._canvas.apply_theme()
        self.menu_bar.setStyleSheet(f"""
            QMenuBar {{ background: {t.get_css("surface")}; color: {t.get_css("text")}; }}
            QMenuBar::item:selected {{ background: {t.get_css("surface.hover")}; }}
        """)
        self._window.setStyleSheet(f"""
            QMainWindow::separator {{ background: {t.get_css("border")}; width: 1px; height: 1px; }}
            QMainWindow::separator:hover {{ background: {t.get_css("accent")}; }}
        """)

    def retranslate(self, lang: str) -> None:
        # Barre d'outils, barre d'état et panneaux se retraduisent seuls
        """Reconstruit les menus et les libellés dans la nouvelle langue."""
        self.menu_bar.clear()
        self._build_menu()
        self._update_scene_label()
        self._status.set_field("tool", translate("SceneEd", TOOLS[self._current_tool][0]))
        # « Annuler : … », une fois la barre d'outils retraduite
        QTimer.singleShot(0, self, self._refresh_toolbar_state)     # annulé si l'onglet disparaît

    # ──────────────────────────────────────────────────────────────────────────
    #  Outils et affichage
    # ──────────────────────────────────────────────────────────────────────────

    def _set_tool(self, tool_id: str) -> None:
        self._current_tool = tool_id
        self._canvas.set_tool(tool_id)
        self._toolbar.action(f"tool.{tool_id}").setChecked(True)
        self._status.set_field("tool", translate("SceneEd", TOOLS[tool_id][0]))

    def _set_view_option(self, action_id: str, on: bool) -> None:
        """Bouton de la barre d'outils : change le réglage (ScenEd le suit)."""
        self.app.settings.set(VIEW_OPTIONS[action_id][1], bool(on))
        self._show_view_option(action_id, on)

    def _show_view_option(self, action_id: str, on: bool) -> None:
        setter, _key = VIEW_OPTIONS[action_id]
        action = self._toolbar.action(action_id)
        action.blockSignals(True)
        action.setChecked(on)
        action.blockSignals(False)
        if setter == "set_grid":
            self._canvas.set_grid(on, self.app.settings.get("scened.grid_size"))
        else:
            getattr(self._canvas, setter)(on)

    def _on_setting_changed(self, key: str, value) -> None:
        if key in VIEW_SETTINGS:
            self._show_view_option(VIEW_SETTINGS[key], value)
        elif key == "scened.grid_size":
            self._canvas.set_grid_size(value)
        elif key == "scened.grid_color":
            self._canvas.set_grid_color(value)
        elif key == "scened.background":
            self._canvas.set_background(value)
        elif key == "editor.wheel_zoom":
            self._canvas.wheel_factor = WHEEL_ZOOM.get(value, WHEEL_ZOOM["normal"])

    def view_options(self) -> dict[str, bool]:
        """Options d'affichage : identifiant d'action → coché (grille, aimant…)."""
        return {a: self._toolbar.action(a).isChecked() for a in VIEW_OPTIONS}

    def _on_zoom_changed(self, zoom: float) -> None:
        self._status.set_field("zoom", f"{round(zoom * 100)} %")

    # ──────────────────────────────────────────────────────────────────────────
    #  Retours des panneaux
    # ──────────────────────────────────────────────────────────────────────────

    def _on_hierarchy_entity_changed(self, uid: str, *_) -> None:
        """Nom, visibilité ou verrou modifié dans la hiérarchie."""
        self._canvas.update()
        if uid in self._selected_uids and len(self._selected_uids) == 1 and self._doc:
            self._inspector.set_entity(self._doc.find_entity(uid))
        self._refresh_toolbar_state()

    def _on_inspector_entity_changed(self, uid: str, *_) -> None:
        """Nom, visibilité ou verrou modifié dans l'inspecteur."""
        self._hierarchy.refresh()
        self._canvas.update()
        self._refresh_toolbar_state()

    def _on_inspector_changed(self, *_) -> None:
        self._canvas.update()
        self._brain.set_entity(self._brain_entity())    # Brain ajouté, retiré, réglé
        self._refresh_toolbar_state()

    def _on_brain_changed(self, _uid: str) -> None:
        self._canvas.update()
        self._refresh_toolbar_state()

    def catalog(self):
        """Noms du projet pour les listes de choix, avec les entités et les
        cartes de la scène ouverte (même pas encore enregistrée)."""
        return self.app.project_manager.catalog().for_scene(self._doc)

    def _follow_game(self) -> None:
        """Écoute l'état du jeu lancé par la fenêtre (une seule fois)."""
        controller = getattr(self.window(), "play_controller", None)
        if controller is None or getattr(self, "_following", None) is controller:
            return
        self._following = controller
        controller.status_changed.connect(self.on_game_status)
        self.console.set_controller(controller)

    def _tabify_console(self) -> None:
        """Remet la console en onglet avec les états de l'IA (une disposition
        enregistrée avant qu'elle existe la laisse à côté)."""
        self._window.tabifyDockWidget(self._brain, self.console)
        self._brain.raise_()

    def _open_location(self, path, line: int) -> None:
        """Double-clic dans la console : le fichier cité, à la bonne ligne."""
        from orvyx.editor.commands.project import reveal_location
        window = self.window()
        if hasattr(window, "code_editor_tab"):
            reveal_location(window, Path(path), int(line))

    def on_game_status(self, status: dict) -> None:
        """État du jeu lancé (voir :class:`~orvyx.editor.backend.play_controller.PlayController`) :
        si le jeu tourne sur la scène ouverte, le panneau des états surligne
        l'état courant de chaque IA."""
        self._game_status = dict(status)
        states = {}
        scene = status.get("scene") if status else None
        if scene and self._scene_path and self.app.project_manager.is_open:
            try:
                mine = Path(self._scene_path).resolve().relative_to(
                    self.app.project_manager.root.resolve()).as_posix()
            except ValueError:
                mine = None
            if mine == scene:
                states = {uid: str(info.get("state") or "")
                          for uid, info in (status.get("ai") or {}).items()
                          if isinstance(info, dict)}
        self._brain.set_live_states(states)

    def _brain_entity(self) -> EntityData | None:
        if len(self._selected_uids) == 1 and self._doc:
            return self._doc.find_entity(self._selected_uids[0])
        return None

    def _set_debug_ai(self, on: bool) -> None:
        """Option de débogage : le jeu lancé écrit l'état de chaque IA au-dessus d'elle."""
        self._debug_ai = bool(on)
        controller = getattr(self.window(), "play_controller", None)
        if controller is not None:
            controller.set_debug("ai", self._debug_ai)

    def _on_reparent_requested(self, uid: str, parent_uid, index: int) -> None:
        entity = self._doc.find_entity(uid) if self._doc is not None else None
        label = translate("SceneEd", "Move {name} in the hierarchy").format(
            name=entity.name if entity else "")
        if self._doc is not None and self._doc.reparent_entity(uid, parent_uid, index, label=label):
            self._refresh_panels()
        else:
            self._hierarchy.refresh()           # déplacement refusé : l'arbre revient
        self._refresh_toolbar_state()

    def _on_entity_moved(self, uid: str, x: float, y: float) -> None:
        self._refresh_toolbar_state()
        if uid == self._selected_uid and self._doc:
            entity = self._doc.find_entity(uid)
            if entity:
                self._inspector.refresh(entity)

    def _on_canvas_coords_changed(self, x: float, y: float) -> None:
        if x == -1.0 and y == -1.0:
            self.clear_status_coords()
        else:
            self.set_status_coords(x, y)

    # ──────────────────────────────────────────────────────────────────────────
    #  Projet
    # ──────────────────────────────────────────────────────────────────────────

    def _on_project_opened(self, root_path: str) -> None:
        """Charge la première scène du projet, ou en crée une persistée si aucune n'existe."""
        pm = self.app.project_manager
        data = pm.data
        scenes = data.get("scenes", [])
        self._set_asset_root(pm.root)
        self._follow_game()

        self._refresh_toolbar_state()   # « Nouvelle scène » actif maintenant qu'un projet est ouvert

        if not scenes:
            self._new_scene(
                name="main",
                width=data.get("engine", {}).get("width", 1280),
                height=data.get("engine", {}).get("height", 720),
            )
            self._persist_new_scene_to_project()
            return

        scene_path = Path(pm.root) / scenes[0]
        if scene_path.exists():
            self._load_scene(str(scene_path))
        else:
            self._new_scene()
            self._persist_new_scene_to_project()

    def _on_project_closed(self) -> None:
        """Vide la scène courante quand le projet est fermé."""
        self._set_asset_root(None)
        self._doc = None
        self._scene_path = None
        self._selected_uid = None
        self._selected_uids = []
        self._update_scene_label()
        self._refresh_panels()
        self._refresh_toolbar_state()

    def _set_asset_root(self, root) -> None:
        """Les chemins des sprites de la scène sont relatifs à la racine du projet."""
        self._canvas.set_asset_root(root)
        self._inspector.set_asset_root(str(root) if root else None)
        self._project.set_root(root)
        self.console.root = Path(root) if root else None


    # ── Commandes standard (BaseEditorTab ; voir orvyx.editor.commands) ──

    def open_document(self) -> None:
        """Ouvre une scène du projet (dialogue)."""
        self._on_open_scene()

    def show_console(self) -> None:
        """Montre ScenEd et sa console (réglage « Montrer la console au lancement »)."""
        window = self.window()
        tab_bar = getattr(window, "tab_bar", None)
        stack = getattr(window, "stack", None)
        if tab_bar is not None and stack is not None:
            tab_bar.setCurrentIndex(stack.indexOf(self))
        self.console.show()
        self.console.raise_()

    def document_has_file(self) -> bool:
        """La scène a un fichier, ou un projet où l'enregistrer (``scenes/``)."""
        return bool(self._scene_path) or self.app.project_manager.is_open

    def save_document(self) -> None:
        """Enregistre la scène dans son fichier (nouvelle scène : dossier ``scenes`` du projet)."""
        self._on_save_scene()

    def save_document_as(self) -> None:
        """Enregistre la scène sous un autre fichier ; son nom devient celui du fichier."""
        if self._doc is None:
            return
        pm = self.app.project_manager
        default = self._scene_path or (str(pm.root / "scenes" / f"{self._doc.name}.scene")
                                       if pm.is_open else f"{self._doc.name}.scene")
        path = self.app.file_manager.save_file(
            self, translate("SceneEd", "Save scene as"),
            translate("SceneEd", "Scenes (*.scene *.json)"), kind="scene", name=default)
        if not path:
            return
        if not path.endswith((".scene", ".json")):
            path += ".scene"
        self._doc.name = Path(path).stem
        self._save_scene(path)
        if pm.is_open and Path(path).resolve().is_relative_to(Path(pm.root).resolve()):
            rel = Path(path).resolve().relative_to(Path(pm.root).resolve()).as_posix()
            if rel not in pm.data.get("scenes", []):
                pm.data.setdefault("scenes", []).append(rel)
                pm.save()
        self._update_scene_label()

    @property
    def scene_path(self) -> Path | None:
        """Fichier de la scène affichée (``None`` : jamais enregistrée)."""
        return Path(self._scene_path) if self._scene_path else None

    def has_unsaved_changes(self) -> bool:
        """La scène a-t-elle des modifications non enregistrées ?"""
        return self._doc is not None and self._doc.modified

    def shutdown(self) -> None:
        """Ferme l'aperçu des particules."""
        self._inspector.close_preview()
        super().shutdown()

    def undo_edit(self) -> None:
        """Annule la dernière modification de la scène."""
        self._on_undo()

    def redo_edit(self) -> None:
        """Rétablit la dernière modification annulée."""
        self._on_redo()

    def reveal(self, path, ref: tuple = ()) -> bool:
        """Ouvre la scène ``path`` ; ``ref`` ``("entity", uid[, état])`` y
        sélectionne l'entité (et l'état de son Brain)."""
        path = Path(path)
        current = Path(self._scene_path).resolve() if self._scene_path else None
        if current != path.resolve():
            if not self.maybe_save():
                return False
            self._load_scene(str(path))
            if self._scene_path != str(path):
                return False
        if len(ref) >= 2 and ref[0] == "entity" and self._doc is not None \
                and self._doc.find_entity(ref[1]) is not None:
            self.on_selection_changed([ref[1]])
            if len(ref) > 2:
                self._brain.graph.select(ref[2])
        return True

    # ── Modifications non enregistrées ────────────────────────────────────

    def maybe_save(self) -> bool:
        """Scène modifiée : propose de l'enregistrer. ``False`` = l'utilisateur
        annule (ou l'enregistrement n'a pas abouti)."""
        if self._doc is None or not self._doc.modified:
            return True
        choice = self.ask_save_changes(self._doc.name)
        if choice == "cancel":
            return False
        if choice == "save":
            self._on_save_scene()
            return not self._doc.modified
        return True

    def can_close(self) -> bool:
        """Voir :meth:`maybe_save`."""
        return self.maybe_save()

    def can_leave_project(self) -> bool:
        """Voir :meth:`maybe_save`."""
        return self.maybe_save()

    # ── Session ───────────────────────────────────────────────────────────

    def session_state(self) -> dict:
        """Scène ouverte et disposition des panneaux (les options d'affichage
        sont des réglages de l'éditeur, voir :data:`VIEW_OPTIONS`)."""
        return {**super().session_state(), "scene": self._scene_path or "",
                "docks": encode_bytes(self._window.saveState())}

    def restore_session_state(self, state: dict) -> None:
        """Rouvre la scène de la session précédente si elle appartient au
        projet ouvert, pas à un projet rangé dans un de ses sous-dossiers
        (sinon : la première scène du projet, déjà chargée)."""
        super().restore_session_state(state)
        docks = decode_bytes(state.get("docks"))
        if not docks.isEmpty():
            self._window.restoreState(docks)
            if self.console.objectName().encode() not in bytes(docks):
                QTimer.singleShot(0, self, self._tabify_console)   # disposition d'avant la console
        pm, scene = self.app.project_manager, state.get("scene")
        if not (pm.is_open and isinstance(scene, str) and scene):
            return
        path = Path(scene)
        if path.is_file() and self.in_project(path) \
                and str(path) != self._scene_path:
            self._load_scene(str(path))

    def _persist_new_scene_to_project(self) -> None:
        """Écrit la scène nouvellement créée sur disque et l'enregistre dans le .orvyx."""
        pm = self.app.project_manager
        if not pm.is_open or self._doc is None:
            return
        scenes_dir = pm.root / "scenes"
        scenes_dir.mkdir(parents=True, exist_ok=True)
        scene_rel_path = f"scenes/{self._doc.name}.scene"
        self._save_scene(str(pm.root / scene_rel_path))
        if scene_rel_path not in pm.data.get("scenes", []):
            pm.data.setdefault("scenes", []).append(scene_rel_path)
            pm.save()

    # ──────────────────────────────────────────────────────────────────────────
    #  Gestion scène
    # ──────────────────────────────────────────────────────────────────────────

    def _new_scene(self, name: str = "main",
                   width: int = 1280, height: int = 720,
                   template: str = "Empty") -> None:
        self._doc = SceneDocument.from_template(
            template=template, name=name, width=width, height=height
        )
        self._scene_path = None
        self._selected_uid = None
        self._selected_uids = []
        self._update_scene_label()
        self._refresh_panels()
        self._refresh_toolbar_state()

    def _load_scene(self, path: str) -> None:
        try:
            doc = SceneDocument.load(path)
        except Exception as e:
            QMessageBox.warning(
                self,
                translate("SceneEd", "Load error"),
                translate("SceneEd", "Could not load scene:") + f"\n{e}",
            )
            return
        self._doc = doc
        self._scene_path = str(path)
        self._selected_uid = None
        self._selected_uids = []
        self.on_game_status(getattr(self, "_game_status", {}))     # autre scène : autres IA
        self._update_scene_label()
        self._refresh_panels()
        self._refresh_toolbar_state()

    def _save_scene(self, path: str) -> None:
        if self._doc is None:
            return
        try:
            self._doc.save(path)
        except Exception as e:
            QMessageBox.warning(
                self,
                translate("SceneEd", "Save error"),
                translate("SceneEd", "Could not save scene:") + f"\n{e}",
            )
            return
        self._scene_path = str(path)

    # ──────────────────────────────────────────────────────────────────────────
    #  Actions
    # ──────────────────────────────────────────────────────────────────────────

    def _require_project(self) -> bool:
        if self.app.project_manager.is_open:
            return True
        QMessageBox.information(
            self,
            translate("SceneEd", "No project open"),
            translate("SceneEd", "Open or create a game project before creating a scene."),
        )
        return False

    def _on_new_scene(self) -> None:
        if self._require_project() and self.maybe_save():
            self._new_scene()

    def _on_open_scene(self) -> None:
        if not self._require_project() or not self.maybe_save():
            return
        path = self.app.file_manager.open_file(
            self, translate("SceneEd", "Open scene"),
            translate("SceneEd", "Scenes (*.scene *.json)"), kind="scene")
        if path:
            self._load_scene(path)

    def _on_open_scene_path(self, path: str) -> None:
        """Scène choisie dans le panneau Projet."""
        if str(path) != self._scene_path and self.maybe_save():
            self._load_scene(path)

    def _on_save_scene(self) -> None:
        if self._doc is None:
            return
        pm = self.app.project_manager
        if self._scene_path:                     # scène ouverte ou déjà enregistrée
            self._save_scene(self._scene_path)
        elif pm.is_open:
            path = pm.root / "scenes" / f"{self._doc.name}.scene"
            self._save_scene(str(path))
        else:
            path = self.app.file_manager.save_file(
                self, translate("SceneEd", "Save scene"),
                translate("SceneEd", "Scenes (*.scene *.json)"),
                kind="scene", name=f"{self._doc.name}.scene")
            if path:
                self._save_scene(path)

    def _on_undo(self) -> None:
        label = self._doc.undo_text if self._doc else ""
        if self._doc and self._doc.undo():
            self._refresh_panels()
            if label:
                self._status.show_message(QT_TRANSLATE_NOOP("SceneEd", "Undone: {action}"),
                                          UNDO_MESSAGE_MS, action=label)
        self._refresh_toolbar_state()

    def _on_redo(self) -> None:
        label = self._doc.redo_text if self._doc else ""
        if self._doc and self._doc.redo():
            self._refresh_panels()
            if label:
                self._status.show_message(QT_TRANSLATE_NOOP("SceneEd", "Redone: {action}"),
                                          UNDO_MESSAGE_MS, action=label)
        self._refresh_toolbar_state()

    def _show_undo_texts(self) -> None:
        """« Annuler : Déplacer l'état Ronde » dans le menu et l'infobulle."""
        tb = self._toolbar
        has_doc = self._doc is not None
        for action_id, base, done in (
                ("edit.undo", QT_TRANSLATE_NOOP("SceneEd", "Undo"),
                 self._doc.undo_text if has_doc else ""),
                ("edit.redo", QT_TRANSLATE_NOOP("SceneEd", "Redo"),
                 self._doc.redo_text if has_doc else "")):
            action = tb.action(action_id)
            text = (translate("SceneEd", "{command}: {action}").format(
                        command=translate("SceneEd", base), action=done) if done
                    else translate("SceneEd", base))
            action.setText(text)
            shortcut = action.shortcut().toString()
            action.setToolTip(f"{text} ({shortcut})" if shortcut else text)

    def _on_add_entity(self) -> None:
        """Nouvelle entité racine, au centre de la scène."""
        if self._doc is None:
            return
        entity = EntityData.create(translate("SceneEd", "Entity"),
                                   x=self._doc.width / 2, y=self._doc.height / 2)
        self._doc.add_entity(entity, parent_uid=None, label=self._add_label(entity))
        self._refresh_panels()
        self.on_entity_selected(entity.uid)

    def _add_sprite_entity(self, path: str, x: float, y: float) -> None:
        """Nouvelle entité Sprite affichant ``path`` (image ou .osprite), en
        (x, y) ; un modèle d'entité (``.entity``) y pose une copie du modèle."""
        if self._doc is None:
            return
        if Path(path).suffix.lower() == prefab_format.EXTENSION:
            self.add_prefab_entity(path, x, y)
            return
        from orvyx.editor.ui.tabs.scene_editor.sprite_images import relative_asset
        entity = EntityData.create(Path(path).stem or translate("SceneEd", "Entity"), x=x, y=y)
        sprite = entity.add_component("Sprite")
        pm = self.app.project_manager
        sprite.props["asset"] = relative_asset(path, pm.root if pm.is_open else None)
        self._doc.add_entity(entity, parent_uid=None, label=self._add_label(entity))
        self._refresh_panels()
        self.on_entity_selected(entity.uid)
        self._canvas.setFocus()

    def add_prefab_entity(self, path: str, x: float, y: float) -> EntityData | None:
        """Pose dans la scène une copie du modèle d'entité ``path`` en (x, y).

        Returns:
            La nouvelle entité, ou ``None`` si le modèle ne se lit pas (message
            dans la barre d'état).
        """
        if self._doc is None:
            return None
        try:
            template = prefab_format.load(path)
        except (OSError, ValueError) as e:
            self._status.show_message(translate("SceneEd", "Cannot read the entity template: {error}")
                                      .format(error=e), 5000)
            return None
        entity = prefab_format.instantiate(template, x, y)
        self._doc.add_entity(entity, parent_uid=None, label=self._add_label(entity))
        self._refresh_panels()
        self.on_entity_selected(entity.uid)
        self._canvas.setFocus()
        return entity

    def save_prefab(self, uid: str, path: str | Path) -> bool:
        """Enregistre l'entité ``uid`` (et ses sous-entités) comme modèle dans ``path``."""
        entity = self._doc.find_entity(uid) if self._doc is not None else None
        if entity is None:
            return False
        path = Path(path)
        if path.suffix.lower() != prefab_format.EXTENSION:
            path = path.with_name(path.name + prefab_format.EXTENSION)
        path.parent.mkdir(parents=True, exist_ok=True)
        try:
            prefab_format.save(entity, path)
        except OSError as e:
            self._status.show_message(translate("SceneEd", "Cannot save the entity template: {error}")
                                      .format(error=e), 5000)
            return False
        self._status.show_message(translate("SceneEd", "Entity template saved: {name}")
                                  .format(name=path.name), 4000)
        return True

    def _on_save_prefab(self, uid: str) -> None:
        """Menu de la hiérarchie : choisir où enregistrer le modèle (dossier
        ``prefabs`` du projet par défaut)."""
        entity = self._doc.find_entity(uid) if self._doc is not None else None
        if entity is None:
            return
        pm = self.app.project_manager
        name = f"{entity.name}{prefab_format.EXTENSION}"
        default = str(Path(pm.root) / prefab_format.FOLDER / name) if pm.is_open else name
        if pm.is_open:
            (Path(pm.root) / prefab_format.FOLDER).mkdir(parents=True, exist_ok=True)
        path = self.app.file_manager.save_file(
            self, translate("SceneEd", "Save as entity template"),
            translate("SceneEd", "Entity templates (*.entity)"), kind="prefab", name=default)
        if path:
            self.save_prefab(uid, path)

    def _on_add_child(self, parent_uid: str) -> None:
        """Nouvelle entité enfant de ``parent_uid``, à la position du parent."""
        parent = self._doc.find_entity(parent_uid) if self._doc else None
        if parent is None:
            return
        entity = EntityData.create(translate("SceneEd", "Entity"), x=parent.x, y=parent.y)
        self._doc.add_entity(entity, parent_uid=parent_uid, label=self._add_label(entity))
        self._refresh_panels()
        self.on_entity_selected(entity.uid)

    def _on_add_child_to_selection(self) -> None:
        if self._selected_uid:
            self._on_add_child(self._selected_uid)

    def _on_delete_entity_uid(self, uid: str) -> None:
        """Suppression ciblée (menu contextuel de la hiérarchie)."""
        if self._doc is None:
            return
        entity = self._doc.find_entity(uid)
        if not confirm_delete(self, self.app, f"« {entity.name} »" if entity else ""):
            return
        self._doc.remove_entity(uid, label=translate("SceneEd", "Delete {name}").format(
            name=entity.name if entity else ""))
        remaining = [u for u in self._selected_uids if u != uid]
        self._refresh_panels()
        self.on_selection_changed(remaining)

    def _on_delete_entity(self) -> None:
        """Suppression de toute la sélection courante (barre d'outils / Suppr)."""
        if self._doc is None or not self._selected_uids:
            return
        label, group = self._many_label(QT_TRANSLATE_NOOP("SceneEd", "Delete {name}"),
                                       QT_TRANSLATE_NOOP("SceneEd", "Delete {count} entities"))
        entities = [e for e in (self._doc.find_entity(u) for u in self._selected_uids) if e]
        what = (f"« {entities[0].name} »" if len(entities) == 1 else
                translate("SceneEd", "{count} entities").format(count=len(entities)))
        if not confirm_delete(self, self.app, what):
            return
        for uid in list(self._selected_uids):
            self._doc.remove_entity(uid, label=label, group=group)     # une seule étape
        self._doc.end_undo_group()
        self._refresh_panels()
        self.on_selection_changed([])

    def _on_duplicate_entity_uid(self, uid: str) -> None:
        if self._doc is None:
            return
        entity = self._doc.find_entity(uid)
        clone = self._doc.duplicate_entity(uid, label=translate("SceneEd", "Duplicate {name}").format(
            name=entity.name if entity else ""))
        if clone:
            self._refresh_panels()
            self.on_entity_selected(clone.uid)

    @staticmethod
    def _add_label(entity: EntityData) -> str:
        return translate("SceneEd", "Add {name}").format(name=entity.name)

    def _many_label(self, one: str, many: str) -> tuple[str, object]:
        """Libellé d'une opération sur la sélection (``one`` : une entité,
        ``many`` : plusieurs) et clé qui en fait une seule étape d'annulation."""
        entities = [e for e in (self._doc.find_entity(u) for u in self._selected_uids) if e]
        if len(entities) == 1:
            label = translate("SceneEd", one).format(name=entities[0].name)
        else:
            label = translate("SceneEd", many).format(count=len(entities))
        return label, object()

    def _on_duplicate_entity(self) -> None:
        if self._doc is None or not self._selected_uids:
            return
        clones = []
        label, group = self._many_label(QT_TRANSLATE_NOOP("SceneEd", "Duplicate {name}"),
                                       QT_TRANSLATE_NOOP("SceneEd", "Duplicate {count} entities"))
        for uid in list(self._selected_uids):
            clone = self._doc.duplicate_entity(uid, label=label, group=group)   # une seule étape
            if clone:
                clones.append(clone.uid)
        self._doc.end_undo_group()
        self._refresh_panels()
        self.on_selection_changed(clones)

    # ──────────────────────────────────────────────────────────────────────────
    #  Sélection — appelée par la hiérarchie et le canevas
    # ──────────────────────────────────────────────────────────────────────────

    def on_selection_changed(self, uids: list[str]) -> None:
        """Point d'entrée unique pour la sélection (une ou plusieurs entités)."""
        seen, ordered = set(), []
        for u in uids:
            if u and u not in seen:
                seen.add(u)
                ordered.append(u)
        self._selected_uids = ordered
        self._selected_uid = ordered[-1] if ordered else None

        self.entity_selected.emit(self._selected_uid)
        self._hierarchy.set_selection(self._selected_uids)
        self._canvas.set_selection(self._selected_uids)
        self._show_selection_in_inspector()
        self._refresh_toolbar_state()

    def on_entity_selected(self, uid: str | None) -> None:
        """Compatibilité : sélection d'une seule entité."""
        self.on_selection_changed([uid] if uid else [])

    def _show_selection_in_inspector(self) -> None:
        self._brain.set_entity(self._brain_entity())
        if len(self._selected_uids) == 1 and self._doc:
            self._inspector.set_entity(self._doc.find_entity(self._selected_uids[0]))
        elif len(self._selected_uids) > 1:
            self._inspector.set_multi_selection(len(self._selected_uids))
        else:
            self._inspector.set_entity(None)

    # ──────────────────────────────────────────────────────────────────────────
    #  Rafraîchissement
    # ──────────────────────────────────────────────────────────────────────────

    def game_view_size(self) -> tuple[float, float]:
        """Vue du jeu en pixels du monde : fenêtre du projet divisée par le zoom
        de la caméra principale de la scène (comme le CameraManager)."""
        engine = self.app.project_manager.data.get("engine", {}) if self.app.project_manager.is_open \
            else {}
        width, height = float(engine.get("width", 1280)), float(engine.get("height", 720))
        zoom = 1.0
        if self._doc is not None:
            cameras = [e for e in self._doc.all_entities() if e.has_component("Camera")]
            main = next((e for e in cameras if e.get_component("Camera").props.get("is_main")),
                        cameras[0] if cameras else None)
            if main is not None:
                zoom = float(main.get_component("Camera").props.get("zoom", 1.0) or 1.0)
        return width / zoom, height / zoom

    def _refresh_panels(self) -> None:
        """Après un changement de structure (ajout, annulation…) : les panneaux
        relisent la scène ; la sélection ne garde que les entités existantes."""
        if self._doc is None:
            self._selected_uids = []
        else:
            self._selected_uids = [u for u in self._selected_uids if self._doc.find_entity(u)]
        self._selected_uid = self._selected_uids[-1] if self._selected_uids else None

        self._hierarchy.set_document(self._doc)
        self._canvas.set_document(self._doc)
        self._inspector.set_document(self._doc)
        self._brain.set_document(self._doc)
        self._hierarchy.set_selection(self._selected_uids)
        self._canvas.set_selection(self._selected_uids)
        self._show_selection_in_inspector()

    def _refresh_toolbar_state(self) -> None:
        if not hasattr(self, "_toolbar"):
            return
        has_doc = self._doc is not None
        has_sel = bool(self._selected_uids)
        has_project = self.app.project_manager.is_open
        tb = self._toolbar
        tb.action("file.new").setEnabled(has_project)
        tb.action("file.open").setEnabled(has_project)
        tb.action("file.save").setEnabled(has_doc)
        tb.action("edit.undo").setEnabled(has_doc and self._doc.can_undo)
        tb.action("edit.redo").setEnabled(has_doc and self._doc.can_redo)
        self._show_undo_texts()
        tb.action("entity.add").setEnabled(has_doc)
        tb.action("entity.delete").setEnabled(has_sel)
        tb.action("entity.duplicate").setEnabled(has_sel)
        if hasattr(self, "_act_add_child"):
            self._act_add_child.setEnabled(len(self._selected_uids) == 1)
        self._hierarchy.title_action("entity.add").setEnabled(has_doc)

    def _update_scene_label(self) -> None:
        if self._doc:
            text = f"{self._doc.name}  ({self._doc.width}×{self._doc.height})"
        else:
            text = translate("SceneEd", "No scene loaded")
        self._status.set_field("scene", text)

    # ──────────────────────────────────────────────────────────────────────────
    #  Barre d'état
    # ──────────────────────────────────────────────────────────────────────────

    def set_status_coords(self, x: float, y: float) -> None:
        """Affiche la position monde sous le curseur."""
        self._status.set_field("coords", f"{x:.1f}, {y:.1f}")

    def clear_status_coords(self) -> None:
        """Efface la position (curseur hors de la vue)."""
        self._status.set_field("coords", "—")
