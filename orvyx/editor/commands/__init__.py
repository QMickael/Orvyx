"""
orvyx.editor.commands — actions de l'éditeur, indépendantes de leur déclencheur.

    app.commands.run("app.save_all")
    menu.addAction(app.commands.action("game.play"))
    toolbar_slot = app.commands.slot("file.save", editor_tab)

Voir ``base.py`` (Command, CommandContext), ``manager.py`` (CommandManager)
et ``builtin.py`` (commandes de base).
"""
from orvyx.editor.commands.base import Command, CommandContext
from orvyx.editor.commands.builtin import BUILTIN_COMMANDS, register_builtin
from orvyx.editor.commands.manager import CommandManager

__all__ = ["Command", "CommandContext", "CommandManager", "BUILTIN_COMMANDS", "register_builtin"]
