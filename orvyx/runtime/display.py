"""Affichage du jeu : écran réel, ou rendu hors écran (EGL) sans écran.

pyglet choisit son type de fenêtre au premier import de ``pyglet.window`` :
le mode hors écran doit donc être décidé avant. ``orvyx.runtime`` le fait à
son import (voir :func:`use_headless`) : sans écran, ses modules s'importent
et le rendu fonctionne quand même (tests, captures, intégration continue).
"""

from __future__ import annotations

import os
import sys


def has_display() -> bool:
    """Un écran est-il disponible ? (X11 ou Wayland sous Linux ; toujours vrai ailleurs)."""
    if not sys.platform.startswith("linux"):
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def use_headless() -> bool:
    """Passe pyglet en rendu hors écran (EGL).

    Returns:
        ``True`` si le mode est actif ; ``False`` si ``pyglet.window`` était déjà
        importé avec un vrai affichage (trop tard pour changer).
    """
    import pyglet
    if "pyglet.window" in sys.modules and not pyglet.options.headless:
        return False
    pyglet.options.headless = True
    return True


def is_headless() -> bool:
    """pyglet dessine-t-il hors écran ?"""
    pyglet = sys.modules.get("pyglet")
    return bool(pyglet is not None and pyglet.options.headless)
