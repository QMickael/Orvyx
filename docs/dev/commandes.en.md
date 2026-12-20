# Commands

A **command** (`orvyx/editor/commands/`) is an action independent of what
triggers it: menu, button, shortcut. It knows how to run (`run`) and whether
it is available (`is_enabled`).

```python
app.commands.run("app.save_all")                    # run
menu.addAction(app.commands.action("game.play"))    # shared action (window)
tb.add_action("file.save", ..., app.commands.slot("file.save", self))  # in an editor
```

## Two scopes {#deux-portees}

- **Editor** (`file.open`, `file.save`, `edit.undo`, `edit.redo`): act on a
  given tab, through `BaseEditorTab` (`open_document`, `save_document`,
  `undo_edit`, `redo_edit`). Each editor keeps its own texts and shortcuts.
- **Window** (`app.save_all`, `game.play`, `game.build`, `game.export`,
  `project.*`, `app.quit`…): a single `QAction` per command, shared by the
  menu, the buttons and the global shortcut. `CommandManager.refresh()`
  updates their availability (project open, game running…).

## Adding a command {#ajouter-une-commande}

```python
class MyCommand(Command):
    id, text = "project.check", QT_TRANSLATE_NOOP("MainWindow", "Check project")
    shortcut = "Ctrl+Alt+V"

    def is_enabled(self, ctx):
        return ctx.app.project_manager.is_open

    def run(self, ctx):
        ...
```

Then register it (`app.commands.register(MyCommand())`) and add it to
`MainWindow.MENUS`. A test checks that no window shortcut conflicts with the
editors' shortcuts: Qt does not trigger an ambiguous shortcut.
