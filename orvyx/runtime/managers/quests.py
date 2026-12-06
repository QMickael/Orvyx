"""QuestManager : le journal de quêtes du joueur.

Les quêtes sont décrites dans ``quests/*.json`` (voir :mod:`orvyx.runtime.quests`).
Le journal (``{quête: {"step": étape, "done": terminée}}``) est rangé dans la
mémoire de la partie (``self.game["quetes"]``) : il est sauvegardé avec elle
et vidé par une nouvelle partie.

Sans script : actions ``quest_start`` (``{"action": "quest_start", "quest":
"pont"}``), ``quest_step`` (étape suivante, ou ``step`` : le numéro, à partir
de 0), ``quest_done`` et conditions ``quest_active`` et ``quest_done``
(``{"check": "quest_done", "quest": "pont"}``). Une quête qui commence ou se
termine est annoncée à l'écran (« Nouvelle quête : … ») ; le journal est dans
la pause (menu ``quests``).
"""

from __future__ import annotations

import logging

from orvyx.runtime import quests as quests_format
from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

#: Clé du journal dans la mémoire de la partie.
MEMORY_KEY = "quetes"


class QuestManager(Manager):
    """Quêtes du projet et journal du joueur.

    Événements : publie ``"quest.started"``, ``"quest.step"`` (quête, étape)
    et ``"quest.done"`` (quête).

    Attributes:
        quests: quêtes du projet, par identifiant.
    """

    name = "quests"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.quests: dict[str, dict] = {}
        self._memory: dict = {}

    def setup(self) -> None:
        """Lit les quêtes du projet."""
        self.reload()

    def reload(self) -> None:
        """Relit ``quests/*.json``."""
        self.quests, errors = quests_format.load(self.engine.project.root)
        for name, error in errors.items():
            log.warning("Quête illisible (%s) : %s", name, error)

    # --- journal ----------------------------------------------------------

    @property
    def journal(self) -> dict[str, dict]:
        """Le journal : ``{quête: {"step": n, "done": bool}}``, dans l'ordre où
        elles ont commencé."""
        return quests_format.journal(self._game().get(MEMORY_KEY))

    def active(self) -> list[str]:
        """Quêtes en cours."""
        return [q for q, entry in self.journal.items() if not entry["done"]]

    def finished(self) -> list[str]:
        """Quêtes terminées."""
        return [q for q, entry in self.journal.items() if entry["done"]]

    def is_active(self, quest: str) -> bool:
        """La quête est-elle en cours ?"""
        entry = self.journal.get(quest)
        return entry is not None and not entry["done"]

    def is_done(self, quest: str) -> bool:
        """La quête est-elle terminée ?"""
        entry = self.journal.get(quest)
        return entry is not None and entry["done"]

    def step_of(self, quest: str) -> int:
        """Étape en cours (0 : la première)."""
        entry = self.journal.get(quest)
        return entry["step"] if entry is not None else 0

    def start(self, quest: str) -> bool:
        """Commence ``quest`` ; ``False`` si elle est inconnue, en cours ou finie."""
        if not self._known(quest) or quest in self.journal:
            return False
        journal = self.journal
        journal[quest] = {"step": 0, "done": False}
        self._store(journal)
        self.engine.events.emit("quest.started", quest)
        self._notify("quest.started_note", quest)
        return True

    def step(self, quest: str, step: int | None = None) -> bool:
        """Passe ``quest`` à l'étape ``step`` (``None`` : la suivante) ; une
        quête pas encore commencée commence à cette étape. ``False`` si elle
        est inconnue ou terminée."""
        if not self._known(quest) or self.is_done(quest):
            return False
        if quest not in self.journal:
            self.start(quest)
        journal = self.journal
        last = max(0, len(self.quests[quest]["steps"]) - 1)
        current = journal[quest]["step"]
        journal[quest]["step"] = min(last, current + 1 if step is None else max(0, int(step)))
        self._store(journal)
        self.engine.events.emit("quest.step", quest, journal[quest]["step"])
        return True

    def done(self, quest: str) -> bool:
        """Termine ``quest`` (même si elle n'avait pas commencé) ; ``False`` si
        elle est inconnue ou déjà finie."""
        if not self._known(quest) or self.is_done(quest):
            return False
        journal = self.journal
        entry = journal.setdefault(quest, {"step": 0, "done": False})
        entry["done"] = True
        entry["step"] = max(0, len(self.quests[quest]["steps"]) - 1)
        self._store(journal)
        self.engine.events.emit("quest.done", quest)
        self._notify("quest.done_note", quest)
        return True

    # --- textes -----------------------------------------------------------

    def title(self, quest: str) -> str:
        """Titre affiché (traduit) de ``quest``."""
        spec = self.quests.get(quest)
        return self._text(spec["title"] if spec else "") or quest

    def description(self, quest: str) -> str:
        """Description affichée (traduite) de ``quest``."""
        spec = self.quests.get(quest)
        return self._text(spec["description"] if spec else "")

    def step_text(self, quest: str, step: int | None = None) -> str:
        """Texte (traduit) de l'étape ``step`` (par défaut, celle en cours)."""
        spec = self.quests.get(quest)
        steps = spec["steps"] if spec else []
        index = self.step_of(quest) if step is None else step
        return self._text(steps[index]) if 0 <= index < len(steps) else ""

    def _text(self, value: str, **values) -> str:
        language = getattr(self.engine, "language", None)
        return language.text(value, **values) if value and language is not None else value

    # --- interne ----------------------------------------------------------

    def _known(self, quest: str) -> bool:
        if quest not in self.quests:
            log.warning("Quête inconnue : %s", quest)
            return False
        return True

    def _notify(self, key: str, quest: str) -> None:
        ui = getattr(self.engine, "ui", None)
        if ui is not None:
            ui.notify(self._text(key, title=self.title(quest)))

    def _game(self) -> dict:
        scripts = getattr(self.engine, "scripts", None)
        return scripts.game if scripts is not None else self._memory

    def _store(self, journal: dict[str, dict]) -> None:
        self._game()[MEMORY_KEY] = journal
