import qtawesome as qta
from PySide6.QtWidgets import (
    QDialog, QHBoxLayout, QVBoxLayout,
    QListWidget, QStackedWidget, QWidget,
    QLabel, QTextEdit, QGridLayout, QPushButton,
    QTextBrowser
)
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices

from pathlib import Path

from orvyx.editor.backend.constants import APP_VERSION
from orvyx.editor.ui.theme import icon_color, text_color
from orvyx.editor.i18n.i18n import I18n

BASE_DIR = Path(__file__).resolve().parent.parent

class AboutDialog(QDialog):
    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self.i18n = app.i18n
        self.app.signals.theme_changed.connect(self._on_theme_changed)

        self.setWindowTitle(self.i18n.t("about_dialog.title"))
        self.setFixedSize(700, 400)

        # Layout principal
        main_layout = QHBoxLayout()

        # Sidebar (menu gauche)
        self.menu = QListWidget()
        self.menu.addItems([
            self.i18n.t("about_dialog.general"),
            self.i18n.t("about_dialog.license"),
            self.i18n.t("about_dialog.credits"),
            self.i18n.t("about_dialog.command"),
            self.i18n.t("about_dialog.update")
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
    
    def load_file(self, path):
        try:
            return Path(path).read_text(encoding="utf-8")
        except Exception:
            return "Fichier introuvable ou erreur de lecture."

    # --- Pages ---

    def general_page(self):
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
        page = QWidget()
        layout = QVBoxLayout()
        layout.addWidget(QLabel("Développé par toi"))
        layout.addStretch()
        page.setLayout(layout)
        return page

    def cli_page(self):
        page = QWidget()
        layout = QVBoxLayout()
        text = QTextEdit()
        text.setReadOnly(True)
        text.setPlainText("--help\n--version\n--debug")
        layout.addWidget(text)
        page.setLayout(layout)
        return page


    def license_page(self):
        page = QWidget()
        layout = QVBoxLayout()

        text = QTextBrowser()
        text.setReadOnly(True)

        content = self.load_file("LICENSE.md")
        text.setMarkdown(content)
        text.moveCursor(text.textCursor().Start)

        layout.addWidget(text)
        page.setLayout(layout)
        return page

    def changelog_page(self):
        page = QWidget()
        layout = QVBoxLayout()

        text = QTextEdit()
        text.setReadOnly(True)
        text.moveCursor(text.textCursor().Start)

        content = self.load_file("CHANGELOG.md")
        text.setMarkdown(content)

        layout.addWidget(text)
        page.setLayout(layout)
        return page