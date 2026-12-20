"""
orvyx/editor/backend/settings.py
════════════════════════════════
Réglages de l'éditeur : un schéma typé, un fichier JSON, un signal.

    settings = app.settings
    settings.get("coded.font_size")              # 11
    settings.set("ui.theme", "nord")             # validé, enregistré, signal émis
    settings.update({"ui.language": "fr", "ui.font_size": "big"})   # une écriture
    settings.changed.connect(lambda key, value: ...)

Chaque réglage est déclaré une seule fois dans le schéma (clé, valeur par
défaut, contraintes, et pour ceux de la fenêtre des préférences : section,
libellé, type de champ). La fenêtre des préférences se construit d'après lui
(voir :data:`SECTIONS` et :class:`Setting`). Une clé inconnue lève ``KeyError`` ; une valeur
invalide lève ``ValueError`` à l'écriture, et est remplacée par la valeur par
défaut à la lecture du fichier (fichier édité à la main, ancienne version…).

Fichier : ``settings.json`` dans le dossier de configuration utilisateur
(voir ``paths.py``). Les clés inconnues du fichier sont conservées telles
quelles, et les anciens noms (avant la version 2) sont migrés.
"""
from __future__ import annotations

import copy
import json
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from PySide6.QtCore import QObject, Signal

from orvyx.core.fileio import atomic_write_json
from orvyx.editor.backend import paths

log = logging.getLogger(__name__)

FORMAT_VERSION = 4

#: Nombre maximal de projets récents conservés.
MAX_RECENT_PROJECTS = 20

# ══════════════════════════════════════════════════════════════════════════════
#  SCHÉMA
# ══════════════════════════════════════════════════════════════════════════════


def QT_TRANSLATE_NOOP(context: str, text: str) -> str:  # noqa: N802 — marqueur pour lupdate
    """Marque ``text`` pour la traduction (faite par la fenêtre des préférences)."""
    return text


#: Sections de la fenêtre des préférences, dans l'ordre : identifiant → titre.
SECTIONS: dict[str, str] = {
    "general":   QT_TRANSLATE_NOOP("Settings", "General"),
    "interface": QT_TRANSLATE_NOOP("Settings", "Interface"),
    "run":       QT_TRANSLATE_NOOP("Settings", "Running the game"),
    "scened":    QT_TRANSLATE_NOOP("Settings", "ScenEd"),
    "tilemaped": QT_TRANSLATE_NOOP("Settings", "TileMapEd"),
    "sprited":   QT_TRANSLATE_NOOP("Settings", "SpritEd"),
    "coded":     QT_TRANSLATE_NOOP("Settings", "CodEd"),
    "keys":      QT_TRANSLATE_NOOP("Settings", "Keyboard shortcuts"),   # page à part (keys.custom)
}


