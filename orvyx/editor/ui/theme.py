from PySide6.QtWidgets import QComboBox, QStyledItemDelegate, QStyle
from PySide6.QtGui import QColor
from PySide6.QtCore import Qt

import qt_themes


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


# ══════════════════════════════════════════════════════════════════════════════
#  GÉNÉRATION DYNAMIQUE DES THÈMES DEPUIS qt_themes
# ══════════════════════════════════════════════════════════════════════════════

THEME_DISPLAY_NAMES: dict[str, str] = {
    "dracula":              "Dracula",
    "nord":                 "Nord",
    "monokai":              "Monokai",
    "one_dark_two":         "One Dark",
    "atom_one":             "Atom One Dark",
    "github_dark":          "GitHub Dark",
    "github_light":         "GitHub Light",
    "catppuccin_latte":     "Catppuccin Latte",
    "catppuccin_frappe":    "Catppuccin Frappé",
    "catppuccin_macchiato": "Catppuccin Macchiato",
    "catppuccin_mocha":     "Catppuccin Mocha",
    "blender":              "Blender",
    "modern_dark":          "Modern Dark",
    "modern_light":         "Modern Light",
}

_DEFAULT_THEME = "dracula"

_THEME_FIELDS = [
    "primary", "secondary", "magenta", "red", "orange", "yellow", "green", "cyan", "blue",
    "text", "subtext1", "subtext0", "overlay2", "overlay1", "overlay0",
    "surface2", "surface1", "surface0", "base", "mantle", "crust",
]


def _color_hex(c) -> str:
    """QColor -> '#rrggbb' (ou renvoie tel quel si c'est déjà une string)."""
    return c.name() if hasattr(c, "name") else str(c)


def _theme_colors(t) -> dict:
    """Convertit un objet Theme de qt_themes (attributs QColor) en dict de hex strings."""
    return {f: _color_hex(getattr(t, f)) for f in _THEME_FIELDS}


def _luminance(hex_color: str) -> float:
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    return 0.299 * r + 0.587 * g + 0.114 * b


def _hex_to_rgb_offset(hex_color: str, offset: int) -> tuple[int, int, int]:
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    clamp = lambda v: max(0, min(255, v + offset))
    return (clamp(r), clamp(g), clamp(b))


def _hex_to_rgba_str(hex_color: str, alpha: float) -> str:
    hex_color = hex_color.lstrip("#")
    r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha})"


def _build_editor_theme(t: dict) -> dict:
    dark = _luminance(t["base"]) < 128
    overlay_rgb = "255,255,255" if dark else "0,0,0"

    return {
        "syntax": {
            "keyword":   t["magenta"],
            "builtin":   t["cyan"],
            "decorator": t["green"],
            "classname": t["yellow"],
            "funcname":  t["green"],
            "method":    t["cyan"],
            "string":    t["yellow"],
            "comment":   t["overlay0"],
            "number":    t["primary"],
            "self_cls":  t["orange"],
        },
        "editor": {
            "bg":            t["base"],
            "fg":            t["text"],
            "selection":     t["surface2"],
            "gutter_bg":     t["mantle"],
            "gutter_fg":     t["overlay0"],
            "gutter_fg_cur": t["text"],
            "gutter_sep":    t["surface2"],
            "line_hl":       t["surface1"],
        },
        "tree": {
            "bg":        t["base"],
            "fg":        t["text"],
            "open_bg":   t["surface2"],
            "open_fg":   t["primary"],
            "hover_bg":  t["surface1"],
            "select_bg": t["surface2"],
            "select_fg": t["text"],
        },
        "tabs": {
            "bar_bg":        t["mantle"],
            "bar_border":    t["surface2"],
            "active_bg":     t["base"],
            "active_border": t["primary"],
            "inactive_bg":   t["mantle"],
            "hover_bg":      t["surface1"],
            "fg":            t["text"],
            "active_fg":     t["text"],
            "modified_fg":   t["yellow"],
            "close_fg":      t["overlay0"],
            "close_hover":   t["red"],
        },
        "status": {
            "bg":     t["mantle"],
            "border": t["surface2"],
            "fg":     t["overlay0"],
            "fg_hi":  t["text"],
            "lsp_ok":    t["green"],
            "lsp_error": t["red"],
        },
        "splitter": {
            "handle": t["surface2"],
            "hover":  t["primary"],
        },
        "placeholder_fg": t["overlay0"],
        "context_menu": {
            "bg":           t["base"],
            "fg":           t["text"],
            "border":       f"rgba({overlay_rgb},0.10)",
            "select_bg":    _hex_to_rgba_str(t["primary"], 0.20),
            "select_fg":    t["primary"],
            "disabled_fg":  t["overlay0"],
            "separator":    f"rgba({overlay_rgb},0.07)",
        },
        "app": {
            "bg":          t["base"],
            "surface":     t["mantle"],
            "surface_alt": t["surface1"],
            "border":      t["surface2"],
            "hover":       t["surface1"],
            "checked":     t["surface2"],
            "fg":          t["text"],
            "fg_dim":      t["overlay0"],
            "accent":      t["primary"],
        },
        "canvas": {
            "bg":           t["base"],
            "grid":         (255, 255, 255, 18) if dark else (0, 0, 0, 20),
            "grid_accent":  (255, 255, 255, 40) if dark else (0, 0, 0, 45),
            "border":       t["surface2"],
        },
        "palette": {
            "red": t["red"], "orange": t["orange"], "yellow": t["yellow"],
            "green": t["green"], "cyan": t["cyan"], "blue": t["blue"],
            "magenta": t["magenta"],
        },
        "diagnostics": {
            "error":   t["red"],
            "warning": t["yellow"],
            "info":    t["blue"],
        },
    }


