"""
graph_document.py — le graphe ouvert dans LogicEd (pur Python, sans Qt).

Un graphe est un fichier ``logic/<nom>.graph`` du projet (format :
:mod:`orvyx.core.graph`). Chaque modification passe par une méthode qui pose
un point d'annulation : Ctrl+Z défait exactement un geste (ajouter un nœud,
en déplacer plusieurs, relier deux ports, coller…).

Un lien est désigné par sa clé ``(de, sortie, vers, entrée)`` (voir
:func:`link_key`).
"""
from __future__ import annotations

import copy
import re
from pathlib import Path
from typing import Any

from orvyx.core import graph as fmt
from orvyx.core.fileio import atomic_write_text
from orvyx.core.undo import SnapshotUndo

#: Nom de graphe accepté (nom du fichier, sans ``.graph``).
NAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")

#: Taille d'un nouveau cadre de commentaire.
COMMENT_SIZE = (320, 200)

LinkKey = tuple[str, str, str, str]


def link_key(link: dict) -> LinkKey:
    """Clé d'un lien : ``(de, sortie, vers, entrée)``."""
    return (str(link.get("from")), str(link.get("out")), str(link.get("to")), str(link.get("in")))


def graph_files(root: str | Path) -> list[str]:
    """Graphes du projet, relatifs à sa racine (``logic/porte.graph``)."""
    root = Path(root)
    folder = root / fmt.FOLDER
    if not folder.is_dir():
        return []
    return [p.relative_to(root).as_posix() for p in sorted(folder.rglob(f"*{fmt.EXTENSION}"))]