@dataclass(frozen=True)
class Setting:
    """Déclaration d'un réglage.

    Args:
        default: valeur par défaut ; son type est le type attendu.
        choices: valeurs autorisées (liste fermée), ou ``None``.
        minimum: borne inférieure pour un entier, ou ``None``.
        maximum: borne supérieure pour un entier, ou ``None``.
        normalize: transformation appliquée avant validation (ex. ancien nom
            de thème → nom actuel).
        check: validation supplémentaire (renvoie ``False`` si la valeur
            est refusée), ou ``None``.
        doc: description courte.
        section: section de la fenêtre des préférences (:data:`SECTIONS`) ;
            ``""`` : réglage interne, absent de la fenêtre.
        label: libellé dans la fenêtre (anglais, traduit dans le contexte
            ``Settings``).
        kind: champ particulier : ``"font"`` (police), ``"color"`` (couleur,
            ``""`` = automatique), ``"dir"`` (dossier), ``"shell"`` ;
            ``""`` : déduit de la valeur par défaut (case à cocher, liste
            si ``choices``, nombre sinon).
        labels: libellés des ``choices``, dans le même ordre (sinon la
            valeur elle-même).
        suffix: unité affichée après un nombre (`` px``, `` min``).
        requires: réglage booléen dont dépend celui-ci (champ grisé quand il
            est faux).
        tooltip: explication en infobulle (anglais).
    """
    default: Any
    choices: tuple | None = None
    minimum: int | None = None
    maximum: int | None = None
    normalize: Callable[[Any], Any] | None = None
    check: Callable[[Any], bool] | None = None
    doc: str = ""
    section: str = ""
    label: str = ""
    kind: str = ""
    labels: tuple[str, ...] | None = None
    suffix: str = ""
    requires: str = ""
    tooltip: str = ""

    def validate(self, key: str, value: Any) -> Any:
        """Renvoie la valeur validée (normalisée) ou lève ``ValueError``."""
        if self.normalize is not None:
            value = self.normalize(value)
        expected = type(self.default)
        # bool est un int en Python : on refuse True pour un entier et 1 pour un bool
        if type(value) is not expected and not (expected is float and type(value) is int):
            raise ValueError(f"{key} : {expected.__name__} attendu, reçu {value!r}")
        if self.choices is not None and value not in self.choices:
            raise ValueError(f"{key} : {value!r} n'est pas parmi {self.choices}")
        if self.minimum is not None and value < self.minimum:
            raise ValueError(f"{key} : {value!r} < {self.minimum}")
        if self.maximum is not None and value > self.maximum:
            raise ValueError(f"{key} : {value!r} > {self.maximum}")
        if self.check is not None and not self.check(value):
            raise ValueError(f"{key} : valeur invalide {value!r}")
        return value


def _theme_names() -> tuple[str, ...]:
    from orvyx.editor.ui.common.theme_manager import THEME_DISPLAY_NAMES
    return tuple(THEME_DISPLAY_NAMES)


def _normalize_theme(name: Any) -> Any:
    from orvyx.editor.ui.common.theme_manager import normalize_theme_name
    return normalize_theme_name(name) if isinstance(name, str) else name


def _languages() -> tuple[str, ...]:
    from orvyx.editor.i18n.language import LANGUAGES
    return tuple(LANGUAGES)


#: Variables d'environnement qui donnent la langue (POSIX, par priorité).
LANGUAGE_VARIABLES = ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")


def system_language() -> str:
    """Langue du système si l'éditeur la propose, sinon l'anglais.

    Sous Linux, les variables :data:`LANGUAGE_VARIABLES` (``fr_FR.UTF-8``,
    ``de:en``…) ; ailleurs, ou si elles sont vides, la langue de Qt.
    """
    import os

    supported = _languages()
    candidates: list[str] = []
    for name in LANGUAGE_VARIABLES:
        candidates += [v for v in os.environ.get(name, "").split(":") if v]
    if not candidates:
        try:
            from PySide6.QtCore import QLocale
            candidates = list(QLocale.system().uiLanguages())
        except Exception:  # noqa: BLE001 — Qt sans locale : l'anglais
            candidates = []
    for value in candidates:
        if value in ("C", "POSIX") or value.startswith(("C.", "POSIX.")):
            continue
        code = value.replace("-", "_").split("_")[0].split(".")[0].lower()
        if code in supported:
            return code
    return "en"


def _language_labels() -> tuple[str, ...]:
    from orvyx.editor.i18n.language import LANGUAGES
    return tuple(LANGUAGES.values())


def _theme_labels() -> tuple[str, ...]:
    from orvyx.editor.ui.common.theme_manager import THEME_DISPLAY_NAMES
    return tuple(THEME_DISPLAY_NAMES.values())


def _font_sizes() -> tuple[str, ...]:
    from orvyx.editor.ui.common.fonts import UI_FONT_SIZES
    return tuple(UI_FONT_SIZES)


