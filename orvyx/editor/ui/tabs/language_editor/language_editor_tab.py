"""
language_editor_tab.py — LangEd : les fichiers de langue du jeu (``lang/*.json``).

  ┌──────────────────────────────────────────────────────────────────┐
  │  Menus : Fichier, Édition, Vue                                    │
  │  OrvyxToolBar : langue, recharger, enregistrer │ clé │ réplique │ │
  ├──────────────────────────────────────────────────────────────────┤
  │  [Textes] clé │ Français │ English │ …     (cases manquantes      │
  │  [Dialogues] clés │ étapes (DialogueEditor) / répliques × langues │
  ├──────────────────────────────────────────────────────────────────┤
  │  OrvyxStatusBar : langues, traductions manquantes                 │
  └──────────────────────────────────────────────────────────────────┘

Le document (:class:`orvyx.core.language.LanguageDocument`) est celui du
projet ouvert : toutes ses langues, côte à côte. Chaque modification
s'annule (Ctrl+Z) ; « Enregistrer » écrit tous les fichiers.
"""
from __future__ import annotations

from dataclasses import replace

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QInputDialog, QListWidget, QListWidgetItem, QMenuBar, QMessageBox, QSplitter, QTableWidget,
    QTableWidgetItem, QTabWidget, QVBoxLayout,
)

from orvyx.core.language import LanguageDocument
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.statusbar import OrvyxStatusBar
from orvyx.editor.ui.common.toolbar import OrvyxToolBar
from orvyx.editor.ui.tabs.base import BaseEditorTab
from orvyx.editor.ui.tabs.language_editor.dialogue_editor import DialogueEditor

CTX = "LangEd"

#: Pages de l'onglet.
PAGE_TEXTS, PAGE_DIALOGUES = 0, 1
PAGE_TITLES = (QT_TRANSLATE_NOOP("LangEd", "Texts"), QT_TRANSLATE_NOOP("LangEd", "Dialogues"))

#: Opacité du surlignage des traductions manquantes (sur la couleur ``warning``).
MISSING_ALPHA = 70


class LanguageStatusBar(OrvyxStatusBar):
    """Barre d'état : nombre de langues et de traductions manquantes."""

    def __init__(self, parent=None):
        super().__init__(CTX, parent)
        self.add_field("languages", "", tooltip=QT_TRANSLATE_NOOP("LangEd", "Game languages"))
        self.add_field("missing", "", tooltip=QT_TRANSLATE_NOOP(
            "LangEd", "Keys that some languages have and others do not"))
        self._counts: tuple[int, int] | None = None

    def _retranslate(self) -> None:
        super()._retranslate()
        if getattr(self, "_counts", None) is not None:
            self.update_counts(*self._counts)

    def update_counts(self, languages: int, missing: int) -> None:
        """Affiche le nombre de langues et de traductions manquantes."""
        self._counts = (languages, missing)
        self.set_field("languages", translate("LangEd", "1 language") if languages == 1 else
                       translate("LangEd", "{n} languages").format(n=languages))
        if not missing:
            text = translate("LangEd", "All translated")
        elif missing == 1:
            text = translate("LangEd", "1 missing translation")
        else:
            text = translate("LangEd", "{n} missing translations").format(n=missing)
        self.set_field("missing", text)


