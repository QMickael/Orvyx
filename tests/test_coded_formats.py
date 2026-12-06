"""CodEd : JSON, YAML et Markdown (Sprint 11, ticket 11.1) : coloration,
indentation automatique, erreur de JSON soulignée à la bonne ligne."""

from pathlib import Path

import pytest

from orvyx.editor.ui.tabs.code_editor import editing
from orvyx.editor.ui.tabs.code_editor.editing import NewLine, smart_newline

RACINE = Path(__file__).resolve().parents[1]
DEMO = Path.home() / "Bureau" / "demo_rpg"


# ── Règles, sans Qt ─────────────────────────────────────────────────────────

def test_entree_garde_l_indentation():
    assert smart_newline(None, "    texte", "", "    ") == NewLine("\n    ")
    assert smart_newline("JSON", '  "a": 1,', "", "  ") == NewLine("\n  ")


def test_entree_ouvre_un_bloc():
    assert smart_newline("JSON", '  "a": {', "", "  ") == NewLine("\n    ")
    assert smart_newline("JSON", "[", "", "  ") == NewLine("\n  ")
    assert smart_newline("YAML", "site:", "", "  ") == NewLine("\n  ")
    assert smart_newline("YAML", "texte: |", "", "  ") == NewLine("\n  ")
    assert smart_newline("YAML", "nom: Orvyx", "", "  ") == NewLine("\n")
    assert smart_newline("YAML", "# note:", "", "  ") == NewLine("\n")
    assert smart_newline("Python", "def f():", "", "    ") == NewLine("\n    ")


def test_entree_entre_deux_accolades():
    plan = smart_newline("JSON", '  "a": {', "}", "  ")
    assert plan.text == "\n    \n  " and plan.back == 3                # fermante sur sa ligne


def test_listes_markdown():
    assert smart_newline("Markdown", "- un", "", "  ") == NewLine("\n- ")
    assert smart_newline("Markdown", "  * deux", "", "  ") == NewLine("\n  * ")
    assert smart_newline("Markdown", "3. trois", "", "  ") == NewLine("\n4. ")
    assert smart_newline("Markdown", "- ", "", "  ").clear_line           # élément vide : fin
    assert smart_newline("Markdown", "Texte", "", "  ") == NewLine("\n")


def test_fermante_desindente():
    assert editing.closer_dedent("JSON", "    ", "}", "  ") == 2
    assert editing.closer_dedent("JSON", '  "a"', "}", "  ") == 0
    assert editing.closer_dedent("YAML", "    ", "]", "  ") == 0


def test_cran_du_fichier():
    assert editing.detect_indent('{\n    "a": 1\n}', "JSON", 4) == "    "
    assert editing.detect_indent("{}", "JSON", 4) == "  "                # 2 par défaut
    assert editing.detect_indent("a:\n  b: 1\n", "YAML", 4) == "  "
    assert editing.detect_indent("x = 1", "Python", 4) == "    "


def test_virgule_manquante_a_la_bonne_ligne():
    texte = '{\n  "nom": "Potion"\n  "prix": 10\n}\n'
    ligne, colonne, longueur, message = editing.json_problem(texte)
    assert ligne == 1 and colonne == len('  "nom": "Potion"') - 1 and longueur == 1
    assert "','" in message
    assert editing.json_problem('{"a": 1}') is None and editing.json_problem("  ") is None
    assert editing.json_problem('{"a": }')[0] == 0


# ── Coloration ──────────────────────────────────────────────────────────────

