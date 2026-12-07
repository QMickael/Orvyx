"""
orvyx/core/language.py
══════════════════════
Fichiers de langue d'un projet (``lang/<code>.json``), vus ensemble. Pur Python.

Chaque fichier a deux sections, lues par le moteur
(:mod:`orvyx.runtime.managers.language`) :

* ``texts`` : clé → texte (noms, titres, textes des scripts) ;
* ``dialogues`` : clé → répliques (liste de textes), ou dialogue à choix
  (voir :mod:`orvyx.core.dialogue` : on n'en traduit ici que les textes).

:class:`LanguageDocument` les réunit pour les éditer côte à côte : une clé,
une valeur par langue. Il repère les traductions manquantes (une clé, ou une
réplique, présente dans une langue et pas dans une autre), ajoute une langue
(fichier créé, manifeste mis à jour à l'enregistrement) et annule ses
modifications (:class:`~orvyx.core.undo.SnapshotUndo`).

Les autres champs des fichiers (``"language"``, sections inconnues) sont
gardés tels quels.
"""
from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from orvyx.core import dialogue
from orvyx.core.project import find_project_file, read_project, write_project
from orvyx.core.undo import SnapshotUndo

#: Dossier des fichiers de langue, dans le projet.
LANG_FOLDER = "lang"

#: Noms des langues courantes (sinon : champ ``language`` du fichier, ou le code).
LANGUAGE_NAMES = {
    "fr": "Français", "en": "English", "es": "Español", "de": "Deutsch",
    "it": "Italiano", "pt": "Português", "nl": "Nederlands", "pl": "Polski",
    "ru": "Русский", "ja": "日本語", "zh": "中文", "ko": "한국어",
}

#: Code de langue accepté : ``fr``, ``pt-BR``, ``zh_Hant``…
CODE_PATTERN = re.compile(r"^[a-z]{2,3}([-_][A-Za-z0-9]{2,8})*$")


def _lines(value) -> list[str]:
    """Répliques d'un dialogue (une chaîne seule : une réplique)."""
    if isinstance(value, str):
        return [value] if value else []
    if isinstance(value, list):
        return [str(v) for v in value]
    return []


@dataclass
class Missing:
    """Traductions manquantes d'une langue.

    Attributes:
        texts: clés de ``texts`` absentes (ou vides) dans cette langue.
        dialogues: clés de ``dialogues`` qui y ont moins de répliques (non
            vides) que dans la langue la plus complète.
    """

    texts: list[str] = field(default_factory=list)
    dialogues: list[str] = field(default_factory=list)

    @property
    def count(self) -> int:
        """Nombre de clés à traduire."""
        return len(self.texts) + len(self.dialogues)


