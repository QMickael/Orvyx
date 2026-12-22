# Changelog

Les changements notables d'Orvyx, de la plus récente version à la plus
ancienne. Format inspiré de [Keep a Changelog](https://keepachangelog.com/fr/1.1.0/) ;
numéros de version selon [SemVer](https://semver.org/lang/fr/) (avant la 1.0,
une version mineure peut changer les formats ou l'API).

## [0.2.0] — non publiée

Première version publiée sur PyPI. Les versions 0.1.x n'ont été envoyées que
sur TestPyPI.

### Moteur

- Moteur réécrit sur **pyglet 3** (préversion `3.0.dev13`) et **pymunk 7**,
  organisé en managers (rendu, monde, physique, entrées, animation, caméra,
  dialogues, menus, IA, vagues, énigmes…).
- Cartes Tiled : orthogonales, **isométriques** (tri des entités par
  profondeur, objets tuiles triés par leur emprise, décor qui s'estompe
  devant le joueur, estrades et escaliers, déplacement à la souris) et
  **décalées** (staggered) ; tuiles automatiques ; rotation des cartes, des
  tuiles et des objets ; objets de carte (zones, points, portes).
- Physique et collisions, plateformes traversables et mobiles, saut et
  gravité, pièges, points de reprise, objets à ramasser.
- Combat : dégâts au contact, attaque du héros, enchaînements, garde, mort et
  défaite, arènes et vagues d'ennemis, barre de vie au HUD, écrasement des
  ennemis.
- **Modèles d'entités** (`prefabs/*.entity`, enregistrés depuis la
  hiérarchie de ScenEd, posés par glisser-déposer) ; action `spawn` et
  composant **Générateur** (cadence, nombre, limite à l'écran, départ avec
  la scène, à l'écran ou par action, actions quand tous sont partis).
- **Tower defense** : portée et choix de la cible du Tir, actions au bout
  du chemin d'une plateforme mobile, entités cliquables, emplacements et
  tours (menu de construction, amélioration, revente), vagues de
  générateurs ; modèle de projet « Tower defense » et démo « Les Remparts ».
- **Course vue de dessus** : Contrôle du joueur en mode « Véhicule »
  (accélérer, freiner, reculer, tourner, déraper), surfaces des tuiles
  (herbe, sable, boue, glace) réglées dans TileMapEd ; passages de course
  à franchir dans l'ordre, tours, chronos et meilleur tour (composants
  Passage de course et Course, action `race`, test `race_finished`) ;
  compte à rebours au départ, adversaires (composant Pilote de course),
  place du joueur ; modèle de projet « Course » (`orvyx init --template
  racing`) et démo « Grand Prix ».
- **Score et meilleurs scores** : points des ennemis vaincus (réglage Points
  de la Santé), actions `score` et `record_score`, table des 10 meilleurs
  scores gardée dans le dossier du joueur (enregistrée à la défaite et à la
  victoire), variables `meilleur_score`, `nouveau_record` et `classement`,
  menu `scores` et bouton « Meilleurs scores » du menu titre, tests
  `has_scores` et `new_record` ; record dans le HUD du modèle Shoot'em up et
  « Nouveau record ! » dans les démos « Escadrille » et « Baston ! ».
- **Effets** passagers : ralenti, hâte, poison, régénération, étourdissement
  (composant Effet infligé au contact, aux coups et aux tirs, actions
  `effect` et `cure`, test `has_effect`, teinte de l'entité) ; tour de givre
  dans le modèle Tower defense et la démo « Les Remparts ».
- **Manette** : branchée ou débranchée en jeu (pause), gâchettes dosées pour
  la conduite, vibrations (quand le joueur est touché, action `rumble`, case
  dans les options, test `controller`), boutons montrés et changés dans
  Options → Commandes, entités cliquables choisies au stick quand il n'y a
  pas de joueur à diriger.
- **Plein écran agrandi** : l'image du jeu est agrandie du plus grand
  entier qui la fait tenir dans l'écran (×2 en 960×540 sur un écran de
  1440 pixels de haut) ; lancé directement en plein écran, le jeu ne
  change plus la résolution de l'écran.
- Souris de nouveau reçue sous X11 : pyglet 3.0.dev13 demandait clics et
  mouvements en XInput2 pour les stylets, ce qui coupait la souris
  ordinaire (impossible de sélectionner les unités de la démo de stratégie).
- Fenêtre agrandie (×2, ×3…) passée en plein écran depuis les Options :
  l'image, l'interface (minicarte, panneaux) et la souris restent d'accord
  (avant, le monde était dessiné réduit et décalé, et les clics tombaient à
  côté des unités).
- **Sauvegarder une partie de stratégie** : les unités et bâtiments nés en
  cours de partie, les réserves, chantiers, files de formation, gisements,
  travail des ouvriers et ordres des unités, l'IA des camps, le brouillard
  déjà vu et la vue reviennent à la reprise. Sauvegardes en version 3 : un
  manager garde son état avec `export_state` / `import_state`.
- **Stratégie sur une carte isométrique** : brouillard de guerre en
  losanges, minicarte en losange (clic, clic droit et cadre de la vue
  projetés).
- **Stratégie : carte, modèle et démo** : minicarte (clic pour y aller,
  clic droit pour y envoyer les unités) et brouillard de guerre, cochés sur
  la caméra ; fermes (un bâtiment qui est aussi un gisement de son camp) ;
  modèle de projet Stratégie et démo « Deux Rives » (deux cartes, jusqu'à
  deux adversaires).
- **Stratégie : adversaires menés par l'ordinateur** : sur le composant
  Camp, une difficulté (facile, normal, difficile) ; l'IA récolte, forme
  ses ouvriers, construit maisons, casernes et dépôts, forme son armée,
  défend son camp et attaque par vagues de plus en plus grosses.
- **Stratégie : économie et production** : ressources (nourriture, bois, or,
  pierre), gisements, ouvriers qui récoltent et construisent, bâtiments qui
  bloquent le passage, logent, reçoivent les ressources et forment des
  unités en file, panneau de commandes au bas de l'écran, point de
  ralliement, population maximale ; composants Bâtiment, Ouvrier, Gisement
  et Camp.
- **Stratégie en temps réel**, camps et commandement : composant Unité
  (camp, vitesse, vue), cible « Les autres camps » des attaques, tirs et
  dégâts au contact ; sélection au clic et au rectangle (Maj pour ajouter),
  groupes (Ctrl + chiffre), ordres au clic droit (aller en carré en
  contournant les murs, attaquer), riposte des unités au repos, barres de
  vie ; vue libre de la caméra (flèches, stick, bords de l'écran) ; fin de
  partie quand un camp n'a plus rien (test `camp_defeated`), action
  `send_units`.
- **Shoot'em up** : composant Tir (projectiles en éventail, visés, en
  spirale ; à la touche, seul ou par action ; des centaines à l'écran),
  défilement automatique de la caméra et actions à la fin du défilement,
  joueur tenu dans l'écran, ennemis qui attendent la vue, actions `fire`,
  `shooter` (améliorations, gardées d'un niveau à l'autre) et `scroll`.
- IA : comportements prêts (patrouille, poursuite, fuite…), machine à états,
  recherche de chemin.
- Dialogues à choix, conditions et actions sans script, journal de quêtes,
  inventaire, boutique et monnaie, coffres, portes verrouillées,
  interrupteurs, blocs à pousser.
- Menus déclaratifs (titre, pause, options, défaite, victoire), commandes
  réglables au clavier et à la manette, réglages du joueur gardés.
- Caméra avec amorti et secousses, transitions de scène, fond en parallaxe,
  particules réglables, météo, sons, langues du jeu.
- Sauvegarde de partie, scripts Python rechargés à chaud, console de
  débogage, rendu et captures sans écran.
- **Éclairage et effets d'écran** : composant Ambiance (lumière ambiante,
  halo des lampes, vignettage, saturation, contraste, luminosité, teinte) et
  composant Lumière (couleur, portée, vacillement), lampes posées sur la
  carte (propriété `lumiere`), nuit qui tombe par script (`self.ambience`).
- **Pixel art généré par le code** (`orvyx.core.pixelart`,
  `orvyx.core.pixel_people`) : dégradés à teinte décalée, ombrage, tramage,
  bruit, contours, volumes isométriques, police de titre, personnages
  animés ; les images du modèle isométrique en sont refaites.
- Images de tous les modèles de projet refaites dans ce style
  (`platformer_art`, `topdown_art`, `shmup_art`, `race_art`, `rts_art`,
  `td_art`) : ciel et collines à l'échelle des tuiles, dalles et murs vus en
  plongée, roche à cristaux et nébuleuses, vibreurs au bord des circuits et
  variante d'hiver (`winter`), rives de sable, chemins bordés d'herbe ;
  combattants de profil et petits personnages de 16 × 16
  (`pixel_people`) ; torche murale qui éclaire (`make_torch`).
- Particules : `hauteur` d'un émetteur de carte (le haut d'une cheminée) ;
  en isométrique, la fumée monte droit à l'écran.
