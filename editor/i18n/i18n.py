import json
import os
from pathlib import Path

class I18n:
    def __init__(self, lang="en"):
        self._strings = {}
        self._load(lang)

    def _load(self, lang: str):
        path = Path(__file__).parent / f"{lang}.json"
        with open(path, "r", encoding="utf-8") as f:
            self._strings = json.load(f)
    
    def set_language(self, lang: str):
        self._load(lang)

    def t(self, key: str) -> str:
        return self._strings.get(key, key)