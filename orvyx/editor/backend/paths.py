"""
orvyx/editor/backend/paths.py

Emplacements des fichiers utilisateur de l'éditeur, selon les conventions
de chaque système (via platformdirs) :
  Linux   : ~/.config/orvyx/   (ou $XDG_CONFIG_HOME/orvyx)
  macOS   : ~/Library/Application Support/orvyx/
  Windows : %LOCALAPPDATA%\\orvyx\\
"""
from pathlib import Path

from platformdirs import user_config_dir

CONFIG_DIR = Path(user_config_dir("orvyx", appauthor=False))

SETTINGS_FILE        = CONFIG_DIR / "settings.json"       # réglages de l'éditeur
SESSION_FILE         = CONFIG_DIR / "session.json"        # fenêtre, onglets, fichiers ouverts
CODED_SESSION_FILE   = CONFIG_DIR / "coded_session.json"  # ancienne session CodEd (reprise une fois)
FAVORITE_COLORS_FILE = CONFIG_DIR / "user_colors.json"    # couleurs favorites de SpritEd