class LanguageDocument:
    """Les langues d'un projet, éditées ensemble.

    Args:
        root: dossier du projet.
        languages: codes des langues, dans l'ordre du manifeste.
        default: langue par défaut.
        files: contenu de chaque fichier (``{code: dict}``).

    Attributes:
        root: dossier du projet.
        default: langue par défaut (première colonne des éditeurs).
    """

    def __init__(self, root: Path, languages: list[str], default: str,
                 files: dict[str, dict] | None = None) -> None:
        self.root = Path(root)
        self.default = default
        self._languages = list(dict.fromkeys([default, *languages]))
        self._files: dict[str, dict] = {}
        for code in self._languages:
            self._files[code] = self._normalize((files or {}).get(code) or {})
        self._history = SnapshotUndo(self._capture, self._restore)
        self._saved = self._capture()

    # ── Lecture et écriture ────────────────────────────────────────────────

    @classmethod
    def load(cls, root: str | Path) -> LanguageDocument:
        """Lit le manifeste (section ``i18n``) et les fichiers ``lang/*.json``.

        Un fichier absent ou illisible donne une langue vide.

        Raises:
            FileNotFoundError: pas de manifeste ``.orvyx`` dans ``root``.
        """
        root = Path(root)
        manifest = find_project_file(root)
        if manifest is None:
            raise FileNotFoundError(f"Aucun projet .orvyx dans {root}")
        i18n = read_project(manifest).get("i18n") or {}
        codes = [str(c) for c in i18n.get("languages") or [] if c]
        default = str(i18n.get("default") or (codes[0] if codes else "en"))
        files = {}
        for code in dict.fromkeys([default, *codes]):
            path = root / LANG_FOLDER / f"{code}.json"
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                data = {}
            files[code] = data if isinstance(data, dict) else {}
        return cls(root, codes, default, files)

    def save(self) -> list[Path]:
        """Écrit chaque fichier de langue, et le manifeste si une langue a été ajoutée.

        Returns:
            Les fichiers écrits.
        """
        folder = self.root / LANG_FOLDER
        folder.mkdir(parents=True, exist_ok=True)
        written = []
        for code in self._languages:
            path = folder / f"{code}.json"
            path.write_text(json.dumps(self._files[code], indent=2, ensure_ascii=False) + "\n",
                            encoding="utf-8")
            written.append(path)
        manifest = find_project_file(self.root)
        if manifest is not None:
            data = read_project(manifest)
            i18n = data.setdefault("i18n", {})
            if i18n.get("languages") != self._languages or i18n.get("default") != self.default:
                i18n["default"] = self.default
                i18n["languages"] = list(self._languages)
                write_project(manifest, data)
                written.append(manifest)
        self._saved = self._capture()
        return written

    @property
    def modified(self) -> bool:
        """Modifié depuis la lecture ou le dernier enregistrement ?"""
        return self._capture() != self._saved

    # ── Langues ────────────────────────────────────────────────────────────

    @property
    def languages(self) -> list[str]:
        """Codes des langues, la langue par défaut en premier."""
        return list(self._languages)

    def name_of(self, code: str) -> str:
        """Nom affiché de la langue ``code``."""
        name = self._files.get(code, {}).get("language")
        return str(name) if name else LANGUAGE_NAMES.get(code, code)

    def add_language(self, code: str, name: str = "") -> bool:
        """Ajoute une langue vide (son fichier sera créé à l'enregistrement).

        Returns:
            ``False`` si le code est invalide ou déjà là.
        """
        code = code.strip()
        if not CODE_PATTERN.match(code) or code in self._languages:
            return False
        self._history.checkpoint("Add language")
        self._languages.append(code)
        data = {"language": name.strip() or LANGUAGE_NAMES.get(code, code)}
        self._files[code] = self._normalize(data)
        return True

    # ── Textes ─────────────────────────────────────────────────────────────

    def text_keys(self) -> list[str]:
        """Clés de ``texts`` de toutes les langues (ordre de la langue par défaut d'abord)."""
        keys: dict[str, None] = {}
        for code in self._languages:
            keys.update(dict.fromkeys(self._files[code]["texts"]))
        return list(keys)

    def text(self, code: str, key: str) -> str:
        """Texte ``key`` dans la langue ``code`` (vide : absent)."""
        return str(self._files.get(code, {}).get("texts", {}).get(key) or "")

    def set_text(self, code: str, key: str, value: str) -> None:
        """Change le texte ``key`` d'une langue (vide : le retire de cette langue)."""
        if code not in self._files or self.text(code, key) == value:
            return
        self._history.checkpoint("Edit text")
        texts = self._files[code]["texts"]
        if value:
            texts[key] = value
        else:
            texts.pop(key, None)
            if key not in self.text_keys():         # gardée dans la liste, vide partout
                self._files[self.default]["texts"][key] = ""

    def add_text(self, key: str) -> bool:
        """Ajoute une clé de texte (vide dans toutes les langues).

        Returns:
            ``False`` si la clé est vide ou existe déjà.
        """
        key = key.strip()
        if not key or key in self.text_keys():
            return False
        self._history.checkpoint("Add text")
        self._files[self.default]["texts"][key] = ""
        return True

    def rename_text(self, old: str, new: str) -> bool:
        """Renomme une clé de texte dans toutes les langues (ordre gardé)."""
        new = new.strip()
        if not new or new == old or new in self.text_keys() or old not in self.text_keys():
            return False
        self._history.checkpoint("Rename text")
        for code in self._languages:
            self._files[code]["texts"] = _renamed(self._files[code]["texts"], old, new)
        return True

    def remove_text(self, key: str) -> bool:
        """Retire une clé de texte de toutes les langues."""
        if key not in self.text_keys():
            return False
        self._history.checkpoint("Remove text")
        for code in self._languages:
            self._files[code]["texts"].pop(key, None)
        return True

    # ── Dialogues ──────────────────────────────────────────────────────────

    def dialogue_keys(self) -> list[str]:
        """Clés de ``dialogues`` de toutes les langues."""
        keys: dict[str, None] = {}
        for code in self._languages:
            keys.update(dict.fromkeys(self._files[code]["dialogues"]))
        return list(keys)

    def _dialogue(self, code: str, key: str):
        return self._files.get(code, {}).get("dialogues", {}).get(key)

    def is_branched(self, key: str) -> bool:
        """Le dialogue a-t-il des choix, des conditions ou des actions ?

        Sa structure est celle de la langue par défaut ; les répliques
        (:meth:`lines`) sont alors ses textes, dans l'ordre du fichier : on
        les traduit, on n'en ajoute pas ici (voir :mod:`orvyx.core.dialogue`).
        """
        return dialogue.is_branched(self._dialogue(self.default, key))

    def lines(self, code: str, key: str) -> list[str]:
        """Répliques du dialogue ``key`` dans la langue ``code``."""
        if self.is_branched(key):
            value = self._dialogue(code, key)
            out = []
            for path in dialogue.text_paths(self._dialogue(self.default, key)):
                text = dialogue.get_at(value, path)
                out.append(text if isinstance(text, str) else "")
            while out and not out[-1] and code != self.default:
                out.pop()
            return out
        return list(self._dialogue(code, key) or [])

    def line_count(self, key: str) -> int:
        """Nombre de répliques du dialogue dans la langue qui en a le plus."""
        return max((len(self.lines(code, key)) for code in self._languages), default=0)

    def set_line(self, code: str, key: str, index: int, value: str) -> None:
        """Change la réplique ``index`` (au-delà de la fin : complète de répliques vides)."""
        lines = self.lines(code, key)
        if index < len(lines) and lines[index] == value:
            return
        if index >= len(lines) and not value:
            return
        self._history.checkpoint("Edit line")
        lines += [""] * (index + 1 - len(lines))
        lines[index] = value
        if self.is_branched(key):                   # même structure, textes de la langue
            structure = self._dialogue(self.default, key)
            if code == self.default:
                lines += [""] * (len(dialogue.text_paths(structure)) - len(lines))
            self._files[code]["dialogues"][key] = dialogue.with_texts(structure, lines)
            return
        while lines and not lines[-1]:              # pas de répliques vides à la fin
            lines.pop()
        self._files[code]["dialogues"][key] = lines

    def insert_line(self, key: str, index: int) -> None:
        """Insère une réplique vide en ``index`` dans toutes les langues
        (pas dans un dialogue à choix)."""
        if key not in self.dialogue_keys() or self.is_branched(key):
            return
        self._history.checkpoint("Add line")
        for code in self._languages:
            lines = self.lines(code, key)
            if index <= len(lines):
                lines.insert(index, "")
                self._files[code]["dialogues"][key] = lines
            elif code == self.default:
                self._files[code]["dialogues"][key] = lines + [""] * (index + 1 - len(lines))

    def remove_line(self, key: str, index: int) -> None:
        """Retire la réplique ``index`` dans toutes les langues (pas dans un
        dialogue à choix)."""
        if not 0 <= index < self.line_count(key) or self.is_branched(key):
            return
        self._history.checkpoint("Remove line")
        for code in self._languages:
            lines = self.lines(code, key)
            if index < len(lines):
                del lines[index]
                if code in self._files and key in self._files[code]["dialogues"]:
                    self._files[code]["dialogues"][key] = lines

    # ── Structure d'un dialogue (choix, conditions, actions) ──────────────

    def structure(self, key: str) -> list:
        """Étapes du dialogue, textes de la langue par défaut (copie)."""
        return copy.deepcopy(dialogue.as_steps(self._dialogue(self.default, key)))

    def unreachable(self, key: str) -> dict:
        """Étapes et branches impossibles à atteindre (voir :func:`orvyx.core.dialogue.unreachable`)."""
        return dialogue.unreachable(self.structure(key))

    def _edit(self, key: str, label: str, change, *, codes=None) -> Any:
        """Applique ``change(étapes, langue)`` à la structure du dialogue dans
        chaque langue (toutes partagent la structure de la langue par défaut).

        Returns:
            Ce que rend ``change`` pour la langue par défaut.
        """
        if key not in self.dialogue_keys():
            raise KeyError(key)
        structure = self.structure(key)
        if self._dialogue(self.default, key) is None:       # seulement dans d'autres langues
            base = next(self._dialogue(c, key) for c in self._languages
                        if self._dialogue(c, key) is not None)
            structure = dialogue.with_texts(base, [])
        copies = {code: structure if code == self.default
                  else dialogue.with_texts(structure, self.lines(code, key))
                  for code in self._languages}
        self._history.checkpoint(label)
        result = None
        for code in codes or self._languages:
            out = change(copies[code], code)
            if code == self.default:
                result = out
        for code in self._languages:
            self._files[code]["dialogues"][key] = copies[code]
        return result

    def insert_step(self, key: str, list_path: tuple, index: int, node) -> tuple:
        """Insère une étape (ou un choix, dans une liste ``choices``) ; ses textes
        sont ceux de la langue par défaut, vides dans les autres. Rend son chemin."""
        blank = dialogue.with_texts([copy.deepcopy(node)], [])[0]
        return self._edit(key, "Add step", lambda steps, code: dialogue.insert(
            steps, tuple(list_path), index, copy.deepcopy(node) if code == self.default
            else copy.deepcopy(blank)))

    def remove_step(self, key: str, path: tuple) -> None:
        """Retire l'étape ou le choix au chemin ``path``, dans toutes les langues."""
        self._edit(key, "Remove step", lambda steps, code: dialogue.remove(steps, tuple(path)))

    def move_step(self, key: str, path: tuple, delta: int) -> tuple | None:
        """Monte (``delta`` = -1) ou descend une étape ; rend son nouveau chemin."""
        if dialogue.move(self.structure(key), tuple(path), delta) is None:
            return None
        return self._edit(key, "Move step",
                          lambda steps, code: dialogue.move(steps, tuple(path), delta))

    def relocate_step(self, key: str, path: tuple, list_path: tuple, index: int) -> tuple | None:
        """Déplace l'étape (ou le choix) ``path`` à la place ``index`` de la liste
        ``list_path``, dans toutes les langues (glisser dans la vue en graphe) ;
        rend son nouveau chemin (``None`` : impossible, rien ne change)."""
        from orvyx.core import dialogue_graph
        if dialogue_graph.relocate(copy.deepcopy(self.structure(key)), tuple(path),
                                   tuple(list_path), index) is None:
            return None
        return self._edit(key, "Move step", lambda steps, code: dialogue_graph.relocate(
            steps, tuple(path), tuple(list_path), index))

    def set_step_field(self, key: str, path: tuple, name: str, value) -> None:
        """Change un réglage (``if``, ``actions``, ``end``, ``goto``, ``speaker``)
        d'une étape ou d'un choix, dans toutes les langues (``None`` : le retire)."""
        if name == "text":
            raise ValueError("le texte se change par langue : set_step_text")
        node = dialogue.node_at(self.structure(key), tuple(path))
        current = node.get(name) if isinstance(node, dict) else None
        if current == value or (current is None and value in (None, False)):
            return
        self._edit(key, "Edit step", lambda steps, code: dialogue.set_field(
            steps, tuple(path), name, copy.deepcopy(value)))

    def step_text(self, code: str, key: str, path: tuple) -> str:
        """Texte d'une étape ou d'un choix dans la langue ``code``."""
        structure = self.structure(key)
        where = dialogue.text_path(structure, tuple(path))
        if where is None:
            return ""
        try:
            index = dialogue.text_paths(structure).index(where)
        except ValueError:
            return ""
        lines = self.lines(code, key)
        return lines[index] if index < len(lines) else ""

    def set_step_text(self, code: str, key: str, path: tuple, value: str) -> None:
        """Change le texte d'une étape ou d'un choix dans la langue ``code``."""
        if self.step_text(code, key, path) == value:
            return

        def change(steps, _code):
            where = dialogue.text_path(steps, tuple(path))
            if where is not None:
                dialogue.set_at(steps, where, value)
        self._edit(key, "Edit line", change, codes=[code])

    def add_dialogue(self, key: str) -> bool:
        """Ajoute un dialogue (sans répliques)."""
        key = key.strip()
        if not key or key in self.dialogue_keys():
            return False
        self._history.checkpoint("Add dialogue")
        self._files[self.default]["dialogues"][key] = []
        return True

    def rename_dialogue(self, old: str, new: str) -> bool:
        """Renomme un dialogue dans toutes les langues."""
        new = new.strip()
        keys = self.dialogue_keys()
        if not new or new == old or new in keys or old not in keys:
            return False
        self._history.checkpoint("Rename dialogue")
        for code in self._languages:
            self._files[code]["dialogues"] = _renamed(self._files[code]["dialogues"], old, new)
        return True

    def remove_dialogue(self, key: str) -> bool:
        """Retire un dialogue de toutes les langues."""
        if key not in self.dialogue_keys():
            return False
        self._history.checkpoint("Remove dialogue")
        for code in self._languages:
            self._files[code]["dialogues"].pop(key, None)
        return True

    # ── Traductions manquantes ─────────────────────────────────────────────

    def missing(self, code: str) -> Missing:
        """Ce qui manque à la langue ``code`` par rapport aux autres.

        Dans la langue par défaut, un texte absent n'est pas un manque : le
        jeu affiche alors la clé elle-même (« Ancien »), comme le moteur.
        """
        texts = [] if code == self.default else [
            k for k in self.text_keys()
            if not self.text(code, k) and any(self.text(c, k) for c in self._languages)]
        dialogues = []
        for key in self.dialogue_keys():
            mine = self.lines(code, key)
            for i in range(self.line_count(key)):
                if (i >= len(mine) or not mine[i]) and any(
                        i < len(self.lines(c, key)) and self.lines(c, key)[i]
                        for c in self._languages):
                    dialogues.append(key)
                    break
        return Missing(texts, dialogues)

    def missing_count(self) -> int:
        """Nombre total de traductions manquantes (toutes langues)."""
        return sum(self.missing(code).count for code in self._languages)

    # ── Annuler / rétablir ─────────────────────────────────────────────────

    def undo(self) -> bool:
        """Annule la dernière modification."""
        return self._history.undo()

    def redo(self) -> bool:
        """Rétablit la dernière modification annulée."""
        return self._history.redo()

    @property
    def can_undo(self) -> bool:
        """Y a-t-il une modification à annuler ?"""
        return self._history.can_undo

    @property
    def can_redo(self) -> bool:
        """Y a-t-il une modification à rétablir ?"""
        return self._history.can_redo

    # ── Interne ────────────────────────────────────────────────────────────

    @staticmethod
    def _normalize(data: dict) -> dict:
        data = copy.deepcopy(data)
        texts = data.get("texts")
        data["texts"] = ({str(k): "" if v is None else str(v) for k, v in texts.items()}
                         if isinstance(texts, dict) else {})
        dialogues = data.get("dialogues")
        data["dialogues"] = ({str(k): v if dialogue.is_branched(v) else _lines(v)
                              for k, v in dialogues.items()}
                             if isinstance(dialogues, dict) else {})
        return data

    def _capture(self) -> tuple[list[str], dict[str, dict]]:
        return list(self._languages), copy.deepcopy(self._files)

    def _restore(self, state: tuple[list[str], dict[str, dict]]) -> None:
        languages, files = state
        self._languages = list(languages)
        self._files = copy.deepcopy(files)


def _renamed(mapping: dict, old: str, new: str) -> dict:
    """``mapping`` avec la clé ``old`` renommée ``new``, à la même place."""
    return {(new if k == old else k): v for k, v in mapping.items()}
