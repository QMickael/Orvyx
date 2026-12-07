"""
logic_editor_tab.py — LogicEd : la logique du jeu en graphes de nœuds (``logic/*.graph``).

  ┌──────────────────────────────────────────────────────────────────────┐
  │  Menus : Fichier, Édition, Vue                                        │
  │  OrvyxToolBar : nouveau, ouvrir, enregistrer │ cadre, suppr. │ ↶ ↷ │ ▶│
  ├────────────┬────────────────────────────────────────┬────────────────┤
  │ Graphes    │                                        │ Inspecteur     │
  │ Nœuds      │   le graphe (GraphView)                │ (réglages du   │
  │ (recherche)│                                        │ nœud, ou       │
  │            │                                        │ traduction)    │
  ├────────────┴────────────────────────────────────────┴────────────────┤
  │  OrvyxStatusBar : graphe, problèmes, zoom                             │
  └──────────────────────────────────────────────────────────────────────┘

Le format est celui de :mod:`orvyx.core.graph` ; le document est
:class:`~orvyx.editor.backend.graph_document.GraphDocument` (annuler /
rétablir par les commandes ``edit.undo`` / ``edit.redo``). Un graphe se
traduit en actions du moteur : l'action ``graph`` (zone, menu, dialogue,
script…) exécute un de ses événements ; un composant ``Logic`` ou la
propriété ``graphe`` d'une zone le branchent sur les entrées et les zones.
Pendant que le jeu tourne (F5), les nœuds qui s'exécutent s'allument.

Ajouter un nœud (double-clic dans la palette, Entrée dans la recherche ou
menu contextuel du fond) alors qu'un seul nœud est choisi le place à sa
droite et le relie à sa première sortie libre.
"""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QPointF, Qt
from PySide6.QtWidgets import (
    QApplication, QInputDialog, QLineEdit, QMainWindow, QMenu, QMenuBar, QMessageBox, QScrollArea,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from orvyx.core import graph as fmt
from orvyx.editor.backend.session import decode_bytes, encode_bytes
from orvyx.editor.backend.graph_document import NAME_PATTERN, GraphDocument, graph_files
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.node_graph import NODE_WIDTH, GraphView
from orvyx.editor.ui.common.statusbar import OrvyxStatusBar
from orvyx.editor.ui.common.toolbar import OrvyxToolBar
from orvyx.editor.ui.tabs.base import BaseEditorTab
from orvyx.editor.ui.tabs.logic_editor.node_inspector import NodeInspector
from orvyx.editor.ui.tabs.logic_editor.node_views import (
    CATEGORY_LABELS, PaletteEntry, node_views, palette_entries,
)

CTX = "LogicEd"
#: Écart entre un nœud et celui ajouté à sa suite ; décalage vertical d'un
#: nœud qui tomberait sur un autre.
NEXT_GAP = 60
STACK_GAP = 100
ENTRY_ROLE = Qt.ItemDataRole.UserRole


class LogicStatusBar(OrvyxStatusBar):
    """Barre d'état : graphe ouvert, problèmes, zoom."""

    def __init__(self, parent=None) -> None:
        super().__init__(CTX, parent)
        self.add_field("graph", "", tooltip=QT_TRANSLATE_NOOP("LogicEd", "Graph file"))
        self.add_field("problems", "", tooltip=QT_TRANSLATE_NOOP("LogicEd", "Problems of the graph"))
        self.add_field("zoom", "100 %", min_width=60, tooltip=QT_TRANSLATE_NOOP("LogicEd", "Zoom"))


class LogicEditorTab(BaseEditorTab):
    """LogicEd : graphes de nœuds, édités à la souris."""

    session_key = "logiced"
    tr_context = CTX

    def __init__(self, app) -> None:
        super().__init__(app)
        self._doc: GraphDocument | None = None
        self._entries = palette_entries()

        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)
        self.menu_bar = QMenuBar()
        self.menu_bar.setNativeMenuBar(False)
        lo.addWidget(self.menu_bar)
        self._window = QMainWindow()
        self._window.setWindowFlags(Qt.WindowType.Widget)
        lo.addWidget(self._window, 1)

        self.view = GraphView()
        self.view.selection_changed.connect(self._show_inspector)
        self.view.moved.connect(self._on_moved)
        self.view.connect_requested.connect(self.connect_ports)
        self.view.comment_resized.connect(
            lambda cid, w, h: self._apply(self._doc and self._doc.set_comment(cid, w=w, h=h)))
        self.view.context_requested.connect(self._context_menu)
        self.view.zoom_changed.connect(lambda z: self._status.set_field("zoom", f"{round(z * 100)} %"))
        self._window.setCentralWidget(self.view)
        self._toolbar = self._build_toolbar()
        self._window.addToolBar(Qt.ToolBarArea.TopToolBarArea, self._toolbar)

        self.graphs_list = QTreeWidget()
        self.graphs_list.setHeaderHidden(True)
        self.graphs_list.setRootIsDecorated(False)
        self.graphs_list.itemActivated.connect(lambda item, _c: self.open_graph(item.data(0, ENTRY_ROLE)))
        self._graphs_dock = self._dock("logic.graphs", QT_TRANSLATE_NOOP("LogicEd", "Graphs"),
                                       self.graphs_list, Qt.DockWidgetArea.LeftDockWidgetArea)
        palette = QWidget()
        pl = QVBoxLayout(palette)
        pl.setContentsMargins(0, 0, 0, 0)
        pl.setSpacing(Spacing.XS)
        self.search = QLineEdit()
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter_palette)
        self.search.returnPressed.connect(self._add_first_match)
        self.palette = QTreeWidget()
        self.palette.setHeaderHidden(True)
        self.palette.itemActivated.connect(self._on_palette_item)
        pl.addWidget(self.search)
        pl.addWidget(self.palette, 1)
        self._palette_dock = self._dock("logic.palette", QT_TRANSLATE_NOOP("LogicEd", "Nodes"),
                                        palette, Qt.DockWidgetArea.LeftDockWidgetArea)
        self.inspector = NodeInspector()
        self.inspector.params_changed.connect(self.set_params)
        self.inspector.comment_changed.connect(
            lambda cid, text: self._apply(self._doc and self._doc.set_comment(cid, text=text)))
        self.inspector.problem_activated.connect(self.reveal_node)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.inspector)
        self._inspector_dock = self._dock("logic.inspector", QT_TRANSLATE_NOOP("LogicEd", "Inspector"),
                                          scroll, Qt.DockWidgetArea.RightDockWidgetArea)
        self._inspector_dock.setMinimumWidth(300)
        self._status = LogicStatusBar()
        self._window.setStatusBar(self._status)

        pm = app.project_manager
        pm.project_opened.connect(lambda _root: self._on_project_opened())
        pm.project_closed.connect(lambda: self.set_document(None))
        self._build_menu()
        self.retranslate("")
        if pm.is_open:
            self._on_project_opened()
        else:
            self.set_document(None)

    # ── Construction ──────────────────────────────────────────────────────

    def _dock(self, dock_id: str, title: str, widget: QWidget, area) -> OrvyxDockWidget:
        dock = OrvyxDockWidget(dock_id, title, self._window, tr_context=CTX)
        dock.setWidget(widget)
        self._window.addDockWidget(area, dock)
        return dock

    def _build_toolbar(self) -> OrvyxToolBar:
        tb = OrvyxToolBar(CTX, self._window)
        tb.setObjectName("logic.toolbar")
        cmd = self.app.commands
        tb.add_action("file.new", QT_TRANSLATE_NOOP("LogicEd", "New graph…"), "file.new",
                      self._on_new_graph, shortcut="Ctrl+N")
        tb.add_action("file.open", QT_TRANSLATE_NOOP("LogicEd", "Open graph…"), "file.open",
                      cmd.slot("file.open", self), shortcut="Ctrl+O")
        tb.add_action("file.save", QT_TRANSLATE_NOOP("LogicEd", "Save graph"), "file.save",
                      cmd.slot("file.save", self), shortcut="Ctrl+S")
        tb.add_separator()
        tb.add_action("graph.comment", QT_TRANSLATE_NOOP("LogicEd", "Comment frame"),
                      "dialog.line", self.add_comment_around_selection, shortcut="C")
        tb.add_action("graph.duplicate", QT_TRANSLATE_NOOP("LogicEd", "Duplicate"), "file.copy",
                      self.duplicate, shortcut="Ctrl+D")
        tb.add_action("graph.delete", QT_TRANSLATE_NOOP("LogicEd", "Delete"), "edit.delete",
                      self.delete_selection, shortcut="Delete")
        tb.add_separator()
        tb.add_action("edit.undo", QT_TRANSLATE_NOOP("LogicEd", "Undo"), "edit.undo",
                      cmd.slot("edit.undo", self), shortcut="Ctrl+Z")
        tb.add_action("edit.redo", QT_TRANSLATE_NOOP("LogicEd", "Redo"), "edit.redo",
                      cmd.slot("edit.redo", self), shortcut="Ctrl+Y")
        tb.add_stretch()
        tb.add_action("zoom.actual", QT_TRANSLATE_NOOP("LogicEd", "Actual size"), "zoom.actual",
                      lambda: self.view.set_zoom(1.0), shortcut="Ctrl+1")
        tb.add_action("zoom.fit", QT_TRANSLATE_NOOP("LogicEd", "Show the whole graph"), "zoom.fit",
                      self.view.zoom_to_fit, shortcut="Ctrl+0")
        for action_id in tb.action_ids():
            tb.action(action_id).setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            self.addAction(tb.action(action_id))
        return tb

    def _build_menu(self) -> None:
        self.reset_menu_actions()
        tb = self._toolbar
        fm = self.menu_bar.addMenu(translate("LogicEd", "File"))
        for action_id in ("file.new", "file.open", "file.save"):
            fm.addAction(tb.action(action_id))
        fm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("LogicEd", "Save as…"),
                                          self.app.commands.slot("file.save_as", self),
                                          "Ctrl+Shift+S"))
        em = self.menu_bar.addMenu(translate("LogicEd", "Edit"))
        em.addAction(tb.action("edit.undo"))
        em.addAction(tb.action("edit.redo"))
        em.addSeparator()
        for text, slot, shortcut in (
                (QT_TRANSLATE_NOOP("LogicEd", "Cut"), self.cut, "Ctrl+X"),
                (QT_TRANSLATE_NOOP("LogicEd", "Copy"), self.copy, "Ctrl+C"),
                (QT_TRANSLATE_NOOP("LogicEd", "Paste"), self.paste, "Ctrl+V"),
                (QT_TRANSLATE_NOOP("LogicEd", "Select all"), self.view.select_all, "Ctrl+A")):
            em.addAction(self.add_menu_action(text, slot, shortcut))
        em.addSeparator()
        for action_id in ("graph.duplicate", "graph.delete", "graph.comment"):
            em.addAction(tb.action(action_id))
        em.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("LogicEd", "Find a node…"),
                                          self._focus_search, "Ctrl+F"))
        vm = self.menu_bar.addMenu(translate("LogicEd", "View"))
        for action_id in ("zoom.actual", "zoom.fit"):
            vm.addAction(tb.action(action_id))
        vm.addSeparator()
        for dock in (self._graphs_dock, self._palette_dock, self._inspector_dock):
            vm.addAction(dock.toggleViewAction())

    # ── Thème et langue ───────────────────────────────────────────────────

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Barre de menus et graphe."""
        t = self.app.theme
        self.menu_bar.setStyleSheet(f"""
            QMenuBar {{ background: {t.get_css("surface")}; color: {t.get_css("text")}; }}
            QMenuBar::item:selected {{ background: {t.get_css("surface.hover")}; }}
        """)
        self.view.viewport().update()

    def retranslate(self, lang: str) -> None:
        """Menus, palette, inspecteur et graphe dans la nouvelle langue."""
        self.menu_bar.clear()
        self._build_menu()
        self.search.setPlaceholderText(translate("LogicEd", "Search a node (Enter: add)"))
        self.inspector.retranslate()
        self._fill_palette()
        self.refresh()

    def _fill_palette(self) -> None:
        self.palette.clear()
        groups: dict[str, QTreeWidgetItem] = {}
        for entry in self._entries:
            group = groups.get(entry.category)
            if group is None:
                group = QTreeWidgetItem([translate("LogicEd", CATEGORY_LABELS[entry.category])])
                group.setFlags(Qt.ItemFlag.ItemIsEnabled)
                self.palette.addTopLevelItem(group)
                group.setExpanded(entry.category != "action")
                groups[entry.category] = group
            item = QTreeWidgetItem([entry.label()])
            item.setToolTip(0, entry.help())
            item.setData(0, ENTRY_ROLE, entry.key)
            group.addChild(item)
        self._filter_palette(self.search.text())

    def _filter_palette(self, text: str) -> None:
        words = text.lower().split()
        for i in range(self.palette.topLevelItemCount()):
            group = self.palette.topLevelItem(i)
            shown = 0
            for j in range(group.childCount()):
                item = group.child(j)
                haystack = f"{item.text(0)} {item.data(0, ENTRY_ROLE)}".lower()
                hide = bool(words) and not all(w in haystack for w in words)
                item.setHidden(hide)
                shown += not hide
            group.setHidden(shown == 0)
            if words:
                group.setExpanded(True)

    def _first_match(self) -> PaletteEntry | None:
        for i in range(self.palette.topLevelItemCount()):
            group = self.palette.topLevelItem(i)
            for j in range(group.childCount()):
                if not group.child(j).isHidden():
                    return self._entry(group.child(j).data(0, ENTRY_ROLE))
        return None

    def _entry(self, key: str | None) -> PaletteEntry | None:
        return next((e for e in self._entries if e.key == key), None)

    def _focus_search(self) -> None:
        self._palette_dock.show()
        self.search.setFocus()
        self.search.selectAll()

    # ── Projet et document ────────────────────────────────────────────────

    def _root(self) -> Path | None:
        pm = self.app.project_manager
        return Path(pm.root) if pm.is_open else None

    def _on_project_opened(self) -> None:
        self._follow_game()
        self.set_document(None)
        root = self._root()
        catalog = pm.catalog() if (pm := self.app.project_manager).is_open else None
        self.inspector.set_catalog(catalog)
        files = graph_files(root) if root else []
        if files:
            self.open_graph(files[0], ask=False)
        self._fill_graphs()

    # ── Jeu lancé ─────────────────────────────────────────────────────────

    def _follow_game(self) -> None:
        """Écoute l'état du jeu lancé par la fenêtre (une seule fois)."""
        controller = getattr(self.window(), "play_controller", None)
        if controller is None or getattr(self, "_following", None) is controller:
            return
        self._following = controller
        controller.status_changed.connect(self.on_game_status)

    def showEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : l'onglet s'affiche ; il suit le jeu lancé."""
        self._follow_game()
        super().showEvent(event)

    def on_game_status(self, status: dict) -> None:
        """État du jeu lancé (F5) : les nœuds du graphe ouvert qui viennent de
        s'exécuter s'allument (voir :meth:`orvyx.runtime.managers.logic.LogicManager.status`)."""
        if self._doc is None or not status:
            return
        entry = (status.get("logic") or {}).get(self._relative(self._doc.path))
        if isinstance(entry, dict):
            self.view.flash(str(n) for n in entry.get("nodes") or [])

    @property
    def document(self) -> GraphDocument | None:
        """Le graphe ouvert."""
        return self._doc

    def set_document(self, doc: GraphDocument | None) -> None:
        """Affiche ``doc`` (``None`` : rien)."""
        self._doc = doc
        self._window.setEnabled(doc is not None or self._root() is not None)
        self.view.select()
        self.refresh()
        self.view.zoom_to_fit()

    def open_graph(self, relative: str, *, ask: bool = True) -> bool:
        """Ouvre le graphe ``relative`` (``logic/porte.graph``) du projet."""
        root = self._root()
        if root is None or not relative or (ask and not self.maybe_save()):
            return False
        try:
            self.set_document(GraphDocument.open(root / relative))
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, translate("LogicEd", "Error"), translate(
                "LogicEd", "Could not read the graph:\n{error}").format(error=e))
            return False
        self._fill_graphs()
        return True

    def new_graph(self, name: str) -> bool:
        """Crée le graphe ``logic/<name>.graph`` (un événement ``start``), sans
        l'enregistrer encore."""
        root = self._root()
        if root is None or not self.maybe_save():
            return False
        try:
            doc = GraphDocument.create(root, name.strip())
        except ValueError:
            return False
        self.set_document(doc)
        self._fill_graphs()
        return True

    def _relative(self, path: Path) -> str:
        root = self._root()
        try:
            return path.resolve().relative_to(root.resolve()).as_posix() if root else path.name
        except ValueError:
            return path.as_posix()

    def _fill_graphs(self) -> None:
        root = self._root()
        self.graphs_list.clear()
        if root is None:
            return
        files = graph_files(root)
        current = self._relative(self._doc.path) if self._doc else None
        if current and current not in files:
            files.append(current)
        for relative in files:
            label = Path(relative).relative_to(fmt.FOLDER).with_suffix("").as_posix() \
                if relative.startswith(f"{fmt.FOLDER}/") else relative
            if relative == current and not self._doc.path.is_file():
                label = translate("LogicEd", "{name} (new)").format(name=label)
            item = QTreeWidgetItem([label])
            item.setData(0, ENTRY_ROLE, relative)
            item.setToolTip(0, relative)
            self.graphs_list.addTopLevelItem(item)
            if relative == current:
                self.graphs_list.setCurrentItem(item)

    # ── Affichage ─────────────────────────────────────────────────────────

    def refresh(self) -> None:
        """Relit le graphe : vue, inspecteur, état."""
        doc = self._doc
        if doc is None:
            self.view.set_content([], [], [])
        else:
            self.view.set_content(*node_views(doc.data))
        self._show_inspector()
        self._refresh_actions()

    def _show_inspector(self) -> None:
        doc = self._doc
        self.inspector.setEnabled(doc is not None)
        if doc is None:
            self.inspector.show_graph({}, [])
            self._refresh_actions()
            return
        nodes, comments = self.view.selected_nodes(), self.view.selected_comments()
        if len(nodes) == 1 and not comments and doc.node(nodes[0]) is not None:
            node = doc.node(nodes[0])
            self.inspector.show_node(node, linked_condition=bool(
                fmt.links_to(doc.data, nodes[0], "if")))
        elif len(comments) == 1 and not nodes and doc.comment(comments[0]) is not None:
            self.inspector.show_comment(doc.comment(comments[0]))
        else:
            self.inspector.show_graph(doc.translation(), doc.problems())
        self._refresh_actions()

    def _refresh_actions(self) -> None:
        tb, doc = self._toolbar, self._doc
        has_project = self._root() is not None
        on = doc is not None
        chosen = on and bool(self.view.selected_nodes() or self.view.selected_comments()
                             or self.view.selected_links())
        for action_id in ("file.new", "file.open"):
            tb.action(action_id).setEnabled(has_project)
        for action_id in ("file.save", "graph.comment", "zoom.actual", "zoom.fit"):
            tb.action(action_id).setEnabled(on)
        tb.action("graph.delete").setEnabled(chosen)
        tb.action("graph.duplicate").setEnabled(on and bool(self.view.selected_nodes()))
        tb.action("edit.undo").setEnabled(bool(doc and doc.can_undo))
        tb.action("edit.redo").setEnabled(bool(doc and doc.can_redo))
        self.palette.setEnabled(on)
        self.search.setEnabled(on)
        if doc is None:
            self._status.set_field("graph", "")
            self._status.set_field("problems", "")
            return
        mark = " •" if doc.modified else ""
        self._status.set_field("graph", f"{self._relative(doc.path)}{mark}")
        problems = doc.problems()
        errors = sum(p.is_error for p in problems)
        self._status.set_field("problems", translate("LogicEd", "No problem") if not problems
                               else translate("LogicEd", "{errors} error(s), {warnings} warning(s)")
                               .format(errors=errors, warnings=len(problems) - errors))
        self._status.field("problems").setToolTip("\n".join(
            f"{p.node or ''} {p.message}".strip() for p in problems))

    # ── Édition ───────────────────────────────────────────────────────────

    def _apply(self, changed, select: list[str] | None = None) -> bool:
        """Après une modification du document : réaffiche (et choisit ``select``)."""
        if not changed:
            return False
        self.refresh()
        if select is not None:
            self.view.select(select)
        return True

    def add_node(self, key: str, pos: QPointF | None = None) -> str | None:
        """Ajoute le nœud ``key`` de la palette (``"branch"``, ``"action:goto"``).

        Sans position, et si un seul nœud est choisi, le nouveau se place à sa
        droite et se relie à sa première sortie libre ; sinon au centre de la vue.
        """
        entry, doc = self._entry(key), self._doc
        if entry is None or doc is None:
            return None
        link_from = None
        selected = self.view.selected_nodes()
        if pos is None and len(selected) == 1 and doc.node(selected[0]) is not None:
            source = doc.node(selected[0])
            port = doc.free_output(selected[0])
            if port is not None and fmt.NODE_TYPES[entry.type].inputs:
                link_from = (selected[0], port)
            pos = QPointF(source["x"] + NODE_WIDTH + NEXT_GAP, source["y"])
        if pos is None:
            pos = self.view.view_center() - QPointF(NODE_WIDTH / 2, 30)
        pos = self._free_place(pos)
        node_id = doc.add_node(entry.type, pos.x(), pos.y(), entry.params, link_from=link_from)
        self._apply(True, [node_id])
        self.view.centerOn(self.view.nodes[node_id])
        return node_id

    def _free_place(self, pos: QPointF) -> QPointF:
        """``pos``, décalée tant qu'un nœud y est déjà."""
        taken = [(float(n.get("x", 0)), float(n.get("y", 0))) for n in self._doc.nodes]
        while any(abs(pos.x() - x) < NODE_WIDTH and abs(pos.y() - y) < STACK_GAP
                  for x, y in taken):
            pos += QPointF(0, STACK_GAP)
        return pos

    def _on_palette_item(self, item: QTreeWidgetItem, _column: int = 0) -> None:
        key = item.data(0, ENTRY_ROLE)
        if key:
            self.add_node(key)

    def _add_first_match(self) -> None:
        entry = self._first_match()
        if entry is not None:
            self.add_node(entry.key)

    def connect_ports(self, source: str, out: str, target: str, port_in: str) -> bool:
        """Relie deux ports (lien tiré à la souris)."""
        return self._apply(self._doc and self._doc.connect(source, out, target, port_in))

    def set_params(self, node_id: str, params: dict) -> bool:
        """Change les réglages d'un nœud (inspecteur)."""
        return self._apply(self._doc and self._doc.set_params(node_id, params), [node_id])

    def _on_moved(self, positions: dict) -> None:
        if self._doc is not None and self._doc.move(positions):
            self._refresh_actions()

    def delete_selection(self) -> bool:
        """Supprime les nœuds, liens et cadres choisis."""
        if self._doc is None:
            return False
        return self._apply(self._doc.remove(self.view.selected_nodes(), self.view.selected_links(),
                                            self.view.selected_comments()), [])

    def add_comment_around_selection(self) -> str | None:
        """Ajoute un cadre de commentaire autour des nœuds choisis (sinon au centre)."""
        if self._doc is None:
            return None
        items = [self.view.nodes[n] for n in self.view.selected_nodes()]
        if items:
            rect = items[0].sceneBoundingRect()
            for item in items[1:]:
                rect = rect.united(item.sceneBoundingRect())
            rect.adjust(-20, -40, 20, 20)
            comment_id = self._doc.add_comment(rect.x(), rect.y(), rect.width(), rect.height())
        else:
            center = self.view.view_center()
            comment_id = self._doc.add_comment(center.x() - 160, center.y() - 100)
        self._apply(True, [comment_id])
        self.inspector.comment_text.setFocus()
        return comment_id

    # ── Presse-papiers ────────────────────────────────────────────────────

    def _fragment(self) -> dict | None:
        if self._doc is None:
            return None
        nodes, comments = self.view.selected_nodes(), self.view.selected_comments()
        return self._doc.copy(nodes, comments) if nodes or comments else None

    def copy(self) -> bool:
        """Copie les nœuds et cadres choisis (et les liens entre eux), en JSON :
        un autre graphe, ou un texte, peut les recevoir."""
        fragment = self._fragment()
        if fragment is None:
            return False
        QApplication.clipboard().setText(json.dumps(fragment, ensure_ascii=False))
        return True

    def cut(self) -> bool:
        """Copie puis supprime la sélection."""
        return self.copy() and self.delete_selection()

    def paste(self) -> list[str]:
        """Colle le morceau de graphe du presse-papiers au centre de la vue."""
        if self._doc is None:
            return []
        try:
            fragment = fmt.normalize(json.loads(QApplication.clipboard().text()))
        except (ValueError, TypeError):
            return []
        return self._paste(fragment, self.view.view_center())

    def duplicate(self) -> list[str]:
        """Copie la sélection juste à côté."""
        fragment = self._fragment()
        if fragment is None:
            return []
        return self._paste(fragment, None)

    def _paste(self, fragment: dict, at: QPointF | None) -> list[str]:
        items = [*fragment["nodes"], *fragment["comments"]]
        if not items:
            return []
        left = min(float(i.get("x", 0)) for i in items)
        top = min(float(i.get("y", 0)) for i in items)
        dx, dy = (at.x() - left, at.y() - top) if at is not None else (40.0, 40.0)
        added = self._doc.paste(fragment, dx, dy)
        self._apply(bool(added), added)
        return added

    # ── Menu contextuel ───────────────────────────────────────────────────

    def _context_menu(self, pos: QPointF, global_pos) -> None:
        if self._doc is None:
            return
        menu = QMenu(self)
        for category in fmt.CATEGORIES:
            sub = menu.addMenu(translate("LogicEd", CATEGORY_LABELS[category]))
            for entry in (e for e in self._entries if e.category == category):
                action = sub.addAction(entry.label())
                action.triggered.connect(lambda _=False, k=entry.key: self.add_node(k, pos))
        menu.addSeparator()
        comment = menu.addAction(translate("LogicEd", "Comment frame"))
        comment.triggered.connect(lambda: self._apply(
            True, [self._doc.add_comment(pos.x(), pos.y())]))
        if self.view.selected_nodes() or self.view.selected_links() or self.view.selected_comments():
            menu.addAction(self._toolbar.action("graph.delete"))
        menu.exec(global_pos)

    # ── Commandes standard (BaseEditorTab) ────────────────────────────────

    def _on_new_graph(self) -> None:
        if self._root() is None:
            return
        title = translate("LogicEd", "New graph")
        name, ok = QInputDialog.getText(self, title, translate(
            "LogicEd", "Graph name (letters, digits, - and _):"))
        if ok and name.strip() and not self.new_graph(name):
            QMessageBox.information(self, title, translate(
                "LogicEd", "Invalid name, or a graph with this name already exists."))

    def open_document(self) -> None:
        """Ouvre un graphe du projet (liste)."""
        root = self._root()
        if root is None:
            return
        files = graph_files(root)
        if not files:
            QMessageBox.information(self, translate("LogicEd", "Open graph"), translate(
                "LogicEd", "The project has no graph yet: create one with “New graph”."))
            return
        name, ok = QInputDialog.getItem(self, translate("LogicEd", "Open graph"),
                                        translate("LogicEd", "Graph:"), files, 0, False)
        if ok and name:
            self.open_graph(name)

    def save_document(self) -> None:
        """Écrit le fichier du graphe."""
        if self._doc is None:
            return
        try:
            self._doc.save()
        except OSError as e:
            QMessageBox.critical(self, translate("LogicEd", "Error"),
                                 translate("LogicEd", "Could not save:\n{error}").format(error=e))
        self._fill_graphs()
        self._refresh_actions()

    def save_document_as(self) -> None:
        """Enregistre le graphe sous un autre nom (dans ``logic/``)."""
        root = self._root()
        if self._doc is None or root is None:
            return
        name, ok = QInputDialog.getText(self, translate("LogicEd", "Save as"),
                                        translate("LogicEd", "Graph name:"), text=self._doc.name)
        if not ok or not NAME_PATTERN.match(name.strip()):
            return
        self._doc.path = root / fmt.FOLDER / f"{name.strip()}{fmt.EXTENSION}"
        self.save_document()

    def has_unsaved_changes(self) -> bool:
        """Le graphe a-t-il des modifications non enregistrées ?"""
        return self._doc is not None and self._doc.modified

    def undo_edit(self) -> None:
        """Annule la dernière modification."""
        if self._doc is not None and self._doc.undo():
            self.refresh()

    def redo_edit(self) -> None:
        """Rétablit la dernière modification annulée."""
        if self._doc is not None and self._doc.redo():
            self.refresh()

    def reveal(self, path, ref: tuple = ()) -> bool:
        """Ouvre le graphe ``path`` ; ``ref`` ``("node", id)`` y montre le nœud."""
        path = Path(path)
        if self._doc is None or self._doc.path.resolve() != path.resolve():
            if not self.open_graph(self._relative(path)):
                return False
        if len(ref) == 2 and ref[0] == "node":
            self.reveal_node(str(ref[1]))
        return True

    def reveal_node(self, node_id: str) -> None:
        """Choisit le nœud ``node_id`` et le montre."""
        item = self.view.nodes.get(node_id)
        if item is not None:
            self.view.select([node_id])
            self.view.centerOn(item)

    def maybe_save(self) -> bool:
        """Graphe modifié : propose de l'enregistrer. ``False`` = annulé."""
        if not self.has_unsaved_changes():
            return True
        choice = self.ask_save_changes(self._doc.name)
        if choice == "cancel":
            return False
        if choice == "save":
            self.save_document()
            return not self.has_unsaved_changes()
        return True

    def can_close(self) -> bool:
        """Voir :meth:`maybe_save`."""
        return self.maybe_save()

    def can_leave_project(self) -> bool:
        """Voir :meth:`maybe_save`."""
        return self.maybe_save()

    # ── Session ───────────────────────────────────────────────────────────

    def session_state(self) -> dict:
        """Graphe ouvert (et docks)."""
        state = super().session_state()
        if self._doc is not None and self._doc.path.is_file():
            state["graph"] = self._relative(self._doc.path)
        state["docks"] = encode_bytes(self._window.saveState())
        return state

    def restore_session_state(self, state: dict) -> None:
        """Rouvre le graphe de la session précédente."""
        super().restore_session_state(state)
        docks = decode_bytes(state.get("docks"))
        if not docks.isEmpty():
            self._window.restoreState(docks)
        graph = state.get("graph")
        root = self._root()
        if isinstance(graph, str) and root is not None and (root / graph).is_file():
            self.open_graph(graph, ask=False)
