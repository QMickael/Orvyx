"""
orvyx/editor/ui/tabs/code_editor/documents.py

``OpenDocuments`` : les fichiers ouverts dans CodEd.

Un fichier ouvert = un ``EditorTab`` (chemin, éditeur, encodage) affiché dans
la barre d'onglets et la pile d'éditeurs ; une image = un ``ImageTab`` (vue en
lecture seule, ``editor`` vaut ``None``). Ouvrir, créer (« Sans titre »),
activer, fermer (avec « enregistrer les modifications ? »), enregistrer.
Le serveur LSP est prévenu à chaque étape.

L'onglet CodEd réagit aux signaux : fichier courant, nombre de fichiers,
position du curseur, texte modifié (structure), fichier enregistré (ruff).
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

import shiboken6
from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QMessageBox, QStackedWidget, QWidget

from orvyx.core.fileio import atomic_write_text
from orvyx.editor.i18n import translate
from orvyx.editor.ui.tabs.code_editor.lsp.session import LspSession
from orvyx.editor.ui.tabs.code_editor.widgets.file_tabs import EditorTab, TabBar
from orvyx.editor.ui.tabs.code_editor.widgets.image_view import ImageTab, is_image_file

log = logging.getLogger(__name__)

UNTITLED_PREFIX = "__new__"


def is_modified(tab) -> bool:
    """Le fichier de ``tab`` a-t-il des modifications non enregistrées ?
    (une image, en lecture seule, jamais)."""
    return tab.editor is not None and tab.editor.document().isModified()


def read_text(path: str) -> tuple[str, str]:
    """Contenu et encodage d'un fichier (UTF-8, sinon Latin-1). Fichier
    illisible : le message d'erreur en guise de contenu, encodage « — »."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            return f.read(), "UTF-8"
    except UnicodeDecodeError:
        try:
            with open(path, "r", encoding="latin-1") as f:
                return f.read(), "Latin-1"
        except Exception as ex:
            return translate("CodEd", "Cannot open the file:\n{error}").format(error=ex), "—"
    except Exception as ex:
        return translate("CodEd", "Cannot open the file:\n{error}").format(error=ex), "—"