def _normalize_recent(value: Any) -> Any:
    """Liste de projets récents : garde les entrées bien formées, sans doublon."""
    if not isinstance(value, list):
        return value
    out, seen = [], set()
    for entry in value:
        if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
            continue
        if not entry["path"] or entry["path"] in seen:
            continue
        seen.add(entry["path"])
        name, opened = entry.get("name", ""), entry.get("opened", "")
        out.append({"path":   entry["path"],
                    "name":   name if isinstance(name, str) else "",
                    "opened": opened if isinstance(opened, str) else ""})
    return out[:MAX_RECENT_PROJECTS]


def _is_color_or_auto(value: str) -> bool:
    """``""`` (couleur automatique, suit le thème) ou une couleur ``#rrggbb``."""
    from PySide6.QtGui import QColor
    return value == "" or (value.startswith("#") and QColor.isValidColorName(value))


def _normalize_dirs(value: Any) -> Any:
    """Dictionnaire ``type de fichier → dernier dossier`` : garde les paires de textes."""
    if not isinstance(value, dict):
        return value
    return {k: v for k, v in value.items() if isinstance(k, str) and isinstance(v, str) and v}


def _normalize_shortcuts(value: Any) -> Any:
    """Dictionnaire ``action → raccourci`` : garde les paires de textes (``""`` : aucun raccourci)."""
    if not isinstance(value, dict):
        return value
    return {k: v for k, v in value.items() if isinstance(k, str) and k and isinstance(v, str)}


#: Échelles de l'interface (réglage ``ui.scale``) ; « auto » : celle du système.
UI_SCALES = ("auto", "1", "1.25", "1.5", "1.75", "2")


#: Vitesse du zoom à la molette (réglage ``editor.wheel_zoom``) → facteur par cran.
WHEEL_ZOOM = {"slow": 1.07, "normal": 1.15, "fast": 1.3}