def _build_outline_theme(t: dict) -> dict:
    return {
        "bg":           t["base"],
        "fg":           t["text"],
        "fg_dim":       t["overlay0"],
        "class_fg":     t["primary"],
        "function_fg":  t["blue"],
        "method_fg":    t["cyan"],
        "async_fg":     t["green"],
        "constant_fg":  t["yellow"],
        "decorator_fg": t["orange"],
        "select_bg":    t["surface2"],
    }


def _build_sprited_theme(t: dict) -> dict:
    dark = _luminance(t["base"]) < 128
    return {
        "toolbar_bg":     t["mantle"],
        "toolbar_border": t["surface2"],
        "statusbar_bg":   t["mantle"],
        "sep_color":      t["surface2"],
        "label_fg":       t["overlay0"],
        "swatch_border":  t["overlay0"],
        "canvas_bg":      t["base"],
        "canvas_border":  t["overlay0"],
        "checker_a":      _hex_to_rgb_offset(t["surface1"], 6),
        "checker_b":      _hex_to_rgb_offset(t["surface0"], -6),
        "grid_color":     (255, 255, 255, 22) if dark else (0, 0, 0, 30),
    }


def _build_chrome_colors(t: dict) -> dict:
    return {
        "bg":     t["base"],
        "border": t["surface2"],
        "btn_bg": t["surface2"],
        "fg":     t["text"],
        "accent": t["primary"],
    }


EDITOR_THEMES: dict[str, dict] = {}
OUTLINE_THEMES: dict[str, dict] = {}
SPRITED_THEMES: dict[str, dict] = {}
APP_CHROME: dict[str, dict] = {}
_DARK_THEMES: set[str] = set()

for _name in THEME_DISPLAY_NAMES:
    _t = _theme_colors(qt_themes.get_theme(_name))
    if _luminance(_t["base"]) < 128:
        _DARK_THEMES.add(_name)
    EDITOR_THEMES[_name]  = _build_editor_theme(_t)
    OUTLINE_THEMES[_name] = _build_outline_theme(_t)
    SPRITED_THEMES[_name] = _build_sprited_theme(_t)
    APP_CHROME[_name]     = _build_chrome_colors(_t)


def get_editor_theme(theme_name: str) -> dict:
    """Repli sur le thème par défaut si le nom est inconnu."""
    return EDITOR_THEMES.get(theme_name, EDITOR_THEMES[_DEFAULT_THEME])


def get_outline_theme(theme_name: str) -> dict:
    return OUTLINE_THEMES.get(theme_name, OUTLINE_THEMES[_DEFAULT_THEME])


def get_sprited_theme(theme_name: str) -> dict:
    return SPRITED_THEMES.get(theme_name, SPRITED_THEMES[_DEFAULT_THEME])


def get_chrome_colors(theme_name: str) -> dict:
    return APP_CHROME.get(theme_name, APP_CHROME[_DEFAULT_THEME])


def icon_color(theme_name: str) -> str:
    return get_chrome_colors(theme_name)["fg"]


def text_color(theme_name: str) -> str:
    return get_chrome_colors(theme_name)["fg"]

# Anciens noms de thème (avant qt_themes), encore présents dans d'anciennes configs
_LEGACY_THEMES = {"dark": "dracula", "light": "github_light", "auto": "dracula"}


def normalize_theme_name(theme_name: str) -> str:
    """Convertit un nom de thème (ancien ou inconnu) en nom qt_themes valide."""
    theme_name = _LEGACY_THEMES.get(theme_name, theme_name)
    return theme_name if theme_name in THEME_DISPLAY_NAMES else _DEFAULT_THEME


def is_dark_theme(theme_name: str) -> bool:
    """True si le fond du thème est sombre (calculé depuis la palette)."""
    return normalize_theme_name(theme_name) in _DARK_THEMES
