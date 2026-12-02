"""Moteur de jeu Orvyx (pyglet 3 + pymunk 7).

Sans écran, pyglet est passé en rendu hors écran dès cet import (voir
:mod:`orvyx.runtime.display`).
"""

from orvyx.runtime.display import has_display, use_headless

if not has_display():
    use_headless()
