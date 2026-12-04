"""DialogManager : bulles de dialogue des personnages, des panneaux et du jeu.

Qui parle :

- une entité (PNJ, ennemi, objet) avec un composant ``Dialogue`` (``key``,
  ``speaker``) ou l'étiquette ``dialogue:<clé>`` (le nom affiché est alors
  celui de l'entité) ;
- une zone de carte dont la propriété ``dialogue`` donne la clé (un panneau) ;
  ``nom`` (ou ``speaker``) donne le nom affiché.

Le joueur parle avec l'action ``confirm`` (Entrée, Espace, bouton A) quand il
est dans la zone, ou à moins de :data:`TALK_DISTANCE` pixels de l'entité. Si
l'entité a un script qui répond à l'action (``on_interact``), c'est lui qui
décide (voir :mod:`orvyx.runtime.script`). La
même action fait défiler les répliques (la première pression affiche la fin
de la réplique en cours), ``cancel`` ferme le dialogue. Pendant un dialogue,
le joueur ne bouge pas.

Les répliques viennent du fichier de langue du projet (section ``dialogues``,
voir :mod:`.language`). Celles d'une entité s'affichent dans une bulle
au-dessus d'elle ; les autres dans un cadre en bas de l'écran.

Un dialogue peut proposer des **choix** au joueur, montrer une réplique
sous **condition** et faire des **actions** (voir :mod:`orvyx.core.dialogue`
pour le format). Les choix se parcourent avec haut / bas (flèches, croix de
la manette) et se valident avec ``confirm``. Les conditions et les actions
d'un dialogue d'entité ont cette entité pour ``"self"``.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from typing import Any

from orvyx.core import dialogue as fmt
from orvyx.core.scene import EntityData
from orvyx.runtime import actions as actions_format
from orvyx.runtime import roles
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.sprites import transform

log = logging.getLogger(__name__)

#: Distance (pixels du monde, entre les centres) à laquelle on peut parler à une entité.
TALK_DISTANCE = 32.0

#: Vitesse d'écriture des répliques (lettres par seconde).
CHARS_PER_SECOND = 45.0

#: Propriétés d'une zone : clé du dialogue, nom affiché.
ZONE_KEYS = ("dialogue",)
ZONE_SPEAKER_KEYS = ("nom", "speaker")
TAG_PREFIX = "dialogue:"

#: Mise en page (pixels de l'écran).
PADDING, MARGIN, TAIL = 10, 8, 8
TEXT_SIZE, NAME_SIZE = 14, 11
BUBBLE_WIDTH, BOX_WIDTH = 320, 720
DIALOG_LAYER = 5

BORDER_COLOR = (40, 36, 48, 255)
FILL_COLOR = (250, 246, 232, 245)
TEXT_COLOR = (30, 30, 40, 255)
NAME_COLOR = (150, 70, 30, 255)
CHOICE_COLOR = (90, 86, 100, 255)

#: Marque du choix sélectionné (ASCII : toute police l'a).
CHOICE_MARK = "> "
CHOICE_GAP = 4

#: Au-delà, un dialogue qui ne montre rien (boucle de ``goto``) est arrêté.
MAX_STEPS = 1000


@dataclass
class Dialogue:
    """Un dialogue en cours.

    Attributes:
        key: clé du dialogue (vide pour un texte passé directement).
        steps: étapes du dialogue, textes déjà dans la langue du jeu
            (voir :mod:`orvyx.core.dialogue`).
        speaker: nom affiché par défaut, déjà traduit.
        entity: qui parle (bulle au-dessus de lui) ; ``None`` : cadre en bas.
        text: réplique affichée.
        name: nom affiché avec cette réplique.
        choices: choix proposés (textes et choix d'origine), vide sinon.
        selected: choix sélectionné.
        lines: répliques déjà affichées.
    """

    key: str
    steps: list
    speaker: str = ""
    entity: EntityData | None = None
    text: str = ""
    name: str = ""
    choices: list[tuple[str, dict]] = field(default_factory=list)
    selected: int = 0
    lines: list[str] = field(default_factory=list)
    _stack: list[list] = field(default_factory=list, repr=False)
    _after: dict | None = field(default=None, repr=False)


def dialogue_of(entity: EntityData) -> tuple[str, str] | None:
    """``(clé, nom affiché)`` du dialogue de ``entity``, ``None`` si elle ne parle pas."""
    component = entity.get_component("Dialogue")
    if component is not None and component.props.get("key"):
        return str(component.props["key"]), str(component.props.get("speaker") or entity.name)
    for tag in entity.tags:
        tag = tag.strip()
        if tag.lower().startswith(TAG_PREFIX) and len(tag) > len(TAG_PREFIX):
            return tag[len(TAG_PREFIX):], entity.name
    return None


def _first(props: dict, keys: tuple[str, ...]) -> str:
    return next((str(props[k]) for k in keys if props.get(k)), "")


class DialogManager(Manager):
    """Dialogue en cours et sa bulle.

    Événements : publie ``"dialog.started"`` (clé, entité), ``"dialog.line"``
    (texte) à chaque réplique et ``"dialog.ended"`` (clé, entité).

    Attributes:
        current: dialogue en cours, ``None`` sinon.
        index: réplique affichée.
        shown: nombre de lettres déjà écrites de la réplique.
    """

    name = "dialog"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.current: Dialogue | None = None
        self.index = 0
        self.shown = 0.0
        self._skip_input = False
        self._checked: set[str] = set()
        self._owner = object()
        self._layout_key = None
        self._text = None
        self._more = None

    def setup(self) -> None:
        """Écoute les scènes et les écrans."""
        events = self.engine.events
        events.subscribe("scene.loaded", lambda scene: self._clear())
        events.subscribe("screen.changed", lambda top: setattr(self, "_skip_input", True))

    def update(self, dt: float) -> None:
        """Écrit la réplique, réagit à l'action du joueur, place la bulle."""
        skip, self._skip_input = self._skip_input, False
        inp = getattr(self.engine, "input", None)
        if self.current is not None:
            self.shown = min(len(self.line), self.shown + dt * CHARS_PER_SECOND)
            if not skip and inp is not None:
                if inp.pressed("confirm"):
                    self.advance()
                elif inp.pressed("cancel"):
                    self.close()
                elif self.complete and inp.pressed("move_up"):
                    self.select(-1)
                elif self.complete and inp.pressed("move_down"):
                    self.select(1)
        elif not skip and inp is not None and inp.pressed("confirm"):
            self.talk()
        self._draw()

    def shutdown(self) -> None:
        """Retire la bulle."""
        self._clear()

    # --- API --------------------------------------------------------------

    @property
    def active(self) -> bool:
        """Un dialogue est-il ouvert ?"""
        return self.current is not None

    @property
    def line(self) -> str:
        """Réplique en cours (entière), ``""`` sans dialogue."""
        return self.current.text if self.current is not None else ""

    @property
    def choices(self) -> list[str]:
        """Textes des choix proposés (vide : pas de choix en cours)."""
        return [text for text, _ in self.current.choices] if self.current is not None else []

    @property
    def selected(self) -> int:
        """Choix sélectionné."""
        return self.current.selected if self.current is not None else 0

    @property
    def visible_text(self) -> str:
        """Partie déjà écrite de la réplique."""
        return self.line[:int(self.shown)]

    @property
    def complete(self) -> bool:
        """La réplique est-elle entièrement écrite ?"""
        return self.shown >= len(self.line)

    def start(self, key: str, speaker: str = "", entity: EntityData | None = None) -> bool:
        """Ouvre le dialogue ``key`` du fichier de langue.

        Returns:
            ``False`` si ce dialogue n'a aucune réplique, ou aucune à montrer
            (conditions fausses ; ses actions sans réplique ont été faites).
        """
        language = getattr(self.engine, "language", None)
        steps = language.dialogue(key) if language is not None else []
        if not steps:
            log.warning("Dialogue sans répliques : %s", key)
            return False
        if key not in self._checked:                 # erreurs du fichier : une fois par dialogue
            self._checked.add(key)
            for problem in fmt.validate(steps, check_condition=actions_format.validate_condition,
                                        check_actions=actions_format.validate,
                                        known=language.has_dialogue):
                log.warning("Dialogue « %s », %s", key, problem)
        return self._open(Dialogue(key, steps, self._localized(speaker), entity))

    def say(self, lines: str | list[str], speaker: str = "",
            entity: EntityData | None = None) -> None:
        """Affiche des répliques données directement (traduites si le fichier de langue les connaît)."""
        if isinstance(lines, str):
            lines = [lines]
        if lines:
            self._open(Dialogue("", [self._localized(t) for t in lines],
                                self._localized(speaker), entity))

    def advance(self) -> None:
        """Termine la réplique en cours, valide le choix sélectionné, ou passe
        à la suite (ferme après la dernière réplique)."""
        current = self.current
        if current is None:
            return
        if not self.complete:
            self.shown = float(len(self.line))
        elif current.choices:
            self.choose(current.selected)
        else:
            after, current._after = current._after, None
            if after is not None and not self._finish(after, current):
                return
            self._continue(current)

    def select(self, step: int) -> None:
        """Sélectionne le choix suivant (``step`` = 1) ou précédent (-1)."""
        current = self.current
        if current is not None and current.choices:
            current.selected = (current.selected + step) % len(current.choices)

    def choose(self, index: int) -> bool:
        """Valide le choix ``index`` : ses actions, puis ses étapes (``then``),
        puis la suite du dialogue.

        Returns:
            ``False`` s'il n'y a pas de tel choix.
        """
        current = self.current
        if current is None or not 0 <= index < len(current.choices):
            return False
        text, choice = current.choices[index]
        current.choices = []
        self.engine.events.emit("dialog.choice", current.key, index, text)
        if self._finish(choice, current):
            then = choice.get("then")
            if isinstance(then, list) and then:
                current._stack.append([then, 0])
            self._continue(current)
        return True

    def close(self) -> None:
        """Ferme le dialogue."""
        current = self.current
        self._clear()
        if current is not None:
            self.engine.events.emit("dialog.ended", current.key, current.entity)

    def talk(self) -> bool:
        """Le joueur parle à ce qui est devant lui (zone, sinon entité la plus proche).

        Returns:
            ``True`` si un dialogue s'est ouvert.
        """
        entities = getattr(self.engine, "entities", None)
        actor = entities.player if entities is not None else None
        if actor is None:
            return False
        player = actor.entity
        collision = getattr(self.engine, "collision", None)
        if collision is not None:
            for zone in collision.zones_of(player):
                key = _first(zone.properties, ZONE_KEYS)
                if key and self.start(key, _first(zone.properties, ZONE_SPEAKER_KEYS)):
                    return True
        found = self.nearest(player)
        if found is None:
            return False
        entity, dialogue = found
        scripts = getattr(self.engine, "scripts", None)
        if scripts is not None and scripts.interact(entity, player):
            return True                                 # le script s'en est occupé
        return dialogue is not None and self.start(dialogue[0], dialogue[1], entity)

    def nearest(self, player: EntityData) -> tuple[EntityData, tuple[str, str] | None] | None:
        """Entité la plus proche de ``player``, à portée de voix, qui parle
        (dialogue) ou réagit à l'action (script avec ``on_interact``) ;
        ``(entité, (clé, nom) ou None)``."""
        scene = self.engine.scene
        if scene is None:
            return None
        scripts = getattr(self.engine, "scripts", None)
        best, best_distance = None, TALK_DISTANCE
        for entity in scene.all_entities():
            if entity is player or roles.is_player(entity):
                continue
            dialogue = dialogue_of(entity)
            if dialogue is None and not (scripts is not None
                                         and scripts.handles(entity, "on_interact")):
                continue
            distance = math.hypot(entity.x - player.x, entity.y - player.y)
            if distance <= best_distance:
                best, best_distance = (entity, dialogue), distance
        return best

    # --- interne ----------------------------------------------------------

    def _localized(self, text: str) -> str:
        language = getattr(self.engine, "language", None)
        return language.text(text) if language is not None and text else text

    def _open(self, dialogue: Dialogue) -> bool:
        """Ouvre ``dialogue`` s'il a quelque chose à montrer."""
        self._clear()
        dialogue._stack = [[dialogue.steps, 0]]
        if not self._next(dialogue):
            return False
        self.current, self.index, self.shown = dialogue, 0, 0.0
        self.engine.events.emit("dialog.started", dialogue.key, dialogue.entity)
        self._shown(dialogue)
        return True

    def _shown(self, dialogue: Dialogue) -> None:
        dialogue.lines.append(dialogue.text)
        self.engine.events.emit("dialog.line", dialogue.text)
        if dialogue.choices:
            self.engine.events.emit("dialog.choices", [t for t, _ in dialogue.choices])

    def _continue(self, dialogue: Dialogue) -> None:
        """Passe à la réplique ou aux choix suivants, ou ferme le dialogue."""
        if self.current is not dialogue:            # une action a ouvert autre chose
            return
        previous = dialogue.text
        if self._next(dialogue):
            self.index += 1
            self.shown = float(len(previous)) if dialogue.text is previous and \
                dialogue.choices else 0.0
            self._layout_key = None
            self._shown(dialogue)
        elif self.current is dialogue:
            self.close()

    def _test(self, condition: Any, dialogue: Dialogue) -> bool:
        actions = getattr(self.engine, "actions", None)
        if actions is None:
            return True
        return actions.test(condition, entity=dialogue.entity,
                            source=f"dialogue {dialogue.key}")

    def _finish(self, node: dict, dialogue: Dialogue) -> bool:
        """Actions, ``goto`` et ``end`` d'une étape ou d'un choix.

        Returns:
            ``False`` si le dialogue s'arrête là (fin, ou une action a
            ouvert autre chose).
        """
        if node.get("actions") is not None:
            actions = getattr(self.engine, "actions", None)
            if actions is not None:
                actions.run(node["actions"], entity=dialogue.entity,
                            source=f"dialogue {dialogue.key}")
            if self.current is not dialogue and self.current is not None:
                return False                          # une action a ouvert un autre dialogue
        if node.get("end"):
            if self.current is dialogue:
                self.close()
            return False
        goto = node.get("goto")
        if isinstance(goto, str) and goto:
            language = getattr(self.engine, "language", None)
            steps = language.dialogue(goto) if language is not None else []
            if not steps:
                log.warning("Dialogue « %s » : suite inconnue « %s »", dialogue.key, goto)
            dialogue._stack[:] = [[steps, 0]]
        return True

    def _next(self, dialogue: Dialogue) -> bool:
        """Avance jusqu'à la prochaine réplique ou aux prochains choix.

        Returns:
            ``False`` si le dialogue est fini.
        """
        stack = dialogue._stack
        budget = MAX_STEPS
        while stack:
            budget -= 1
            if budget < 0:
                log.warning("Dialogue « %s » : trop d'étapes sans réplique, arrêté", dialogue.key)
                return False
            frame = stack[-1]
            steps, i = frame
            if i >= len(steps):
                stack.pop()
                continue
            frame[1] = i + 1
            step = steps[i]
            sort = fmt.kind(step)
            if sort is None:
                log.warning("Dialogue « %s » : étape illisible %r", dialogue.key, step)
                continue
            if isinstance(step, str):
                dialogue.text, dialogue.name, dialogue._after = step, dialogue.speaker, None
                return True
            if sort == "branch":
                branch = step.get("then" if self._test(step.get("if", True), dialogue) else "else")
                if isinstance(branch, list) and branch:
                    stack.append([branch, 0])
                continue
            if "if" in step and not self._test(step["if"], dialogue):
                continue
            name = self._localized(str(step["speaker"])) if step.get("speaker") else dialogue.speaker
            if sort == "line":
                dialogue.text, dialogue.name, dialogue._after = str(step["text"]), name, step
                return True
            if sort == "choice":
                options = [(str(c.get("text", "")), c) for c in step.get("choices") or []
                           if isinstance(c, dict)
                           and ("if" not in c or self._test(c["if"], dialogue))]
                if not options:
                    continue
                if step.get("text"):
                    dialogue.text, dialogue.name = str(step["text"]), name
                dialogue.choices, dialogue.selected, dialogue._after = options, 0, None
                return True
            if not self._finish(step, dialogue):           # "do" : actions seules
                return False
        return False

    def _clear(self) -> None:
        self.current = None
        self.index, self.shown = 0, 0.0
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self._owner)
        self._layout_key = self._text = self._more = None

    # --- bulle ------------------------------------------------------------

    def _draw(self) -> None:
        render = getattr(self.engine, "render", None)
        if render is None or self.current is None:
            return
        layout = self._layout()
        key = (id(self.current), self.index, layout, self._visible_choices(), self.selected)
        if key != self._layout_key:
            render.remove_owner(self._owner)
            self._build(render, *layout)
            self._layout_key = key
        self._text.set(text=self.visible_text)
        self._more.set(visible=self.complete and not self.choices)

    def _visible_choices(self) -> tuple[str, ...]:
        """Choix à dessiner : une fois la réplique entièrement écrite."""
        return tuple(self.choices) if self.complete else ()

    def _anchor(self) -> tuple[float, float] | None:
        """Haut et bas de l'entité qui parle, à l'écran : ``(x, haut, bas)``."""
        entity = self.current.entity if self.current is not None else None
        camera = getattr(self.engine, "camera", None)
        if entity is None or camera is None:
            return None
        half = self._half_height(entity)
        x, top = camera.world_to_screen(entity.x, entity.y - half)
        _, bottom = camera.world_to_screen(entity.x, entity.y + half)
        return round(x), round(top), round(bottom)

    def _half_height(self, entity: EntityData) -> float:
        _, sy, _ = transform(entity)
        animation = entity.get_component("Animation")
        sprite = entity.get_component("Sprite")
        resources = self.engine.resources
        if animation is not None and animation.props.get("sheet"):
            data = resources.image(animation.props["sheet"])
            if data is not None:
                return data.height / max(1, int(animation.props.get("rows", 1))) * sy / 2
        if sprite is not None and sprite.props.get("asset"):
            data = resources.image(sprite.props["asset"])
            if data is not None:
                return data.height * sy / 2
        return 8.0 * sy

    def _layout(self) -> tuple:
        """Rectangle de la bulle, position de la queue, largeur du texte."""
        render = self.engine.render
        view_w, view_h = self.engine.view_size
        anchor = self._anchor()
        speaker = self.current.name
        if anchor is None:
            text_w = min(view_w - 2 * (MARGIN + PADDING) - 48, BOX_WIDTH - 2 * PADDING)
        else:
            text_w = min(view_w - 2 * (MARGIN + PADDING), BUBBLE_WIDTH - 2 * PADDING)
        tw, th = render.measure_text(self.line, TEXT_SIZE, text_w)
        for choice in self._visible_choices():
            cw, ch = render.measure_text(CHOICE_MARK + choice, TEXT_SIZE, text_w)
            tw, th = max(tw, cw), th + ch + CHOICE_GAP
        name_h = 0.0
        if speaker:
            nw, nh = render.measure_text(speaker, NAME_SIZE)
            tw, name_h = max(tw, nw), nh + 4
        if anchor is None:                                      # cadre en bas de l'écran
            w = text_w + 2 * PADDING
            h = max(th + name_h + 2 * PADDING, 72.0)
            x, y = (view_w - w) / 2, view_h - MARGIN - 24 - h
            return round(x), round(y), round(w), round(h), None, text_w
        w = max(tw, 48.0) + 2 * PADDING + 12
        h = th + name_h + 2 * PADDING
        ax, top, bottom = anchor
        x = min(max(ax - w / 2, MARGIN), view_w - MARGIN - w)
        y = top - TAIL - h
        tail_y = y + h
        if y < MARGIN:                                          # pas de place au-dessus
            y = bottom + TAIL
            tail_y = y - TAIL
        tail_x = min(max(ax - TAIL / 2, x + PADDING), x + w - PADDING - TAIL)
        return round(x), round(y), round(w), round(h), (round(tail_x), round(tail_y)), text_w

    def _build(self, render, x, y, w, h, tail, text_w) -> None:
        owner, layer = self._owner, DIALOG_LAYER
        render.add_rect(owner, x - 2, y - 2, w + 4, h + 4, BORDER_COLOR, layer=layer)
        if tail is not None:
            render.add_rect(owner, tail[0], tail[1], TAIL, TAIL, BORDER_COLOR, layer=layer)
        render.add_rect(owner, x, y, w, h, FILL_COLOR, layer=layer + 1)
        top = y + PADDING
        name = self.current.name
        if name:
            render.add_text(owner, name, x + PADDING, top, font_size=NAME_SIZE,
                            color=NAME_COLOR, layer=layer + 2)
            top += render.measure_text(name, NAME_SIZE)[1] + 4
        self._text = render.add_text(owner, "", x + PADDING, top, font_size=TEXT_SIZE,
                                     color=TEXT_COLOR, layer=layer + 2, width=text_w)
        top += render.measure_text(self.line, TEXT_SIZE, text_w)[1]
        for i, choice in enumerate(self._visible_choices()):
            chosen = i == self.selected
            text = (CHOICE_MARK if chosen else " " * len(CHOICE_MARK)) + choice
            top += CHOICE_GAP
            render.add_text(owner, text, x + PADDING, top, font_size=TEXT_SIZE,
                            color=NAME_COLOR if chosen else CHOICE_COLOR, layer=layer + 2,
                            width=text_w)
            top += render.measure_text(text, TEXT_SIZE, text_w)[1]
        # Réplique finie : petit carré en bas à droite (pas de glyphe : la
        # police par défaut n'a pas forcément de flèche).
        self._more = render.add_rect(owner, x + w - 12, y + h - 12, 6, 6, NAME_COLOR,
                                     layer=layer + 2)
