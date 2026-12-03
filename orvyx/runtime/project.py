"""Projet vu par le moteur : manifeste ``.orvyx`` et accès aux réglages du jeu."""

from pathlib import Path

from orvyx.core.project import find_project_file, read_project
from orvyx.runtime.paths import game_user_dir, get_base_path, is_frozen


class Project:
    """Projet chargé par le moteur.

    Args:
        root: dossier du projet.
        data: contenu du manifeste ``.orvyx``.
    """
    def __init__(self, root: Path, data: dict):
        self.root = root
        self.data = data

    @classmethod
    def load(cls, path: str) -> "Project":
        # En mode bundlé (PyInstaller), on ignore `path` (souvent ".") et on
        # lit directement depuis le dossier de décompression.
        """Charge le projet du dossier ``path`` (exécutable : dossier embarqué).

        Raises:
            FileNotFoundError: aucun manifeste ``.orvyx`` trouvé.
        """
        source = get_base_path() if is_frozen() else Path(path)
        p = find_project_file(source)
        if p is None:
            raise FileNotFoundError(f"Aucun projet .orvyx trouvé dans {source}")

        data = read_project(p)

        return cls(root=p.parent, data=data)

    # --- accès rapides aux settings ---
    @property
    def engine(self) -> dict:
        """Section ``engine`` du manifeste (taille, fps, plein écran…)."""
        return self.data["engine"]

    @property
    def width(self) -> int:
        """Largeur de la fenêtre du jeu."""
        return self.engine["width"]

    @property
    def height(self) -> int:
        """Hauteur de la fenêtre du jeu."""
        return self.engine["height"]

    @property
    def fps(self) -> int:
        """Images par seconde visées."""
        return self.engine["fps"]

    @property
    def fullscreen(self) -> bool:
        """Le jeu s'ouvre-t-il en plein écran ?"""
        return self.engine["fullscreen"]

    @property
    def render_mode(self) -> str:
        """Filtrage des images : ``"nearest"`` (pixel art net) ou ``"linear"``."""
        return self.engine.get("render_mode", "linear")

    @property
    def title(self) -> str:
        """Titre de la fenêtre du jeu."""
        return self.data.get("title", self.data.get("name", "Orvyx Game"))

    @property
    def gravity_enabled(self) -> bool:
        """La physique applique-t-elle la gravité ?"""
        return self.engine.get("gravity", False)

    @property
    def title_screen(self) -> bool:
        """Le jeu s'ouvre-t-il sur un menu titre ?"""
        return bool(self.engine.get("title_screen", False))

    @property
    def font(self) -> str:
        """Police des textes du jeu (``engine.font``) : nom d'une police du
        système ou fichier .ttf/.otf du projet ; vide : police par défaut."""
        return str(self.engine.get("font") or "")

    @property
    def languages(self) -> list[str]:
        """Langues du jeu (section ``i18n``), la langue par défaut comprise."""
        i18n = self.data.get("i18n") or {}
        codes = [str(c) for c in i18n.get("languages") or [] if c]
        default = str(i18n.get("default") or (codes[0] if codes else "en"))
        return codes if default in codes else [default, *codes]

    @property
    def default_language(self) -> str:
        """Langue dans laquelle le jeu démarre."""
        i18n = self.data.get("i18n") or {}
        return str(i18n.get("default") or self.languages[0])

    @property
    def sounds(self) -> dict[str, str]:
        """Sons de l'interface (``engine.sounds`` : ``menu``, ``confirm``, ``dialog``)."""
        sounds = self.engine.get("sounds") or {}
        return {str(k): str(v) for k, v in sounds.items() if v} if isinstance(sounds, dict) else {}

    @property
    def user_dir(self) -> Path:
        """Dossier des données du joueur (réglages, parties), hors du projet :
        voir :func:`~orvyx.runtime.paths.game_user_dir`."""
        return game_user_dir(str(self.data.get("name") or self.title))

    def scene_path(self, index: int = 0) -> Path:
        """Fichier de la scène ``index`` du manifeste (0 : la première)."""
        return self.root / self.data["scenes"][index]

    def asset_path(self, relative: str) -> Path:
        """Résout un chemin d'asset (ex: 'assets/sprites/player.png')
        qu'on soit en dev ou en mode bundlé."""
        return self.root / relative