# Design System

Die Komponenten in `orvyx/editor/ui/common/` geben den Editoren dasselbe
Aussehen und dasselbe Verhalten. Eine Vorführung:
`python -m orvyx.editor.ui.common.demo`.

## Farben: Rollen, niemals Werte {#couleurs-des-roles-jamais-des-valeurs}

```python
from orvyx.editor.ui.common.theme_manager import ThemeManager
t = ThemeManager.instance()
t.get_color("accent")          # QColor zum Malen
t.get_css("window.bg")         # CSS-Farbe für setStyleSheet
t.get_icon("file.save")        # Symbol (qtawesome), nach einer Rolle eingefärbt
t.get_font("code")             # Schrift von CodEd
```

Eine **Rolle** (`window.bg`, `surface`, `text`, `text.secondary`, `accent`,
`danger`, `syntax.keyword`, `scene.selection`…) wird aus der Palette jedes
Designs berechnet. In den Editoren ist keine Farbe fest einprogrammiert:
Tests prüfen das (`test_aucune_couleur_en_dur`). Man prüft nie den Namen des
Designs: `t.is_dark` sagt, ob der Hintergrund dunkel ist.

## Komponenten {#composants}

| Komponente | Rolle |
|---|---|
| `OrvyxToolBar` | Werkzeugleiste; benannte Aktionen (`tb.action("file.save")`), exklusive Gruppen (Werkzeuge), Symbole und Texte, die Design und Sprache folgen |
| `OrvyxStatusBar` | Statusleiste mit benannten Feldern (`add_field`, `set_field`) |
| `OrvyxDockWidget` | andockbarer Bereich: Kopfzeile mit Titel und Schaltflächen (`add_title_action`), stabile Kennung für die Sitzung |
| `OrvyxComboBox` | Auswahlliste: Menü öffnet sich unter dem Feld, Hover in den Farben des Designs |
| `ChoiceBox` | Textfeld mit Auswahlliste (Namen des Projekts, siehe `orvyx.core.catalog`); ein unbekannter Wert wird rot geschrieben (`offer(box, catalog, "scene")`) |
| `Metrics`, `Spacing` | gemeinsame Größen und Abstände: Symbole (`ICON_*`), Schaltflächen (`BUTTON_XS/SM/MD`), Farbfelder (`SWATCH`), Zeilen (`ROW_HEIGHT`)…; keine fest einprogrammierte Größe in den Editoren (`tests/test_coherence.py`) |
| `icons.ICONS` | semantische Symbolnamen (`"tool.pencil"`, `"file.folder"`…) |
| `OrvyxStyle` | Anwendungsstil (Fusion), der alle Kontrollkästchen zeichnet, auch die in Listen: abgerundetes Kästchen, echter Haken, Strich bei „teilweise“, Akzentrand bei Hover und Fokus, gedämpfte Farben wenn deaktiviert; Farben aus dem Design (`ThemeManager.check_box_colors`). Kein Stylesheet darf `QCheckBox::indicator` anfassen (`tests/test_cases_a_cocher.py`) |

![Kontrollkästchen (angehakt, leer, teilweise, deaktiviert) in einem dunklen und einem hellen Design](images/cases-a-cocher.png)

Die an diese Komponenten übergebenen Texte sind **Quelltexte** (Englisch),
geschrieben als `QT_TRANSLATE_NOOP("Kontext", "Text")`: Die Komponente
übersetzt sie und übersetzt sie beim Sprachwechsel selbst neu.

## Die Menüs eines Editors {#menus-dun-editeur}

Die Menüs übernehmen die Aktionen der Werkzeugleiste
(`tb.action("file.save")`). Eine reine Menüaktion läuft über
`BaseEditorTab.add_menu_action`: Quelltext im Kontext des Editors übersetzt
(`tr_context`), Tastenkürzel auf den Tab beschränkt. Die Menüs werden bei
jedem Sprachwechsel neu aufgebaut: `reset_menu_actions()` entfernt zuerst die
alten Aktionen, sonst gäbe es jedes Tastenkürzel doppelt (mehrdeutig, also
wirkungslos).

```python
def _build_menu(self):
    self.reset_menu_actions()
    fm = self.menu_bar.addMenu(translate("TileMapEd", "File"))
    for action_id in ("file.new", "file.open", "file.save"):
        fm.addAction(self._toolbar.action(action_id))
    fm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("TileMapEd", "Save as…"),
                                      self._on_save_as, "Ctrl+Shift+S"))
```

Die Editoren haben dieselben gemeinsamen Aktionen in ihrer Leiste: neu,
öffnen, speichern, rückgängig, wiederholen; und für Editoren mit
Zeichenfläche Originalgröße (++ctrl+1++) und In Ansicht einpassen
(++ctrl+0++), während Zoom ± im Menü **Ansicht** bleibt.
`tests/test_coherence.py` prüft das, ebenso das Fehlen fest einprogrammierter
Farben und der alten Design-API in allen Dateien der Editoren.

## Ein Bereich, der dem Design folgt {#un-panneau-qui-suit-le-theme}

```python
class MeinBereich(OrvyxDockWidget):
    def __init__(self, parent=None):
        self._content = None
        super().__init__("mein.bereich", QT_TRANSLATE_NOOP("SceneEd", "My panel"), parent,
                         tr_context="SceneEd")
        self._content = QWidget()
        self.setWidget(self._content)
        self._apply_theme()

    def _apply_theme(self):
        super()._apply_theme()
        if self._content is None:          # vom Eltern-Konstruktor aufgerufen
            return
        self._content.setStyleSheet(f"background: {self.theme.get_css('window.bg')};")
```