class GraphDocument:
    """Un graphe en cours d'édition.

    Attributes:
        path: fichier du graphe.
        data: le graphe (format :mod:`orvyx.core.graph`).
    """

    def __init__(self, path: str | Path, data: dict | None = None) -> None:
        self.path = Path(path)
        self.data = fmt.normalize(data) if data is not None else fmt.new_graph()
        self._saved: dict | None = copy.deepcopy(self.data)
        self._history = SnapshotUndo(lambda: copy.deepcopy(self.data), self._restore)

    # ── Ouverture et enregistrement ───────────────────────────────────────

    @classmethod
    def open(cls, path: str | Path) -> GraphDocument:
        """Lit le graphe ``path``.

        Raises:
            OSError: fichier illisible.
            ValueError: pas un graphe.
        """
        return cls(path, fmt.read(Path(path).read_text(encoding="utf-8")))

    @classmethod
    def create(cls, root: str | Path, name: str) -> GraphDocument:
        """Nouveau graphe ``logic/<name>.graph`` (pas encore écrit).

        Raises:
            ValueError: nom invalide, ou graphe qui existe déjà.
        """
        if not NAME_PATTERN.match(name):
            raise ValueError(f"nom de graphe invalide : {name!r}")
        path = Path(root) / fmt.FOLDER / f"{name}{fmt.EXTENSION}"
        if path.exists():
            raise ValueError(f"le graphe existe déjà : {path.name}")
        doc = cls(path)
        doc._saved = None                       # un nouveau graphe est à enregistrer
        return doc

    @property
    def name(self) -> str:
        """Nom du graphe (le fichier sans extension)."""
        return self.path.stem

    @property
    def modified(self) -> bool:
        """Modifié depuis l'ouverture ou le dernier enregistrement ?"""
        return self.data != self._saved

    def save(self, path: str | Path | None = None) -> Path:
        """Écrit le graphe (dans ``path`` : le document suit ensuite ce fichier)."""
        if path is not None:
            self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(self.path, fmt.dumps(self.data))
        self._saved = copy.deepcopy(self.data)
        return self.path

    def problems(self) -> list[fmt.GraphProblem]:
        """Problèmes du graphe (voir :func:`orvyx.core.graph.validate`)."""
        return fmt.validate(self.data)

    def translation(self) -> dict[str, list]:
        """Actions de chaque événement (voir :func:`orvyx.core.graph.translate`)."""
        return fmt.translate(self.data)

    # ── Annuler / rétablir ────────────────────────────────────────────────

    def _restore(self, state: dict) -> None:
        self.data = copy.deepcopy(state)

    def _checkpoint(self, text: str) -> None:
        self._history.checkpoint(text)

    def undo(self) -> bool:
        """Défait la dernière modification ; ``False`` s'il n'y en a pas."""
        return self._history.undo()

    def redo(self) -> bool:
        """Rétablit la dernière modification annulée."""
        return self._history.redo()

    @property
    def can_undo(self) -> bool:
        """Y a-t-il une modification à défaire ?"""
        return self._history.can_undo

    @property
    def can_redo(self) -> bool:
        """Y a-t-il une modification à rétablir ?"""
        return self._history.can_redo

    # ── Lecture ───────────────────────────────────────────────────────────

    @property
    def nodes(self) -> list[dict]:
        """Les nœuds."""
        return self.data["nodes"]

    @property
    def links(self) -> list[dict]:
        """Les liens."""
        return self.data["links"]

    @property
    def comments(self) -> list[dict]:
        """Les cadres de commentaire."""
        return self.data["comments"]

    def node(self, node_id: str) -> dict | None:
        """Le nœud ``node_id`` (``None`` : inconnu)."""
        return next((n for n in self.nodes if n.get("id") == node_id), None)

    def comment(self, comment_id: str) -> dict | None:
        """Le cadre ``comment_id`` (``None`` : inconnu)."""
        return next((c for c in self.comments if c.get("id") == comment_id), None)

    # ── Nœuds ─────────────────────────────────────────────────────────────

    def add_node(self, type_name: str, x: float, y: float, params: dict | None = None,
                 link_from: tuple[str, str] | None = None) -> str:
        """Ajoute un nœud ``type_name`` en ``x, y`` ; rend son identifiant.

        Args:
            link_from: ``(nœud, sortie)`` à relier à la première entrée de même
                sorte du nouveau nœud, dans le même geste (s'il y en a une).

        Raises:
            KeyError: type inconnu.
        """
        if type_name not in fmt.NODE_TYPES:
            raise KeyError(type_name)
        self._checkpoint("add node")
        node_id = fmt.next_id(self.data, "n")
        node = fmt.new_node(type_name, node_id, x, y, params)
        self.nodes.append(node)
        source = self.node(link_from[0]) if link_from else None
        port = fmt.find_port(source, link_from[1], output=True) if source else None
        if port is not None:
            target = next((p for p in fmt.node_ports(node)[0] if p.kind == port.kind), None)
            if target is not None:
                if not port.multi:
                    self.data["links"] = [lk for lk in self.links if not (
                        lk.get("from") == link_from[0] and lk.get("out") == link_from[1])]
                self.links.append({"from": link_from[0], "out": link_from[1],
                                   "to": node_id, "in": target.name})
        return node_id

    def free_output(self, node_id: str) -> str | None:
        """Première sortie d'exécution sans lien du nœud (``None`` : aucune)."""
        node = self.node(node_id)
        for port in fmt.node_ports(node)[1] if node else ():
            if port.kind == fmt.EXEC and not fmt.links_from(self.data, node_id, port.name):
                return port.name
        return None

    def set_params(self, node_id: str, params: dict) -> bool:
        """Remplace les réglages d'un nœud ; ``False`` si rien ne change.

        Une séquence qui perd des sorties perd aussi leurs liens.
        """
        node = self.node(node_id)
        if node is None or node.get("params") == params:
            return False
        self._checkpoint("edit node")
        node["params"] = copy.deepcopy(params)
        outputs = {p.name for p in fmt.node_ports(node)[1]}
        inputs = {p.name for p in fmt.node_ports(node)[0]}
        self.data["links"] = [
            link for link in self.links
            if not (link.get("from") == node_id and link.get("out") not in outputs)
            and not (link.get("to") == node_id and link.get("in") not in inputs)]
        return True

    def move(self, positions: dict[str, tuple[float, float]]) -> bool:
        """Place des nœuds et des cadres (identifiant → ``(x, y)``) en un seul geste."""
        changed = {}
        for item in (*self.nodes, *self.comments):
            pos = positions.get(item.get("id"))
            if pos is not None and (item.get("x"), item.get("y")) != (round(pos[0]), round(pos[1])):
                changed[item["id"]] = (round(pos[0]), round(pos[1]))
        if not changed:
            return False
        self._checkpoint("move")
        for item in (*self.nodes, *self.comments):
            if item.get("id") in changed:
                item["x"], item["y"] = changed[item["id"]]
        return True

    def remove(self, node_ids=(), link_keys=(), comment_ids=()) -> bool:
        """Supprime des nœuds (et leurs liens), des liens et des cadres."""
        node_ids, link_keys, comment_ids = set(node_ids), set(link_keys), set(comment_ids)
        links = [link for link in self.links
                 if link_key(link) not in link_keys
                 and link.get("from") not in node_ids and link.get("to") not in node_ids]
        nodes = [n for n in self.nodes if n.get("id") not in node_ids]
        comments = [c for c in self.comments if c.get("id") not in comment_ids]
        if (len(links), len(nodes), len(comments)) == \
                (len(self.links), len(self.nodes), len(self.comments)):
            return False
        self._checkpoint("delete")
        self.data["links"], self.data["nodes"], self.data["comments"] = links, nodes, comments
        return True

    # ── Liens ─────────────────────────────────────────────────────────────

    def connect(self, source: str, out: str, target: str, port_in: str) -> bool:
        """Relie ``source.out`` à ``target.in`` ; ``False`` si c'est impossible
        (sortes différentes…) ou déjà fait. Un port qui n'accepte qu'un lien
        perd l'ancien."""
        if not fmt.can_connect(self.data, source, out, target, port_in):
            return False
        key = (source, out, target, port_in)
        if any(link_key(link) == key for link in self.links):
            return False
        nodes = fmt.nodes_by_id(self.data)
        a = fmt.find_port(nodes[source], out, output=True)
        b = fmt.find_port(nodes[target], port_in, output=False)
        self._checkpoint("connect")
        links = self.links
        if not a.multi:
            links = [lk for lk in links if not (lk.get("from") == source and lk.get("out") == out)]
        if not b.multi:
            links = [lk for lk in links if not (lk.get("to") == target and lk.get("in") == port_in)]
        links.append({"from": source, "out": out, "to": target, "in": port_in})
        self.data["links"] = links
        return True

    # ── Commentaires ──────────────────────────────────────────────────────

    def add_comment(self, x: float, y: float, w: float = COMMENT_SIZE[0],
                    h: float = COMMENT_SIZE[1], text: str = "") -> str:
        """Ajoute un cadre de commentaire ; rend son identifiant."""
        self._checkpoint("add comment")
        comment_id = fmt.next_id(self.data, "c")
        self.comments.append({"id": comment_id, "x": round(x), "y": round(y),
                              "w": round(max(40, w)), "h": round(max(40, h)), "text": text})
        return comment_id

    def set_comment(self, comment_id: str, **fields: Any) -> bool:
        """Change le texte ou la taille d'un cadre (``text``, ``w``, ``h``)."""
        comment = self.comment(comment_id)
        if comment is None:
            return False
        fields = {k: (round(max(40, v)) if k in ("w", "h") else v) for k, v in fields.items()
                  if k in ("text", "w", "h", "x", "y")}
        if all(comment.get(k) == v for k, v in fields.items()):
            return False
        self._checkpoint("edit comment")
        comment.update(fields)
        return True

    # ── Copier / coller ───────────────────────────────────────────────────

    def copy(self, node_ids=(), comment_ids=()) -> dict:
        """Morceau de graphe : les nœuds et cadres choisis et les liens entre eux."""
        node_ids, comment_ids = set(node_ids), set(comment_ids)
        return {"format": fmt.FORMAT, "version": fmt.VERSION,
                "nodes": copy.deepcopy([n for n in self.nodes if n.get("id") in node_ids]),
                "links": copy.deepcopy([lk for lk in self.links
                                        if lk.get("from") in node_ids and lk.get("to") in node_ids]),
                "comments": copy.deepcopy([c for c in self.comments
                                           if c.get("id") in comment_ids])}

    def paste(self, fragment: dict, dx: float = 0, dy: float = 0) -> list[str]:
        """Ajoute un morceau de graphe (voir :meth:`copy`), décalé de ``dx, dy`` ;
        rend les identifiants des nœuds et cadres ajoutés.

        Raises:
            ValueError: ``fragment`` n'est pas un morceau de graphe.
        """
        fragment = fmt.normalize(fragment)
        if not fragment["nodes"] and not fragment["comments"]:
            return []
        self._checkpoint("paste")
        renamed: dict[str, str] = {}
        added: list[str] = []
        for key, prefix in (("nodes", "n"), ("comments", "c")):
            for item in fragment[key]:
                new_id = fmt.next_id(self.data, prefix)
                renamed[str(item.get("id"))] = new_id
                item = {**copy.deepcopy(item), "id": new_id,
                        "x": round(_num(item.get("x")) + dx), "y": round(_num(item.get("y")) + dy)}
                self.data[key].append(item)
                added.append(new_id)
        for link in fragment["links"]:
            source, target = renamed.get(str(link.get("from"))), renamed.get(str(link.get("to")))
            if source and target:
                self.links.append({**link, "from": source, "to": target})
        return added


def _num(value: Any) -> float:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0.0
