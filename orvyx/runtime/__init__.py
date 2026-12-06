"""Moteur de jeu Orvyx (pyglet 3 + pymunk 7).

Sans écran, ou pendant un test de démarrage (``ORVYX_SELF_TEST``), pyglet
est passé en rendu hors écran dès cet import (voir :mod:`orvyx.runtime.display`).
"""

import os as _os

from orvyx.runtime.display import has_display, use_headless

if not has_display() or _os.environ.get("ORVYX_SELF_TEST", "").strip() not in ("", "0"):
    use_headless()
