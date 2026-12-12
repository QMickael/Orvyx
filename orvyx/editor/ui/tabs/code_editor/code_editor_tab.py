"""
code_editor_tab.py — Onglet CodEd : éditeur de code d'Orvyx.

Architecture (fenêtre interne, pour les panneaux ancrables) :
  ┌──────────────────────────────────────────────────────────────┐
  │ Menu bar : Fichier, Édition, Vue                             │
  │ OrvyxToolBar : fichier │ annuler │ rechercher, formater │ …  │
  ├────────────┬────────────┬────────────────────────────────────┤
  │ Explorateur│ Structure  │ onglets de fichiers                │
  │  (dock)    │  (dock)    │ barre de recherche                 │
  │            │            │ CodeEditor                         │
  ├────────────┴────────────┴────────────────────────────────────┤
  │ OrvyxStatusBar : position, langage, LSP, encodage, onglets   │
  └──────────────────────────────────────────────────────────────┘

L'explorateur montre le dossier du projet ouvert (ou un dossier choisi avec
« Ouvrir un dossier ») ; le serveur pyright (autocomplétion, diagnostics…)
travaille sur ce dossier. Sans projet ni dossier : pas de serveur.

Apparence : composants communs et rôles du ThemeManager (aucune couleur en
dur) ; textes traduits dans le contexte « CodEd ».
"""
from __future__ import annotations

import logging
from pathlib import Path

import shiboken6
from PySide6.QtCore import QModelIndex, Qt, QTimer
from PySide6.QtWidgets import QLabel, QMainWindow, QMenuBar, QStackedWidget, QVBoxLayout, QWidget

from orvyx.editor.backend.session import decode_bytes, encode_bytes
from orvyx.editor.i18n import translate
from orvyx.editor.ui.tabs.base import BaseEditorTab
from orvyx.editor.ui.tabs.code_editor.commands.actions import build_menu, build_toolbar
from orvyx.editor.ui.tabs.code_editor.commands.file_tree import FileTreeActions
from orvyx.editor.ui.tabs.code_editor.commands.format import RuffFormatter
from orvyx.editor.ui.tabs.code_editor.documents import OpenDocuments
from orvyx.editor.ui.tabs.code_editor.lsp.session import LspSession
from orvyx.editor.ui.tabs.code_editor.outline_panel import OutlinePanel
from orvyx.editor.ui.tabs.code_editor.widgets.terminal_panel import TerminalPanel
from orvyx.editor.ui.tabs.code_editor.widgets.code_editor import CodeEditor
from orvyx.editor.ui.tabs.code_editor.widgets.explorer import ExplorerPanel
from orvyx.editor.ui.tabs.code_editor.widgets.file_tabs import EditorTab, TabBar
from orvyx.editor.ui.tabs.code_editor.widgets.find_bar import FindReplaceBar
from orvyx.editor.ui.tabs.code_editor.widgets.status_bar import CodeStatusBar

log = logging.getLogger(__name__)


