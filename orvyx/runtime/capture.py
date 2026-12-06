"""Capture d'écran d'un jeu, avec ou sans écran.

Joue un projet image par image, à vitesse fixe (sans horloge réelle), puis
enregistre la dernière image en PNG. Sert aux tests du rendu et aux images de
la documentation :

.. code-block:: python

    from orvyx.runtime import capture

    capture.capture("~/Bureau/demo_rpg", "village.png", seconds=1.5)

Sans affichage (serveur, intégration continue), pyglet dessine hors écran
grâce à EGL (voir :mod:`orvyx.runtime.display`).
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path

from orvyx.runtime.display import has_display, use_headless

Action = Callable[["object"], None]


def capture(project: str | Path, output: str | Path, seconds: float = 1.0, *,
            actions: Mapping[float, Action] | None = None,
            headless: bool | None = None) -> Path:
    """Joue ``seconds`` secondes du projet puis enregistre l'image affichée.

    Args:
        project: dossier du projet (ou un fichier qu'il contient).
        output: fichier PNG à écrire (dossiers créés au besoin).
        seconds: durée de jeu avant la capture (au moins une image).
        actions: ``{instant: fonction(engine)}`` appelées à l'instant donné
            (en secondes de jeu), avant la mise à jour de cette image —
            appuyer sur une touche, déplacer la caméra…
        headless: rendu hors écran ; ``None`` : seulement s'il n'y a pas d'écran.

    Returns:
        Le chemin du PNG écrit.

    Raises:
        RuntimeError: pas de contexte OpenGL (ni écran ni EGL).
    """
    if headless is None:
        headless = not has_display()
    if headless:
        use_headless()

    import pyglet

    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    from orvyx.runtime.window import GameWindow

    root = Path(project).expanduser()
    if root.is_file():
        root = root.parent
    engine = Engine(Project.load(root))
    engine.preferences.enabled = False          # l'image ne dépend pas des réglages du joueur
    try:
        window = GameWindow(engine, visible=False, fullscreen=False)
    except Exception as e:  # noqa: BLE001 — pilote absent : message clair
        raise RuntimeError(f"Pas de contexte OpenGL pour la capture : {e}") from e

    pending = sorted((actions or {}).items())
    dt = 1.0 / engine.project.fps
    frames = max(1, round(seconds / dt))
    output = Path(output).expanduser()
    try:
        engine.start()
        for frame in range(frames):
            now = frame * dt
            while pending and pending[0][0] <= now + 1e-9:
                pending.pop(0)[1](engine)
            engine.update(dt)
            if not engine.running:
                break
        output.parent.mkdir(parents=True, exist_ok=True)
        _draw_offscreen(window).save(str(output))
    finally:
        engine.stop()
        window.close()
        pyglet.clock.tick()             # laisse pyglet finir de fermer la fenêtre
    return output


def _draw_offscreen(window):
    """Dessine une image de la fenêtre dans une texture et la renvoie.

    Le tampon d'une fenêtre invisible n'est pas garanti (sous X11, on y lit ce
    qu'il y a sur l'écran) : l'image est dessinée dans un framebuffer à part.
    """
    from pyglet.graphics.framebuffer import Framebuffer
    from pyglet.graphics.texture import Texture

    window.switch_to()
    width, height = window.get_framebuffer_size()
    texture = Texture.create(width, height)
    framebuffer = Framebuffer()
    try:
        framebuffer.attach_texture(texture)
        with framebuffer:
            window.on_draw()
        return _opaque(texture.get_image_data())
    finally:
        framebuffer.delete()


def _opaque(image):
    """Copie de ``image`` sans transparence : le mélange des éléments
    translucides (fondu, menus) laisse un alpha incomplet dans le tampon, que
    l'écran ignore mais qu'un PNG garderait."""
    from pyglet.image import ImageData

    pitch = image.width * 4
    data = bytearray(image.get_bytes("RGBA", pitch))
    data[3::4] = b"\xff" * (len(data) // 4)
    return ImageData(image.width, image.height, "RGBA", bytes(data), pitch)
