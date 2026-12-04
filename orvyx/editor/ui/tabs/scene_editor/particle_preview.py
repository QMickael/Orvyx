"""
orvyx/editor/ui/tabs/scene_editor/particle_preview.py

Aperçu des particules de ScenEd : une fenêtre qui anime l'émetteur
``ParticleEmitter`` de l'entité sélectionnée, avec des curseurs (largeur,
hauteur, débit, vitesse, durée de vie, tailles, gravité) et les boutons
Pause / Rejouer / Rafale.

La simulation est celle du moteur (:class:`orvyx.core.particles.Simulation`).
La fenêtre ne modifie pas la scène elle-même : chaque réglage est envoyé par
:attr:`ParticlePreviewDialog.value_changed` à l'inspecteur, qui l'écrit dans
le composant avec un point d'annulation (un glissement de curseur = une
annulation), puis rappelle :meth:`ParticlePreviewDialog.refresh`.

Couleurs : rôles du ThemeManager ; textes : contextes « ParticlePreview »
et « Components » (libellés des réglages, déjà ceux de l'inspecteur).
"""

from __future__ import annotations

import random

from PySide6.QtCore import QElapsedTimer, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import (
    QDialog, QDoubleSpinBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QSlider,
    QVBoxLayout, QWidget,
)

from orvyx.core import particles as core
from orvyx.core.scene import ComponentData
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager

# Curseurs : (clé du composant, libellé « Components », mini, maxi du curseur, pas).
# La saisie dans le champ peut dépasser le maxi du curseur.
SLIDERS = (
    ("width",      "Width",                0.0, 640.0, 1.0),
    ("height",     "Height",               0.0, 640.0, 1.0),
    ("rate",       "Particles per second", 0.0, 500.0, 1.0),
    ("speed",      "Speed",                0.0, 500.0, 1.0),
    ("life",       "Lifetime (s)",         0.05, 20.0, 0.05),
    ("size_start", "Start size",           0.0, 32.0, 0.5),
    ("size_end",   "End size",             0.0, 32.0, 0.5),
    ("gravity",    "Gravity",           -500.0, 500.0, 5.0),
)

# Agrandissement d'un émetteur ponctuel (pixels du monde → pixels de l'aperçu).
POINT_SCALE = 2.0

# Pas de temps maximal d'une image (fenêtre restée figée).
MAX_DT = 0.1


def _settings(comp: ComponentData) -> dict:
    """Propriétés du composant, réglages de l'effet compris (valeurs affichées)."""
    props = dict(comp.props)
    for f in comp.editor_fields:
        if props.get(f["key"]) is None:
            props[f["key"]] = comp.default_value(f["key"])
    return props


class _View(QWidget):
    """Zone animée : les particules, la zone d'émission, la vue du jeu."""

    def __init__(self, dialog: ParticlePreviewDialog) -> None:
        super().__init__(dialog)
        self._dialog = dialog
        self.setMinimumSize(360, 260)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

    def transform(self) -> tuple[float, float, float]:
        """``(échelle, décalage x, décalage y)`` du monde vers le widget."""
        sim = self._dialog.simulation
        if sim.emitter.screen:
            vw, vh = self._dialog.view_size
            scale = min(self.width() / vw, self.height() / vh)
            return scale, (self.width() - vw * scale) / 2, (self.height() - vh * scale) / 2
        return POINT_SCALE, self.width() / 2, self.height() / 2

    def paintEvent(self, _event) -> None:  # noqa: N802 (API Qt)
        t = ThemeManager.instance()
        painter = QPainter(self)
        painter.fillRect(self.rect(), t.get_color("canvas.bg"))
        scale, ox, oy = self.transform()
        sim = self._dialog.simulation
        border = QPen(t.get_color("canvas.border"))
        border.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(border)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if sim.emitter.screen:
            vw, vh = self._dialog.view_size
            painter.drawRect(QRectF(ox, oy, vw * scale, vh * scale))
        else:
            _x, _y, w, h = sim.zone
            if w > 0 or h > 0:
                painter.drawRect(QRectF(ox - w / 2 * scale, oy - h / 2 * scale,
                                        w * scale, h * scale))
            painter.drawLine(int(ox) - 4, int(oy), int(ox) + 4, int(oy))
            painter.drawLine(int(ox), int(oy) - 4, int(ox), int(oy) + 4)
        painter.setPen(Qt.PenStyle.NoPen)
        for p in sim.particles:                      # un petit carré, comme le moteur
            size = p.size * scale
            r, g, b, a = p.color
            painter.fillRect(QRectF(ox + p.x * scale - size / 2, oy + p.y * scale - size / 2,
                                    size, size), QColor(r, g, b, a))
        painter.end()