- La minicarte se cache sous les écrans opaques (menu titre).
- Isométrique : réglage **Pieds au-dessus du bas de l'image** du Sprite
  (`foot`) pour poser un bâtiment sur le centre de son emprise au sol (jeu,
  fantôme de construction et ScenEd) ; barres de vie de la stratégie
  au-dessus des images, et non plus sur les coins du losange.
- Rendu `linear` : plus de liseré sombre au bord des images détourées ni de
  joints entre les tuiles isométriques au zoom non entier (les pixels
  transparents prennent la couleur de leur voisin au chargement).
- Vue libre (stratégie) : la **molette** zoome et dézoome autour du point
  sous la souris, de la moitié au double du zoom de la caméra.
- **Mort animée** : clip `death` de l'Animation (« Images de mort », joué une
  fois) ; le corps reste quelques secondes à sa place (« Les restes
  restent », réglage de la Santé, 4 s par défaut), puis s'efface.
- **Ruines** : « Image des restes » de la Santé, posée comme le Sprite à la
  place de l'entité détruite (un bâtiment), le même temps.
- **Relief des cartes isométriques** (`orvyx.core.relief`) : une hauteur par
  coin de case (propriétés de carte `relief` et `relief_step`, lisibles dans
  Tiled). Les tuiles du sol posées sur une pente sont déformées et éclairées
  selon la pente (versant au soleil plus clair, l'autre plus sombre), les
  arbres et murs montent avec le sol, comme les personnages, leurs ombres,
  le brouillard et les lumières ; un clic vise le sol vu sous la souris.
  Frapper d'au moins un niveau plus haut fait 1,25 fois les dégâts, d'en bas
  0,75 fois ; on ne bâtit pas sur une pente de plus d'un demi-niveau.
- TileMapEd : outil **Relief** (`H`) : clic pour monter un coin, clic droit
  pour le creuser, Maj pour aplanir, Ctrl pour adoucir ; les voisins suivent
  en pente douce, un coup de pinceau s'annule d'un bloc. TileMapEd et ScenEd
  montrent le relief comme le jeu.
- Au premier lancement, l'éditeur prend la langue du système (si elle est
  proposée, sinon l'anglais) ; « Valeurs par défaut » y ramène aussi.
- L'éditeur est traduit en allemand, espagnol et italien (Paramètres →
  Langue) ; les menus, options et noms des touches que le moteur affiche dans
  les jeux aussi.
