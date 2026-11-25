"""
orvyx/editor/ui/common/theme_manager.py
═══════════════════════════════════════
Source unique de vérité pour l'apparence de l'éditeur : couleurs, polices,
icônes et espacements.

Les couleurs ne sont jamais désignées par leur valeur ni par le nom du thème,
mais par un **rôle** (``"canvas.bg"``, ``"text.dim"``, ``"accent"``…). Chaque
rôle est calculé à partir de la palette ``qt_themes`` du thème courant : changer
de thème change toutes les couleurs d'un coup, et un thème clair reste lisible.

Usage ::

    from orvyx.editor.ui.common import ThemeManager

    tm = ThemeManager.instance()
    tm.get_color("canvas.bg")          # QColor
    tm.get_css("accent.soft")          # "rgba(189,147,249,0.2)" → feuilles de style
    tm.get_font("code")                # QFont monospace
    tm.get_icon("fa5s.play", "accent") # QIcon qtawesome coloré
    tm.get_spacing("md")               # 8 (px)
    tm.theme_changed.connect(widget.apply_theme)

L'API est documentée dans la docstring de :class:`ThemeManager`. La liste des
rôles disponibles est :data:`ROLES` (ou ``ThemeManager.roles()``).
"""
from __future__ import annotations

from dataclasses import dataclass, fields
from functools import lru_cache
from typing import Callable, Union

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor, QFont, QIcon
from PySide6.QtWidgets import QApplication

# ══════════════════════════════════════════════════════════════════════════════
#  THÈMES DISPONIBLES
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

DEFAULT_THEME = "dracula"

# Anciens noms de thème (avant qt_themes), encore présents dans d'anciennes configs
_LEGACY_THEMES = {"dark": "dracula", "light": "github_light", "auto": "dracula"}


def normalize_theme_name(theme_name: str) -> str:
    """Convertit un nom de thème (ancien ou inconnu) en nom qt_themes valide."""
    theme_name = _LEGACY_THEMES.get(theme_name, theme_name)
    return theme_name if theme_name in THEME_DISPLAY_NAMES else DEFAULT_THEME


# ══════════════════════════════════════════════════════════════════════════════
#  PALETTE (couleurs brutes d'un thème qt_themes)
# ══════════════════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class Palette:
    """Les 21 couleurs d'un thème ``qt_themes``, en ``"#rrggbb"``."""
    primary: str
    secondary: str
    magenta: str
    red: str
    orange: str
    yellow: str
    green: str
    cyan: str
    blue: str
    text: str
    subtext1: str
    subtext0: str
    overlay2: str
    overlay1: str
    overlay0: str
    surface2: str
    surface1: str
    surface0: str
    base: str
    mantle: str
    crust: str

    @property
    def is_dark(self) -> bool:
        return luminance(self.base) < 128


@lru_cache(maxsize=None)
def get_palette(theme_name: str) -> Palette:
    """Palette du thème (nom normalisé au passage)."""
    import qt_themes
    t = qt_themes.get_theme(normalize_theme_name(theme_name))
    return Palette(**{f.name: getattr(t, f.name).name() for f in fields(Palette)})


# ── Petits calculs de couleur ─────────────────────────────────────────────────

def _rgb(hex_color: str) -> tuple[int, int, int]:
    h = hex_color.lstrip("#")
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)


def luminance(hex_color: str) -> float:
    """Luminance perçue, de 0 (noir) à 255 (blanc)."""
    r, g, b = _rgb(hex_color)
    return 0.299 * r + 0.587 * g + 0.114 * b


def shift(hex_color: str, offset: int) -> tuple[int, int, int]:
    """Éclaircit (offset > 0) ou assombrit chaque canal, borné à [0, 255]."""
    return tuple(max(0, min(255, c + offset)) for c in _rgb(hex_color))  # type: ignore[return-value]


def with_alpha(hex_color: str, alpha: float) -> str:
    """``"#rrggbb"`` → ``"rgba(r,g,b,alpha)"`` (alpha entre 0 et 1)."""
    r, g, b = _rgb(hex_color)
    return f"rgba({r},{g},{b},{alpha})"