class ParticlePreviewDialog(QDialog):
    """Fenêtre d'aperçu animé d'un composant ``ParticleEmitter``.

    Args:
        comp: le composant (lu, jamais modifié ici).
        view_size: taille de la vue du jeu (pixels du monde), pour un effet
            « tout l'écran ».
        seed: graine des tirages (tests).

    Signals:
        value_changed(key, value): un curseur a changé un réglage.
    """

    value_changed = Signal(str, object)

    def __init__(self, comp: ComponentData, view_size: tuple[float, float] = (320.0, 240.0),
                 parent: QWidget | None = None, *, seed: int | None = None) -> None:
        super().__init__(parent)
        self.setModal(False)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self._comp = comp
        # Entité du composant (posé par l'inspecteur).
        self.entity_uid: str | None = None
        self.view_size = (max(1.0, float(view_size[0])), max(1.0, float(view_size[1])))
        self.paused = False
        self._rows: dict[str, tuple[QLabel, QSlider, QDoubleSpinBox, float]] = {}
        self.simulation = core.Simulation(self._make_emitter(), (0, 0, 0, 0), random.Random(seed))
        self.simulation.zone = self._zone()
        self._build_ui()
        self.refresh()
        self.simulation.restart()

        self._clock = QElapsedTimer()
        self._clock.start()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(16)
        ThemeManager.instance().theme_changed.connect(self._apply_theme)
        self._apply_theme()
        self._retranslate()

    # --- interface ------------------------------------------------------------------

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(Spacing.MD, Spacing.MD, Spacing.MD, Spacing.MD)
        root.setSpacing(Spacing.SM)
        self.view = _View(self)
        root.addWidget(self.view, 1)
        self._hint = QLabel()
        self._hint.setObjectName("preview_hint")
        self._hint.setWordWrap(True)
        root.addWidget(self._hint)

        grid = QGridLayout()
        grid.setHorizontalSpacing(Spacing.SM)
        grid.setVerticalSpacing(Spacing.XS)
        for row, (key, _label, lo, hi, step) in enumerate(SLIDERS):
            label = QLabel()
            label.setObjectName("preview_label")
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setRange(round(lo / step), round(hi / step))
            spin = QDoubleSpinBox()
            spin.setDecimals(2)
            spin.setSingleStep(step)
            spin.setRange(min(lo, -1e6) if lo < 0 else lo, 1e6)
            spin.setFixedWidth(84)
            slider.valueChanged.connect(lambda v, k=key, s=step: self._on_slider(k, v * s))
            spin.valueChanged.connect(lambda v, k=key: self._on_spin(k, v))
            grid.addWidget(label, row, 0, Qt.AlignmentFlag.AlignRight)
            grid.addWidget(slider, row, 1)
            grid.addWidget(spin, row, 2)
            self._rows[key] = (label, slider, spin, step)
        grid.setColumnStretch(1, 1)
        root.addLayout(grid)

        buttons = QHBoxLayout()
        buttons.setSpacing(Spacing.SM)
        self.btn_pause = QPushButton()
        self.btn_pause.setCheckable(True)
        self.btn_pause.toggled.connect(self.set_paused)
        self.btn_restart = QPushButton()
        self.btn_restart.clicked.connect(self.restart)
        self.btn_burst = QPushButton()
        self.btn_burst.clicked.connect(self.burst)
        self._count = QLabel()
        self._count.setObjectName("preview_hint")
        self.btn_close = QPushButton()
        self.btn_close.clicked.connect(self.close)
        for b in (self.btn_pause, self.btn_restart, self.btn_burst):
            buttons.addWidget(b)
        buttons.addStretch(1)
        buttons.addWidget(self._count)
        buttons.addWidget(self.btn_close)
        root.addLayout(buttons)
        self.resize(520, 640)

    def _apply_theme(self, *_args) -> None:
        t = ThemeManager.instance()
        self.setStyleSheet(f"""
            QDialog {{ background: {t.get_css("window.bg")}; }}
            QLabel#preview_label {{ color: {t.get_css("text.secondary")}; }}
            QLabel#preview_hint {{ color: {t.get_css("text.dim")}; }}
            QDoubleSpinBox {{
                background: {t.get_css("surface")}; color: {t.get_css("text")};
                border: {Metrics.BORDER}px solid {t.get_css("border")};
                border-radius: {Metrics.RADIUS}px; padding: 0 {Spacing.XS}px;
            }}
            QPushButton {{
                background: {t.get_css("surface")}; color: {t.get_css("text")};
                border: {Metrics.BORDER}px solid {t.get_css("border")};
                border-radius: {Metrics.RADIUS}px; padding: {Spacing.XS}px {Spacing.MD}px;
            }}
            QPushButton:hover {{ background: {t.get_css("surface.hover")}; }}
            QPushButton:checked {{ background: {t.get_css("accent.soft")}; }}
        """)
        self.btn_pause.setIcon(t.get_icon("media.pause"))
        self.btn_restart.setIcon(t.get_icon("media.restart"))
        self.btn_burst.setIcon(t.get_icon("media.burst"))
        self.view.update()

    def _retranslate(self) -> None:
        self.setWindowTitle(translate("ParticlePreview", "Particle preview"))
        for key, label, *_ in SLIDERS:
            self._rows[key][0].setText(translate("Components", label))
        self.btn_pause.setText(translate("ParticlePreview", "Pause"))
        self.btn_restart.setText(translate("ParticlePreview", "Restart"))
        self.btn_burst.setText(translate("ParticlePreview", "Burst"))
        self.btn_burst.setToolTip(translate("ParticlePreview", "Emit one burst now"))
        self.btn_close.setText(translate("ParticlePreview", "Close"))
        self._hint.setText(translate(
            "ParticlePreview",
            "Whole screen: the frame is the game view; width and height are not used.")
            if self.simulation.emitter.screen else translate(
            "ParticlePreview", "Changes apply to the scene right away (Ctrl+Z undoes them)."))
        self._update_count()

    def changeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Langue changée : retraduit la fenêtre."""
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)

    # --- réglages -------------------------------------------------------------------

    @property
    def component(self) -> ComponentData:
        """Le composant affiché."""
        return self._comp

    def set_component(self, comp: ComponentData) -> None:
        """Autre objet composant (après une annulation, la scène est recréée)."""
        self._comp = comp
        self.refresh()

    def _make_emitter(self) -> core.Emitter:
        return core.emitter_from(self._comp.props)

    def _zone(self) -> tuple[float, float, float, float]:
        emitter = self.simulation.emitter
        if emitter.screen:
            vw, vh = self.view_size
            return core.screen_zone(vw / 2, vh / 2, vw, vh)
        return 0.0, 0.0, emitter.width, emitter.height

    def refresh(self) -> None:
        """Relit le composant : curseurs et émetteur (les particules vivantes restent)."""
        values = _settings(self._comp)
        for key, (_label, slider, spin, step) in self._rows.items():
            value = float(values.get(key) or 0.0)
            for w in (slider, spin):
                w.blockSignals(True)
            spin.setValue(value)
            slider.setValue(round(value / step))
            for w in (slider, spin):
                w.blockSignals(False)
        was_screen = self.simulation.emitter.screen
        self.simulation.set_emitter(self._make_emitter())
        self.simulation.zone = self._zone()
        screen = self.simulation.emitter.screen
        for key in ("width", "height"):
            for w in self._rows[key][:3]:
                w.setEnabled(not screen)
        if screen != was_screen and hasattr(self, "_hint"):
            self.restart()
            self._retranslate()
        self.view.update()

    def value(self, key: str) -> float:
        """Valeur affichée d'un réglage."""
        return self._rows[key][2].value()

    def set_value(self, key: str, value: float) -> None:
        """Comme si l'utilisateur réglait ``key`` (curseur ou champ)."""
        self._rows[key][2].setValue(value)

    def _on_slider(self, key: str, value: float) -> None:
        spin = self._rows[key][2]
        if abs(spin.value() - value) > 1e-9:
            spin.setValue(value)                    # → _on_spin

    def _on_spin(self, key: str, value: float) -> None:
        _label, slider, _spin, step = self._rows[key]
        slider.blockSignals(True)
        slider.setValue(round(value / step))
        slider.blockSignals(False)
        current = _settings(self._comp).get(key)
        if current is None or abs(float(current) - value) > 1e-9:
            self.value_changed.emit(key, round(value, 4))

    # --- animation ------------------------------------------------------------------

    def advance(self, dt: float) -> None:
        """Fait vivre l'aperçu ``dt`` secondes (même en pause : pas à pas)."""
        self.simulation.update(dt)
        self._update_count()
        self.view.update()

    def _tick(self) -> None:
        dt = min(self._clock.restart() / 1000.0, MAX_DT)
        if not self.paused and self.isVisible():
            self.advance(dt)

    def set_paused(self, paused: bool) -> None:
        """Met l'animation en pause (ou la relance)."""
        self.paused = bool(paused)
        if self.btn_pause.isChecked() != self.paused:
            self.btn_pause.setChecked(self.paused)
        self._clock.restart()

    def restart(self) -> None:
        """Rejoue l'effet depuis le début."""
        self.simulation.restart()
        self._update_count()
        self.view.update()

    def burst(self) -> int:
        """Émet une rafale tout de suite."""
        n = self.simulation.burst()
        self._update_count()
        self.view.update()
        return n

    def _update_count(self) -> None:
        if hasattr(self, "_count"):
            self._count.setText(translate("ParticlePreview", "{count} particles").format(
                count=len(self.simulation.particles)))

    def closeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Fermée : l'animation s'arrête."""
        self._timer.stop()
        super().closeEvent(event)