- ScenEd : le menu « Ajouter un composant » est rangé par thème (Affichage,
  Effets visuels et lumière, Physique, Contrôle et logique, Combat, Objets et
  énigmes, Stratégie, Tower defense, Course, Son), un sous-menu chacun ; un
  thème dont tous les composants sont déjà sur l'entité est grisé.
- Aperçu des shaders dans ScenEd (bouton **Aperçu…** des composants Shader et
  Shader d'écran) : animé, suit les réglages de l'inspecteur, relit le
  fichier dès qu'il change, affiche l'erreur de compilation avec sa ligne.
- Fermer un aperçu (particules ou shader) ne fait plus planter l'éditeur si
  l'inspecteur est détruit juste après.
- Shaders du projet : un fichier `.glsl` (une fonction `effect`) branché sur
  un sprite (composant **Shader**) ou sur tout l'écran (**Shader d'écran**) ;
  ses `uniform` deviennent des réglages dans l'inspecteur de ScenEd (libellé,
  bornes, défaut lus dans le commentaire), rechargement à chaud en jeu,
  erreurs de compilation dans le journal avec la ligne du fichier, sans
  arrêter le jeu.
- Les erreurs de compilation des shaders d'Orvyx (pyglet les fait dériver de
  `BaseException`) sont bien rattrapées : sprites sans effets, simple fondu.
- Effets d'écran (composant Ambiance) : bloom, aberration chromatique, gros
  pixels, écran cathodique, grain de film, ondulation de chaleur, en passes de
  shader après l'éclairage ; l'interface reste nette.
- Styles de transition entre scènes, dessinés par shader : fondu,
  dissolution, balayage, iris, losange, stores (manifeste, porte
  `style_transition`, action `goto` et `fade_style`), vérifiés par Vérifier.
