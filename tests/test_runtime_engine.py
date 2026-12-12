"""Moteur sans fenêtre : bus d'événements, Engine, PhysicsManager."""

import pymunk
import pytest

from orvyx.core import project as core_project
from orvyx.runtime.engine import Engine
from orvyx.runtime.events import EventBus
from orvyx.runtime.managers import Manager, PhysicsManager
from orvyx.runtime.project import Project


@pytest.fixture
def projet(tmp_path):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Platformer",
                                          width=640, height=480, fps=50, gravity=True)
    return Project.load(str(root))


class Journal(Manager):
    """Manager de test qui note ses appels dans une liste partagée."""

    name = "journal"

    def __init__(self, engine, log=None):
        super().__init__(engine)
        self.log = log if log is not None else []

    def setup(self):
        self.log.append(("setup", self.name))

    def update(self, dt):
        self.log.append(("update", self.name, dt))

    def draw(self):
        self.log.append(("draw", self.name))

    def shutdown(self):
        self.log.append(("shutdown", self.name))


# --- EventBus ----------------------------------------------------------------

def test_bus_publie_aux_abonnes_dans_l_ordre():
    bus, recu = EventBus(), []
    bus.subscribe("a", lambda x: recu.append(("1", x)))
    bus.subscribe("a", lambda x: recu.append(("2", x)))
    bus.emit("a", 7)
    bus.emit("b", 8)
    assert recu == [("1", 7), ("2", 7)]


def test_bus_abonnement_unique_et_desabonnement():
    bus, recu = EventBus(), []

    def h():
        recu.append(1)

    bus.subscribe("a", h)
    bus.subscribe("a", h)
    bus.emit("a")
    assert recu == [1]
    assert bus.unsubscribe("a", h)
    assert not bus.unsubscribe("a", h)
    bus.emit("a")
    assert recu == [1]


def test_bus_desabonnement_pendant_la_publication():
    bus, recu = EventBus(), []

    def premier():
        recu.append("premier")
        bus.unsubscribe("a", premier)

    bus.subscribe("a", premier)
    bus.subscribe("a", lambda: recu.append("second"))
    bus.emit("a")
    bus.emit("a")
    assert recu == ["premier", "second", "second"]


# --- Engine ------------------------------------------------------------------

def test_engine_par_defaut_expose_la_physique(projet):
    engine = Engine(projet)
    assert isinstance(engine.physics, PhysicsManager)
    assert engine.physics in engine.managers


def test_engine_cycle_de_vie_et_ordre(projet):
    log = []

    class A(Journal):
        name = "a"

    class B(Journal):
        name = "b"

    engine = Engine(projet, managers=[])
    engine.add_manager(A(engine, log))
    engine.add_manager(B(engine, log))
    evenements = []
    engine.events.subscribe("engine.started", lambda: evenements.append("started"))
    engine.events.subscribe("scene.loaded", lambda s: evenements.append(s.name))
    engine.events.subscribe("engine.stopping", lambda: evenements.append("stopping"))

    engine.update(0.1)          # pas démarré : ignoré
    engine.start()
    engine.update(0.02)
    engine.draw()
    engine.stop()
    engine.stop()               # deuxième arrêt sans effet

    assert log == [
        ("setup", "a"), ("setup", "b"),
        ("update", "a", 0.02), ("update", "b", 0.02),
        ("draw", "a"), ("draw", "b"),
        ("shutdown", "b"), ("shutdown", "a"),
    ]
    assert evenements == ["started", engine.scene.name, "stopping"]
    assert not engine.running


def test_engine_charge_la_scene_du_projet(projet):
    engine = Engine(projet)
    engine.start()
    assert [e.name for e in engine.scene.all_entities()]
    engine.stop()


def test_engine_refuse_un_nom_de_manager_invalide(projet):
    engine = Engine(projet, managers=[])

    class SansNom(Manager):
        pass

    class Doublon(Manager):
        name = "events"     # masquerait le bus

    with pytest.raises(ValueError):
        engine.add_manager(SansNom(engine))
    with pytest.raises(ValueError):
        engine.add_manager(Doublon(engine))
    engine.add_manager(Journal(engine))
    with pytest.raises(ValueError):
        engine.add_manager(Journal(engine))


def test_engine_refuse_un_ajout_apres_le_demarrage(projet):
    engine = Engine(projet, managers=[])
    engine.start()
    with pytest.raises(RuntimeError):
        engine.add_manager(Journal(engine))


# --- PhysicsManager ----------------------------------------------------------

def test_physique_gravite_et_pas_fixe(projet):
    engine = Engine(projet)
    engine.start()
    physique = engine.physics
    assert physique.step == pytest.approx(1 / 50)
    assert tuple(physique.space.gravity) == (0.0, 900.0)   # y vers le bas

    corps = pymunk.Body(1, 10)
    corps.position = (100, 40)  # dans le ciel du niveau du modèle, loin des murs
    physique.space.add(corps, pymunk.Circle(corps, 5))
    engine.update(0.03)         # 1 pas de 0,02 s, reste 0,01 s
    assert corps.velocity.y == pytest.approx(900 * 0.02)
    engine.update(0.01)         # le reste complète un 2e pas
    assert corps.velocity.y == pytest.approx(900 * 0.04)

    engine.stop()
    assert not physique.space.bodies


def test_physique_sans_gravite_et_plafond_de_pas(tmp_path):
    root, _ = core_project.create_project("Jeu", tmp_path, template="RPG", fps=60)
    engine = Engine(Project.load(str(root)))
    engine.start()
    physique = engine.physics
    assert tuple(physique.space.gravity) == (0.0, 0.0)

    corps = pymunk.Body(1, 10)
    corps.velocity = (60, 0)
    physique.space.add(corps, pymunk.Circle(corps, 5))
    engine.update(10.0)         # gel de 10 s : au plus MAX_STEPS pas
    assert corps.position.x == pytest.approx(60 * PhysicsManager.MAX_STEPS / 60)
    assert physique._accumulator == 0.0
