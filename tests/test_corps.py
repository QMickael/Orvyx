"""Mort animée : le corps d'une entité qui a un clip « death » reste quelques
secondes à sa place, joue sa mort une fois, puis s'efface ; un bâtiment
détruit laisse sa ruine (image de restes)."""

from PIL import Image
from test_degats_contact import _engine, _tick
from test_strategie import _projet, _unite

from orvyx.core.animation_set import AnimationSet
from orvyx.runtime.managers.animation import CORPSE_FADE

#: Planche de 4 × 4 cases de 8 px : une colonne par image, une ligne par direction.
CASE = 8


def _anime(unite, **reglages):
    unite.add_component("Animation").props.update(
        sheet="assets/anim.png", columns=4, rows=4, fps=8.0, idle="0", walk="1",
        **reglages)
    return unite


def _partie(tmp_path, ennemi):
    root = _projet(tmp_path, [_unite("H", 200, 240), ennemi])
    Image.new("RGBA", (4 * CASE, 4 * CASE), (90, 90, 200, 255)).save(root / "assets" / "anim.png")
    return _engine(root)


def _vivant(engine, nom):
    return any(e.name == nom for e in engine.scene.all_entities())


def test_le_corps_joue_sa_mort_puis_s_efface(tmp_path):
    ennemi = _anime(_unite("E", 212, 240, 2, vie=1, attaque=False), death="2,3")
    ennemi.get_component("Health").props["corpse_time"] = 3.0
    engine = _partie(tmp_path, ennemi)
    for _ in range(120):
        _tick(engine, 1 / 60)
        if engine.animation.corpses:
            break
    assert not _vivant(engine, "E")                                 # l'entité a quitté le jeu
    (corps,) = engine.animation.corpses
    assert corps.state.clip == "death"
    assert corps.state.region[0] == 2 * CASE                        # première image de la mort
    _tick(engine, 0.3)
    assert corps.state.region[0] == 3 * CASE                        # la dernière reste (pas de boucle)
    _tick(engine, 0.3)
    assert corps.state.region[0] == 3 * CASE
    assert corps.state.drawable.opacity == 1.0
    _tick(engine, 3.0 - 0.6 - CORPSE_FADE / 2)
    assert 0.0 < corps.state.drawable.opacity < 0.75                # s'efface
    _tick(engine, CORPSE_FADE)
    assert engine.animation.corpses == []


def test_pas_de_corps_sans_clip_de_mort_ou_sans_duree(tmp_path):
    sans_clip = _anime(_unite("E", 212, 240, 2, vie=1, attaque=False))
    engine = _partie(tmp_path / "a", sans_clip)
    _tick(engine, 2.0)
    assert not _vivant(engine, "E") and engine.animation.corpses == []
    sans_duree = _anime(_unite("E", 212, 240, 2, vie=1, attaque=False), death="2,3")
    sans_duree.get_component("Health").props["corpse_time"] = 0.0
    engine = _partie(tmp_path / "b", sans_duree)
    _tick(engine, 2.0)
    assert not _vivant(engine, "E") and engine.animation.corpses == []


def test_la_mort_d_une_planche_en_grille_ne_boucle_pas():
    props = {"columns": 4, "rows": 1, "directions": "right", "idle": "0", "death": "1,2,3"}
    anims, _ = AnimationSet.from_component(props, "a.png", (32, 8))
    assert not anims.get("death").loop and anims.get("idle").loop


def test_un_batiment_detruit_laisse_sa_ruine(tmp_path):
    tour = _unite("T", 212, 240, 2, vie=1, attaque=False)
    tour.add_component("Sprite").props.update(asset="assets/u.png", foot=3.0)
    tour.get_component("Health").props.update(remains="assets/ruine.png", corpse_time=2.0)
    root = _projet(tmp_path, [_unite("H", 200, 240), tour])
    Image.new("RGBA", (16, 6), (120, 110, 100, 255)).save(root / "assets" / "ruine.png")
    engine = _engine(root)
    for _ in range(120):
        _tick(engine, 1 / 60)
        if engine.animation.corpses:
            break
    assert not _vivant(engine, "T")
    (ruine,) = engine.animation.corpses
    assert ruine.state is None and ruine.drawable.image.name == "ruine.png"
    assert (ruine.drawable.width, ruine.drawable.height) == (16, 6)
    assert ruine.drawable.foot == 3.0                               # posée comme le Sprite
    _tick(engine, 1.5)
    assert 0.0 < ruine.drawable.opacity < 1.0
    _tick(engine, 0.6)
    assert engine.animation.corpses == []


def test_une_image_de_restes_illisible_ne_laisse_rien(tmp_path):
    tour = _unite("T", 212, 240, 2, vie=1, attaque=False)
    tour.add_component("Sprite").props["asset"] = "assets/u.png"
    tour.get_component("Health").props["remains"] = "assets/absente.png"
    engine = _engine(_projet(tmp_path, [_unite("H", 200, 240), tour]))
    _tick(engine, 2.0)
    assert not _vivant(engine, "T") and engine.animation.corpses == []