def _ink(p: Palette, alpha: str) -> str:
    """Blanc translucide sur thème sombre, noir translucide sur thème clair."""
    return f"rgba({'255,255,255' if p.is_dark else '0,0,0'},{alpha})"


def _ink_tuple(p: Palette, dark_alpha: int, light_alpha: int) -> tuple[int, int, int, int]:
    return (255, 255, 255, dark_alpha) if p.is_dark else (0, 0, 0, light_alpha)


# ══════════════════════════════════════════════════════════════════════════════
#  RÔLES DE COULEUR
# ══════════════════════════════════════════════════════════════════════════════

#: Valeur d'un rôle : ``"#rrggbb"``, ``"rgba(r,g,b,a)"`` (a ∈ [0,1]),
#: ``(r, g, b)`` ou ``(r, g, b, a)`` (a ∈ [0,255]).
ColorSpec = Union[str, tuple]

#: Rôle → calcul depuis la palette. Ajouter un rôle ici le rend disponible
#: partout ; ne jamais tester le nom du thème (utiliser ``p.is_dark``).
ROLES: dict[str, Callable[[Palette], ColorSpec]] = {
    # ── Fonds et surfaces ─────────────────────────────────────────────────
    "window.bg":        lambda p: p.base,      # fond principal (éditeur, panneaux)
    "surface":          lambda p: p.mantle,    # barres : outils, état, onglets, gouttière
    "surface.hover":    lambda p: p.surface1,  # survol, ligne courante
    "surface.selected": lambda p: p.surface2,  # sélection, bouton coché
    "border":           lambda p: p.surface2,
    "border.subtle":    lambda p: _ink(p, "0.10"),
    "separator":        lambda p: _ink(p, "0.07"),

    # ── Texte ─────────────────────────────────────────────────────────────
    "text":             lambda p: p.text,
    "text.dim":         lambda p: p.overlay0,  # libellés secondaires, désactivé
    "text.modified":    lambda p: p.yellow,

    # ── Accent et états ───────────────────────────────────────────────────
    "accent":           lambda p: p.primary,
    "accent.soft":      lambda p: with_alpha(p.primary, 0.20),
    "success":          lambda p: p.green,
    "warning":          lambda p: p.yellow,
    "danger":           lambda p: p.red,
    "info":             lambda p: p.blue,

    # ── Canevas (SceneEd, TileMapEd) ──────────────────────────────────────
    "canvas.bg":          lambda p: p.base,
    "canvas.border":      lambda p: p.surface2,
    "canvas.grid":        lambda p: _ink_tuple(p, 18, 20),
    "canvas.grid.accent": lambda p: _ink_tuple(p, 40, 45),

    # ── Canevas pixel (SpritEd) ───────────────────────────────────────────
    "pixel.border":     lambda p: p.overlay0,
    "pixel.grid":       lambda p: _ink_tuple(p, 22, 30),
    "pixel.checker.a":  lambda p: shift(p.surface1, 6),
    "pixel.checker.b":  lambda p: shift(p.surface0, -6),

    # ── Code (CodEd) ──────────────────────────────────────────────────────
    "code.gutter.bg":   lambda p: p.mantle,
    "code.gutter.fg":   lambda p: p.overlay0,
    "syntax.keyword":   lambda p: p.magenta,
    "syntax.builtin":   lambda p: p.cyan,
    "syntax.decorator": lambda p: p.green,
    "syntax.class":     lambda p: p.yellow,
    "syntax.function":  lambda p: p.green,
    "syntax.method":    lambda p: p.cyan,
    "syntax.string":    lambda p: p.yellow,
    "syntax.comment":   lambda p: p.overlay0,
    "syntax.number":    lambda p: p.primary,
    "syntax.self":      lambda p: p.orange,

    # ── Structure du code (panneau Outline) ───────────────────────────────
    "symbol.class":     lambda p: p.primary,
    "symbol.function":  lambda p: p.blue,
    "symbol.method":    lambda p: p.cyan,
    "symbol.async":     lambda p: p.green,
    "symbol.constant":  lambda p: p.yellow,
    "symbol.decorator": lambda p: p.orange,

    # ── Couleurs nommées (étiquettes, calques…) ───────────────────────────
    "palette.red":      lambda p: p.red,
    "palette.orange":   lambda p: p.orange,
    "palette.yellow":   lambda p: p.yellow,
    "palette.green":    lambda p: p.green,
    "palette.cyan":     lambda p: p.cyan,
    "palette.blue":     lambda p: p.blue,
    "palette.magenta":  lambda p: p.magenta,
}


