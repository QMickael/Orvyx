"""Shaders du projet : des effets écrits en GLSL (pur Python, sans pyglet).

Un fichier ``.glsl`` du projet (rangé de préférence dans ``assets/shaders``)
décrit un effet par **une fonction** ; Orvyx l'enveloppe dans un vrai shader :

.. code-block:: glsl

    // Ondulation : le sprite se tord, plus ou moins fort.
    uniform float force;      // Force : 0 .. 2 = 1
    uniform vec3 lueur;       // Lueur = #ffd080

    vec4 effect(vec4 color, vec2 uv, vec2 pixel)
    {
        uv.x += sin(uv.y * 40.0 + time * 4.0) * 0.004 * force;
        vec4 c = pick(uv) * color.a;
        return vec4(mix(c.rgb, lueur, 0.2), c.a);
    }

- ``effect`` reçoit la couleur du pixel (``color``, teinte et opacité de
  l'image comprises), sa coordonnée dans la texture (``uv``) et en pixels
  (``pixel``) ; elle rend la couleur à afficher ;
- Orvyx fournit ``time`` (secondes de jeu), ``resolution`` (taille de la
  texture, en pixels) et ``pick(uv)`` (la couleur de l'image en ``uv`` ;
  transparente hors de l'image d'un sprite, sans déborder sur ses voisines
  de la planche).

**Sur un sprite** : composant **Shader** (``Shader`` : ``asset``) ; le flash,
le contour, la dissolution et la couleur de camp (voir
:mod:`orvyx.runtime.visual_fx`) s'ajoutent après l'effet. **Sur tout
l'écran** : composant **Shader d'écran** (``ScreenShader``) sur n'importe
quelle entité de la scène ; ``color`` est alors le pixel de l'écran, après
l'éclairage et les effets d'écran (l'interface n'est pas touchée).

**Réglages** : chaque ``uniform`` déclaré (sauf ceux qu'Orvyx fournit) devient
un réglage du composant dans l'inspecteur de ScenEd ; le commentaire qui suit
la déclaration le décrit : ``Libellé : min .. max = défaut``, chaque partie
facultative. Types : ``float``, ``int``, ``bool``, ``vec2`` (``= 1, 0``),
``vec3`` et ``vec4`` (une couleur : ``= #rrggbb``, ``#rrggbbaa`` pour ``vec4``).

En jeu, un fichier modifié est rechargé ; une erreur de compilation est
écrite dans le journal (avec le numéro de ligne du fichier) et l'image est
dessinée sans l'effet.
"""

from __future__ import annotations

import re
from typing import Any

#: Noms qu'Orvyx fournit au shader : pas des réglages.
RESERVED = frozenset({"time", "resolution", "sprite_texture", "screen", "image"})
#: Composants qui branchent un shader du projet (leur réglage ``asset``).
SHADER_COMPONENTS = ("Shader", "ScreenShader")
#: Types de réglages, et leur type dans l'inspecteur.
_TYPES = {"float": "float", "int": "int", "bool": "bool", "vec2": "vec2", "vec3": "color",
          "vec4": "color"}

_UNIFORM = re.compile(r"^\s*uniform\s+(float|int|bool|vec2|vec3|vec4)\s+(\w+)\s*;\s*(?://(.*))?$")
_RANGE = re.compile(r"^\s*(-?[\d.]+)\s*\.\.\s*(-?[\d.]+)\s*$")
_EFFECT = re.compile(r"\bvec4\s+effect\s*\(\s*vec4\s+\w+\s*,\s*vec2\s+\w+\s*,\s*vec2\s+\w+\s*\)")


def _number(text: str, kind: str) -> Any:
    value = float(text.strip().replace(",", "."))
    return int(round(value)) if kind == "int" else value


