"""ScoreManager : le score de la partie et la table des meilleurs scores.

Le **score** est la variable de partie ``score`` (``{score}`` dans un HUD) :

- une entité vaincue rapporte les **points** de sa ``Health`` (réglage
  ``points``) ;
- l'action ``score`` en ajoute (``{"action": "score", "points": 50}``, ou en
  retire avec un nombre négatif) ; ``add`` sur la variable marche aussi ;
- un script : ``engine.score.add(50)``.

La **table des meilleurs scores** (les :data:`MAX_ENTRIES` meilleurs, avec
leur date) est gardée dans ``scores.json``, dans le dossier du joueur
(comme ses réglages), d'une partie et d'un lancement à l'autre. Le score y
entre quand le menu ``defeat`` ou ``victory`` s'ouvre (s'il y a un score), ou
par l'action ``record_score``. Plusieurs tables sont possibles (``board``,
une par mode de jeu ou par niveau) ; ``main`` par défaut.

Variables de partie tenues à jour (pour le HUD et les menus) :

- ``meilleur_score`` : le meilleur de la table, ou le score en cours s'il le
  dépasse (« HI-SCORE » des jeux d'arcade) ;
- ``nouveau_record`` : vrai si le dernier score enregistré bat la table ;
- ``classement`` : sa place dans la table (0 : il n'y est pas entré).

Le menu ``scores`` montre la table ; le menu titre du moteur y mène dès
qu'elle n'est pas vide (test ``has_scores``). Le test ``new_record`` lit
``nouveau_record``.

Publie ``"score.changed"`` (score) et ``"score.recorded"`` (score, place ou
0, table).
"""

from __future__ import annotations

import datetime
import json
import logging
import os
from pathlib import Path

from orvyx.core.scene import EntityData
from orvyx.runtime import roles
from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

#: Variables de partie.
SCORE, BEST, RECORD, RANK = "score", "meilleur_score", "nouveau_record", "classement"
#: Fichier de la table, dans le dossier du joueur.
SCORES_FILE = "scores.json"
#: Version du format du fichier.
VERSION = 1
#: Scores gardés par table.
MAX_ENTRIES = 10
#: Table par défaut.
DEFAULT_BOARD = "main"
#: Menus qui enregistrent le score en s'ouvrant (fin de partie).
RECORDING_MENUS = ("defeat", "victory")


def _number(value) -> int | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return int(value)