- Effets visuels des sprites : un shader commun à toutes les images du monde
  (`orvyx.runtime.visual_fx`). Flash quand une entité est touchée, corps qui
  se défont en grains ; composant **Effets visuels** (`VisualFx`) : contour,
  ondulation au vent, couleur de camp. `Drawable.set_effects`,
  `RenderManager.drawable_of`. Les arbres de la démo de stratégie ondulent.
- Falaises et murs hauts gérés par le moteur : la propriété de tuile `falaise`
  (réglage **Dessus** de TileMapEd, en pixels) prolonge le mur d'une tuile
  solide sous son dessus dessiné plus haut (vers le nord et l'ouest en
  isométrique, le nord en orthogonal), jusqu'à une case voisine aussi haute.
  Plus besoin de murs dessinés à la main derrière les plateaux.
- TileMapEd : affichage d'une grande carte isométrique environ 5 fois plus
  rapide (géométrie, chemins d'images et relief gardés d'une image à l'autre).
- Unités : un ordre donné sur un mur plus large que la recherche de base (le
  milieu d'un plateau, d'un lac) les mène au bord libre le plus proche, au
  lieu de ne rien faire.
- ScenEd : la Hiérarchie groupe les entités par sorte (monde, bâtiments,
  unités, ressources, personnages, objets), par camp, et réunit les séries
  numérotées (« Arbre ×120 ») ; l'œil d'un groupe le montre ou le cache ;
  un bouton de l'en-tête rend l'ordre de la scène (glisser-déposer).
- Barre de gauche : bouton **Compiler le jeu** sous **Lancer le jeu**.
- Action `difficulty` : le niveau de l'ordinateur choisi dans un menu
  (avant `new_game`), pour la partie et les suivantes.
- IA de stratégie : son port reste de son côté de l'eau même quand les
  poissons touchent l'autre rive (le chemin droit de sa base au port ne
  passe pas l'eau ; sinon, les bancs suivants) : sur la démo, il était chez
  le joueur, et ses ouvriers s'y faisaient tuer.
- Économie : `deposits_around`, les gisements autour d'un point, du plus
  proche au plus loin.
- IA de stratégie : elle pose un port de son côté de l'eau face aux
  poissons et forme deux bateaux de pêche ; ses récolteurs suivent ce
  qu'elle veut acheter (l'or d'une technologie) et se rééquilibrent ; son
  armée s'arrête à la taille de la prochaine attaque, au-delà elle épargne.
- Port : la rive se vérifie sur l'emprise même du bâtiment (avec un écart
  autour, une place était acceptée puis refusée à la pose).
- TileMapEd : case « Eau » pour la tuile choisie (les bateaux y naviguent),
  annulable, marquée d'un coin bleu dans le jeu de tuiles.
- Bateaux : un bateau formé sort du côté de l'eau du port (il restait à
  terre quand l'eau était au nord).
- Bruitages synthétisés par le code (`orvyx.core.sfx` : hache, pioche,
  cueillette, éclaboussure, marteau, épées, arc, catapulte, cor, soin), en
  WAV. Sons de l'Attaque (quand elle touche), du Gisement (récolte), de
  l'Ouvrier (construction) et du Soigneur ; `sound.play_at(chemin, x, y)` ne
  joue que ce que le joueur voit, sans répétitions rapprochées. Le modèle
  Stratégie écrit et branche tous ces sons.
- Stratégie : alerte « Vous êtes attaqué ! » (son « Alerte » du Camp,
  message sous la barre des ressources, signal rouge sur la minicarte,
  événement `camp.attacked`), pas plus d'une fois toutes les 12 s au même
  endroit.
