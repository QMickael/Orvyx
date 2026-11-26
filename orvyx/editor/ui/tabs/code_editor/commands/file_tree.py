"""
orvyx/editor/ui/tabs/code_editor/commands/file_tree.py

Opérations de l'explorateur de CodEd (menu contextuel) : nouveau fichier,
nouveau dossier, renommer, supprimer, copier le chemin. Les fichiers ouverts
concernés sont d'abord fermés (l'utilisateur peut annuler s'ils sont modifiés).
"""
from __future__ import annotations

import shutil
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QObject, QPoint
from PySide6.QtWidgets import (
    QApplication, QFileSystemModel, QInputDialog, QMenu, QMessageBox, QTreeView, QWidget,
)

from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager


class FileTreeActions(QObject):
    """Args:
        parent: widget parent des dialogues (l'onglet CodEd).
        tree, model: l'arborescence et son modèle de fichiers.
        open_file: ouvre un fichier dans un onglet.
        close_files: ferme les onglets de ces chemins (``with_children`` :
            et des fichiers qu'ils contiennent) ; ``False`` si l'utilisateur annule.
    """

    def __init__(self, parent: QWidget, tree: QTreeView, model: QFileSystemModel,
                 open_file: Callable[[str], None],
                 close_files: Callable[..., bool]):
        super().__init__(parent)
        self._parent = parent
        self._tree = tree
        self._model = model
        self._open_file = open_file
        self._close_files = close_files

    def show_context_menu(self, pos: QPoint) -> None:
        """Menu contextuel de l'explorateur au point ``pos`` (coordonnées de la vue)."""
        index = self._tree.indexAt(pos)

        if index.isValid():
            clicked_path = self._model.filePath(index)
            if self._model.isDir(index):
                target_dir  = clicked_path
                target_file = None
            else:
                target_dir  = str(Path(clicked_path).parent)
                target_file = clicked_path
        else:
            target_dir  = self._model.rootPath()
            target_file = None

        t = ThemeManager.instance()
        menu = QMenu(self._parent)
        menu.setObjectName("tree_context_menu")
        menu.setStyleSheet(f"""
            QMenu {{
                background: {t.get_css("surface")}; color: {t.get_css("text")};
                border: {Metrics.BORDER}px solid {t.get_css("border")};
                border-radius: {Metrics.RADIUS}px; padding: {Spacing.XS}px 0;
            }}
            QMenu::item {{ padding: 5px 24px 5px 12px; border-radius: {Metrics.RADIUS}px; }}
            QMenu::item:selected {{ background: {t.get_css("accent.soft")}; color: {t.get_css("text")}; }}
            QMenu::item:disabled {{ color: {t.get_css("text.dim")}; }}
            QMenu::separator {{ height: 1px; background: {t.get_css("separator")}; margin: 3px 8px; }}
        """)

        # ── Actions ───────────────────────────────────────────────────
        act_new_file   = menu.addAction(t.get_icon("file.new"), translate("CodEd", "New file"))
        act_new_folder = menu.addAction(t.get_icon("file.new_folder"), translate("CodEd", "New folder"))
        menu.addSeparator()

        act_rename = menu.addAction(t.get_icon("item.rename"), translate("CodEd", "Rename"))
        act_rename.setEnabled(index.isValid())

        act_delete = menu.addAction(t.get_icon("edit.delete", "danger"), translate("CodEd", "Delete"))
        act_delete.setEnabled(index.isValid())

        if target_file:
            menu.addSeparator()
            act_copy_path = menu.addAction(t.get_icon("file.copy_path"), translate("CodEd", "Copy path"))
        else:
            act_copy_path = None

        # ── Exécution ─────────────────────────────────────────────────
        action = menu.exec(self._tree.viewport().mapToGlobal(pos))
 
        if action is None:
            return
        if action is act_new_file:
            self.new_file(target_dir)
        elif action is act_new_folder:
            self.new_folder(target_dir)
        elif action is act_rename and index.isValid():
            path = clicked_path   # type: ignore[possibly-undefined]
            self.rename(path)
        elif action is act_delete and index.isValid():
            path = clicked_path   # type: ignore[possibly-undefined]
            self.delete(path)
        elif action is act_copy_path and target_file:
            QApplication.clipboard().setText(target_file)
 
    # ── Helpers ───────────────────────────────────────────────────────────
 
    def new_file(self, dir_path: str) -> None:
        """Crée un nouveau fichier dans dir_path après saisie du nom."""
        name, ok = QInputDialog.getText(
            self._parent,
            translate("CodEd", "New file"),
            translate("CodEd", "File name:"),
        )
        if not ok or not name.strip():
            return
        name = name.strip()
 
        full_path = str(Path(dir_path) / name)
 
        if Path(full_path).exists():
            QMessageBox.warning(
                self._parent,
                translate("CodEd", "Error"),
                translate("CodEd", "\"{name}\" already exists.").format(name=name),
            )
            return
 
        try:
            Path(full_path).touch()
        except OSError as e:
            QMessageBox.critical(self._parent, translate("CodEd", "Error"), str(e))
            return
 
        # Révéler dans l'arborescence et ouvrir
        self._tree.expand(self._model.index(dir_path))
        self._open_file(full_path)
 
    def new_folder(self, dir_path: str) -> None:
        """Crée un sous-dossier dans dir_path après saisie du nom."""
        name, ok = QInputDialog.getText(
            self._parent,
            translate("CodEd", "New folder"),
            translate("CodEd", "Folder name:"),
        )
        if not ok or not name.strip():
            return
        name = name.strip()
 
        full_path = Path(dir_path) / name
 
        if full_path.exists():
            QMessageBox.warning(self._parent, translate("CodEd", "Error"),
                                translate("CodEd", "\"{name}\" already exists.").format(name=name))
            return
 
        try:
            full_path.mkdir(parents=False)
        except OSError as e:
            QMessageBox.critical(self._parent, translate("CodEd", "Error"), str(e))
            return
 
        # Révéler et développer le nouveau dossier
        new_idx = self._model.index(str(full_path))
        self._tree.expand(self._model.index(dir_path))
        self._tree.setCurrentIndex(new_idx)
 
    def rename(self, path: str) -> None:
        """Renomme un fichier ou dossier."""
        old_name = Path(path).name
        new_name, ok = QInputDialog.getText(
            self._parent,
            translate("CodEd", "Rename"),
            translate("CodEd", "New name:"),
            text=old_name,
        )
        if not ok or not new_name.strip() or new_name.strip() == old_name:
            return
        new_name  = new_name.strip()
        new_path  = str(Path(path).parent / new_name)
 
        if Path(new_path).exists():
            QMessageBox.warning(self._parent, translate("CodEd", "Error"),
                                translate("CodEd", "\"{name}\" already exists.").format(name=new_name))
            return
 
        # Si le fichier est ouvert, fermer l'onglet d'abord (l'utilisateur
        # peut annuler s'il est modifié)
        if not self._close_files([path]):
            return
 
        try:
            Path(path).rename(new_path)
        except OSError as e:
            QMessageBox.critical(self._parent, translate("CodEd", "Error"), str(e))
            return
 
        # Si c'était un fichier, le rouvrir sous le nouveau nom
        if Path(new_path).is_file():
            self._open_file(new_path)
 
    def delete(self, path: str) -> None:
        """Supprime un fichier ou dossier (avec confirmation)."""
        is_dir  = Path(path).is_dir()
        name    = Path(path).name
        kind    = (translate("CodEd", "the folder") if is_dir
                   else translate("CodEd", "the file"))
 
        reply = QMessageBox.question(
            self._parent,
            translate("CodEd", "Confirm deletion"),
            translate("CodEd", "Delete {kind} \"{name}\"?").format(kind=kind, name=name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply != QMessageBox.StandardButton.Yes:
            return
 
        # Fermer les onglets concernés avant suppression (annulable)
        if not self._close_files([path], with_children=True):
            return

        try:
            if is_dir:
                shutil.rmtree(path)
            else:
                Path(path).unlink()
        except OSError as e:
            QMessageBox.critical(self._parent, translate("CodEd", "Error"), str(e))
