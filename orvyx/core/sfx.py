"""sfx.py — bruitages synthétisés par le code (pur Python, sans numpy).

Chaque bruitage est une courte suite d'échantillons (de -1 à 1), écrite en
WAV mono 16 bits par :func:`write`. Les recettes (:data:`RECIPES`) servent
aux modèles de projets : coups de hache, de pioche, cueillette, éclaboussure,
marteau, épées, arc, catapulte, cor d'alerte, soin.

Les sons sont faits de briques simples : bruit (filtré passe-bas ou
passe-haut), sinusoïdes amorties, glissandos, enveloppes ; un même ``seed``
donne toujours le même son.
"""

from __future__ import annotations

import math
import random
import struct
import wave
from collections.abc import Callable
from pathlib import Path

#: Fréquence d'échantillonnage (Hz).
RATE = 22050


# ── Briques ──────────────────────────────────────────────────────────────────

def silence(seconds: float) -> list[float]:
    """``seconds`` secondes de silence."""
    return [0.0] * int(seconds * RATE)


def noise(seconds: float, seed: int = 0) -> list[float]:
    """Bruit blanc."""
    rng = random.Random(seed)
    return [rng.uniform(-1.0, 1.0) for _ in range(int(seconds * RATE))]


def tone(freq: float, seconds: float, *, end: float | None = None, shape: str = "sine",
         phase: float = 0.0) -> list[float]:
    """Note de ``freq`` Hz (glissando jusqu'à ``end``) ; ``shape`` : ``sine``,
    ``saw`` ou ``square``."""
    n = int(seconds * RATE)
    out, p = [], phase
    for i in range(n):
        f = freq if end is None else freq + (end - freq) * i / max(1, n - 1)
        p += f / RATE
        frac = p - math.floor(p)
        if shape == "saw":
            out.append(2.0 * frac - 1.0)
        elif shape == "square":
            out.append(1.0 if frac < 0.5 else -1.0)
        else:
            out.append(math.sin(math.tau * p))
    return out


def decay(samples: list[float], seconds: float, attack: float = 0.002) -> list[float]:
    """Enveloppe : montée en ``attack`` s, puis décroissance exponentielle
    (le son tombe à 1/e en ``seconds`` s)."""
    a = max(1, int(attack * RATE))
    k = 1.0 / max(1e-4, seconds * RATE)
    return [s * (i / a if i < a else math.exp(-(i - a) * k)) for i, s in enumerate(samples)]


def lowpass(samples: list[float], cutoff: float) -> list[float]:
    """Filtre passe-bas d'ordre 1 (coupure ``cutoff`` Hz)."""
    alpha = 1.0 - math.exp(-math.tau * cutoff / RATE)
    out, y = [], 0.0
    for s in samples:
        y += alpha * (s - y)
        out.append(y)
    return out


def highpass(samples: list[float], cutoff: float) -> list[float]:
    """Filtre passe-haut d'ordre 1 (coupure ``cutoff`` Hz)."""
    low = lowpass(samples, cutoff)
    return [s - lo for s, lo in zip(samples, low, strict=True)]


def mix(*parts: tuple[list[float], float]) -> list[float]:
    """Somme de ``(échantillons, volume)`` (la plus longue donne la durée)."""
    n = max(len(p) for p, _ in parts)
    out = [0.0] * n
    for samples, gain in parts:
        for i, s in enumerate(samples):
            out[i] += s * gain
    return out


def then(*parts: list[float]) -> list[float]:
    """Les morceaux l'un après l'autre."""
    out: list[float] = []
    for part in parts:
        out.extend(part)
    return out


def normalize(samples: list[float], peak: float = 0.9) -> list[float]:
    """Ramène le plus fort échantillon à ``peak`` ; fondu de fin (pas de clic)."""
    top = max((abs(s) for s in samples), default=0.0)
    gain = peak / top if top > 0 else 1.0
    n, fade = len(samples), min(len(samples), int(0.01 * RATE))
    return [s * gain * (min(1.0, (n - i) / fade) if fade else 1.0) for i, s in enumerate(samples)]


# ── Recettes ─────────────────────────────────────────────────────────────────

def chop(seed: int = 1) -> list[float]:
    """Coup de hache dans le bois : choc sourd et craquement."""
    thump = decay(tone(170, 0.2, end=110), 0.05)
    crack = decay(lowpass(highpass(noise(0.2, seed), 400), 2600), 0.035)
    return normalize(mix((thump, 1.0), (crack, 0.9)))


def pick(seed: int = 2) -> list[float]:
    """Coup de pioche sur la roche : tintement métallique et éclats."""
    ring = mix((decay(tone(1480, 0.35), 0.08), 0.6), (decay(tone(2310, 0.35), 0.05), 0.4),
               (decay(tone(3720, 0.2), 0.025), 0.25))
    chips = decay(highpass(noise(0.12, seed), 2000), 0.02)
    return normalize(mix((ring, 1.0), (chips, 0.8)))


