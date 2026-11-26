"""
window_session.py — Session de la fenêtre principale : position et taille,
onglet affiché, projet ouvert et état de chaque éditeur (``session.json``).
"""
from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from PySide6.QtCore import Qt

from orvyx.editor.backend.session import decode_bytes, encode_bytes

if TYPE_CHECKING:
    from orvyx.editor.ui.main_window import MainWindow

log = logging.getLogger(__name__)


def save_window_session(window: "MainWindow") -> None:
    """Mémorise fenêtre, onglet actif, projet et état de chaque éditeur."""
    session = window.app.session
    session.set("window", {
        "geometry":  encode_bytes(window.saveGeometry()),
        "state":     encode_bytes(window.saveState()),
        "maximized": window.isMaximized(),
        "tab":       window.tab_bar.currentIndex(),
    })
    pm = window.app.project_manager
    session.set("project", {"path": str(pm.orvyx_file) if pm.is_open else ""})
    for tab in window.editor_tabs:
        if tab.session_key:
            session.set(f"editors.{tab.session_key}", tab.session_state())
    try:
        session.save()
    except OSError as e:
        log.warning("Session non enregistrée : %s", e)


def restore_window_session(window: "MainWindow") -> None:
    """Réapplique la session précédente (rien si c'est le premier lancement)."""
    session = window.app.session
    state = session.get("window")
    if state:
        window.restoreGeometry(decode_bytes(state.get("geometry")))
        window.restoreState(decode_bytes(state.get("state")))
        window.setWindowState(Qt.WindowState.WindowMaximized if state.get("maximized", True)
                              else Qt.WindowState.WindowNoState)
        tab = state.get("tab")
        if isinstance(tab, int) and 0 <= tab < window.tab_bar.count():
            window.tab_bar.setCurrentIndex(tab)
    for tab in window.editor_tabs:
        if not tab.session_key:
            continue
        try:
            tab.restore_session_state(session.get(f"editors.{tab.session_key}"))
        except Exception:       # une session abîmée ne doit pas empêcher de démarrer
            log.exception("Session de %s non restaurée", tab.session_key)
