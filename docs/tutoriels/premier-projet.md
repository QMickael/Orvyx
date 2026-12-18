# Premier projet

Ce tutoriel crée un projet, en fait le tour, et lance le jeu.

## 1. Créer le projet

Lancez l'éditeur (`orvyx open`). Le **lanceur de projets** s'ouvre : il liste
les projets récents et permet d'en créer un.

1. Cliquez sur **Nouveau**.
2. Donnez un **Nom du projet** (par exemple `aventure`) et choisissez son
   **Emplacement** : le projet sera créé dans un dossier à son nom.
3. Choisissez un **Modèle** :
    - **Empty** : une scène vide ;
    - **Platformer** : un premier niveau jouable, avec la gravité : une carte
      (`maps/main.tmj` : sol, briques, planche traversable, pics, drapeau de
      reprise, porte), un héros animé qui court et saute, sa caméra, des
      pièces, une limace qu'on écrase, un ciel et des collines en parallaxe ;
    - **Top-down** : un joueur et une caméra, sans gravité ;
    - **Shoot'em up** : un niveau qui défile tout seul (`maps/main.tmj` :
      roche, chemins des chasseurs), un vaisseau qui reste dans l'écran et
      tire avec la touche d'attaque, des drones, des chasseurs en zigzag,
      des tourelles, une amélioration du tir, un cœur, un boss au bout, des
      étoiles en parallaxe et le score au HUD ;
    - **Tower defense** : une route (`maps/main.tmj`), six emplacements de
      tours, des gobelins et des orcs qui arrivent en trois vagues, deux
      tours à construire et à améliorer (des modèles d'entités, dans
      `prefabs/`), un drapeau pour appeler la vague suivante, les vies,
      l'argent et la vague au HUD ;
    - **Course** : un circuit (`maps/main.tmj` : route, herbe, sable, boue,
      glace, pneus), la voiture du joueur et trois adversaires, des passages
      à franchir dans l'ordre, trois tours, un compte à rebours, le chrono,
      le meilleur tour et la place au HUD ;
    - **Stratégie** : deux camps, chacun avec un forum, des villageois et un
      milicien, des arbres, des baies, de l'or et de la pierre ; vous
      récoltez, construisez et formez une armée contre un adversaire mené
      par l'ordinateur, avec brouillard de guerre et minicarte ;
    - **RPG** : comme Top-down, avec un personnage non joueur.
4. Choisissez la **Vue** (Empty, Top-down, RPG et Strategy ; un jeu de
   plateforme se voit toujours de côté) :
    - **Orthogonale** : des tuiles carrées, vues de côté ou de dessus ;
    - **Isométrique** : des tuiles en losanges, vues de biais. Le projet reçoit
      une carte de départ (`maps/main.tmj`, 16 × 16 cases de 64 × 32), ses
      tuiles de sol et de décor, deux terrains prêts à peindre (« Chemin »
      et « Eau », voir [Tuiles automatiques](../guide/editeur.md#tuiles-automatiques)),
      et selon le modèle le joueur, sa caméra et un
      personnage, prêts à jouer. Voir [Cartes
      isométriques](../guide/moteur.md#cartes-isometriques).
      Le modèle **Strategy** isométrique reprend la même partie sur une
      carte en losanges de 40 × 26 cases : bâtiments, unités, arbres et
      mines sont dessinés en isométrique, tout compte deux fois plus
      (tailles, vitesses, portées) et le rendu est lissé.
5. Réglez au besoin la **Résolution** de la fenêtre du jeu, le nombre d'images
   par seconde, la gravité, les langues du jeu.
6. Cliquez sur **Créer et ouvrir**.

!!! tip
    Le lanceur se rouvre à tout moment par **Jeu → Lanceur de projets…**
    (++ctrl+alt+o++). On peut aussi le désactiver au démarrage : l'éditeur
    rouvre alors directement le dernier projet.

## 2. Le tour du projet

Le projet est un dossier ordinaire :

```text
aventure/
├── aventure.orvyx      ← le manifeste du projet (JSON)
├── main.py             ← point d'entrée du jeu
├── scenes/
│   └── main.scene      ← la scène principale
├── assets/
│   ├── sprites/
│   ├── tilemaps/
│   └── sounds/
└── scripts/
```

Dans l'éditeur, la barre de gauche donne accès aux six éditeurs. **ScenEd**
s'ouvre sur la scène principale ; son panneau **Projet** montre ces dossiers, et
l'explorateur de **CodEd** aussi. Le détail est dans
[Format d'un projet](../guide/format-projet.md).

## 3. Lancer le jeu

Cliquez sur le bouton ▶ de la barre de gauche, ou **Jeu → Lancer le jeu**
(++f5++). Le jeu s'ouvre dans sa propre fenêtre ; le même bouton (devenu ■)
l'arrête.

!!! note
    Le moteur est encore à ses débuts : la fenêtre du jeu s'ouvre et la scène
    est chargée, mais elle n'est pas encore dessinée.

## 4. Enregistrer

- ++ctrl+s++ enregistre le document de l'éditeur affiché (la scène, la carte…) ;
- le bouton disquette de la barre de gauche, ou **Jeu → Tout enregistrer**
  (++ctrl+alt+s++), enregistre tous les éditeurs et le projet.

À la fermeture, l'éditeur propose d'enregistrer ce qui ne l'est pas, et retient
la disposition de ses panneaux et les fichiers ouverts pour la prochaine fois.

Suite : [un sprite dans une scène](sprite-dans-une-scene.md).