def forage(seed: int = 3) -> list[float]:
    """Cueillette : froissement de feuilles."""
    rustle = lowpass(highpass(noise(0.22, seed), 1200), 5000)
    env = [math.sin(math.pi * i / len(rustle)) ** 2 for i in range(len(rustle))]
    return normalize([s * e for s, e in zip(rustle, env, strict=True)], 0.6)


def splash(seed: int = 4) -> list[float]:
    """Éclaboussure (filet, pêche)."""
    burst = decay(lowpass(noise(0.35, seed), 1800), 0.09, attack=0.01)
    drop = decay(tone(900, 0.12, end=420), 0.04)
    return normalize(mix((burst, 1.0), (drop, 0.35)), 0.7)


def hammer(seed: int = 5) -> list[float]:
    """Coup de marteau sur une poutre (construction)."""
    knock = mix((decay(tone(310, 0.18), 0.04), 1.0), (decay(tone(620, 0.12), 0.02), 0.4))
    wood = decay(lowpass(noise(0.1, seed), 3000), 0.015)
    return normalize(mix((knock, 1.0), (wood, 0.6)))


def sword(seed: int = 6) -> list[float]:
    """Choc d'épées : éclat métallique, partiels inharmoniques."""
    clang = mix((decay(tone(2093, 0.45), 0.12), 0.5), (decay(tone(3341, 0.45), 0.09), 0.4),
                (decay(tone(4870, 0.3), 0.05), 0.3), (decay(tone(1312, 0.3), 0.06), 0.3))
    scrape = decay(highpass(noise(0.15, seed), 3000), 0.03)
    return normalize(mix((clang, 1.0), (scrape, 0.7)), 0.75)


def bow(seed: int = 7) -> list[float]:
    """Tir à l'arc : corde qui claque et flèche qui siffle."""
    twang = decay(tone(220, 0.25, end=180, shape="saw"), 0.05)
    whoosh = lowpass(highpass(noise(0.25, seed), 1500), 4000)
    whoosh = [s * math.sin(math.pi * i / len(whoosh)) for i, s in enumerate(whoosh)]
    return normalize(mix((lowpass(twang, 1200), 1.0), (whoosh, 0.5)), 0.7)


def catapult(seed: int = 8) -> list[float]:
    """Catapulte : grincement du bras, choc sourd du lancer."""
    creak = decay(lowpass(tone(95, 0.3, end=140, shape="saw"), 600), 0.12, attack=0.05)
    thud = decay(lowpass(noise(0.4, seed), 400), 0.1)
    return normalize(then(lowpass(creak, 800)[: int(0.12 * RATE)], mix((thud, 1.0),
                                                                        (decay(tone(70, 0.4), 0.12), 0.8))))


def horn(seed: int = 9) -> list[float]:
    """Cor d'alerte (« vous êtes attaqué ») : deux appels de cuivre."""
    def call(freq: float, seconds: float) -> list[float]:
        body = mix((tone(freq, seconds, shape="saw"), 1.0),
                   (tone(freq * 2, seconds, shape="saw"), 0.3))
        body = lowpass(lowpass(body, 1400), 2200)
        n = len(body)
        a, r = int(0.04 * RATE), int(0.08 * RATE)
        return [s * min(1.0, i / a, (n - i) / r) for i, s in enumerate(body)]
    return normalize(then(call(220, 0.28), silence(0.06), call(294, 0.5)), 0.8)


def heal(seed: int = 10) -> list[float]:
    """Soin : carillon doux qui monte."""
    notes = [decay(tone(f, 0.5), 0.18, attack=0.01) for f in (784, 988, 1175)]
    step = int(0.07 * RATE)
    out = [0.0] * (step * 2 + len(notes[0]))
    for k, note in enumerate(notes):
        for i, s in enumerate(note):
            out[k * step + i] += s
    return normalize(out, 0.5)


#: Recettes par nom (le nom du fichier écrit par les modèles).
RECIPES: dict[str, Callable[[], list[float]]] = {
    "hache": chop, "pioche": pick, "cueillette": forage, "eclaboussure": splash,
    "marteau": hammer, "epees": sword, "arc": bow, "catapulte": catapult, "cor": horn,
    "soin": heal,
}


def write(path: str | Path, samples: list[float]) -> Path:
    """Écrit ``samples`` en WAV mono 16 bits à :data:`RATE` Hz ; rend le chemin."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = struct.pack(f"<{len(samples)}h",
                       *(int(max(-1.0, min(1.0, s)) * 32767) for s in samples))
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(RATE)
        out.writeframes(data)
    return path


def write_all(folder: str | Path, names: tuple[str, ...] | None = None) -> dict[str, Path]:
    """Écrit les bruitages ``names`` (tous par défaut) dans ``folder`` ; rend
    nom → chemin."""
    folder = Path(folder)
    return {name: write(folder / f"{name}.wav", RECIPES[name]())
            for name in (names or tuple(RECIPES))}
