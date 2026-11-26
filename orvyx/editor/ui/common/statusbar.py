"""
orvyx/editor/ui/common/statusbar.py
═══════════════════════════════════
Barre d'état commune : un message temporaire à gauche, des **champs**
nommés à droite (position du curseur, zoom, outil…).

    sb = OrvyxStatusBar("TileMapEd")
    sb.add_field("pos",  min_width=90)
    sb.add_field("zoom", "100 %", tooltip="Zoom")
    sb.set_field("pos", "12, 7")
    sb.show_message(QT_TRANSLATE_NOOP("TileMapEd", "Map saved"), 3000)

Les champs affichent des valeurs (pas de traduction) ; ``show_message`` et
les infobulles sont traduits dans le contexte donné (textes sources marqués
par ``QT_TRANSLATE_NOOP`` pour ``lupdate``).
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QStatusBar, QWidget

from orvyx.editor.ui.common._themed import ThemedMixin
from orvyx.editor.ui.common.metrics import Metrics, Spacing


class OrvyxStatusBar(ThemedMixin, QStatusBar):
    """Barre d'état thémée à champs nommés.

    Utilisable dans une ``QMainWindow`` (``setStatusBar``) comme dans un
    simple layout d'onglet.
    """

    def __init__(self, tr_context: str | None = None, parent: QWidget | None = None):
        super().__init__(parent)
        self._fields: dict[str, QLabel] = {}
        self._tips: dict[str, str] = {}
        self.setSizeGripEnabled(False)
        self.setFixedHeight(Metrics.STATUSBAR_HEIGHT)
        self._init_themed(tr_context)

    # ── Champs ────────────────────────────────────────────────────────────

    def add_field(self, field_id: str, text: str = "", *, tooltip: str | None = None,
                  min_width: int | None = None, stretch: int = 0) -> QLabel:
        """Ajoute un champ à droite (dans l'ordre d'appel) et renvoie son label."""
        if field_id in self._fields:
            raise ValueError(f"champ déjà présent : {field_id!r}")
        label = QLabel(text, self)
        label.setObjectName(f"field_{field_id}")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if min_width:
            label.setMinimumWidth(min_width)
        self._fields[field_id] = label
        if tooltip:
            self._tips[field_id] = tooltip
            label.setToolTip(self.tr_text(tooltip))
        self.addPermanentWidget(label, stretch)
        return label

    def set_field(self, field_id: str, text: str) -> None:
        """Change le texte du champ ``field_id``."""
        self._fields[field_id].setText(text)

    def field(self, field_id: str) -> QLabel:
        """Le label du champ ``field_id`` (``KeyError`` si absent)."""
        return self._fields[field_id]

    def field_ids(self) -> list[str]:
        """Identifiants des champs, dans l'ordre d'affichage."""
        return list(self._fields)

    # ── Messages ──────────────────────────────────────────────────────────

    def show_message(self, text: str, timeout_ms: int = 0, **fmt) -> None:
        """Affiche un message source (traduit, puis formaté avec ``fmt``)."""
        message = self.tr_text(text)
        self.showMessage(message.format(**fmt) if fmt else message, timeout_ms)

    # ── Thème / langue ────────────────────────────────────────────────────

    def _retranslate(self) -> None:
        for field_id, tip in self._tips.items():
            self._fields[field_id].setToolTip(self.tr_text(tip))

    def _apply_theme(self) -> None:
        t, s = self.theme, Spacing
        self.setStyleSheet(f"""
            QStatusBar {{
                background: {t.get_css("surface")};
                border-top: {Metrics.BORDER}px solid {t.get_css("border")};
                color: {t.get_css("text.secondary")};
            }}
            QStatusBar::item {{ border: none; }}
            QStatusBar QLabel {{
                color: {t.get_css("text.secondary")};
                padding: 0 {s.MD}px;
                border-left: {Metrics.BORDER}px solid {t.get_css("border")};
            }}
        """)