- Effets : poussière des chantiers (« Effet de la construction » de
  l'Ouvrier), bâtiments qui flambent sous la moitié de leur vie et ruines
  qui fument (« Brûle » du Bâtiment), traînée des projectiles (« Traînée » du
  Tir : flèches enflammées des tours, fumée des boulets). Un émetteur de
  particules peut prendre la profondeur d'un autre point (`front`).
- Brouillard de guerre aux bords adoucis : chaque case se fond dans ses
  voisines.
- Stratégie : IA plus vivante — vagues d'attaque à intervalle régulier,
  raids sur les ouvriers, surveillance de sa base (rappel de l'armée si la
  menace est sérieuse), plusieurs sortes de bâtiments militaires selon la
  difficulté, recherche de technologies.
- Stratégie : formations face à la marche (au contact devant, tireurs
  derrière) ; Ctrl + clic droit pour avancer en attaquant ; une touche par
  bouton du panneau (E, R, T…) ; barre de formation au-dessus des bâtiments.
- Stratégie : bilan de fin de partie (variables stat_*), montré par les
  menus de victoire et de défaite du modèle.
- Stratégie : bateaux. Tuiles d'eau (propriété « eau ») ; une Unité qui
  navigue n'y va que là (grille de chemin à part) ; port posé sur la rive ;
  poissons (gisement dans l'eau) pêchés par les bateaux seuls. Le modèle
  Stratégie a un port, le bateau de pêche, la galère et des poissons dans
  un lac agrandi.
- Stratégie : technologies (composant Technology), recherchées par un
  bâtiment comme il forme une unité ; leurs effets (« Attack.amount+2 »)
  changent les entités du camp, présentes et à venir. Le modèle Stratégie a
  une forge et cinq technologies. Un ouvrier construit jusqu'à 12 bâtiments.
- Modèle Stratégie isométrique : la barre de vie d'un bâtiment se pose juste
  au-dessus de son image (le vide du haut est retiré).
- Tir : dégâts de zone (« Rayon des dégâts de zone ») et dégâts multipliés
  contre les bâtiments (« Dégâts aux bâtiments »). Le modèle Stratégie a un
  atelier de siège qui forme des catapultes.
- Stratégie : soigneurs (composant Healer) ; ils soignent les unités
  blessées de leur camp, d'eux-mêmes ou sur un clic droit. Le modèle
  Stratégie a une église qui forme des moines.
- Stratégie : remparts et portes. Un bâtiment « Posé en ligne » (un mur) se
  pose en tirant la souris, les ouvriers vont de morceau en morceau ; une
  « Porte » ne laisse passer que son camp ; une armée sans chemin attaque le
  rempart. Le modèle Stratégie a une palissade et une porte (vue de dessus
  et isométrique). Un ouvrier construit jusqu'à 10 bâtiments.
- Minicarte plus petite dans une petite fenêtre (elle n'en couvre plus le
  quart).
- Nouveau projet : le modèle Stratégie existe en vue isométrique (carte en
  losanges, bâtiments, unités et gisements dessinés en isométrique, rendu
  lissé).
- Stratégie : les distances de l'IA (recherche des ressources, dépôt, place
  des bâtiments) suivent la taille des cases de la carte ; sur une grande
  carte, l'IA trouve de nouveau où bâtir.
- Stratégie isométrique : une unité, un bâtiment ou une ressource se
  choisissent en cliquant sur leur image (la plus en avant si plusieurs se
  recouvrent), et non plus sur leur petite emprise au sol ; l'ellipse de
  sélection est sous les pieds, comme l'ombre.
- Au lancement, le jeu écrit le nombre d'entités de la scène, et non plus
  leur liste (plus de 500 noms sur une grande carte).
- Ombre des personnages à la largeur de leur silhouette, et non de la case
  de leur planche ; cachée avec l'unité par le brouillard.
- Nouveaux projets en rendu pixel art (`nearest`) par défaut.

### Éditeur

- SpritEd : Image → « Faire des ruines… » fait la ruine d'un bâtiment à
  partir de son image (pour « Image des restes » du composant Santé). Les
  bâtiments du modèle Stratégie isométrique laissent la leur.
- SpritEd : « Importer une planche » découpe aussi une planche dont les
  images ne sont pas sur une grille (figures détachées, même sur un fond
  texturé), et les range en planche régulière, pieds alignés.
- ScenEd fluide sur une grande scène (500 entités, carte isométrique) :
  20 fois plus rapide à dessiner. Les étiquettes ne sont placées que pour
  les entités à l'écran, rangées dans une grille au lieu d'être comparées
  toutes entre elles ; les entités hors de la vue ne sont plus dessinées ;
  la date des images n'est plus relue sur le disque à chaque dessin (elle
  l'est en revenant sur la vue).
- TileMapEd et SpritEd ne montrent plus les fichiers d'un autre projet :
  en ouvrant un autre jeu, la carte, l'image et les animations qui n'en
  font pas partie sont fermées (après proposition de les enregistrer), et
  la session suivante ne rouvre que celles du projet ouvert.
- Un projet rangé dans le dossier d'un autre (un exemple copié dans une
  démo) n'est plus pris pour une partie de celui-ci : ScenEd ne rouvre plus
  sa scène, sans ses images, dans l'autre projet. Et « Copier et ouvrir… »
  un exemple, « Nouveau jeu » et « Importer un jeu » ne proposent plus de
  dossier à l'intérieur du projet ouvert, mais celui qui le contient.
