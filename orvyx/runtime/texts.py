"""Textes du moteur (menus, barre de vie), en français et en anglais (pur Python).

Le LanguageManager (:mod:`orvyx.runtime.managers.language`) s'en sert quand le
fichier de langue du projet ne les remplace pas ; ScreenEd les affiche dans
l'aperçu des menus.
"""

from __future__ import annotations

import logging

log = logging.getLogger(__name__)

#: Langue de secours des textes du moteur.
FALLBACK = "en"

#: Textes du moteur. ``{nom}`` : valeur passée à :meth:`LanguageManager.text`.
BUILTIN_TEXTS: dict[str, dict[str, str]] = {
    "fr": {
        "menu.continue": "Continuer",
        "menu.new_game": "Nouvelle partie",
        "menu.options": "Options",
        "menu.quit": "Quitter",
        "menu.pause": "Pause",
        "menu.resume": "Reprendre",
        "menu.save": "Sauvegarder",
        "menu.saved": "Partie sauvegardée",
        "menu.save_failed": "Sauvegarde impossible",
        "menu.main_menu": "Menu principal",
        "menu.quit_game": "Quitter le jeu",
        "menu.back": "Retour",
        "menu.defeat": "Vous êtes tombé",
        "menu.inventory": "Inventaire",
        "menu.inventory_empty": "Le sac est vide.",
        "menu.money": "Argent : {value}",
        "menu.quests": "Quêtes",
        "menu.quests_none": "Aucune quête en cours.",
        "menu.quests_done": "Terminées",
        "menu.scores": "Meilleurs scores",
        "menu.scores_none": "Aucun score pour l'instant.",
        "menu.scores_line": "{rank}.   {score}   ({date})",
        "menu.final_score": "Score : {score}",
        "menu.new_record": "Nouveau record !",
        "quest.started_note": "Nouvelle quête : {title}",
        "quest.done_note": "Quête terminée : {title}",
        "menu.shop": "Boutique",
        "menu.shop_empty": "Rien à vendre.",
        "menu.shop_sell": "Vendre",
        "menu.shop_buy": "Acheter",
        "menu.shop_bought": "Acheté : {item}",
        "menu.shop_sold": "Vendu : {item}",
        "menu.shop_no_money": "Pas assez d'argent.",
        "menu.build": "Construire",
        "menu.build_empty": "Rien à construire ici.",
        "menu.build_upgrade": "Améliorer  —  {cost}",
        "menu.build_sell": "Vendre  —  +{value}",
        "menu.build_no_money": "Pas assez d'argent.",
        "menu.build_refused": "Impossible ici.",
        "race.go": "Partez !",
        "menu.shop_full": "Tu en as déjà un.",
        "menu.load_game": "Reprendre la sauvegarde",
        "menu.restart": "Recommencer",
        "options.fullscreen": "Plein écran : {value}",
        "options.language": "Langue : {value}",
        "options.music": "Musique : {value} %",
        "options.sounds": "Sons : {value} %",
        "options.rumble": "Vibrations : {value}",
        "menu.controls": "Commandes",
        "controls.press_key": "Appuie sur une touche… (Échap : annuler)",
        "controls.press_button": "Appuie sur un bouton… (Start : annuler)",
        "controls.in_use": "« {input} » sert déjà à : {action}",
        "controls.unknown_key": "Cette touche ne peut pas être utilisée.",
        "controls.reset": "Commandes par défaut",
        "controls.reset_done": "Commandes par défaut rétablies.",
        "input.move_up": "Haut",
        "input.move_down": "Bas",
        "input.move_left": "Gauche",
        "input.move_right": "Droite",
        "input.confirm": "Valider",
        "input.cancel": "Annuler",
        "input.attack": "Attaque",
        "input.jump": "Saut",
        "input.guard": "Garde",
        "lock.locked": "C'est fermé à clé.",
        "chest.found": "Trouvé : {item}",
        "input.inventory": "Inventaire",
        "input.quests": "Quêtes",
        "input.pause": "Pause",
        "key.ENTER": "Entrée",
        "key.SPACE": "Espace",
        "key.BACKSPACE": "Retour arrière",
        "key.ESCAPE": "Échap",
        "key.LSHIFT": "Maj",
        "key.RSHIFT": "Maj droite",
        "key.RCTRL": "Ctrl droit",
        "key.CAPSLOCK": "Verr. maj",
        "key.INSERT": "Inser",
        "key.DELETE": "Suppr",
        "key.HOME": "Début",
        "key.END": "Fin",
        "key.PAGEUP": "Page préc.",
        "key.PAGEDOWN": "Page suiv.",
        "key.NUM_ENTER": "Entrée (pavé)",
        "common.yes": "oui",
        "common.no": "non",
        "hud.health": "PV {current} / {maximum}",
    },
    "en": {
        "menu.continue": "Continue",
        "menu.new_game": "New game",
        "menu.options": "Options",
        "menu.quit": "Quit",
        "menu.pause": "Pause",
        "menu.resume": "Resume",
        "menu.save": "Save",
        "menu.saved": "Game saved",
        "menu.save_failed": "Could not save",
        "menu.main_menu": "Main menu",
        "menu.quit_game": "Quit game",
        "menu.back": "Back",
        "menu.defeat": "You have fallen",
        "menu.inventory": "Inventory",
        "menu.inventory_empty": "The bag is empty.",
        "menu.money": "Money: {value}",
        "menu.quests": "Quests",
        "menu.quests_none": "No quest in progress.",
        "menu.quests_done": "Completed",
        "menu.scores": "High scores",
        "menu.scores_none": "No score yet.",
        "menu.scores_line": "{rank}.   {score}   ({date})",
        "menu.final_score": "Score: {score}",
        "menu.new_record": "New record!",
        "quest.started_note": "New quest: {title}",
        "quest.done_note": "Quest complete: {title}",
        "menu.shop": "Shop",
        "menu.shop_empty": "Nothing for sale.",
        "menu.shop_sell": "Sell",
        "menu.shop_buy": "Buy",
        "menu.shop_bought": "Bought: {item}",
        "menu.shop_sold": "Sold: {item}",
        "menu.shop_no_money": "Not enough money.",
        "menu.build": "Build",
        "menu.build_empty": "Nothing to build here.",
        "menu.build_upgrade": "Upgrade  —  {cost}",
        "menu.build_sell": "Sell  —  +{value}",
        "menu.build_no_money": "Not enough money.",
        "menu.build_refused": "Not possible here.",
        "race.go": "Go!",
        "menu.shop_full": "You already have one.",
        "menu.load_game": "Load the save",
        "menu.restart": "Restart",
        "options.fullscreen": "Fullscreen: {value}",
        "options.language": "Language: {value}",
        "options.music": "Music: {value}%",
        "options.sounds": "Sounds: {value}%",
        "options.rumble": "Vibrations: {value}",
        "menu.controls": "Controls",
        "controls.press_key": "Press a key… (Esc: cancel)",
        "controls.press_button": "Press a button… (Start: cancel)",
        "controls.in_use": "“{input}” is already used by: {action}",
        "controls.unknown_key": "This key cannot be used.",
        "controls.reset": "Default controls",
        "controls.reset_done": "Default controls restored.",
        "input.move_up": "Up",
        "input.move_down": "Down",
        "input.move_left": "Left",
        "input.move_right": "Right",
        "input.confirm": "Confirm",
        "input.cancel": "Cancel",
        "input.attack": "Attack",
        "input.jump": "Jump",
        "input.guard": "Guard",
        "lock.locked": "It's locked.",
        "chest.found": "Found: {item}",
        "input.inventory": "Inventory",
        "input.quests": "Quests",
        "input.pause": "Pause",
        "common.yes": "on",
        "common.no": "off",
        "hud.health": "HP {current} / {maximum}",
    },
}


def builtin_text(key: str, language: str = FALLBACK, **values) -> str:
    """Texte du moteur ``key`` dans ``language`` (sinon en anglais, sinon la clé)."""
    text = BUILTIN_TEXTS.get(language, {}).get(key) or BUILTIN_TEXTS[FALLBACK].get(key, key)
    return _format(text, values)


def format_text(text: str, values) -> str:
    """``text`` avec ses ``{nom}`` remplacés par ``values`` (un dict, ou une
    table qui donne une valeur par défaut) ; mal formé : ``text`` tel quel."""
    if not values:
        return text
    try:
        return text.format_map(values)          # un dict à valeur par défaut est accepté
    except (KeyError, IndexError, ValueError):
        log.warning("Texte mal formé : %r", text)
        return text


_format = format_text

__all__ = ["BUILTIN_TEXTS", "FALLBACK", "builtin_text", "format_text"]
