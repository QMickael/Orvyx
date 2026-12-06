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
        "quest.started_note": "Nouvelle quête : {title}",
        "quest.done_note": "Quête terminée : {title}",
        "menu.shop": "Boutique",
        "menu.shop_empty": "Rien à vendre.",
        "menu.shop_sell": "Vendre",
        "menu.shop_buy": "Acheter",
        "menu.shop_bought": "Acheté : {item}",
        "menu.shop_sold": "Vendu : {item}",
        "menu.shop_no_money": "Pas assez d'argent.",
        "menu.shop_full": "Tu en as déjà un.",
        "menu.load_game": "Reprendre la sauvegarde",
        "menu.restart": "Recommencer",
        "options.fullscreen": "Plein écran : {value}",
        "options.language": "Langue : {value}",
        "options.music": "Musique : {value} %",
        "options.sounds": "Sons : {value} %",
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
        "quest.started_note": "New quest: {title}",
        "quest.done_note": "Quest complete: {title}",
        "menu.shop": "Shop",
        "menu.shop_empty": "Nothing for sale.",
        "menu.shop_sell": "Sell",
        "menu.shop_buy": "Buy",
        "menu.shop_bought": "Bought: {item}",
        "menu.shop_sold": "Sold: {item}",
        "menu.shop_no_money": "Not enough money.",
        "menu.shop_full": "You already have one.",
        "menu.load_game": "Load the save",
        "menu.restart": "Restart",
        "options.fullscreen": "Fullscreen: {value}",
        "options.language": "Language: {value}",
        "options.music": "Music: {value}%",
        "options.sounds": "Sounds: {value}%",
        "common.yes": "on",
        "common.no": "off",
        "hud.health": "HP {current} / {maximum}",
    },
}


def builtin_text(key: str, language: str = FALLBACK, **values) -> str:
    """Texte du moteur ``key`` dans ``language`` (sinon en anglais, sinon la clé)."""
    text = BUILTIN_TEXTS.get(language, {}).get(key) or BUILTIN_TEXTS[FALLBACK].get(key, key)
    return _format(text, values)


def _format(text: str, values: dict) -> str:
    if not values:
        return text
    try:
        return text.format(**values)
    except (KeyError, IndexError, ValueError):
        log.warning("Texte mal formé : %r", text)
        return text


__all__ = ["BUILTIN_TEXTS", "FALLBACK", "builtin_text"]
