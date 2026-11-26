# Orvyx

**Orvyx** est un moteur de jeux 2D écrit en Python, accompagné d'un éditeur
complet : on crée un projet, on dessine ses sprites, on compose ses scènes et
ses cartes de tuiles, on écrit le code du jeu, puis on le lance — sans quitter
l'éditeur.

!!! warning "Version alpha"
    Orvyx est en cours de développement. L'**éditeur** est utilisable ; le
    **moteur** (qui fait tourner le jeu) n'en est qu'à ses débuts : il ouvre la
    fenêtre du jeu et charge la scène, mais ne la dessine pas encore.

## L'éditeur

Quatre éditeurs, réunis dans une même fenêtre :

| Éditeur | Pour… |
|---|---|
| **ScenEd** | composer les scènes : entités, composants (sprite, collider, caméra…), hiérarchie |
| **TileMapEd** | dessiner des cartes de tuiles (format compatible avec [Tiled](https://www.mapeditor.org/)) |
| **SpritEd** | dessiner des sprites en pixel art, avec calques et animation |
| **CodEd** | écrire le code Python du jeu (autocomplétion, erreurs, formatage) |

Les quatre suivent le projet ouvert, partagent le même thème (14 au
choix, clairs et sombres) et la même langue (français ou anglais).

## Par où commencer

- [Installer Orvyx](installation.md)
- [Créer un premier projet](tutoriels/premier-projet.md)
- [Les raccourcis clavier](guide/raccourcis.md)
- Contribuer : [l'architecture du code](dev/architecture.md)

## Sous le capot

- Éditeur : [PySide6](https://doc.qt.io/qtforpython-6/) (Qt 6)
- Moteur : [pyglet](https://pyglet.org/) (fenêtre, rendu) et [pymunk](https://www.pymunk.org/) (physique)
- Analyse du code dans CodEd : [pyright](https://github.com/microsoft/pyright) ; formatage : [ruff](https://docs.astral.sh/ruff/)
