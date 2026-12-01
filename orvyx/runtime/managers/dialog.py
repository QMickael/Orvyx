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
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass

from orvyx.core.scene import EntityData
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


@dataclass
class Dialogue:
    """Un dialogue en cours.

    Attributes:
        key: clé du dialogue (vide pour un texte passé directement).
        lines: répliques, déjà traduites.
        speaker: nom affiché, déjà traduit.
        entity: qui parle (bulle au-dessus de lui) ; ``None`` : cadre en bas.
    """

    key: str
    lines: list[str]
    speaker: str = ""
    entity: EntityData | None = None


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
        return self.current.lines[self.index] if self.current is not None else ""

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
            ``False`` si ce dialogue n'a aucune réplique.
        """
        language = getattr(self.engine, "language", None)
        lines = language.lines(key) if language is not None else []
        if not lines:
            log.warning("Dialogue sans répliques : %s", key)
            return False
        self._open(Dialogue(key, lines, self._localized(speaker), entity))
        return True

    def say(self, lines: str | list[str], speaker: str = "",
            entity: EntityData | None = None) -> None:
        """Affiche des répliques données directement (traduites si le fichier de langue les connaît)."""
        if isinstance(lines, str):
            lines = [lines]
        if lines:
            self._open(Dialogue("", [self._localized(t) for t in lines], self._localized(speaker), entity))

    def advance(self) -> None:
        """Termine la réplique en cours, ou passe à la suivante (ferme après la dernière)."""
        if self.current is None:
            return
        if not self.complete:
            self.shown = float(len(self.line))
        elif self.index + 1 < len(self.current.lines):
            self.index += 1
            self.shown = 0.0
            self.engine.events.emit("dialog.line", self.line)
        else:
            self.close()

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

    def _open(self, dialogue: Dialogue) -> None:
        self._clear()
        self.current, self.index, self.shown = dialogue, 0, 0.0
        self.engine.events.emit("dialog.started", dialogue.key, dialogue.entity)
        self.engine.events.emit("dialog.line", self.line)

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
        key = (id(self.current), self.index, layout)
        if key != self._layout_key:
            render.remove_owner(self._owner)
            self._build(render, *layout)
            self._layout_key = key
        self._text.set(text=self.visible_text)
        self._more.set(visible=self.complete)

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
        speaker = self.current.speaker
        if anchor is None:
            text_w = min(view_w - 2 * (MARGIN + PADDING) - 48, BOX_WIDTH - 2 * PADDING)
        else:
            text_w = min(view_w - 2 * (MARGIN + PADDING), BUBBLE_WIDTH - 2 * PADDING)
        tw, th = render.measure_text(self.line, TEXT_SIZE, text_w)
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
        if self.current.speaker:
            render.add_text(owner, self.current.speaker, x + PADDING, top, font_size=NAME_SIZE,
                            color=NAME_COLOR, layer=layer + 2)
            top += render.measure_text(self.current.speaker, NAME_SIZE)[1] + 4
        self._text = render.add_text(owner, "", x + PADDING, top, font_size=TEXT_SIZE,
                                     color=TEXT_COLOR, layer=layer + 2, width=text_w)
        # Réplique finie : petit carré en bas à droite (pas de glyphe : la
        # police par défaut n'a pas forcément de flèche).
        self._more = render.add_rect(owner, x + w - 12, y + h - 12, 6, 6, NAME_COLOR,
                                     layer=layer + 2)
