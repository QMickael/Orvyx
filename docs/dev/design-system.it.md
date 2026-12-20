# Design System

I componenti di `orvyx/editor/ui/common/` danno agli editor lo stesso aspetto
e lo stesso comportamento. Una dimostrazione:
`python -m orvyx.editor.ui.common.demo`.

## Colori: ruoli, mai valori {#couleurs-des-roles-jamais-des-valeurs}

```python
from orvyx.editor.ui.common.theme_manager import ThemeManager
t = ThemeManager.instance()
t.get_color("accent")          # QColor per dipingere
t.get_css("window.bg")         # colore CSS per setStyleSheet
t.get_icon("file.save")        # icona (qtawesome) colorata secondo un ruolo
t.get_font("code")             # carattere di CodEd
```

Un **ruolo** (`window.bg`, `surface`, `text`, `text.secondary`, `accent`,
`danger`, `syntax.keyword`, `scene.selection`…) è calcolato dalla tavolozza di
ogni tema. Nessun colore è scritto a mano negli editor: alcuni test lo
verificano (`test_aucune_couleur_en_dur`). Non si verifica mai il nome del
tema: `t.is_dark` dice se lo sfondo è scuro.

## Componenti {#composants}

| Componente | Ruolo |
|---|---|
| `OrvyxToolBar` | barra degli strumenti; azioni identificate (`tb.action("file.save")`), gruppi esclusivi (strumenti), icone e testi che seguono tema e lingua |
| `OrvyxStatusBar` | barra di stato con campi nominati (`add_field`, `set_field`) |
| `OrvyxDockWidget` | pannello agganciabile: intestazione con titolo e pulsanti (`add_title_action`), identificatore stabile per la sessione |
| `OrvyxComboBox` | elenco a discesa: menu aperto sotto il campo, evidenziazione nei colori del tema |
| `ChoiceBox` | campo di testo con elenco di scelte (nomi del progetto, vedi `orvyx.core.catalog`); un valore sconosciuto è scritto in rosso (`offer(box, catalog, "scene")`) |
| `Metrics`, `Spacing` | dimensioni e spaziature comuni: icone (`ICON_*`), pulsanti (`BUTTON_XS/SM/MD`), campioni di colore (`SWATCH`), righe (`ROW_HEIGHT`)…; nessuna dimensione scritta a mano negli editor (`tests/test_coherence.py`) |
| `icons.ICONS` | nomi di icone semantici (`"tool.pencil"`, `"file.folder"`…) |
| `OrvyxStyle` | stile dell'applicazione (Fusion) che disegna tutte le caselle di controllo, comprese quelle degli elenchi: casella arrotondata, vero segno di spunta, trattino se «parziale», bordo d'accento al passaggio del mouse e con il focus, colori spenti se disattivata; colori presi dal tema (`ThemeManager.check_box_colors`). Nessun foglio di stile deve toccare `QCheckBox::indicator` (`tests/test_cases_a_cocher.py`) |

![Caselle di controllo (spuntata, vuota, parziale, disattivata) in un tema scuro e in uno chiaro](images/cases-a-cocher.png)

I testi passati a questi componenti sono **testi sorgente** (inglese) scritti
`QT_TRANSLATE_NOOP("Contesto", "Testo")`: il componente li traduce e li
ritraduce da solo al cambio di lingua.

## I menu di un editor {#menus-dun-editeur}

I menu riprendono le azioni della barra degli strumenti
(`tb.action("file.save")`). Un'azione propria dei menu passa per
`BaseEditorTab.add_menu_action`: testo sorgente tradotto nel contesto
dell'editor (`tr_context`), scorciatoia limitata alla scheda. I menu vengono
ricostruiti a ogni cambio di lingua: `reset_menu_actions()` toglie prima le
vecchie azioni, altrimenti ogni scorciatoia esisterebbe due volte (ambigua,
quindi inattiva).

```python
def _build_menu(self):
    self.reset_menu_actions()
    fm = self.menu_bar.addMenu(translate("TileMapEd", "File"))
    for action_id in ("file.new", "file.open", "file.save"):
        fm.addAction(self._toolbar.action(action_id))
    fm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("TileMapEd", "Save as…"),
                                      self._on_save_as, "Ctrl+Shift+S"))
```

Gli editor hanno le stesse azioni comuni nella loro barra: nuovo, apri,
salva, annulla, ripristina; e, per gli editor con area di disegno, dimensione
reale (++ctrl+1++) e adatta alla vista (++ctrl+0++), mentre lo zoom ± resta
nel menu **Vista**. `tests/test_coherence.py` lo verifica, come l'assenza di
colori scritti a mano e della vecchia API dei temi in tutti i file degli
editor.

## Un pannello che segue il tema {#un-panneau-qui-suit-le-theme}

```python
class MioPannello(OrvyxDockWidget):
    def __init__(self, parent=None):
        self._content = None
        super().__init__("mio.pannello", QT_TRANSLATE_NOOP("SceneEd", "My panel"), parent,
                         tr_context="SceneEd")
        self._content = QWidget()
        self.setWidget(self._content)
        self._apply_theme()

    def _apply_theme(self):
        super()._apply_theme()
        if self._content is None:          # chiamato dal costruttore padre
            return
        self._content.setStyleSheet(f"background: {self.theme.get_css('window.bg')};")
```
