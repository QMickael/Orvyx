"""
terminal_view.py — Un terminal de CodEd : dessine l'écran émulé, envoie les
touches au shell (voir :mod:`orvyx.editor.backend.terminal`).

* Couleurs ANSI (16, 256 et couleurs vraies), gras, italique, souligné,
  inversé ; police et couleurs du Design System
  (:meth:`ThemeManager.terminal_colors`).
* Curseur (plein quand le terminal a le focus, sinon un cadre).
* Défilement de l'historique : molette, barre, Maj+Page préc. / suiv. Dans un
  programme plein écran (``less``), la molette envoie des flèches.
* Sélection à la souris (double-clic : un mot), Ctrl+Maj+C copie,
  Ctrl+Maj+V colle (collage « entre crochets » si le programme le demande).
* La taille du terminal suit celle du widget : le programme se redessine.

Toutes les touches vont au shell (Ctrl+C, Ctrl+Z, Tab…), même celles qui ont
un raccourci ailleurs dans l'onglet.
"""
from __future__ import annotations

import math
import re

from PySide6.QtCore import QEvent, QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QGuiApplication, QKeySequence, QPainter
from PySide6.QtWidgets import QScrollBar, QWidget

from orvyx.editor.backend.terminal import (
    APP_CURSOR_KEYS, BRACKETED_PASTE, PtySession, TerminalScreen, default_shell,
    project_environment, text_of,
)
from orvyx.editor.ui.common.theme_manager import ThemeManager

#: Touches spéciales → séquences xterm (``None`` : selon le mode des flèches).
_KEYS = {
    Qt.Key.Key_Return: b"\r", Qt.Key.Key_Enter: b"\r", Qt.Key.Key_Backspace: b"\x7f",
    Qt.Key.Key_Tab: b"\t", Qt.Key.Key_Escape: b"\x1b",
    Qt.Key.Key_Insert: b"\x1b[2~", Qt.Key.Key_Delete: b"\x1b[3~",
    Qt.Key.Key_PageUp: b"\x1b[5~", Qt.Key.Key_PageDown: b"\x1b[6~",
    Qt.Key.Key_F1: b"\x1bOP", Qt.Key.Key_F2: b"\x1bOQ", Qt.Key.Key_F3: b"\x1bOR",
    Qt.Key.Key_F4: b"\x1bOS", Qt.Key.Key_F5: b"\x1b[15~", Qt.Key.Key_F6: b"\x1b[17~",
    Qt.Key.Key_F7: b"\x1b[18~", Qt.Key.Key_F8: b"\x1b[19~", Qt.Key.Key_F9: b"\x1b[20~",
    Qt.Key.Key_F10: b"\x1b[21~", Qt.Key.Key_F11: b"\x1b[23~", Qt.Key.Key_F12: b"\x1b[24~",
}
_ARROWS = {Qt.Key.Key_Up: b"A", Qt.Key.Key_Down: b"B", Qt.Key.Key_Right: b"C",
           Qt.Key.Key_Left: b"D", Qt.Key.Key_Home: b"H", Qt.Key.Key_End: b"F"}
_WORD = re.compile(r"[\w./~:@%+=-]")
#: Lignes défilées par cran de molette.
WHEEL_LINES = 3
#: Raccourci qui affiche ou masque le terminal : laissé à l'onglet, même depuis le terminal.
TOGGLE_SHORTCUT = "Ctrl+`"