@pytest.fixture
def app(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    return OrvyxApp([])


def _couleur(editeur, ligne, colonne):
    """Couleur du texte en (ligne, colonne), ou ``None`` s'il n'est pas coloré."""
    bloc = editeur.document().findBlockByNumber(ligne)
    for plage in bloc.layout().formats():
        if plage.start <= colonne < plage.start + plage.length:
            if plage.format.hasProperty(plage.format.Property.ForegroundBrush):
                return plage.format.foreground().color().name()
    return None


def _editeur(app, texte, langage):
    from orvyx.editor.ui.tabs.code_editor.widgets.code_editor import CodeEditor
    ed = CodeEditor(app)
    ed.setPlainText(texte)
    ed.set_language(langage)
    if ed._highlighter is not None:
        ed._highlighter.rehighlight()                     # Qt colore après coup ; ici tout de suite
    return ed


def _role(app, role):
    return app.theme.get_color(role).name()


def test_coloration_json(app):
    ed = _editeur(app, '{"nom": "Potion", "prix": 10, "pile": true, "x": null}', "JSON")
    texte = ed.toPlainText()
    assert _couleur(ed, 0, texte.index('"nom"')) == _role(app, "syntax.method")
    assert _couleur(ed, 0, texte.index('"Potion"')) == _role(app, "syntax.string")
    assert _couleur(ed, 0, texte.index("10")) == _role(app, "syntax.number")
    assert _couleur(ed, 0, texte.index("true")) == _role(app, "syntax.keyword")


def test_coloration_yaml(app):
    ed = _editeur(app, "site_name: Orvyx  # titre\nnav:\n  - Accueil: index.md\n"
                       "strict: true\nport: 8000\nbase: &base\n", "YAML")
    assert _couleur(ed, 0, 0) == _role(app, "syntax.method")
    assert _couleur(ed, 0, ed.toPlainText().index("#")) == _role(app, "syntax.comment")
    assert _couleur(ed, 2, 2) == _role(app, "syntax.keyword")                 # tiret
    assert _couleur(ed, 2, 4) == _role(app, "syntax.method")                  # clé dans la liste
    assert _couleur(ed, 3, len("strict: ")) == _role(app, "syntax.keyword")
    assert _couleur(ed, 4, len("port: ")) == _role(app, "syntax.number")
    assert _couleur(ed, 5, len("base: ")) == _role(app, "syntax.decorator")
    ed2 = _editeur(app, 'titre: "a # b"\n', "YAML")
    assert _couleur(ed2, 0, ed2.toPlainText().index("#")) == _role(app, "syntax.string")


def test_coloration_markdown(app):
    ed = _editeur(app, "# Titre\n- un `code`\n[lien](page.md)\n```python\nx = 1\n```\nfin\n",
                  "Markdown")
    assert _couleur(ed, 0, 2) == _role(app, "syntax.class")
    assert _couleur(ed, 1, 0) == _role(app, "syntax.keyword")
    assert _couleur(ed, 1, 5) == _role(app, "syntax.string")
    assert _couleur(ed, 2, 1) == _role(app, "syntax.function")
    assert _couleur(ed, 2, 8) == _role(app, "syntax.builtin")
    assert _couleur(ed, 4, 0) == _role(app, "syntax.string")                  # dans le bloc de code
    assert _couleur(ed, 6, 0) is None                                         # après le bloc


# ── Dans l'éditeur ──────────────────────────────────────────────────────────

def _taper(ed, *touches):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest
    for t in touches:
        if t == "\n":
            QTest.keyClick(ed, Qt.Key.Key_Return)
        else:
            QTest.keyClicks(ed, t)


def test_entree_apres_une_accolade(app):
    ed = _editeur(app, "", "JSON")
    _taper(ed, "{", "\n", '"a": 1')
    assert ed.toPlainText() == '{\n  "a": 1\n}'                              # fermante sur sa ligne
    ed = _editeur(app, '{\n  "a": [\n', "JSON")
    ed.moveCursor(ed.textCursor().MoveOperation.End)
    _taper(ed, "    1", "\n", "]")
    assert ed.toPlainText().endswith("    1\n  ]")                            # ] : un cran de moins


def test_liste_markdown_dans_l_editeur(app):
    ed = _editeur(app, "", "Markdown")
    _taper(ed, "1. un", "\n", "deux", "\n", "\n", "fin")
    assert ed.toPlainText() == "1. un\n2. deux\nfin"


def test_erreur_json_soulignee(app):
    ed = _editeur(app, '{\n  "nom": "Potion"\n  "prix": 10\n}\n', "JSON")
    messages = []
    ed.problem_changed.connect(messages.append)
    assert len(ed._lint_selections) == 1
    assert ed._lint_selections[0].cursor.blockNumber() == 1                   # la ligne sans virgule
    assert ed.problem.startswith("2:")
    c = ed.textCursor()
    c.setPosition(ed.document().findBlockByNumber(1).position() + len('  "nom": "Potion"'))
    c.insertText(",")
    ed.check_problems()
    assert ed._lint_selections == [] and messages == [""]


def test_demo_et_doc_coloriees_dans_coded(app, tmp_path):
    """Critère : un objet de la démo, mkdocs.yml et une page de la doc sont
    coloriés ; une virgule manquante est signalée dans la barre d'état."""
    from orvyx.editor.ui.tabs.code_editor.code_editor_tab import CodeEditorTab
    from orvyx.editor.ui.tabs.code_editor.syntax.formats import (
        JsonHighlighter, MarkdownHighlighter, YamlHighlighter,
    )
    objet = DEMO / "items" / "potion.json"
    if not objet.is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    tab = CodeEditorTab(app)
    for fichier, langage, classe in ((objet, "JSON", JsonHighlighter),
                                     (RACINE / "mkdocs.yml", "YAML", YamlHighlighter),
                                     (RACINE / "docs" / "guide" / "moteur.md", "Markdown",
                                      MarkdownHighlighter)):
        tab.docs.open(str(fichier))
        courant = tab.docs.current()
        assert courant.language == langage and type(courant.editor._highlighter) is classe
        assert tab.status_bar.field("language").text() == langage
    casse = tmp_path / "casse.json"
    casse.write_text('{\n  "a": 1\n  "b": 2\n}\n')
    tab.docs.open(str(casse))
    assert tab.status_bar.field("problem").text().startswith("Error 2:")
    tab.docs.activate(0)
    assert tab.status_bar.field("problem").text() == ""
    tab.deleteLater()
