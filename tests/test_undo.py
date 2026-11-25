from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.sprite import SpriteDocument
from orvyx.core.undo import SnapshotUndo, UndoCommand, UndoStack


# ── UndoStack ─────────────────────────────────────────────────────────────────

def _pile_avec_compteur():
    etat = {"n": 0}
    pile = UndoStack(limit=3)

    def incremente():
        etat["n"] += 1
        pile.push(UndoCommand("+1", lambda: etat.__setitem__("n", etat["n"] - 1),
                              lambda: etat.__setitem__("n", etat["n"] + 1)))
    return etat, pile, incremente


def test_undostack_undo_redo_et_libelles():
    etat, pile, incremente = _pile_avec_compteur()
    incremente()
    incremente()
    assert pile.undo_text == "+1" and pile.redo_text == ""
    assert pile.undo() == "+1" and etat["n"] == 1
    assert pile.redo() == "+1" and etat["n"] == 2
    assert pile.redo() is None


def test_undostack_nouvelle_commande_efface_le_redo():
    etat, pile, incremente = _pile_avec_compteur()
    incremente()
    pile.undo()
    incremente()
    assert not pile.can_redo
    assert etat["n"] == 1


def test_undostack_limite():
    etat, pile, incremente = _pile_avec_compteur()
    for _ in range(5):
        incremente()
    annulations = 0
    while pile.undo():
        annulations += 1
    assert annulations == 3          # limit=3 : les 2 plus anciennes sont oubliées
    assert etat["n"] == 2


# ── SnapshotUndo ──────────────────────────────────────────────────────────────

def _historique_liste(limit=64):
    etat = {"liste": []}
    hist = SnapshotUndo(capture=lambda: list(etat["liste"]),
                        restore=lambda snap: etat.__setitem__("liste", list(snap)),
                        limit=limit)
    return etat, hist


def test_snapshot_plusieurs_undo_puis_redo():
    etat, hist = _historique_liste()
    for x in "abc":
        hist.checkpoint()
        etat["liste"].append(x)

    assert hist.undo() and hist.undo()
    assert etat["liste"] == ["a"]
    assert hist.redo()
    assert etat["liste"] == ["a", "b"]
    assert hist.redo()
    assert etat["liste"] == ["a", "b", "c"]
    assert not hist.redo()


def test_snapshot_modification_apres_undo_efface_le_redo():
    etat, hist = _historique_liste()
    hist.checkpoint(); etat["liste"].append("a")
    hist.checkpoint(); etat["liste"].append("b")
    hist.undo()
    hist.checkpoint(); etat["liste"].append("X")

    assert not hist.can_redo
    hist.undo()
    assert etat["liste"] == ["a"]
    hist.undo()
    assert etat["liste"] == []
    assert not hist.can_undo


def test_snapshot_limite():
    etat, hist = _historique_liste(limit=2)
    for x in "abcd":
        hist.checkpoint()
        etat["liste"].append(x)
    while hist.undo():
        pass
    assert etat["liste"] == ["a", "b"]


# ── Documents ─────────────────────────────────────────────────────────────────

ROUGE, VERT = (255, 0, 0, 255), (0, 255, 0, 255)


def test_sprite_undo_redo_sur_plusieurs_etapes():
    doc = SpriteDocument.blank(4, 4)
    doc.push_undo(); doc.set_pixel(0, 0, 0, 0, ROUGE)
    doc.push_undo(); doc.set_pixel(0, 0, 0, 0, VERT)

    doc.undo(); doc.undo()
    assert doc.get_pixel(0, 0, 0, 0) == (0, 0, 0, 0)
    doc.redo()
    assert doc.get_pixel(0, 0, 0, 0) == ROUGE
    # Modifier l'image après un redo ne doit pas corrompre les snapshots
    doc.layers[0].images[0].putpixel((1, 1), VERT)
    doc.undo()
    assert doc.get_pixel(0, 0, 1, 1) == (0, 0, 0, 0)
    doc.redo(); doc.redo()
    assert doc.get_pixel(0, 0, 0, 0) == VERT


def test_scene_operations_annulables():
    doc = SceneDocument.blank()
    joueur = EntityData.create("Player", 10, 20)
    doc.add_entity(joueur)
    copie = doc.duplicate_entity(joueur.uid)
    doc.remove_entity(joueur.uid)
    assert [e.uid for e in doc.entities] == [copie.uid]

    doc.undo()                       # annule la suppression
    assert len(doc.entities) == 2
    doc.undo(); doc.undo()           # annule duplication puis ajout
    assert doc.entities == []
    doc.redo()
    assert [e.name for e in doc.entities] == ["Player"]