def _build_schema() -> dict[str, Setting]:
    return {
        # ── Général ───────────────────────────────────────────────────────
        "project.dir":           Setting("", kind="dir", section="general",
                                         label=QT_TRANSLATE_NOOP("Settings", "Projects folder"),
                                         tooltip=QT_TRANSLATE_NOOP("Settings", "Where new projects and copied examples "
                                                               "are proposed"),
                                         doc="Dossier des projets (lanceur)"),
        "ui.show_launcher":      Setting(True, section="general",
                                         label=QT_TRANSLATE_NOOP("Settings", "Show the project launcher at startup"),
                                         doc="Afficher le lanceur de projets au démarrage"),
        "project.autosave":      Setting(False, section="general",
                                         label=QT_TRANSLATE_NOOP("Settings", "Save automatically"),
                                         tooltip=QT_TRANSLATE_NOOP("Settings", "Saves the modified documents that "
                                                               "already have a file"),
                                         doc="Sauvegarde automatique"),
        "project.autosave_min":  Setting(5, minimum=1, maximum=60, section="general",
                                         label=QT_TRANSLATE_NOOP("Settings", "Every"), suffix=" min",
                                         requires="project.autosave",
                                         doc="Intervalle de sauvegarde, minutes"),
        "editor.confirm_delete": Setting(False, section="general",
                                         label=QT_TRANSLATE_NOOP("Settings", "Ask before deleting entities and layers"),
                                         doc="Confirmer les suppressions (annulables)"),
        "editor.wheel_zoom":     Setting("normal", choices=tuple(WHEEL_ZOOM), section="general",
                                         labels=(QT_TRANSLATE_NOOP("Settings", "Slow"), QT_TRANSLATE_NOOP("Settings", "Normal"), QT_TRANSLATE_NOOP("Settings", "Fast")),
                                         label=QT_TRANSLATE_NOOP("Settings", "Mouse wheel zoom"),
                                         tooltip=QT_TRANSLATE_NOOP("Settings", "Zoom speed of ScenEd and TileMapEd"),
                                         doc="Vitesse du zoom à la molette"),
        "project.recent":        Setting([], normalize=_normalize_recent,
                                         doc="Projets récents : [{path, name, opened}], "
                                             "le plus récent d'abord"),

        # ── Interface ─────────────────────────────────────────────────────
        "ui.language":   Setting(system_language(), choices=_languages(), labels=_language_labels(),
                                 section="interface", label=QT_TRANSLATE_NOOP("Settings", "Language"),
                                 doc="Langue de l'interface (par défaut : celle du système)"),
        "ui.theme":      Setting("dracula", choices=_theme_names(), labels=_theme_labels(),
                                 normalize=_normalize_theme, section="interface",
                                 label=QT_TRANSLATE_NOOP("Settings", "Theme"), doc="Thème qt_themes"),
        "ui.font_size":  Setting("normal", choices=_font_sizes(),
                                 labels=(QT_TRANSLATE_NOOP("Settings", "Normal"), QT_TRANSLATE_NOOP("Settings", "Large"),
                                         QT_TRANSLATE_NOOP("Settings", "Very Large")),
                                 section="interface", label=QT_TRANSLATE_NOOP("Settings", "Font Size"),
                                 doc="Taille du texte"),
        "ui.scale":      Setting("auto", choices=UI_SCALES,
                                 labels=(QT_TRANSLATE_NOOP("Settings", "Automatic"),
                                         "100 %", "125 %", "150 %", "175 %", "200 %"),
                                 section="interface", label=QT_TRANSLATE_NOOP("Settings", "Interface scale"),
                                 tooltip=QT_TRANSLATE_NOOP(
                                     "Settings", "For high-density screens; applied at the next launch"),
                                 doc="Échelle de l'interface (QT_SCALE_FACTOR) ; au prochain lancement"),

        # ── Lancer le jeu ─────────────────────────────────────────────────
        "run.save_before":  Setting("always", choices=("always", "ask", "never"),
                                    labels=(QT_TRANSLATE_NOOP("Settings", "Save everything"),
                                            QT_TRANSLATE_NOOP("Settings", "Ask"),
                                            QT_TRANSLATE_NOOP("Settings", "Do not save")),
                                    section="run", label=QT_TRANSLATE_NOOP("Settings", "Before running"),
                                    tooltip=QT_TRANSLATE_NOOP("Settings", "The game reads the files: unsaved "
                                                          "changes are not in it"),
                                    doc="Enregistrer avant de lancer le jeu"),
        "run.check_first":  Setting(False, section="run",
                                    label=QT_TRANSLATE_NOOP("Settings", "Check the project before running"),
                                    tooltip=QT_TRANSLATE_NOOP("Settings", "If an error is found, the problems are "
                                                          "shown instead"),
                                    doc="Vérifier le projet avant de lancer"),
        "run.open_console": Setting(False, section="run",
                                    label=QT_TRANSLATE_NOOP("Settings", "Show the console when the game starts"),
                                    doc="Montrer la console au lancement"),
        "run.window_scale": Setting(1, choices=(1, 2, 3, 4), labels=("× 1", "× 2", "× 3", "× 4"),
                                    section="run", label=QT_TRANSLATE_NOOP("Settings", "Game window size"),
                                    tooltip=QT_TRANSLATE_NOOP("Settings", "The window is enlarged, the pixels stay "
                                                          "sharp; the game itself keeps its size"),
                                    doc="Agrandissement de la fenêtre du jeu"),

        # ── ScenEd ────────────────────────────────────────────────────────
        "scened.show_grid":      Setting(True, section="scened", label=QT_TRANSLATE_NOOP("Settings", "Show the grid"),
                                         doc="Grille de la vue"),
        "scened.grid_size":      Setting(32, minimum=4, maximum=256, suffix=" px", section="scened",
                                         label=QT_TRANSLATE_NOOP("Settings", "Grid step"), requires="scened.show_grid",
                                         tooltip=QT_TRANSLATE_NOOP("Settings", "Also the step of the magnet"),
                                         doc="Pas de la grille et de l'aimant"),
        "scened.grid_color":     Setting("", check=_is_color_or_auto, kind="color", section="scened",
                                         label=QT_TRANSLATE_NOOP("Settings", "Grid color"), requires="scened.show_grid",
                                         doc="Couleur de la grille ; \"\" = automatique"),
        "scened.snap":           Setting(False, section="scened", label=QT_TRANSLATE_NOOP("Settings", "Snap to the grid"),
                                         doc="Aimant : déplacements calés sur la grille"),
        "scened.show_colliders": Setting(True, section="scened", label=QT_TRANSLATE_NOOP("Settings", "Show colliders"),
                                         doc="Afficher les colliders"),
        "scened.show_cameras":   Setting(True, section="scened", label=QT_TRANSLATE_NOOP("Settings", "Show cameras"),
                                         doc="Afficher le cadre des caméras"),
        "scened.show_all_names": Setting(True, section="scened", label=QT_TRANSLATE_NOOP("Settings", "Show all names"),
                                         tooltip=QT_TRANSLATE_NOOP("Settings", "Otherwise: the hovered and selected entities only"),
                                         doc="Nom de chaque entité"),
        "scened.background":     Setting("", check=_is_color_or_auto, kind="color", section="scened",
                                         label=QT_TRANSLATE_NOOP("Settings", "Background around the scene"),
                                         doc="Fond autour de la scène ; \"\" = thème"),

        # ── TileMapEd ─────────────────────────────────────────────────────
        "tilemap.tile_size":     Setting(16, choices=(16, 32, 64), labels=("16 × 16", "32 × 32", "64 × 64"),
                                         section="tilemaped", label=QT_TRANSLATE_NOOP("Settings", "Tile Size"),
                                         tooltip=QT_TRANSLATE_NOOP("Settings", "Tile size of a new map"),
                                         doc="Taille des tuiles d'une nouvelle carte"),
        "tilemap.show_grid":     Setting(True, section="tilemaped", label=QT_TRANSLATE_NOOP("Settings", "Show Grid"),
                                         doc="Afficher la grille"),
        "tilemap.grid_color":    Setting("", check=_is_color_or_auto, kind="color",
                                         section="tilemaped", label=QT_TRANSLATE_NOOP("Settings", "Grid Color"),
                                         requires="tilemap.show_grid",
                                         doc="Couleur de la grille ; \"\" = automatique (thème)"),
        "tilemap.snap":          Setting(True, section="tilemaped",
                                         label=QT_TRANSLATE_NOOP("Settings", "Snap objects to the tile grid"),
                                         doc="Objets calés sur la grille des tuiles"),
        "tilemap.default_tool":  Setting("pencil", choices=("pencil", "eraser", "fill", "select", "stamp"),
                                         labels=(QT_TRANSLATE_NOOP("Settings", "Pencil"), QT_TRANSLATE_NOOP("Settings", "Eraser"), QT_TRANSLATE_NOOP("Settings", "Fill"),
                                                 QT_TRANSLATE_NOOP("Settings", "Select"), QT_TRANSLATE_NOOP("Settings", "Stamp")),
                                         section="tilemaped", label=QT_TRANSLATE_NOOP("Settings", "Tool at startup"),
                                         doc="Outil choisi à l'ouverture"),
        "tilemap.other_layers":  Setting(100, minimum=10, maximum=100, suffix=" %", section="tilemaped",
                                         label=QT_TRANSLATE_NOOP("Settings", "Opacity of the other layers"),
                                         tooltip=QT_TRANSLATE_NOOP("Settings", "Dims the layers other than the one being edited"),
                                         doc="Opacité des calques autres que l'actif"),

        # ── SpritEd ───────────────────────────────────────────────────────
        "sprite.new_width":      Setting(16, minimum=1, maximum=1024, suffix=" px", section="sprited",
                                         label=QT_TRANSLATE_NOOP("Settings", "Width of a new sprite"),
                                         doc="Largeur proposée pour un nouveau sprite"),
        "sprite.new_height":     Setting(16, minimum=1, maximum=1024, suffix=" px", section="sprited",
                                         label=QT_TRANSLATE_NOOP("Settings", "Height of a new sprite"),
                                         doc="Hauteur proposée pour un nouveau sprite"),
        "sprite.open_zoom":      Setting("fit", choices=("fit", "1", "2", "4", "8", "16"),
                                         labels=(QT_TRANSLATE_NOOP("Settings", "Fill the view"), "× 1", "× 2", "× 4", "× 8", "× 16"),
                                         section="sprited", label=QT_TRANSLATE_NOOP("Settings", "Zoom when opening"),
                                         doc="Zoom d'un sprite ouvert"),
        "sprite.pixel_grid":     Setting(True, section="sprited", label=QT_TRANSLATE_NOOP("Settings", "Show the pixel grid"),
                                         tooltip=QT_TRANSLATE_NOOP("Settings", "From × 3 zoom"),
                                         doc="Grille des pixels"),
        "sprite.pixel_grid_color": Setting("", check=_is_color_or_auto, kind="color", section="sprited",
                                           label=QT_TRANSLATE_NOOP("Settings", "Pixel grid color"), requires="sprite.pixel_grid",
                                           doc="Couleur de la grille des pixels"),
        "sprite.checker_size":   Setting(4, minimum=2, maximum=32, suffix=" px", section="sprited",
                                         label=QT_TRANSLATE_NOOP("Settings", "Transparency squares"),
                                         tooltip=QT_TRANSLATE_NOOP("Settings", "Size of the checkerboard behind transparent pixels"),
                                         doc="Taille du damier de transparence"),
        "sprite.checker_light":  Setting("", check=_is_color_or_auto, kind="color", section="sprited",
                                         label=QT_TRANSLATE_NOOP("Settings", "Light squares"), doc="Couleur claire du damier"),
        "sprite.checker_dark":   Setting("", check=_is_color_or_auto, kind="color", section="sprited",
                                         label=QT_TRANSLATE_NOOP("Settings", "Dark squares"), doc="Couleur sombre du damier"),
        "sprite.favorites":      Setting(10, choices=(10, 20, 30, 40), section="sprited",
                                         label=QT_TRANSLATE_NOOP("Settings", "Favorite colors"),
                                         doc="Nombre de cases de couleurs favorites"),

        # ── CodEd ─────────────────────────────────────────────────────────
        "coded.font":             Setting("Monospace", kind="font", section="coded",
                                          label=QT_TRANSLATE_NOOP("Settings", "Font"),
                                          doc="Police de l'éditeur de code"),
        "coded.font_size":        Setting(11, minimum=6, maximum=48, suffix=" pt", section="coded",
                                          label=QT_TRANSLATE_NOOP("Settings", "Font Size"), doc="Taille (pt)"),
        "coded.tab_size":         Setting(4, minimum=1, maximum=8, section="coded",
                                          label=QT_TRANSLATE_NOOP("Settings", "Tab Size"),
                                          doc="Espaces par tabulation"),
        "coded.line_numbers":     Setting(True, section="coded", label=QT_TRANSLATE_NOOP("Settings", "Line Numbers"),
                                          doc="Numéros de ligne"),
        "coded.syntax_highlight": Setting(True, section="coded",
                                          label=QT_TRANSLATE_NOOP("Settings", "Syntax Highlighting"),
                                          doc="Coloration syntaxique"),
        "coded.word_wrap":        Setting(False, section="coded",
                                          label=QT_TRANSLATE_NOOP("Settings", "Wrap long lines"),
                                          doc="Retour à la ligne automatique"),
        "coded.show_whitespace":  Setting(False, section="coded",
                                          label=QT_TRANSLATE_NOOP("Settings", "Show spaces and tabs"),
                                          doc="Espaces et tabulations visibles"),
        "coded.ruler":            Setting(0, minimum=0, maximum=200, section="coded",
                                          label=QT_TRANSLATE_NOOP("Settings", "Ruler column"),
                                          tooltip=QT_TRANSLATE_NOOP("Settings", "0: no ruler"),
                                          doc="Colonne de la règle verticale ; 0 = aucune"),
        "coded.format_on_save":   Setting(True, section="coded",
                                          label=QT_TRANSLATE_NOOP("Settings", "Format Python on save"),
                                          tooltip=QT_TRANSLATE_NOOP("Settings", "With ruff format"),
                                          doc="ruff format à l'enregistrement d'un .py"),
        "coded.pyright":          Setting(True, section="coded",
                                          label=QT_TRANSLATE_NOOP("Settings", "Python analysis (pyright)"),
                                          tooltip=QT_TRANSLATE_NOOP(
                                              "Settings", "Completion, errors and go to definition"),
                                          doc="Serveur pyright (complétion, erreurs, définitions)"),
        "coded.terminal_shell":   Setting("", section="coded",
                                          label=QT_TRANSLATE_NOOP("Settings", "Terminal shell"),
                                          tooltip=QT_TRANSLATE_NOOP(
                                              "Settings", "Program to run; empty: your usual shell"),
                                          doc="Programme du terminal ; \"\" = $SHELL"),
        "coded.terminal_font_size": Setting(0, minimum=0, maximum=48, suffix=" pt", section="coded",
                                            label=QT_TRANSLATE_NOOP("Settings", "Terminal font size"),
                                            tooltip=QT_TRANSLATE_NOOP("Settings", "0: same as the code"),
                                            doc="Taille du texte du terminal ; 0 = celle du code"),

        # ── Fichiers ──────────────────────────────────────────────────────
        "keys.custom":            Setting({}, normalize=_normalize_shortcuts,
                                          doc="Raccourcis clavier changés : action → touches (\"\" = aucun)"),
        "updates.check":          Setting(False, section="general",
                                          label=QT_TRANSLATE_NOOP("Settings", "Check for updates"),
                                          tooltip=QT_TRANSLATE_NOOP(
                                              "Settings", "Once a day, asks PyPI for the latest version of Orvyx"),
                                          doc="Chercher une nouvelle version sur PyPI (une fois par jour)"),
        "updates.last_check":     Setting(0, minimum=0, doc="Dernière recherche de mise à jour (horodatage)"),
        "updates.notified":       Setting("", doc="Dernière version annoncée (pas deux fois la même)"),
        "files.last_dirs":        Setting({}, normalize=_normalize_dirs,
                                          doc="Dernier dossier utilisé, par type de fichier"),
    }


