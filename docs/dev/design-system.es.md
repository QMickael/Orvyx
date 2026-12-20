# Design System

Los componentes de `orvyx/editor/ui/common/` dan a los editores el mismo
aspecto y el mismo comportamiento. Una demostración:
`python -m orvyx.editor.ui.common.demo`.

## Colores: roles, nunca valores {#couleurs-des-roles-jamais-des-valeurs}

```python
from orvyx.editor.ui.common.theme_manager import ThemeManager
t = ThemeManager.instance()
t.get_color("accent")          # QColor para pintar
t.get_css("window.bg")         # color CSS para setStyleSheet
t.get_icon("file.save")        # icono (qtawesome) coloreado según un rol
t.get_font("code")             # fuente de CodEd
```

Un **rol** (`window.bg`, `surface`, `text`, `text.secondary`, `accent`,
`danger`, `syntax.keyword`, `scene.selection`…) se calcula a partir de la
paleta de cada tema. Ningún color está escrito a mano en los editores: unas
pruebas lo comprueban (`test_aucune_couleur_en_dur`). Nunca se comprueba el
nombre del tema: `t.is_dark` dice si el fondo es oscuro.

## Componentes {#composants}

| Componente | Rol |
|---|---|
| `OrvyxToolBar` | barra de herramientas; acciones identificadas (`tb.action("file.save")`), grupos exclusivos (herramientas), iconos y textos que siguen el tema y el idioma |
| `OrvyxStatusBar` | barra de estado con campos con nombre (`add_field`, `set_field`) |
| `OrvyxDockWidget` | panel acoplable: cabecera con título y botones (`add_title_action`), identificador estable para la sesión |
| `OrvyxComboBox` | lista desplegable: menú abierto bajo el campo, resaltado con los colores del tema |
| `ChoiceBox` | campo de texto con lista de opciones (nombres del proyecto, ver `orvyx.core.catalog`); un valor desconocido se escribe en rojo (`offer(box, catalog, "scene")`) |
| `Metrics`, `Spacing` | tamaños y espaciados comunes: iconos (`ICON_*`), botones (`BUTTON_XS/SM/MD`), muestras de color (`SWATCH`), filas (`ROW_HEIGHT`)…; ningún tamaño escrito a mano en los editores (`tests/test_coherence.py`) |
| `icons.ICONS` | nombres de iconos semánticos (`"tool.pencil"`, `"file.folder"`…) |
| `OrvyxStyle` | estilo de la aplicación (Fusion) que dibuja todas las casillas de verificación, incluidas las de las listas: casilla redondeada, marca de verdad, guion si es «parcial», borde de acento al pasar el ratón y con el foco, colores apagados si está desactivada; colores tomados del tema (`ThemeManager.check_box_colors`). Ninguna hoja de estilo debe tocar `QCheckBox::indicator` (`tests/test_cases_a_cocher.py`) |

![Casillas de verificación (marcada, vacía, parcial, desactivada) en un tema oscuro y uno claro](images/cases-a-cocher.png)

Los textos que se pasan a estos componentes son **textos fuente** (inglés)
escritos `QT_TRANSLATE_NOOP("Contexto", "Texto")`: el componente los traduce
y los vuelve a traducir solo al cambiar de idioma.

## Los menús de un editor {#menus-dun-editeur}

Los menús reutilizan las acciones de la barra de herramientas
(`tb.action("file.save")`). Una acción propia de los menús pasa por
`BaseEditorTab.add_menu_action`: texto fuente traducido en el contexto del
editor (`tr_context`), atajo limitado a la pestaña. Los menús se reconstruyen
con cada cambio de idioma: `reset_menu_actions()` retira antes las acciones
antiguas; si no, cada atajo existiría por duplicado (ambiguo y, por tanto,
inoperante).

```python
def _build_menu(self):
    self.reset_menu_actions()
    fm = self.menu_bar.addMenu(translate("TileMapEd", "File"))
    for action_id in ("file.new", "file.open", "file.save"):
        fm.addAction(self._toolbar.action(action_id))
    fm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("TileMapEd", "Save as…"),
                                      self._on_save_as, "Ctrl+Shift+S"))
```

Los editores tienen las mismas acciones comunes en su barra: nuevo, abrir,
guardar, deshacer, rehacer; y, en los editores con lienzo, tamaño real
(++ctrl+1++) y ajustar a la vista (++ctrl+0++), mientras que el zoom ± se
queda en el menú **Vista**. `tests/test_coherence.py` lo comprueba, igual que
la ausencia de colores escritos a mano y de la antigua API de temas en todos
los archivos de los editores.

## Un panel que sigue el tema {#un-panneau-qui-suit-le-theme}

```python
class MiPanel(OrvyxDockWidget):
    def __init__(self, parent=None):
        self._content = None
        super().__init__("mi.panel", QT_TRANSLATE_NOOP("SceneEd", "My panel"), parent,
                         tr_context="SceneEd")
        self._content = QWidget()
        self.setWidget(self._content)
        self._apply_theme()

    def _apply_theme(self):
        super()._apply_theme()
        if self._content is None:          # llamado por el constructor padre
            return
        self._content.setStyleSheet(f"background: {self.theme.get_css('window.bg')};")
```