class LanguageEditorTab(BaseEditorTab):
    """LangEd : textes et dialogues du jeu, une colonne par langue."""

    session_key = "langed"
    tr_context = CTX

    def __init__(self, app):
        super().__init__(app)
        self._doc: LanguageDocument | None = None
        self._filling = False                    # remplissage des tableaux : pas d'édition
        self._missing_only = False

        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)
        self.menu_bar = QMenuBar()
        self.menu_bar.setNativeMenuBar(False)
        lo.addWidget(self.menu_bar)
        self._toolbar = self._build_toolbar()
        lo.addWidget(self._toolbar)

        self._pages = QTabWidget()
        self._texts = QTableWidget()
        self._texts.itemChanged.connect(self._on_text_changed)
        self._pages.addTab(self._texts, "")

        self._split = QSplitter(Qt.Orientation.Horizontal)
        self._keys = QListWidget()
        self._keys.currentRowChanged.connect(lambda _r: self._fill_lines())
        self._keys.itemChanged.connect(self._on_dialogue_renamed)
        self._lines = QTableWidget()
        self._lines.itemChanged.connect(self._on_line_changed)
        self._dialogue = DialogueEditor()
        self._dialogue.catalog_provider = self.catalog
        self._dialogue.edited.connect(self.refresh)
        self._right = QSplitter(Qt.Orientation.Vertical)
        self._right.addWidget(self._dialogue)
        self._right.addWidget(self._lines)
        self._right.setSizes([360, 240])
        self._split.addWidget(self._keys)
        self._split.addWidget(self._right)
        self._split.setStretchFactor(1, 1)
        self._split.setSizes([220, 600])
        self._pages.addTab(self._split, "")
        self._pages.currentChanged.connect(lambda _i: self._refresh_actions())
        lo.addWidget(self._pages, 1)

        self._status = LanguageStatusBar()
        lo.addWidget(self._status)

        pm = app.project_manager
        pm.project_opened.connect(self.load_project)
        pm.project_closed.connect(lambda: self.set_document(None))
        self._build_menu()
        self._retitle_pages()
        self.set_document(None)
        self.apply_theme()

    # ── Construction ──────────────────────────────────────────────────────

    def _build_toolbar(self) -> OrvyxToolBar:
        tb = OrvyxToolBar(CTX, self)
        tb.setObjectName("langed.toolbar")
        cmd = self.app.commands
        tb.add_action("file.new", QT_TRANSLATE_NOOP("LangEd", "Add a language…"), "lang.add",
                      self._on_add_language, shortcut="Ctrl+N")
        tb.add_action("file.open", QT_TRANSLATE_NOOP("LangEd", "Reload from disk"), "file.open",
                      cmd.slot("file.open", self), shortcut="Ctrl+O")
        tb.add_action("file.save", QT_TRANSLATE_NOOP("LangEd", "Save"), "file.save",
                      cmd.slot("file.save", self), shortcut="Ctrl+S")
        tb.add_separator()
        tb.add_action("key.add", QT_TRANSLATE_NOOP("LangEd", "Add a key…"), "list.add",
                      self._on_add_key, shortcut="Ctrl+K")
        tb.add_action("key.remove", QT_TRANSLATE_NOOP("LangEd", "Remove the key"), "list.remove",
                      self._on_remove_key)
        tb.add_separator()
        tb.add_action("line.add", QT_TRANSLATE_NOOP("LangEd", "Add a line"), "item.down",
                      self._on_add_line, shortcut="Ctrl+Return")
        tb.add_action("line.remove", QT_TRANSLATE_NOOP("LangEd", "Remove the line"),
                      "edit.delete", self._on_remove_line)
        tb.add_separator()
        tb.add_action("view.missing", QT_TRANSLATE_NOOP("LangEd", "Show only missing translations"),
                      "lang.missing", self._on_missing_only, checkable=True, icon_role="warning")
        tb.add_stretch()
        tb.add_action("edit.undo", QT_TRANSLATE_NOOP("LangEd", "Undo"), "edit.undo",
                      cmd.slot("edit.undo", self), shortcut="Ctrl+Z")
        tb.add_action("edit.redo", QT_TRANSLATE_NOOP("LangEd", "Redo"), "edit.redo",
                      cmd.slot("edit.redo", self), shortcut="Ctrl+Y")
        for action_id in tb.action_ids():
            self.addAction(tb.action(action_id))
        return tb

    def _build_menu(self) -> None:
        self.reset_menu_actions()
        tb = self._toolbar
        fm = self.menu_bar.addMenu(translate("LangEd", "File"))
        for action_id in ("file.new", "file.open", "file.save"):
            fm.addAction(tb.action(action_id))
        fm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("LangEd", "Save as…"),
                                          self.app.commands.slot("file.save_as", self),
                                          "Ctrl+Shift+S"))
        em = self.menu_bar.addMenu(translate("LangEd", "Edit"))
        for action_id in ("edit.undo", "edit.redo", None, "key.add", "key.remove", None,
                          "line.add", "line.remove"):
            if action_id is None:
                em.addSeparator()
            else:
                em.addAction(tb.action(action_id))
        vm = self.menu_bar.addMenu(translate("LangEd", "View"))
        vm.addAction(tb.action("view.missing"))

    def _retitle_pages(self) -> None:
        for i, title in enumerate(PAGE_TITLES):
            self._pages.setTabText(i, translate("LangEd", title))

    # ── Thème et langue ───────────────────────────────────────────────────

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Barre de menus et surlignage des traductions manquantes."""
        t = self.app.theme
        self.menu_bar.setStyleSheet(f"""
            QMenuBar {{ background: {t.get_css("surface")}; color: {t.get_css("text")}; }}
            QMenuBar::item:selected {{ background: {t.get_css("surface.hover")}; }}
        """)
        if self._doc is not None:
            self.refresh()

    def retranslate(self, lang: str) -> None:
        """Menus, titres des pages et en-têtes dans la nouvelle langue."""
        self.menu_bar.clear()
        self._build_menu()
        self._retitle_pages()
        self._dialogue.retranslate()
        self.refresh()

    # ── Document ──────────────────────────────────────────────────────────

    @property
    def document(self) -> LanguageDocument | None:
        """Les langues du projet ouvert (``None`` : pas de projet)."""
        return self._doc

    def catalog(self):
        """Noms du projet pour les listes de choix, avec les dialogues et les
        textes de LangEd (même pas encore enregistrés)."""
        pm = getattr(self.app, "project_manager", None)
        if pm is None or not pm.is_open:
            return None
        catalog = pm.catalog()
        if self._doc is None:
            return catalog
        return replace(catalog, dialogues=sorted(self._doc.dialogue_keys()),
                       texts=sorted(self._doc.text_keys()))

    def load_project(self, root: str) -> None:
        """Lit les langues du projet ``root``."""
        try:
            self.set_document(LanguageDocument.load(root))
        except (OSError, ValueError) as e:
            self.set_document(None)
            QMessageBox.warning(self, translate("LangEd", "Error"), translate(
                "LangEd", "Could not read the language files:\n{error}").format(error=e))

    def set_document(self, doc: LanguageDocument | None) -> None:
        """Affiche ``doc`` (``None`` : rien)."""
        self._doc = doc
        self._pages.setEnabled(doc is not None)
        self.refresh()

    def refresh(self) -> None:
        """Remplit les tableaux depuis le document."""
        self._fill_texts()
        self._fill_keys()
        self._fill_lines()
        self._refresh_actions()

    # ── Textes ────────────────────────────────────────────────────────────

    def _header(self, code: str) -> str:
        name = self._doc.name_of(code)
        if code == self._doc.default:
            return translate("LangEd", "{name} ({code}, default)").format(name=name, code=code)
        return f"{name} ({code})"

    def _fill_texts(self) -> None:
        table, doc = self._texts, self._doc
        current = (table.currentRow(), table.currentColumn())
        self._filling = True
        table.clear()
        if doc is None:
            table.setRowCount(0)
            table.setColumnCount(0)
            self._filling = False
            return
        codes = doc.languages
        missing = {code: set(doc.missing(code).texts) for code in codes}
        keys = [k for k in doc.text_keys()
                if not self._missing_only or any(k in m for m in missing.values())]
        table.setColumnCount(1 + len(codes))
        table.setHorizontalHeaderLabels([translate("LangEd", "Key"), *map(self._header, codes)])
        table.setRowCount(len(keys))
        for row, key in enumerate(keys):
            item = QTableWidgetItem(key)
            item.setData(Qt.ItemDataRole.UserRole, key)
            table.setItem(row, 0, item)
            for col, code in enumerate(codes, start=1):
                cell = QTableWidgetItem(doc.text(code, key))
                if key in missing[code]:
                    self._mark_missing(cell, code)
                elif not cell.text() and code == doc.default:
                    cell.setToolTip(translate("LangEd", "Empty: the game shows the key"))
                table.setItem(row, col, cell)
        header = table.horizontalHeader()
        header.setSectionResizeMode(0, header.ResizeMode.ResizeToContents)
        for col in range(1, table.columnCount()):
            header.setSectionResizeMode(col, header.ResizeMode.Stretch)
        if 0 <= current[0] < table.rowCount():
            table.setCurrentCell(*current)
        self._filling = False

    def _mark_missing(self, item: QTableWidgetItem, code: str) -> None:
        color = self.app.theme.get_color("warning")
        color.setAlpha(MISSING_ALPHA)
        item.setBackground(color)
        item.setToolTip(translate("LangEd", "Missing in {language}").format(
            language=self._doc.name_of(code)))

    def _on_text_changed(self, item: QTableWidgetItem) -> None:
        if self._filling or self._doc is None:
            return
        key = self._texts.item(item.row(), 0).data(Qt.ItemDataRole.UserRole)
        if item.column() == 0:
            self._doc.rename_text(key, item.text())
        else:
            self._doc.set_text(self._doc.languages[item.column() - 1], key, item.text())
        self.refresh()

    # ── Dialogues ─────────────────────────────────────────────────────────

    def _fill_keys(self) -> None:
        lst, doc = self._keys, self._doc
        current = self.current_dialogue()
        self._filling = True
        lst.clear()
        if doc is not None:
            incomplete = {k for code in doc.languages for k in doc.missing(code).dialogues}
            icon = self.app.theme.get_icon("lang.missing", "warning")
            for key in doc.dialogue_keys():
                if self._missing_only and key not in incomplete:
                    continue
                item = QListWidgetItem(key)
                item.setData(Qt.ItemDataRole.UserRole, key)
                item.setFlags(item.flags() | Qt.ItemFlag.ItemIsEditable)
                if key in incomplete:
                    item.setIcon(icon)
                    item.setToolTip(translate("LangEd", "Some lines are not translated"))
                lst.addItem(item)
                if key == current:
                    lst.setCurrentItem(item)
            if lst.currentRow() < 0 and lst.count():
                lst.setCurrentRow(0)
        self._filling = False

    def current_dialogue(self) -> str | None:
        """Clé du dialogue choisi dans la liste."""
        item = self._keys.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item is not None else None

    def select_dialogue(self, key: str) -> None:
        """Choisit le dialogue ``key`` dans la liste."""
        for row in range(self._keys.count()):
            if self._keys.item(row).data(Qt.ItemDataRole.UserRole) == key:
                self._keys.setCurrentRow(row)
                return

    def _fill_lines(self) -> None:
        table, doc, key = self._lines, self._doc, self.current_dialogue()
        current = (table.currentRow(), table.currentColumn())
        was_filling, self._filling = self._filling, True
        table.clear()
        self._dialogue.set_dialogue(doc, key)
        self._dialogue.refresh()
        if doc is None or key is None:
            table.setRowCount(0)
            table.setColumnCount(0)
            self._filling = was_filling
            self._refresh_actions()
            return
        codes = doc.languages
        table.setToolTip(translate(
            "LangEd", "Dialogue with choices: translate its texts here, in the order of "
            "the steps; the steps are edited above") if doc.is_branched(key) else "")
        table.setColumnCount(len(codes))
        table.setHorizontalHeaderLabels([self._header(c) for c in codes])
        count = doc.line_count(key)
        table.setRowCount(count)
        for code_col, code in enumerate(codes):
            lines = doc.lines(code, key)
            for row in range(count):
                cell = QTableWidgetItem(lines[row] if row < len(lines) else "")
                if not cell.text() and any(row < len(doc.lines(c, key)) and doc.lines(c, key)[row]
                                           for c in codes):
                    self._mark_missing(cell, code)
                table.setItem(row, code_col, cell)
        header = table.horizontalHeader()
        for col in range(len(codes)):
            header.setSectionResizeMode(col, header.ResizeMode.Stretch)
        if 0 <= current[0] < count:
            table.setCurrentCell(*current)
        self._filling = was_filling
        self._refresh_actions()

    def _on_line_changed(self, item: QTableWidgetItem) -> None:
        key = self.current_dialogue()
        if self._filling or self._doc is None or key is None:
            return
        self._doc.set_line(self._doc.languages[item.column()], key, item.row(), item.text())
        self.refresh()

    def _on_dialogue_renamed(self, item: QListWidgetItem) -> None:
        if self._filling or self._doc is None:
            return
        old, new = item.data(Qt.ItemDataRole.UserRole), item.text().strip()
        if self._doc.rename_dialogue(old, new):
            self.refresh()
            self.select_dialogue(new)
        else:
            self.refresh()

    # ── Actions ───────────────────────────────────────────────────────────

    def add_key(self, key: str) -> bool:
        """Ajoute une clé à la page affichée (texte ou dialogue)."""
        if self._doc is None:
            return False
        if self._pages.currentIndex() == PAGE_TEXTS:
            ok = self._doc.add_text(key)
            self.refresh()
            if ok:
                rows = [self._texts.item(r, 0).text() for r in range(self._texts.rowCount())]
                if key.strip() in rows:
                    self._texts.setCurrentCell(rows.index(key.strip()), 1)
            return ok
        ok = self._doc.add_dialogue(key)
        self.refresh()
        if ok:
            self.select_dialogue(key.strip())
        return ok

    def add_line(self) -> None:
        """Ajoute une réplique au dialogue choisi, après la ligne courante (ou à la fin)."""
        key = self.current_dialogue()
        if self._doc is None or key is None:
            return
        row = self._lines.currentRow()
        index = row + 1 if row >= 0 else self._doc.line_count(key)
        self._doc.insert_line(key, index)
        self.refresh()
        self._lines.setCurrentCell(index, max(0, self._lines.currentColumn()))

    def show_page(self, page: int) -> None:
        """Affiche la page des textes (0) ou des dialogues (1)."""
        self._pages.setCurrentIndex(page)

    def _on_add_key(self) -> None:
        if self._doc is None:
            return
        texts = self._pages.currentIndex() == PAGE_TEXTS
        title = translate("LangEd", "New text") if texts else translate("LangEd", "New dialogue")
        key, ok = QInputDialog.getText(self, title, translate("LangEd", "Key:"))
        if ok and key.strip() and not self.add_key(key):
            QMessageBox.information(self, title, translate("LangEd", "This key already exists."))

    def _on_remove_key(self) -> None:
        if self._doc is None:
            return
        if self._pages.currentIndex() == PAGE_TEXTS:
            row = self._texts.currentRow()
            if row >= 0:
                self._doc.remove_text(self._texts.item(row, 0).data(Qt.ItemDataRole.UserRole))
        elif self.current_dialogue() is not None:
            self._doc.remove_dialogue(self.current_dialogue())
        self.refresh()

    def _on_add_line(self) -> None:
        self.add_line()

    def _on_remove_line(self) -> None:
        key, row = self.current_dialogue(), self._lines.currentRow()
        if self._doc is not None and key is not None and row >= 0:
            self._doc.remove_line(key, row)
            self.refresh()

    def _on_missing_only(self, checked: bool) -> None:
        self._missing_only = checked
        self.refresh()

    def _on_add_language(self) -> None:
        if self._doc is None:
            return
        title = translate("LangEd", "Add a language")
        code, ok = QInputDialog.getText(self, title, translate(
            "LangEd", "Language code (fr, en, es, pt-BR…):"))
        if not ok or not code.strip():
            return
        if not self.add_language(code.strip()):
            QMessageBox.information(self, title, translate(
                "LangEd", "Invalid code, or the game already has this language."))

    def add_language(self, code: str, name: str = "") -> bool:
        """Ajoute une langue au jeu (fichier et manifeste écrits à l'enregistrement)."""
        if self._doc is None or not self._doc.add_language(code, name):
            return False
        self.refresh()
        return True

    def _refresh_actions(self) -> None:
        tb, doc = self._toolbar, self._doc
        on = doc is not None
        dialogues = self._pages.currentIndex() == PAGE_DIALOGUES
        for action_id in ("file.new", "file.open", "file.save", "key.add", "key.remove",
                          "view.missing"):
            tb.action(action_id).setEnabled(on)
        key = self.current_dialogue()
        fixed = bool(on and key is not None and doc.is_branched(key))   # structure du fichier
        tb.action("line.add").setEnabled(on and dialogues and key is not None and not fixed)
        tb.action("line.remove").setEnabled(on and dialogues and self._lines.rowCount() > 0
                                            and not fixed)
        tb.action("edit.undo").setEnabled(bool(doc and doc.can_undo))
        tb.action("edit.redo").setEnabled(bool(doc and doc.can_redo))
        if doc is None:
            self._status.set_field("languages", "")
            self._status.set_field("missing", "")
        else:
            self._status.update_counts(len(doc.languages), doc.missing_count())

    # ── Commandes standard (BaseEditorTab) ────────────────────────────────

    def open_document(self) -> None:
        """Relit les fichiers de langue (après une modification hors de l'éditeur)."""
        if self._doc is not None and self.maybe_save():
            self.load_project(str(self._doc.root))

    def save_document(self) -> None:
        """Écrit tous les fichiers de langue (et le manifeste si une langue a été ajoutée)."""
        if self._doc is None:
            return
        try:
            self._doc.save()
        except OSError as e:
            QMessageBox.critical(self, translate("LangEd", "Error"),
                                 translate("LangEd", "Could not save:\n{error}").format(error=e))
        self._refresh_actions()

    def save_document_as(self) -> None:
        """Les fichiers de langue ont un emplacement fixe (``lang/``) : enregistre."""
        self.save_document()

    def has_unsaved_changes(self) -> bool:
        """Une langue a-t-elle des modifications non enregistrées ?"""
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
        """Montre le texte (``("text", clé)``) ou le dialogue (``("dialogue", clé)``)
        des fichiers de langue."""
        if self._doc is None:
            return False
        if len(ref) == 2 and ref[0] == "dialogue":
            self.show_page(PAGE_DIALOGUES)
            self.select_dialogue(ref[1])
        elif len(ref) == 2 and ref[0] == "text":
            self.show_page(PAGE_TEXTS)
            for row in range(self._texts.rowCount()):
                item = self._texts.item(row, 0)
                if item is not None and item.data(Qt.ItemDataRole.UserRole) == ref[1]:
                    self._texts.setCurrentCell(row, 1)
                    break
        return True

    def maybe_save(self) -> bool:
        """Langues modifiées : propose de les enregistrer. ``False`` = annulé."""
        if not self.has_unsaved_changes():
            return True
        choice = self.ask_save_changes(translate("LangEd", "Languages"))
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

    def session_splitters(self) -> list[QSplitter]:
        """Séparations : liste des dialogues | éditeur / traductions."""
        return [self._split, self._right]

    def session_state(self) -> dict:
        """Page affichée."""
        return {**super().session_state(), "page": self._pages.currentIndex()}

    def restore_session_state(self, state: dict) -> None:
        """Page de la session précédente."""
        super().restore_session_state(state)
        page = state.get("page")
        if isinstance(page, int) and 0 <= page < self._pages.count():
            self._pages.setCurrentIndex(page)

