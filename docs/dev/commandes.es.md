# Comandos

Un **comando** (`orvyx/editor/commands/`) es una acción independiente de lo
que la dispara: menú, botón, atajo. Sabe ejecutarse (`run`) y decir si está
disponible (`is_enabled`).

```python
app.commands.run("app.save_all")                    # ejecutar
menu.addAction(app.commands.action("game.play"))    # acción compartida (ventana)
tb.add_action("file.save", ..., app.commands.slot("file.save", self))  # en un editor
```

## Dos ámbitos {#deux-portees}

- **Editor** (`file.open`, `file.save`, `edit.undo`, `edit.redo`): actúan
  sobre una pestaña concreta, a través de `BaseEditorTab` (`open_document`,
  `save_document`, `undo_edit`, `redo_edit`). Cada editor conserva sus textos
  y sus atajos.
- **Ventana** (`app.save_all`, `game.play`, `game.build`, `game.export`,
  `project.*`, `app.quit`…): una sola `QAction` por comando, compartida por
  el menú, los botones y el atajo global. `CommandManager.refresh()`
  actualiza su disponibilidad (proyecto abierto, juego en marcha…).

## Añadir un comando {#ajouter-une-commande}

```python
class MiComando(Command):
    id, text = "project.check", QT_TRANSLATE_NOOP("MainWindow", "Check project")
    shortcut = "Ctrl+Alt+V"

    def is_enabled(self, ctx):
        return ctx.app.project_manager.is_open

    def run(self, ctx):
        ...
```

Después regístralo (`app.commands.register(MiComando())`) y añádelo a
`MainWindow.MENUS`. Una prueba comprueba que ningún atajo de ventana entra en
conflicto con los de los editores: Qt no dispara ningún atajo ambiguo.
