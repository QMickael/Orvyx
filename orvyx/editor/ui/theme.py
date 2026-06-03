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


# ══════════════════════════════════════════════════════════════════════════════
#  THÈMES DE L'ÉDITEUR DE CODE
# ══════════════════════════════════════════════════════════════════════════════

EDITOR_THEMES: dict[str, dict] = {
    "dark": {
        "syntax": {
            "keyword":   "#ff79c6",
            "builtin":   "#8be9fd",
            "decorator": "#50fa7b",
            "classname": "#f1fa8c",
            "funcname":  "#50fa7b",
            "method":    "#8be9fd",
            "string":    "#f1fa8c",
            "comment":   "#6272a4",
            "number":    "#bd93f9",
            "self_cls":  "#ffb86c",
        },
        "editor": {
            "bg":            "#1e1e1e",
            "fg":            "#cdd6f4",
            "selection":     "#44475a",
            "gutter_bg":     "#181825",
            "gutter_fg":     "#45475a",
            "gutter_fg_cur": "#cdd6f4",
            "gutter_sep":    "#313244",
            "line_hl":       "#2a2a3d",
        },
        "tree": {
            "bg":       "#1e1e1e",
            "fg":       "#cdd6f4",
            "open_bg":  "#1e3a5f",
            "open_fg":  "#7aa2f7",
            "hover_bg": "#252d3d",
            "select_bg": "#2a3f6f",
            "select_fg": "#ffffff", 
        },
        "tabs": {
            "bar_bg":        "#1e1e1e",
            "bar_border":    "#333333",
            "active_bg":     "#1a1b26",
            "active_border": "#7aa2f7",
            "inactive_bg":   "#1e1e1e",
            "hover_bg":      "#252530",
            "fg":            "#cdd6f4",
            "active_fg":     "#ffffff",
            "modified_fg":   "#e0af68",
            "close_fg":      "#6c7086",
            "close_hover":   "#f38ba8",
        },
        "status": {
            "bg":     "#181825",
            "border": "#313244",
            "fg":     "#6c7086",
            "fg_hi":  "#cdd6f4",
        },
        "splitter": {
            "handle": "#313244",
            "hover":  "#7aa2f7",
        },
        "placeholder_fg": "#6c7086",
    },
    "light": {
        "syntax": {
            "keyword":   "#d73a49",
            "builtin":   "#005cc5",
            "decorator": "#6f42c1",
            "classname": "#e36209",
            "funcname":  "#6f42c1",
            "method":    "#005cc5",
            "string":    "#032f62",
            "comment":   "#6a737d",
            "number":    "#005cc5",
            "self_cls":  "#e36209",
        },
        "editor": {
            "bg":            "#ffffff",
            "fg":            "#24292e",
            "selection":     "#c8d3f5",
            "gutter_bg":     "#f6f8fa",
            "gutter_fg":     "#959da5",
            "gutter_fg_cur": "#24292e",
            "gutter_sep":    "#e1e4e8",
            "line_hl":       "#f1f8ff",
        },
        "tree": {
            "bg":       "#f6f8fa",
            "fg":       "#24292e",
            "open_bg":  "#dbeafe",
            "open_fg":  "#1d4ed8",
            "hover_bg": "#f3f4f6",
            "select_bg": "#c8d3f5",
            "select_fg": "#1d4ed8",
        },
        "tabs": {
            "bar_bg":        "#f6f8fa",
            "bar_border":    "#d0d7de",
            "active_bg":     "#ffffff",
            "active_border": "#1d4ed8",
            "inactive_bg":   "#f6f8fa",
            "hover_bg":      "#eaeef2",
            "fg":            "#57606a",
            "active_fg":     "#24292e",
            "modified_fg":   "#b45309",
            "close_fg":      "#8c959f",
            "close_hover":   "#cf222e",
        },
        "status": {
            "bg":     "#f6f8fa",
            "border": "#d0d7de",
            "fg":     "#8c959f",
            "fg_hi":  "#24292e",
        },
        "splitter": {
            "handle": "#d0d7de",
            "hover":  "#1d4ed8",
        },
        "placeholder_fg": "#8c959f",
    },
}


def get_editor_theme(theme_name: str) -> dict:
    """Retourne le dictionnaire de thème pour l'éditeur de code.
    Repli sur 'dark' si le thème demandé est inconnu."""
    return EDITOR_THEMES.get(theme_name, EDITOR_THEMES["dark"])


# ══════════════════════════════════════════════════════════════════════════════
#  THÈMES DU PANNEAU OUTLINE
# ══════════════════════════════════════════════════════════════════════════════

OUTLINE_THEMES: dict[str, dict] = {
    "dark": {
        "bg":           "#1e1e1e",
        "fg":           "#cdd6f4",
        "fg_dim":       "#6c7086",
        "class_fg":     "#cba6f7",
        "function_fg":  "#89b4fa",
        "method_fg":    "#89dceb",
        "async_fg":     "#a6e3a1",
        "constant_fg":  "#f9e2af",
        "decorator_fg": "#fab387",
        "select_bg":    "#2d2d3f",
    },
    "light": {
        "bg":           "#f6f8fa",
        "fg":           "#24292e",
        "fg_dim":       "#8c959f",
        "class_fg":     "#6f42c1",
        "function_fg":  "#005cc5",
        "method_fg":    "#0550ae",
        "async_fg":     "#22863a",
        "constant_fg":  "#b45309",
        "decorator_fg": "#e36209",
        "select_bg":    "#dbeafe",
    },
}


def get_outline_theme(theme_name: str) -> dict:
    """Retourne le dictionnaire de thème pour l'OutlinePanel.
    Repli sur 'dark' si le thème demandé est inconnu."""
    return OUTLINE_THEMES.get(theme_name, OUTLINE_THEMES["dark"])


# ══════════════════════════════════════════════════════════════════════════════
#  THÈMES DE SPRITED
# ══════════════════════════════════════════════════════════════════════════════

SPRITED_THEMES: dict[str, dict] = {
    "dark": {
        "toolbar_bg":     "#111114",
        "toolbar_border": "#2a2a30",
        "statusbar_bg":   "#111114",
        "sep_color":      "#2a2a30",
        "label_fg":       "#555555",
        "swatch_border":  "#555555",
        "canvas_bg":      "#16161b",
        "canvas_border":  "#50505a",
        "checker_a":      (40, 40, 46),
        "checker_b":      (30, 30, 36),
        "grid_color":     (255, 255, 255, 22),
    },
    "light": {
        "toolbar_bg":     "#e8e8ec",
        "toolbar_border": "#c0c0cc",
        "statusbar_bg":   "#e8e8ec",
        "sep_color":      "#c0c0cc",
        "label_fg":       "#888888",
        "swatch_border":  "#888888",
        "canvas_bg":      "#d0d0d8",
        "canvas_border":  "#9090a0",
        "checker_a":      (200, 200, 210),
        "checker_b":      (180, 180, 190),
        "grid_color":     (0, 0, 0, 30),
    },
}

def get_sprited_theme(theme_name: str) -> dict:
    return SPRITED_THEMES.get(theme_name, SPRITED_THEMES["dark"])