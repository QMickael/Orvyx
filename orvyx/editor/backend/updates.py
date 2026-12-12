"""
orvyx/editor/backend/updates.py

``UpdateChecker`` : une version d'Orvyx plus récente est-elle sur PyPI ?

Seulement si le réglage ``updates.check`` est coché (il ne l'est pas par
défaut), et au plus une fois par jour. La seule requête est un GET de
:data:`PYPI_URL`, sans autre donnée que la version d'Orvyx (dans
l'en-tête User-Agent). Une version n'est annoncée qu'une fois
(``updates.notified``) ; les préversions (``0.3.0rc1``…) sont ignorées.

    checker = UpdateChecker(app.settings)
    checker.available.connect(lambda version: ...)
    checker.check()
"""
from __future__ import annotations

import json
import logging
import re
import time

from PySide6.QtCore import QObject, QUrl, Signal

import orvyx

log = logging.getLogger(__name__)

PYPI_URL = "https://pypi.org/pypi/orvyx/json"
#: Délai minimal entre deux recherches (s).
CHECK_INTERVAL = 24 * 3600
#: Délai de réponse de PyPI (ms).
TIMEOUT_MS = 10_000


def parse_version(text: str) -> tuple[int, ...] | None:
    """``"0.2.0"`` → ``(0, 2, 0)`` ; une préversion ou un texte illisible : ``None``."""
    match = re.fullmatch(r"(\d+(?:\.\d+){0,3})(?:\.post\d+)?", (text or "").strip())
    if match is None:
        return None
    parts = tuple(int(p) for p in match.group(1).split("."))
    return parts + (0,) * (3 - len(parts)) if len(parts) < 3 else parts


def is_newer(latest: str, current: str) -> bool:
    """``latest`` est-elle une version stable plus récente que ``current`` ?"""
    new = parse_version(latest)
    if new is None:
        return False
    base = re.split(r"(?:a|b|rc|\.dev)\d*", current or "")[0]
    old = parse_version(base) or (0, 0, 0)
    pre_release = base != (current or "")              # 0.2.0.dev3 : avant 0.2.0
    return new > old or (new == old and pre_release)


class UpdateChecker(QObject):
    """Signal ``available(str)`` : une version plus récente, pas encore annoncée."""

    available = Signal(str)

    def __init__(self, settings, parent: QObject | None = None):
        super().__init__(parent)
        self.settings = settings
        self._network = None
        self._reply = None

    def due(self) -> bool:
        """Faut-il chercher maintenant (réglage coché, dernière recherche il y a un jour) ?"""
        if not self.settings.get("updates.check"):
            return False
        return time.time() - self.settings.get("updates.last_check") >= CHECK_INTERVAL

    def check(self) -> bool:
        """Lance la recherche si elle est due (voir :meth:`due`) ; ``True`` si lancée."""
        if not self.due():
            return False
        from PySide6.QtNetwork import QNetworkAccessManager, QNetworkRequest
        if self._network is None:
            self._network = QNetworkAccessManager(self)
        request = QNetworkRequest(QUrl(PYPI_URL))
        request.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader, f"Orvyx/{orvyx.__version__}")
        request.setTransferTimeout(TIMEOUT_MS)
        self._reply = self._network.get(request)
        self._reply.finished.connect(self._on_finished)
        return True

    def _on_finished(self) -> None:
        reply, self._reply = self._reply, None
        if reply is None:
            return
        try:
            from PySide6.QtNetwork import QNetworkReply
            if reply.error() != QNetworkReply.NetworkError.NoError:
                log.info("Recherche de mise à jour impossible : %s", reply.errorString())
                return
            self.handle(bytes(reply.readAll()))
        finally:
            reply.deleteLater()

    def handle(self, data: bytes) -> str | None:
        """Lit la réponse de PyPI ; renvoie (et annonce) la nouvelle version, sinon ``None``."""
        self.settings.set("updates.last_check", int(time.time()))
        try:
            latest = json.loads(data)["info"]["version"]
        except (ValueError, KeyError, TypeError):
            log.info("Réponse de PyPI illisible")
            return None
        if not isinstance(latest, str) or not is_newer(latest, orvyx.__version__):
            return None
        if self.settings.get("updates.notified") == latest:
            return None                               # déjà annoncée
        self.settings.set("updates.notified", latest)
        self.available.emit(latest)
        return latest
