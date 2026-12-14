"""Modèles d'entités (prefabs), action spawn et composant Générateur (Spawner)."""

import json

import pytest
from PIL import Image
from test_degats_contact import _ecoute, _engine, _tick

from orvyx.core import catalog as core_catalog
from orvyx.core import prefab
from orvyx.core import project as core_project
from orvyx.core.checks import ERROR, WARNING, check_project
from orvyx.core.scene import ADDABLE_COMPONENTS, ComponentData, EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime import actions as fmt

SCRIPT = '''
from orvyx.runtime.script import Behaviour


class Marque(Behaviour):
    def start(self):
        self.game["scripts"] = self.game.get("scripts", 0) + 1
'''


def _gobelin(**extra):
    """Modèle : un gobelin avec un enfant (son ombre, 4 px plus bas)."""
    gobelin = EntityData.create("Gobelin", 300, 200)
    gobelin.tags = ["ennemi"]
    gobelin.add_component("Sprite").props["asset"] = "assets/heros.png"
    gobelin.add_component("BoxCollider").props.update(width=8.0, height=8.0)
    gobelin.add_component("Health").props.update(maximum=2, current=2)
    for type_id, props in extra.items():
        gobelin.add_component(type_id).props.update(props)
    ombre = EntityData.create("Ombre", 300, 204)
    gobelin.children.append(ombre)
    return gobelin


def _generateur(nom, x, y, **props):
    entite = EntityData.create(nom, x, y)
    entite.add_component("Spawner").props.update({"prefab": "prefabs/gobelin.entity", **props})
    return entite


def _projet(tmp_path, entites, *, modele=None, largeur=20):
    """Projet sans gravité ; la carte a un point « Porte » et un chemin « Route »."""
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty", width=320,
                                          height=240, fps=60, languages=["fr"],
                                          default_lang="fr")
    data_manifeste = next(root.glob("*.orvyx"))
    data = json.loads(data_manifeste.read_text())
    data["scenes"] = ["scenes/niveau.scene"]
    data.setdefault("engine", {})["gravity"] = False
    data_manifeste.write_text(json.dumps(data))
    (root / "assets").mkdir(exist_ok=True)
    Image.new("RGBA", (8, 8), (200, 50, 50, 255)).save(root / "assets" / "heros.png")
    (root / "scripts").mkdir(exist_ok=True)
    (root / "scripts" / "marque.py").write_text(SCRIPT, encoding="utf-8")
    carte = TilemapDocument(largeur, 15)
    calque = carte.add_object_layer("Événements")
    calque.add_object(TilemapObject(1, "Porte", "point", 40, 120, 0, 0))
    calque.add_object(TilemapObject(2, "Route 1", "point", 100, 50, 0, 0))
    calque.add_object(TilemapObject(3, "Route 2", "point", 200, 50, 0, 0))
    (root / "maps").mkdir()
    carte.save(root / "maps" / "carte.tmj")
    (root / "prefabs").mkdir(exist_ok=True)
    prefab.save(modele if modele is not None else _gobelin(), root / "prefabs" / "gobelin.entity")
    scene = SceneDocument.blank("niveau", largeur * 16, 240)
    entite = EntityData.create("Carte")
    entite.add_component("TilemapRenderer").props["asset"] = "maps/carte.tmj"
    scene.add_entity(entite)
    for e in entites:
        scene.add_entity(e)
    scene.save(root / "scenes" / "niveau.scene")
    return root


def _gobelins(engine):
    return [e for e in engine.scene.entities if e.name == "Gobelin"]


# ── Format, composant, actions ──────────────────────────────────────────────

def test_modele_enregistre_et_copies(tmp_path):
    gobelin = _gobelin()
    chemin = tmp_path / "gobelin.entity"
    prefab.save(gobelin, chemin)
    assert (gobelin.x, gobelin.y) == (300, 200)                     # l'original n'a pas bougé
    modele = prefab.load(chemin)
    assert (modele.x, modele.y) == (0, 0)
    assert (modele.children[0].x, modele.children[0].y) == (0, 4)   # l'enfant garde sa place
    copie = prefab.instantiate(modele, 50, 60)
    assert (copie.x, copie.y, copie.children[0].y) == (50, 60, 64)
    uids = {e.uid for e in modele.all_entities()}
    assert not uids & {e.uid for e in copie.all_entities()}         # de nouveaux uid partout
    assert prefab.instantiate(modele, 0, 0, "Chef").name == "Chef"
    (tmp_path / "faux.entity").write_text("[1, 2]")
    with pytest.raises(ValueError):
        prefab.load(tmp_path / "faux.entity")