def _default(text: str, kind: str) -> Any:
    text = text.strip()
    if kind == "bool":
        return text.lower() in ("true", "1", "oui", "vrai", "yes")
    if kind in ("vec3", "vec4"):
        return text if text.startswith("#") else "#ffffff"
    if kind == "vec2":
        parts = [p for p in re.split(r"[,\s]+", text) if p]
        return [float(parts[0]), float(parts[1])] if len(parts) >= 2 else [0.0, 0.0]
    return _number(text, kind)


def parse_uniforms(source: str) -> list[dict]:
    """Réglages déclarés par un shader du projet : des champs d'inspecteur
    (``key``, ``label``, ``type``, ``default`` ; ``min``, ``max``, ``step``)."""
    fields: list[dict] = []
    seen: set[str] = set()
    for line in source.splitlines():
        match = _UNIFORM.match(line)
        if match is None:
            continue
        kind, name, note = match.group(1), match.group(2), (match.group(3) or "").strip()
        if name in RESERVED or name in seen:
            continue
        seen.add(name)
        label, default, low, high = name, None, None, None
        if ":" in note and not note.lstrip().startswith("#"):
            label, note = (part.strip() for part in note.split(":", 1))
        if "=" in note:
            note, raw = note.split("=", 1)
            try:
                default = _default(raw, kind)
            except (ValueError, IndexError):
                default = None
            note = note.strip()
            if not label or label == name:
                label = note if note and not _RANGE.match(note) else name
                note = "" if label == note else note
        bounds = _RANGE.match(note)
        if bounds is not None and kind in ("float", "int"):
            low, high = _number(bounds.group(1), kind), _number(bounds.group(2), kind)
        field: dict = {"key": name, "label": label or name, "type": _TYPES[kind], "glsl": kind}
        if default is None:
            default = {"float": 0.0, "int": 0, "bool": False, "vec2": [0.0, 0.0],
                       "vec3": "#ffffff", "vec4": "#ffffffff"}[kind]
        field["default"] = default
        if low is not None:
            field["min"], field["max"] = low, high
            if kind == "float":
                field["step"] = round((high - low) / 50, 4) or 0.01
        fields.append(field)
    return fields


#: Message « fonction effect absente » (``{signature}`` : la fonction attendue).
NO_EFFECT = "pas de fonction « {signature} »"
EFFECT_SIGNATURE = "vec4 effect(vec4 color, vec2 uv, vec2 pixel)"


def shader_problems(source: str, no_effect: str = NO_EFFECT) -> list[str]:
    """Problèmes visibles sans carte graphique : la fonction ``effect`` manque.

    Args:
        no_effect: le message (traduit par l'éditeur), avec ``{signature}``.
    """
    if _EFFECT.search(source) is None:
        return [no_effect.format(signature=EFFECT_SIGNATURE)]
    return []


def color01(value: Any) -> tuple[float, float, float]:
    """``"#rrggbb"`` → ``(r, g, b)`` de 0 à 1 (blanc si illisible)."""
    text = str(value or "").strip().lstrip("#")
    try:
        return tuple(int(text[i:i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return (1.0, 1.0, 1.0)


def uniform_values(fields: list[dict], props: dict) -> dict[str, Any]:
    """Valeurs à donner au shader : les réglages du composant (``props``),
    convertis (couleurs de 0 à 1), les manquants à leur défaut."""
    values: dict[str, Any] = {}
    for field in fields:
        raw = props.get(field["key"], field["default"])
        kind = field["glsl"]
        try:
            if kind == "float":
                values[field["key"]] = float(raw)
            elif kind == "int":
                values[field["key"]] = int(raw)
            elif kind == "bool":
                values[field["key"]] = bool(raw)
            elif kind == "vec2":
                values[field["key"]] = (float(raw[0]), float(raw[1]))
            elif kind == "vec3":
                values[field["key"]] = color01(raw)
            else:
                text = str(raw).strip().lstrip("#")
                alpha = int(text[6:8], 16) / 255 if len(text) >= 8 else 1.0
                values[field["key"]] = (*color01(text[:6]), alpha)
        except (TypeError, ValueError, IndexError):
            continue
    return values
