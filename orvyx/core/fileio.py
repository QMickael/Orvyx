"""
orvyx/core/fileio.py
════════════════════
Écriture sûre de fichiers, en pur Python (CLI, runtime et éditeur).

    from orvyx.core.fileio import atomic_write_text, atomic_write_json
    atomic_write_json(root / "Jeu.orvyx", data)

Le contenu est d'abord écrit dans un fichier temporaire du même dossier, puis
renommé à la place de la cible (``os.replace``, atomique sur un même système
de fichiers). Une erreur ou un arrêt brutal en cours d'écriture laisse donc
l'ancien fichier intact, au lieu d'un fichier tronqué.

Ce qui ne change pas par rapport à ``open(path, "w")`` :

* les permissions : celles du fichier existant, ou celles du ``umask`` pour
  un nouveau fichier ;
* les liens symboliques : c'est le fichier pointé qui est remplacé, le lien
  reste en place ;
* le mode texte (``newline`` par défaut de Python).
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
from pathlib import Path
from typing import Any


def atomic_write_text(path: str | Path, text: str, *, encoding: str = "utf-8") -> None:
    """Écrit ``text`` dans ``path`` de façon atomique.

    Le dossier parent doit exister. Lève ``OSError`` en cas d'échec ; la cible
    n'est alors pas modifiée et aucun fichier temporaire ne reste.
    """
    target = Path(path)
    if target.is_symlink():
        target = target.resolve()
    tmp = target.with_name(f".{target.name}.{secrets.token_hex(4)}.tmp")
    try:
        # "x" : création exclusive, permissions selon le umask (comme open "w")
        with open(tmp, "x", encoding=encoding) as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if target.exists():
            shutil.copymode(target, tmp)
        os.replace(tmp, target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def atomic_write_json(path: str | Path, data: Any, *, indent: int = 2,
                      ensure_ascii: bool = False) -> None:
    """Sérialise ``data`` en JSON puis l'écrit de façon atomique.

    La sérialisation a lieu avant toute écriture : une donnée non sérialisable
    lève ``TypeError`` sans toucher au fichier.
    """
    atomic_write_text(path, json.dumps(data, indent=indent, ensure_ascii=ensure_ascii))