@lru_cache(maxsize=None)
def resolve_roles(theme_name: str) -> dict[str, ColorSpec]:
    """Tous les rôles calculés pour un thème. Ne pas modifier le dict renvoyé."""
    p = get_palette(theme_name)
    return {role: fn(p) for role, fn in ROLES.items()}


def to_qcolor(spec: ColorSpec) -> QColor:
    """Convertit une valeur de rôle en :class:`QColor`."""
    if isinstance(spec, tuple):
        return QColor(*spec)
    if spec.startswith("rgba("):
        r, g, b, a = (float(v) for v in spec[5:-1].split(","))
        return QColor(int(r), int(g), int(b), round(a * 255))
    return QColor(spec)


def to_css(spec: ColorSpec) -> str:
    """Convertit une valeur de rôle en couleur CSS (feuilles de style Qt)."""
    if isinstance(spec, tuple):
        if len(spec) == 3:
            return "#{:02x}{:02x}{:02x}".format(*spec)
        r, g, b, a = spec
        return f"rgba({r},{g},{b},{round(a / 255, 3)})"
    return spec


# ══════════════════════════════════════════════════════════════════════════════
#  POLICES ET ESPACEMENTS
# ══════════════════════════════════════════════════════════════════════════════

#: Taille de la police d'interface (pt) selon le réglage « Taille du texte ».
UI_FONT_SIZES: dict[str, int] = {"normal": 10, "big": 13, "very_big": 16}

#: Espacements standard (px) : marges, écarts entre widgets.
SPACING: dict[str, int] = {"none": 0, "xs": 2, "sm": 4, "md": 8, "lg": 12, "xl": 16}

FONT_ROLES = ("ui", "ui.small", "ui.bold", "title", "code")


# ══════════════════════════════════════════════════════════════════════════════
#  THEME MANAGER
# ══════════════════════════════════════════════════════════════════════════════

