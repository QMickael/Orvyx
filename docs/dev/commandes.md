# Commandes

Une **commande** (`orvyx/editor/commands/`) est une action indépendante de son
déclencheur : menu, bouton, raccourci. Elle sait s'exécuter (`run`) et dire si
elle est disponible (`is_enabled`).

```python
app.commands.run("app.save_all")                    # exécuter
menu.addAction(app.commands.action("game.play"))    # action partagée (fenêtre)
tb.add_action("file.save", ..., app.commands.slot("file.save", self))  # dans un éditeur
```

## Deux portées

- **Éditeur** (`file.open`, `file.save`, `edit.undo`, `edit.redo`) : agissent
  sur un onglet précis, à travers `BaseEditorTab` (`open_document`,
  `save_document`, `undo_edit`, `redo_edit`). Chaque éditeur garde ses textes
  et ses raccourcis.
- **Fenêtre** (`app.save_all`, `game.play`, `game.build`, `game.export`,
  `project.*`, `app.quit`…) : une seule `QAction` par commande, partagée par le
  menu, les boutons et le raccourci global. `CommandManager.refresh()` met à
  jour leur disponibilité (projet ouvert, jeu lancé…).

## Ajouter une commande

```python
class MaCommande(Command):
    id, text = "projet.verifier", QT_TRANSLATE_NOOP("MainWindow", "Check project")
    shortcut = "Ctrl+Alt+V"

    def is_enabled(self, ctx):
        return ctx.app.project_manager.is_open

    def run(self, ctx):
        ...
```

Puis l'enregistrer (`app.commands.register(MaCommande())`) et l'ajouter à
`MainWindow.MENUS`. Un test vérifie qu'aucun raccourci de fenêtre n'entre en
conflit avec ceux des éditeurs : Qt ne déclenche aucun raccourci ambigu.
