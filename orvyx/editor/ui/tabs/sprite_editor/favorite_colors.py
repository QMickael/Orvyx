import json
from pathlib import Path

CONFIG_PATH = Path.home() / ".config" / "orvyx" / "user_colors.json"
MAX_COLORS = 10


def load_favorites() -> list[str]:
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data.get("favorite_colors", [])
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_favorites(colors: list[str]) -> None:
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CONFIG_PATH.write_text(json.dumps({"favorite_colors": colors}, indent=2), encoding="utf-8")