class CodeEditorTab(BaseEditorTab):
    """Onglet CodEd : explorateur, structure du fichier, fichiers ouverts.

    Le dossier de travail est celui du projet ouvert, ou un dossier choisi
    (« Ouvrir un dossier ») ; pyright y démarre.

    Args:
        app: l'application (``OrvyxApp``).
    """
    session_key = "coded"
    tr_context = "CodEd"

    def __init__(self, app):
        super().__init__(app)
        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        self._open_paths: set[str] = set()          # fichiers ouverts (surlignés dans l'explorateur)

        # Dossier de travail : celui du projet ouvert, ou un dossier choisi
        # (« Ouvrir un dossier »). Sans dossier : explorateur vide, pas de LSP.
        self.project_root: str | None = None
        self._root_source: str | None = None       # "project" | "folder" | None

        # ── Serveur pyright (complétion, diagnostics…) et formatage ruff ──
        self.lsp = LspSession(lambda: self.docs.tabs, self)
        self.lsp.definition_found.connect(self._go_to_definition)
        self._formatter = RuffFormatter(self)

        # ── Menus + fenêtre interne (barre d'outils, panneaux, barre d'état) ─
        self.menu_bar = QMenuBar()
        self.menu_bar.setNativeMenuBar(False)
        lo.addWidget(self.menu_bar)

        self._window = QMainWindow()
        self._window.setWindowFlags(Qt.WindowType.Widget)
        self._window.setDockOptions(QMainWindow.DockOption.AnimatedDocks |
                                    QMainWindow.DockOption.AllowTabbedDocks)
        lo.addWidget(self._window, 1)

        self._toolbar = build_toolbar(self)
        self._window.addToolBar(Qt.ToolBarArea.TopToolBarArea, self._toolbar)

        # ── Explorateur ───────────────────────────────────────────────
        self._explorer = ExplorerPanel(self._open_paths, self._window)
        self._explorer.setMinimumWidth(160)
        self.tree, self.fs_model = self._explorer.tree, self._explorer.model
        self._delegate = self._explorer.delegate
        self._explorer.open_button.clicked.connect(self._on_open_folder)
        self.tree.clicked.connect(self._on_tree_clicked)
        self._file_actions = FileTreeActions(self, self.tree, self.fs_model,
                                             self.open_file, self.close_files)
        self.tree.customContextMenuRequested.connect(self._file_actions.show_context_menu)
        self._window.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self._explorer)

        # ── Structure du fichier ──────────────────────────────────────
        self.outline = OutlinePanel(app, self._window)
        self.outline.setMinimumWidth(140)
        self.outline.line_selected.connect(self._go_to_line)
        self._window.splitDockWidget(self._explorer, self.outline, Qt.Orientation.Horizontal)
        self._window.resizeDocks([self._explorer, self.outline], [240, 200], Qt.Orientation.Horizontal)
        self.outline.visibilityChanged.connect(
            lambda _v: self._toolbar.action("view.outline").setChecked(not self.outline.isHidden()))

        # ── Terminal (en bas, masqué jusqu'à ce qu'on l'ouvre) ─────────
        self.terminal = TerminalPanel(lambda: self.project_root, self._window)
        self._window.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.terminal)
        self._window.resizeDocks([self.terminal], [260], Qt.Orientation.Vertical)
        self.terminal.hide()
        self.terminal.visibilityChanged.connect(
            lambda _v: self._toolbar.action("view.terminal").setChecked(not self.terminal.isHidden()))
        self._apply_coded_settings()
        self.app.settings.changed.connect(self._apply_coded_settings)

        self._outline_timer = QTimer(self)
        self._outline_timer.setSingleShot(True)
        self._outline_timer.timeout.connect(self._update_outline_delayed)
        self._pending_editor = None

        # ── Zone centrale : onglets, recherche, éditeurs ──────────────
        right = QWidget()
        rlo   = QVBoxLayout(right)
        rlo.setContentsMargins(0, 0, 0, 0)
        rlo.setSpacing(0)

        self.tab_bar = TabBar()

        self.stack = QStackedWidget()
        self._find_bar = FindReplaceBar()
        self._find_bar.hide()
        self._find_bar.closed.connect(lambda: self._current_editor() and
                                      self._current_editor().setFocus())

        rlo.addWidget(self.tab_bar)
        rlo.addWidget(self._find_bar)
        rlo.addWidget(self.stack)
        self._window.setCentralWidget(right)

        self.status_bar = CodeStatusBar()
        self._window.setStatusBar(self.status_bar)
        self.lsp.state_changed.connect(self.status_bar.set_lsp_state)

        # Message tant qu'aucun fichier n'est ouvert
        self._placeholder = QLabel(translate("CodEd", "Click on a file in the explorer to open it."))
        self._placeholder.setObjectName("code_placeholder")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.stack.addWidget(self._placeholder)

        # ── Fichiers ouverts ──────────────────────────────────────────
        self.docs = OpenDocuments(app, self, self.tab_bar, self.stack, self._placeholder,
                                  self.lsp, self._open_paths, lambda: self.project_root)
        self.docs.current_changed.connect(self._on_current_changed)
        self.docs.count_changed.connect(self._on_count_changed)
        self.docs.cursor_moved.connect(self.status_bar.update_cursor)
        self.docs.problem_changed.connect(
            lambda t, m: self.status_bar.update_problem(m) if t is self.docs.current() else None)
        self.docs.image_info.connect(self.status_bar.update_encoding)
        self.docs.text_changed.connect(lambda t: self._schedule_outline_update(t.editor))
        self.docs.saved.connect(self._on_saved)

        self._wired_editor: CodeEditor | None = None
        build_menu(self)

        # ── Projet : l'explorateur et le LSP suivent le projet ouvert ──
        pm = app.project_manager
        pm.project_opened.connect(self._on_project_opened)
        pm.project_closed.connect(self._on_project_closed)
        if pm.is_open:
            self._on_project_opened(str(pm.root))
        else:
            self._show_root(None)
        self._refresh_actions()
        self.apply_theme()

    # ── Construction ──────────────────────────────────────────────────────

    def _refresh_actions(self) -> None:
        """Actions disponibles selon l'état (fichier ouvert, dossier…)."""
        if not hasattr(self, "stack"):
            return
        has_file = self._current_index() >= 0
        has_text = self._current_editor() is not None     # pas une image
        tb = self._toolbar
        for action_id in ("file.save", "edit.find", "edit.format"):
            tb.action(action_id).setEnabled(has_text)
        if not has_file:
            tb.action("edit.undo").setEnabled(False)
            tb.action("edit.redo").setEnabled(False)
        if hasattr(self, "_act_close_folder"):
            self._act_close_folder.setEnabled(self._root_source == "folder")

    # ── Interface BaseEditorTab ───────────────────────────────────────────

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Barre d'outils, barre d'état et panneaux suivent le ThemeManager
        d'eux-mêmes ; restent les éditeurs, les onglets, la recherche, les menus."""
        if not shiboken6.isValid(self):
            return
        t = self.app.theme
        self.menu_bar.setStyleSheet(f"""
            QMenuBar {{ background: {t.get_css("surface")}; color: {t.get_css("text")}; }}
            QMenuBar::item:selected {{ background: {t.get_css("surface.hover")}; }}
        """)
        self._window.setStyleSheet(f"""
            QMainWindow::separator {{ background: {t.get_css("border")}; width: 1px; height: 1px; }}
            QMainWindow::separator:hover {{ background: {t.get_css("accent")}; }}
            QLabel#code_placeholder {{ color: {t.get_css("text.dim")}; background: {t.get_css("window.bg")}; }}
            QStackedWidget {{ background: {t.get_css("window.bg")}; }}
        """)
        self._delegate.apply_theme()
        self.tree.viewport().update()
        self.tab_bar.apply_theme()
        self._find_bar.apply_theme()
        for tab in self._tabs:
            tab.widget.apply_theme()

    def retranslate(self, lang: str) -> None:
        # Barre d'outils, barre d'état et panneaux se retraduisent seuls
        """Reconstruit les menus et les libellés dans la nouvelle langue."""
        self.menu_bar.clear()
        build_menu(self)
        self._placeholder.setText(translate("CodEd", "Click on a file in the explorer to open it."))
        self._find_bar.retranslate()

    def can_close(self) -> bool:
        """Propose d'enregistrer chaque fichier modifié. Les onglets restent
        ouverts, pour que la session les retrouve au prochain lancement."""
        return all(self.docs.confirm_unsaved(i) for i in range(len(self.docs.tabs)))

    def shutdown(self):
        """Arrête le formatage en cours, le serveur pyright et les terminaux."""
        self._formatter.stop()
        self.lsp.stop()
        self.terminal.shutdown()

    def format_file_with_ruff(self) -> None:
        """Formate le fichier affiché (ruff), puis le recharge."""
        idx = self._current_index()
        if idx >= 0:
            self._formatter.format(self._tabs[idx])

    # ── Recherche / remplacement ──────────────────────────────────────────

    def _on_find(self) -> None:
        """Ctrl+F : afficher/masquer la barre de recherche."""
        visible = self._find_bar.isVisible()
        self._find_bar.setVisible(not visible)
        if not visible:
            # Pré-remplir avec le mot sous le curseur si rien n'est tapé
            editor = self._current_editor()
            if editor:
                self._find_bar.set_editor(editor)
                sel = editor.textCursor().selectedText().strip()
                if sel:
                    self._find_bar._search.setText(sel)
            self._find_bar.focus_search()
        else:
            # Fermeture via Ctrl+F : nettoyer les highlights
            self._find_bar._close()
 

    # ── Fichiers ouverts (OpenDocuments) ──────────────────────────────────

    @property
    def _tabs(self) -> list[EditorTab]:
        return self.docs.tabs

    def open_file(self, path: str) -> None:
        """Ouvre ``path`` dans un onglet (ou l'affiche s'il est déjà ouvert)."""
        self.docs.open(path)

    _open_file = open_file                           # ancien nom

    def reveal(self, path, ref: tuple = ()) -> bool:
        """Ouvre ``path`` ; ``ref`` ``("line", n)`` y place le curseur."""
        self.open_file(str(path))
        if len(ref) == 2 and ref[0] == "line":
            self.docs.go_to(int(ref[1]))
        return True

    def close_files(self, paths: list[str], with_children: bool = False) -> bool:
        """Voir :meth:`OpenDocuments.close_files`."""
        return self.docs.close_files(paths, with_children)

    def has_unsaved_changes(self) -> bool:
        """Un fichier ouvert a-t-il des modifications non enregistrées ?"""
        return self.docs.has_unsaved()

    def save_all_documents(self) -> bool:
        """Enregistre chaque fichier modifié ; ``False`` si l'utilisateur annule."""
        return self.docs.save_all()

    def autosave(self) -> None:
        """Enregistre les fichiers modifiés qui ont un chemin (pas les « Sans titre »)."""
        self.docs.autosave()

    def _on_new(self) -> None:
        self.docs.new()

    def _on_save(self) -> None:
        self.docs.save_current()

    def _current_index(self) -> int:
        return self.docs.current_index()

    def _on_current_changed(self, tab: EditorTab | None) -> None:
        """Fichier affiché : barre d'état, structure, annuler / rétablir, recherche."""
        if tab is None:
            self.status_bar.update_cursor(1, 1)
            self.status_bar.update_language("—")
            self.status_bar.update_problem("")
            self._pending_editor = None
            self.outline.clear_outline()
        elif tab.editor is None:                    # image (lecture seule)
            self.status_bar.update_cursor(1, 1)
            self.status_bar.update_language(tab.language)
            self.status_bar.update_problem(tab.widget.error)
            self.status_bar.update_encoding(tab.widget.info())
            self._pending_editor = None
            self.outline.clear_outline()
            self._unwire_undo_redo()
            self._find_bar.set_editor(None)
        else:
            c = tab.editor.textCursor()
            self.status_bar.update_cursor(c.blockNumber() + 1, c.columnNumber() + 1)
            self.status_bar.update_language(tab.language)
            self.status_bar.update_problem(tab.editor.problem)
            self.status_bar.update_encoding(tab.encoding)
            self.outline.update_outline(tab.editor.toPlainText())
            self._wire_undo_redo(tab.editor)
            self._find_bar.set_editor(tab.editor)
        self._refresh_actions()

    def _on_count_changed(self, n: int) -> None:
        self.status_bar.update_tab_count(n)
        self.tree.viewport().update()               # surlignage des fichiers ouverts

    def toggle_terminal(self, checked: bool | None = None) -> None:
        """Affiche ou masque le terminal (le premier s'ouvre à l'affichage)."""
        show = self.terminal.isHidden() if checked is None else bool(checked)
        self.terminal.setVisible(show)
        self._toolbar.action("view.terminal").setChecked(show)
        view = self.terminal.current()
        if show and view is not None:
            view.setFocus()
        elif not show and self._current_editor() is not None:
            self._current_editor().setFocus()

    def _toggle_outline(self, checked: bool | None = None) -> None:
        """Affiche ou masque le panneau « Structure du fichier »."""
        show = self.outline.isHidden() if checked is None else bool(checked)
        self.outline.setVisible(show)
        self._toolbar.action("view.outline").setChecked(show)

    # ── Explorateur et dossiers ───────────────────────────────────────────

    def _on_tree_clicked(self, index: QModelIndex):
        if self.fs_model.isDir(index):
            if self.tree.isExpanded(index):
                self.tree.collapse(index)
            else:
                self.tree.expand(index)
        else:
            self._open_file(self.fs_model.filePath(index))

    def _on_open_file(self):
        file = self.app.file_manager.open_file(
            self, translate("CodEd", "Open file"), kind="code")
        if file:
            self._open_file(file)


    def _on_open_folder(self):
        folder = self.app.file_manager.choose_dir(
            self, translate("CodEd", "Open folder"), kind="code.folder")
        if folder:
            self.set_root(folder)

    def _on_close_folder(self):
        """Ferme le dossier choisi : retour au projet ouvert, ou à aucun dossier."""
        # Onglets modifiés : proposer d'enregistrer (Annuler : on garde le dossier)
        for i in range(len(self.docs.tabs) - 1, -1, -1):
            if not self.docs.confirm_unsaved(i):
                return
        while self.docs.tabs:
            self.docs.close_now(0)
        pm = self.app.project_manager
        if pm.is_open:
            self._set_root(str(pm.root), source="project")
        else:
            self._set_root(None, source=None)

    # ── Dossier de travail ────────────────────────────────────────────────

    def _on_project_opened(self, root: str) -> None:
        """Un projet s'ouvre : l'explorateur et le LSP passent sur son dossier."""
        self._set_root(root, source="project")

    def _on_project_closed(self) -> None:
        """Projet fermé : on quitte son dossier (pas un dossier choisi à la main)."""
        if self._root_source == "project":
            self._set_root(None, source=None)

    def set_root(self, path: str) -> None:
        """Dossier choisi par l'utilisateur (« Ouvrir un dossier »)."""
        self._set_root(path, source="folder")

    def _set_root(self, path: str | None, *, source: str | None) -> None:
        same = path is not None and path == self.project_root and self.lsp.running
        pyright = self.app.settings.get("coded.pyright")
        self.project_root = path
        self._root_source = source if path else None
        self._show_root(path)
        if not same:
            self.lsp.stop()
            if path and pyright:
                self.lsp.start(path)
        for tab in self._tabs:
            if tab.editor is not None:
                tab.editor.project_root = path
        self._refresh_actions()

    def _on_saved(self, tab: EditorTab) -> None:
        """Fichier enregistré : formaté par ruff si c'est du Python (réglage)."""
        if tab.path.endswith(".py") and self.app.settings.get("coded.format_on_save"):
            self._formatter.format(tab)

    def _apply_coded_settings(self, key: str = "", value=None) -> None:
        """Réglages de CodEd suivis par l'onglet : terminal, pyright."""
        s = self.app.settings
        if key in ("", "coded.terminal_shell"):
            shell = s.get("coded.terminal_shell").split()
            self.terminal.shell = shell or None
        if key in ("", "coded.terminal_font_size"):
            self.terminal.set_font_size(s.get("coded.terminal_font_size"))
        if key == "coded.pyright":
            if not value:
                self.lsp.stop()
                self.status_bar.set_lsp_state("off")
            elif self.project_root:
                self.lsp.start(self.project_root)

    def _show_root(self, path: str | None) -> None:
        if path:
            self.fs_model.setRootPath(path)
            idx = self.fs_model.index(path)
            self.tree.setRootIndex(idx)
            self.tree.expand(idx)
        else:
            self.fs_model.setRootPath("")
            self.status_bar.set_lsp_state("off")
        self._explorer.show_tree(bool(path))

    def _go_to_definition(self, path: str, line: int, col: int) -> None:
        """Réponse « aller à la définition » du serveur (0-based) : ouvre et place le curseur."""
        if Path(path).is_file():
            self.docs.open(path)
            self.docs.go_to(line + 1, col)

    def _on_close_current(self):
        self.docs.close(self.docs.current_index())

    # ── Session ───────────────────────────────────────────────────────────

    def session_state(self) -> dict:
        """Dossier, fichiers ouverts (curseur, défilement), onglet actif.
        Les onglets jamais enregistrés (« Sans titre ») ne sont pas retenus."""
        files, active = self.docs.session_state()
        # Seul un dossier choisi à la main est retenu : celui du projet revient avec le projet
        return {**super().session_state(),
                "root": self.project_root if self._root_source == "folder" else "",
                "files": files, "active": active,
                "docks": encode_bytes(self._window.saveState())}

    def restore_session_state(self, state: dict) -> None:
        """Disposition des panneaux, dossier choisi et fichiers de la session précédente."""
        super().restore_session_state(state)
        docks = decode_bytes(state.get("docks"))
        if not docks.isEmpty():
            self._window.restoreState(docks)
            self._toolbar.action("view.outline").setChecked(not self.outline.isHidden())
            self.terminal.hide()                     # un terminal ne survit pas à l'éditeur
        root = state.get("root")
        if isinstance(root, str) and root and Path(root).is_dir():
            self.set_root(root)
        self.docs.restore_session(state.get("files", []), state.get("active", -1))


    # ── Commandes standard (BaseEditorTab ; voir orvyx.editor.commands) ──

    def open_document(self) -> None:
        """Ouvre un fichier (dialogue)."""
        self._on_open_file()

    def save_document(self) -> None:
        """Enregistre le fichier affiché (puis le formate avec ruff)."""
        self._on_save()

    def save_document_as(self) -> None:
        """Enregistre le fichier affiché sous un autre nom ; l'onglet suit le nouveau fichier."""
        self.docs.save_current(ask=True)

    def undo_edit(self) -> None:
        """Annule la dernière modification du fichier affiché."""
        self._on_undo()

    def redo_edit(self) -> None:
        """Rétablit la dernière modification annulée."""
        self._on_redo()

    def _on_undo(self):
        editor = self._current_editor()
        if editor:
            editor.undo()

    def _on_redo(self):
        editor = self._current_editor()
        if editor:
            editor.redo()

    def _current_editor(self) -> CodeEditor | None:
        idx = self._current_index()
        return self._tabs[idx].editor if idx >= 0 else None

    def _unwire_undo_redo(self) -> None:
        """Annuler / Rétablir ne suivent plus aucun éditeur (grisés)."""
        undo, redo = self._toolbar.action("edit.undo"), self._toolbar.action("edit.redo")
        if self._wired_editor is not None:
            try:
                self._wired_editor.document().undoAvailable.disconnect(undo.setEnabled)
                self._wired_editor.document().redoAvailable.disconnect(redo.setEnabled)
            except (RuntimeError, TypeError):
                pass
            self._wired_editor = None
        undo.setEnabled(False)
        redo.setEnabled(False)

    def _wire_undo_redo(self, editor: CodeEditor) -> None:
        if self._wired_editor is editor:
            return
        undo, redo = self._toolbar.action("edit.undo"), self._toolbar.action("edit.redo")
        self._unwire_undo_redo()
        editor.document().undoAvailable.connect(undo.setEnabled)
        editor.document().redoAvailable.connect(redo.setEnabled)
        undo.setEnabled(editor.document().isUndoAvailable())
        redo.setEnabled(editor.document().isRedoAvailable())
        self._wired_editor = editor

    # ── Utilitaires ───────────────────────────────────────────────────────

    def _go_to_line(self, line: int):
        self.docs.go_to(line)

    def _schedule_outline_update(self, editor):
        self._pending_editor = editor
        self._outline_timer.start(300)

    def _update_outline_delayed(self):
        editor, self._pending_editor = self._pending_editor, None
        # Seul l'éditeur affiché compte : un fichier ouvert en arrière-plan
        # remplaçait la structure du fichier courant
        if editor is None or editor is not self._current_editor():
            return
        try:
            self.outline.update_outline(editor.toPlainText())
        except RuntimeError:
            pass
