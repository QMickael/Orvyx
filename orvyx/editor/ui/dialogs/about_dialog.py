"""Fenêtre « À propos » : version, liens, crédits, ligne de commande, licence, journal des modifications."""

from orvyx.editor.i18n import translate
import qtawesome as qta
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QVBoxLayout,
    QListWidget, QStackedWidget, QWidget,
    QLabel, QTextEdit, QGridLayout, QPushButton,
    QTextBrowser
)
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices, QTextCursor

from pathlib import Path

from orvyx.editor.backend.constants import APP_VERSION
from orvyx.editor.ui.theme import icon_color, text_color

BASE_DIR = Path(__file__).resolve().parent.parent
REPOSITORY_URL = "https://github.com/QMickael/orvyx"
#: Racine du dépôt quand l'éditeur tourne depuis les sources
SOURCE_ROOT = Path(__file__).resolve().parents[4]


def read_project_file(name: str) -> str | None:
    """Fichier de la racine du projet Orvyx (``LICENSE.md``…), aussi bien depuis
    les sources (racine du dépôt) qu'après ``pip install`` (métadonnées du
    paquet). Avant, il était lu dans le dossier courant : introuvable dès que
    l'éditeur n'était pas lancé depuis le dépôt."""
    path = SOURCE_ROOT / name
    if path.is_file():
        try:
            return path.read_text(encoding="utf-8")
        except OSError:
            pass
    from importlib import metadata
    for dist in metadata.distributions(name="orvyx"):    # plusieurs (egg-info de build…)
        for candidate in (f"licenses/{name}", name):
            try:
                text = dist.read_text(candidate)
            except OSError:
                text = None
            if text:
                return text
    return None

class AboutDialog(QDialog):
    """Fenêtre « À propos », organisée en pages (liste à gauche).

    Args:
        app: l'application (thème, version).
        parent: fenêtre parente.
    """
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.app.signals.theme_changed.connect(self._on_theme_changed)

        self.setWindowTitle(translate("About", "About"))
        self.setFixedSize(700, 400)

        # Layout principal
        main_layout = QHBoxLayout()

        # Sidebar (menu gauche)
        self.menu = QListWidget()
        self.menu.addItems([
            translate("About", "General"),
            translate("About", "License"),
            translate("About", "Credits"),
            translate("About", "Command Line"),
            translate("About", "Update")
        ])
        self.menu.setFixedWidth(180)
        self.menu.setSpacing(8)

        # Zone de contenu
        self.stack = QStackedWidget()

        self.stack.addWidget(self.general_page())
        self.stack.addWidget(self.license_page())
        self.stack.addWidget(self.credits_page())
        self.stack.addWidget(self.cli_page())
        self.stack.addWidget(self.changelog_page())

        # Connexion menu → pages
        self.menu.currentRowChanged.connect(self.stack.setCurrentIndex)
        self.menu.setCurrentRow(0)

        # Ajout au layout
        main_layout.addWidget(self.menu)
        main_layout.addWidget(self.stack)

        self.setLayout(main_layout)

    def _on_theme_changed(self, theme: str):
        color = icon_color(theme)
        self.github_btn.setIcon(qta.icon("fa5b.github", color=color))

    # charger fichier license et changelog
    
    def load_file(self, name: str) -> str:
        """``LICENSE.md`` ou ``CHANGELOG.md`` : voir :func:`read_project_file`."""
        text = read_project_file(name)
        if text is None:
            return translate("About", "File not found. See {url}").format(url=REPOSITORY_URL)
        return text

    # --- Pages ---

    def general_page(self):
        """Page « Général » : logo, version, liens (GitHub…)."""
        page = QWidget()
        layout = QGridLayout()
        color = icon_color(self.app.current_theme)

        self.github_btn = QPushButton(" GitHub")
        self.github_btn.setIcon(qta.icon("fa5b.github", color=icon_color(self.app.current_theme)))

        # Helper pour créer un lien url cliquable
        def link_label(text, url):
            label = QLabel(f'<a href="{url}">{text}</a>')
            label.setOpenExternalLinks(True)
            label.setTextInteractionFlags(Qt.TextInteractionFlag.TextBrowserInteraction)
            return label

        row = 0

        title = QLabel("Orvyx")

        font = title.font()
        title.setStyleSheet(f"""
            font-size: 32px;
            font-weight: 700;
            color: {text_color(self.app.current_theme)};
            padding: 10px 0px;
            text-align: center;
        """)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title, row, 0)
        row += 1

        layout.addWidget(QLabel("Version"), row, 0)
        layout.addWidget(QLabel(APP_VERSION), row, 1)
        row += 1

        layout.addWidget(QLabel("Date"), row, 0)
        layout.addWidget(QLabel("24 avril 2026"), row, 1)
        row += 1

        layout.addWidget(QLabel("Website"), row, 0)
        layout.addWidget(link_label("www.orvyx.onrender.com", "https://orvyx.onrender.com"), row, 1)
        row += 1

        layout.addWidget(QLabel("Email"), row, 0)
        layout.addWidget(link_label("Contact me", "mailto:mickael.quetelard@gmail.com"), row, 1)
        row += 1

        # --- Github button ---
        github_btn = QPushButton(" GitHub")
        github_btn.setIcon(qta.icon("fa5b.github", color=color))
        github_btn.setCursor(Qt.CursorShape.PointingHandCursor)

        github_btn.clicked.connect(
            lambda: QDesktopServices.openUrl(QUrl("https://github.com/QMickael/orvyx"))
        )

        social_widget = QWidget()
        social_layout = QHBoxLayout(social_widget)
        social_layout.setContentsMargins(0, 0, 0, 0)

        social_layout.addWidget(github_btn)
        social_layout.addStretch()

        layout.addWidget(QLabel("Repo"), row, 0)
        layout.addWidget(github_btn, row, 1)
        row += 1
        ##########################################

        layout.setColumnStretch(1, 1)
        layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        page.setLayout(layout)
        return page

    def credits_page(self):
        """Page « Crédits »."""
        page = QWidget()
        layout = QVBoxLayout()
        layout.addWidget(QLabel("Développé par toi"))
        layout.addStretch()
        page.setLayout(layout)
        return page

    def cli_page(self):
        """Page « Ligne de commande » : options de ``orvyx``."""
        page = QWidget()
        layout = QVBoxLayout()
        text = QTextEdit()
        text.setReadOnly(True)
        text.setPlainText("--help\n--version\n--debug")
        layout.addWidget(text)
        page.setLayout(layout)
        return page


    def license_page(self):
        """Page « Licence » (``LICENSE.md``, voir :func:`read_project_file`)."""
        page = QWidget()
        layout = QVBoxLayout()

        text = QTextBrowser()
        text.setReadOnly(True)

        content = self.load_file("LICENSE.md")
        text.setMarkdown(content)
        text.moveCursor(QTextCursor.MoveOperation.Start)

        layout.addWidget(text)
        page.setLayout(layout)
        return page

    def changelog_page(self):
        """Page « Journal des modifications » (``CHANGELOG.md``)."""
        page = QWidget()
        layout = QVBoxLayout()

        text = QTextEdit()
        text.setReadOnly(True)
        text.moveCursor(QTextCursor.MoveOperation.Start)

        content = self.load_file("CHANGELOG.md")
        text.setMarkdown(content)

        layout.addWidget(text)
        page.setLayout(layout)
        return page