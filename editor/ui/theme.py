from PyQt6.QtWidgets import QComboBox, QStyledItemDelegate, QStyle
from PyQt6.QtGui import QColor
from PyQt6.QtCore import Qt


class _HoverDelegate(QStyledItemDelegate):
    def paint(self, painter, option, index):
        painter.save()

        is_hover    = bool(option.state & QStyle.StateFlag.State_MouseOver)
        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)

        if is_hover:
            painter.fillRect(option.rect, QColor("#3a3a4a"))
        elif is_selected:
            painter.fillRect(option.rect, QColor("#44445a"))
        else:
            painter.fillRect(option.rect, QColor("#2b2b2b"))

        # Accent bar gauche
        if is_hover or is_selected:
            color = QColor("#7070cc") if is_hover else QColor("#9090ee")
            painter.fillRect(option.rect.x(), option.rect.y(),
                             3, option.rect.height(), color)

        # Texte
        text_color = QColor("#ffffff") if (is_hover or is_selected) else QColor("#aaaaaa")
        painter.setPen(text_color)
        painter.drawText(
            option.rect.adjusted(10, 0, 0, 0),
            Qt.AlignmentFlag.AlignVCenter,
            index.data()
        )

        painter.restore()

class ThemedComboBox(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.view().setMouseTracking(True)
        self.view().setItemDelegate(_HoverDelegate(self.view()))

        # Forcer le popup en dessous
    def showPopup(self):
        super().showPopup()
        popup = self.view().window()
        pos = self.mapToGlobal(self.rect().bottomLeft())
        popup.move(pos)

FONT_SIZES = {"normal": 10, "big": 13, "very_big": 16}

def apply_dark_theme(app, font_size_px: int):
    app.setStyleSheet("""
    /* --- Global --- */
    QWidget {
        background-color: #2b2b2b;
        color: #eeeeee;
        font-size: {font_size_px}px;
    }

    /* --- Menu bar --- */
    QMenuBar {
        background-color: #333333;
    }

    QMenuBar::item {
        background: transparent;
        padding: 6px 12px;
    }

    QMenuBar::item:selected {
        background: #44475a;
    }

    /* --- Menus --- */
    QMenu {
        background-color: #2b2b2b;
        border: 1px solid #444;
    }

    QMenu::item:selected {
        background-color: #44475a;
    }

    /* --- Toolbar --- */
    QToolBar {
        background-color: #333333;
        border: none;
        spacing: 6px;
        padding: 4px;
    }

    /* --- Buttons --- */
    QPushButton {
        background-color: #44475a;
        border: none;
        padding: 6px 10px;
        border-radius: 4px;
    }

    QPushButton:hover {
        background-color: #5865f2;
    }

    /* --- Tabs --- */
    QTabWidget::pane {
        border: 1px solid #444;
    }

    QTabBar::tab {
        background: #333;
        padding: 6px 10px;
        margin: 2px;
    }

    QTabBar::tab:selected {
        background: #44475a;
    }

    /* --- Inputs --- */
    QTextEdit, QLineEdit {
        background-color: #1e1e1e;
        border: 1px solid #444;
        padding: 6px;
        color: #ddd;
    }

    /* --- Sidebar (QListWidget) --- */
    QListWidget {
        background-color: #333333;
        border: none;
    }

    QListWidget::item {
        padding: 8px;
    }

    QListWidget::item:selected {
        background-color: #44475a;
        border-left: 3px solid #00aaff;
    }

    QPushButton {
        background: transparent;
        border: 1px solid #444;
        padding: 6px 10px;
        border-radius: 4px;
        text-align: left;
    }

    QPushButton:hover {
        background-color: #44475a;
        border: 1px solid #00aaff;
    }

    QTabWidget::pane{
        border: 1px solid #444;
    }

    QTabBar::tab {
        background: #333;
        color: #ccc;
        padding: 8px;
    }

    QTabBar::tab:selected {
        background: #44475a;
        color: white;
    }
    
    QComboBox {
        padding: 4px 8px;
        border: 1px solid #444;
        border-radius: 4px;
        background-color: #2b2b2b;
        color: #cccccc;
        min-width: 140px;
    }
    QComboBox:hover {
        border-color: #888;
        background-color: #353535;
    }
    QComboBox::drop-down {
        border: none;
        padding-right: 6px;
    }
    QComboBox QAbstractItemView {
        background-color: #2b2b2b;
        color: #cccccc;
        border: 1px solid #555;
        outline: none;
        padding: 2px;
    }
    QComboBox QAbstractItemView::item {
        padding: 5px 8px;
        min-height: 24px;
        border-left: 3px solid transparent;
        border-radius: 3px;
        color: #aaaaaa;
    }
    QComboBox QAbstractItemView::item:hover {
        background-color: #3a3a4a;
        border-left: 3px solid #7070cc;
        color: #ffffff;
    }
    QComboBox QAbstractItemView::item:selected {
        background-color: #44445a;
        border-left: 3px solid #9090ee;
        color: #ffffff;
    }
""")

def apply_light_theme(app, font_size_px: int):
    app.setStyleSheet("""
    /* --- Global --- */
    QWidget {
        background-color: #f0f0f0;
        color: #1e1e1e;
        font-size: {font_size_px}px;
    }
    /* --- Menu bar --- */
    QMenuBar {
        background-color: #e0e0e0;
    }
    QMenuBar::item {
        background: transparent;
        padding: 6px 12px;
    }
    QMenuBar::item:selected {
        background: #c0c0d0;
    }
    /* --- Menus --- */
    QMenu {
        background-color: #f0f0f0;
        border: 1px solid #bbbbbb;
    }
    QMenu::item:selected {
        background-color: #c0c0d0;
    }
    /* --- Buttons --- */
    QPushButton {
        background-color: #dcdcdc;
        border: 1px solid #aaaaaa;
        padding: 6px 10px;
        border-radius: 4px;
        color: #1e1e1e;
    }
    QPushButton:hover {
        background-color: #5865f2;
        color: #ffffff;
        border-color: #5865f2;
    }
    /* --- Tabs --- */
    QTabWidget::pane {
        border: 1px solid #bbbbbb;
    }
    QTabBar::tab {
        background: #dcdcdc;
        color: #333333;
        padding: 8px;
        margin: 2px;
    }
    QTabBar::tab:selected {
        background: #c0c0d0;
        color: #000000;
    }
    /* --- Inputs --- */
    QTextEdit, QLineEdit {
        background-color: #ffffff;
        border: 1px solid #aaaaaa;
        padding: 6px;
        color: #1e1e1e;
    }
    /* --- Sidebar (QListWidget) --- */
    QListWidget {
        background-color: #e0e0e0;
        border: none;
        color: #1e1e1e;
    }
    QListWidget::item {
        padding: 8px;
        color: #1e1e1e;
    }
    QListWidget::item:selected {
        background-color: #c0c0d0;
        border-left: 3px solid #0066cc;
        color: #1e1e1e;
    }
    /* --- ComboBox --- */
    QComboBox {
        padding: 4px 8px;
        border: 1px solid #aaaaaa;
        border-radius: 4px;
        background-color: #ffffff;
        color: #1e1e1e;
        min-width: 140px;
    }
    QComboBox:hover {
        border-color: #555555;
        background-color: #f5f5f5;
    }
    QComboBox::drop-down {
        border: none;
        padding-right: 6px;
    }
    QComboBox QAbstractItemView {
        background-color: #ffffff;
        color: #1e1e1e;
        border: 1px solid #aaaaaa;
        outline: none;
        padding: 2px;
    }
    /* --- CheckBox --- */
    QCheckBox::indicator {
        width: 16px;
        height: 16px;
        border: 2px solid #666666;
        border-radius: 3px;
        background-color: #ffffff;
    }
    QCheckBox::indicator:checked {
        background-color: #0066cc;
        border-color: #0066cc;
        image: url(assets/icons/checkmark.svg);
    }
    QCheckBox::indicator:hover {
        border-color: #0066cc;
    }
""")

def apply_theme(app, theme: str, font_size_key: str = "normal"):
    px = FONT_SIZES.get(font_size_key, 10)
    if theme == "light":
        apply_light_theme(app, font_size_key)
    else:
        apply_dark_theme(app, font_size_key)

def icon_color(theme: str) -> str:
    return "#cccccc" if theme == "dark" else "#333333"

def text_color(theme: str) -> str:
    return "#ffffff" if theme == "dark" else "#1e1e1e"