# Design System

Les composants de `orvyx/editor/ui/common/` donnent aux quatre éditeurs la même
apparence et le même comportement. Une démonstration :
`python -m orvyx.editor.ui.common.demo`.

## Couleurs : des rôles, jamais des valeurs

```python
from orvyx.editor.ui.common.theme_manager import ThemeManager
t = ThemeManager.instance()
t.get_color("accent")          # QColor pour peindre
t.get_css("window.bg")         # couleur CSS pour setStyleSheet
t.get_icon("file.save")        # icône (qtawesome) colorée par un rôle
t.get_font("code")             # police de CodEd
```

Un **rôle** (`window.bg`, `surface`, `text`, `text.secondary`, `accent`,
`danger`, `syntax.keyword`, `scene.selection`…) est calculé depuis la palette de
chaque thème. Aucune couleur n'est écrite en dur dans les éditeurs : des tests
le vérifient (`test_aucune_couleur_en_dur`). On ne teste jamais le nom du
thème : `t.is_dark` dit si le fond est sombre.

## Composants

| Composant | Rôle |
|---|---|
| `OrvyxToolBar` | barre d'outils ; actions identifiées (`tb.action("file.save")`), groupes exclusifs (outils), icônes et textes qui suivent thème et langue |
| `OrvyxStatusBar` | barre d'état à champs nommés (`add_field`, `set_field`) |
| `OrvyxDockWidget` | panneau ancrable : en-tête avec titre et boutons (`add_title_action`), identifiant stable pour la session |
| `Metrics`, `Spacing` | tailles et espacements communs |
| `icons.ICONS` | noms d'icônes sémantiques (`"tool.pencil"`, `"file.folder"`…) |

Les textes passés à ces composants sont des **textes sources** (anglais) écrits
`QT_TRANSLATE_NOOP("Contexte", "Texte")` : le composant les traduit et les
retraduit seul au changement de langue.

## Un panneau qui suit le thème

```python
class MonPanneau(OrvyxDockWidget):
    def __init__(self, parent=None):
        self._content = None
        super().__init__("mon.panneau", QT_TRANSLATE_NOOP("SceneEd", "My panel"), parent,
                         tr_context="SceneEd")
        self._content = QWidget()
        self.setWidget(self._content)
        self._apply_theme()

    def _apply_theme(self):
        super()._apply_theme()
        if self._content is None:          # appelé par le constructeur parent
            return
        self._content.setStyleSheet(f"background: {self.theme.get_css('window.bg')};")
```