#: Ancien nom de clé (format 1, avant le SettingsManager) → nom actuel.
LEGACY_KEYS: dict[str, str] = {
    "language":               "ui.language",
    "theme":                  "ui.theme",
    "ui_font_size":           "ui.font_size",
    "project_dir":            "project.dir",
    "autosave":               "project.autosave",
    "autosave_interval":      "project.autosave_min",
    "tile_size":              "tilemap.tile_size",
    "show_grid":              "tilemap.show_grid",
    "grid_color":             "tilemap.grid_color",
    "codEd_font":             "coded.font",
    "codEd_font_size":        "coded.font_size",
    "codEd_tab_size":         "coded.tab_size",
    "codEd_line_numbers":     "coded.line_numbers",
    "codEd_syntax_highlight": "coded.syntax_highlight",
}


def _migrate_v3(raw: dict) -> None:
    """Formats 1 et 2 → 3 : la couleur de grille « #444444 » était la valeur
    par défaut imposée, jamais un choix ; elle devient « automatique »."""
    for name in ("grid_color", "tilemap.grid_color"):
        if raw.get(name) == "#444444":
            raw[name] = ""


def _migrate_v4(raw: dict) -> None:
    """Formats 1 à 3 → 4 : la sauvegarde automatique n'existait pas, sa valeur
    (vraie par défaut) n'a jamais été un choix ; elle devient « non »."""
    for name in ("autosave", "project.autosave"):
        raw.pop(name, None)


