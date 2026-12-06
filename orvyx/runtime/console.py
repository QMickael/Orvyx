"""Journal du jeu pour la console de l'éditeur.

Quand l'éditeur lance le jeu, il pose la variable :data:`CONSOLE_ENV` ; le
jeu écrit alors chaque message du journal ``logging`` (niveau INFO et plus)
sur sa sortie d'erreur, une ligne par message : :data:`MARKER` suivi d'un
objet JSON ``{"level", "module", "message"}`` (le message garde sa trace
Python, s'il en a une). L'éditeur les distingue ainsi de la sortie ordinaire
(``print``) et des erreurs non rattrapées, qu'il lit aussi.

Rien n'est envoyé au jeu : la console ne fait que lire.
"""

from __future__ import annotations

import json
import logging
import os
import sys

#: Variable d'environnement posée par l'éditeur : le jeu écrit son journal pour la console.
CONSOLE_ENV = "ORVYX_CONSOLE"
#: Début d'une ligne de journal (caractère « séparateur d'enregistrement »).
MARKER = "\x1eORVYX-LOG "


class ConsoleHandler(logging.Handler):
    """Écrit chaque message en une ligne :data:`MARKER` + JSON."""

    def __init__(self, stream=None) -> None:
        super().__init__(logging.INFO)
        self.stream = stream

    def emit(self, record: logging.LogRecord) -> None:
        """Écrit ``record`` (avec sa trace s'il en a une)."""
        try:
            message = record.getMessage()
            if record.exc_info:
                message += "\n" + logging.Formatter().formatException(record.exc_info)
            elif record.exc_text:
                message += "\n" + record.exc_text
            line = MARKER + json.dumps({"level": record.levelname, "module": record.name,
                                        "message": message}, ensure_ascii=False)
            stream = self.stream or sys.stderr
            stream.write(line + "\n")
            stream.flush()
        except Exception:  # noqa: BLE001 — le journal ne doit jamais arrêter le jeu
            self.handleError(record)


def install(environ=None) -> ConsoleHandler | None:
    """Branche :class:`ConsoleHandler` sur le journal racine si l'éditeur l'a
    demandé (:data:`CONSOLE_ENV`) ; ``None`` sinon. Les avertissements Python
    (``warnings``) passent aussi par le journal."""
    environ = os.environ if environ is None else environ
    if not environ.get(CONSOLE_ENV):
        return None
    root = logging.getLogger()
    for handler in root.handlers:
        if isinstance(handler, ConsoleHandler):
            return handler
    handler = ConsoleHandler()
    root.addHandler(handler)
    if root.level == logging.NOTSET or root.level > logging.INFO:
        root.setLevel(logging.INFO)
    logging.captureWarnings(True)
    return handler
