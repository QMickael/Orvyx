<div align="center">

```
 ██████╗ ██████╗ ██╗   ██╗██╗   ██╗██╗  ██╗
██╔═══██╗██╔══██╗██║   ██║╚██╗ ██╔╝╚██╗██╔╝
██║   ██║██████╔╝██║   ██║ ╚████╔╝  ╚███╔╝ 
██║   ██║██╔══██╗╚██╗ ██╔╝ ██╔██╗  ██╔██╗  
╚██████╔╝██║  ██║ ╚████╔╝ ██╔╝ ██╗██╔╝ ██╗
 ╚═════╝ ╚═╝  ╚═╝  ╚═══╝  ╚═╝  ╚═╝╚═╝  ╚═╝
```

**Moteur et éditeur de jeux 2D en Python**

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![PySide6](https://img.shields.io/badge/Éditeur-PySide6-41CD52?style=flat-square&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![pyglet](https://img.shields.io/badge/Moteur-pyglet_+_pymunk-7B2FBE?style=flat-square)](https://pyglet.org)
[![Documentation](https://img.shields.io/badge/Docs-readthedocs-8CA1AF?style=flat-square&logo=readthedocs&logoColor=white)](https://orvyx.readthedocs.io)
[![Licence](https://img.shields.io/badge/Licence-MIT-22c55e?style=flat-square)](https://github.com/QMickael/orvyx/blob/main/LICENSE.md)
[![Version](https://img.shields.io/badge/Version-0.1_alpha-f59e0b?style=flat-square)]()

</div>

---

## Orvyx, c'est quoi ?

Un moteur de jeux 2D écrit en Python, accompagné d'un éditeur complet : on
crée un projet, on dessine ses sprites, on compose ses scènes et ses cartes de
tuiles, on écrit le code du jeu, puis on le lance — sans quitter l'éditeur.

> **Version alpha.** L'**éditeur** est utilisable. Le **moteur** n'en est qu'à
> ses débuts : il ouvre la fenêtre du jeu et charge la scène, mais ne la
> dessine pas encore.

## L'éditeur

Quatre éditeurs réunis dans une même fenêtre :

| Éditeur | Pour… |
|---|---|
| **ScenEd** | composer les scènes : entités, composants (sprite, collider, caméra…), hiérarchie |
| **TileMapEd** | dessiner des cartes de tuiles (format compatible avec [Tiled](https://www.mapeditor.org/)) |
| **SpritEd** | dessiner des sprites en pixel art, avec calques et animation |
| **CodEd** | écrire le code Python du jeu : autocomplétion et erreurs (pyright), formatage (ruff) |

Les quatre suivent le projet ouvert et partagent le même thème (14 au choix,
clairs et sombres) et la même langue (français ou anglais). Un lanceur de
projets s'affiche au démarrage ; la session (projet, fichiers ouverts,
disposition des panneaux) est restaurée à la réouverture.

## Installation

```bash
pip install orvyx
orvyx open          # lance l'éditeur
orvyx doctor        # vérifie l'installation
```

Python 3.10 ou plus récent, sous Windows, macOS ou Linux. pyright embarque son
propre Node.js : rien d'autre à installer. Pour construire un exécutable du
jeu : `pip install "orvyx[build]"` (PyInstaller).

## Ligne de commande

| Commande | Effet |
|---|---|
| `orvyx open` | lance l'éditeur |
| `orvyx init NOM [--template MODÈLE]` | crée un projet (`empty`, `platformer`, `top-down`, `rpg`) |
| `orvyx run PROJET` | lance le jeu |
| `orvyx build PROJET` | construit un exécutable dans `PROJET/dist/` |
| `orvyx clean PROJET` | supprime `build/` et `dist/` |
| `orvyx doctor` | vérifie l'installation |
| `orvyx version` | affiche la version |

## Documentation

Tout est sur **[orvyx.readthedocs.io](https://orvyx.readthedocs.io)** :
installation, tutoriels (premier projet, sprite, carte de tuiles, code), guide
de l'éditeur, raccourcis, format d'un projet, guide développeur et référence
de l'API.

## Organisation du code

```text
orvyx/
├── core/        modèle partagé, sans Qt : projet, scène, sprite, carte, annulation
├── runtime/     moteur du jeu (pyglet + pymunk)
├── cli/         commande `orvyx`
└── editor/
    ├── app.py       OrvyxApp : l'application et ses services
    ├── backend/     réglages, session, projet, fichiers, lancement du jeu
    ├── commands/    commandes (enregistrer, annuler, lancer le jeu…)
    ├── i18n/        traductions (Qt)
    └── ui/          Design System (common/), fenêtre, lanceur, dialogues, les 4 éditeurs (tabs/)
```

`core/` ne dépend pas de Qt : la ligne de commande, le moteur et l'éditeur
lisent et écrivent les mêmes formats avec le même code. Détails dans
[l'architecture](https://orvyx.readthedocs.io/dev/architecture/).

## Contribuer

```bash
git clone https://github.com/QMickael/orvyx
cd orvyx
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest                    # tests (sans affichage)

pip install -r docs/requirements.txt
mkdocs serve                        # documentation en local
```

Les tests veillent aussi sur les règles du projet : pas de couleur en dur
(tout passe par le thème), textes traduits, docstrings (style Google) sur tout
élément public. Voir [Tests et contributions](https://orvyx.readthedocs.io/dev/tests/).

## Feuille de route

Ce qui est fait et ce qui vient : [ROADMAP.md](https://github.com/QMickael/orvyx/blob/main/orvyx/editor/assets/ROADMAP.md)
(aussi dans l'éditeur : Aide → À propos → Feuille de route).

## Licence

MIT — voir [LICENSE.md](https://github.com/QMickael/orvyx/blob/main/LICENSE.md).
