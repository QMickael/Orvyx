import json
from pathlib import Path


class Scene:
    def __init__(self, name: str, layers: list[dict], entities: list[dict]):
        self.name = name
        self.layers = layers
        self.entities = entities

    @classmethod
    def load(cls, path: Path) -> "Scene":
        with path.open("r", encoding="utf-8") as f:
            data = json.load(f)

        return cls(
            name=data.get("name", "scene"),
            layers=data.get("layers", []),
            entities=data.get("entities", []),
        )

    def visible_layers(self) -> list[dict]:
        return [l for l in self.layers if l.get("visible", True)]