def test_dupliquer_renouvelle_les_uid_des_enfants():
    gobelin = _gobelin()
    double = gobelin.clone()
    assert double.children[0].uid != gobelin.children[0].uid


def test_composant_actions_et_catalogue(tmp_path):
    assert "Spawner" in ADDABLE_COMPONENTS and "Spawner" in ComponentData.REGISTRY
    assert {"spawn", "spawner"} <= set(fmt.ACTIONS)
    assert fmt.validate({"action": "spawn"})                         # prefab obligatoire
    assert not fmt.validate({"action": "spawn", "prefab": "prefabs/gobelin.entity", "at": "Porte"})
    root = _projet(tmp_path, [])
    catalogue = core_catalog.build(root)
    assert catalogue.choices("prefab") == ["prefabs/gobelin.entity"]
    assert "prefabs" in core_project.GAME_DATA_FOLDERS


# ── Générateur ──────────────────────────────────────────────────────────────

def test_le_generateur_fait_apparaitre_ses_copies(tmp_path):
    root = _projet(tmp_path, [_generateur("Antre", 80, 100, count=3, interval=0.5,
                                          on_done={"action": "set", "var": "vide", "value": True})])
    engine = _engine(root)
    apparus = _ecoute(engine, "entity.spawned")
    _tick(engine, 0.05)
    assert len(_gobelins(engine)) == 1
    _tick(engine, 1.1)
    gobelins = _gobelins(engine)
    assert len(gobelins) == 3 and len(apparus) == 3
    assert {(g.x, g.y) for g in gobelins} == {(80, 100)}
    assert engine.physics.body_of(gobelins[0]) is not None          # entrés dans le jeu
    assert engine.health.is_dead(gobelins[0]) is False
    _tick(engine, 1.0)
    assert len(_gobelins(engine)) == 3                              # pas plus que count
    for g in gobelins[:2]:
        engine.remove_entity(g)
    engine.update(1 / 60)
    assert not engine.scripts.game.get("vide")                      # il en reste un
    engine.remove_entity(gobelins[2])
    engine.update(1 / 60)
    assert engine.scripts.game.get("vide") is True


def test_au_plus_en_meme_temps_et_sans_fin(tmp_path):
    root = _projet(tmp_path, [_generateur("Antre", 80, 100, count=0, interval=0.1, alive=2)])
    engine = _engine(root)
    _tick(engine, 1.0)
    gobelins = _gobelins(engine)
    assert len(gobelins) == 2
    engine.remove_entity(gobelins[0])
    _tick(engine, 0.2)
    assert len(_gobelins(engine)) == 2                              # un remplaçant


def test_depart_a_l_ecran_et_par_action(tmp_path):
    loin = _generateur("Loin", 1200, 100, start="screen", count=1, interval=0.0)
    commande = _generateur("Commande", 60, 100, start="actions", count=2, interval=0.0)
    root = _projet(tmp_path, [loin, commande], largeur=80)
    engine = _engine(root)
    _tick(engine, 0.5)
    assert _gobelins(engine) == []                                  # hors de la vue, et en attente
    loin_jeu = next(e for e in engine.scene.all_entities() if e.name == "Loin")
    loin_jeu.x = 600                                                # le voici à l'écran (vue 480-800)
    _tick(engine, 0.1)
    assert len(_gobelins(engine)) == 1
    engine.actions.run({"action": "spawner", "entity": "Commande"})
    _tick(engine, 0.1)
    assert len(_gobelins(engine)) == 3
    engine.actions.run({"action": "spawner", "entity": "Commande", "run": "restart"})
    _tick(engine, 0.1)
    assert len(_gobelins(engine)) == 5


def test_action_spawn(tmp_path):
    root = _projet(tmp_path, [EntityData.create("Sorcier", 150, 150)])
    engine = _engine(root)
    engine.actions.run({"action": "spawn", "prefab": "prefabs/gobelin.entity", "at": "Porte",
                        "y": -10, "name": "Éclaireur"})
    engine.actions.run({"action": "spawn", "prefab": "prefabs/gobelin.entity", "at": "Sorcier",
                        "x": 16})
    engine.update(1 / 60)
    eclaireur = next(e for e in engine.scene.entities if e.name == "Éclaireur")
    assert (eclaireur.x, eclaireur.y) == (40, 110)
    assert [(g.x, g.y) for g in _gobelins(engine)] == [(166, 150)]
    assert eclaireur.children[0].y == 114                           # l'ombre suit
    assert engine.actions.run({"action": "spawn", "prefab": "prefabs/absent.entity",
                               "at": "Porte"}) is False


