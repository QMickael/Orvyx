# Ligne de commande

La commande `orvyx` est installée avec le paquet.

| Commande | Effet |
|---|---|
| `orvyx open` | lance l'éditeur |
| `orvyx init NOM [--template MODÈLE]` | crée un projet dans le dossier courant (modèles : `empty`, `platformer`, `top-down`, `shmup`, `tower-defense`, `racing`, `strategy`, `rpg`) — même format que l'éditeur |
| `orvyx run PROJET [--scene SCÈNE] [--scale N]` | lance le jeu d'un projet ; avec `--scene scenes/maison.scene`, directement dans cette scène, sans menu titre ; avec `--scale 2`, dans une fenêtre deux fois plus grande (de 1 à 4, pixels nets) |
| `orvyx check PROJET` | vérifie les références du projet (scènes, images, sons, dialogues, menus, objets de carte, actions, scripts) et écrit les problèmes ; code 1 s'il y a une erreur |
| `orvyx build PROJET` | construit un exécutable autonome dans `PROJET/dist/` (PyInstaller : `pip install "orvyx[build]"`) |
| `orvyx clean PROJET` | supprime les dossiers `build/` et `dist/` |
| `orvyx example [NOM [DOSSIER]]` | sans nom, liste les [exemples](../exemples.md) ; avec, copie l'exemple dans `DOSSIER/NOM` (dossier courant par défaut) |
| `orvyx doctor` | vérifie l'installation |
| `orvyx version`, `orvyx --version` | affiche la version |
| `orvyx export PROJET` | pas encore disponible (utiliser `build`) |

`orvyx build` embarque le manifeste et les dossiers `assets/`, `scenes/`,
`scripts/`, `maps/`, `lang/`, `menus/`, `items/` et `quests/`, ainsi que les
modules importés par les scripts du projet ; l'éditeur et Qt n'y sont jamais.
Sous Linux, il écrit aussi un fichier `.desktop`. Il sort avec le code 1 en cas
d'erreur (`main.py` absent, PyInstaller manquant, construction échouée). Dans
l'éditeur, **Jeu → Compiler le jeu** enregistre tout puis lance la même
construction en arrière-plan, avec sa sortie en direct.

Pour vérifier un exécutable sans ouvrir de fenêtre, le lancer avec la
variable `ORVYX_SELF_TEST=1` : le jeu fait une image, écrit
`[Orvyx] Test de démarrage réussi` et quitte avec le code 0 (code non nul en
cas d'erreur). L'export pour le navigateur n'existe pas encore : voir
[l'étude](../dev/export-web.md).

`orvyx check` fait la même vérification que **Jeu → Vérifier le projet**
dans l'éditeur. Chaque ligne donne le fichier, l'endroit et le problème :

```text
✖ maps/village.tmj (objet « Sortie ouest » (calque Événements)) : erreur : la porte mène à une scène absente : scenes/foret.scene

1 erreur(s), 0 avertissement(s)
```

Les avertissements seuls (traduction manquante, état d'IA jamais atteint…)
ne font pas échouer la commande : on peut s'en servir avant `orvyx build`, ou
dans une intégration continue.