def key_bytes(key: int, text: str, modifiers, app_cursor: bool = False) -> bytes:
    """Octets envoyés au programme pour une touche (``b""`` : aucun)."""
    mod = Qt.KeyboardModifier
    ctrl, alt, shift = (bool(modifiers & mod.ControlModifier), bool(modifiers & mod.AltModifier),
                        bool(modifiers & mod.ShiftModifier))
    if key in _ARROWS:
        letter = _ARROWS[key]
        code = 1 + (1 if shift else 0) + (2 if alt else 0) + (4 if ctrl else 0)
        if code > 1:
            return b"\x1b[1;%d" % code + letter
        return (b"\x1bO" if app_cursor else b"\x1b[") + letter
    if key == Qt.Key.Key_Backtab:
        return b"\x1b[Z"
    if key in _KEYS:
        data = _KEYS[key]
        return (b"\x1b" + data) if alt and len(data) == 1 else data
    if ctrl and Qt.Key.Key_A <= key <= Qt.Key.Key_Z:
        data = bytes([key - Qt.Key.Key_A + 1])
    elif ctrl and key in (Qt.Key.Key_BracketLeft, Qt.Key.Key_Backslash, Qt.Key.Key_BracketRight):
        data = bytes([{Qt.Key.Key_BracketLeft: 27, Qt.Key.Key_Backslash: 28,
                       Qt.Key.Key_BracketRight: 29}[key]])
    elif ctrl and key in (Qt.Key.Key_Space, Qt.Key.Key_At):
        data = b"\x00"
    elif text:
        data = text.encode("utf-8")
    else:
        return b""
    return b"\x1b" + data if alt else data