class ScoreManager(Manager):
    """Score et meilleurs scores (``engine.score``).

    Attributes:
        enabled: ``False`` : la table n'est ni lue ni écrite (captures d'écran,
            comme les réglages du joueur).
        boards: tables chargées : ``{table: [{"score": n, "date": "AAAA-MM-JJ"}]}``.
        last: dernière entrée enregistrée : ``(table, place)`` (``None`` : aucune).
    """

    name = "score"
    pausable = False

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.enabled = True
        self.boards: dict[str, list[dict]] = {}
        self.last: tuple[str, int] | None = None
        self._loaded = False
        self._seen: int | None = None            # score à la dernière image
        self._recorded: int | None = None        # score déjà enregistré pour cette partie

    # --- cycle de vie -----------------------------------------------------

    def setup(self) -> None:
        """Lit la table, écoute les morts, les menus et les nouvelles parties."""
        preferences = getattr(self.engine, "preferences", None)
        if preferences is not None and not preferences.enabled:
            self.enabled = False
        events = self.engine.events
        events.subscribe("health.dead", self._on_dead)
        events.subscribe("screen.changed", self._on_screen)
        events.subscribe("game.new", lambda *_: self._new_run())
        events.subscribe("game.restart", lambda *_: self._new_run())
        events.subscribe("scene.loaded", lambda *_: self._publish())

    def update(self, dt: float) -> None:
        """Suit le score : ``meilleur_score`` le suit s'il bat la table."""
        game = self._game()
        if game is None:
            return
        score = self.score
        if score != self._seen:
            self._seen = score
            if self._recorded is not None and score != self._recorded:
                self._recorded = None                # le score a bougé : nouvelle entrée
            self.engine.events.emit("score.changed", score)
            if SCORE in game:
                self._publish()

    # --- API --------------------------------------------------------------

    @property
    def score(self) -> int:
        """Score en cours (variable ``score`` ; 0 sans)."""
        game = self._game()
        value = _number(game.get(SCORE)) if game is not None else None
        return value or 0

    def add(self, points: int) -> int:
        """Ajoute ``points`` au score (sans descendre sous 0) ; rend le score."""
        game = self._game()
        if game is None:
            return 0
        game[SCORE] = max(0, self.score + int(points))
        return game[SCORE]

    def table(self, board: str = DEFAULT_BOARD) -> list[dict]:
        """Meilleurs scores de ``board``, du meilleur au moins bon."""
        self._ensure_loaded()
        return [dict(e) for e in self.boards.get(board, [])]

    def best(self, board: str = DEFAULT_BOARD) -> int:
        """Meilleur score de ``board`` (0 : table vide)."""
        table = self.table(board)
        return table[0]["score"] if table else 0

    def record(self, board: str = DEFAULT_BOARD, score: int | None = None) -> int:
        """Enregistre ``score`` (par défaut, le score en cours) dans ``board``.

        Le même score n'est enregistré qu'une fois par partie (le menu de
        fin et l'action ``record_score`` peuvent se suivre). Met à jour
        ``nouveau_record`` et ``classement``.

        Returns:
            Sa place (1 : le meilleur), 0 s'il n'entre pas dans la table.
        """
        self._ensure_loaded()
        score = self.score if score is None else int(score)
        if score <= 0:
            return 0
        if self._recorded == score and self.last is not None and self.last[0] == board:
            return self.last[1]
        table = self.boards.setdefault(board, [])
        previous = table[0]["score"] if table else 0
        rank = next((i for i, e in enumerate(table) if score > e["score"]), len(table)) + 1
        if rank > MAX_ENTRIES:
            rank = 0
        else:
            table.insert(rank - 1, {"score": score,
                                    "date": datetime.date.today().isoformat()})
            del table[MAX_ENTRIES:]
            self._save()
        self._recorded = score
        self.last = (board, rank)
        game = self._game()
        if game is not None:
            game[RECORD] = score > previous
            game[RANK] = rank
        self._publish(board)
        self.engine.events.emit("score.recorded", score, rank, board)
        return rank

    def clear(self, board: str | None = None) -> None:
        """Vide ``board`` (``None`` : toutes les tables)."""
        self._ensure_loaded()
        if board is None:
            self.boards.clear()
        else:
            self.boards.pop(board, None)
        self.last = None
        self._save()
        self._publish()

    @property
    def path(self) -> Path:
        """Fichier de la table."""
        return self.engine.project.user_dir / SCORES_FILE

    def load(self) -> dict[str, list[dict]]:
        """(Re)lit la table ; garde seulement les entrées valides."""
        self._loaded = True
        self.boards = {}
        if not self.enabled:
            return self.boards
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return self.boards
        except (OSError, ValueError) as e:
            log.warning("Meilleurs scores illisibles (%s), ignorés : %s", self.path, e)
            return self.boards
        boards = data.get("boards") if isinstance(data, dict) else None
        for name, entries in (boards.items() if isinstance(boards, dict) else ()):
            if not isinstance(name, str) or not isinstance(entries, list):
                continue
            valid = [{"score": _number(e.get("score")), "date": str(e.get("date", ""))}
                     for e in entries if isinstance(e, dict) and _number(e.get("score"))]
            valid.sort(key=lambda e: -e["score"])
            if valid:
                self.boards[name] = valid[:MAX_ENTRIES]
        return self.boards

    # --- interne ----------------------------------------------------------

    def _game(self) -> dict | None:
        scripts = getattr(self.engine, "scripts", None)
        return scripts.game if scripts is not None else None

    def _ensure_loaded(self) -> None:
        if not self._loaded:
            self.load()

    def _save(self) -> bool:
        if not self.enabled:
            return False
        path = self.path
        tmp = path.with_name(path.name + ".tmp")
        data = {"version": VERSION, "boards": self.boards}
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                           encoding="utf-8")
            os.replace(tmp, path)
        except OSError as e:
            log.warning("Impossible d'écrire les meilleurs scores (%s) : %s", path, e)
            return False
        return True

    def _publish(self, board: str = DEFAULT_BOARD) -> None:
        """``meilleur_score`` : le meilleur de la table, ou le score en cours
        (seulement dans un jeu qui a un score)."""
        game = self._game()
        if game is None or SCORE not in game:
            return
        game[BEST] = max(self.best(board), self.score)

    def _new_run(self) -> None:
        self._recorded = None
        game = self._game()
        for name, value in ((RECORD, False), (RANK, 0)):
            if game is not None and name in game:
                game[name] = value

    def _on_dead(self, entity: EntityData, *_args) -> None:
        """Une entité vaincue rapporte ses points (pas le joueur)."""
        component = entity.get_component("Health")
        points = _number(component.props.get("points", 0)) if component is not None else None
        if points and not roles.is_player(entity):
            self.add(points)

    def _on_screen(self, top) -> None:
        """Le menu de fin s'ouvre : le score entre dans la table."""
        game = self._game()
        if top is not None and getattr(top, "name", None) in RECORDING_MENUS \
                and game is not None and SCORE in game:
            self.record()
            refresh = getattr(top, "refresh", None)
            if refresh is not None:
                refresh()                            # « Nouveau record ! » suit le score
