# Orvyx

**Orvyx** est un moteur de jeux 2D écrit en Python, accompagné d'un éditeur
complet : on crée un projet, on dessine ses sprites, on compose ses scènes et
ses cartes de tuiles, on règle les dialogues, les menus et l'IA, puis on lance
le jeu — sans quitter l'éditeur, et souvent sans écrire une ligne de code.

!!! warning "Version alpha"
    Orvyx est en cours de développement : les formats et les réglages peuvent
    encore changer d'une version à l'autre.

## L'éditeur

Sept éditeurs, réunis dans une même fenêtre :

| Éditeur | Pour… |
|---|---|
| **ScenEd** | composer les scènes : entités, composants (sprite, collider, caméra, IA…), hiérarchie |
| **TileMapEd** | dessiner des cartes de tuiles, orthogonales ou isométriques (format compatible avec [Tiled](https://www.mapeditor.org/)) |
| **SpritEd** | dessiner des sprites en pixel art, avec calques et animation |
| **CodEd** | écrire le code Python du jeu (autocomplétion, erreurs, formatage) |
| **LangEd** | traduire les textes et les dialogues du jeu |
| **ScreenEd** | composer les menus du jeu (titre, pause, options…) |
| **LogicEd** | décrire la logique du jeu en graphes de nœuds, sans code |

Tous suivent le projet ouvert, partagent le même thème (14 au choix, clairs
et sombres) et la même langue (anglais, français, allemand, espagnol ou
italien).

## Le moteur

Le moteur fait tourner le jeu : il dessine les scènes et les cartes, gère la
physique, les collisions, les animations, l'éclairage et les effets visuels,
les sons, l'IA des personnages, les dialogues, les menus, les sauvegardes et
les manettes. Les mêmes composants servent à des jeux de plateforme, d'action
vue de dessus, de tir, de tower defense, de course ou de stratégie en temps
réel ; les [exemples](exemples.md) en montrent un de chaque.

## Par où commencer

- [Installer Orvyx](installation.md)
- [Créer un premier projet](tutoriels/premier-projet.md)
- [Les raccourcis clavier](guide/raccourcis.md)
- Contribuer : [l'architecture du code](dev/architecture.md)

## Sous le capot

- Éditeur : [PySide6](https://doc.qt.io/qtforpython-6/) (Qt 6)
- Moteur : [pyglet](https://pyglet.org/) (fenêtre, rendu) et [pymunk](https://www.pymunk.org/) (physique)
- Analyse du code dans CodEd : [pyright](https://github.com/microsoft/pyright) ; formatage : [ruff](https://docs.astral.sh/ruff/)
