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

**Français** · [English](https://github.com/QMickael/orvyx/blob/main/README.en.md) · [Deutsch](https://github.com/QMickael/orvyx/blob/main/README.de.md) · [Español](https://github.com/QMickael/orvyx/blob/main/README.es.md) · [Italiano](https://github.com/QMickael/orvyx/blob/main/README.it.md)

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![PySide6](https://img.shields.io/badge/Éditeur-PySide6-41CD52?style=flat-square&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![pyglet](https://img.shields.io/badge/Moteur-pyglet_+_pymunk-7B2FBE?style=flat-square)](https://pyglet.org)
[![Documentation](https://img.shields.io/badge/Docs-readthedocs-8CA1AF?style=flat-square&logo=readthedocs&logoColor=white)](https://my-game-engine-with-python.readthedocs.io/fr/latest/)
[![Licence](https://img.shields.io/badge/Licence-MIT-22c55e?style=flat-square)](https://github.com/QMickael/orvyx/blob/main/LICENSE.md)
[![PyPI](https://img.shields.io/pypi/v/orvyx?style=flat-square&label=PyPI&color=f59e0b)](https://pypi.org/project/orvyx/)

</div>

---

## Orvyx, c'est quoi ?

Un moteur de jeux 2D écrit en Python, accompagné d'un éditeur complet : on
crée un projet, on dessine ses sprites, on compose ses scènes et ses cartes de
tuiles, on règle les dialogues, les menus et l'IA, puis on lance le jeu —
sans quitter l'éditeur, et souvent sans écrire une ligne de code.

![L'éditeur, avec l'exemple isométrique « Le Village » ouvert dans ScenEd](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/editeur.png)

Le moteur (pyglet et pymunk) gère la physique, les animations, les cartes
Tiled (orthogonales, isométriques et décalées), les collisions, la caméra,
les dialogues à choix, les quêtes, l'inventaire, la boutique, les menus, la
sauvegarde, les particules, la météo, la recherche de chemin, l'IA par états,
les manettes et les commandes réglables. Le jeu se construit en exécutable
autonome avec `orvyx build`.

> **Version alpha (0.2).** Tout ce qui précède marche et est testé, mais les
> formats et l'API peuvent encore changer avant la 1.0.

## Huit jeux d'exemple

Livrés avec le paquet et faits sans script de jeu : à ouvrir depuis le
lanceur de l'éditeur (**Exemples**) ou avec `orvyx example`.

| | |
|---|---|
| ![Hop Hop](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/platformer.png) **Hop Hop** — plateforme : trois niveaux, plateformes mobiles, pics, ennemis à écraser | ![Baston !](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/brawler.png) **Baston !** — beat'em up : enchaînements, garde, vagues d'ennemis, boss |
| ![Le Donjon](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/dungeon.png) **Le Donjon** — vue de dessus : clés, portes, leviers, bloc à pousser, boss | ![Le Village](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/village.png) **Le Village** — isométrique : quête, colline et escalier, intérieur en carte décalée |
| ![Escadrille](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/shmup.png) **Escadrille** — shoot'em up : défilement automatique, tirs en éventail, boss en spirale | ![Les Remparts](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/tower_defense.png) **Les Remparts** — tower defense : tours à construire et améliorer, vagues de gobelins et d'orcs |
| ![Grand Prix](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/racing.png) **Grand Prix** — course vue de dessus : adversaires, tours et chronos, herbe, boue et glace | ![Deux Rives](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/strategy.png) **Deux Rives** — stratégie en temps réel : récolte, construction, armées contre l'ordinateur, brouillard de guerre |

## L'éditeur

Sept éditeurs réunis dans une même fenêtre :

| Éditeur | Pour… |
|---|---|
| **ScenEd** | composer les scènes : entités, composants (sprite, physique, caméra, dialogue, IA…), hiérarchie |
| **TileMapEd** | dessiner des cartes de tuiles (compatibles [Tiled](https://www.mapeditor.org/)), tuiles automatiques, objets, isométrique |
| **SpritEd** | dessiner des sprites en pixel art, avec calques, planches et animations |
| **CodEd** | écrire le code Python du jeu : autocomplétion et erreurs (pyright), formatage (ruff), terminal |
| **LangEd** | traduire les textes du jeu et écrire ses dialogues |
| **ScreenEd** | composer les menus et l'interface du jeu (titre, pause, options, HUD) |
| **LogicEd** | relier entrées, zones, dialogues et IA par des graphes de nœuds |

Les éditeurs suivent le projet ouvert et partagent le même thème (14 au
choix, clairs et sombres) et la même langue (français, anglais, allemand, espagnol ou italien,
choisie d'après le système au premier lancement). Un lanceur
de projets s'affiche au démarrage ; la session (projet, fichiers ouverts,
disposition des panneaux) est restaurée à la réouverture.

## Installation

```bash
pip install orvyx
orvyx open          # lance l'éditeur (ou : orvyx-editor)
orvyx doctor        # vérifie l'installation
```

Python 3.10 ou plus récent, sous Windows, macOS ou Linux. pyright embarque son
propre Node.js : rien d'autre à installer. Options :
`pip install "orvyx[terminal]"` (terminal de CodEd, Linux et macOS),
`pip install "orvyx[build]"` (PyInstaller, pour `orvyx build`).

## Ligne de commande

| Commande | Effet |
|---|---|
| `orvyx open` | lance l'éditeur |
| `orvyx init NOM [--template MODÈLE]` | crée un projet (`empty`, `platformer`, `top-down`, `shmup`, `tower-defense`, `racing`, `strategy`, `rpg`) |
| `orvyx example [NOM [DOSSIER]]` | liste les exemples, ou en copie un |
| `orvyx run PROJET [--scene SCÈNE]` | lance le jeu |
| `orvyx check PROJET` | vérifie les références du projet |
| `orvyx build PROJET` | construit un exécutable dans `PROJET/dist/` |
| `orvyx clean PROJET` | supprime `build/` et `dist/` |
| `orvyx doctor` | vérifie l'installation |
| `orvyx --version` | affiche la version |

## Documentation

Tout est sur **[my-game-engine-with-python.readthedocs.io](https://my-game-engine-with-python.readthedocs.io/fr/latest/)**, en
français, anglais, allemand, espagnol et italien :
installation, tutoriels (premier projet, sprite, carte de tuiles, code), guide
de l'éditeur, raccourcis, format d'un projet, guide développeur et référence
de l'API.

## Organisation du code

```text
orvyx/
├── core/        modèle partagé, sans Qt : projet, scène, sprite, carte, annulation
├── runtime/     moteur du jeu (pyglet + pymunk), en managers
├── cli/         commande `orvyx`
├── examples/    les huit jeux d'exemple
└── editor/
    ├── app.py       OrvyxApp : l'application et ses services
    ├── backend/     réglages, session, projet, fichiers, lancement du jeu
    ├── commands/    commandes (enregistrer, annuler, lancer le jeu…)
    ├── i18n/        traductions (Qt)
    └── ui/          Design System (common/), fenêtre, lanceur, dialogues, les 7 éditeurs (tabs/)
```

`core/` ne dépend pas de Qt : la ligne de commande, le moteur et l'éditeur
lisent et écrivent les mêmes formats avec le même code. Détails dans
[l'architecture](https://my-game-engine-with-python.readthedocs.io/fr/latest/dev/architecture/).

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
élément public. Voir [Tests et contributions](https://my-game-engine-with-python.readthedocs.io/fr/latest/dev/tests/).

## Nouveautés

Voir le [CHANGELOG](https://github.com/QMickael/orvyx/blob/main/CHANGELOG.md).

## Feuille de route

Ce qui est fait et ce qui vient : [ROADMAP.md](https://github.com/QMickael/orvyx/blob/main/orvyx/editor/assets/ROADMAP.md)
(aussi dans l'éditeur : Aide → À propos → Feuille de route).

## Licence

MIT — voir [LICENSE.md](https://github.com/QMickael/orvyx/blob/main/LICENSE.md).
