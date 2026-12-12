"""Traductions de l'éditeur (système Qt : .ts → .qm)."""
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication, QDialogButtonBox  # noqa: E402

from orvyx.editor.i18n import translate  # noqa: E402
from orvyx.editor.i18n.language import LANGUAGES, TRANSLATIONS_DIR, LanguageManager  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
LANGUES_TRADUITES = [lang for lang in LANGUAGES if lang != "en"]


def _outil(nom):
    chemin = Path(sys.executable).parent / nom
    return str(chemin) if chemin.exists() else shutil.which(nom)


def _messages(ts: Path) -> dict:
    root = ET.parse(ts).getroot()
    return {(c.findtext("name"), m.findtext("source"), m.findtext("comment")): m.find("translation")
            for c in root.iter("context") for m in c.iter("message")}


@pytest.mark.parametrize("lang", LANGUES_TRADUITES)
def test_toutes_les_traductions_sont_finies(lang):
    messages = _messages(TRANSLATIONS_DIR / f"orvyx_{lang}.ts")
    a_faire = [k for k, t in messages.items() if not (t.text or "").strip() or t.get("type") in ("unfinished", "vanished", "obsolete")]
    assert a_faire == []


@pytest.mark.parametrize("lang", LANGUES_TRADUITES)
def test_le_ts_couvre_tous_les_textes_du_code(lang, tmp_path):
    """Un texte ajouté dans le code sans relancer lupdate fait échouer ce test."""
    lupdate = _outil("pyside6-lupdate")
    if lupdate is None:
        pytest.skip("pyside6-lupdate introuvable")
    sources = sorted(str(p) for p in (RACINE / "orvyx").rglob("*.py") if "__pycache__" not in p.parts)
    extrait = tmp_path / "extrait.ts"
    subprocess.run([lupdate, *sources, "-no-obsolete", "-ts", str(extrait)], check=True, capture_output=True)
    manquants = set(_messages(extrait)) - set(_messages(TRANSLATIONS_DIR / f"orvyx_{lang}.ts"))
    assert manquants == set(), "Relancer pyside6-lupdate (voir orvyx/editor/i18n/README.md)"


@pytest.mark.parametrize("lang", LANGUES_TRADUITES)
def test_le_qm_est_a_jour(lang, tmp_path):
    lrelease = _outil("pyside6-lrelease")
    if lrelease is None:
        pytest.skip("pyside6-lrelease introuvable")
    recompile = tmp_path / "x.qm"
    subprocess.run([lrelease, str(TRANSLATIONS_DIR / f"orvyx_{lang}.ts"), "-qm", str(recompile)],
                   check=True, capture_output=True)
    assert recompile.read_bytes() == (TRANSLATIONS_DIR / f"orvyx_{lang}.qm").read_bytes(), \
        "Relancer pyside6-lrelease (voir orvyx/editor/i18n/README.md)"


@pytest.fixture
def i18n():
    QApplication.instance() or QApplication([])
    gestionnaire = LanguageManager("en")
    yield gestionnaire
    gestionnaire.set_language("en")     # les traducteurs sont globaux à l'application


def test_bascule_de_langue(i18n):
    assert translate("MainWindow", "Game") == "Game"
    i18n.set_language("fr")
    assert i18n.language == "fr"
    assert translate("MainWindow", "Game") == "Jeu"
    assert translate("Components", "Audio Source") == "Source audio"   # marqué dans orvyx.core
    i18n.set_language("en")
    assert translate("MainWindow", "Game") == "Game"


def test_desambiguisation(i18n):
    i18n.set_language("fr")
    assert translate("TileMapEd", "Export") == "Export"                 # sans désambiguïsation
    assert translate("TileMapEd", "Export", "tilemapEd.menu.file.export") == "Exporter"


def test_textes_de_qt_traduits(i18n):
    """Les boutons standard de Qt suivent la langue (qtbase_fr.qm fourni par PySide6)."""
    i18n.set_language("fr")
    boutons = QDialogButtonBox(QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel)
    assert {b.text() for b in boutons.buttons()} == {"Enregistrer", "Annuler"}


def test_langue_inconnue_retombe_sur_anglais(i18n):
    i18n.set_language("xx")
    assert i18n.language == "en"
    assert translate("MainWindow", "Game") == "Game"


def test_une_seule_langue_active_a_la_fois():
    """Un second LanguageManager en anglais retire la traduction installée
    par le premier (les traducteurs Qt sont globaux à l'application)."""
    QApplication.instance() or QApplication([])
    premier = LanguageManager("fr")
    assert translate("MainWindow", "Game") == "Jeu"
    LanguageManager("en")
    try:
        assert translate("MainWindow", "Game") == "Game"
    finally:
        premier.set_language("en")
