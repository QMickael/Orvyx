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
    tm.get_icon("run", "accent")       # QIcon (voir icons.ICONS)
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
from PySide6.QtGui import QColor, QFont, QIcon, QPalette
from PySide6.QtWidgets import QApplication

from orvyx.editor.ui.common.fonts import FONT_ROLES, UI_FONT_SIZES, FontProvider  # noqa: F401
from orvyx.editor.ui.common.icons import IconProvider
from orvyx.editor.ui.common.metrics import SPACING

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
        """Fond sombre ? (luminance du fond principal)."""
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
    "text.secondary":   lambda p: p.subtext1,  # information secondaire qui doit rester lisible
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
    # Encre opaque (blanc sur sombre, noir sur clair) : grilles, survols dont
    # l'opacité varie (zoom…) ; l'appelant fixe l'alpha.
    "canvas.ink":         lambda p: _ink_tuple(p, 255, 255),
    # Pointillés de sélection (« fourmis ») : clair + sombre, lisibles sur tout pixel
    "canvas.ants.light":  lambda p: (255, 255, 255, 200),
    "canvas.ants.dark":   lambda p: (0, 0, 0, 180),
    # Tuile dont l'image est introuvable : magenta, volontairement criard
    "canvas.missing":     lambda p: "#ff00ff",
    # ScenEd : dessinés sur le fond propre à la scène (le canevas les éclaircit
    # ou les assombrit selon ce fond)
    "scene.entity":       lambda p: p.blue,
    "scene.selection":    lambda p: p.primary,
    "scene.collider":     lambda p: p.green,
    "scene.camera":       lambda p: p.orange,

    # ── Graphes de nœuds (LogicEd) ────────────────────────────────────────
    "graph.node.bg":        lambda p: p.surface0,
    "graph.node.border":    lambda p: p.surface2,
    "graph.node.selected":  lambda p: p.primary,
    "graph.node.live":      lambda p: p.yellow,       # nœud qui vient de s'exécuter (jeu lancé)
    "graph.header.event":   lambda p: p.red,
    "graph.header.flow":    lambda p: p.blue,
    "graph.header.action":  lambda p: p.green,
    "graph.header.value":   lambda p: p.magenta,
    "graph.header.text":    lambda p: p.crust if p.is_dark else "#ffffff",  # sur l'en-tête
    "graph.port.exec":      lambda p: p.text,
    "graph.port.value":     lambda p: p.magenta,
    "graph.comment":        lambda p: with_alpha(p.yellow, 0.10),
    "graph.comment.border": lambda p: with_alpha(p.yellow, 0.55),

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
#  THEME MANAGER
# ══════════════════════════════════════════════════════════════════════════════

