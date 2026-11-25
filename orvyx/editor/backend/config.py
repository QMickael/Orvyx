import json
from pathlib import Path

CONFIG_PATH = Path.home() / ".config" / "orvyx" / "settings.json"

DEFAULTS = {
    "language": "en",
    "theme": "dracula",
    "ui_font_size": "normal",
}

def load_config() -> dict:
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            return {**DEFAULTS, **json.load(f)}
    return DEFAULTS.copy()

def save_config(data: dict):
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)