# Design System

Les composants de `orvyx/editor/ui/common/` donnent aux éditeurs la même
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
| `OrvyxComboBox` | liste déroulante : menu ouvert sous le champ, survol aux couleurs du thème |
| `ChoiceBox` | champ texte avec liste de choix (noms du projet, voir `orvyx.core.catalog`) ; une valeur inconnue s'écrit en rouge (`offer(box, catalog, "scene")`) |
| `Metrics`, `Spacing` | tailles et espacements communs : icônes (`ICON_*`), boutons (`BUTTON_XS/SM/MD`), cases de couleur (`SWATCH`), lignes (`ROW_HEIGHT`)… ; aucune taille en dur dans les éditeurs (`tests/test_coherence.py`) |
| `icons.ICONS` | noms d'icônes sémantiques (`"tool.pencil"`, `"file.folder"`…) |
| `OrvyxStyle` | style de l'application (Fusion) qui dessine toutes les cases à cocher, celles des listes comprises : case arrondie, vraie coche, trait si « partielle », bord d'accent au survol et au focus, couleurs éteintes si désactivée ; couleurs tirées du thème (`ThemeManager.check_box_colors`). Aucune feuille de style ne doit toucher `QCheckBox::indicator` (`tests/test_cases_a_cocher.py`) |

![Cases à cocher (cochée, vide, partielle, désactivée) dans un thème sombre et un thème clair](images/cases-a-cocher.png)

Les textes passés à ces composants sont des **textes sources** (anglais) écrits
`QT_TRANSLATE_NOOP("Contexte", "Texte")` : le composant les traduit et les
retraduit seul au changement de langue.

## Menus d'un éditeur

Les menus reprennent les actions de la barre d'outils (`tb.action("file.save")`).
Une action propre aux menus passe par `BaseEditorTab.add_menu_action` : texte
source traduit dans le contexte de l'éditeur (`tr_context`), raccourci limité à
l'onglet. Les menus sont reconstruits à chaque changement de langue :
`reset_menu_actions()` retire d'abord les anciennes actions, sans quoi chaque
raccourci existerait en double (ambigu, donc inopérant).

```python
def _build_menu(self):
    self.reset_menu_actions()
    fm = self.menu_bar.addMenu(translate("TileMapEd", "File"))
    for action_id in ("file.new", "file.open", "file.save"):
        fm.addAction(self._toolbar.action(action_id))
    fm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("TileMapEd", "Save as…"),
                                      self._on_save_as, "Ctrl+Shift+S"))
```

Les éditeurs ont les mêmes actions communes dans leur barre : nouveau,
ouvrir, enregistrer, annuler, rétablir ; et, pour les éditeurs à canevas,
taille réelle (++ctrl+1++) et ajuster à la vue (++ctrl+0++), le zoom ± restant
au menu **Vue**. `tests/test_coherence.py` le vérifie, comme l'absence de
couleur en dur et d'ancienne API de thème dans tous les fichiers des éditeurs.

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
