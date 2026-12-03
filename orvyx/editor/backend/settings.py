"""
orvyx/editor/backend/settings.py
════════════════════════════════
Réglages de l'éditeur : un schéma typé, un fichier JSON, un signal.

    settings = app.settings
    settings.get("coded.font_size")              # 11
    settings.set("ui.theme", "nord")             # validé, enregistré, signal émis
    settings.update({"ui.language": "fr", "ui.font_size": "big"})   # une écriture
    settings.changed.connect(lambda key, value: ...)

Chaque réglage est déclaré une seule fois dans :data:`SCHEMA` (clé, valeur
par défaut, contraintes). Une clé inconnue lève ``KeyError`` ; une valeur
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

FORMAT_VERSION = 3

#: Nombre maximal de projets récents conservés.
MAX_RECENT_PROJECTS = 20

# ══════════════════════════════════════════════════════════════════════════════
#  SCHÉMA
# ══════════════════════════════════════════════════════════════════════════════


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
    """
    default: Any
    choices: tuple | None = None
    minimum: int | None = None
    maximum: int | None = None
    normalize: Callable[[Any], Any] | None = None
    check: Callable[[Any], bool] | None = None
    doc: str = ""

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


def _build_schema() -> dict[str, Setting]:
    return {
        # ── Interface ─────────────────────────────────────────────────────
        "ui.language":   Setting("en", choices=_languages(), doc="Langue de l'interface"),
        "ui.theme":      Setting("dracula", choices=_theme_names(), normalize=_normalize_theme,
                                 doc="Thème qt_themes"),
        "ui.font_size":  Setting("normal", choices=_font_sizes(), doc="Taille du texte"),
        "ui.show_launcher": Setting(True, doc="Afficher le lanceur de projets au démarrage"),

        # ── Projets ───────────────────────────────────────────────────────
        "project.dir":           Setting("", doc="Dossier des projets (lanceur, ticket 2.4)"),
        "project.recent":        Setting([], normalize=_normalize_recent,
                                         doc="Projets récents : [{path, name, opened}], "
                                             "le plus récent d'abord"),
        # Pas encore implémentés : conservés, mais absents du dialogue des réglages
        "project.autosave":      Setting(True, doc="Sauvegarde automatique (à venir)"),
        "project.autosave_min":  Setting(5, minimum=1, maximum=60,
                                         doc="Intervalle de sauvegarde, minutes (à venir)"),

        # ── TileMapEd ─────────────────────────────────────────────────────
        "tilemap.tile_size":     Setting(16, choices=(16, 32, 64),
                                         doc="Taille des tuiles d'une nouvelle carte"),
        "tilemap.show_grid":     Setting(True, doc="Afficher la grille"),
        "tilemap.grid_color":    Setting("", check=_is_color_or_auto,
                                         doc="Couleur de la grille ; \"\" = automatique (thème)"),
        "tilemap.snap":          Setting(True, doc="Objets calés sur la grille des tuiles"),

        # ── CodEd ─────────────────────────────────────────────────────────
        "coded.font":             Setting("Monospace", doc="Police de l'éditeur de code"),
        "coded.font_size":        Setting(11, minimum=6, maximum=48, doc="Taille (pt)"),
        "coded.tab_size":         Setting(4, minimum=1, maximum=8, doc="Espaces par tabulation"),
        "coded.line_numbers":     Setting(True, doc="Numéros de ligne"),
        "coded.syntax_highlight": Setting(True, doc="Coloration syntaxique"),

        # ── Fichiers ──────────────────────────────────────────────────────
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
