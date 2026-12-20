# Befehle

Ein **Befehl** (`orvyx/editor/commands/`) ist eine Aktion, die unabhängig von
ihrem Auslöser ist: Menü, Schaltfläche, Tastenkürzel. Er weiß, wie er
ausgeführt wird (`run`) und ob er verfügbar ist (`is_enabled`).

```python
app.commands.run("app.save_all")                    # ausführen
menu.addAction(app.commands.action("game.play"))    # gemeinsame Aktion (Fenster)
tb.add_action("file.save", ..., app.commands.slot("file.save", self))  # in einem Editor
```

## Zwei Geltungsbereiche {#deux-portees}

- **Editor** (`file.open`, `file.save`, `edit.undo`, `edit.redo`): wirken auf
  einen bestimmten Tab, über `BaseEditorTab` (`open_document`,
  `save_document`, `undo_edit`, `redo_edit`). Jeder Editor behält seine
  eigenen Texte und Tastenkürzel.
- **Fenster** (`app.save_all`, `game.play`, `game.build`, `game.export`,
  `project.*`, `app.quit`…): eine einzige `QAction` pro Befehl, die Menü,
  Schaltflächen und globales Tastenkürzel teilen. `CommandManager.refresh()`
  aktualisiert ihre Verfügbarkeit (Projekt geöffnet, Spiel läuft…).

## Einen Befehl hinzufügen {#ajouter-une-commande}

```python
class MeinBefehl(Command):
    id, text = "project.check", QT_TRANSLATE_NOOP("MainWindow", "Check project")
    shortcut = "Ctrl+Alt+V"

    def is_enabled(self, ctx):
        return ctx.app.project_manager.is_open

    def run(self, ctx):
        ...
```

Dann registrieren (`app.commands.register(MeinBefehl())`) und zu
`MainWindow.MENUS` hinzufügen. Ein Test prüft, dass kein Fenster-Tastenkürzel
mit denen der Editoren kollidiert: Qt löst kein mehrdeutiges Tastenkürzel
aus.
