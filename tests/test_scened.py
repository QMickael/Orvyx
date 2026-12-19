"""Ticket 3.3 : ScenEd migré vers le Design System, et les bugs trouvés en route."""
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtGui import QKeySequence, QShortcut  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from orvyx.core.scene import EntityData, SceneDocument  # noqa: E402

DOSSIER = Path(__file__).resolve().parent.parent / "orvyx" / "editor" / "ui" / "tabs" / "scene_editor"


# ══════════════════════════════════════════════════════════════════════════════
#  Règles du Design System (analyse du code source)
# ══════════════════════════════════════════════════════════════════════════════

def _sources():
    return {p.name: p.read_text(encoding="utf-8") for p in DOSSIER.glob("*.py")}


def test_aucune_couleur_en_dur():
    motif = re.compile(r"""["']#[0-9a-fA-F]{3,8}\b|QColor\(\s*\d|rgba?\(\s*\d""")
    assert {nom: motif.findall(src) for nom, src in _sources().items() if motif.search(src)} == {}


def test_ni_ancienne_api_de_theme_ni_qtawesome_direct():
    interdit = re.compile(r"orvyx\.editor\.ui\.theme\b|get_editor_theme|get_chrome_colors|"
                          r"icon_color|is_dark_theme|import qtawesome|qta\.")
    assert {nom: interdit.findall(src) for nom, src in _sources().items()
            if interdit.search(src)} == {}


def test_pas_d_alias_de_traduction():
    """lupdate ignore « N = QT_TRANSLATE_NOOP » et « _t(...) » : textes non traduits."""
    alias = re.compile(r"^\s*\w+\s*=\s*QT_TRANSLATE_NOOP\s*$|def _t\(", re.M)
    assert [nom for nom, src in _sources().items() if alias.search(src)] == []


# ══════════════════════════════════════════════════════════════════════════════
#  Modèle : déplacer une entité dans l'arbre
# ══════════════════════════════════════════════════════════════════════════════

def _scene():
    doc = SceneDocument.blank()
    a, b, c = (EntityData.create(n, x=i * 10, y=5) for i, n in enumerate("ABC"))
    doc.entities += [a, b]
    a.children.append(c)
    doc.mark_saved()
    return doc, a, b, c


def test_changer_de_parent():
    doc, a, b, c = _scene()
    assert doc.reparent_entity(b.uid, a.uid, 0)
    assert doc.entities == [a] and a.children == [b, c]
    assert (b.x, b.y) == (10, 5)                     # position conservée
    assert doc.reparent_entity(c.uid, None)          # retour à la racine, en dernier
    assert doc.entities == [a, c] and a.children == [b]
    assert doc.undo() and [e.name for e in doc.entities] == ["A"]
    assert [e.name for e in doc.entities[0].children] == ["B", "C"]


def test_changer_l_ordre_entre_freres():
    doc, a, b, c = _scene()
    assert doc.reparent_entity(b.uid, None, 0)
    assert doc.entities == [b, a]
    assert not doc.reparent_entity(b.uid, None, 0)   # rien ne change : refusé, pas d'annulation


def test_boucle_refusee():
    doc, a, b, c = _scene()
    assert not doc.reparent_entity(a.uid, c.uid)     # A sous son propre enfant
    assert not doc.reparent_entity(a.uid, a.uid)
    assert not doc.reparent_entity("inconnu", None)
    assert not doc.can_undo


def test_dupliquer_un_enfant_reste_sous_son_parent():
    doc, a, b, c = _scene()
    clone = doc.duplicate_entity(c.uid)
    assert a.children == [c, clone] and len(doc.entities) == 2


# ══════════════════════════════════════════════════════════════════════════════
#  Onglet
# ══════════════════════════════════════════════════════════════════════════════

