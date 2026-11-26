"""
orvyx/editor/ui/tabs/scene_editor/scene_editor_tab.py

Onglet SceneEd — éditeur de scène visuel d'Orvyx.

Layout trois zones :
    ┌─────────────────────────────────────────────────┐
    │  Toolbar                                        │
    ├──────────────┬──────────────────┬───────────────┤
    │  Hierarchy   │   Canvas         │   Inspector   │
    │  (entités)   │   (vue scène)    │   (composants)│
    └──────────────┴──────────────────┴───────────────┘

Dépendances internes :
    scene_document.py   — modèle de données pur
    hierarchy_panel.py  — (Lot 2)
    inspector_panel.py  — (Lot 2)
    scene_canvas.py     — (Lot 2)
"""

from __future__ import annotations
from pathlib import Path

from orvyx.editor.i18n import translate, QT_TRANSLATE_NOOP

import shiboken6
import qtawesome as qta

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QToolButton, QLabel, QFrame, QSizePolicy,
    QButtonGroup, QMessageBox,
)
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtCore import Qt, QSize, Signal

from orvyx.editor.ui.theme import icon_color
from orvyx.core.scene import (
    SceneDocument, EntityData,
)

from orvyx.editor.ui.theme import get_chrome_colors

from orvyx.editor.ui.tabs.base import BaseEditorTab
from orvyx.editor.ui.tabs.scene_editor.hierarchy_panel import HierarchyPanel
from orvyx.editor.ui.tabs.scene_editor.inspector_panel import InspectorPanel
from orvyx.editor.ui.tabs.scene_editor.scene_canvas import SceneCanvasWidget


# ══════════════════════════════════════════════════════════════════════════════
#  Helpers
# ══════════════════════════════════════════════════════════════════════════════


def _tbtn(text: str = "", tip: str = "",
          icon_name: str = "", color: str = "#cccccc",
          checkable: bool = False) -> QToolButton:
    btn = QToolButton()
    if icon_name:
        btn.setIcon(qta.icon(icon_name, color=color))
        btn.setIconSize(QSize(16, 16))
    else:
        btn.setText(text)
    btn.setToolTip(tip)
    btn.setFixedSize(28, 28)
    btn.setCheckable(checkable)
    return btn


# ══════════════════════════════════════════════════════════════════════════════
#  Placeholder panels (remplacés en Lot 2)
# ══════════════════════════════════════════════════════════════════════════════

