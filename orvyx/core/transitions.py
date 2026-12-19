"""Styles des transitions entre scènes (pur Python, sans pyglet).

Le voile d'une transition couvre l'écran puis le découvre (voir
:mod:`orvyx.runtime.managers.transition`) ; son **style** dit comment :

============  ===================  ==============================================
Style         Aussi                Le voile…
============  ===================  ==============================================
``fade``      ``fondu``            s'opacifie partout à la fois (par défaut)
``dissolve``  ``dissolution``      tombe en carrés, au hasard
``wipe``      ``balayage``         balaie l'écran de gauche à droite
``circle``    ``iris``, ``cercle``  se referme en cercle vers le centre
``diamond``   ``losange``          se referme en losange vers le centre
``blinds``    ``stores``           descend en bandes, comme des stores
============  ===================  ==============================================
"""

from __future__ import annotations

#: Styles, dans l'ordre du shader du voile (leur numéro).
STYLES = ("fade", "dissolve", "wipe", "circle", "diamond", "blinds")
#: Autres noms acceptés.
ALIASES = {"fondu": "fade", "dissolution": "dissolve", "balayage": "wipe", "iris": "circle",
           "cercle": "circle", "losange": "diamond", "stores": "blinds"}


def transition_style(name) -> str | None:
    """Nom d'un style (``"Iris"``, ``"stores"``…) → style de :data:`STYLES`,
    ``None`` s'il est inconnu."""
    if not isinstance(name, str):
        return None
    key = name.strip().lower()
    key = ALIASES.get(key, key)
    return key if key in STYLES else None
