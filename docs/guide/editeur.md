# L'éditeur

## La fenêtre

- **Lanceur de projets** (au démarrage, ou **Jeu → Lanceur de projets…**, Ctrl+Alt+O) : projets
  récents, nouveau projet, ouvrir un dossier, et les [exemples](../exemples.md)
  livrés, à copier puis ouvrir.
- **Menu Jeu** : projets (lanceur, nouveau, importer, fermer), tout enregistrer,
  lancer, vérifier, objets du jeu, quêtes du jeu, compiler et exporter le jeu, quitter.
- **Menu Paramètres → Préférences** : voir [Préférences](#preferences).
- **Barre de gauche** : les sept éditeurs ; dessous, **Tout enregistrer**,
  **Lancer le jeu** / **Arrêter le jeu** et **Compiler le jeu** (le marteau :
  un exécutable, voir [la ligne de commande](ligne-de-commande.md)).

Chaque éditeur a ses propres menus, sa barre d'outils et sa barre d'état. Ses
**panneaux** (hiérarchie, calques, explorateur…) se déplacent, se détachent en
fenêtres ou se ferment ; le menu **Vue** de l'éditeur les rouvre. La
disposition est retenue d'une session à l'autre, comme les fichiers ouverts,
l'onglet affiché et la taille de la fenêtre.

### Listes de choix

Les champs qui nomment quelque chose du projet proposent une liste au lieu
d'un nom à taper : scènes, menus, sons, clés de dialogue et de texte,
variables déjà utilisées, entités de la scène, objets des cartes (zone
d'errance, chemin de ronde, point d'arrivée). On peut toujours taper un nom ;
la liste se filtre au fur et à mesure.

| Où | Champs |
|---|---|
| Inspecteur de ScenEd | Brain : zone d'errance, chemin de ronde ; Dialogue : clé |
| États de l'IA | zone, ronde, actions d'entrée et de sortie, conditions des transitions |
| Actions (partout) | `var`, `entity`, `scene`, `spawn` (objets de la scène choisie), `path` (sons), `key` (dialogues), `menu`, `to`, `effect`, `item`, `quest` |
| Conditions (partout) | variable, scène, zone, objet, quête |
| TileMapEd, propriétés | `cible`, `arrivee` (objets de la scène visée), `dialogue`, `particules`, `meteo`, `graphe` |
| LogicEd, événements | actions d'entrée (`pressed:dash`…), zones (`enter:Pont`) |
| ScreenEd | texte d'un élément (clés de texte), actions, condition « Affiché si » |

Une valeur **inconnue** s'écrit en rouge, avec une infobulle : une scène,
un dialogue ou un objet qui n'existent pas, ou une variable lue par une
condition alors qu'aucune action ni aucun script ne lui donne de valeur (la
condition serait toujours fausse). Écrire une variable nouvelle (`set`) n'est
pas signalé, et un texte de menu n'est signalé que s'il ressemble à une clé
(`menu.credits`). Les listes sont relues quand un fichier du projet change ;
LangEd et ScenEd y ajoutent ce qui n'est pas encore enregistré (dialogues,
entités, cartes de la scène ouverte).

### Objets du jeu