class _PlaceholderPanel(QWidget):
    """Panneau temporaire affiché tant que le vrai widget n'est pas implémenté."""

    def __init__(self, label: str, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl = QLabel(label)
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl.setStyleSheet("color: #44445a; font-size: 11px;")
        layout.addWidget(lbl)


# ══════════════════════════════════════════════════════════════════════════════
#  SceneEditorTab
# ══════════════════════════════════════════════════════════════════════════════

class SceneEditorTab(BaseEditorTab):
    session_key = "scened"
    """
    Tab principal de SceneEd.

    Reçoit `app` (OrvyxApp) comme tous les autres tabs.
    S'abonne aux signaux theme_changed et language_changed.
    """

    # Signal émis quand la sélection change (uid ou None)
    entity_selected = Signal(object)

    def __init__(self, app) -> None:
        super().__init__(app)

        self._theme_name  = app.current_theme
        self._doc:   SceneDocument | None = None
        self._scene_path: str | None = None    # fichier de la scène, une fois chargée ou enregistrée
        self._selected_uid: str | None    = None
        self._selected_uids: list[str]    = []

        # Outils canvas disponibles
        self._current_tool: str = "select"   # "select" | "move" | "pan" | "zoom"

        # Écoute l'ouverture ou la fermeture d'un projet
        app.project_manager.project_opened.connect(self._on_project_opened)
        app.project_manager.project_closed.connect(self._on_project_closed)

        self._setup_ui()
        self._setup_shortcuts()
        self._refresh_toolbar_state()

    # ──────────────────────────────────────────────────────────────────────────
    #  i18n
    # ──────────────────────────────────────────────────────────────────────────

    def _t(self, source: str, **kw) -> str:
        s = translate("SceneEd", source)
        return s.format(**kw) if kw else s



    # ──────────────────────────────────────────────────────────────────────────
    #  Construction UI
    # ──────────────────────────────────────────────────────────────────────────

    def _vsep(self) -> QFrame:
        c = get_chrome_colors(self._theme_name)
        f = QFrame()
        f.setFrameShape(QFrame.Shape.VLine)
        f.setFixedWidth(1)
        f.setStyleSheet(f"background: {c['border']};")
        return f

    def _hsep(self) -> QFrame:
        c = get_chrome_colors(self._theme_name)
        f = QFrame()
        f.setFrameShape(QFrame.Shape.HLine)
        f.setFixedHeight(1)
        f.setStyleSheet(f"background: {c['border']};")
        return f

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_toolbar())
        root.addWidget(self._hsep())

        # ── Splitter principal (Hierarchy | Canvas | Inspector) ──────────────
        self._splitter = QSplitter(Qt.Orientation.Horizontal)
        self._splitter.setHandleWidth(2)

        # --- Hiérarchie
        self._hierarchy = HierarchyPanel(self._theme_name)
        self._hierarchy.setMinimumWidth(160)
        self._hierarchy.setMaximumWidth(320)

        # --- Canvas
        self._canvas = SceneCanvasWidget()
        self._canvas.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )

        # --- Inspector
        self._inspector = InspectorPanel(self._theme_name)
        self._inspector.setMinimumWidth(200)
        self._inspector.setMaximumWidth(380)

        self._splitter.addWidget(self._hierarchy)
        self._splitter.addWidget(self._canvas)
        self._splitter.addWidget(self._inspector)
        self._splitter.setStretchFactor(0, 0)
        self._splitter.setStretchFactor(1, 1)
        self._splitter.setStretchFactor(2, 0)
        self._splitter.setSizes([220, 800, 260])

        root.addWidget(self._splitter, 1)
        root.addWidget(self._hsep())
        root.addWidget(self._build_statusbar())

        self._connect_panel_signals()

        self.apply_theme(self._theme_name)

    def _build_toolbar(self) -> QWidget:
        bar = QWidget()
        self._toolbar = bar
        bar.setFixedHeight(38)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(6, 3, 6, 3)
        lay.setSpacing(4)

        color = icon_color(self._theme_name)

        # ── Fichier scène ────────────────────────────────────────────────────
        self._btn_new   = _tbtn(icon_name="fa5s.file",        color=color,
                                tip=translate("SceneEd", "New scene"))
        self._btn_open  = _tbtn(icon_name="fa5s.folder-open", color=color,
                                tip=translate("SceneEd", "Open scene"))
        self._btn_save  = _tbtn(icon_name="fa5s.save",        color=color,
                                tip=translate("SceneEd", "Save scene"))
        self._btn_new.clicked.connect(self._on_new_scene)
        self._btn_open.clicked.connect(self._on_open_scene)
        self._btn_save.clicked.connect(self._on_save_scene)

        for btn in (self._btn_new, self._btn_open, self._btn_save):
            lay.addWidget(btn)
        lay.addWidget(self._vsep())

        # ── Undo / Redo ──────────────────────────────────────────────────────
        self._btn_undo = _tbtn(icon_name="fa5s.undo", color=color,
                               tip=translate("SceneEd", "Undo"))
        self._btn_redo = _tbtn(icon_name="fa5s.redo", color=color,
                               tip=translate("SceneEd", "Redo"))
        self._btn_undo.clicked.connect(self._on_undo)
        self._btn_redo.clicked.connect(self._on_redo)
        self._btn_undo.setEnabled(False)
        self._btn_redo.setEnabled(False)
        lay.addWidget(self._btn_undo)
        lay.addWidget(self._btn_redo)
        lay.addWidget(self._vsep())

        # ── Outils canvas ────────────────────────────────────────────────────
        tool_defs = [
            ("select", "fa5s.mouse-pointer", QT_TRANSLATE_NOOP("SceneEd", "Select (Q)")),
            ("move",   "fa5s.arrows-alt",    QT_TRANSLATE_NOOP("SceneEd", "Move (W)")),
            ("pan",    "fa5s.hand-paper",    QT_TRANSLATE_NOOP("SceneEd", "Pan (H)")),
            ("zoom",   "fa5s.search",        QT_TRANSLATE_NOOP("SceneEd", "Zoom (Z)")),
        ]
        self._tool_btns: dict[str, QToolButton] = {}
        self._tool_group = QButtonGroup(self)
        self._tool_group.setExclusive(True)

        for tool_id, icon_name, tip_key in tool_defs:
            btn = _tbtn(icon_name=icon_name, color=color,
                        tip=self._t(tip_key), checkable=True)
            btn.clicked.connect(lambda _, t=tool_id: self._set_tool(t))
            self._tool_btns[tool_id] = btn
            self._tool_group.addButton(btn)
            lay.addWidget(btn)

        self._tool_btns["select"].setChecked(True)
        lay.addWidget(self._vsep())

        # ── Entité ───────────────────────────────────────────────────────────
        self._btn_add_entity    = _tbtn(icon_name="fa5s.plus-circle",  color=color,
                                        tip=translate("SceneEd", "Add entity (Ctrl+A)"))
        self._btn_delete_entity = _tbtn(icon_name="fa5s.trash",        color=color,
                                        tip=translate("SceneEd", "Delete entity (Del)"))
        self._btn_duplicate_entity = _tbtn(icon_name="fa5s.copy",      color=color,
                                           tip=translate("SceneEd", "Duplicate entity (Ctrl+D)"))
        self._btn_add_entity.clicked.connect(self._on_add_entity)
        self._btn_delete_entity.clicked.connect(self._on_delete_entity)
        self._btn_duplicate_entity.clicked.connect(self._on_duplicate_entity)

        for btn in (self._btn_add_entity,
                    self._btn_delete_entity,
                    self._btn_duplicate_entity):
            lay.addWidget(btn)
        lay.addWidget(self._vsep())

        # ── Affichage canvas ─────────────────────────────────────────────────
        self._btn_grid    = _tbtn(icon_name="fa5s.th",              color=color,
                                  tip=translate("SceneEd", "Toggle grid"),
                                  checkable=True)
        self._btn_snap    = _tbtn(icon_name="fa5s.magnet",          color=color,
                                  tip=translate("SceneEd", "Toggle snap to grid"),
                                  checkable=True)
        self._btn_colliders = _tbtn(icon_name="fa5s.vector-square", color=color,
                                    tip=translate("SceneEd", "Show colliders"),
                                    checkable=True)
        self._btn_cameras   = _tbtn(icon_name="fa5s.video",         color=color,
                                    tip=translate("SceneEd", "Show cameras"),
                                    checkable=True)

        self._btn_grid.setChecked(True)
        self._btn_snap.setChecked(False)
        self._btn_colliders.setChecked(True)
        self._btn_cameras.setChecked(True)

        self._btn_grid.clicked.connect(self._on_toggle_grid)
        self._btn_snap.clicked.connect(self._on_toggle_snap)
        self._btn_colliders.clicked.connect(self._on_toggle_colliders)
        self._btn_cameras.clicked.connect(self._on_toggle_cameras)

        for btn in (self._btn_grid, self._btn_snap,
                    self._btn_colliders, self._btn_cameras):
            lay.addWidget(btn)
        lay.addWidget(self._vsep())

        # ── Zoom rapide ──────────────────────────────────────────────────────
        self._btn_zoom_fit = _tbtn(icon_name="fa5s.compress-arrows-alt", color=color,
                                   tip=translate("SceneEd", "Fit scene in view"))
        self._btn_zoom_rst = _tbtn(text="1:1",
                                   tip=translate("SceneEd", "Reset zoom (1:1)"))
        self._btn_zoom_fit.clicked.connect(self._on_zoom_fit)
        self._btn_zoom_rst.clicked.connect(self._on_zoom_reset)
        lay.addWidget(self._btn_zoom_fit)
        lay.addWidget(self._btn_zoom_rst)

        lay.addStretch()

        # ── Indicateur scène courante ────────────────────────────────────────
        self._lbl_scene = QLabel(translate("SceneEd", "No scene loaded"))
        self._lbl_scene.setStyleSheet("color: #555566; font-size: 10px;")
        lay.addWidget(self._lbl_scene)

        return bar

    def _build_statusbar(self) -> QWidget:
        bar = QWidget()
        self._statusbar = bar
        bar.setFixedHeight(22)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(8, 0, 8, 0)
        lay.setSpacing(16)

        self._lbl_coords = QLabel("—")
        self._lbl_info   = QLabel("")
        for lbl in (self._lbl_coords, self._lbl_info):
            lbl.setStyleSheet("color: #555566; font-size: 10px;")
        lay.addWidget(self._lbl_coords)
        lay.addStretch()
        lay.addWidget(self._lbl_info)

        return bar

    def _connect_panel_signals(self) -> None:
        # Hierarchy → tab
        self._hierarchy.entity_selected.connect(self.on_entity_selected)
        self._hierarchy.entity_renamed.connect(self._on_entity_renamed_external)
        self._hierarchy.entity_visibility_toggled.connect(lambda uid: self._canvas.update())
        self._hierarchy.entity_lock_toggled.connect(lambda uid: self._canvas.update())
        self._hierarchy.add_entity_requested.connect(self._on_add_entity)
        self._hierarchy.remove_entity_requested.connect(self._on_delete_entity_uid)
        self._hierarchy.duplicate_entity_requested.connect(self._on_duplicate_entity_uid)
        self._hierarchy.reparent_requested.connect(self._on_reparent_requested)

        # Canvas → tab
        self._canvas.selection_changed.connect(self.on_selection_changed)
        self._canvas.entity_moved.connect(self._on_entity_moved)
        self._canvas.coords_changed.connect(self._on_canvas_coords_changed)

        # Inspector → tab
        self._inspector.prop_changed.connect(self._on_inspector_prop_changed)
        self._inspector.component_added.connect(lambda uid, t: self._canvas.update())
        self._inspector.component_removed.connect(lambda uid, t: self._canvas.update())
        self._inspector.entity_name_changed.connect(self._on_entity_renamed_external)
        self._inspector.entity_visible_changed.connect(lambda uid, v: self._canvas.update())
        self._inspector.entity_locked_changed.connect(lambda uid, v: self._canvas.update())

    def _on_entity_renamed_external(self, uid: str, new_name: str) -> None:
        # Le nom est déjà modifié dans le doc par le panel émetteur ; on resynchronise l'autre panel
        self._hierarchy.refresh()

    def _on_reparent_requested(self, uid: str, parent_uid) -> None:
        # SceneDocument n'a pas encore de méthode de reparentage — à faire au prochain lot
        pass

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

    def _on_inspector_prop_changed(self, uid: str, type_id: str, key: str, value) -> None:
        self._canvas.update()
        self._refresh_toolbar_state()

    # ──────────────────────────────────────────────────────────────────────────
    #  Thème
    # ──────────────────────────────────────────────────────────────────────────

    def apply_theme(self, theme_name: str) -> None:
        self._theme_name = theme_name
        self._apply_toolbar_style()
        self._update_statusbar_style()
        self._hierarchy.apply_theme(theme_name)
        self._canvas.apply_theme(theme_name)
        self._inspector.apply_theme(theme_name)

    def _apply_toolbar_style(self) -> None:
        color = icon_color(self._theme_name)
        c     = get_chrome_colors(self._theme_name)

        self._toolbar.setStyleSheet(
            f"QWidget {{ background: {c['bg']}; border-bottom: 1px solid {c['border']}; }}"
        )
        btn_style = (
            f"QToolButton {{ background: transparent; border: none; "
            f"border-radius: 4px; color: {c['fg']}; font-size: 12px; }}"
            f"QToolButton:hover {{ background: {c['border']}; }}"
            f"QToolButton:pressed {{ background: {c['btn_bg']}; }}"
            f"QToolButton:checked {{ background: {c['btn_bg']}; "
            f"border: 1px solid {c['accent']}; }}"
        )

        all_icon_btns = {
            self._btn_new:              "fa5s.file",
            self._btn_open:             "fa5s.folder-open",
            self._btn_save:             "fa5s.save",
            self._btn_undo:             "fa5s.undo",
            self._btn_redo:             "fa5s.redo",
            self._btn_add_entity:       "fa5s.plus-circle",
            self._btn_delete_entity:    "fa5s.trash",
            self._btn_duplicate_entity: "fa5s.copy",
            self._btn_grid:             "fa5s.th",
            self._btn_snap:             "fa5s.magnet",
            self._btn_colliders:        "fa5s.vector-square",
            self._btn_cameras:          "fa5s.video",
            self._btn_zoom_fit:         "fa5s.compress-arrows-alt",
            **{self._tool_btns["select"]: "fa5s.mouse-pointer",
            self._tool_btns["move"]:   "fa5s.arrows-alt",
            self._tool_btns["pan"]:    "fa5s.hand-paper",
            self._tool_btns["zoom"]:   "fa5s.search"},
        }
        for btn, icon_name in all_icon_btns.items():
            btn.setIcon(qta.icon(icon_name, color=color))
            btn.setStyleSheet(btn_style)

        self._btn_zoom_rst.setStyleSheet(btn_style)
        self._lbl_scene.setStyleSheet(
            f"color: {c['fg']}; font-size: 10px; background: transparent;"
        )
        self._splitter.setStyleSheet(
            f"QSplitter::handle {{ background: {c['border']}; }}"
        )

    def _update_statusbar_style(self) -> None:
        c = get_chrome_colors(self._theme_name)
        self._statusbar.setStyleSheet(f"background: {c['bg']};")
        for lbl in (self._lbl_coords, self._lbl_info):
            lbl.setStyleSheet(f"color: {c['fg']}; font-size: 10px;")

    # ──────────────────────────────────────────────────────────────────────────
    #  i18n refresh
    # ──────────────────────────────────────────────────────────────────────────

    def retranslate(self, lang: str) -> None:
        if not shiboken6.isValid(self):
            return
        # Tooltips toolbar
        tips = {
            self._btn_new:              QT_TRANSLATE_NOOP("SceneEd", "New scene"),
            self._btn_open:             QT_TRANSLATE_NOOP("SceneEd", "Open scene"),
            self._btn_save:             QT_TRANSLATE_NOOP("SceneEd", "Save scene"),
            self._btn_undo:             QT_TRANSLATE_NOOP("SceneEd", "Undo"),
            self._btn_redo:             QT_TRANSLATE_NOOP("SceneEd", "Redo"),
            self._btn_add_entity:       QT_TRANSLATE_NOOP("SceneEd", "Add entity (Ctrl+A)"),
            self._btn_delete_entity:    QT_TRANSLATE_NOOP("SceneEd", "Delete entity (Del)"),
            self._btn_duplicate_entity: QT_TRANSLATE_NOOP("SceneEd", "Duplicate entity (Ctrl+D)"),
            self._btn_grid:             QT_TRANSLATE_NOOP("SceneEd", "Toggle grid"),
            self._btn_snap:             QT_TRANSLATE_NOOP("SceneEd", "Toggle snap to grid"),
            self._btn_colliders:        QT_TRANSLATE_NOOP("SceneEd", "Show colliders"),
            self._btn_cameras:          QT_TRANSLATE_NOOP("SceneEd", "Show cameras"),
            self._btn_zoom_fit:         QT_TRANSLATE_NOOP("SceneEd", "Fit scene in view"),
            self._btn_zoom_rst:         QT_TRANSLATE_NOOP("SceneEd", "Reset zoom (1:1)"),
            self._tool_btns["select"]:  QT_TRANSLATE_NOOP("SceneEd", "Select (Q)"),
            self._tool_btns["move"]:    QT_TRANSLATE_NOOP("SceneEd", "Move (W)"),
            self._tool_btns["pan"]:     QT_TRANSLATE_NOOP("SceneEd", "Pan (H)"),
            self._tool_btns["zoom"]:    QT_TRANSLATE_NOOP("SceneEd", "Zoom (Z)"),
        }
        for btn, key in tips.items():
            btn.setToolTip(self._t(key))

        self._update_scene_label()
        self._hierarchy.refresh_i18n()
        self._inspector.refresh_i18n()
        self._update_scene_label()

    # ──────────────────────────────────────────────────────────────────────────
    #  Projet
    # ──────────────────────────────────────────────────────────────────────────

    def _on_project_opened(self, root_path: str) -> None:
        """Charge la première scène du projet, ou en crée une persistée si aucune n'existe."""
        from pathlib import Path
        pm   = self.app.project_manager
        data = pm.data
        scenes = data.get("scenes", [])

        self._refresh_toolbar_state()   # active _btn_new maintenant qu'un projet est ouvert

        if not scenes:
            self._new_scene(
                name   = "main",
                width  = data.get("engine", {}).get("width",  1280),
                height = data.get("engine", {}).get("height", 720),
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
        self._doc = None
        self._scene_path = None
        self._selected_uid = None
        self._selected_uids = []
        self._update_scene_label()
        self._refresh_panels()
        self._refresh_toolbar_state()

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
        return self.maybe_save()

    def can_leave_project(self) -> bool:
        return self.maybe_save()

    # ── Session ───────────────────────────────────────────────────────────

    def session_splitters(self):
        return [self._splitter]

    def session_state(self) -> dict:
        return {**super().session_state(), "scene": self._scene_path or ""}

    def restore_session_state(self, state: dict) -> None:
        """Rouvre la scène de la session précédente si elle appartient au
        projet ouvert (sinon : la première scène du projet, déjà chargée)."""
        super().restore_session_state(state)
        pm, scene = self.app.project_manager, state.get("scene")
        if not (pm.is_open and isinstance(scene, str) and scene):
            return
        path = Path(scene)
        if path.is_file() and path.resolve().is_relative_to(Path(pm.root).resolve()) \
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
            self._doc = SceneDocument.load(path)
        except Exception as e:
            QMessageBox.warning(
                self,
                translate("SceneEd", "Load error"),
                translate("SceneEd", "Could not load scene:") + f"\n{e}",
            )
            return
        self._scene_path = str(path)
        self._selected_uid = None
        self._selected_uids = []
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
    #  Handlers toolbar
    # ──────────────────────────────────────────────────────────────────────────

    def _on_new_scene(self) -> None:
        if not self.app.project_manager.is_open:
            QMessageBox.information(
                self,
                translate("SceneEd", "No project open"),
                translate("SceneEd", "Open or create a game project before creating a scene."),
            )
            return
        if self.maybe_save():
            self._new_scene()

    def _on_open_scene(self) -> None:
        if not self.app.project_manager.is_open:
            QMessageBox.information(
                self,
                translate("SceneEd", "No project open"),
                translate("SceneEd", "Open or create a game project before creating a scene."),
            )
            return
        if not self.maybe_save():
            return
        path = self.app.file_manager.open_file(
            self, translate("SceneEd", "Open scene"), "Scene (*.scene *.json)", kind="scene")
        if path:
            self._load_scene(path)

    def _on_save_scene(self) -> None:
        if self._doc is None:
            return
        pm = self.app.project_manager
        if pm.is_open:
            path = pm.root / "scenes" / f"{self._doc.name}.scene"
            self._save_scene(str(path))
        else:
            path = self.app.file_manager.save_file(
                self, translate("SceneEd", "Save scene"), "Scene (*.scene *.json)",
                kind="scene", name=f"{self._doc.name}.scene")
            if path:
                self._save_scene(path)

    def _on_undo(self) -> None:
        if self._doc and self._doc.undo():
            self._refresh_panels()
        self._refresh_toolbar_state()

    def _on_redo(self) -> None:
        if self._doc and self._doc.redo():
            self._refresh_panels()
        self._refresh_toolbar_state()

    def _on_add_entity(self) -> None:
        if self._doc is None:
            return
        entity = EntityData.create("Entity", x=0.0, y=0.0)
        self._doc.add_entity(entity, parent_uid=None)
        self._refresh_panels()
        self.on_entity_selected(entity.uid)

    def _on_delete_entity_uid(self, uid: str) -> None:
        """Suppression ciblée (ex: menu contextuel hiérarchie)."""
        if self._doc is None:
            return
        self._doc.remove_entity(uid)
        remaining = [u for u in self._selected_uids if u != uid]
        self._refresh_panels()
        self.on_selection_changed(remaining)

    def _on_delete_entity(self) -> None:
        """Suppression de toute la sélection courante (toolbar / raccourci)."""
        if self._doc is None or not self._selected_uids:
            return
        for uid in list(self._selected_uids):
            self._doc.remove_entity(uid)
        self._refresh_panels()
        self.on_selection_changed([])

    def _on_duplicate_entity_uid(self, uid: str) -> None:
        if self._doc is None:
            return
        clone = self._doc.duplicate_entity(uid)
        if clone:
            self._refresh_panels()
            self.on_entity_selected(clone.uid)

    def _on_duplicate_entity(self) -> None:
        if self._doc is None or not self._selected_uids:
            return
        clones = []
        for uid in list(self._selected_uids):
            clone = self._doc.duplicate_entity(uid)
            if clone:
                clones.append(clone.uid)
        self._refresh_panels()
        self.on_selection_changed(clones)

    def _on_toggle_grid(self) -> None:
        self._canvas.set_grid(self._btn_grid.isChecked())

    def _on_toggle_snap(self) -> None:
        self._canvas.set_snap(self._btn_snap.isChecked())

    def _on_toggle_colliders(self) -> None:
        self._canvas.set_show_colliders(self._btn_colliders.isChecked())

    def _on_toggle_cameras(self) -> None:
        self._canvas.set_show_cameras(self._btn_cameras.isChecked())

    def _on_zoom_fit(self) -> None:
        self._canvas.zoom_fit()

    def _on_zoom_reset(self) -> None:
        self._canvas.zoom_reset()

    def _set_tool(self, tool_id: str) -> None:
        self._current_tool = tool_id
        self._canvas.set_tool(tool_id)

    # ──────────────────────────────────────────────────────────────────────────
    #  Outil canvas
    # ──────────────────────────────────────────────────────────────────────────

    def _set_tool(self, tool_id: str) -> None:
        self._current_tool = tool_id
        # Lot 2 : self._canvas.set_tool(tool_id)

    # ──────────────────────────────────────────────────────────────────────────
    #  Sélection — appelé par HierarchyPanel et SceneCanvasWidget (Lot 2)
    # ──────────────────────────────────────────────────────────────────────────

    def on_selection_changed(self, uids: list[str]) -> None:
            """Point d'entrée unique pour la sélection (mono ou multi)."""
            seen, ordered = set(), []
            for u in uids:
                if u and u not in seen:
                    seen.add(u)
                    ordered.append(u)
            self._selected_uids = ordered
            self._selected_uid  = ordered[-1] if ordered else None

            self.entity_selected.emit(self._selected_uid)
            self._hierarchy.set_selected(self._selected_uid)
            self._canvas.set_selection(self._selected_uids)

            if len(self._selected_uids) == 1 and self._doc:
                entity = self._doc.find_entity(self._selected_uids[0])
                self._inspector.set_entity(entity)
            elif len(self._selected_uids) > 1:
                self._inspector.set_multi_selection(len(self._selected_uids))
            else:
                self._inspector.set_entity(None)

            self._refresh_toolbar_state()

    def on_entity_selected(self, uid: str | None) -> None:
        """Wrapper de compatibilité : sélection mono-entité."""
        self.on_selection_changed([uid] if uid else [])
    # ──────────────────────────────────────────────────────────────────────────
    #  Refresh UI
    # ──────────────────────────────────────────────────────────────────────────
    def _refresh_panels(self) -> None:
            self._hierarchy.set_document(self._doc)
            self._canvas.set_document(self._doc)

            if len(self._selected_uids) == 1 and self._doc:
                entity = self._doc.find_entity(self._selected_uids[0])
                self._inspector.set_entity(entity)
            elif len(self._selected_uids) > 1:
                self._inspector.set_multi_selection(len(self._selected_uids))
            else:
                self._inspector.set_entity(None)

            self._hierarchy.set_selected(self._selected_uid)
            self._canvas.set_selection(self._selected_uids)

    def _refresh_toolbar_state(self) -> None:
        has_doc      = self._doc is not None
        has_sel      = bool(self._selected_uids)
        has_project  = self.app.project_manager.is_open

        self._btn_new.setEnabled(has_project)
        self._btn_open.setEnabled(has_project)
        self._btn_save.setEnabled(has_doc)
        self._btn_undo.setEnabled(has_doc and self._doc.can_undo)
        self._btn_redo.setEnabled(has_doc and self._doc.can_redo)
        self._btn_add_entity.setEnabled(has_doc)
        self._btn_delete_entity.setEnabled(has_sel)
        self._btn_duplicate_entity.setEnabled(has_sel)

    def _update_scene_label(self) -> None:
        if self._doc:
            text = f"{self._doc.name}  ({self._doc.width}×{self._doc.height})"
        else:
            text = translate("SceneEd", "No scene loaded")
        self._lbl_scene.setText(text)

    # ──────────────────────────────────────────────────────────────────────────
    #  Statusbar
    # ──────────────────────────────────────────────────────────────────────────

    def set_status_coords(self, x: float, y: float) -> None:
        self._lbl_coords.setText(f"({x:.1f}, {y:.1f})")

    def set_status_info(self, text: str) -> None:
        self._lbl_info.setText(text)

    def clear_status_coords(self) -> None:
        self._lbl_coords.setText("—")

    # ──────────────────────────────────────────────────────────────────────────
    #  Raccourcis clavier
    # ──────────────────────────────────────────────────────────────────────────

    def _setup_shortcuts(self) -> None:
        pairs = [
            ("Ctrl+Z",     self._on_undo),
            ("Ctrl+Y",     self._on_redo),
            ("Ctrl+S",     self._on_save_scene),
            ("Delete",     self._on_delete_entity),
            ("Ctrl+D",     self._on_duplicate_entity),
            ("Ctrl+N",     self._on_new_scene),
            ("Q",          lambda: self._set_tool("select")),
            ("W",          lambda: self._set_tool("move")),
            ("H",          lambda: self._set_tool("pan")),
            ("Z",          lambda: self._set_tool("zoom")),
            ("Ctrl+A",     self._on_add_entity),
        ]
        for key, slot in pairs:
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(slot)