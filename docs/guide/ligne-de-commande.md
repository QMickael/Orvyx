# Ligne de commande

La commande `orvyx` est installée avec le paquet.

| Commande | Effet |
|---|---|
| `orvyx open` | lance l'éditeur |
| `orvyx init NOM [--template MODÈLE]` | crée un projet dans le dossier courant (modèles : `empty`, `platformer`, `top-down`, `rpg`) — même format que l'éditeur |
| `orvyx run PROJET [--scene SCÈNE]` | lance le jeu d'un projet ; avec `--scene scenes/maison.scene`, directement dans cette scène, sans menu titre |
| `orvyx build PROJET` | construit un exécutable autonome dans `PROJET/dist/` (PyInstaller : `pip install "orvyx[build]"`) |
| `orvyx clean PROJET` | supprime les dossiers `build/` et `dist/` |
| `orvyx doctor` | vérifie l'installation |
| `orvyx version` | affiche la version |
| `orvyx export PROJET` | pas encore disponible (utiliser `build`) |

`orvyx build` embarque `assets/`, `scenes/`, `scripts/` et le manifeste ; sous
Linux, il écrit aussi un fichier `.desktop`. Il sort avec le code 1 en cas
d'erreur (`main.py` absent, PyInstaller manquant, construction échouée). Dans
l'éditeur, **Jeu → Compiler le jeu** enregistre tout puis lance la même
construction en arrière-plan, avec sa sortie en direct.
