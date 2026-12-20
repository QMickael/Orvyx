# Design System

The components in `orvyx/editor/ui/common/` give the editors the same look
and the same behavior. A demonstration:
`python -m orvyx.editor.ui.common.demo`.

## Colors: roles, never values {#couleurs-des-roles-jamais-des-valeurs}

```python
from orvyx.editor.ui.common.theme_manager import ThemeManager
t = ThemeManager.instance()
t.get_color("accent")          # QColor to paint with
t.get_css("window.bg")         # CSS color for setStyleSheet
t.get_icon("file.save")        # icon (qtawesome) colored by a role
t.get_font("code")             # CodEd's font
```

A **role** (`window.bg`, `surface`, `text`, `text.secondary`, `accent`,
`danger`, `syntax.keyword`, `scene.selection`…) is computed from each theme's
palette. No color is hard-coded in the editors: tests check this
(`test_aucune_couleur_en_dur`). Never test the theme's name: `t.is_dark` says
whether the background is dark.

## Components {#composants}

| Component | Role |
|---|---|
| `OrvyxToolBar` | toolbar; identified actions (`tb.action("file.save")`), exclusive groups (tools), icons and texts that follow theme and language |
| `OrvyxStatusBar` | status bar with named fields (`add_field`, `set_field`) |
| `OrvyxDockWidget` | dockable panel: header with title and buttons (`add_title_action`), stable identifier for the session |
| `OrvyxComboBox` | drop-down list: menu opened below the field, hover in the theme's colors |
| `ChoiceBox` | text field with a list of choices (the project's names, see `orvyx.core.catalog`); an unknown value is written in red (`offer(box, catalog, "scene")`) |
| `Metrics`, `Spacing` | common sizes and spacings: icons (`ICON_*`), buttons (`BUTTON_XS/SM/MD`), color swatches (`SWATCH`), rows (`ROW_HEIGHT`)…; no hard-coded size in the editors (`tests/test_coherence.py`) |
| `icons.ICONS` | semantic icon names (`"tool.pencil"`, `"file.folder"`…) |
| `OrvyxStyle` | the application style (Fusion) that draws every check box, including those in lists: rounded box, real check mark, a dash if "partial", accent border on hover and focus, dimmed colors when disabled; colors taken from the theme (`ThemeManager.check_box_colors`). No style sheet may touch `QCheckBox::indicator` (`tests/test_cases_a_cocher.py`) |

![Check boxes (checked, empty, partial, disabled) in a dark theme and a light theme](images/cases-a-cocher.png)

Texts passed to these components are **source texts** (English) written
`QT_TRANSLATE_NOOP("Context", "Text")`: the component translates them, and
translates them again by itself when the language changes.

## An editor's menus {#menus-dun-editeur}

Menus reuse the toolbar's actions (`tb.action("file.save")`). An action that
only exists in menus goes through `BaseEditorTab.add_menu_action`: source
text translated in the editor's context (`tr_context`), shortcut limited to
the tab. Menus are rebuilt on every language change: `reset_menu_actions()`
first removes the old actions, otherwise every shortcut would exist twice
(ambiguous, hence inactive).

```python
def _build_menu(self):
    self.reset_menu_actions()
    fm = self.menu_bar.addMenu(translate("TileMapEd", "File"))
    for action_id in ("file.new", "file.open", "file.save"):
        fm.addAction(self._toolbar.action(action_id))
    fm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("TileMapEd", "Save as…"),
                                      self._on_save_as, "Ctrl+Shift+S"))
```

The editors have the same common actions in their bar: new, open, save,
undo, redo; and, for canvas editors, actual size (++ctrl+1++) and fit to view
(++ctrl+0++), zoom ± staying in the **View** menu. `tests/test_coherence.py`
checks this, as well as the absence of hard-coded colors and of the old theme
API in all the editors' files.

## A panel that follows the theme {#un-panneau-qui-suit-le-theme}

```python
class MyPanel(OrvyxDockWidget):
    def __init__(self, parent=None):
        self._content = None
        super().__init__("my.panel", QT_TRANSLATE_NOOP("SceneEd", "My panel"), parent,
                         tr_context="SceneEd")
        self._content = QWidget()
        self.setWidget(self._content)
        self._apply_theme()

    def _apply_theme(self):
        super()._apply_theme()
        if self._content is None:          # called by the parent constructor
            return
        self._content.setStyleSheet(f"background: {self.theme.get_css('window.bg')};")
```
