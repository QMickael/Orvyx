"""
orvyx/editor/ui/update_notice.py

Annonce d'une nouvelle version d'Orvyx (voir :mod:`orvyx.editor.backend.updates`) :
recherche quelques secondes après l'ouverture de la fenêtre, et quand on
coche le réglage ; message non bloquant.
"""
from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QMessageBox

import orvyx
from orvyx.editor.backend.updates import UpdateChecker
from orvyx.editor.i18n import translate

#: Délai avant la première recherche (ms) : la fenêtre s'ouvre d'abord.
START_DELAY_MS = 3000


def start_update_check(app, window) -> UpdateChecker:
    """Recherche différée, relancée quand le réglage ``updates.check`` est coché."""
    checker = UpdateChecker(app.settings, app.qt_app)          # vit autant que l'application
    checker.available.connect(lambda version: show_update_notice(window, version))
    QTimer.singleShot(START_DELAY_MS, checker.check)
    app.settings.changed.connect(
        lambda key, value: checker.check() if key == "updates.check" and value else None)
    return checker


def show_update_notice(window, version: str) -> QMessageBox:
    """Message (non bloquant) : version disponible et commande de mise à jour."""
    msg = QMessageBox(window)
    msg.setIcon(QMessageBox.Icon.Information)
    msg.setWindowTitle(translate("MainWindow", "Update available"))
    msg.setText(translate("MainWindow", "Orvyx {version} is available (you have {current}).")
                .format(version=version, current=orvyx.__version__))
    msg.setInformativeText(translate("MainWindow", "To update: {command}")
                           .format(command="pip install --upgrade orvyx"))
    msg.open()
    return msg