class ThemeManager(QObject):
    """Point d'entrée unique de l'apparence de l'éditeur.

    Une seule instance, obtenue par :meth:`instance`.

    **Thème**

    - :attr:`name` : nom ``qt_themes`` du thème courant (ex. ``"nord"``).
    - :attr:`palette` : ses 21 couleurs brutes (:class:`Palette`).
    - :attr:`is_dark` : fond sombre ? (calculé depuis la palette, jamais depuis le nom).
    - :meth:`set_theme` : change de thème, l'applique à Qt et émet :attr:`theme_changed`.
    - :meth:`available_themes` : ``{nom: nom affiché}``.

    **Couleurs** — toujours par rôle (voir :data:`ROLES`, :meth:`roles`) :

    - :meth:`get_color` → :class:`QColor` (peinture : ``QPainter``, ``QPen``…).
    - :meth:`get_css` → chaîne CSS (feuilles de style).

    Un rôle inconnu lève ``KeyError`` : une faute de frappe se voit tout de suite.

    **Polices** — :meth:`get_font` avec un rôle de :data:`FONT_ROLES` :
    ``"ui"``, ``"ui.small"``, ``"ui.bold"``, ``"title"``, ``"code"``.
    :meth:`set_ui_font_size` et :meth:`set_code_font` les modifient et émettent
    :attr:`fonts_changed`.

    **Icônes** — :meth:`get_icon` : icône qtawesome colorée par un rôle.

    **Espacements** — :meth:`get_spacing` avec une clé de :data:`SPACING`.

    **Signaux**

    - ``theme_changed(str)`` : nouveau nom de thème.
    - ``fonts_changed()`` : taille d'interface ou police de code modifiée.
    """

    theme_changed = Signal(str)
    fonts_changed = Signal()

    _instance: ThemeManager | None = None

    def __init__(self, theme_name: str = DEFAULT_THEME):
        super().__init__()
        self._name = normalize_theme_name(theme_name)
        self._ui_font_size = UI_FONT_SIZES["normal"]
        self._code_family = "Monospace"
        self._code_size = 11

    @classmethod
    def instance(cls) -> ThemeManager:
        """L'instance partagée (créée au premier appel)."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    # ── Thème ─────────────────────────────────────────────────────────────

    @property
    def name(self) -> str:
        return self._name

    @property
    def palette(self) -> Palette:
        return get_palette(self._name)

    @property
    def is_dark(self) -> bool:
        return self.palette.is_dark

    @staticmethod
    def available_themes() -> dict[str, str]:
        return dict(THEME_DISPLAY_NAMES)

    def set_theme(self, theme_name: str) -> str:
        """Applique le thème à toute l'application. Renvoie le nom retenu
        (normalisé). Émet :attr:`theme_changed`, même si le thème est inchangé."""
        import qt_themes
        self._name = normalize_theme_name(theme_name)
        if QApplication.instance() is not None:
            qt_themes.set_theme(self._name)
        self.theme_changed.emit(self._name)
        return self._name

    # ── Couleurs ──────────────────────────────────────────────────────────

    @staticmethod
    def roles() -> list[str]:
        return list(ROLES)

    def get_color(self, role: str, theme_name: str | None = None) -> QColor:
        """Couleur d'un rôle pour le thème courant (ou ``theme_name``)."""
        return to_qcolor(resolve_roles(theme_name or self._name)[role])

    def get_css(self, role: str, theme_name: str | None = None) -> str:
        """Couleur d'un rôle au format CSS, pour ``setStyleSheet``."""
        return to_css(resolve_roles(theme_name or self._name)[role])

    # ── Polices ───────────────────────────────────────────────────────────

    def get_font(self, role: str = "ui") -> QFont:
        """Police d'un rôle (une copie : la modifier ne change rien ailleurs)."""
        if role == "code":
            f = QFont(self._code_family, self._code_size)
            f.setStyleHint(QFont.StyleHint.TypeWriter)
            return f
        if role not in FONT_ROLES:
            raise KeyError(role)
        f = QFont(QApplication.font()) if QApplication.instance() else QFont()
        f.setPointSize(self._ui_font_size)
        if role == "ui.small":
            f.setPointSize(max(7, self._ui_font_size - 2))
        elif role == "ui.bold":
            f.setBold(True)
        elif role == "title":
            f.setPointSize(self._ui_font_size + 3)
            f.setBold(True)
        return f

    def set_ui_font_size(self, size_key: str) -> int:
        """Règle la police d'interface (``"normal"``, ``"big"``, ``"very_big"``)
        et l'applique à l'application. Renvoie la taille en points."""
        self._ui_font_size = UI_FONT_SIZES.get(size_key, UI_FONT_SIZES["normal"])
        app = QApplication.instance()
        if app is not None:
            font = app.font()
            font.setPointSize(self._ui_font_size)
            app.setFont(font)
        self.fonts_changed.emit()
        return self._ui_font_size

    def set_code_font(self, family: str, size: int) -> None:
        """Police de l'éditeur de code (réglages CodEd)."""
        self._code_family, self._code_size = family, size
        self.fonts_changed.emit()

    # ── Icônes ────────────────────────────────────────────────────────────

    def get_icon(self, name: str, role: str = "text", **options) -> QIcon:
        """Icône qtawesome (ex. ``"fa5s.play"``) colorée par un rôle.
        ``options`` est transmis à ``qta.icon`` (``scale_factor``, ``rotated``…)."""
        import qtawesome as qta
        return qta.icon(name, color=self.get_css(role), **options)

    # ── Espacements ───────────────────────────────────────────────────────

    @staticmethod
    def get_spacing(key: str = "md") -> int:
        """Espacement standard en pixels (``"xs"``, ``"sm"``, ``"md"``…)."""
        return SPACING[key]