def contrast(a: QColor, b: QColor) -> float:
    """Rapport de contraste WCAG entre deux couleurs (1 à 21)."""
    def luminance(c: QColor) -> float:
        def channel(v: float) -> float:
            return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4
        return (0.2126 * channel(c.redF()) + 0.7152 * channel(c.greenF())
                + 0.0722 * channel(c.blueF()))
    high, low = sorted((luminance(a), luminance(b)), reverse=True)
    return (high + 0.05) / (low + 0.05)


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

    **Polices** — :attr:`fonts` (:class:`FontProvider`) ; raccourci :meth:`get_font`
    avec un rôle de ``FONT_ROLES`` : ``"ui"``, ``"ui.small"``, ``"ui.bold"``,
    ``"title"``, ``"code"``. :meth:`set_ui_font_size` et :meth:`set_code_font`
    les modifient et émettent :attr:`fonts_changed`.

    **Icônes** — :attr:`icons` (:class:`IconProvider`) ; raccourci :meth:`get_icon`
    avec un nom sémantique de ``ICONS`` (``"file.save"``) ou qtawesome, coloré
    par un rôle.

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
        self.fonts = FontProvider(self)
        self.fonts.changed.connect(self.fonts_changed)
        self.icons = IconProvider(self.get_css)

    @classmethod
    def instance(cls) -> ThemeManager:
        """L'instance partagée (créée au premier appel)."""
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    # ── Thème ─────────────────────────────────────────────────────────────

    @property
    def name(self) -> str:
        """Nom du thème courant (qt_themes, ex. ``"dracula"``)."""
        return self._name

    @property
    def palette(self) -> Palette:
        """Palette du thème courant."""
        return get_palette(self._name)

    @property
    def is_dark(self) -> bool:
        """Le thème courant a-t-il un fond sombre ?"""
        return self.palette.is_dark

    @staticmethod
    def available_themes() -> dict[str, str]:
        """Thèmes disponibles : nom → nom affiché."""
        return dict(THEME_DISPLAY_NAMES)

    def set_theme(self, theme_name: str) -> str:
        """Applique le thème à toute l'application. Renvoie le nom retenu
        (normalisé). Émet :attr:`theme_changed`, même si le thème est inchangé."""
        import qt_themes
        self._name = normalize_theme_name(theme_name)
        app = QApplication.instance()
        if app is not None:
            from orvyx.editor.ui.common.check_box import OrvyxStyle
            if not isinstance(app.style(), OrvyxStyle):     # une fois : Fusion + cases à cocher
                app.setStyle(OrvyxStyle())
            qt_themes.set_theme(self._name, style=None)
            app.setPalette(self.selection_palette(app.palette()))
        self.theme_changed.emit(self._name)
        return self._name

    def check_box_colors(self) -> dict[str, QColor]:
        """Couleurs des cases à cocher : ``box`` (fond), ``edge`` (bord d'une
        case vide, assez contrasté sur le fond : 3:1 au moins), ``accent``
        (case cochée), ``hover`` (cochée et survolée), ``mark`` (coche, la plus
        lisible sur l'accent), ``dim`` (désactivée)."""
        bg = self.get_color("window.bg")
        accent = self.get_color("accent")
        edge = next((self.get_color(r) for r in ("border", "text.dim", "text.secondary")
                     if contrast(self.get_color(r), bg) >= 3.0), self.get_color("text.secondary"))
        mark = max((bg, self.get_color("text"), QColor("#ffffff"), QColor("#000000")),
                   key=lambda c: contrast(c, accent))
        return {"box": self.get_color("surface"), "edge": edge, "accent": accent,
                "hover": accent.lighter(115) if self.is_dark else accent.darker(110),
                "mark": mark, "dim": self.get_color("text.dim")}

    #: Couleurs ANSI (noms de pyte) → couleur de la palette du thème.
    _ANSI = ("black", "red", "green", "brown", "blue", "magenta", "cyan", "white")

    def terminal_colors(self) -> dict[str, QColor]:
        """Couleurs du terminal de CodEd, tirées du thème : ``fg``, ``bg``,
        ``cursor``, ``selection``, et les 16 couleurs ANSI aux noms de ``pyte``
        (``"red"``, ``"brightred"``… ; ``"brown"`` est le jaune). Le noir et le
        blanc suivent le thème (clair ou sombre) pour rester lisibles."""
        p = self.palette
        dark = p.is_dark
        base = {
            "black": p.surface1 if dark else p.subtext1,
            "red": p.red, "green": p.green, "brown": p.yellow, "blue": p.blue,
            "magenta": p.magenta, "cyan": p.cyan,
            "white": p.subtext1 if dark else p.surface2,
        }
        colors: dict[str, QColor] = {}
        for name in self._ANSI:
            normal = QColor(base[name])
            colors[name] = normal
            colors["bright" + name] = normal.lighter(125) if dark else normal.darker(125)
        colors["brightblack"] = QColor(p.overlay1)
        colors["brightwhite"] = QColor(p.text)
        colors.update(fg=self.get_color("text"), bg=self.get_color("window.bg"),
                      cursor=self.get_color("accent"), selection=self.get_color("surface.selected"))
        return colors

    def selection_palette(self, palette: QPalette) -> QPalette:
        """``palette`` avec une sélection lisible dans les listes.

        qt_themes donne à la sélection inactive (liste sans le focus) un fond
        gris mais garde le texte de la sélection active (la couleur du fond de
        la fenêtre) : presque illisible. Elle prend ici le fond
        ``surface.selected`` et la couleur ``text``. Le texte de la sélection
        active est celui qui se lit le mieux sur l'accent : celui du thème,
        ``text`` ou ``window.bg`` (thèmes clairs : du blanc sur bleu clair, sinon)."""
        palette = QPalette(palette)
        role = QPalette.ColorRole
        inactive, active = QPalette.ColorGroup.Inactive, QPalette.ColorGroup.Active
        palette.setColor(inactive, role.Highlight, self.get_color("surface.selected"))
        palette.setColor(inactive, role.HighlightedText, self.get_color("text"))
        accent = palette.color(active, role.Highlight)
        best = max((palette.color(active, role.HighlightedText), self.get_color("text"),
                    self.get_color("window.bg")), key=lambda c: contrast(c, accent))
        palette.setColor(active, role.HighlightedText, best)
        return palette

    # ── Couleurs ──────────────────────────────────────────────────────────

    @staticmethod
    def roles() -> list[str]:
        """Noms de tous les rôles de couleur."""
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
        return self.fonts.get(role)

    def set_ui_font_size(self, size_key: str) -> int:
        """Règle la police d'interface (``"normal"``, ``"big"``, ``"very_big"``)
        et l'applique à l'application. Renvoie la taille en points."""
        return self.fonts.set_ui_size(size_key)

    def set_code_font(self, family: str | None, size: int | None) -> None:
        """Police de l'éditeur de code (réglages CodEd)."""
        self.fonts.set_code_font(family, size)

    # ── Icônes ────────────────────────────────────────────────────────────

    def get_icon(self, name: str, role: str = "text", **options) -> QIcon:
        """Icône ``name`` (``"file.save"`` ou ``"fa5s.play"``) colorée par un rôle.
        ``options`` est transmis à ``qta.icon`` (``scale_factor``, ``rotated``…)."""
        return self.icons.get(name, role, **options)

    # ── Espacements ───────────────────────────────────────────────────────

    @staticmethod
    def get_spacing(key: str = "md") -> int:
        """Espacement standard en pixels (``"xs"``, ``"sm"``, ``"md"``…)."""
        return SPACING[key]
