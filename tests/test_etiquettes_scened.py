"""Étiquettes de ScenEd lisibles (Sprint 10, ticket 10.14) : badges des
entités sans image, étiquettes sans chevauchement, caméra qui ne cache plus
le joueur, option « Afficher tous les noms »."""

import shutil
from itertools import combinations
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QPointF, QRectF, QSizeF, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from orvyx.core.scene import EntityData  # noqa: E402
from orvyx.editor.ui.tabs.scene_editor.entity_labels import (  # noqa: E402
    BADGE_R, badge_icon, place_labels, spread_badges,
)

DEMO = Path.home() / "Bureau" / "demo_rpg"


# ── Placement, sans vue ─────────────────────────────────────────────────────

def test_icones_par_type():
    def entite(*types, enfants=False):
        e = EntityData.create("E")
        for t in types:
            e.add_component(t)
        if enfants:
            e.children.append(EntityData.create("Enfant"))
        return e
    assert badge_icon(entite("AudioSource")) == "entity.audio"
    assert badge_icon(entite("ParticleEmitter")) == "particles"
    assert badge_icon(entite("Camera")) == "view.camera"
    assert badge_icon(entite(enfants=True)) == "file.folder"
    assert badge_icon(entite()) == "entity.generic"


def test_badges_au_meme_point_cote_a_cote():
    point = QPointF(10, 10)
    badges = spread_badges([("a", point), ("b", point), ("c", point), ("d", QPointF(300, 10))])
    for x, y in combinations(["a", "b", "c"], 2):
        assert not badges[x].intersects(badges[y])
    assert badges["a"].center() == point                              # le premier reste en place
    assert badges["d"].center() == QPointF(300, 10)
    assert badges["a"].width() == 2 * BADGE_R


def test_etiquettes_sans_chevauchement():
    meme = QRectF(0, 0, 20, 20)
    taille = QSizeF(60, 14)
    places = place_labels([(n, meme, taille) for n in "abcde"])
    for x, y in combinations("abcde", 2):
        assert not places[x].intersects(places[y]), (x, y)
    assert places["a"].left() > meme.right()                           # d'abord à droite


def test_une_etiquette_evite_les_obstacles():
    obstacle = QRectF(23, -10, 100, 40)                                # à droite de l'ancre
    places = place_labels([("a", QRectF(0, 0, 20, 20), QSizeF(60, 14))], [obstacle])
    assert not places["a"].intersects(obstacle)


# ── Dans ScenEd, sur la démo ────────────────────────────────────────────────

@pytest.fixture
def app(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    a = OrvyxApp([])
    yield a
    a.project_manager.close() if a.project_manager.is_open else None
    a.set_language("en")


@pytest.fixture
def village(app, tmp_path):
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    tab = SceneEditorTab(app)
    tab.resize(1500, 950)
    assert app.project_manager.open(str(root))
    tab._load_scene(str(root / "scenes" / "village.scene"))
    tab.show()
    QApplication.processEvents()
    tab._canvas.zoom_fit()
    QApplication.processEvents()
    yield tab
    tab.shutdown()
    tab.deleteLater()


def _entite(tab, nom):
    return next(e for e in tab._doc.all_entities() if e.name == nom)


def test_village_toutes_les_etiquettes_se_lisent(village, tmp_path):
    """Critère : sur village.scene, toutes les étiquettes se lisent (aucune ne
    chevauche une autre ni un badge) ; une capture le montre."""
    c = village._canvas
    etiquettes = c.label_rects()
    noms = {e.uid: e.name for e in village._doc.all_entities()}
    assert {noms[u] for u in etiquettes} == set(noms.values())         # toutes affichées
    for (a, ra), (b, rb) in combinations(etiquettes.items(), 2):
        assert not ra.intersects(rb), (noms[a], noms[b])
    badges = c._badges
    assert {noms[u] for u in badges} == {"PNJ", "Musique", "Météo", "Feu bleu", "Caméra"}
    for a, b in combinations(badges, 2):
        assert not badges[a].intersects(badges[b]), (noms[a], noms[b])
    for uid, rect in etiquettes.items():
        for autre, badge in badges.items():
            assert not rect.intersects(badge), (noms[uid], noms[autre])
    image = c.grab()
    assert image.save(str(tmp_path / "village.png"))


def test_la_camera_ne_cache_plus_le_joueur(village):
    c = village._canvas
    heros, camera = _entite(village, "Héros"), _entite(village, "Caméra")
    assert (camera.x, camera.y) == (heros.x, heros.y)                  # la caméra suit le héros
    centre = c.world_to_screen(heros.x, heros.y)
    assert c._entity_at_screen(centre) is heros                        # clic sur le héros : le héros
    badge = c._badges[camera.uid]
    assert not badge.intersects(c._entity_screen_rect(heros))
    assert c._entity_at_screen(badge.center()) is camera                # la caméra : par son badge
    village._set_view_option("view.cameras", False)
    assert camera.uid not in c._update_badges()


def test_cliquer_un_badge_choisit_son_entite(village):
    c = village._canvas
    for nom in ("Musique", "Météo", "PNJ"):
        entite = _entite(village, nom)
        QTest.mouseClick(c, Qt.MouseButton.LeftButton, pos=c._badges[entite.uid].center().toPoint())
        assert village._selected_uids == [entite.uid], nom


def test_noms_au_survol_et_pour_la_selection(village):
    c = village._canvas
    village._set_view_option("view.labels", False)
    assert c.label_rects() == {}
    loup, coffre = _entite(village, "Loup"), _entite(village, "Coffre")
    village.on_entity_selected(loup.uid)
    QTest.mouseMove(c, c.world_to_screen(coffre.x, coffre.y).toPoint())
    assert set(c.label_rects()) == {loup.uid, coffre.uid}
    assert village.view_options()["view.labels"] is False