- Sept éditeurs : **ScenEd**, **TileMapEd**, **SpritEd**, **CodEd**, et les
  nouveaux **LangEd** (textes et dialogues), **ScreenEd** (menus et HUD) et
  **LogicEd** (graphes de nœuds pour les entrées, les zones, les dialogues
  et l'IA).
- Design System commun (thèmes, composants, icônes), réglages, sessions,
  projets récents, lanceur de projets, commandes et raccourcis.
- ScenEd : cartes visibles et vue isométrique, étiquettes lisibles, IA
  visible, tirs visibles (directions, salve, portée), annulation commune,
  listes de choix au lieu de noms tapés, aperçu des particules ; les entités animées sont dessinées par leur première
  image.
- TileMapEd : objets, tuiles automatiques (terrains de 16 tuiles), cartes
  isométriques et décalées.
- SpritEd : planches de sprites, éditeur d'animations (`.oanim`).
- CodEd : JSON, YAML et Markdown, terminal intégré (extra `terminal`),
  **images** ouvertes en lecture seule (zoom, damier, rechargées quand le
  fichier change).
- **Préférences** refaites d'après le schéma des réglages, par sections :
  sauvegarde automatique, confirmation des suppressions, avant de lancer le
  jeu (enregistrer, vérifier, console, taille de la fenêtre) ; grille,
  aimant et affichage de ScenEd ; outil et opacité des autres calques de
  TileMapEd ; nouveau sprite, zoom, grille et damier de SpritEd ; retour à
  la ligne, règle, formatage, pyright et terminal de CodEd ; vitesse du
  zoom à la molette ; échelle de l'interface (HiDPI).
- **Raccourcis clavier modifiables** (Préférences › Raccourcis clavier),
  conflits signalés.
- Recherche des mises à jour sur PyPI, désactivée par défaut.
- **Vérifier le projet** (et `orvyx check`) : références, images, sons,
  dialogues, menus, actions, scripts.
- Lancer le jeu sur une scène choisie ; compiler un exécutable.
- L'inspecteur propose tous les composants du moteur (Tir, Vague d'ennemis,
  Coffre, Porte verrouillée, Interrupteur, Bloc poussable n'y étaient pas).

### Exemples

- Sept jeux livrés dans le paquet, faits sans script de jeu : **Hop Hop**
  (plateforme), **Baston !** (beat'em up), **Escadrille** (shoot'em up),
  **Les Remparts** (tower defense), **Grand Prix** (course), **Le Donjon**
  (vue de dessus) et **Le Village** (isométrique). Lanceur →
  **Exemples**, ou `orvyx example`.
- **Les huit exemples redessinés**, chacun avec son menu titre illustré et
  son ambiance : **Le Village** (soirée aux fenêtres éclairées, cheminées
  qui fument, intérieur à la chandelle), **Hop Hop** (plein jour),
  **Le Donjon** (dans le noir, torches et lanterne du héros), **Baston !**
  (rue de nuit, lampadaires, vitrines et néons), **Escadrille** (nébuleuses,
  réacteurs qui éclairent), **Grand Prix** (soleil au Parc, neige sur le Lac
  gelé), **Deux Rives** et **Les Remparts** (fin d'après-midi).
- Modèles de projet Platformer, Top-down, **Shoot'em up** et **Tower
  defense** jouables (`orvyx init --template shmup`, `--template
  tower-defense`).

### Ligne de commande et paquet

- Nouvelles commandes `orvyx check`, `orvyx example`, `orvyx --version` ;
  `orvyx run --scene` ; commande `orvyx-editor`.
- Extras `terminal`, `build`, `docs` et `dev` ; dépendances bornées.
- Documentation sur [my-game-engine-with-python.readthedocs.io](https://my-game-engine-with-python.readthedocs.io/fr/latest/), en
  français, anglais, allemand, espagnol et italien (sélecteur de langue en
  haut de page ; les captures d'écran et les docstrings de l'API restent en
  français). README dans les cinq langues.

## [0.1.7] et précédentes

Versions alpha internes, envoyées sur TestPyPI : éditeur à quatre onglets
(ScenEd, TileMapEd, SpritEd, CodEd) et premier moteur.

[0.2.0]: https://pypi.org/project/orvyx/0.2.0/
[0.1.7]: https://test.pypi.org/project/orvyx/0.1.7/
