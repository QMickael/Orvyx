# Comandi

Un **comando** (`orvyx/editor/commands/`) è un'azione indipendente da ciò che
la attiva: menu, pulsante, scorciatoia. Sa eseguirsi (`run`) e dire se è
disponibile (`is_enabled`).

```python
app.commands.run("app.save_all")                    # eseguire
menu.addAction(app.commands.action("game.play"))    # azione condivisa (finestra)
tb.add_action("file.save", ..., app.commands.slot("file.save", self))  # in un editor
```

## Due ambiti {#deux-portees}

- **Editor** (`file.open`, `file.save`, `edit.undo`, `edit.redo`): agiscono
  su una scheda precisa, attraverso `BaseEditorTab` (`open_document`,
  `save_document`, `undo_edit`, `redo_edit`). Ogni editor conserva i propri
  testi e le proprie scorciatoie.
- **Finestra** (`app.save_all`, `game.play`, `game.build`, `game.export`,
  `project.*`, `app.quit`…): una sola `QAction` per comando, condivisa dal
  menu, dai pulsanti e dalla scorciatoia globale. `CommandManager.refresh()`
  aggiorna la loro disponibilità (progetto aperto, gioco avviato…).

## Aggiungere un comando {#ajouter-une-commande}

```python
class MioComando(Command):
    id, text = "project.check", QT_TRANSLATE_NOOP("MainWindow", "Check project")
    shortcut = "Ctrl+Alt+V"

    def is_enabled(self, ctx):
        return ctx.app.project_manager.is_open

    def run(self, ctx):
        ...
```

Poi registralo (`app.commands.register(MioComando())`) e aggiungilo a
`MainWindow.MENUS`. Un test verifica che nessuna scorciatoia di finestra entri
in conflitto con quelle degli editor: Qt non attiva alcuna scorciatoia
ambigua.