@pytest.fixture
def app(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    a = OrvyxApp([])
    yield a
    a.set_language("en")
    a.set_theme("dracula")


@pytest.fixture
def tab(app):
    from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
    t = SceneEditorTab(app)
    t.resize(1200, 700)
    t._doc = SceneDocument.from_template("Platformer", width=640, height=360)
    camera = next(e for e in t._doc.all_entities() if e.name == "Camera")
    t._doc.reparent_entity(camera.uid, None)       # à la racine, comme ces tests l'attendent
    t._doc._history.clear()                        # sans point d'annulation
    t._doc.mark_saved()
    t._refresh_panels()
    t._refresh_toolbar_state()
    t._update_scene_label()
    yield t
    t.shutdown()
    t.deleteLater()


def _entite(tab, nom):
    return next(e for e in tab._doc.all_entities() if e.name == nom)


def test_composants_communs(tab):
    from orvyx.editor.ui.common import OrvyxDockWidget, OrvyxStatusBar, OrvyxToolBar
    assert isinstance(tab._toolbar, OrvyxToolBar)
    assert isinstance(tab._status, OrvyxStatusBar)
    assert isinstance(tab._hierarchy, OrvyxDockWidget) and isinstance(tab._inspector, OrvyxDockWidget)
    assert tab._status.field_ids() == ["coords", "zoom", "tool", "scene"]
    assert tab._status.field("scene").text() == "main  (640×360)"


def test_choisir_un_outil_atteint_le_canevas(tab):
    """_set_tool était défini deux fois : le second, vide, l'emportait."""
    for outil, curseur in (("pan", Qt.CursorShape.OpenHandCursor), ("zoom", Qt.CursorShape.CrossCursor),
                           ("move", Qt.CursorShape.SizeAllCursor)):
        tab._toolbar.action(f"tool.{outil}").trigger()
        assert tab._canvas._tool == outil and tab._canvas.cursor().shape() == curseur
    assert tab._status.field("tool").text() == "Move"
    assert tab._toolbar.action("tool.move").shortcut() == QKeySequence("W")


def test_options_d_affichage(tab):
    tb, c = tab._toolbar, tab._canvas
    assert tab.view_options() == {"view.grid": True, "view.snap": False,
                                  "view.colliders": True, "view.cameras": True,
                                  "view.labels": True}
    tb.action("view.snap").trigger()
    tb.action("view.grid").trigger()
    assert c._snap_to_grid and not c._show_grid


def test_suppr_et_ctrl_d_non_ambigus(tab):
    """Les mêmes raccourcis dans la hiérarchie et l'onglet : Qt n'en déclenchait aucun."""
    doublons = {QKeySequence("Delete"), QKeySequence("Ctrl+D")}
    raccourcis = [s.key() for s in tab._hierarchy.findChildren(QShortcut)]
    assert not doublons & set(raccourcis)


def test_ajouter_un_composant(tab):
    """Le menu appelait self._t, absent de l'inspecteur : rien ne s'ouvrait."""
    joueur = _entite(tab, "Player")
    tab.on_entity_selected(joueur.uid)
    menu = tab._inspector.add_component_menu()
    actions = {a.data(): a for a in menu.actions()}
    assert not actions["Sprite"].isEnabled()                 # déjà présent
    actions["CircleCollider"].trigger()
    assert joueur.has_component("CircleCollider")
    assert [s.type_id for s in tab._inspector._sections][-1] == "CircleCollider"
    assert tab._toolbar.action("edit.undo").isEnabled()
    tab._toolbar.action("edit.undo").trigger()
    assert not _entite(tab, "Player").has_component("CircleCollider")


def test_modifier_un_champ_s_annule_en_une_fois(tab):
    joueur = _entite(tab, "Player")
    tab.on_entity_selected(joueur.uid)
    section = next(s for s in tab._inspector._sections if s.type_id == "Transform")
    champ = section._field_widgets["x"]
    for v in (10, 11, 12):                                   # frappe, flèches…
        champ.setValue(v)
    assert _entite(tab, "Player").x == 12
    tab._on_undo()
    assert _entite(tab, "Player").x == 320                   # une seule annulation suffit
    assert not tab._doc.can_undo


def test_renommer_depuis_l_inspecteur(tab):
    joueur = _entite(tab, "Player")
    tab.on_entity_selected(joueur.uid)
    tab._inspector._edit_name.setText("Héros")
    assert tab._hierarchy.item_for(joueur.uid).text(0) == "Héros"
    tab._on_undo()
    assert _entite(tab, "Player")


def test_masquer_depuis_la_hierarchie(tab):
    from orvyx.editor.ui.tabs.scene_editor.hierarchy_panel import COL_VIS
    joueur = _entite(tab, "Player")
    tab.on_entity_selected(joueur.uid)
    item = tab._hierarchy.item_for(joueur.uid)
    tab._hierarchy._tree.itemClicked.emit(item, COL_VIS)     # un clic suffit (avant : double-clic)
    assert not joueur.visible
    assert not tab._inspector._chk_visible.isChecked()
    tab._on_undo()
    assert _entite(tab, "Player").visible


def test_ajouter_un_enfant(tab):
    """« Ajouter une entité enfant » ajoutait l'entité à la racine."""
    joueur = _entite(tab, "Player")
    tab._hierarchy.add_child_requested.emit(joueur.uid)
    assert len(joueur.children) == 1
    enfant = joueur.children[0]
    assert (enfant.x, enfant.y) == (joueur.x, joueur.y)
    assert tab._selected_uids == [enfant.uid]
    assert tab._hierarchy.item_for(enfant.uid).parent() is tab._hierarchy.item_for(joueur.uid)


def test_nouvelle_entite_au_centre(tab):
    tab._toolbar.action("entity.add").trigger()
    e = tab._doc.find_entity(tab._selected_uid)
    assert (e.x, e.y) == (320, 180)


def test_glisser_deposer_modifie_la_scene(tab):
    """Le glisser-déposer changeait l'arbre affiché mais pas la scène."""
    joueur, camera = _entite(tab, "Player"), _entite(tab, "Camera")
    tab._hierarchy.set_grouped(False)                # le glisser-déposer : ordre de la scène
    tree = tab._hierarchy._tree
    item = tab._hierarchy.item_for(camera.uid)
    tree.takeTopLevelItem(tree.indexOfTopLevelItem(item))    # ce que fait le dépôt de Qt
    tab._hierarchy.item_for(joueur.uid).addChild(item)
    tree.entity_dropped.emit(camera.uid)
    assert [e.name for e in tab._doc.entities] == ["Sky", "Hills", "Player"]
    assert _entite(tab, "Player").children[0].name == "Camera"
    tab._on_undo()
    assert [e.name for e in tab._doc.entities] == ["Sky", "Hills", "Player", "Camera"]
    assert tab._hierarchy._tree.topLevelItemCount() == 4


def test_selection_multiple_dans_la_hierarchie(tab):
    uids = [e.uid for e in tab._doc.entities]
    tab.on_selection_changed(uids)
    assert len(tab._hierarchy._tree.selectedItems()) == 4
    assert tab._inspector._empty_lbl.text() == "4 entities selected"


def test_supprimer_la_selection(tab):
    joueur = _entite(tab, "Player")
    tab.on_entity_selected(joueur.uid)
    tab._toolbar.action("entity.delete").trigger()
    assert [e.name for e in tab._doc.entities] == ["Sky", "Hills", "Camera"]
    assert tab._selected_uids == [] and tab._inspector._entity is None


def test_annuler_garde_une_selection_valide(tab):
    tab._toolbar.action("entity.add").trigger()
    nouvelle = tab._selected_uid
    tab._on_undo()
    assert tab._doc.find_entity(nouvelle) is None
    assert tab._selected_uids == [] and not tab._toolbar.action("entity.delete").isEnabled()


def test_suit_la_langue(app, tab):
    app.set_language("fr")
    QApplication.processEvents()
    assert [a.text() for a in tab.menu_bar.actions()] == ["Scène", "Édition", "Vue"]
    assert tab._hierarchy.windowTitle() == "Hiérarchie"
    assert tab._inspector.windowTitle() == "Inspecteur"
    assert tab._toolbar.action("tool.pan").text() == "Défiler"
    assert tab._status.field("tool").text() == "Sélection"


def test_suit_le_theme(app, tab):
    for nom in ("github_light", "nord"):
        app.set_theme(nom)
        QApplication.processEvents()
        assert tab._canvas._bg_color == app.theme.get_color("window.bg")
        assert tab._hierarchy.theme.get_css("window.bg") in tab._hierarchy.widget().styleSheet()


# ── Canevas ───────────────────────────────────────────────────────────────────

def _canevas(w, h, doc):
    from orvyx.editor.ui.tabs.scene_editor.scene_canvas import SceneCanvasWidget
    c = SceneCanvasWidget()
    c.set_document(doc)
    c.resize(w, h)
    c.grab()
    return c


def test_la_vue_reste_en_place_apres_une_modification(app):
    """Chaque ajout, suppression ou annulation recadrait la vue."""
    doc = SceneDocument.blank(width=640, height=360)
    c = _canevas(800, 500, doc)
    c.zoom_in()
    zoom, decalage = c.zoom, c._offset
    doc.add_entity(EntityData.create("E"))
    c.set_document(doc)                                     # même scène, modifiée
    assert (c.zoom, c._offset) == (zoom, decalage)
    c.set_document(SceneDocument.blank(width=640, height=360))   # autre scène : recadrée
    assert c.auto_fit and c.zoom != zoom


def test_redimensionner_recadre_seulement_en_mode_ajuste(app):
    c = _canevas(800, 500, SceneDocument.blank(width=640, height=360))
    ajuste = c.zoom
    c.resize(1200, 800)
    c.grab()
    assert c.zoom > ajuste                                  # suit la vue
    c.zoom_out()
    zoom = c.zoom
    c.resize(800, 500)
    c.grab()
    assert c.zoom == zoom                                   # zoom choisi : gardé


def test_grille_lisible_sur_le_fond_de_la_scene(app):
    """En thème clair, la grille noire disparaissait sur le fond sombre de la scène."""
    app.set_theme("github_light")
    sombre = SceneDocument.blank()
    sombre.bg_color = "#101018"
    c = _canevas(400, 300, sombre)
    assert c._grid_ink(40).lightnessF() > 0.9 and c._label_color.lightnessF() > 0.9
    clair = SceneDocument.blank()
    clair.bg_color = "#f0f0f0"
    c.set_document(clair)
    assert c._grid_ink(40).lightnessF() < 0.1
    img = c.grab().toImage()
    assert img.pixelColor(c.width() // 2, c.height() // 2).lightnessF() > 0.8


def test_toutes_les_entites_selectionnees_sont_en_surbrillance(app):
    doc = SceneDocument.blank(width=200, height=200)
    a, b = EntityData.create("A", 50, 100), EntityData.create("B", 150, 100)
    doc.entities += [a, b]
    c = _canevas(400, 400, doc)
    c.set_selection([a.uid, b.uid])
    img = c.grab().toImage()
    sel = c._sel_color
    for e in (a, b):
        badge = c._badges[e.uid]                              # bord du badge de l'entité (10.14)
        coul = img.pixelColor(round(badge.right()) - 1, round(badge.center().y()))
        assert abs(coul.hue() - sel.hue()) < 20, e.name


def test_l_inspecteur_ne_deborde_pas(tab):
    """Les champs numériques (plage ±1e9) élargissaient l'inspecteur : coupé à droite."""
    tab.on_entity_selected(_entite(tab, "Player").uid)
    assert tab._inspector._sections_box.minimumSizeHint().width() <= 230


def test_clic_dans_le_vide_deselectionne(tab):
    from PySide6.QtCore import QPoint
    from PySide6.QtTest import QTest
    tab.show()
    QApplication.processEvents()
    c = tab._canvas
    joueur = _entite(tab, "Player")
    _entite(tab, "Camera").x = 600                            # pas sous le joueur
    QTest.mouseClick(c, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier,
                     c.world_to_screen(joueur.x, joueur.y).toPoint())
    assert tab._selected_uids == [joueur.uid]
    QTest.mouseClick(c, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.ControlModifier, QPoint(3, 3))
    assert tab._selected_uids == [joueur.uid]                 # Ctrl : on garde
    QTest.mouseClick(c, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(3, 3))
    assert tab._selected_uids == [] and tab._inspector._entity is None


# ══════════════════════════════════════════════════════════════════════════════
#  Images des sprites
#  (la vue ne dessinait qu'un carré barré, jamais l'image choisie)
# ══════════════════════════════════════════════════════════════════════════════

ROUGE = (230, 40, 40, 255)


def _png(path, w=4, h=4, rgba=ROUGE):
    from PySide6.QtGui import QColor, QImage
    path.parent.mkdir(parents=True, exist_ok=True)
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(QColor(*rgba))
    img.save(str(path))
    return path


def _scene_avec_sprite(asset, **props):
    doc = SceneDocument.blank(width=200, height=200)
    doc.bg_color = "#000000"
    e = EntityData.create("Héros", 100, 100)
    sprite = e.add_component("Sprite")
    sprite.props["asset"] = asset
    sprite.props.update(props)
    doc.entities.append(e)
    return doc, e


def _couleur_au_centre(c, e):
    p = c.world_to_screen(e.x, e.y)
    return c.grab().toImage().pixelColor(round(p.x()), round(p.y())).getRgb()


def test_chemins_des_assets(tmp_path):
    from orvyx.editor.ui.tabs.scene_editor.sprite_images import relative_asset, resolve_asset
    dedans, dehors = tmp_path / "jeu" / "assets" / "a.png", tmp_path / "ailleurs.png"
    assert relative_asset(dedans, tmp_path / "jeu") == "assets/a.png"
    assert relative_asset(dehors, tmp_path / "jeu") == str(dehors)
    assert resolve_asset("assets/a.png", tmp_path / "jeu") == dedans
    assert resolve_asset(str(dehors), None) == dehors
    assert resolve_asset("assets/a.png", None) is None and resolve_asset("", tmp_path) is None


def test_la_vue_dessine_l_image_du_sprite(app, tmp_path):
    _png(tmp_path / "assets" / "heros.png")
    doc, e = _scene_avec_sprite("assets/heros.png")
    c = _canevas(400, 400, doc)
    assert _couleur_au_centre(c, e) != ROUGE                 # pas de projet : chemin introuvable
    c.set_asset_root(tmp_path)
    assert _couleur_au_centre(c, e) == ROUGE
    r = c._entity_world_rect(e)                               # sélection = taille de l'image
    assert (r.width(), r.height()) == (4, 4)
    e.get_component("Transform").props["scale_x"] = 3
    assert c._entity_world_rect(e).width() == 12


def test_chemin_absolu_teinte_opacite_masque(app, tmp_path):
    from PySide6.QtGui import QColor
    blanc = _png(tmp_path / "blanc.png", rgba=(255, 255, 255, 255))
    doc, e = _scene_avec_sprite(str(blanc), tint="#00ff00")
    c = _canevas(400, 400, doc)
    assert _couleur_au_centre(c, e) == (0, 255, 0, 255)       # teinte
    e.get_component("Sprite").props.update(tint="#ffffff", opacity=0.5)
    gris = QColor(*_couleur_au_centre(c, e))
    assert 100 < gris.red() < 160                             # à moitié sur fond noir
    e.get_component("Sprite").props["visible"] = False
    assert _couleur_au_centre(c, e)[:3] != (255, 255, 255)


def test_sprite_orvyx_et_rechargement(app, tmp_path):
    import os
    from orvyx.core.sprite import SpriteDocument as Sprite
    chemin = tmp_path / "piece.osprite"
    s = Sprite.blank(2, 2)
    for x in range(2):
        for y in range(2):
            s.set_pixel(0, 0, x, y, ROUGE)
    s.save_orvyx(chemin)
    doc, e = _scene_avec_sprite(str(chemin))
    c = _canevas(400, 400, doc)
    assert _couleur_au_centre(c, e) == ROUGE
    png = _png(tmp_path / "piece.png", rgba=(40, 40, 230, 255))
    e.get_component("Sprite").props["asset"] = str(png)
    assert _couleur_au_centre(c, e) == (40, 40, 230, 255)
    _png(png, rgba=(40, 230, 40, 255))                       # modifié sur le disque (SpritEd…)
    st = png.stat()
    os.utime(png, (st.st_atime, st.st_mtime + 5))
    c.hide()
    c.show()                                                 # retour sur la vue : dates relues
    assert _couleur_au_centre(c, e) == (40, 230, 40, 255)


def test_choisir_le_fichier_dans_l_inspecteur(app, tmp_path):
    """Avec un projet ouvert : chemin relatif au projet, image visible tout de suite."""
    from orvyx.editor.ui.tabs.scene_editor.inspector_panel import _AssetField
    from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
    t = SceneEditorTab(app)                                  # onglet créé avant d'ouvrir le projet
    try:
        racine = app.project_manager.create("Jeu", str(tmp_path), 320, 240, "Empty")
        image = _png(racine / "assets" / "heros.png")
        t.resize(1000, 600)
        t._canvas.resize(600, 400)
        t._canvas.grab()
        t._toolbar.action("entity.add").trigger()
        e = t._doc.find_entity(t._selected_uid)
        t._inspector._on_add_comp("Sprite")
        section = next(s for s in t._inspector._sections if s.type_id == "Sprite")
        champ = section._field_widgets["asset"]
        assert isinstance(champ, _AssetField)
        champ.choose(str(image))
        assert e.get_component("Sprite").props["asset"] == "assets/heros.png"
        t.on_selection_changed([])                           # le repère de sélection couvre le centre
        assert _couleur_au_centre(t._canvas, e) == ROUGE
    finally:
        t.shutdown()
        t.deleteLater()


# ══════════════════════════════════════════════════════════════════════════════
#  Panneau Projet
# ══════════════════════════════════════════════════════════════════════════════

def _attendre(condition, delai_ms=3000):
    """Le modèle de fichiers lit les dossiers en arrière-plan."""
    from PySide6.QtCore import QElapsedTimer
    from PySide6.QtTest import QTest
    chrono = QElapsedTimer()
    chrono.start()
    while not condition():
        assert chrono.elapsed() < delai_ms, "délai dépassé"
        QTest.qWait(20)


@pytest.fixture
def projet(app, tmp_path):
    """Onglet ScenEd avec un projet ouvert (une image, du code, des fichiers cachés)."""
    from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
    t = SceneEditorTab(app)
    racine = app.project_manager.create("Jeu", str(tmp_path), 320, 240, "Empty")
    _png(racine / "assets" / "piece.png")
    (racine / ".git").mkdir()
    (racine / "scripts" / "__pycache__").mkdir(parents=True)
    (racine / "scripts" / "joueur.py").write_text("")
    t.resize(1000, 600)
    yield t, racine
    t.shutdown()
    t.deleteLater()


def test_icones_selon_le_type():
    from orvyx.editor.ui.tabs.scene_editor.project_panel import icon_name_for, is_sprite_asset
    assert icon_name_for(Path("a"), True) == "file.folder"
    attendu = {"main.scene": "file.scene", "jeu.orvyx": "file.project", "a.PNG": "file.image",
               "b.osprite": "file.image", "c.tmj": "file.map", "d.ogg": "file.audio",
               "e.py": "file.code", "f.bin": "file.generic"}
    assert {n: icon_name_for(Path(n), False) for n in attendu} == attendu
    assert is_sprite_asset("x.png") and is_sprite_asset("x.osprite") and not is_sprite_asset("x.py")


def test_sans_projet_un_message(app):
    from orvyx.editor.ui.tabs.scene_editor.project_panel import ProjectPanel
    p = ProjectPanel()
    assert p._stack.currentWidget() is p._placeholder
    assert p._placeholder.text() == "No project open"


def test_arborescence_du_projet(projet):
    t, racine = projet
    panneau = t._project
    assert panneau.root == racine and panneau._stack.currentWidget() is panneau._tree

    def noms(parent):
        """Noms affichés sous ``parent`` (lecture demandée, comme la vue en dépliant)."""
        if panneau._proxy.canFetchMore(parent):
            panneau._proxy.fetchMore(parent)
        return {panneau._proxy.index(r, 0, parent).data() for r in range(panneau._proxy.rowCount(parent))}
    # (pas d'index_for avant la lecture du dossier : le modèle le croirait déjà lu)
    _attendre(lambda: {"assets", "scenes", "scripts"} <= noms(panneau._tree.rootIndex()))
    racine_vue = panneau._tree.rootIndex()
    assert panneau.path_at(racine_vue) == racine              # la vue part bien du projet
    assert ".git" not in noms(racine_vue) and {"assets", "scenes", "scripts"} <= noms(racine_vue)
    scripts = lambda: panneau.index_for(racine / "scripts")  # noqa: E731 (index non persistant)
    _attendre(lambda: "joueur.py" in noms(scripts()))
    assert "__pycache__" not in noms(scripts())
    icone = panneau._proxy.data(panneau.index_for(racine / "scripts" / "joueur.py"),
                                Qt.ItemDataRole.DecorationRole)
    assert not icone.isNull()


def test_fermer_le_projet_vide_le_panneau(app, projet):
    t, _ = projet
    app.project_manager.close()
    assert t._project.root is None and t._project._stack.currentWidget() is t._project._placeholder


def test_double_clic_sur_une_scene_l_ouvre(projet):
    t, racine = projet
    autre = racine / "scenes" / "niveau2.scene"
    SceneDocument.blank("niveau2").save(autre)
    _attendre(lambda: t._project.index_for(autre).isValid())
    t._project._on_double_clicked(t._project.index_for(autre))
    assert t._scene_path == str(autre) and t._doc.name == "niveau2"


def test_double_clic_sur_une_image_l_ajoute(projet):
    t, racine = projet
    image = racine / "assets" / "piece.png"
    _attendre(lambda: t._project.index_for(image).isValid())
    t._project._on_double_clicked(t._project.index_for(image))
    e = t._doc.find_entity(t._selected_uid)
    assert e.name == "piece" and (e.x, e.y) == (160, 120)     # centre de la scène 320×240
    assert e.get_component("Sprite").props["asset"] == "assets/piece.png"


def _depot(widget, chemins, pos=None):
    from PySide6.QtCore import QMimeData, QPointF, QUrl
    from PySide6.QtGui import QDropEvent, QDragEnterEvent
    mime = QMimeData()
    mime.setUrls([QUrl.fromLocalFile(str(c)) for c in chemins])
    pos = pos or QPointF(widget.width() / 2, widget.height() / 2)
    entree = QDragEnterEvent(pos.toPoint(), Qt.DropAction.CopyAction, mime,
                             Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    widget.dragEnterEvent(entree)
    if not entree.isAccepted():
        return False
    widget.dropEvent(QDropEvent(pos, Qt.DropAction.CopyAction, mime,
                                Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier))
    return True


def test_glisser_une_image_dans_la_vue(projet):
    from PySide6.QtCore import QPointF
    t, racine = projet
    c = t._canvas
    c.resize(600, 400)
    c.grab()
    assert not _depot(c, [racine / "scripts" / "joueur.py"])   # pas une image : refusé
    avant = len(t._doc.entities)
    cible = c.world_to_screen(50, 60)
    assert _depot(c, [racine / "assets" / "piece.png"], QPointF(cible))
    assert len(t._doc.entities) == avant + 1
    e = t._doc.find_entity(t._selected_uid)
    assert (round(e.x), round(e.y)) == (50, 60)               # à l'endroit du dépôt
    assert e.get_component("Sprite").props["asset"] == "assets/piece.png"
    t._on_undo()
    assert len(t._doc.entities) == avant


def test_glisser_une_image_sur_le_champ_ressource(projet):
    t, racine = projet
    t._toolbar.action("entity.add").trigger()
    t._inspector._on_add_comp("Sprite")
    section = next(s for s in t._inspector._sections if s.type_id == "Sprite")
    champ = section._field_widgets["asset"]
    assert not _depot(champ, [racine / "scripts" / "joueur.py"])
    assert _depot(champ, [racine / "assets" / "piece.png"])
    assert t._doc.find_entity(t._selected_uid).get_component("Sprite").props["asset"] == "assets/piece.png"


def test_panneau_projet_dans_le_menu_vue(projet):
    t, _ = projet
    actions = t.menu_bar.actions()                            # garder la liste en vie (PySide)
    vue = next(a.menu() for a in actions if a.text() == "View")
    assert t._project.toggleViewAction() in vue.actions()


def test_la_vue_revient_sur_le_dossier_du_projet(projet):
    """L'index de la racine, calculé pendant le chargement, pouvait viser le
    dossier parent une fois le modèle réorganisé (le panneau montrait alors
    les dossiers voisins du projet). Il est recalculé à chaque chargement."""
    from PySide6.QtCore import QModelIndex
    t, racine = projet
    panneau = t._project
    _attendre(lambda: panneau._proxy.mapFromSource(panneau._model.index(str(racine))).isValid())
    for signal in (panneau._model.directoryLoaded, panneau._proxy.layoutChanged,
                   panneau._proxy.rowsInserted, panneau._proxy.modelReset):
        panneau._tree.setRootIndex(QModelIndex())            # racine perdue
        if signal is panneau._model.directoryLoaded:
            signal.emit(str(racine))
        elif signal is panneau._proxy.rowsInserted:
            signal.emit(QModelIndex(), 0, 0)
        else:
            signal.emit()
        QApplication.processEvents()                          # recalcul différé
        assert panneau.path_at(panneau._tree.rootIndex()) == racine, signal


# ══════════════════════════════════════════════════════════════════════════════
#  Cartes (TilemapRenderer)
#  (la vue n'affichait pas la carte référencée par la scène)
# ══════════════════════════════════════════════════════════════════════════════

BLEU = (40, 40, 230, 255)


def _carte(tmp_path):
    """Carte 3×2 de tuiles 8 px enregistrée par TileMapEd (.tmj) : jeu de deux
    tuiles (rouge, bleue) dans ``assets/``, chemin relatif à la carte."""
    from PySide6.QtGui import QColor, QImage
    from orvyx.core.tilemap import TilemapDocument, TilesetRef
    (tmp_path / "assets").mkdir(exist_ok=True)
    jeu = QImage(16, 8, QImage.Format.Format_ARGB32)
    jeu.fill(QColor(*ROUGE))
    for x in range(8, 16):
        for y in range(8):
            jeu.setPixelColor(x, y, QColor(*BLEU))
    jeu.save(str(tmp_path / "assets" / "jeu.png"))
    carte = TilemapDocument(width=3, height=2, tile_width=8, tile_height=8)
    carte.add_tileset(TilesetRef(1, "jeu", "../assets/jeu.png", 8, 8,
                                 image_width=16, image_height=8))
    for x in range(3):
        for y in range(2):
            carte.paint_tile(0, x, y, 1)
    carte.paint_tile(0, 2, 1, 2)
    chemin = tmp_path / "maps" / "carte.tmj"
    carte.save(chemin)
    return carte, chemin


def _scene_avec_carte(asset):
    doc = SceneDocument.blank(width=200, height=200)
    doc.bg_color = "#000000"
    carte = EntityData.create("Carte", 40, 40)
    carte.add_component("TilemapRenderer").props["asset"] = asset
    doc.entities.append(carte)
    return doc, carte


def _couleur_monde(c, x, y):
    p = c.world_to_screen(x, y)
    return c.grab().toImage().pixelColor(int(p.x()), int(p.y())).getRgb()


def test_la_vue_dessine_la_carte(app, tmp_path):
    _carte(tmp_path)
    doc, carte = _scene_avec_carte("maps/carte.tmj")
    c = _canevas(400, 400, doc)
    c.set_asset_root(tmp_path)
    # coin haut-gauche de la carte sur la position de l'entité
    assert _couleur_monde(c, 41, 41) == ROUGE
    assert _couleur_monde(c, 40 + 20, 40 + 12) == BLEU       # tuile (2, 1)
    assert _couleur_monde(c, 39, 39)[:3] == (0, 0, 0)         # hors de la carte
    r = c._entity_world_rect(carte)                            # sélection = la carte
    assert (r.x(), r.y(), r.width(), r.height()) == (40, 40, 24, 16)
    carte.get_component("TilemapRenderer").props["visible"] = False
    assert _couleur_monde(c, 41, 41)[:3] != ROUGE[:3]


def test_la_carte_sert_de_fond(app, tmp_path):
    """Dessinée avant les autres entités, même placée après elles."""
    _carte(tmp_path)
    _png(tmp_path / "assets" / "blanc.png", rgba=(255, 255, 255, 255))
    doc, carte = _scene_avec_carte("maps/carte.tmj")
    heros = EntityData.create("Héros", 50, 50)
    heros.add_component("Sprite").props["asset"] = "assets/blanc.png"
    doc.entities.insert(0, heros)
    c = _canevas(400, 400, doc)
    c.set_asset_root(tmp_path)
    assert _couleur_monde(c, 50, 50) == (255, 255, 255, 255)


def test_la_carte_suit_tilemaped(app, tmp_path):
    """Carte ou jeu de tuiles modifiés sur le disque : la vue suit."""
    import os
    from PySide6.QtGui import QColor, QImage
    from orvyx.core.tilemap import TilemapDocument
    _, chemin = _carte(tmp_path)
    doc, _ = _scene_avec_carte("maps/carte.tmj")
    c = _canevas(400, 400, doc)
    c.set_asset_root(tmp_path)
    assert _couleur_monde(c, 41, 41) == ROUGE
    relue = TilemapDocument.load(chemin)
    relue.paint_tile(0, 0, 0, 2)
    relue.save(chemin)
    st = chemin.stat()
    os.utime(chemin, (st.st_atime, st.st_mtime + 5))
    assert _couleur_monde(c, 41, 41) == BLEU
    jeu = QImage(16, 8, QImage.Format.Format_ARGB32)
    jeu.fill(QColor(40, 230, 40))
    png = tmp_path / "assets" / "jeu.png"
    jeu.save(str(png))
    st = png.stat()
    os.utime(png, (st.st_atime, st.st_mtime + 5))
    assert _couleur_monde(c, 41, 41) == (40, 230, 40, 255)


def test_carte_absente_ou_abimee(app, tmp_path):
    """Pas de carte lisible : l'entité reste visible (rond générique)."""
    (tmp_path / "abimee.tmj").write_text("{pas du json", encoding="utf-8")
    for asset in ("", "absente.tmj", "abimee.tmj"):
        doc, carte = _scene_avec_carte(asset)
        c = _canevas(400, 400, doc)
        c.set_asset_root(tmp_path)
        assert c._tilemap_image(carte) is None
        assert _couleur_monde(c, 40, 40)[:3] != (0, 0, 0)


def test_champ_a_choix_des_particules(tab):
    """Le composant Particules : l'effet se choisit dans une liste traduite."""
    from PySide6.QtWidgets import QComboBox

    joueur = _entite(tab, "Player")
    tab.on_entity_selected(joueur.uid)
    actions = {a.data(): a for a in tab._inspector.add_component_menu().actions()}
    actions["ParticleEmitter"].trigger()
    section = tab._inspector._sections[-1]
    combo = section._field_widgets["effect"]
    assert isinstance(combo, QComboBox) and combo.currentData() == "smoke"
    assert combo.count() == 7 and combo.itemText(0)                 # libellés remplis
    combo.setCurrentIndex(combo.findData("snow"))
    assert _entite(tab, "Player").get_component("ParticleEmitter").props["effect"] == "snow"
    section.sync_from_entity(_entite(tab, "Player"))
    assert combo.currentData() == "snow"


def test_la_zone_morte_de_la_camera_est_dessinee(tab):
    """Sprint 10, ticket 10.12 : la zone morte, en pointillés dans le cadre de la caméra."""
    tab.show()
    QApplication.processEvents()
    c = tab._canvas
    camera = _entite(tab, "Camera")
    sans = c.grab().toImage()
    camera.get_component("Camera").props.update(dead_zone_width=120, dead_zone_height=80)
    c.update()
    avec = c.grab().toImage()
    centre = c.world_to_screen(camera.x, camera.y)
    gauche = round(centre.x() - 60 * c._zoom)                    # bord gauche de la zone
    differences = sum(sans.pixel(gauche, y) != avec.pixel(gauche, y)
                      for y in range(round(centre.y() - 30 * c._zoom), round(centre.y() + 30 * c._zoom)))
    assert differences > 5


def test_vue_groupee_par_sorte(tab):
    from orvyx.core.scene import EntityData
    from orvyx.editor.ui.tabs.scene_editor.hierarchy_panel import (
        GROUP_ROLE, base_name, group_entities,
    )

    assert base_name("Arbre 12") == "Arbre" and base_name("Forum") == "Forum"
    entites = []
    for i in range(5):
        arbre = EntityData.create(f"Arbre {i + 1}")
        arbre.add_component("Deposit")
        entites.append(arbre)
    for camp in (1, 2):
        maison = EntityData.create(f"Maison {camp}")
        maison.add_component("Building").props["camp"] = camp
        entites.append(maison)
    camera = EntityData.create("Caméra")
    camera.add_component("Camera")
    entites.append(camera)
    groupes = group_entities(entites)
    assert [g.key for g in groupes] == ["world", "buildings", "resources"]
    assert [g.key for g in groupes[1].groups] == ["buildings/camp1", "buildings/camp2"]
    assert groupes[2].groups[0].label == "Arbre ×5" and not groupes[2].groups[0].expanded
    # Dans le panneau : un groupe par sorte, l'œil d'un groupe cache tout le groupe.
    panneau = tab._hierarchy
    assert panneau.is_grouped()
    tab._doc.entities.extend(entites)
    panneau.refresh()
    tree = panneau._tree
    cles = [tree.topLevelItem(i).data(0, GROUP_ROLE) for i in range(tree.topLevelItemCount())]
    assert cles[:3] == ["world", "buildings", "resources"]
    ressources = tree.topLevelItem(cles.index("resources"))
    panneau._on_item_clicked(ressources, 1)
    assert not any(e.visible for e in entites[:5])
    tab._on_undo()
    assert all(e.visible for e in tab._doc.entities if e.name.startswith("Arbre"))
    panneau.set_selection([entites[2].uid])                     # dans un groupe fermé : ouvert
    assert panneau.item_for(entites[2].uid).parent().isExpanded()
    panneau.set_grouped(False)
    assert tree.topLevelItemCount() == len(tab._doc.entities)
