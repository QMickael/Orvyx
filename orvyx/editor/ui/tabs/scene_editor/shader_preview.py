"""
shader_preview.py
═════════════════
Aperçu d'un shader du projet dans ScenEd, sans lancer le jeu.

Ouvert par le bouton « Aperçu… » d'un composant **Shader** (le sprite de
l'entité passé par le shader) ou **Shader d'écran** (l'image de la scène,
telle que ScenEd la montre). L'aperçu est animé (``time`` avance), suit les
réglages de l'inspecteur et relit le fichier ``.glsl`` dès qu'il change :
on écrit le shader dans un éditeur, on voit l'effet aussitôt. Une erreur de
compilation s'affiche sous l'image, avec la ligne du fichier.

Le rendu est fait par :mod:`orvyx.runtime.shader_preview` (pyglet, hors écran).
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageDraw
from PySide6.QtCore import QElapsedTimer, Qt, QTimer, Signal
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget,
)

from orvyx.core.scene import ComponentData, EntityData
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.relief_tiles import pil_to_qimage
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.tabs.scene_editor.sprite_images import SpriteImageCache, resolve_asset

log = logging.getLogger(__name__)

# Taille de l'image de l'aperçu (pixels).
PREVIEW_SIZE = (360, 240)
# Images par seconde de l'aperçu animé.
FPS = 25
# Secondes entre deux regards au fichier du shader.
FILE_CHECK = 0.4


def qimage_to_pil(image: QImage) -> Image.Image:
    """QImage → image PIL RGBA (copiée)."""
    image = image.convertToFormat(QImage.Format.Format_RGBA8888)
    data = bytes(image.constBits())[:image.bytesPerLine() * image.height()]
    return Image.frombuffer("RGBA", (image.width(), image.height()), data, "raw", "RGBA",
                            image.bytesPerLine(), 1).copy()


def sample_image(size: tuple[int, int] = PREVIEW_SIZE) -> Image.Image:
    """Image de remplacement : un dégradé et quelques formes colorées."""
    width, height = size
    image = Image.new("RGBA", size)
    draw = ImageDraw.Draw(image)
    for y in range(height):
        t = y / max(1, height - 1)
        draw.line([(0, y), (width, y)], fill=(int(40 + 60 * t), int(70 + 90 * t), int(120 + 80 * t)))
    draw.rectangle([width * 0.1, height * 0.6, width * 0.45, height * 0.9], fill=(70, 150, 60))
    draw.ellipse([width * 0.55, height * 0.2, width * 0.8, height * 0.55], fill=(240, 200, 80))
    draw.polygon([(width * 0.2, height * 0.6), (width * 0.3, height * 0.25),
                  (width * 0.4, height * 0.6)], fill=(180, 70, 60))
    return image


class ShaderPreviewDialog(QDialog):
    """Fenêtre d'aperçu animé d'un composant Shader ou ScreenShader.

    Attributes:
        entity_uid: entité du composant (posé par l'inspecteur).
        type_id: ``"Shader"`` ou ``"ScreenShader"``.
        paused: l'animation est-elle arrêtée ?
        error: message de la dernière erreur (vide : le shader marche).
    """

    # Compatibilité avec l'aperçu des particules (l'inspecteur s'y abonne).
    value_changed = Signal(str, object)

    def __init__(self, comp: ComponentData, entity: EntityData | None, root: str | None,
                 scene_image: Callable[[], QImage | None] | None = None,
                 parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setModal(False)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self._comp = comp
        self._entity = entity
        self._root = root
        self._scene_image = scene_image
        self.entity_uid: str | None = entity.uid if entity is not None else None
        self.type_id = comp.type_id
        self.paused = False
        self.error = ""
        self.time = 0.0
        self._images = SpriteImageCache()
        self._source = ""
        self._source_key: tuple | None = None
        self._checked = 0.0
        self._scene_cache: Image.Image | None = None
        self._failed = ""
        self._build_ui()
        self._clock = QElapsedTimer()
        self._clock.start()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000 // FPS)
        ThemeManager.instance().theme_changed.connect(self._apply_theme)
        self._apply_theme()
        self._retranslate()
        self.refresh()

    # --- interface ------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(Spacing.MD, Spacing.MD, Spacing.MD, Spacing.MD)
        root.setSpacing(Spacing.SM)
        self.view = QLabel()
        self.view.setFixedSize(*PREVIEW_SIZE)
        self.view.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.view, 0, Qt.AlignmentFlag.AlignCenter)
        self.message = QLabel()
        self.message.setWordWrap(True)
        self.message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        root.addWidget(self.message)
        row = QHBoxLayout()
        self.pause_check = QCheckBox()
        self.pause_check.toggled.connect(self._on_pause)
        self.restart_button = QPushButton()
        self.restart_button.clicked.connect(self.restart)
        row.addWidget(self.pause_check)
        row.addStretch(1)
        row.addWidget(self.restart_button)
        root.addLayout(row)

    def _apply_theme(self, *_args) -> None:
        t = ThemeManager.instance()
        color = t.get_color("danger" if self.error else "text.secondary")
        self.message.setStyleSheet(f"color: {color.name()};")

    def _retranslate(self) -> None:
        title = translate("SceneEd", "Screen shader preview") if self.type_id == "ScreenShader" \
            else translate("SceneEd", "Shader preview")
        self.setWindowTitle(title)
        self.pause_check.setText(translate("SceneEd", "Pause"))
        self.restart_button.setText(translate("SceneEd", "Restart"))
        self.restart_button.setToolTip(translate("SceneEd", "Time back to zero"))

    # --- API ------------------------------------------------------------------------

    def set_component(self, comp: ComponentData) -> None:
        """Suit le composant ``comp`` (après une annulation, il est remplacé)."""
        self._comp = comp
        self.refresh()

    def set_entity(self, entity: EntityData | None) -> None:
        """Suit l'entité ``entity`` (son image a pu changer)."""
        self._entity = entity
        self.refresh()

    def restart(self) -> None:
        """Remet le temps du shader à zéro."""
        self.time = 0.0
        self.refresh()

    def refresh(self) -> None:
        """Redessine l'aperçu (réglages, fichier ou image changés)."""
        self._scene_cache = None
        self._read_source(force=True)
        self._render()

    # --- rendu ----------------------------------------------------------------------

    def _on_pause(self, paused: bool) -> None:
        self.paused = paused

    def _tick(self) -> None:
        dt = min(0.1, self._clock.restart() / 1000.0)   # pas de saut après un rendu lent
        self._checked += dt
        changed = False
        if self._checked >= FILE_CHECK:
            self._checked = 0.0
            changed = self._read_source()
        if not self.paused:
            self.time += dt
        if changed or not self.paused:
            self._render()

    def _path(self) -> Path | None:
        return resolve_asset(str(self._comp.props.get("asset") or ""), self._root)

    def _read_source(self, force: bool = False) -> bool:
        """Relit le fichier du shader s'il a changé ; ``True`` s'il a changé."""
        path = self._path()
        try:
            key = (path, path.stat().st_mtime) if path is not None else None
        except OSError:
            key = (path, None)
        if not force and key == self._source_key:
            return False
        self._source_key = key
        try:
            self._source = path.read_text(encoding="utf-8") if path is not None else ""
        except OSError:
            self._source = ""
        return True

    def _input(self) -> Image.Image:
        """Image passée par le shader : le sprite de l'entité, ou la scène."""
        if self.type_id == "ScreenShader":
            if self._scene_cache is None:
                image = self._scene_image() if self._scene_image is not None else None
                self._scene_cache = qimage_to_pil(image) if image is not None and not image.isNull() \
                    else sample_image()
            return self._scene_cache
        image = self._images.frame(self._entity, self._root) if self._entity is not None else None
        if image is None or image.isNull():
            return sample_image((48, 48))
        return qimage_to_pil(image)

    def _render(self) -> None:
        if self._failed:
            return
        if not self._source:
            self._show_message(translate("SceneEd", "Choose a .glsl file in the component."), True)
            self.view.clear()
            return
        from orvyx.runtime.shader_preview import shared_preview
        started = time.perf_counter()
        try:
            preview = shared_preview(PREVIEW_SIZE)
            preview.line_format = translate("SceneEd", "line {line}: {message}")
            preview.no_effect_format = translate("SceneEd", "no function “{signature}”")
            result = preview.render(self._input(), self._source, dict(self._comp.props),
                                    time=self.time, screen=self.type_id == "ScreenShader")
        except RuntimeError as e:
            self._failed = str(e)
            self._show_message(translate("SceneEd", "No preview: {error}").format(error=e), True)
            self._timer.stop()
            return
        log.debug("Aperçu du shader : %.1f ms", (time.perf_counter() - started) * 1000)
        self.view.setPixmap(QPixmap.fromImage(pil_to_qimage(result)))
        path = self._path()
        if preview.error:
            self._show_message(f"{path.name if path else ''} : {preview.error}", True)
        else:
            self._show_message(path.name if path else "", False)

    def _show_message(self, text: str, error: bool) -> None:
        self.error = text if error else ""
        self.message.setText(text)
        self._apply_theme()

    def closeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Arrête l'animation avant de fermer la fenêtre."""
        self._timer.stop()
        super().closeEvent(event)