class TerminalView(QWidget):
    """Un terminal : un shell dans un pseudo-terminal, affiché et piloté.

    Signals:
        title_changed(str): le programme a changé le titre du terminal.
        finished(int): le shell s'est terminé.
    """

    title_changed = Signal(str)
    finished = Signal(int)

    def __init__(self, cwd=None, argv: list[str] | None = None, parent=None,
                 font_size: int = 0) -> None:
        super().__init__(parent)
        self._font_size = font_size                        # 0 : celle du code
        import pyte
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setAttribute(Qt.WidgetAttribute.WA_InputMethodEnabled)
        self.setCursor(Qt.CursorShape.IBeamCursor)
        self.setMinimumSize(120, 60)
        self.cwd = cwd
        self.screen = TerminalScreen(80, 24)
        self.screen.write_process_input = lambda data: self.session.write(data.encode("utf-8"))
        self._stream = pyte.ByteStream(self.screen)
        self.session = PtySession(self)
        self.session.output.connect(self.feed)
        self.session.finished.connect(self.finished)
        self._scroll = 0                                   # lignes remontées dans l'historique
        self._selection: tuple[tuple[int, int], tuple[int, int]] | None = None
        self._anchor: tuple[int, int] | None = None
        self._title = ""
        self.scrollbar = QScrollBar(Qt.Orientation.Vertical, self)
        self.scrollbar.valueChanged.connect(self._on_scrollbar)
        self._apply_theme()
        ThemeManager.instance().theme_changed.connect(self._apply_theme)
        ThemeManager.instance().fonts_changed.connect(self._apply_theme)
        self._argv = argv or default_shell()

    # --- démarrage ------------------------------------------------------------

    def start(self) -> None:
        """Lance le shell (dans :attr:`cwd`, avec l'environnement virtuel du projet)."""
        if self.session.running:
            return
        rows, columns = self.grid_size()
        self.screen.resize(rows, columns)
        self.session.start(self._argv, self.cwd, project_environment(self.cwd), rows, columns)

    def close_session(self) -> None:
        """Arrête le shell."""
        self.session.terminate()

    def send(self, data: bytes | str) -> None:
        """Envoie des octets (ou du texte) au programme."""
        self.session.write(data.encode("utf-8") if isinstance(data, str) else data)

    def feed(self, data: bytes) -> None:
        """Le programme a écrit ``data`` : met l'écran à jour."""
        before = len(self.screen.history)
        self._stream.feed(data)
        added = len(self.screen.history) - before
        if self._scroll and added > 0:                     # on garde les mêmes lignes en vue
            self._scroll = min(len(self.screen.history), self._scroll + added)
        if self.screen.title != self._title:
            self._title = self.screen.title
            self.title_changed.emit(self._title)
        self._sync_scrollbar()
        self.update()

    # --- texte -----------------------------------------------------------------

    def lines_text(self) -> list[str]:
        """Texte de l'écran (sans l'historique), une chaîne par ligne."""
        return [text_of(self.screen.line(y), self.screen.columns) for y in range(self.screen.lines)]

    def all_text(self) -> str:
        """Historique et écran."""
        lines = [text_of(line, self.screen.columns) for line in self.screen.history]
        return "\n".join(lines + self.lines_text()).rstrip()

    def selected_text(self) -> str:
        """Texte sélectionné à la souris."""
        if self._selection is None:
            return ""
        (r0, c0), (r1, c1) = sorted(self._selection)
        out = []
        for row in range(r0, r1 + 1):
            line = self._virtual_line(row)
            start = c0 if row == r0 else 0
            end = c1 if row == r1 else self.screen.columns - 1
            out.append("".join(line[x].data if x in line else " "
                               for x in range(start, end + 1)).rstrip())
        return "\n".join(out)

    def copy(self) -> None:
        """Copie la sélection dans le presse-papiers."""
        text = self.selected_text()
        if text:
            QGuiApplication.clipboard().setText(text)

    def paste(self, text: str | None = None) -> None:
        """Colle ``text`` (ou le presse-papiers) comme si on le tapait."""
        text = QGuiApplication.clipboard().text() if text is None else text
        if not text:
            return
        text = text.replace("\r\n", "\r").replace("\n", "\r")
        if BRACKETED_PASTE in self.screen.mode:
            text = f"\x1b[200~{text}\x1b[201~"
        self._scroll_to_bottom()
        self.send(text)

    # --- taille ----------------------------------------------------------------

    def cell_size(self) -> tuple[float, float]:
        """Largeur et hauteur d'une case, en pixels."""
        return self._cw, self._ch

    def grid_size(self) -> tuple[int, int]:
        """``(lignes, colonnes)`` qui tiennent dans le widget."""
        width = self.width() - self.scrollbar.sizeHint().width() - 4
        return max(2, int(self.height() // self._ch)), max(10, int(width // self._cw))

    def resizeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : la taille du terminal suit celle du widget."""
        bar_w = self.scrollbar.sizeHint().width()
        self.scrollbar.setGeometry(self.width() - bar_w, 0, bar_w, self.height())
        rows, columns = self.grid_size()
        if (rows, columns) != (self.screen.lines, self.screen.columns):
            self.screen.resize(rows, columns)
            self.session.resize(rows, columns)
            self._selection = None
        self._sync_scrollbar()
        super().resizeEvent(event)

    # --- défilement ------------------------------------------------------------

    def _sync_scrollbar(self) -> None:
        total = len(self.screen.history)
        self.scrollbar.blockSignals(True)
        self.scrollbar.setRange(0, total)
        self.scrollbar.setPageStep(self.screen.lines)
        self.scrollbar.setValue(total - self._scroll)
        self.scrollbar.blockSignals(False)

    def _on_scrollbar(self, value: int) -> None:
        self._scroll = len(self.screen.history) - value
        self.update()

    def scroll_lines(self, n: int) -> None:
        """Remonte (``n`` > 0) ou redescend dans l'historique."""
        self._scroll = max(0, min(len(self.screen.history), self._scroll + n))
        self._sync_scrollbar()
        self.update()

    def _scroll_to_bottom(self) -> None:
        if self._scroll:
            self._scroll = 0
            self._sync_scrollbar()
            self.update()

    def wheelEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : la molette fait défiler l'historique (dans ``less`` : des flèches)."""
        steps = event.angleDelta().y() / 120
        if not steps:
            return
        if self.screen.alternate:
            arrow = b"A" if steps > 0 else b"B"
            prefix = b"\x1bO" if APP_CURSOR_KEYS in self.screen.mode else b"\x1b["
            self.send((prefix + arrow) * (WHEEL_LINES * math.ceil(abs(steps))))
        else:
            self.scroll_lines(round(steps * WHEEL_LINES))

    # --- clavier ---------------------------------------------------------------

    def event(self, event) -> bool:
        """Qt : toutes les touches vont au terminal (Tab, Ctrl+Z, Ctrl+S…)."""
        if event.type() == QEvent.Type.ShortcutOverride:
            pressed = QKeySequence(event.keyCombination())
            if pressed.matches(QKeySequence(TOGGLE_SHORTCUT)) != QKeySequence.SequenceMatch.ExactMatch:
                event.accept()
                return True
        if event.type() == QEvent.Type.KeyPress and event.key() in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
            self.keyPressEvent(event)
            return True
        return super().event(event)

    def keyPressEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : copier / coller / défiler, sinon la touche part au programme."""
        mods = event.modifiers()
        ctrl_shift = (mods & Qt.KeyboardModifier.ControlModifier) and (mods & Qt.KeyboardModifier.ShiftModifier)
        if ctrl_shift and event.key() == Qt.Key.Key_C:
            self.copy()
            return
        if ctrl_shift and event.key() == Qt.Key.Key_V:
            self.paste()
            return
        if mods & Qt.KeyboardModifier.ShiftModifier and event.key() in (Qt.Key.Key_PageUp, Qt.Key.Key_PageDown) \
                and not self.screen.alternate:
            page = self.screen.lines - 1
            self.scroll_lines(page if event.key() == Qt.Key.Key_PageUp else -page)
            return
        data = key_bytes(event.key(), event.text(), mods, APP_CURSOR_KEYS in self.screen.mode)
        if data:
            self._selection = None
            self._scroll_to_bottom()
            self.send(data)

    def inputMethodEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : texte composé (accents, méthodes de saisie)."""
        if event.commitString():
            self.send(event.commitString())

    # --- souris ----------------------------------------------------------------

    def _cell_at(self, pos: QPointF) -> tuple[int, int]:
        row = int(pos.y() // self._ch) + len(self.screen.history) - self._scroll
        column = max(0, min(self.screen.columns - 1, int(pos.x() // self._cw)))
        return max(0, row), column

    def mousePressEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : début d'une sélection ; bouton du milieu : colle la sélection."""
        self.setFocus()
        if event.button() == Qt.MouseButton.LeftButton:
            self._anchor = self._cell_at(event.position())
            self._selection = None
            self.update()
        elif event.button() == Qt.MouseButton.MiddleButton:
            self.paste(QGuiApplication.clipboard().text(QGuiApplication.clipboard().Mode.Selection)
                       or self.selected_text())

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : étend la sélection."""
        if self._anchor is not None:
            self._selection = (self._anchor, self._cell_at(event.position()))
            self.update()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : fin de la sélection (copiée dans la sélection X11)."""
        self._anchor = None
        text = self.selected_text()
        if text:
            QGuiApplication.clipboard().setText(text, QGuiApplication.clipboard().Mode.Selection)

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : sélectionne un mot (ou un chemin)."""
        row, column = self._cell_at(event.position())
        line = self._virtual_line(row)
        char = lambda x: line[x].data if x in line else " "    # noqa: E731
        if not _WORD.match(char(column)):
            return
        start = end = column
        while start > 0 and _WORD.match(char(start - 1)):
            start -= 1
        while end < self.screen.columns - 1 and _WORD.match(char(end + 1)):
            end += 1
        self._selection = ((row, start), (row, end))
        self._anchor = None
        self.update()

    # --- dessin ----------------------------------------------------------------

    def _apply_theme(self) -> None:
        t = ThemeManager.instance()
        self._colors = t.terminal_colors()
        font = QFont(t.get_font("code"))
        if self._font_size > 0:
            font.setPointSize(self._font_size)
        font.setStyleHint(QFont.StyleHint.Monospace)
        font.setKerning(False)
        self._font = font
        self._bold = QFont(font)
        self._bold.setBold(True)
        metrics = QFontMetricsF(font)
        self._cw = max(1.0, metrics.horizontalAdvance("M"))
        self._ch = max(1.0, math.ceil(metrics.lineSpacing()))
        self._ascent = metrics.ascent()
        if self.isVisible():
            self._relayout()
        self.update()

    def set_font_size(self, size: int) -> None:
        """Taille du texte (pt) ; 0 : celle de l'éditeur de code."""
        self._font_size = size
        self._apply_theme()

    def _relayout(self) -> None:
        rows, columns = self.grid_size()
        if (rows, columns) != (self.screen.lines, self.screen.columns):
            self.screen.resize(rows, columns)
            self.session.resize(rows, columns)

    def _virtual_line(self, row: int) -> dict:
        history = self.screen.history
        if row < len(history):
            return history[row]
        return self.screen.line(row - len(history))

    def _color(self, name: str, default: str, bold: bool = False) -> QColor:
        if name == "default":
            return self._colors[default]
        if bold and name in self._colors and not name.startswith("bright"):
            name = "bright" + name                        # gras : couleur vive, comme xterm
        if name in self._colors:
            return self._colors[name]
        if len(name) == 6:
            return QColor("#" + name)
        return self._colors[default]

    def _style(self, char) -> tuple:
        fg = self._color(char.fg, "fg", char.bold)
        bg = self._color(char.bg, "bg")
        if char.reverse:
            fg, bg = bg, fg
        return fg, bg, char.bold, char.italics, char.underscore, char.strikethrough

    def paintEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : dessine les lignes visibles, la sélection et le curseur."""
        painter = QPainter(self)
        bg = self._colors["bg"]
        painter.fillRect(self.rect(), bg)
        screen = self.screen
        first = len(screen.history) - self._scroll
        selection = sorted(self._selection) if self._selection else None
        default = screen.default_char
        for y in range(screen.lines):
            row = first + y
            line = self._virtual_line(row)
            top = y * self._ch
            x = 0
            while x < screen.columns:
                style = self._style(line.get(x, default))
                start = x
                text = []
                while x < screen.columns:
                    char = line.get(x, default)
                    if self._style(char) != style:
                        break
                    text.append(char.data or "")
                    x += 1
                self._draw_run(painter, start, x, top, "".join(text), style)
            if selection is not None and selection[0][0] <= row <= selection[1][0]:
                c0 = selection[0][1] if row == selection[0][0] else 0
                c1 = selection[1][1] if row == selection[1][0] else screen.columns - 1
                color = QColor(self._colors["selection"])
                color.setAlpha(150)
                painter.fillRect(QRectF(c0 * self._cw, top, (c1 - c0 + 1) * self._cw, self._ch), color)
        self._draw_cursor(painter, first)
        painter.end()

    def _draw_run(self, painter: QPainter, start: int, end: int, top: float, text: str,
                  style: tuple) -> None:
        fg, bg, bold, italic, underline, strike = style
        rect = QRectF(start * self._cw, top, (end - start) * self._cw, self._ch)
        if bg != self._colors["bg"]:
            painter.fillRect(rect, bg)
        if not text.strip() and not underline:
            return
        font = self._bold if bold else self._font
        if italic or underline or strike:
            font = QFont(font)
            font.setItalic(italic)
            font.setUnderline(underline)
            font.setStrikeOut(strike)
        painter.setFont(font)
        painter.setPen(fg)
        if all(len(c) == 1 and ord(c) < 0x1100 for c in text):
            for i, c in enumerate(text):                  # une case par caractère : pas de dérive
                if c != " " or underline or strike:
                    painter.drawText(QPointF((start + i) * self._cw, top + self._ascent), c)
        else:
            painter.drawText(QPointF(start * self._cw, top + self._ascent), text)

    def _draw_cursor(self, painter: QPainter, first: int) -> None:
        import pyte.modes as mo
        screen = self.screen
        if self._scroll or mo.DECTCEM not in screen.mode:
            return
        cx, cy = screen.cursor.x, screen.cursor.y
        rect = QRectF(cx * self._cw, cy * self._ch, self._cw, self._ch)
        color = self._colors["cursor"]
        if self.hasFocus():
            painter.fillRect(rect, color)
            char = screen.line(cy).get(cx)
            if char is not None and char.data.strip():
                painter.setFont(self._bold if char.bold else self._font)
                painter.setPen(self._colors["bg"])
                painter.drawText(QPointF(rect.x(), rect.y() + self._ascent), char.data)
        else:
            painter.setPen(color)
            painter.drawRect(rect.adjusted(0.5, 0.5, -0.5, -0.5))

    def focusInEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : curseur plein."""
        self.update()
        super().focusInEvent(event)

    def focusOutEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : curseur en cadre."""
        self.update()
        super().focusOutEvent(event)
