"""Ancienne API de thème (dictionnaires par éditeur), gardée pour la compatibilité.

Les dictionnaires ne contiennent plus de couleurs : chaque clé pointe vers un
rôle du ``ThemeManager``. Plus aucun code de l'éditeur ne l'utilise ; le
nouveau code passe directement par ``ThemeManager``.
"""

# ══════════════════════════════════════════════════════════════════════════════
#  ANCIENNE API (dictionnaires par éditeur)
# ══════════════════════════════════════════════════════════════════════════════
#
# Ces dictionnaires ne contiennent aucune couleur : chaque clé pointe vers un
# rôle du ThemeManager, qui reste la seule source de vérité.

from orvyx.editor.ui.common.theme_manager import (
    THEME_DISPLAY_NAMES,
    ThemeManager,
    normalize_theme_name,
    resolve_roles,
)

__all__ = [
    "THEME_DISPLAY_NAMES", "normalize_theme_name", "is_dark_theme",
    "get_editor_theme", "get_outline_theme", "get_sprited_theme", "get_chrome_colors",
    "icon_color", "text_color", "ThemeManager",
]

_EDITOR_ROLES = {
    "syntax": {
        "keyword": "syntax.keyword", "builtin": "syntax.builtin",
        "decorator": "syntax.decorator", "classname": "syntax.class",
        "funcname": "syntax.function", "method": "syntax.method",
        "string": "syntax.string", "comment": "syntax.comment",
        "number": "syntax.number", "self_cls": "syntax.self",
    },
    "editor": {
        "bg": "window.bg", "fg": "text", "selection": "surface.selected",
        "gutter_bg": "code.gutter.bg", "gutter_fg": "code.gutter.fg",
        "gutter_fg_cur": "text", "gutter_sep": "border", "line_hl": "surface.hover",
    },
    "tree": {
        "bg": "window.bg", "fg": "text", "open_bg": "surface.selected",
        "open_fg": "accent", "hover_bg": "surface.hover",
        "select_bg": "surface.selected", "select_fg": "text",
    },
    "tabs": {
        "bar_bg": "surface", "bar_border": "border", "active_bg": "window.bg",
        "active_border": "accent", "inactive_bg": "surface", "hover_bg": "surface.hover",
        "fg": "text", "active_fg": "text", "modified_fg": "text.modified",
        "close_fg": "text.dim", "close_hover": "danger",
    },
    "status": {
        "bg": "surface", "border": "border", "fg": "text.dim", "fg_hi": "text",
        "lsp_ok": "success", "lsp_error": "danger",
    },
    "splitter": {"handle": "border", "hover": "accent"},
    "placeholder_fg": "text.dim",
    "context_menu": {
        "bg": "window.bg", "fg": "text", "border": "border.subtle",
        "select_bg": "accent.soft", "select_fg": "accent",
        "disabled_fg": "text.dim", "separator": "separator",
    },
    "app": {
        "bg": "window.bg", "surface": "surface", "surface_alt": "surface.hover",
        "border": "border", "hover": "surface.hover", "checked": "surface.selected",
        "fg": "text", "fg_dim": "text.dim", "accent": "accent",
    },
    "canvas": {
        "bg": "canvas.bg", "grid": "canvas.grid",
        "grid_accent": "canvas.grid.accent", "border": "canvas.border",
    },
    "palette": {c: f"palette.{c}" for c in
                ("red", "orange", "yellow", "green", "cyan", "blue", "magenta")},
    "diagnostics": {"error": "danger", "warning": "warning", "info": "info"},
}

_OUTLINE_ROLES = {
    "bg": "window.bg", "fg": "text", "fg_dim": "text.dim",
    "class_fg": "symbol.class", "function_fg": "symbol.function",
    "method_fg": "symbol.method", "async_fg": "symbol.async",
    "constant_fg": "symbol.constant", "decorator_fg": "symbol.decorator",
    "select_bg": "surface.selected",
}

_SPRITED_ROLES = {
    "toolbar_bg": "surface", "toolbar_border": "border", "statusbar_bg": "surface",
    "sep_color": "border", "label_fg": "text.dim", "swatch_border": "text.dim",
    "canvas_bg": "window.bg", "canvas_border": "pixel.border",
    "checker_a": "pixel.checker.a", "checker_b": "pixel.checker.b",
    "grid_color": "pixel.grid",
}

_CHROME_ROLES = {
    "bg": "window.bg", "border": "border", "btn_bg": "surface.selected",
    "fg": "text", "accent": "accent",
}


def _fill(mapping: dict, roles: dict) -> dict:
    return {k: _fill(v, roles) if isinstance(v, dict) else roles[v]
            for k, v in mapping.items()}


def _theme_dict(mapping: dict, theme_name: str) -> dict:
    return _fill(mapping, resolve_roles(normalize_theme_name(theme_name)))


def get_editor_theme(theme_name: str) -> dict:
    """Repli sur le thème par défaut si le nom est inconnu."""
    return _theme_dict(_EDITOR_ROLES, theme_name)


def get_outline_theme(theme_name: str) -> dict:
    """Couleurs du plan du code (ancienne API) pour ``theme_name``."""
    return _theme_dict(_OUTLINE_ROLES, theme_name)


def get_sprited_theme(theme_name: str) -> dict:
    """Couleurs de SpritEd (ancienne API) pour ``theme_name``."""
    return _theme_dict(_SPRITED_ROLES, theme_name)


def get_chrome_colors(theme_name: str) -> dict:
    """Couleurs des barres (ancienne API) pour ``theme_name``."""
    return _theme_dict(_CHROME_ROLES, theme_name)


def icon_color(theme_name: str) -> str:
    """Couleur des icônes (texte) pour ``theme_name``."""
    return get_chrome_colors(theme_name)["fg"]


def text_color(theme_name: str) -> str:
    """Couleur du texte pour ``theme_name``."""
    return get_chrome_colors(theme_name)["fg"]


def is_dark_theme(theme_name: str) -> bool:
    """True si le fond du thème est sombre (calculé depuis la palette)."""
    from orvyx.editor.ui.common.theme_manager import get_palette
    return get_palette(theme_name).is_dark