**Jeu → Objets du jeu…** ouvre la liste des objets (`items/*.json`) : ＋ en
crée un (son identifiant devient le nom du fichier), － le supprime. Pour
l'objet choisi : nom et description (un texte, ou une clé des fichiers de
langue, avec sa traduction en dessous), icône (une image du projet, avec son
aperçu), s'empile, prix, disparaît quand on l'utilise, et les actions quand on
l'utilise (le même éditeur que dans LangEd). Chaque changement est enregistré
tout de suite. Voir [Inventaire](moteur.md#inventaire).

### Paramètres du jeu

**Jeu → Paramètres du jeu** ouvre les réglages du manifeste. L'onglet
**Commandes** montre une ligne par action : celles du moteur (`move_up`,
`attack`, `pause`…), puis celles du projet, avec leurs touches et leur
manette. ＋ ajoute une action du projet (`dash`, `interact`…), － la retire ;
**Liaisons par défaut** rend à une action du moteur ses touches d'origine.
Pour l'action choisie :

- **Nom montré au joueur** : celui de la page « Commandes » des options (un
  texte, ou une clé des fichiers de langue) ;
- **Touches** : **Ajouter une touche…** attend qu'on appuie sur la touche
  voulue (Échap annule) ; **Retirer la touche** enlève celle choisie ;
- **Manette** : les boutons et les axes (directions des sticks et de la
  croix, gâchettes) à cocher.

Une touche ou un bouton lié à plusieurs actions du jeu est écrit en rouge,
avec la liste des conflits sous le tableau. « Annuler » (`cancel`) ne sert
que dans les menus : il peut partager une touche avec une action du jeu.
Chaque changement est enregistré tout de suite dans le manifeste (section
`input`).

### Quêtes du jeu

**Jeu → Quêtes du jeu…** ouvre la liste des quêtes (`quests/*.json`) : ＋ en
crée une (son identifiant devient le nom du fichier), － la supprime. Pour la
quête choisie : titre et description (un texte, ou une clé des fichiers de
langue, avec sa traduction en dessous), puis la liste des étapes : ＋ ajoute
une étape après celle choisie, － la retire, ↑ et ↓ la déplacent ; un
double-clic modifie son texte. Chaque changement est enregistré tout de suite.
Les actions `quest_start`, `quest_step`, `quest_done` et les conditions
`quest_active`, `quest_done` se choisissent dans l'éditeur d'actions (LangEd,
ScreenEd, états de l'IA), avec la liste des quêtes du projet. Voir
[Journal de quêtes](moteur.md#journal-de-quetes).

### Vérifier le projet

**Jeu → Vérifier le projet** enregistre tout, puis cherche les références
cassées, qui sinon ne se verraient qu'en jeu :

- une porte (`cible`, action `goto`) vers une scène absente, ou un point
  d'arrivée qui n'existe pas dans la carte de cette scène ;
- une image, un son, une police, une carte ou un script introuvables (manifeste,
  composants, tilesets, menus) ;
- un dialogue inconnu (composant Dialogue, propriété `dialogue`, action
  `dialog`, `goto` d'un dialogue), un menu inconnu (`open_menu`), un effet de
  particules ou de météo inconnu ;
- une zone d'errance ou un chemin de ronde de l'IA introuvables dans les cartes
  de la scène, un état d'IA invalide ;
- une action ou une condition mal écrite (JSON invalide, réglage manquant), une
  entité, un objet de carte, un objet du jeu ou une quête qu'elle nomme et qui
  n'existe pas ;
- un objet du jeu ou une quête illisible ou mal formé (une quête sans titre,
  des étapes qui ne sont pas des textes) ;
- un graphe de nœuds illisible, un nœud invalide, un lien impossible, une
  boucle, ou un graphe lancé (action `graph`) absent ou sans l'événement voulu ;
- une erreur de syntaxe dans un script.

Ce sont des **erreurs**. Les **avertissements** signalent plutôt un oubli :
traduction manquante, état d'IA jamais atteint, branche de dialogue
impossible, nœud qu'aucun événement n'exécute, texte de menu qui ressemble à une clé inconnue.

Un double-clic sur un problème ouvre son fichier au bon endroit : l'entité
dans ScenEd (et l'état fautif dans le panneau des états de l'IA), l'objet
dans TileMapEd, le dialogue ou le texte dans LangEd, l'élément dans ScreenEd,
le nœud dans LogicEd, la ligne dans CodEd. **Vérifier de nouveau** relance la vérification après
correction. La même vérification existe en ligne de commande : `orvyx check`.

## ScenEd

Compose les scènes du jeu.

- **Hiérarchie** : l'arbre des entités. Par défaut, il les **groupe par
  sorte** : Monde (caméra, carte, camps, ambiance), Bâtiments, Unités,
  Ressources, Personnages, Objets, Autres ; bâtiments et unités par camp
  quand la scène en a plusieurs ; trois entités ou plus de même nom suivi
  d'un numéro (« Arbre 1 », « Arbre 2 »…) sont réunies, fermées
  (« Arbre ×120 »). L'œil d'un groupe montre ou cache tout le groupe ; clic
  droit sur un groupe : **Choisir tout le groupe**. Le bouton des calques
  de l'en-tête repasse à l'**ordre de la scène**, où l'on glisse-dépose
  pour changer le parent ou l'ordre. Un clic sur l'œil ou le cadenas masque
  ou verrouille une entité ; double-clic ou ++f2++ pour renommer ; clic
  droit pour ajouter un enfant, dupliquer, supprimer.
- **Vue** : la scène et ses entités (cartes, sprites, colliders, caméras). Outils
  Sélection, Déplacement, Défilement, Zoom ; grille, aimant, affichage des
  colliders, des caméras et des noms. Une entité animée (composant
  Animation) est dessinée par sa première image au repos, comme le jeu la
  montre, pas par sa planche entière. Une entité sans image (musique, météo,
  particules, groupe…) est un **badge** rond avec l'icône de son type ; des
  badges posés au même endroit se rangent côte à côte. Une caméra montre le
  cadre de sa vue, avec son badge dans le coin : elle ne cache plus le joueur
  qu'elle suit, et se choisit par son badge. Chaque nom est posé là où il ne
  chevauche ni un autre nom ni un badge ; **Vue → Afficher tous les noms**,
  décoché, ne montre que celui de l'entité survolée et de la sélection.

    ![La scène du village de la démo dans ScenEd](images/scened-village.png)
- **Inspecteur** : les composants de l'entité sélectionnée — Transform, Sprite,
  Corps rigide, Collider boîte ou cercle, Caméra, Script, Logic (un
  [graphe de nœuds](#logiced) branché sur l'entité), Source audio,
  Rendu de tilemap, Particules (bouton **Aperçu…** : l'effet animé, réglé
  avec des curseurs, voir [Particules](moteur.md#apercu)).
- **Projet** : les fichiers du projet. Double-clic sur une scène pour l'ouvrir ;
  glisser une image dans la vue pour créer une entité Sprite.
- **États de l'IA** (sous la vue) : la machine à états du composant Cerveau de
  l'entité sélectionnée, en nœuds (états, actions d'entrée et de sortie) et
  en liens (transitions), dans le même éditeur de graphes que
  [LogicEd](#logiced) (voir [États et transitions](moteur.md#etats-et-transitions)).

Toutes les modifications s'annulent (++ctrl+z++) et se rétablissent
(++ctrl+y++ ou ++ctrl+shift+z++), dans une seule liste pour toute la scène :
vue, hiérarchie, inspecteur et États de l'IA. Trois modifications faites dans
trois panneaux se défont dans l'ordre inverse, quel que soit le panneau où se
trouve le curseur, même dans un champ de saisie. Une modification continue
(glisser une entité ou un état, taper une valeur, régler un curseur) se défait
d'un coup. Le menu **Édition** et l'infobulle disent ce qui sera annulé
(« Annuler : Déplacer l'état Ronde ») ; la barre d'état confirme ce qui l'a été.

### Voir l'IA

Quand l'entité sélectionnée a un Cerveau, la vue dessine ce qu'elle fait :

| Dessin | Couleur | Quoi |
|---|---|---|
| cercle tireté | jaune | portée de vue (poursuite, fuite, test « voit le joueur ») |
| cercle pointillé | rouge | distance d'abandon d'une poursuite |
| zone en transparence | vert | zone d'errance (objet de carte) ; sans zone, cercle du rayon d'errance |
| points numérotés et reliés | accent | chemin de ronde, dans l'ordre (la ronde revient au premier) |
| cercle tiret-point | orange | distance d'une transition : « → Halte : joueur à moins de 40 px » |

Avec un état choisi dans le panneau « États de l'IA », seulement ce que fait
cet état ; sinon, tout ce que font ses états.

**En jeu** : pendant que le jeu lancé depuis l'éditeur (++f5++,
++shift+f5++) tourne sur la scène ouverte, l'état où se trouve chaque IA est
entouré d'un halo vert dans le panneau, avec « ● en jeu » : on voit le garde passer
de « Ronde » à « Halte » quand le héros l'approche. Le jeu écrit cet état
dans un fichier temporaire (variable `ORVYX_STATUS_FILE`) que l'éditeur relit ;
un jeu exporté ne l'écrit pas.

### Voir les tirs

Quand l'entité sélectionnée a un Tir (voir [Tirs et défilement](moteur.md#tirs-et-defilement)),
la vue dessine une flèche par projectile, partant du canon (départ des
tirs X et Y) : une salve en éventail se voit telle quelle. Un pointillé
prolonge la flèche du milieu jusqu'à la portée (vitesse × durée de vie).
Quand la direction tourne à chaque tir, les trois tirs suivants sont
dessinés de plus en plus pâles : la spirale se devine avant de lancer le
jeu.

La couleur dit qui les projectiles blessent : rouge le joueur, vert les
ennemis, orange tout le monde. L'étiquette résume le reste : quand l'entité
tire, la portée, « vise sa cible » (la flèche montre alors la direction
sans cible), la rotation.

**Scène → Lancer depuis cette scène** (++shift+f5++) lance le jeu directement
dans la scène affichée, sans menu titre : pratique pour essayer une pièce sans
traverser tout le jeu. La scène est d'abord enregistrée si elle a été
modifiée. ++f5++ lance toujours le jeu depuis son début.

### Console

Le panneau **Console**, en onglet à côté des états de l'IA, montre ce que
dit le jeu lancé avec ▶ : ses `print`, ses erreurs et son journal (niveau,
module, message). Les erreurs sont en rouge, les avertissements en orange ;
leur nombre s'affiche sur l'onglet (« Console (2) »). Le journal reste
lisible une fois le jeu fermé.

- La liste en haut à gauche choisit les niveaux montrés (tous, avertissements
  et erreurs, erreurs seulement) ; le champ à côté cherche dans les messages.
- **Effacer au lancement** (cochée par défaut) vide la console à chaque
  lancement ; décochée, les parties s'ajoutent. Le balai de l'en-tête la
  vide tout de suite.
- **Double-clic** sur un message qui cite un fichier : une erreur de script
  (sa trace Python), `scripts/coffre.py:12`… Le fichier s'ouvre à la bonne
  ligne : un script dans CodEd, une carte dans TileMapEd. Dans une trace, c'est
  la ligne du projet qui compte (le script fautif), pas celle du moteur.
- On y lit aussi les erreurs d'un script modifié pendant que le jeu tourne
  (l'ancienne version continue), et les avertissements des actions avec ce
  qui les a déclenchées : « Action (zone Puits) : action inconnue… »,
  « Changement de scène impossible (porte Sortie)… ».

La console ne fait que lire : elle n'envoie rien au jeu.

Quand la scène contient une **carte isométrique**, la vue la montre en
losanges et les entités se placent **en coordonnées de la carte** : une
entité a ses pieds sur sa position, ses colliders sont des losanges, la
grille suit les cases de la carte et l'aimant pose les entités au centre
d'une case. Les entités sont dessinées de l'arrière vers l'avant, comme en
jeu, et le cadre d'une caméra reste dans la carte, comme en jeu.

## TileMapEd

Dessine des cartes de tuiles au format Tiled (`.tmj`) : panneau **Calques**
(tuiles, objets, images), panneau **Tilesets** (images découpées en tuiles),
outils crayon, gomme, remplissage, sélection, pipette, tampon ; outils
d'objets (murs, portes, zones, points, objets tuiles) et panneau **Objet**
pour leurs propriétés. Voir le [tutoriel](../tutoriels/carte-de-tuiles.md).

### Cartes isométriques

**Nouvelle carte** propose l'orientation : **Orthogonale** (tuiles carrées),
**Isométrique** (tuiles en losanges, deux fois plus larges que hautes ;
celle du projet est proposée d'office) ou **Isométrique décalée** (voir plus
bas). Sur une carte isométrique, tout se
fait en losanges, comme dans Tiled : la grille, la case survolée, le
rectangle de sélection, le tampon, la gomme et le remplissage. Les tuiles
gardent leur taille et sont calées sur le bas de leur losange : un arbre de
64 × 96 dépasse vers le haut.

Les objets (murs, portes, zones, points) restent dans l'**espace de la
carte**, celui du jeu : une case y est un carré de « hauteur de tuile » de
côté. Un rectangle se dessine donc en losange, et l'aimant les cale sur les
cases. Les tuiles automatiques se peignent de même. La carte enregistrée
reste une carte Tiled ordinaire, qui se rouvre telle quelle dans Tiled.
**Exporter en PNG** donne toute la carte, les tuiles hautes de la première
rangée comprises.

**Isométrique décalée** (*staggered* de Tiled) : des losanges en quinconce,
une carte rectangulaire. Tout se fait aussi en losanges, mais les objets sont
en pixels de l'écran, comme dans Tiled : l'aimant les cale de demi-case en
demi-case. Une carte décalée faite dans Tiled (rangées ou colonnes décalées,
paires ou impaires) s'ouvre et s'enregistre telle quelle.

### Tuiles solides

Sous le panneau **Tilesets**, **Solide** rend la tuile choisie
infranchissable : il suffit de la peindre, sans mur à dessiner dessous dans
le calque « Collisions ». Le pourcentage règle son **emprise au sol** : 100 %
bloque toute la case (de l'eau, un bloc de pierre), moins un carré centré (le
tronc d'un arbre, 40 %). Les tuiles solides sont marquées d'un coin coloré
dans le jeu de tuiles ; sur la carte, leurs murs sont tracés en pointillés
(des losanges en isométrique). Annulable ; c'est la propriété de tuile
`solide` de Tiled, qui se règle aussi dans Tiled.

**Dessus** règle les **falaises et murs hauts** : de combien de pixels le
dessus de la tuile est dessiné au-dessus de sa case (un bloc de falaise de
44 px : 44). À l'écran, ce dessus cache le sol de derrière ; le moteur y
prolonge le mur, pour qu'aucune unité ne s'y tienne en ayant l'air de marcher
sur le plateau. Le prolongement va vers le haut de l'écran (le nord et l'ouest
en isométrique) et s'arrête contre une case voisine aussi haute : un plateau
fait de ces tuiles n'est prolongé que sur ses bords de derrière. La tuile
devient aussi solide. C'est la propriété de tuile `falaise` de Tiled.

### Surfaces

À côté, la liste **Surface** dit ce que la tuile choisie fait aux
véhicules d'une course : **Route** (rien), **Herbe** (plus lent), **Sable**
(plus lent, glisse un peu), **Boue** (bien plus lent), **Glace** (glisse).
Les tuiles qui ont une surface sont marquées d'un coin coloré en bas à
gauche. Annulable ; ce sont les propriétés de tuile `vitesse` (multiplie la
vitesse maximale) et `glisse` (0 à 1) de Tiled : réglées à la main dans
Tiled, la liste affiche **Personnalisée** et les garde. Ce que cela change
en jeu : voir [Course vue de dessus](moteur.md#course-vue-de-dessus).

### Estrades et escaliers

Clic droit sur un calque de tuiles, **Niveau…** : 0 pour le sol, 1 et plus
pour une **estrade** (chaque case peinte du calque est un sol à cette
hauteur) ; le niveau s'affiche à côté du nom du calque. Sous **Tilesets**,
**Escalier** fait de la tuile choisie un escalier, qui relie le niveau de
son calque à celui du dessus. Les deux sont annulables, et ce sont les
propriétés `niveau` (calque) et `escalier` (tuile) de Tiled. Ce que cela
change en jeu : voir [Estrades et escaliers](moteur.md#cartes-isometriques).

### Relief

Sur une carte isométrique, l'outil **Relief** (`H`, une montagne) modèle des
collines : il agit sur les **coins** des cases, et la pastille montre le
niveau du coin visé.

- clic : monte les coins sous le pinceau d'un niveau ; clic droit : les
  creuse ;
- Maj + clic : aplanit au niveau du premier coin touché (un plateau) ;
- Ctrl + clic : adoucit (chaque coin prend la moyenne de ses voisins).

En glissant, chaque coin n'est touché qu'une fois par coup de pinceau ; les
voisins suivent pour que la pente reste douce (un niveau au plus entre deux
coins voisins). Un coup de pinceau s'annule d'un bloc. TileMapEd et ScenEd
montrent le relief comme le jeu (tuiles du sol déformées et éclairées,
grille posée sur le sol). Ce que cela change en jeu : voir
[Relief](moteur.md#cartes-isometriques).

### Objets tuiles

L'outil **Objet tuile** (`J`) pose la tuile choisie dans **Tilesets** sur le
calque d'objets actif, librement, hors de la grille des calques de tuiles :
une maison, un rocher, un arbre de plusieurs tuiles. Avec l'aimant, le bas de
l'image se cale sur la case cliquée (son coin avant en isométrique) ; sans
lui (Ctrl), elle se pose au pixel près. On le sélectionne en cliquant sur son
image, on le déplace en le glissant ou avec les flèches.

Son **emprise au sol** est tracée en pointillés quand il est sélectionné :
c'est elle qui le trie avec les personnages en jeu, et qui fait son mur si sa
tuile est solide. En isométrique, elle fait par défaut autant de cases de côté
que l'image a de tuiles de large (une maison de 128 px : 2 × 2 cases) ; la
propriété d'objet `emprise` la donne à la main (`3x1`). Ce sont les objets
tuiles de Tiled, qui se rouvrent tels quels dans Tiled ; ScenEd les montre
aussi.

### Tuiles automatiques

Le panneau **Terrains** (onglet à côté de « Objet ») fait poser seules les
tuiles de bord et de coin : on peint un chemin, une rivière, et les
transitions avec l'herbe suivent.

1. Dessinez dans le jeu de tuiles un bloc de 4 × 4 tuiles du **modèle 16
   tuiles** : la tuile de la ligne *r*, colonne *c* du bloc a le terrain aux
   coins du masque 4*r* + *c* (1 haut gauche, 2 haut droit, 4 bas droit,
   8 bas gauche). La première tuile est tout fond, la dernière tout terrain.
   En isométrique, les coins sont les sommets du losange : haut gauche est
   celui du haut, haut droit celui de droite, bas droit celui du bas et bas
   gauche celui de gauche. Un projet isométrique a déjà deux terrains
   dans son sol, « Chemin » et « Eau » (avec une rive de sable) : passez
   directement à l'étape 4.
   Si vous agrandissez l'image du jeu de tuiles, TileMapEd voit les nouvelles
   tuiles à sa réouverture.
2. Choisissez la première tuile du bloc dans **Tilesets**, puis `+` dans
   **Terrains** : nommez l'ensemble (« Chemin »), le fond (« Herbe ») et le
   terrain (« Terre »).
3. Pour que le pinceau reconnaisse les tuiles déjà posées, choisissez un
   terrain, puis une tuile du jeu (l'herbe de la carte), et **Tuile choisie :
   tuile pleine de ce terrain**.
4. Cliquez sur un terrain : l'outil **Terrain** (`A`) le peint. Chaque case
   peinte et ses voisines prennent la tuile qui va ; les tuiles hors de
   l'ensemble (un pont, une autre tuile) ne sont pas touchées. Peindre le fond
   efface.

Un projet **Top-down** a déjà deux terrains du **modèle « bords »**, « Murs »
et « Eau » : une case de mur (ou d'eau) a ses quatre bords du terrain, ses
voisines un rebord du côté du mur (une rive du côté de l'eau). Peindre
« Murs » sur le sol fait un mur ou un pilier d'une case ; un couloir d'une
case reste un couloir. Le mur et l'eau pleins sont des tuiles solides. Le
bloc de ce modèle a la tuile de masque 4*r* + *c* (1 haut, 2 droite, 4 bas,
8 gauche) ; la fonction `orvyx.core.autotile.edge_template` en fait
l'ensemble.

Les ensembles sont enregistrés dans la carte au format de Tiled (*wang
sets*) : ceux faits dans Tiled (coins, bords, bords et coins) se peignent
aussi dans Orvyx, et la carte rouverte dans Tiled garde ses tuiles et ses
terrains.

## SpritEd

Dessine en pixel art : **Calques** (visibilité, opacité, ordre), **Images** de
l'animation (vitesse en images par seconde, pelure d'oignon), **Couleurs
favorites**, symétries, tramage, grille de tuiles pour les planches, aperçu
animé. Importe une planche PNG, découpée en images de l'animation : en
grille régulière (taille d'une image), ou en **figures détachées** quand
les images ne sont pas alignées (chaque groupe de pixels sur le fond,
transparent ou texturé comme de l'herbe, devient une image ; elles sont
rangées par ligne, pieds alignés, dans un nouveau sprite à enregistrer) ;
exporte en GIF ou en planche PNG. Image → **Faire des ruines…** fait la
ruine du bâtiment dessiné (le bas de ses murs, calciné, sur un sol brûlé,
avec des débris), de même taille, pour le réglage « Image des restes » du
composant Santé. Voir le
[tutoriel](../tutoriels/sprite-dans-une-scene.md).

### Animations

Le panneau **Animations** (onglet à côté de « Images ») fait les animations
d'une planche et les enregistre dans un fichier `.oanim`, que le composant
**Animation** d'une entité lit (champ « Planche »).

- **Planche** : l'image PNG, découpée en cases ; réglez la taille d'une
  **case**, la **marge** autour de la grille et l'**espacement** entre les
  cases. La grille se dessine sur la planche.
- **Animations** : `+` ajoute `idle`, puis `walk`, puis `attack` (les noms que
  le jeu joue : immobile, en marche, en attaque) ; renommez-les, cochez
  **En boucle** ou non (une attaque se joue une fois).
- **Directions** : choisissez **Bas**, **Gauche**, **Droite** ou **Haut**, puis
  cliquez les cases de la planche dans l'ordre : chacune devient une image de
  l'animation pour cette direction. Les images de **Toutes** servent aux
  directions qui n'ont pas les leurs. Les directions en gras ont leurs images.
- **Images** : chacune a sa **durée** (en millisecondes) ; **Pour toutes les
  images** donne la même durée à toute l'animation. Les flèches changent
  l'ordre, `−` retire l'image choisie.
- **Aperçu** : l'animation choisie joue dans la direction choisie.

Annuler / refaire (Ctrl+Z, Ctrl+Y) s'applique au panneau quand il a le focus.
Les boutons du titre créent, ouvrent et enregistrent le `.oanim` ; la planche
y est notée relativement au fichier : gardez-les ensemble.

## CodEd

Éditeur de code avec explorateur du projet, structure du fichier, complétion,
erreurs et définitions (pyright), formatage (ruff), recherche et remplacement.
Voir le [tutoriel](../tutoriels/coder-avec-coded.md).

Coloration et indentation selon le fichier :

| Fichier | Coloration | Entrée |
|---|---|---|
| Python (`.py`) | mots-clés, chaînes, fonctions, classes, commentaires… | garde l'indentation, un cran de plus après `:` ou une parenthèse ouvrante |
| JSON (`.json`) | clés, chaînes, nombres, `true` / `false` / `null` | un cran de plus après `{` ou `[` ; entre `{}`, l'accolade fermante passe sur sa ligne ; taper `}` ou `]` en début de ligne retire un cran |
| YAML (`.yml`, `.yaml`) | clés, valeurs, listes, commentaires, ancres et étiquettes | un cran de plus après une clé sans valeur (`nav:`), `|` ou `>` |
| Markdown (`.md`) | titres, gras, italique, code, liens, listes, citations | une liste continue (`- `, `1. ` → `2. `) ; Entrée sur un élément vide termine la liste |

En JSON et en YAML, un cran vaut celui du fichier (2 espaces par défaut) ;
ailleurs, celui du réglage **Taille des tabulations**. Un JSON qui ne se lit pas
est souligné en rouge à l'endroit de l'erreur (une virgule oubliée : à la fin
de l'élément qui la précède), avec le message dans la barre d'état.

### Images

Une image (`.png`, `.jpg`, `.gif`, `.bmp`, `.webp`…) ouverte depuis
l'explorateur s'affiche dans un onglet, en lecture seule, sur un damier qui
montre la transparence. Elle remplit d'abord la vue (une petite image est
agrandie en pixels nets : × 2, × 3…). La **molette** zoome autour du
pointeur, le **glisser** déplace l'image, le **double-clic** revient à
« remplir la vue ». La barre d'état donne sa taille et le zoom. Modifiée
ailleurs (dans SpritEd, par exemple), elle se met à jour toute seule. Pour
la retoucher, ouvrez-la dans SpritEd.

### Terminal

**Vue › Terminal** (``Ctrl+` ``, ou le bouton à droite de la barre d'outils) ouvre
en bas de CodEd un vrai terminal : votre shell, dans le dossier du projet,
avec l'environnement virtuel du projet activé s'il en a un (`.venv`, `venv`
ou `env`). Les programmes interactifs y marchent comme ailleurs : `python`,
`git log` et son pager, `pytest` et ses couleurs, `vim`…

- Le **+** de l'en-tête ouvre un autre terminal, dans un nouvel onglet ;
  `exit` ou la croix de l'onglet le ferme.
- **Ctrl+Maj+C** copie la sélection (faite à la souris ; double-clic : un
  mot), **Ctrl+Maj+V** colle. Les autres touches vont au programme :
  Ctrl+C l'interrompt, Ctrl+Z le suspend, Tab complète.
- La molette, la barre de défilement et **Maj+Page préc. / suiv.**
  remontent dans l'historique (5 000 lignes) ; taper ramène en bas.
- Agrandir ou rétrécir le panneau change la taille du terminal : le
  programme se redessine à la nouvelle largeur.

La police est celle du code (sa taille peut différer : réglage **Taille du
texte du terminal**), les couleurs celles du thème. Le réglage **Shell du
terminal** lance un autre programme que votre shell habituel. Le terminal a
besoin du paquet `pyte` (installé avec l'extra `orvyx[terminal]`) et d'un système POSIX (Linux,
macOS) ; sinon, le panneau dit ce qui manque. Les terminaux s'arrêtent avec
l'éditeur.

## LangEd

Les textes et les dialogues du jeu (`lang/*.json`), toutes les langues côte à
côte. Une colonne par langue ; la langue par défaut vient en premier.

- **Textes** : une ligne par clé (nom d'un personnage, texte d'un script).
  Double-cliquer sur une case pour la remplir, sur la clé pour la renommer.
- **Dialogues** : à gauche les dialogues (`garde`, `ancien`…). À droite, en
  haut, l'**arbre des étapes** du dialogue ; en bas, ses textes dans chaque
  langue, une ligne par texte, à traduire. Pour un dialogue sans choix,
  **Ajouter une réplique** (++ctrl+enter++) insère une ligne après celle choisie,
  dans toutes les langues.

### Dialogues à choix

La barre de l'arbre ajoute, après l'étape choisie (ou dans la branche ou le
choix choisi) :

| Bouton | Ajoute |
|---|---|
| Réplique | une réplique |
| Choix | une question et deux réponses ; ▸ **Ajouter un choix** en ajoute une |
| Condition (si / sinon) | un embranchement, avec ses branches **Alors** et **Sinon** |
| Actions | des actions sans réplique |

Monter, Descendre et Retirer agissent sur l'étape choisie. À droite, ses
réglages :

- **Texte** (dans la langue par défaut) et **Nom affiché** ;
- **Condition**, choisie dans une liste : toujours, variable vraie ou fausse
  (de la partie ou de ce personnage), comparaison (`pieces ≥ 10`), scène,
  zone, sauvegarde, ou autre condition écrite en JSON ;
- **Actions**, choisies dans la liste des actions du moteur
  (`set`, `add`, `goto`, `move`…), avec un champ par réglage ;
- **Fin du dialogue**, et **Puis le dialogue** (continuer par un autre).

Une étape qui ne peut jamais être atteinte (après une fin, ou dont la
condition est toujours fausse à cet endroit, comme « non vu » dans la branche
« vu ») est marquée d'une alerte, avec la raison en infobulle.

**Jouer le dialogue** (▶) le lit comme le jeu : on clique sur les choix, le
journal note les répliques, les choix et les actions. Les variables du jeu se
règlent dans le tableau ; `set`, `add` et `toggle` les changent, les autres
actions sont seulement notées. **Rejouer** repart du début en gardant les
variables : après un achat, un marchand qui « ne parle plus » n'affiche
plus rien. La liste en haut choisit la langue.

La structure est la même dans toutes les langues ; un nouveau texte est vide
dans les autres langues, et signalé comme traduction manquante.

**Afficher en graphe de nœuds** (bouton de la barre) montre le même dialogue
en nœuds, dans l'éditeur de graphes de [LogicEd](#logiced) : un nœud
**Début**, puis les répliques, les **Choix** (une sortie par réponse, vers un
nœud par réponse dont la sortie mène à ce qui suit), les **Conditions**
(sorties « vrai » et « faux ») et les **Actions** ; la sortie « puis » de
chaque étape mène à la suivante. Les nœuds se placent tout seuls. Un clic
choisit l'étape, qui se règle dans le même formulaire ; tirer une sortie vers
l'entrée d'une étape **déplace** cette étape à cet endroit (après une
réplique, au début d'une branche ou de la suite d'une réponse), dans toutes
les langues. Le fichier de langue ne change pas : la vue en arbre et la vue en
graphe sont deux façons de voir le même dialogue, et passer de l'une à
l'autre ne modifie rien.
- **Traductions manquantes** : une case vide alors qu'une autre langue a le
  texte est surlignée ; un dialogue incomplet a une icône d'alerte. La barre
  d'état les compte, et le bouton d'alerte n'affiche qu'elles. Dans la
  langue par défaut, une case vide n'est pas un manque : le jeu affiche la
  clé (« Ancien »).
- **Ajouter une langue** (++ctrl+n++) : son code (`es`, `pt-BR`…). Le fichier
  `lang/<code>.json` est créé et le manifeste mis à jour à l'enregistrement.

Chaque modification s'annule (++ctrl+z++). **Enregistrer** écrit tous les
fichiers ; **Relire les fichiers** reprend ceux du disque (modifiés à la main
ou par un autre outil). Le jeu lancé les relit seul (voir le
[moteur](moteur.md)).

## ScreenEd

Les menus du jeu (`menus/*.json`, voir [menus à soi](moteur.md#menus-a-soi)),
construits à la souris.

- **Menus** (à gauche) : ceux du projet, et ceux du moteur (titre, pause,
  options, marqués « moteur ») ; double-clic pour en ouvrir un. Enregistrer un
  menu du moteur crée le fichier du projet qui le remplace. **Nouveau menu**
  (++ctrl+n++) en crée un, par exemple `credits`.
- **Éléments** : la palette (texte, image, bouton, curseur, case à cocher,
  choix) ; double-clic pour ajouter un élément après celui choisi.
- **Zone de placement** : le menu à la résolution du jeu (fenêtre du projet),
  textes dans la langue par défaut. Un clic choisit un élément (sur le fond :
  le menu), glisser le déplace ; ++ctrl+1++ taille réelle, ++ctrl+0++ ajuster.
- **Inspecteur** (à droite) : texte, taille, couleurs, police ; l'**action**
  d'un bouton et la condition d'affichage, choisies dans des listes (comme
  dans les dialogues de LangEd) ; l'ancrage et la position. Sans élément
  choisi : le fond, la colonne et le style de tout le menu.
- **Ordre de navigation** : l'ordre dans lequel haut et bas parcourent les
  éléments en jeu ; les flèches le changent.
- La barre d'état compte les **problèmes** que le jeu signalerait (action
  inconnue, image sans fichier…) ; l'infobulle les détaille.

Toutes les modifications s'annulent (++ctrl+z++). **Aperçu dans le jeu**
(▶, ou ++shift+f5++ quand ScreenEd est affiché) enregistre le menu et lance le
jeu directement sur lui.

## LogicEd

La logique du jeu **en nœuds**, sans script : des graphes `logic/*.graph`,
construits à la souris. Un graphe se traduit en [actions](moteur.md#actions-sans-script) :
il fait exactement ce que ferait la même liste écrite à la main, et les deux
peuvent servir côte à côte. L'action `graph` lance un graphe depuis une zone,
un menu, un dialogue ou un script (voir [Graphes de nœuds](moteur.md#graphes-de-nuds)).

- **Graphes** (à gauche) : ceux du projet ; double-clic pour en ouvrir un.
  **Nouveau graphe** (++ctrl+n++) en crée un, avec un événement `start`.
- **Nœuds** : la palette, par catégorie (événements, déroulement, actions,
  conditions), avec une **recherche** (++ctrl+f++) ; ++enter++ ajoute le
  premier nœud trouvé, un double-clic celui choisi. Si un seul nœud est
  choisi, le nouveau se place à sa droite et se relie à sa première sortie
  libre : on enchaîne une suite d'actions au clavier. Un clic droit sur le
  fond ajoute un nœud à cet endroit.
- **Le graphe** : glisser un nœud le déplace ; tirer d'un port à un autre
  crée un lien. Les ports **triangles** sont l'ordre d'exécution (une sortie
  mène à un seul nœud), les **ronds** des conditions (vrai ou faux) qu'on
  relie au « si » d'un nœud Condition. Un lien entre deux sortes de ports
  différentes est refusé. Rectangle sur le fond ou ++ctrl++ + clic : sélection
  multiple ; molette : zoom ; bouton du milieu, ou ++space++ + glisser :
  déplacer la vue ; ++ctrl+0++ montre tout le graphe.
- **Cadres de commentaire** (++c++) : autour des nœuds choisis ; déplacer un
  cadre emmène les nœuds qu'il contient, son coin le redimensionne.
- **Inspecteur** (à droite) : les réglages du nœud choisi (événement ;
  action et réglages, avec les listes du projet comme dans
  LangEd ; condition ; durée ; nombre de sorties). Sans nœud choisi : les
  **problèmes** du graphe (double-clic : aller au nœud) et sa **traduction**
  en actions, événement par événement.
- Un nœud **invalide** (action inconnue, réglage manquant, boucle…) a un bord
  rouge et un ⚠ ; son infobulle dit pourquoi. Un nœud que rien n'exécute a un
  bord jaune. La [vérification du projet](#verifier-le-projet) lit aussi les
  graphes et ouvre le bon nœud.

++ctrl+c++, ++ctrl+x++, ++ctrl+v++ (au centre de la vue), ++ctrl+d++
(dupliquer), ++delete++ ; toutes les modifications s'annulent (++ctrl+z++).
Le presse-papiers contient du JSON : on peut coller des nœuds d'un graphe à
l'autre.

**Entrées et zones.** Un événement est d'une de ces sortes (inspecteur, ou
directement dans la palette) :

| Sorte | Nom dans le fichier | Se déclenche |
|---|---|---|
| Événement nommé | `start`, `ouvrir`… | `start` : au chargement de la scène ; sinon par l'action `graph` |
| Action appuyée / maintenue / relâchée | `pressed:dash`, `held:dash`, `released:dash` | quand le joueur appuie sur l'action d'entrée (liste des commandes du jeu) |
| Le joueur entre dans / sort d'une zone | `enter`, `exit`, `enter:Pont` | sans nom : la zone qui porte le graphe ; avec un nom : cette zone de la scène |

Un graphe se branche sur une entité avec le composant **Logic** de
l'inspecteur de ScenEd (ses événements d'entrée, de zone nommée et `start`),
ou sur une zone de TileMapEd avec la propriété **`graphe`** (ses événements
`enter` et `exit`), voir [Graphes de nœuds](moteur.md#graphes-de-nuds).

**Le jeu en direct.** Pendant que le jeu lancé par ++f5++ tourne, chaque nœud
qui s'exécute **s'allume** d'un halo qui s'efface en une seconde : on voit
le chemin suivi (la branche « vrai » ou « faux », l'attente…). Rien n'est
écrit dans le jeu exporté.

## Préférences

**Paramètres → Préférences**, par sections ; **Enregistrer** applique tout,
**Valeurs par défaut** remet celles de la section affichée. Une infobulle
explique les réglages qui le demandent.

- **Général** : dossier des projets, lanceur au démarrage ; **sauvegarde
  automatique** (désactivée par défaut) toutes les *N* minutes : les
  documents modifiés qui ont déjà un fichier sont enregistrés, sans aucun
  dialogue (un fichier « Sans titre » attend qu'on l'enregistre) ;
  **demander avant de supprimer** des entités et des calques (sinon, ces
  suppressions s'annulent avec Ctrl+Z) ; **chercher les mises à jour**
  (désactivé par défaut) : une fois par jour au plus, Orvyx demande à PyPI
  sa dernière version et annonce, une seule fois, une version plus récente
  avec la commande pour l'installer. Rien d'autre n'est envoyé.
- **Interface** : langue, thème, taille du texte, **échelle de
  l'interface** (automatique, ou de 100 % à 200 % pour un écran à haute
  densité ; appliquée au prochain lancement — la variable
  d'environnement `QT_SCALE_FACTOR`, si elle est définie, l'emporte).
- **Lancer le jeu** : **avant de lancer**, tout enregistrer (par défaut),
  demander, ou ne rien enregistrer — le jeu lit les fichiers ; **vérifier le
  projet** d'abord (s'il y a une erreur, les problèmes s'affichent au lieu du
  jeu) ; **montrer la console** au lancement ; **taille de la fenêtre du
  jeu** (× 1 à × 4) : la fenêtre est agrandie, les pixels restent nets, le
  jeu garde sa taille.
- **ScenEd** : grille (affichage, pas, couleur), aimant, colliders, caméras,
  tous les noms — les mêmes que les boutons de sa barre d'outils, gardés
  d'une session à l'autre —, fond autour de la scène.
- **TileMapEd** : taille des tuiles d'une nouvelle carte, grille et sa
  couleur, objets calés sur la grille, outil au démarrage, **opacité des
  autres calques** (le calque qu'on modifie ressort).
- **SpritEd** : taille d'un nouveau sprite, zoom à l'ouverture (remplir la
  vue, ou × 1 à × 16), grille des pixels et sa couleur, damier de
  transparence (taille, couleurs), nombre de couleurs favorites (10 à 40).
- **CodEd** : police et taille, tabulations, numéros de ligne, coloration,
  retour à la ligne, espaces et tabulations visibles, **colonne de la
  règle** (0 : aucune), **formatage du Python à l'enregistrement** (ruff),
  **analyse du Python** (pyright : complétion, erreurs, définitions ; à
  couper sur une petite machine), shell et taille du texte du terminal.

- **Raccourcis clavier** : voir [Raccourcis clavier](raccourcis.md).

Le **zoom à la molette** (Général) règle la vitesse du zoom de ScenEd et de
TileMapEd. Une couleur « Auto » suit le thème.

## Thèmes et langue

Quatorze thèmes (Dracula, Nord, Monokai, One Dark, GitHub, Catppuccin…) : tout
l'éditeur les suit, vues de dessin comprises. L'interface existe en anglais,
français, allemand, espagnol et italien (Paramètres → Langue) ; le changement
s'applique sans redémarrer. Au premier lancement, l'éditeur prend la langue du
système si elle fait partie de celles-ci, sinon l'anglais.