def test_les_copies_ont_tous_leurs_comportements(tmp_path):
    modele = _gobelin(Mover={"path": "Route", "speed": 200.0, "loop": "stop"},
                      Script={"path": "scripts/marque.py"},
                      ParticleEmitter={"effect": "sparkles"})
    root = _projet(tmp_path, [_generateur("Antre", 60, 50, count=2, interval=0.0)],
                   modele=modele)
    engine = _engine(root)
    _tick(engine, 1.0)
    gobelins = _gobelins(engine)
    assert len(gobelins) == 2
    assert all(abs(g.x - 200) < 1 and abs(g.y - 50) < 1 for g in gobelins)   # au bout de la route
    assert engine.scripts.game.get("scripts") == 2
    assert sum(1 for e in engine.particles.emitters if e.entity in gobelins) == 2


# ── Vérification ────────────────────────────────────────────────────────────

def test_verification(tmp_path):
    sans = EntityData.create("Sans modèle", 10, 10)
    sans.add_component("Spawner")
    absent = _generateur("Absent", 10, 10, prefab="prefabs/absent.entity")
    action = EntityData.create("Bouton", 10, 10)
    action.add_component("Pickup").props["actions"] = [
        {"action": "spawn", "prefab": "prefabs/fantome.entity", "at": "Nulle part"}]
    bon = _generateur("Bon", 10, 10, on_done={"action": "spawn",
                                               "prefab": "prefabs/gobelin.entity", "at": "Porte"})
    root = _projet(tmp_path, [sans, absent, action, bon])
    problemes = check_project(root)
    textes = [(p.severity, p.where, p.message) for p in problemes]
    assert any(s == WARNING and "Sans modèle" in w and "sans modèle" in m for s, w, m in textes)
    assert any(s == ERROR and "Absent" in w and "prefabs/absent.entity" in m for s, w, m in textes)
    assert any("Bouton" in w and "prefabs/fantome.entity" in m for _s, w, m in textes)
    assert any("Bouton" in w and "Nulle part" in m for _s, w, m in textes)
    assert not any("Bon" in w for _s, w, _m in textes)


# ── ScenEd ──────────────────────────────────────────────────────────────────

@pytest.fixture
def fenetre(tmp_path):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.ui.main_window import MainWindow
    root = _projet(tmp_path, [EntityData.create("Sorcier", 150, 150)])
    app = QApplication.instance()
    app = app if isinstance(app, OrvyxApp) else OrvyxApp([])
    assert app.project_manager.open(str(root))
    w = MainWindow(app)
    w.scene_editor_tab.reveal(root / "scenes" / "niveau.scene")
    yield w, root
    for tab in w.editor_tabs:
        tab.shutdown()
    w.deleteLater()


def test_scened_enregistre_et_pose_un_modele(fenetre):
    from orvyx.editor.ui.common.file_icons import icon_name_for, is_scene_asset
    w, root = fenetre
    scenes = w.scene_editor_tab
    sorcier = next(e for e in scenes._doc.all_entities() if e.name == "Sorcier")
    sorcier.add_component("Health")
    assert scenes.save_prefab(sorcier.uid, root / "prefabs" / "sorcier")   # extension ajoutée
    modele = prefab.load(root / "prefabs" / "sorcier.entity")
    assert modele.has_component("Health") and (modele.x, modele.y) == (0, 0)
    assert "prefabs/sorcier.entity" in w.app.project_manager.catalog().choices("prefab")
    assert is_scene_asset(root / "prefabs" / "sorcier.entity")
    assert icon_name_for(root / "prefabs" / "sorcier.entity", False) == "file.prefab"
    copie = scenes.add_prefab_entity(str(root / "prefabs" / "sorcier.entity"), 40, 60)
    assert (copie.x, copie.y) == (40, 60) and copie.uid != sorcier.uid
    assert scenes._doc.find_entity(copie.uid) is copie
    scenes._doc.undo()                                               # la pose s'annule
    assert scenes._doc.find_entity(copie.uid) is None
    (root / "prefabs" / "casse.entity").write_text("{")
    assert scenes.add_prefab_entity(str(root / "prefabs" / "casse.entity"), 0, 0) is None