class OpenDocuments(QObject):
    """Signaux :
        current_changed(EditorTab | None)  — fichier affiché (None : aucun)
        count_changed(int)
        cursor_moved(line, column)          — dans le fichier affiché (1-based)
        text_changed(EditorTab)
        saved(EditorTab)
        problem_changed(EditorTab, str)     — erreur du fichier (JSON invalide…), "" : aucune
        image_info(str)                     — taille et zoom de l'image affichée
    """

    current_changed = Signal(object)
    count_changed   = Signal(int)
    cursor_moved    = Signal(int, int)
    text_changed    = Signal(object)
    saved           = Signal(object)
    problem_changed = Signal(object, str)
    image_info      = Signal(str)

    def __init__(self, app, owner: QWidget, tab_bar: TabBar, stack: QStackedWidget,
                 placeholder: QWidget, lsp: LspSession, open_paths: set[str],
                 project_root: Callable[[], str | None]):
        super().__init__(owner)
        self.app = app
        self._owner = owner                       # parent des dialogues
        self._tab_bar = tab_bar
        self._stack = stack
        self._placeholder = placeholder
        self._lsp = lsp
        self._project_root = project_root
        self.tabs: list[EditorTab] = []
        self.path_to_tab: dict[str, EditorTab] = {}
        self.open_paths = open_paths              # partagé avec l'explorateur (surlignage)
        tab_bar.tab_selected.connect(self.activate)
        tab_bar.tab_closed.connect(self.close)

    # ── Accès ─────────────────────────────────────────────────────────────

    def current_index(self) -> int:
        """Index du fichier affiché (-1 : aucun)."""
        cur = self._stack.currentWidget()
        return next((i for i, t in enumerate(self.tabs) if t.widget is cur), -1)

    def current(self) -> EditorTab | None:
        """Le fichier affiché (``None`` : aucun)."""
        i = self.current_index()
        return self.tabs[i] if i >= 0 else None

    def has_unsaved(self) -> bool:
        """Un fichier ouvert a-t-il des modifications non enregistrées ?"""
        return any(is_modified(t) for t in self.tabs)

    # ── Ouvrir / créer ────────────────────────────────────────────────────

    def open(self, path: str) -> None:
        """Ouvre ``path`` (ou l'affiche s'il est déjà ouvert) ; une image
        s'affiche (lecture seule)."""
        if path in self.path_to_tab:
            self.activate(self.tabs.index(self.path_to_tab[path]))
            return
        if is_image_file(path):
            tab = ImageTab(self.app, path)
            tab.widget.info_changed.connect(
                lambda text, t=tab: self.image_info.emit(text) if t is self.current() else None)
            self._add(tab, tab.title)
            self.open_paths.add(path)
            return
        content, encoding = read_text(path)
        tab = EditorTab(self.app, path, content)
        tab.encoding = encoding
        self._add(tab, tab.title)
        self.open_paths.add(path)
        self._lsp.document_opened(path, tab.editor)

    def new(self) -> None:
        """Nouveau fichier « Sans titre » (chemin provisoire jusqu'au premier enregistrement)."""
        tab = EditorTab(self.app, "", "")
        tab.editor.document().setModified(False)
        tab.path = f"{UNTITLED_PREFIX}{id(tab)}"
        self._add(tab, translate("CodEd", "Untitled"))

    def _add(self, tab: EditorTab | ImageTab, title: str) -> None:
        if tab.editor is not None:
            self._connect_editor(tab)
        self._stack.addWidget(tab.widget)
        self.tabs.append(tab)
        self.path_to_tab[tab.path] = tab
        self._tab_bar.add_tab(title)
        self.activate(len(self.tabs) - 1)
        self.count_changed.emit(len(self.tabs))

    def _connect_editor(self, tab: EditorTab) -> None:
        editor = tab.editor
        # Connexions sur l'onglet (et non sur le chemin, qui change à
        # « Enregistrer sous »)
        editor.document().modificationChanged.connect(lambda v, t=tab: self._on_modified(t, v))
        editor.cursor_moved.connect(lambda ln, col, t=tab: self._on_cursor(t, ln, col))
        editor.textChanged.connect(lambda t=tab: self.text_changed.emit(t))
        editor.problem_changed.connect(lambda m, t=tab: self.problem_changed.emit(t, m))
        editor.textChanged.connect(lambda t=tab: self._lsp.document_changed(t.path, t.editor))
        editor.project_root = self._project_root()

    def _on_modified(self, tab: EditorTab, modified: bool) -> None:
        if tab in self.tabs:
            tab.modified = modified
            self._tab_bar.set_modified(self.tabs.index(tab), modified)

    def _on_cursor(self, tab: EditorTab, line: int, col: int) -> None:
        if tab is self.current():
            self.cursor_moved.emit(line, col)

    # ── Activer / fermer ──────────────────────────────────────────────────

    def activate(self, idx: int) -> None:
        """Affiche le fichier ``idx`` (hors limites : rien)."""
        if not (0 <= idx < len(self.tabs)):
            return
        tab = self.tabs[idx]
        self._stack.setCurrentWidget(tab.widget)
        self._tab_bar.set_active(idx)
        self.current_changed.emit(tab)

    def close(self, idx: int) -> bool:
        """Ferme l'onglet ``idx`` après confirmation s'il est modifié ; ``False`` si annulé."""
        if not (0 <= idx < len(self.tabs)):
            return True
        if not self.confirm_unsaved(idx):
            return False
        self.close_now(idx)
        return True

    def confirm_unsaved(self, idx: int) -> bool:
        """Si l'onglet ``idx`` est modifié, propose Enregistrer / Ignorer / Annuler.
        ``False`` si l'utilisateur annule (ou si l'enregistrement échoue)."""
        tab = self.tabs[idx]
        if not is_modified(tab):
            return True
        msg = QMessageBox(self._owner)
        msg.setWindowTitle(translate("CodEd", "Unsaved modifications"))
        msg.setText(translate("CodEd", "« {name} » content unsaved modifications.").format(name=tab.title))
        msg.setIcon(QMessageBox.Icon.Warning)
        save_btn = msg.addButton(translate("CodEd", "Save"), QMessageBox.ButtonRole.AcceptRole)
        msg.addButton(translate("CodEd", "Discard"), QMessageBox.ButtonRole.DestructiveRole)
        cancel_btn = msg.addButton(translate("CodEd", "Cancel"), QMessageBox.ButtonRole.RejectRole)
        msg.setDefaultButton(save_btn)
        msg.exec()
        clicked = msg.clickedButton()
        if clicked is cancel_btn:
            return False
        if clicked is save_btn:
            self.activate(idx)
            self.save_current()
            return not is_modified(self.tabs[idx])
        return True

    def close_now(self, idx: int) -> None:
        """Ferme l'onglet ``idx`` sans rien demander."""
        tab = self.tabs[idx]
        if tab.editor is not None:
            self._lsp.document_closed(tab.path, tab.editor)
        self.path_to_tab.pop(tab.path, None)
        self.open_paths.discard(tab.path)
        self._stack.removeWidget(tab.widget)
        tab.widget.deleteLater()
        self.tabs.pop(idx)
        self._tab_bar.remove_tab(idx)
        if self.tabs:
            self.activate(min(idx, len(self.tabs) - 1))
        else:
            self._stack.setCurrentWidget(self._placeholder)
            self.current_changed.emit(None)
        self.count_changed.emit(len(self.tabs))

    def close_files(self, paths: list[str], with_children: bool = False) -> bool:
        """Ferme les onglets de ``paths`` (``with_children`` : et des fichiers
        qu'ils contiennent). ``False`` si l'utilisateur annule (fichier modifié)."""
        def concerned(p: str) -> bool:
            return any(p == q or (with_children and p.startswith(q + "/")) for q in paths)
        for p in [p for p in list(self.path_to_tab) if concerned(p)]:
            if p in self.path_to_tab and not self.close(self.tabs.index(self.path_to_tab[p])):
                return False
        return True

    # ── Enregistrer ───────────────────────────────────────────────────────

    def save_current(self, ask: bool = False) -> None:
        """Enregistre le fichier affiché.

        Args:
            ask: demander où l'enregistrer (« Enregistrer sous »), même si le
                fichier a déjà un chemin. Un fichier « Sans titre » le demande
                toujours.
        """
        idx = self.current_index()
        if idx < 0:
            return
        tab = self.tabs[idx]
        if tab.editor is None:
            return                                    # image : lecture seule
        untitled = tab.path.startswith(UNTITLED_PREFIX)
        if ask or untitled:
            path = self.app.file_manager.save_file(
                self._owner, translate("CodEd", "Save as"), kind="code",
                name="" if untitled else tab.path)
            if not path:
                return
            if path != tab.path and not self._move_tab(idx, path):
                return
        try:
            atomic_write_text(tab.path, tab.editor.toPlainText())
            tab.editor.document().setModified(False)
        except Exception as e:
            QMessageBox.warning(self._owner, translate("CodEd", "Error"),
                                translate("CodEd", "Could not save the file:\n{error}").format(error=e))
            return
        self.saved.emit(tab)

    def _move_tab(self, idx: int, path: str) -> bool:
        """L'onglet ``idx`` suit désormais ``path``. ``False`` si ce fichier est
        déjà ouvert dans un autre onglet (on ne l'écrase pas)."""
        tab = self.tabs[idx]
        if path in self.path_to_tab:
            QMessageBox.warning(self._owner, translate("CodEd", "Error"),
                                translate("CodEd", "{name} is already open in another tab.")
                                .format(name=Path(path).name))
            return False
        old = tab.path
        if not old.startswith(UNTITLED_PREFIX):
            self._lsp.document_closed(old, tab.editor)
        self.path_to_tab.pop(old)
        self.open_paths.discard(old)
        tab.path = path
        self.path_to_tab[path] = tab
        self.open_paths.add(path)
        self._tab_bar.update_title(idx, tab.title)
        tab.set_path_language(path)                       # coloration du nouveau type
        if path.endswith(".py"):
            self._lsp.document_opened(path, tab.editor)   # suivi sous son nouveau chemin
        self.current_changed.emit(tab)
        return True

    def autosave(self) -> None:
        """Enregistre, sans dialogue ni changer d'onglet, chaque fichier modifié
        qui a un chemin ; un échec est noté dans le journal, sans message."""
        for tab in self.tabs:
            if tab.path.startswith(UNTITLED_PREFIX) or not is_modified(tab):
                continue
            try:
                atomic_write_text(tab.path, tab.editor.toPlainText())
            except OSError as e:
                log.warning("Sauvegarde automatique impossible (%s) : %s", tab.path, e)
                continue
            tab.editor.document().setModified(False)
            self.saved.emit(tab)

    def save_all(self) -> bool:
        """Enregistre chaque fichier modifié ; ``False`` si l'utilisateur annule."""
        current = self.current_index()
        for i, tab in enumerate(list(self.tabs)):
            if is_modified(tab):
                self.activate(i)
                self.save_current()
                if is_modified(tab):
                    return False                 # annulé ou échec
        if 0 <= current < len(self.tabs):
            self.activate(current)
        return True

    # ── Navigation ────────────────────────────────────────────────────────

    def go_to(self, line: int, column: int = 0) -> None:
        """Curseur du fichier affiché en ``line`` (1-based), ``column`` (0-based)."""
        tab = self.current()
        if tab is None or tab.editor is None:
            return
        editor = tab.editor
        block = editor.document().findBlockByNumber(line - 1)
        if block.isValid():
            cursor = editor.textCursor()
            cursor.setPosition(block.position())
            cursor.movePosition(QTextCursor.MoveOperation.Right,
                                QTextCursor.MoveMode.MoveAnchor, column)
            editor.setTextCursor(cursor)
            editor.centerCursor()
            editor.setFocus()

    # ── Session ───────────────────────────────────────────────────────────

    def session_state(self) -> tuple[list[dict], int]:
        """Fichiers ouverts (chemin, curseur, défilement) et index de l'actif.
        Les fichiers jamais enregistrés (« Sans titre ») ne sont pas retenus."""
        files, active, current = [], -1, self.current_index()
        for i, tab in enumerate(self.tabs):
            if tab.path.startswith(UNTITLED_PREFIX):
                continue
            if i == current:
                active = len(files)
            if tab.editor is None:
                files.append({"path": tab.path})          # image
                continue
            files.append({"path": tab.path,
                          "cursor": tab.editor.textCursor().position(),
                          "scroll": tab.editor.verticalScrollBar().value()})
        return files, active

    def restore_session(self, files, active) -> None:
        """Rouvre les fichiers de :meth:`session_state` (fichiers disparus ignorés)."""
        restored = []
        for entry in files if isinstance(files, list) else []:
            path = entry.get("path") if isinstance(entry, dict) else None
            if not isinstance(path, str) or not Path(path).is_file():
                continue                      # fichier supprimé ou déplacé depuis
            self.open(path)
            restored.append((self.path_to_tab[path], entry))
        for tab, entry in restored:
            editor = tab.editor
            if editor is None:
                continue
            pos = entry.get("cursor", 0)
            if isinstance(pos, int):
                cursor = editor.textCursor()
                cursor.setPosition(max(0, min(pos, editor.document().characterCount() - 1)))
                editor.setTextCursor(cursor)
            scroll = entry.get("scroll")
            if isinstance(scroll, int):
                # Le défilement n'est possible qu'une fois le texte mis en page
                QTimer.singleShot(0, lambda e=editor, v=scroll: _restore_scroll(e, v))
        if isinstance(active, int) and 0 <= active < len(restored):
            self.activate(self.tabs.index(restored[active][0]))


def _restore_scroll(editor, value: int) -> None:
    if shiboken6.isValid(editor):
        editor.verticalScrollBar().setValue(value)
