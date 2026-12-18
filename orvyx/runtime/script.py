"""Comportements écrits par le joueur : la classe :class:`Behaviour`.

Un script de jeu (fichier ``.py`` du projet, donné au composant ``Script``
d'une entité) définit une classe dérivée de :class:`Behaviour` ; le moteur
en crée une instance par entité et appelle ses méthodes :

.. code-block:: python

    from orvyx.runtime.script import Behaviour

    class Coffre(Behaviour):
        def on_interact(self, player):
            if self.state.get("ouvert"):
                self.say("coffre.vide")
            else:
                self.state["ouvert"] = True
                self.burst("étincelles")
                self.say("coffre.ouvert")
            return True

Méthodes appelées par le moteur (toutes facultatives) :

- :meth:`~Behaviour.start` : une fois, à la première image de la scène ;
- :meth:`~Behaviour.update` : à chaque image (sauf jeu en pause) ;
- :meth:`~Behaviour.on_interact` : le joueur appuie sur Action devant l'entité ;
- :meth:`~Behaviour.on_zone_enter`, :meth:`~Behaviour.on_zone_exit` :
  l'entité entre dans une zone de la carte (ou en sort) ;
- :meth:`~Behaviour.on_collision` : l'entité touche un mur ou une autre entité ;
- :meth:`~Behaviour.on_dialog_end` : un dialogue de l'entité vient de finir ;
- :meth:`~Behaviour.stop` : la scène se termine.

Si le script a une erreur, elle est écrite dans le journal et ce comportement
s'arrête ; le reste du jeu continue.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from orvyx.runtime.tree import translate

if TYPE_CHECKING:
    from orvyx.core.scene import EntityData
    from orvyx.runtime.engine import Engine


class Behaviour:
    """Comportement d'une entité.

    Attributes:
        engine: le moteur (tous les managers : ``self.engine.camera``…).
        entity: l'entité de la scène qui porte le script.
    """

    def __init__(self, engine: Engine, entity: EntityData) -> None:
        self.engine = engine
        self.entity = entity

    # --- méthodes appelées par le moteur ------------------------------------

    def start(self) -> None:
        """La scène commence (tous les managers sont prêts)."""

    def update(self, dt: float) -> None:
        """Une image a passé (``dt`` secondes)."""

    def stop(self) -> None:
        """La scène se termine."""

    def on_reload(self) -> None:
        """Le fichier du script vient d'être modifié et relu pendant le jeu.

        L'instance est neuve, mais elle a repris les attributs de l'ancienne
        (et ``self.state`` ne change pas) ; :meth:`start` n'est pas rappelé.
        """

    def on_interact(self, player: EntityData) -> bool | None:
        """Le joueur appuie sur Action devant l'entité.

        Returns:
            ``True`` si le script s'en est occupé : le dialogue de l'entité
            (composant ``Dialogue``) n'est alors pas ouvert.
        """
        return None

    def on_zone_enter(self, zone) -> None:
        """L'entité entre dans la zone ``zone`` (``zone.name``, ``zone.properties``)."""

    def on_zone_exit(self, zone) -> None:
        """L'entité sort de la zone ``zone``."""

    def on_collision(self, other) -> None:
        """L'entité touche ``other`` (``other.kind`` : ``"wall"``, ``"entity"``…)."""

    def on_dialog_end(self, key: str) -> None:
        """Le dialogue ``key`` de l'entité vient de se fermer."""

    # --- raccourcis -------------------------------------------------------

    @property
    def name(self) -> str:
        """Nom de l'entité."""
        return self.entity.name

    @property
    def x(self) -> float:
        """Position horizontale (pixels du monde)."""
        return self.entity.x

    @property
    def y(self) -> float:
        """Position verticale (pixels du monde, vers le bas)."""
        return self.entity.y

    def move_to(self, x: float, y: float) -> None:
        """Place l'entité (et ses sous-entités) en ``(x, y)``."""
        translate(self.entity, x - self.entity.x, y - self.entity.y)

    @property
    def player(self) -> EntityData | None:
        """L'entité du joueur."""
        entities = getattr(self.engine, "entities", None)
        actor = entities.player if entities is not None else None
        return actor.entity if actor is not None else None

    @property
    def moving(self) -> bool:
        """L'entité (joueur, PNJ) se déplace-t-elle ?"""
        entities = getattr(self.engine, "entities", None)
        actor = entities.find(self.entity.uid) if entities is not None else None
        return bool(actor is not None and actor.moving)

    @property
    def state(self) -> dict[str, Any]:
        """Mémoire de cette entité, gardée quand on revient dans la scène
        (remise à zéro par « Nouvelle partie »)."""
        return self.engine.scripts.state_of(self.entity)

    @property
    def game(self) -> dict[str, Any]:
        """Mémoire de toute la partie, partagée par les scripts (quêtes…)."""
        return self.engine.scripts.game

    def find(self, name: str) -> EntityData | None:
        """Entité de la scène nommée ``name``."""
        scene = self.engine.scene
        if scene is None:
            return None
        return next((e for e in scene.all_entities() if e.name == name), None)

    def text(self, key: str, **values) -> str:
        """Texte ``key`` dans la langue du jeu (voir le LanguageManager)."""
        language = getattr(self.engine, "language", None)
        return language.text(key, **values) if language is not None else key

    def say(self, lines: str | list[str], speaker: str | None = None, **values) -> None:
        """Bulle au-dessus de l'entité ; chaque réplique est traduite, ``{nom}``
        remplacés par ``values``. ``speaker`` : nom affiché (par défaut, celui de l'entité)."""
        lines = [lines] if isinstance(lines, str) else list(lines)
        self.engine.dialog.say([self.text(line, **values) for line in lines],
                               self.entity.name if speaker is None else speaker, self.entity)

    def talk(self, key: str, speaker: str | None = None) -> bool:
        """Ouvre le dialogue ``key`` du fichier de langue, dans une bulle au-dessus de l'entité."""
        return self.engine.dialog.start(key, self.entity.name if speaker is None else speaker,
                                        self.entity)

    def pressed(self, action: str) -> bool:
        """L'action d'entrée ``action`` (``"dash"``, ``"attack"``…, voir la section
        ``input`` du manifeste) vient-elle d'être déclenchée (une seule image) ?"""
        return self.engine.input.pressed(action)

    def held(self, action: str) -> bool:
        """L'action d'entrée ``action`` est-elle tenue pendant cette image ?"""
        return self.engine.input.is_down(action)

    def play_sound(self, path: str, volume: float = 1.0) -> None:
        """Joue un bruitage (chemin relatif au projet)."""
        self.engine.sound.play(path, volume)

    def burst(self, effect: str, count: int | None = None, dx: float = 0.0,
              dy: float = 0.0) -> None:
        """Gerbe de particules sur l'entité (décalée de ``dx``, ``dy``)."""
        self.engine.particles.burst(effect, self.x + dx, self.y + dy, count)

    def emit(self, effect: str, **options):
        """Émetteur de particules qui suit l'entité (voir :meth:`.ParticleManager.emit`)."""
        return self.engine.particles.emit(effect, entity=self.entity, **options)

    def weather(self, effect: str | None, intensity: float = 1.0, fade: float = 1.0) -> bool:
        """Change la météo : ``"neige"``, ``"pluie"``, ``None`` (arrêt), avec
        un fondu de ``fade`` secondes ; jusqu'au prochain changement de scène
        (voir :class:`~orvyx.runtime.managers.weather.WeatherManager`)."""
        return self.engine.weather.set(effect, intensity, fade)

    def ambience(self, settings: dict | None, fade: float = 0.0) -> None:
        """Change l'éclairage et les effets d'écran de la scène, peu à peu en
        ``fade`` secondes : ``self.ambience({"ambient": "#202848"}, fade=5)``
        fait tomber la nuit ; ``None`` revient à l'ambiance de la scène (voir
        :class:`~orvyx.runtime.managers.lighting.LightingManager`)."""
        self.engine.lighting.set_ambience(settings, fade)

    def run(self, actions) -> bool:
        """Exécute des actions sans script (voir :mod:`orvyx.runtime.actions`) ;
        ``"self"`` y désigne cette entité.

        Returns:
            ``True`` si toutes se sont faites.
        """
        return self.engine.actions.run(actions, entity=self.entity)

    def check(self, condition) -> bool:
        """Évalue une condition sans script (voir :mod:`orvyx.runtime.actions`)."""
        return self.engine.actions.test(condition, entity=self.entity)