# ══════════════════════════════════════════════════════════════════════════════
#  MANAGER
# ══════════════════════════════════════════════════════════════════════════════

class SettingsManager(QObject):
    """Réglages validés, persistés, observables.

    Args:
        path: fichier JSON ; par défaut ``paths.SETTINGS_FILE`` (lu à la
            création, pour que les tests puissent le rediriger).

    Signal ``changed(key, value)`` : émis pour chaque réglage dont la valeur
    change réellement.
    """

    changed = Signal(str, object)

    def __init__(self, path: Path | str | None = None, parent: QObject | None = None):
        super().__init__(parent)
        self.path = Path(path) if path is not None else paths.SETTINGS_FILE
        self.schema = _build_schema()
        self._values: dict[str, Any] = {k: copy.deepcopy(s.default)
                                        for k, s in self.schema.items()}
        self._extra: dict[str, Any] = {}       # clés inconnues du fichier, conservées
        self.load()

    # ── Lecture / écriture des valeurs ────────────────────────────────────

    def get(self, key: str) -> Any:
        """Valeur du réglage (une copie pour les listes et dictionnaires :
        la modifier ne change pas le réglage, il faut passer par :meth:`set`)."""
        return copy.deepcopy(self._values[key])  # KeyError si clé inconnue

    def default(self, key: str) -> Any:
        """Valeur par défaut du réglage ``key`` (copie)."""
        return copy.deepcopy(self.schema[key].default)

    def keys(self) -> list[str]:
        """Noms de tous les réglages connus."""
        return list(self.schema)

    def as_dict(self) -> dict[str, Any]:
        """Copie de toutes les valeurs courantes."""
        return copy.deepcopy(self._values)

    def set(self, key: str, value: Any, *, save: bool = True) -> None:
        """Valide et change un réglage ; enregistre et émet ``changed`` si la valeur change."""
        self.update({key: value}, save=save)

    def update(self, values: dict[str, Any], *, save: bool = True) -> list[str]:
        """Change plusieurs réglages d'un coup (une seule écriture du fichier).

        Tout est validé **avant** de modifier quoi que ce soit : une valeur
        invalide lève ``ValueError`` et aucun réglage n'est changé.
        Renvoie les clés effectivement modifiées.
        """
        validated = {key: self.schema[key].validate(key, copy.deepcopy(value))
                     for key, value in values.items()}
        modified = [k for k, v in validated.items() if self._values[k] != v]
        for key in modified:
            self._values[key] = validated[key]
        if modified and save:
            self.save()
        for key in modified:
            self.changed.emit(key, copy.deepcopy(self._values[key]))
        return modified

    def reset(self, key: str) -> None:
        """Remet le réglage ``key`` à sa valeur par défaut (émet ``changed`` si elle change)."""
        self.set(key, self.schema[key].default)

    # ── Fichier ───────────────────────────────────────────────────────────

    def load(self) -> None:
        """(Re)lit le fichier. Valeurs absentes ou invalides → valeur par défaut."""
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return
        except (OSError, json.JSONDecodeError) as e:
            log.warning("Réglages illisibles (%s) : valeurs par défaut", e)
            return
        if not isinstance(raw, dict):
            return
        version = raw.pop("version", 1)
        if not isinstance(version, int) or version < 3:
            _migrate_v3(raw)
        if not isinstance(version, int) or version < 4:
            _migrate_v4(raw)
        self._extra = {}
        for name, value in raw.items():
            key = LEGACY_KEYS.get(name, name)
            if key not in self.schema:
                self._extra[name] = value
                continue
            try:
                self._values[key] = self.schema[key].validate(key, value)
            except ValueError as e:
                log.warning("Réglage ignoré : %s", e)

    def save(self) -> None:
        """Écrit le fichier de façon atomique (fichier temporaire puis renommage)."""
        data = {"version": FORMAT_VERSION, **self._extra, **self._values}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(self.path, data)
