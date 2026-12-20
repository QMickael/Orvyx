# Le moteur de jeu

« Lancer le jeu » (F5) ouvre le projet dans une fenêtre pyglet. « Lancer depuis cette
scène » (Maj+F5, dans ScenEd) l'ouvre directement dans la scène affichée, sans
menu titre ; `orvyx run PROJET --scene scenes/maison.scene` fait de même.

Le moteur lit ce que les éditeurs ont produit : il n'y a rien à programmer pour voir un
personnage marcher, parler ou passer une porte. Cette page dit ce qu'il lit
et où le régler.

## Qui est qui

| Rôle | Comment le moteur le reconnaît (ScenEd) |
|---|---|
| Joueur | composant « Contrôle du joueur », ou étiquette `joueur` / `player` |
| PNJ | étiquette `pnj` / `npc`, ou composant « Cerveau » sans étiquette d'ennemi |
| Ennemi | étiquette `ennemi` / `enemy` |
| Objet | entité avec un Sprite, sans rôle ci-dessus (coffre, décor) |

Le joueur se déplace avec les flèches, ZQSD, WASD ou une manette, à la vitesse
de son « Contrôle du joueur ». Une « Animation » l'anime ; une « Caméra »
principale le suit.

### Jeu de plateforme

Quand le projet active la **gravité** (lanceur ou **Jeu → Paramètres du
jeu**) et que le joueur a un « Corps rigide » non statique, il se pilote
comme dans un jeu de plateforme : les flèches ne règlent que sa course, la
gravité le fait tomber, et l'action `jump` (Espace, A) le fait sauter. Dans
son « Contrôle du joueur » :

- **Hauteur du saut** : en pixels (72 par défaut), quelle que soit la gravité ;
- **Sauts en l'air** : 1 pour un double saut, 0 par défaut.

Le saut est indulgent, comme dans la plupart des jeux du genre : il part
encore un dixième de seconde après avoir quitté un bord, et une pression juste
avant d'atterrir saute dès l'atterrissage. Relâcher la touche pendant la
montée donne un saut plus court. Le sol est tout ce sur quoi il est posé :
murs de la carte (calque de collisions) et autres corps. Donner au joueur un
« Frottement » nul évite qu'il reste collé aux murs.

L'animation joue `jump` à la montée et `fall` à la chute, si la planche les
a (sinon `walk` ou `idle`).

**Écraser un ennemi** : le joueur qui retombe sur un ennemi doté d'une Santé
lui retire **Dégâts en retombant sur un ennemi** points (1 par défaut) et
rebondit, sans être blessé par ses dégâts au contact. À 0, l'ennemi le
blesse comme d'habitude. Le moteur publie `health.stomp` (joueur, ennemi).

Les murs dont la carte dit `traversable` sont des plateformes qu'on traverse
par-dessous (voir [Murs, zones et portes](#murs-zones-et-portes-tilemaped)).

### Plateformes mobiles

Le composant **Plateforme mobile** fait aller et venir une entité seule, sans
script :

- **Chemin** : un polygone de la carte (ses sommets dans l'ordre), ou des
  points nommés « Trajet 1 », « Trajet 2 »… (le champ vaut alors « Trajet »),
  comme la ronde des IA. Elle part de sa position et va au premier point ;
- sans chemin, **Distance X** et **Distance Y** : elle va de sa position à
  cette distance, puis revient ;
- **Vitesse** en pixels par seconde, **Pause** à chaque bout ;
- **Au bout** : revenir par le même chemin, repartir du début, s'arrêter ou
  disparaître ;
- **Actions au bout du chemin** : exécutées une fois arrivée pour de bon
  (s'arrêter, disparaître) ; un ennemi de tower defense y fait perdre une vie.

Avec un collider (« Boîte de collision », sans « Corps rigide » ou avec un
corps statique), c'est un mur qui bouge : le joueur posé dessus est emmené,
qu'elle aille de côté, monte ou descende. Ses sous-entités (son image) la
suivent. La [vérification du projet](editeur.md#verifier-le-projet) signale
un chemin introuvable dans les cartes.

### La démo « Hop Hop »

Orvyx est livré avec une démo de plateforme, dans le dossier
`orvyx/examples/platformer` du paquet installé : trois niveaux, un menu
titre, un HUD qui compte les pièces (`menus/hud.json`) et un écran de
victoire (`menus/victory.json`). On y trouve tout ce qui précède : saut,
planches traversables, plateformes mobiles (dont un ascenseur), pics, vide,
drapeaux de reprise, limaces qu'on écrase, pièces et cœurs. Ouvrez-la dans
l'éditeur pour voir comment elle est faite, ou copiez-la pour partir d'elle.

Ses niveaux sont décrits en texte, avec les briques du modèle **Platformer**
(module `orvyx.core.platformer_template`) : un caractère par case (`#` sol,
`=` planche, `^` pics, `o` pièce, `E` limace, `M` plateforme mobile,
`C` drapeau, `D` porte, `P` départ). La même fonction écrit le premier
niveau d'un nouveau projet Platformer.

## Animations

Le composant **Animation** choisit l'image affichée d'une entité selon ce
qu'elle fait (`idle` immobile, `walk` en marche, `attack` en attaque, `jump`
et `fall` en l'air dans un [jeu de plateforme](#jeu-de-plateforme), `death`
joué une fois par son corps quand elle meurt, voir [Mourir](#mourir)) et la
direction où elle regarde (`down`, `left`, `right`, `up`). Le joueur et les
entités pilotées par l'IA le font d'eux-mêmes. Sa **planche** est :

- un fichier `.oanim`, fait dans le panneau **Animations** de SpritEd :
  découpe libre, images et durée de chacune par direction, boucle ou non ;
- ou une image découpée en **colonnes** × **lignes** (une ligne par
  direction), avec la liste des colonnes de chaque animation et une cadence en
  images par seconde.

**Huit directions** : une planche peut aussi avoir les diagonales
`down_left`, `down_right`, `up_left` et `up_right` (dans « Directions des
lignes », par exemple `down,down_left,left,up_left,up,up_right,right,down_right`).
En marche, la direction vient alors du déplacement **à l'écran** : la
diagonale si la planche l'a, sinon la plus proche des quatre. À l'arrêt,
l'image garde la direction de son dernier pas.

## Caméra

La caméra principale (composant **Caméra** coché « Caméra principale »,
souvent placée sous le joueur) donne la vue du jeu : son zoom, sa couleur de
fond, et la façon dont elle suit le joueur :

| Réglage | Effet |
|---|---|
| Amorti du suivi (s) | la vue rejoint le joueur en douceur : en ce temps-là, elle fait environ les deux tiers du chemin (0,15 s par défaut ; 0 : elle colle au joueur) |
| Largeur et hauteur de la zone morte | rectangle au centre de la vue, en pixels du monde, où le joueur bouge sans que la vue le suive (0 : aucune) ; ScenEd le dessine en pointillés dans le cadre de la caméra |
| Secousse quand le joueur est touché (px) | la vue tremble un quart de seconde à chaque coup reçu (3 par défaut ; 0 : jamais) |
| Défilement automatique X et Y (px/s) | la vue avance seule à cette vitesse, sans suivre personne, jusqu'au bord de la carte (shoot'em up, voir [Tirs et défilement](#tirs-et-defilement)) ; 0 : elle suit son entité |
| Vue libre (flèches, bords de l'écran) | la vue ne suit personne : les flèches, le stick, et la souris posée au bord de la fenêtre la déplacent (jeu de stratégie, voir [Stratégie en temps réel](#strategie-en-temps-reel)) |
| Vitesse de la vue libre | en pixels de l'écran par seconde (480 par défaut) ; en vue libre, la **molette** zoome et dézoome autour du point sous la souris, de la moitié au double du zoom réglé |
| Minicarte | une petite carte du monde en haut à droite (jeu de stratégie, voir [Carte et brouillard](#carte-et-brouillard)) |
| Brouillard de guerre | ce que les unités et bâtiments du joueur ne voient pas est caché (voir [Carte et brouillard](#carte-et-brouillard)) |

La vue ne sort jamais de la carte : au bord, elle s'arrête, et repart dès que
le joueur revient vers le centre. Une carte plus petite que la vue est
centrée. À l'arrivée par une porte et à la reprise d'une partie, la vue se
place d'un coup sur le joueur, pendant que l'écran est noir (voir
[Transitions de scène](#transitions-de-scene)).

L'action `{"action": "camera_shake", "intensity": 6, "duration": 0.4}` fait
trembler la vue (`intensity` en pixels, 4 par défaut ; `duration` en
secondes, 0,3 par défaut) : une explosion, un éboulement… Un script peut
aussi appeler `self.engine.camera.shake(6, 0.4)`.

### Fond en parallaxe

Une entité avec un composant **Parallaxe** est un calque d'image qui défile
moins vite que le monde quand la caméra bouge : un ciel fixe, des montagnes
lentes, des collines un peu plus rapides. Le modèle de projet **Platformer**
en a deux : un ciel avec des nuages, et des collines.

| Réglage | Effet |
|---|---|
| Image | l'image du calque (PNG, JPEG) ; sa taille est multipliée par l'échelle du Transform |
| Défilement horizontal / vertical | part du déplacement de la caméra que le calque suit : 0, il reste fixe à l'écran (un ciel) ; 0,5, il va deux fois moins vite que le monde ; 1, comme le monde ; plus de 1, plus vite (un premier plan) |
| Répéter horizontalement / verticalement | l'image se répète pour couvrir toute la vue, sans fente entre deux copies |
| Décalage X / Y | décale le calque par rapport à la position de l'entité |
| Dérive (px/s) | défilement continu, même quand la caméra ne bouge pas : des nuages qui passent (la dérive s'arrête quand le jeu est en pause) |
| Profondeur | ordre des calques : plus grande, plus loin derrière |
| Devant la scène | le calque passe devant les personnages (du feuillage au premier plan) ; sinon, il est derrière la carte |
| Opacité | de 0 à 1 |

**Placement** : quand la vue montre le coin haut-gauche du niveau, le calque
est là où l'entité est posée dans ScenEd (le coin haut-gauche de l'image à la
position de l'entité) ; ensuite, il glisse avec la caméra selon son facteur.
ScenEd montre les calques dans la scène, comme au départ du jeu quand la vue
est centrée sur la scène ; déplacer la vue les fait glisser comme en jeu.

![Le ciel et les collines du modèle Platformer dans ScenEd](images/parallaxe-scened.png)

## Comportements des PNJ et des ennemis

Le composant **Cerveau** (*Brain*) fait agir une entité sans script. On choisit
son comportement dans l'inspecteur :

| Comportement | Ce qu'elle fait |
|---|---|
| Rester immobile | rien |
| Errer | va vers un point au hasard de sa **zone d'errance** (un objet de la carte, nommé dans le champ), sinon d'un cercle de **rayon d'errance** autour de son poste ; s'arrête **Pause** secondes, recommence |
| Faire une ronde | suit le **chemin de ronde** : un polygone de la carte (ses sommets dans l'ordre), ou des points nommés « Ronde 1 », « Ronde 2 »… (le champ vaut alors « Ronde ») ; pause à chaque point |
| Aller-retour | marche droit devant elle (vers la droite, ou la gauche si elle regarde à gauche) et fait demi-tour contre un mur, une autre entité ou, dans un jeu de plateforme, au bord du vide |
| Poursuivre le joueur | quand elle le voit (à moins de **Portée de vue**, sans mur entre eux), court vers lui ; abandonne quand il est à plus de **Abandonne au-delà** |
| Fuir le joueur | quand elle le voit, s'enfuit jusqu'à **Abandonne au-delà** |
| Retourner au poste | revient à sa position de départ et y reste |

**Au calme** dit ce que fait une entité qui poursuit ou fuit quand le joueur
n'est pas en vue : rester immobile, errer, faire sa ronde, aller et venir ou
retourner au poste.
Elle marche à **Vitesse** et court à **Vitesse de course** (pixels par seconde).
**Miroir vers la gauche** retourne son image quand elle va vers la gauche
(image dessinée tournée vers la droite).

Les murs sont contournés de deux façons :

- **Recherche de chemin** : quand un mur coupe la ligne droite vers son but
  (le joueur qu'elle poursuit, son poste, le prochain point de sa ronde ou
  de son errance), l'entité calcule un chemin qui en fait le tour (un A\*
  sur une grille tirée des murs des cartes). **Case de recherche de chemin**
  règle la taille des cases (8 pixels par défaut) : plus petite, l'entité
  passe dans des couloirs plus étroits, mais le calcul est plus long ; 0 la
  désactive. Une case n'est libre que si le collider de l'entité y tient sans
  toucher de mur. Le chemin est recalculé quand le joueur s'éloigne de plus
  de deux cases du but.
- **Évitement** : à chaque pas, l'entité regarde devant elle et prend la
  direction libre la plus proche de celle qu'elle voulait. C'est ainsi
  qu'elle passe à côté des autres entités, et ce qu'elle fait quand aucun
  chemin n'existe (le joueur est enfermé, par exemple).

Avec un « Corps rigide » et un collider, la physique l'arrête aussi contre les
murs, comme le joueur. Pendant un dialogue avec elle, elle s'arrête.

**Dans un jeu de plateforme** (gravité du projet, « Corps rigide » non
statique), l'entité tombe et reste au sol : elle ne vise que la position
horizontale de son but (le joueur, son poste, un point de sa ronde), sans
recherche de chemin, et s'arrête contre un mur. **Demi-tour au bord du vide**
(coché par défaut) l'arrête au bord d'une plateforme au lieu de la laisser
tomber ; « Aller-retour » y fait demi-tour, comme les ennemis qui arpentent
une plateforme.

Pour voir ce que pense chaque IA, lancer le jeu avec la variable
d'environnement `ORVYX_DEBUG=ai` : son état est écrit au-dessus d'elle et le
chemin qu'elle suit est tracé en points bleus.

Dans la démo, le loup de la forêt (« Tanière du loup ») erre, poursuit le
héros qui approche, et abandonne quand il s'éloigne.

### États et transitions

Un Cerveau peut aussi passer d'un comportement à l'autre : c'est une
**machine à états**, qu'on dessine dans le panneau **États de l'IA** de ScenEd
(sous la vue, quand l'entité choisie a un Cerveau ; **Vue → États de l'IA** le
rouvre). Le graphe est celui de [LogicEd](editeur.md#logiced) : un nœud par
état, ses actions d'entrée et de sortie en nœuds sous lui, ses transitions en
liens (molette : zoom ; bouton du milieu ou ++space++ : déplacer la vue).

- **＋ État** ajoute un état ; chacun a un **nom** et un **comportement** (ceux
  du tableau ci-dessus). Ses réglages (vitesse, portée de vue, chemin de
  ronde…) sont ceux du composant tant qu'on les laisse vides.
  **Regarder le joueur** : immobile, il se tourne vers le joueur qu'il voit.
- L'état marqué ▶ est celui de départ (bouton ▶ : l'état choisi le devient).
- Une **transition** mène d'un état à un autre quand sa condition est vraie :
  tirer le **+** d'un état vers l'entrée d'un autre la crée, ou **＋** sous la
  liste des transitions ; tirer la sortie d'une transition (« → Halte ») vers
  un autre état la redirige ; un clic sur un lien la choisit. La condition se choisit dans une liste : le joueur est proche ou
  loin (pixels), il est en vue, la vie de l'entité passe sous un pourcentage,
  un temps passé dans l'état (secondes), un événement publié (par exemple
  `dialog.ended`, la fin d'un dialogue avec elle), une variable de jeu ou du
  personnage… Les transitions sont essayées dans l'ordre de la liste.
- **À l'entrée** et **À la sortie** : des actions (les mêmes que les zones et
  les dialogues, voir [Actions sans script](#actions-sans-script)), par exemple
  jouer un son ou changer une variable. Elles s'enchaînent en nœuds sous
  l'état ; un clic sur l'une la choisit dans la liste, où elle se règle.

Un état qu'aucune transition n'atteint a un bord jaune et est signalé
au-dessus du graphe. Tout s'annule (++ctrl+z++).

**Vue → Afficher l'état des IA en jeu** : le jeu lancé depuis l'éditeur écrit
au-dessus de chaque entité l'état où elle est (ou, sans états, ce qu'elle fait).

Dans la démo, le **garde du pont** reste à son poste tant qu'on n'a pas la
permission de l'ancien ; une fois écarté, il fait sa ronde sur la route du
village (points « Ronde du garde 1 », « 2 », « 3 » de la carte), s'arrête et se
tourne vers le héros qui l'approche — on peut lui parler — puis reprend sa ronde
quand le héros s'éloigne. Ses trois états :

| État | Comportement | Transition |
|---|---|---|
| ▶ Au poste | Rester immobile, regarder le joueur | vers Ronde quand sa variable `ecarte` est vraie |
| Ronde | Faire une ronde (« Ronde du garde ») | vers Halte quand le joueur est à moins de 40 px |
| Halte | Rester immobile, regarder le joueur | vers Ronde quand le joueur est à plus de 56 px |

Dans le fichier de la scène, ce sont les propriétés `states` et `start` du
composant :

```json
{"start": "Ronde", "states": [
  {"name": "Ronde", "behaviour": "patrol", "path": "Ronde du garde",
   "transitions": [{"to": "Halte", "when": {"check": "player_near", "distance": 40}}]},
  {"name": "Halte", "behaviour": "idle", "look": true,
   "enter": [{"action": "sound", "path": "assets/sounds/halte.wav"}],
   "transitions": [{"to": "Ronde", "when": {"check": "player_far", "distance": 56}}]}]}
```

## Vie et dégâts

Une entité a de la vie avec le composant **Santé** (`Health` : vie actuelle
et maximum ; la barre du joueur est en haut à gauche de l'écran). Elle en perd
au contact d'une entité qui a le composant **Dégâts au contact** (`Damage`) :

| Réglage | Défaut | Effet |
|---|---|---|
| Dégâts (`amount`) | 1 | points de vie retirés à chaque coup |
| Blesse (`target`) | le joueur | `player`, `enemies` (entités au tag `ennemi`) ou `all` |
| Portée (`reach`) | 10 px | écart maximum entre les deux colliders |
| Recharge (`cooldown`) | 1 s | au plus un coup par recharge, pour chaque victime |
| Recul (`knockback`) | 140 px/s | la victime est repoussée (il lui faut un `RigidBody`) ; les murs l'arrêtent |

Après un coup, la victime est **invulnérable** un court moment (réglage
« Invulnérable après un coup » de sa Santé, 0,6 s par défaut) et **clignote**
(« Clignote quand touché »). À 0, elle est morte : elle ne prend plus de coups
et ne blesse plus personne.

Sans composant : les actions `damage` et `heal` (voir
[Actions sans script](#actions-sans-script)), par exemple une source qui
soigne dans la propriété `action` d'une zone :

```json
[{"action": "heal"}, {"action": "sound", "path": "assets/sounds/confirm.wav"}]
```

### Attaquer

Le composant **Attaque** (`Attack`) frappe une boîte devant l'entité, dans
la direction où elle regarde : **Portée devant** (14 px par défaut) sur
**Largeur** (16 px), en partant du bord de son collider. Le joueur attaque
avec **J** ou **C** au clavier, le bouton **X** de la manette (action
d'entrée `attack`) ; pas pendant un dialogue. Chaque cible touchée (réglage
**Blesse** : les ennemis par défaut) perd **Dégâts** points et recule ; une
gerbe de particules (**Effet**, étincelles par défaut) marque le coup.
**Recharge** (0,4 s) sépare deux attaques. Si l'Animation de l'entité a des
**Images d'attaque**, elles se jouent pendant le coup.

Pour un jeu de combat (beat'em up), quelques réglages en plus :

- **Étourdit pendant** (0,2 s) : la cible touchée ne bouge ni n'attaque, et
  joue ses **Images sonné** si elle en a ;
- **Armement** : le coup part après ce temps (les images d'attaque se jouent
  déjà) ; un coup reçu entre-temps l'annule. Utile pour qu'on voie venir les
  coups d'un ennemi ;
- **Coups dans une suite** : des attaques enchaînées sans attendre forment
  une suite (2e coup, 3e coup : **Images du 2e coup**, **du 3e coup**). Les
  premiers coups repoussent à peine, pour que la cible reste à portée ; le
  dernier ajoute **Dégâts en plus du dernier coup** et repousse deux fois
  plus loin ;
- **Tremblement à l'impact** : la caméra tremble de ces pixels quand le coup
  touche.

Une entité **Imperturbable** (réglage de sa Vie, pour un boss) n'est ni
sonnée ni interrompue dans son armement par les coups, et recule à peine :
il faut parer ses coups (la garde) au lieu de les empêcher.

**Un ennemi qui frappe** : donnez-lui une Attaque qui blesse le joueur et un
Cerveau qui le poursuit. Au lieu de lui courir dessus, il se place à côté de
lui, à sa hauteur, le regarde et frappe à chaque fin de recharge. L'action
**Attaquer** (`attack`) fait frapper une entité depuis un état du Cerveau
ou un graphe.

**La garde** : cochez **Peut se mettre en garde** dans le Contrôle du
joueur. En tenant **V**, **H** ou le bouton **RB** (action d'entrée
`guard`), il s'arrête (**Images de la garde**) et les coups qui viennent de
devant ne le blessent pas : il recule seulement un peu.

**Gauche ou droite seulement** : une entité dont la planche n'a que les
directions `right,left` (ou dont le Cerveau retourne l'image) ne regarde
que de côté ; monter ou descendre ne la tourne pas. C'est le cas des
personnages d'un beat'em up, qui se déplacent sur un sol vu de biais.

### Mourir

À 0, l'entité est morte : elle ne prend plus de coups et ne blesse plus.
Ce que règle sa Santé :

- **Effet à la mort** : une gerbe de particules (poussière par défaut) ;
- **Actions à la mort** : des [actions](#actions-sans-script) (`"self"` :
  l'entité morte), par exemple compter les loups chassés :
  `{"action": "add", "var": "loups_chasses"}` ;
- **Disparaît à la mort** (coché par défaut) : elle quitte le jeu ; elle
  revient quand on recharge la scène.
- **Image des restes** : une image laissée à sa place, posée comme son
  Sprite (même échelle, mêmes pieds) : la ruine d'un bâtiment détruit.
  Faites-la de la même largeur et avec le même bas que l'image du
  bâtiment : SpritEd la fait pour vous (Image → **Faire des ruines…**) ;
- **Les restes restent (s)** (4 par défaut) : la durée de ces restes. Sans
  image de restes, si son [Animation](#animations) a des **Images de
  mort**, c'est son corps qui reste : il joue la mort une seule fois (la
  dernière image reste, couchée par exemple). Dans les deux cas, ils
  s'effacent pendant la dernière seconde. L'entité, elle, a déjà quitté le
  jeu : corps et ruines ne se sélectionnent pas, ne bloquent pas le
  passage, et le brouillard les cache comme l'entité qu'ils étaient. 0 :
  rien ne reste.

Si son Cerveau a un état nommé « Mort » (ou « dead »), elle y passe au lieu
de disparaître. Le joueur, lui, reste : le [menu de défaite](#menus) s'ouvre.

Un script s'en sert aussi : `engine.health.hit(entité, 2)`,
`engine.health.heal(entité)`, `engine.health.attack(entité)`,
`engine.remove_entity(entité)`. Le moteur publie `health.hit` (entité, points
perdus, source), `health.healed` (entité, points rendus), `health.dead`
(entité, source), `health.attack` (attaquant, entités touchées) et
`entity.removed` (entité). La condition `{"check": "health_below", "percent":
30}` lit cette vie : un loup blessé peut passer dans un état « Fuite » de son
Cerveau.

### Effets

Un **effet** dure quelques secondes sur une entité (le joueur, un ennemi) :

| Effet | Ce qu'il fait | Force par défaut |
|---|---|---|
| `slow` (ralenti) | vitesse multipliée par 1 − force | 0,5 |
| `haste` (hâte) | vitesse multipliée par 1 + force | 0,5 |
| `poison` | perd « force » points de vie par seconde | 1 |
| `regen` (régénération) | regagne « force » points de vie par seconde | 1 |
| `stun` (étourdi) | ne bouge ni n'attaque | — |

La vitesse compte pour le joueur, les personnages et les ennemis, ceux qui
suivent un chemin (un tower defense) et les véhicules. Le poison ne rend pas
invulnérable et peut tuer. Un effet repris est prolongé (la plus longue
durée et la plus grande force l'emportent). Un boss **imperturbable**
n'est pas étourdi. L'entité prend une teinte (bleue au ralenti, verte
empoisonnée…), puis retrouve la sienne.

On donne un effet :

- **en blessant** : le composant **Effet infligé** (`Afflict` : effet,
  durée, force — 0 pour celle par défaut —, chance de 0 à 1) le donne à qui
  l'entité blesse, au contact (Dégâts au contact), par ses coups (Attaque)
  ou ses projectiles (Tir). Une araignée empoisonne, une tour de givre
  ralentit, un marteau étourdit ;
- par l'action **`effect`** (`{"action": "effect", "kind": "haste",
  "duration": 5}`, sur le joueur par défaut, `entity` pour une autre) : une
  potion de vitesse, une source qui régénère. **`cure`** retire un effet
  (`kind`), ou tous : un antidote ;
- par un script : `engine.effects.apply(entité, "poison", 3)`,
  `engine.effects.cure(entité)`, `engine.effects.has(entité, "slow")`.

Le test `{"check": "has_effect", "kind": "poison"}` dit si le joueur (ou
`entity`) a l'effet ; sans `kind`, s'il en a un. Le moteur publie
`effect.started` et `effect.ended` (entité, effet). Effets inconnus dans une
action : signalés par la [vérification du projet](editeur.md#verifier-le-projet).

### Score et meilleurs scores

Le **score** est la variable de partie `score` (`{score}` dans un HUD) :

- une entité vaincue rapporte les **Points** de sa Santé (0 par défaut ;
  le joueur ne rapporte rien) ;
- l'action `score` en ajoute (`{"action": "score", "points": 50}`, ou en
  retire avec un nombre négatif, sans descendre sous 0) ; `add` sur la
  variable marche aussi ;
- un script : `engine.score.add(50)`.

La **table des meilleurs scores** garde les 10 meilleurs, avec leur date,
dans `scores.json`, dans le dossier du joueur (à côté de ses
[réglages](#menus)) : elle survit à une nouvelle partie et à la relance du
jeu. Le score y entre tout seul quand le menu `defeat` ou `victory`
s'ouvre (si le jeu a une variable `score`), ou par l'action `record_score`
(`board` : une table par mode de jeu, `main` par défaut). Une même partie
n'entre qu'une fois.

Variables tenues à jour, pour le HUD et les menus :

- `meilleur_score` : le meilleur de la table, ou le score en cours dès qu'il
  le dépasse (« HI-SCORE » des jeux d'arcade) ;
- `nouveau_record` : vrai si le dernier score enregistré bat la table
  (test `new_record`) ;
- `classement` : sa place dans la table (0 : il n'y est pas entré).

Le menu de défaite du moteur montre « Score : … » et « Nouveau record ! »
quand il y a lieu. Le menu `scores` montre la table (le dernier score
enregistré en couleur) ; le menu titre du moteur y mène par « Meilleurs
scores » dès qu'elle n'est pas vide (test `has_scores`). Un script lit la
table avec `engine.score.table()` et `engine.score.best()`, et la vide avec
`engine.score.clear()`. Le moteur publie `score.changed` (score) et
`score.recorded` (score, place, table).

### Arènes et vagues d'ennemis

Dans un beat'em up, le joueur avance jusqu'à ce qu'une bande l'arrête :
l'écran se bloque, des ennemis arrivent par vagues, et on repart quand ils
sont tous à terre. Pour le faire sans script :

1. Dans la carte, tracez une zone avec la propriété `arene` (ou `arena`)
   cochée : l'**arène**. Facultatif : la propriété `fin` (ou `on_clear`),
   des actions en JSON à faire quand elle s'ouvre (une flèche « GO », un
   son, une variable).
2. Donnez aux ennemis de l'arène le composant **Vague d'ennemis** (`Wave`) :
   **Zone de l'arène** (son nom), **Vague** (1, 2, 3…), **Délai après le
   début de la vague**, et d'où il **Arrive** : à sa place, ou par le bord
   gauche ou droit de l'écran (à sa hauteur).

Ces ennemis n'entrent pas dans le jeu au chargement de la scène. Quand le
joueur entre dans l'arène (et que la vue y tient tout entière, pour que la
caméra ne saute pas), elle se ferme : la caméra ne sort plus de l'arène, des
murs invisibles retiennent tout le monde entre ses bords, et la première
vague arrive. Quand ses ennemis sont tous vaincus, la vague suivante arrive ;
après la dernière, l'arène s'ouvre. Les ennemis vaincus pour de bon ne
reviennent pas : une arène vidée ne se ferme plus. Événements :
`arena.started`, `wave.started` (arène, numéro), `wave.spawned` (entité),
`arena.cleared`. La [vérification du projet](editeur.md#verifier-le-projet)
signale une arène introuvable.

Pour la **vie d'un boss**, ajoutez au HUD (`menus/hud.json`) un élément
`bar` qui porte son nom : il n'apparaît qu'avec lui (voir
[Menus à soi](#menus-a-soi)). Pour un **score**, les actions à la mort d'un
ennemi suffisent : `{"action": "add", "var": "score", "value": 100}`, et
`{score}` dans un texte du HUD.

Les images des entités sont triées par profondeur : celle qui est plus bas
à l'écran passe devant. Une image **Au sol** (réglage du Sprite : une dalle,
un tapis, une flaque) est dessinée sous toutes les autres, juste au-dessus
de la carte.

Un script peut aussi faire entrer une entité en cours de partie :
`engine.add_entity(entité)` (un renfort, un projectile). Elle est prise en
charge comme celles de la scène : image et animation, corps, Cerveau, vie,
dégâts, attaque, tir, objet à ramasser, plateforme mobile, graphe, script,
particules.

### La démo « Baston ! »

Orvyx est livré avec une démo de beat'em up, dans le dossier
`orvyx/examples/brawler` du paquet installé : une rue, trois arènes et leurs
vagues, trois sortes d'ennemis et un boss. Tout y est fait avec les
composants du moteur, sans script :

- le héros : Contrôle du joueur avec la garde, Attaque en suite de trois
  coups, Vie, une caméra qui le suit ;
- le **Voyou** arme ses coups (on peut l'interrompre) ; le **Rapide** a un
  Cerveau à deux états : il recule quand on le touche (`health.hit`), puis
  revient (minuteur) ; le **Boss** est imperturbable et passe en « Furie »
  sous la moitié de sa vie (`health_below`), plus vite, en faisant trembler
  l'écran ;
- les arènes et les vagues (composant Vague d'ennemis), le score (actions à
  la mort), « GO → » quand une arène s'ouvre (une variable, et la condition
  `if` d'un texte du HUD), la vie du boss au HUD (élément `bar`).

Ses images sont dessinées par l'outil `tools/examples/brawler.py` du dépôt,
qui écrit aussi la carte et la scène.

### Modèles d'entités et générateurs

Un **modèle d'entité** est une entité réutilisable, enregistrée seule dans
un fichier `prefabs/<nom>.entity`, avec ses composants et ses sous-entités.
Dans ScenEd, clic droit sur une entité de la hiérarchie → **Enregistrer
comme modèle d'entité…**. Un modèle glissé depuis le panneau Projet dans la
vue (ou double-cliqué) y pose une copie : une entité ordinaire, qui ne suit
plus le modèle ensuite.

Pendant le jeu, on fait apparaître des copies d'un modèle :

- avec l'action `spawn` : `{"action": "spawn", "prefab": "prefabs/gobelin.entity", "at": "Porte"}`
  (à un objet de carte ou à une entité, `self` par défaut, décalée de `x`
  et `y`) ;
- avec un **Générateur** (`Spawner`), posé là où les copies doivent
  apparaître :

| Réglage | Effet |
|---|---|
| Modèle d'entité | le modèle à copier |
| Démarre | **avec la scène**, **quand il est à l'écran**, ou **seulement avec l'action `spawner`** |
| Vague | 0 : il part selon « Démarre » ; 1, 2, 3… : il part avec cette vague (voir [Tower defense](#tower-defense)) |
| Combien | nombre de copies (0 : sans fin) |
| Temps entre deux, le premier après | la cadence, et le délai avant la première copie |
| Au plus en même temps | le générateur attend qu'une copie parte avant d'en faire une autre (0 : sans limite) |
| Dispersion au hasard | les copies apparaissent jusqu'à ce nombre de pixels de lui |
| Actions quand tous sont partis | quand il a tout fait apparaître et que toutes ses copies ont quitté le jeu (vaincues, ramassées…) : ouvrir une porte, lancer la vague suivante |

Une copie a tout ce qu'a le modèle : un ennemi avec une **Plateforme
mobile** sur un chemin le suit depuis le générateur, un Tir tire, un script
démarre. Les copies ne sont pas enregistrées dans la scène. Événements :
`entity.spawned` (copie, générateur), `spawner.done` (générateur). Un
script : `self.engine.spawns.spawn("prefabs/gobelin.entity", x, y)`.

### Tower defense

Les briques d'un tower defense, sans script :

- **les ennemis** : un modèle d'entité avec une Plateforme mobile sur le
  chemin de la carte (**Au bout : Disparaître**, **Actions au bout du
  chemin** : `{"action": "add", "var": "vies", "value": -1}`), une Vie, et
  dans **À la mort** la prime : `{"action": "add", "var": "argent", "value": 5}` ;
- **les vagues** : des Générateurs au début du chemin, avec un numéro de
  **Vague**. La vague 1 part avec la scène ; quand tous les générateurs d'une
  vague ont fini, la suivante part, après le délai de ses générateurs
  (le temps de construire). L'action `wave` fait partir la prochaine tout de
  suite : un drapeau **Cliquable** (`Clickable`, **Actions au clic**) permet
  au joueur d'appeler une vague en avance. Les variables `vague` et `vagues`
  s'affichent au HUD ; `spawner.waves_done` est publié après la dernière ;
- **les tours** : un modèle d'entité avec un composant **Tour** (`Tower` :
  **Prix**, **S'améliore en** un autre modèle, **Revendue** pour une part de
  ce qu'elle a coûté) et un **Tir** avec une **Portée** et une **Cible** ;
- **les emplacements** : une entité avec un **Emplacement de tour**
  (`BuildSpot`, jusqu'à quatre tours proposées). Un clic dessus ouvre le
  menu `build` (le jeu est en pause) : les tours et leur prix ; sur une
  tour construite, **Améliorer** ou **Vendre**. L'argent est celui de
  l'inventaire : sans assez d'argent, c'est refusé ;
- **la défaite** : dans les actions au bout du chemin, après la vie perdue,
  `{"if": {"if": "vies", "le": 0}, "then": {"action": "open_menu", "menu": "defeat"}}`.

Un clic gauche sur une entité **Cliquable** exécute ses actions ; la zone
cliquable est son collider, sinon un carré de **Taille cliquable** pixels.

Le modèle **Tower defense** (module `orvyx.core.td_template`, `orvyx init
--template tower-defense`) décrit le niveau en texte, un caractère par case
de 16 px : `S` départ de la route, `1` à `9` ses points de passage dans
l'ordre (en ligne droite de l'un à l'autre), `E` la base au bout, `o` un
emplacement de tour, `T` un arbre, `F` le drapeau de la vague suivante. Les
ennemis et les tours sont des modèles d'entités (`prefabs/gobelin.entity`,
`prefabs/archer.entity`…) : modifiez-en un, toutes ses copies changent.
Trois tours sont proposées : l'archer, le canon (lent, mais fort) et le
givre, qui [ralentit](#effets) les ennemis touchés.
Les vies et l'argent de départ sont dans le graphe `logic/partie.graph`
(sur la Base), relancé à chaque chargement de la scène ; le menu `victory`
s'ouvre quand la dernière vague est finie (test `waves_done`).

### La démo « Les Remparts »

Orvyx est livré avec une démo de tower defense, dans le dossier
`orvyx/examples/tower_defense` du paquet installé : deux cartes faites avec
le modèle Tower defense, sans script.

- **Le gué** : une route en S, quatre vagues ; quand la dernière est
  finie, la carte suivante (`goto` dans les actions des générateurs de la
  dernière vague, avec le test `waves_done`) ;
- **La passe** : une longue route en spirale, cinq vagues plus denses, puis
  le menu de victoire.

Les textes du HUD (`hud.status` : vies, or, vague) et de la victoire sont
traduits en français et en anglais. La démo est écrite par l'outil
`tools/examples/tower_defense.py` du dépôt ; un joueur automatique la finit
dans les tests (`tests/test_demo_tower_defense.py`).

### Tirs et défilement

Pour un **shoot'em up** (ou des tourelles, un boss qui arrose l'écran), le
composant **Tir** (`Shooter`) fait lancer des projectiles à une entité :

| Réglage | Effet |
|---|---|
| Tire | **seul, quand il est à l'écran** (un ennemi), **tant que la touche d'attaque est tenue** (le joueur : J, C, bouton X), ou **seulement avec l'action `fire`** |
| Blesse | le joueur, les ennemis ou tout le monde (comme les dégâts au contact) ; jamais le tireur |
| Dégâts | points de vie retirés par projectile |
| Image, couleur, taille | l'image du projectile, dessinée vers la droite et tournée dans sa direction ; sans image, un carré de cette couleur ; la taille est son diamètre de collision |
| Vitesse, direction (°) | 0 : vers la droite, 90 : vers le haut, 180 : vers la gauche |
| Vise sa cible | tire vers sa cible au lieu de la direction |
| Portée | 0 : il vise partout ; sinon, seulement les cibles à moins de cette distance du canon, et un tireur « seul » ne tire que quand l'une d'elles est là (une tour) |
| Cible | la plus proche, la plus avancée sur son chemin (de Plateforme mobile), la moins avancée, la plus faible ou la plus forte |
| Projectiles par tir, angle entre les projectiles | une salve en éventail, centrée sur la direction |
| Tourne à chaque tir (°) | la direction tourne d'un tir à l'autre : des spirales |
| Temps entre deux tirs, premier tir après | la cadence, et le délai avant le premier tir |
| Départ des tirs X et Y | décalage du canon par rapport à l'entité |
| Rayon des dégâts de zone | à l'impact, les cibles à moins de ce rayon sont blessées aussi (un boulet de catapulte) ; 0 : la cible seule |
| Dégâts aux bâtiments (×) | les dégâts à une entité qui a un Bâtiment sont multipliés d'autant (4 : un engin de siège) |
| Durée de vie, arrêté par les murs, effet à l'impact, son | — |

Un projectile disparaît en touchant une entité qu'il blesse, hors de la
vue, contre un mur ou au bout de sa durée de vie. Ce ne sont pas des
entités : on peut en avoir des centaines. Événements : `projectile.fired`
(tireur, nombre), `projectile.hit` (entité touchée, tireur). Un script peut
en lancer un lui-même : `self.engine.projectiles.shoot(x, y, vx, vy, target="player")`.

Le **défilement** se règle sur la caméra principale (posée seule dans la
scène, pas sous le joueur) : **Défilement automatique X** (ou Y pour un
défilement vertical), en pixels par seconde. La vue avance jusqu'au bord de
la carte, puis publie `camera.scroll_end`. L'action `scroll` la règle en
jeu : `{"action": "scroll", "x": 0}` l'arrête devant un boss.

Sur le joueur, **Reste dans l'écran** (Contrôle du joueur) : il est emporté
par le défilement et ne sort pas de la vue ; ses flèches le déplacent dans
l'écran. Mettez à son Rigid Body une gravité de 0 (ou désactivez la gravité
du projet).

Les ennemis se posent le long du niveau avec une **Plateforme mobile**
(`Mover`) cochée **Attend d'être à l'écran** : ils ne partent que quand la
vue les atteint. **Au bout : Disparaître** les retire du jeu en fin de
trajet (un vaisseau qui traverse l'écran). Un ennemi au Tir « seul » ne tire
que quand il est à l'écran.

Pour les **améliorations**, un objet à ramasser (Pickup) dont les actions
changent le tir : `{"action": "shooter", "count": 3, "spread": 15}`. Pour un
**boss**, combinez une Vie imperturbable, un Tir qui tourne, une Plateforme
mobile qui recommence au début, et, dans ses actions à la mort,
`open_menu` vers votre menu de victoire.

Sur la caméra, **Actions à la fin du défilement** (`on_scroll_end`)
s'exécutent quand la vue arrive au bout de la carte : passer au niveau
suivant (`wait` puis `goto`), faire entrer un boss…

Le modèle **Shoot'em up** (module `orvyx.core.shmup_template`, `orvyx init
--template shmup`) décrit les niveaux en texte, un caractère par case de
16 px : `#` roche (un mur qui blesse au contact), `P` départ, `d` drone qui
traverse l'écran, `z` chasseur en zigzag (des points « Fighter N path 1 »,
« … 2 »… sur la carte), `t` tourelle qui vise, `u` amélioration du tir,
`h` cœur, `B` boss. Chaque ennemi vaincu ajoute des points à la variable
`score`. Le zoom de la caméra est choisi pour que la vue fasse environ
180 pixels de haut. Choisissez le rendu « Pixel art » à la création du projet.

### La démo « Escadrille »

Orvyx est livré avec une démo de shoot'em up, dans le dossier
`orvyx/examples/shmup` du paquet installé : deux niveaux qui défilent, faits
avec le modèle Shoot'em up, sans script :

- le vaisseau : Contrôle du joueur « Reste dans l'écran », Tir à la touche
  d'attaque (gardé d'un niveau à l'autre, comme la vie), Vie ;
- les **drones** traversent l'écran en tirant droit devant, les
  **chasseurs** suivent un zigzag de la carte et visent, les **tourelles**
  visent depuis le sol ; tous attendent que la vue les atteigne ;
- l'**amélioration** donne trois tirs en éventail (action `shooter`) ;
- au bout du premier niveau, la caméra passe au second (actions de fin du
  défilement) ; au bout du second, le **boss** monte et descend en tirant
  en spirale ; vaincu, il ouvre le menu de victoire (score).

La démo est écrite par l'outil `tools/examples/shmup.py` du dépôt.

### Course vue de dessus

Sur le joueur, **Déplacement** « Véhicule » (Contrôle du joueur,
`steering`) le conduit comme une voiture : haut accélère, bas freine puis
recule, gauche et droite tournent ; à l'arrêt, le volant ne fait rien, et
en marche arrière il s'inverse. Son image regarde vers la droite et tourne
avec lui (la rotation du Transform est son cap). Les réglages :

| Champ | Rôle |
|---|---|
| Vitesse | vitesse maximale sur la route (pixels par seconde) |
| Accélération du véhicule | pixels par seconde² ; le frein est 2,5 fois plus fort |
| Rotation du véhicule | degrés par seconde, à pleine vitesse |
| Adhérence du véhicule | de 0 à 1 : à 1, il va où il regarde ; plus bas, il dérape |

Avec un corps physique (RigidBody et collider), les murs l'arrêtent et lui
prennent sa vitesse ; sans, il passe à travers. Un collider rond suit le
mieux un véhicule qui tourne.

Le **sol** compte : les tuiles peintes avec une **surface** (voir
[Surfaces](editeur.md#surfaces)) multiplient sa vitesse maximale (herbe,
boue : il ralentit en douceur jusqu'à la nouvelle limite) et retirent de
l'adhérence et de la prise de l'accélérateur (glace). En script,
`engine.world.surface_at(x, y)` rend la surface d'un point. La conduite
elle-même est dans `orvyx.runtime.vehicle` (`Vehicle`), sans pyglet.

### Tours de piste

Une course se trace avec des **Passages de course** (composant
`RaceGate`) : un rectangle (largeur × hauteur) centré sur l'entité et
tourné avec elle. Celui d'**ordre 0** est la ligne de départ et d'arrivée
(un damier dans ScenEd) ; les autres (1, 2, 3…, numérotés dans ScenEd) se
franchissent dans l'ordre, des trous dans la suite ne gênent pas. Un tour
compte quand le coureur repasse la ligne après les avoir tous franchis :
couper la piste ou la faire à l'envers ne compte pas. Franchir, c'est
entrer dans le rectangle : faites des passages assez larges pour couvrir la
piste, et placez le départ juste avant la ligne.

Un composant **Course** (`Race`, un seul par scène, sur la ligne par
exemple) règle le nombre de **tours**, le **départ** (avec la scène, ou avec
l'action `race`) et des actions **à chaque tour** et **à l'arrivée** du
joueur (ouvrir un menu de victoire, passer à la course suivante…). Pour le
HUD, les variables de partie `tour`, `tours`, `chrono` (temps de la course,
`1:05.32`), `chrono_tour` (tour en cours) et `meilleur_tour` (`-` avant le
premier) suivent le joueur. Le test `race_finished` dit s'il a passé
l'arrivée.

Avant le départ, un **compte à rebours** (`countdown` de la Course, 3
secondes par défaut, 0 pour aucun) laisse les coureurs sur la grille ; la
variable `depart` vaut `3`, `2`, `1`, puis « Partez ! » une seconde, et
reste vide le reste du temps : un texte du HUD qui l'affiche en gros suffit.
`place` et `coureurs` donnent la place du joueur et le nombre de coureurs.

Les **adversaires** sont des entités avec un **Pilote de course**
(`RaceDriver`) : ils conduisent comme le joueur (vitesse, accélération,
rotation, adhérence, mêmes surfaces) et visent le centre du prochain
passage. Ajoutez des passages dans les virages pour qu'ils suivent la piste
plutôt que de couper par l'herbe. **Prudence dans les virages** (0 à 1) :
combien ils lèvent le pied quand le virage est serré. Bloqués contre un mur,
ils reculent pour se dégager ; arrivés, ils s'arrêtent en roue libre. Donnez
leur un corps physique (RigidBody et collider rond) pour qu'ils se heurtent
aux murs et aux autres coureurs.

En script, `engine.race` tient les coureurs (`racer(entité)` : tour,
temps des tours, meilleur tour), `standings()` (le classement) et
`place_of(entité)` ; `join(entité)` fait courir une autre entité. Publie
`race.countdown` (secondes qui restent), `race.started`, `race.checkpoint` (entité, ordre), `race.lap` (entité, tour,
temps) et `race.finished` (entité, temps, place).

Le modèle **Course** (module `orvyx.core.race_template`, `orvyx init
--template racing`) décrit le circuit en texte, un caractère par case de
16 px : `#` route, `.` herbe, `:` sable, `~` boue, `i` glace (des surfaces
de tuiles), `W` pneus et `T` arbres (des murs), `0` la ligne d'arrivée,
`1` à `9` les passages, `P` le départ du joueur, `R` celui d'un adversaire.
Un passage couvre la route en travers, sur toute sa largeur. La caméra suit
la voiture du joueur, avec une vue d'environ 180 pixels de haut. Choisissez
le rendu « Pixel art » à la création du projet. Des vibreurs rouges et
blancs bordent la piste (calque « Kerbs ») ; `winter=True` (fonction
`write_track`) met de la neige à la place de l'herbe et des sapins
enneigés à la place des arbres.

### La démo « Grand Prix »

Orvyx est livré avec une démo de course, dans le dossier
`orvyx/examples/racing` du paquet installé : deux circuits faits avec le
modèle Course, sans script.

- **Le Parc** : un circuit en créneau, trois tours contre trois
  adversaires, des bacs de boue et des arbres ; à l'arrivée, le menu
  propose le circuit suivant (un bouton qui n'apparaît que sur cette scène,
  test `scene`) ;
- **Le Lac gelé** : deux longues lignes droites sur la glace, deux tours
  contre quatre adversaires plus rapides.

Les plans sont tracés par l'outil `tools/examples/racing.py` du dépôt à
partir des virages de chaque circuit (un passage avant et après chaque
virage) ; un joueur automatique finit la course dans les tests
(`tests/test_demo_racing.py`).

### Stratégie en temps réel

Les briques d'un jeu de stratégie à la Age of Empires, sans script :

- **les camps** : une **Unité** (`Unit`) ou un **Bâtiment** appartient à un
  camp, de 1 à 8. Le camp 1 est celui du joueur, les autres sont ses
  adversaires. La cible **Les autres camps** (`foes`) d'une Attaque, d'un Tir
  ou de Dégâts au contact blesse les entités d'un autre camp que le sien ;
- **les unités** : une entité avec le composant **Unité** (camp, **Vitesse**,
  **Portée de vue**, **Taille de sélection** sans collider), une Vie, et une
  Attaque (corps à corps) ou un Tir (à distance, **Tire** : « Avec l'action
  fire », **Vise sa cible** coché, **Arrêté par les murs** décoché) ;
- **la sélection** : un clic gauche sur une de ses unités la choisit, un
  rectangle tiré à la souris choisit toutes celles qu'il couvre, Maj ajoute
  à la sélection (ou retire l'unité cliquée), un clic sur le sol vide la
  sélection. Une ellipse de la couleur du camp marque les unités choisies ;
  une barre de vie apparaît au-dessus des unités choisies ou blessées. Sur
  une carte isométrique, on clique sur l'**image** d'une unité, d'un
  bâtiment ou d'une ressource (sa partie visible ; celle de devant si deux
  se recouvrent), l'ellipse est sous ses pieds, et le rectangle choisit les
  unités dont le milieu du corps est dedans ;
- **les ordres** : un clic droit sur le sol y envoie les unités choisies,
  en formation autour du point, face à la marche : au premier rang celles
  qui frappent de près, puis les tireurs, puis les autres (soigneurs,
  ouvriers, engins) ; elles contournent les murs. Un clic droit sur un
  adversaire le fait attaquer. Une unité au corps à corps va au contact ;
  une unité qui tire s'arrête à sa **Portée**. En chemin, elles n'attaquent
  pas ; avec **Ctrl + clic droit**, elles **avancent en attaquant** ce
  qu'elles croisent (marque rouge) ;
- **la riposte** : une unité au repos attaque d'elle-même l'adversaire le
  plus proche qui entre dans sa vue, le poursuit un peu, puis revient à son
  poste ;
- **les groupes** : Ctrl + un chiffre retient la sélection, le chiffre la
  rappelle ; deux fois de suite, la vue va dessus ;
- **la vue** : une caméra en **Vue libre** se déplace avec les flèches, le
  stick, ou la souris au bord de la fenêtre (voir [Caméra](#camera)) ;
- **la fin de partie** : un camp qui n'a plus ni unité ni bâtiment vivant
  est vaincu (test `{"check": "camp_defeated", "camp": 2}`). Le camp du
  joueur vaincu, le menu de défaite s'ouvre ; tous ses adversaires vaincus,
  le menu `victory` du projet, s'il en a un. Juste avant, le **bilan** de la
  partie est mis dans des variables du jeu, pour ces menus : `stat_time`
  (« 12:34 »), et pour le joueur `stat_trained` (unités formées),
  `stat_lost`, `stat_killed`, `stat_built` (bâtiments construits),
  `stat_buildings_lost`, `stat_razed` (bâtiments adverses détruits),
  `stat_gathered` (ressources récoltées), `stat_researched` ; les mêmes en
  `stat_foe_…` pour ses adversaires réunis (« Unités tuées
  {stat_killed} — {stat_foe_killed} »). `self.engine.economy.stat(camp,
  "killed")` les lit en jeu.

L'action `{"action": "send_units", "to": "Gué", "camp": 2}` envoie les
unités de combat d'un camp (2 par défaut) vers un point de la carte : elles
avancent en attaquant ce qu'elles croisent (une attaque prévue dans un
graphe, par exemple). Un script passe par `self.engine.units` :
`select`, `order_move` (`attack=True` : en attaquant), `order_attack`, `stop`.

À la manette, le stick déplace la vue, mais la sélection et les ordres se
font à la souris.

#### Économie et production

Quatre ressources : **nourriture**, **bois**, **or** et **pierre**.

- **le camp** : une entité avec le composant **Camp** (n'importe laquelle,
  invisible au besoin) donne les **réserves de départ** d'un camp et sa
  **Population maximale**. Les réserves du joueur sont dans les variables
  `nourriture`, `bois`, `or`, `pierre`, `population` et `population_max`
  (à afficher dans le HUD : `{bois}`) ;
- **les gisements** : un **Gisement** (`Deposit` : ressource, **Quantité**,
  0 pour inépuisable) est un arbre, un buisson, une mine. Vidé, il
  disparaît ;
- **les ouvriers** : une Unité avec le composant **Ouvrier** (`Worker` :
  **Porte au plus**, **Récolte par seconde**, **Vitesse de construction**,
  **Construit 1** à **12** : des modèles d'entités de bâtiments). Un clic
  droit sur un gisement : ils récoltent, rapportent au dépôt le plus proche
  qui reçoit cette ressource, et y retournent ; le gisement vidé, ils passent
  au plus proche de la même ressource. Un clic droit sur un chantier : ils le
  construisent. Un ouvrier ne riposte pas ;
- **les bâtiments** : un **Bâtiment** (`Building` : camp, **Coûte** de
  chaque ressource, **Temps de construction**, **Loge** de la population,
  **Reçoit** telle ressource, **Forme l'unité 1** à **4**) bloque le passage
  des unités. Ouvrier choisi, le panneau du bas de l'écran montre ce qu'il
  construit : un clic sur un bâtiment le fait suivre la souris (rouge : pas
  de place ou pas de quoi le payer), un clic le pose et l'ouvrier part
  construire ; le clic droit annule. Un chantier commence avec 10 % de sa
  vie et ne loge, ne reçoit ni ne forme rien avant d'être fini ;
- **les remparts** : un bâtiment **Posé en ligne (murs)** se pose en
  tirant la souris : enfoncer, tirer, relâcher pose un morceau par case le
  long de la ligne (ceux qui n'ont pas la place ou qu'on ne peut payer sont
  en rouge et ne sont pas posés). Les ouvriers passent d'un morceau fini au
  chantier voisin. Une **Porte (laisse passer son camp)** bloque les autres
  camps seulement. Une unité qui n'a plus de chemin (un rempart fermé) va
  tout droit et s'arrête au premier bâtiment ; s'il est adverse et qu'elle
  avance en attaquant (ou se bat d'elle-même), elle l'attaque. Le modèle
  Stratégie a une **palissade** et une **porte** ;
- **les bateaux** : une Unité cochée **Navigue** ne va que sur les tuiles
  d'eau (propriété `eau`) : elle a sa propre grille de chemin et s'arrête à
  la rive. Un bâtiment coché **Construit sur la rive** (un port) se pose à
  cheval sur la rive, l'arrière à terre, l'avant dans l'eau ; ses bateaux
  formés sortent sur l'eau. Un gisement coché **Dans l'eau** (des poissons)
  n'est récolté que par les ouvriers qui naviguent, et ils livrent à un
  bâtiment de la rive ; les ouvriers à pied ne le récoltent pas. L'IA ne
  construit pas de port. Le modèle Stratégie a un port, le bateau de pêche,
  la galère (des archers) et des bancs de poissons (« F » sur sa carte) ;
- **les technologies** : un modèle d'entité avec le composant
  **Technologie** (`Technology` : **Temps de recherche**, coûts, **Seulement
  les entités avec** tel composant, **Effet 1** à **3**) se met dans un
  **Forme** du bâtiment, comme une unité : il apparaît dans son panneau, se
  paie, prend place dans la file. Une fois la recherche finie, chaque effet
  « `Composant.réglage+valeur` » (`Attack.amount+2`, `Unit.speed+6`,
  `Health.maximum+10` : la vie suit) s'ajoute aux entités du camp, présentes
  et formées ensuite. Une technologie ne se recherche qu'une fois par camp
  (`economy.has_researched`, événement `economy.researched`) ; l'IA ne les
  recherche pas. Le modèle Stratégie a une forge (forgeage, empennage, cotte
  de mailles), l'herboristerie à l'église et la brouette au forum ;
- **les soigneurs** : une Unité avec le composant **Soigneur** (`Healer` :
  **Soigne** tant de vie à chaque fois, **Temps entre deux soins**,
  **Portée des soins**, **Répare aussi les bâtiments**) rend la vie aux
  unités blessées de son camp : au repos, il va de lui-même soigner la plus
  proche qu'il voit ; un clic droit sur un allié blessé l'y envoie. Il ne
  se bat pas. Le moine du modèle Stratégie (formé à l'église) en est un ;
- **la formation** : bâtiment choisi, le panneau montre les unités qu'il
  forme (une **Unité** a elle aussi un prix, un **Temps de formation** et une
  **Population**). Un clic les met en file (5 au plus), un clic sur la file
  annule la dernière et rembourse ; un clic droit sur le sol fixe le point de
  ralliement. Une formation attend tant que la population est au maximum
  (construisez des maisons). Une barre bleue au-dessus du bâtiment montre où
  en est la formation (ou la recherche), et combien attendent en file ;
- **les touches** : les boutons du panneau (bâtir, former, rechercher) ont
  chacun une touche, écrite dans leur coin : E, R, T, Y, U, F, G, B, N, M,
  K, O, dans l'ordre (les lettres que les déplacements de la vue laissent
  libres, en AZERTY comme en QWERTY).

Un script passe par `self.engine.economy` : `stock`, `add`, `pay`,
`gather`, `build`, `place`, `train`, `cancel`, `set_rally`. Événements :
`economy.changed`, `economy.delivered`, `building.placed`,
`building.completed`, `unit.trained`, `economy.refused`.

#### Adversaires menés par l'ordinateur

Sur le composant **Camp** d'un adversaire, **Mené par l'ordinateur** :
**Facile**, **Normal** ou **Difficile** (**Non** : personne ne le mène ; le
camp 1, celui du joueur, ne l'est jamais). L'IA joue avec les mêmes règles
que le joueur, avec les ouvriers, bâtiments et modèles d'entités de son
camp. À intervalle régulier (plus souvent en difficile), elle :

- envoie ses ouvriers au repos récolter la ressource dont elle manque le
  plus : une part fixe de chaque ressource (surtout nourriture et bois),
  plus ce qui lui manque pour sa prochaine technologie (l'or d'une
  recherche, par exemple) ; toutes les 10 s au plus, elle déplace un
  récolteur de la ressource la plus servie vers celle qui manque ;
- forme des ouvriers jusqu'à en avoir **Ordinateur : ouvriers voulus** ;
- construit une maison quand la population approche du maximum, des
  bâtiments qui forment des combattants (de sortes différentes : un en
  facile, deux en normal, trois en difficile), un dépôt près des gisements
  trop loin des siens ; elle laisse un passage autour ; un **port** de son
  côté de l'eau (le chemin droit de sa base au port ne passe pas l'eau ;
  sans place, elle essaie les bancs suivants, puis réessaie 20 s plus tard),
  face aux poissons proches de sa base, une fois 8 ouvriers formés (puis deux
  bateaux de pêche) ; jamais de bateau de guerre ;
- forme des combattants jusqu'à la taille de sa prochaine attaque (et deux
  de plus) ; passé la moitié, elle ne touche plus à ce qu'elle épargne pour
  sa prochaine technologie ;
- **recherche** (normal et difficile) les technologies qu'elle peut payer
  deux fois ;
- **défend** : un de ses bâtiments ou une de ses unités touché, ou un
  adversaire qui s'approche de ses bâtiments, ses combattants au repos vont
  l'attaquer ; trois adversaires ou plus près de sa base, elle rappelle
  aussi son armée partie à l'attaque ;
- **attaque** : passé **Ordinateur : première attaque après**, dès qu'elle a
  **Ordinateur : attaque avec** combattants au repos, ils avancent en
  attaquant vers le bâtiment adverse le plus proche. Chaque attaque rend la
  suivante plus grosse. Des **vagues** partent aussi à intervalle régulier
  (5 min en facile, 3 en normal, 2 en difficile après la dernière attaque)
  avec ce qu'elle a, la moitié au moins ; une attaque sur deux est un
  **raid** sur les ouvriers adverses.

La difficulté change aussi la vitesse de récolte de ses ouvriers (× 0,7 en
facile, × 1,3 en difficile), la taille et l'heure de ses attaques.
Événements : `strategy.attack` (camp, unités, cible), `strategy.defend`
(camp, adversaire).

#### Carte et brouillard

Deux cases de la caméra principale :

- **Minicarte** : en haut à droite de l'écran, le monde en petit : le sol,
  les murs, les gisements (couleur de leur ressource), les unités et les
  bâtiments (couleur de leur camp), le brouillard et le cadre de la vue. Un
  clic (ou un glissé) dessus y amène la vue, un clic droit y envoie les
  unités choisies. Sur une carte isométrique, elle montre la carte telle
  qu'on la voit, en losange. Elle fait 170 px de côté, moins dans une
  petite fenêtre (au plus un quart de sa largeur et 30 % de sa hauteur) ;
- **Brouillard de guerre** : la carte est couverte de cases de 32 px,
  **noires** tant qu'elles n'ont jamais été vues, **assombries** une fois
  vues, **claires** à portée de vue d'une unité (**Portée de vue** de
  l'Unité) ou d'un bâtiment (**Portée de vue** du Bâtiment) du joueur. Dans
  une case assombrie, on voit le terrain, les gisements et les bâtiments
  adverses, pas les unités adverses (ni leur barre de vie). Sur une carte
  isométrique, les cases restent carrées dans l'espace de la carte : elles
  sont dessinées en losanges. Les bords sont adoucis : chaque case se fond
  dans ses voisines.

Quand une unité ou un bâtiment du joueur est touché par un adversaire, le
jeu donne l'alerte : le son **Alerte** du Camp du joueur, le message « Vous
êtes attaqué ! » sous la barre des ressources, un carré rouge qui clignote
sur la minicarte (`minimap.ping(x, y)`) et l'événement `camp.attacked`. Pas
plus d'une alerte toutes les 12 s, sauf ailleurs sur la carte.

Un script passe par `self.engine.fog` : `visible_at(x, y)`, `shown(entité)`,
`reveal_all()` (tout révéler, en fin de partie par exemple).

#### Le modèle Stratégie

Le modèle **Stratégie** (module `orvyx.core.rts_template`, `orvyx init
--template strategy`) crée une partie à deux camps : chacun a un forum
(il reçoit toutes les ressources et forme des villageois), trois villageois
et un milicien ; l'adversaire est mené par l'ordinateur (Normal). Les
villageois construisent maisons, fermes (un bâtiment qui est aussi un
gisement de nourriture), entrepôt, caserne (miliciens), camp de tir
(archers), tour de guet (elle tire, comme le forum), forge (technologies),
église (moines), atelier de siège (catapultes), port (bateaux de pêche,
galères), palissades et portes. Chaque camp a ses modèles d'entités
(`prefabs/1/`, `prefabs/2/`) et ses images, à sa couleur. La carte est
décrite en texte, un caractère par case de 16 px : `.` herbe, `~` eau, `F`
des poissons dans l'eau, `T` arbre, `B` buisson de baies, `G` or, `P`
pierre, `1` à `4` le forum d'un camp. La caméra est en vue libre, avec minicarte et brouillard ;
le HUD montre les réserves ; les menus `victory` et `defeat` montrent le
bilan de la partie, le joueur face à ses adversaires.

### La démo « Deux Rives »

Orvyx est livré avec une démo de stratégie, dans le dossier
`orvyx/examples/strategy` du paquet installé : deux cartes faites avec le
modèle Stratégie, sans script.

- **La Plaine** : un adversaire facile, de l'autre côté d'une grande
  plaine semée de bosquets et de mines ; à la victoire, le menu propose la
  carte suivante ;
- **Les Deux Rives** : une rivière que l'on passe à trois gués, deux
  adversaires (normal et difficile), qui se battent aussi entre eux.

### Pièges et points de reprise

Dans TileMapEd, des zones (un calque d'objets qui n'est pas « Collisions »)
font des pièges et des points de reprise, sans script :

- une zone avec la propriété `degats` (un nombre) blesse le joueur qui s'y
  trouve, une fois par période d'invulnérabilité : des **pics**, de la
  **lave**. Il est repoussé, vers le haut dans un jeu de plateforme, en
  arrière sinon ;
- avec en plus la propriété `reprise` (booléen vrai), il est ramené à son
  dernier point de reprise au lieu d'être repoussé : un **trou** ;
- une zone avec la propriété `checkpoint` (booléen vrai) est un **point de
  reprise** : y entrer retient l'endroit où se tient le joueur.

Le joueur revient au dernier point de reprise de la scène quand il tombe dans
un trou, quand il choisit « Recommencer » après une défaite, et avec l'action
`respawn`. Sans point de reprise atteint, il revient là où il est entré dans
la scène. Les points atteints sont gardés avec la partie (sauvegarde
comprise). Le moteur publie `checkpoint.reached` (nom de la zone) et
`player.respawned` (joueur).

## Objets à ramasser

Le composant **Objet à ramasser** fait une pièce, une clé ou un cœur : le
joueur le ramasse en le touchant (à **Portée** pixels près), et il disparaît
pour de bon (il ne revient ni avec la scène, ni à la reprise d'une
sauvegarde). Ce qu'il fait, dans l'ordre :

- **Objet** et **Nombre** : donne un objet de l'[inventaire](#inventaire) ;
- **Ajoute à la variable** et **Quantité** : compte les pièces
  (`pieces`), ou ajoute de l'argent (`argent`) ;
- **Soigne** : rend des points de vie au joueur ;
- **Actions au ramassage** : des [actions](#actions-sans-script) (`"self"` :
  l'objet), par exemple ouvrir une porte quand on prend la clé ;
- **Son** et **Effet** : un bruitage et une gerbe de particules.

Le moteur publie `pickup.collected` (objet, joueur). La
[vérification du projet](editeur.md#verifier-le-projet) signale un objet ou
une action inconnus.

## Inventaire

Les objets du jeu sont décrits dans `items/*.json` (voir [le format du
projet](format-projet.md#les-objets-itemsjson)) : nom et description
(traduits), icône, s'empile ou non, prix, actions quand on l'utilise, se
consomme ou non. **Jeu → Objets du jeu…** les édite dans l'éditeur.

Le joueur les reçoit sans script :

| Action ou test | Effet |
|---|---|
| `{"action": "give", "item": "potion", "count": 2}` | donne des objets (un seul s'il ne s'empile pas) |
| `{"action": "take", "item": "cle"}` | en retire ; échoue s'il n'y en a pas assez |
| `{"action": "use_item", "item": "potion"}` | le joueur l'utilise (ses actions, puis il disparaît s'il se consomme) |
| `{"check": "has_item", "item": "cle", "count": 1}` | le joueur en a au moins tant |

L'inventaire est rangé dans la mémoire de la partie (`self.game["inventaire"]`) :
il est sauvegardé avec elle. Un script s'en sert aussi :
`self.engine.inventory.give("potion")`, `.take(…)`, `.has(…)`, `.use(…)`,
`.contents`.

**Menu Inventaire** : touche **I** ou **Tab** (bouton **Y** de la manette), ou
« Inventaire » dans la pause. Il montre chaque objet (icône, nom, nombre) et
la description de celui qu'on choisit ; Entrée l'utilise (une potion soigne).
La même touche le referme. Un `menus/inventory.json` du projet le remplace :
l'élément d'`id` `items` y devient la liste des objets, l'élément
`description` la description.

### Coffres, portes, interrupteurs, blocs

Les briques d'un donjon, sans script, chacune un composant à ajouter à une
entité qui a une image :

- **Coffre** (`Chest`) : le joueur l'ouvre avec **Entrée**, **Espace** ou le
  bouton **A** quand il est tout près. Il reçoit l'**Objet dedans**
  (**Nombre** fois), l'image devient l'**Image ouvert**, les **Actions à
  l'ouverture** se font. Un coffre ouvert le reste (même après une
  sauvegarde).
- **Porte verrouillée** (`Lock`) : donnez-lui une boîte de collision, c'est
  un obstacle. Avec un **Objet clé**, le joueur qui la touche en ayant la clé
  l'ouvre (la clé est utilisée si **Utilise la clé** est coché) ; sans la
  clé, Entrée devant elle affiche le **Message sans la clé** (« C'est fermé à
  clé. »). Avec **S'ouvre quand la variable est vraie**, elle s'ouvre seule
  quand cette variable de partie devient vraie (un interrupteur, une
  quête). Une porte ouverte disparaît pour de bon.
- **Interrupteur** (`Switch`) : il tient une **Variable** de partie (vraie :
  allumé). Un **levier** bascule avec Entrée ; une **dalle** est allumée
  tant que quelqu'un (le joueur, un bloc, un ennemi) est dessus (cochez
  **Au sol** dans son Sprite : elle est dessinée sous les personnages). Allumé, il
  montre l'**Image allumé** ; ses **Actions à l'allumage** et **à
  l'extinction** se font à chaque changement.
- **Bloc à pousser** (`Pushable`) : un obstacle (boîte de collision, sans
  corps rigide) que le joueur pousse en marchant contre lui **Pousser
  pendant** secondes : il glisse d'un **Pas** (16 px), si la place est libre.
  Sa position est retenue.

Une énigme classique : un bloc à pousser sur une dalle dont la variable
ouvre une porte (`variable` de la porte = celle de la dalle). Événements :
`chest.opened` (coffre, objet), `lock.opened`, `switch.changed`
(interrupteur, allumé), `block.pushed`. La [vérification du
projet](editeur.md#verifier-le-projet) signale un objet ou une clé inconnus.

### La démo « Le Donjon »

Orvyx est livré avec une action-aventure vue de dessus, dans le dossier
`orvyx/examples/dungeon` du paquet installé, faite avec le modèle
**Top-down** : cinq salles, sans script.

1. **L'entrée** : un coffre donne une petite clé, qui ouvre la porte du
   bassin.
2. **Le bassin** : de l'eau (tuiles automatiques), des gelées ; un levier
   ouvre la grille de l'est ; au nord, la porte du gardien veut la grande clé.
3. **L'énigme** : un bloc à pousser au bout d'un couloir, sur une dalle qui
   ouvre la grille d'un coffre (une petite clé).
4. **La crypte**, derrière une porte verrouillée : des squelettes (Attaque
   armée, Cerveau qui poursuit) et le coffre de la grande clé.
5. **Le gardien** : une gelée géante dont le Cerveau recule après chaque
   coup reçu et passe en « Furie » sous la moitié de sa vie ; vaincue (actions
   à la mort), elle ouvre la grille de l'escalier, qui finit la partie.

Le HUD compte les petites clés (`{items[cle]}`), montre la grande clé quand
on l'a (condition `has_item`) et la vie du gardien pendant le combat.

Le modèle **Top-down** (module `orvyx.core.topdown_template`) décrit les
cartes en texte, un caractère par case : `#` mur, `~` eau, `S` escalier de
sortie, `P` départ, `e` gelée, `h` cœur, `k` coffre à clé, `L` porte
verrouillée, `l` levier et `g` sa grille, `_` dalle et `G` sa grille, `O`
bloc. Un nouveau projet Top-down en reçoit une première salle. La démo est
écrite par l'outil `tools/examples/dungeon.py` du dépôt.

### Monnaie et boutique

L'argent du joueur est la variable de partie `argent` : on le donne avec
`{"action": "add", "var": "argent", "value": 3}`, on le teste avec
`{"if": "argent", "ge": 10}`. Il s'affiche dans l'inventaire.

| Action | Effet |
|---|---|
| `{"action": "buy", "item": "potion"}` | achète un objet à son prix (`price` : un autre prix, `count` : plusieurs) ; échoue sans assez d'argent |
| `{"action": "sell", "item": "epee"}` | vend un objet (la moitié de son prix, ou `price`) |
| `{"action": "shop", "items": ["potion", {"item": "epee", "price": 8}], "sell": true, "title": "Chez Lise"}` | ouvre la boutique |

La boutique (menu `shop`) montre l'argent du joueur, une ligne par objet
(icône, nom, prix) et la description de celui qu'on choisit ; Entrée
l'achète. Sans assez d'argent, l'achat est refusé : « Pas assez d'argent. »
(de même pour un objet qui ne s'empile pas et qu'on a déjà). Avec
`"sell": true`, « Vendre » passe à la liste des objets du joueur qui ont un
prix. Depuis un dialogue à choix, l'action `shop` dans les actions d'un choix
ouvre la boutique (`"end": true` termine le dialogue en même temps). Un
`menus/shop.json` du projet remplace la mise en page (éléments `title`,
`money`, `items`, `description`, `message` et `mode`).

## Journal de quêtes

Les quêtes sont décrites dans `quests/*.json` (voir [le format du
projet](format-projet.md#les-quetes-questsjson)) : un titre, une description et
des étapes, des textes ou des clés des fichiers de langue (traduits).
**Jeu → Quêtes du jeu…** les édite dans l'éditeur.

On les fait avancer sans script, depuis un dialogue, une zone, un menu ou un
état de l'IA :

| Action ou test | Effet |
|---|---|
| `{"action": "quest_start", "quest": "pont"}` | commence la quête (rien si elle est déjà commencée ou finie) |
| `{"action": "quest_step", "quest": "pont"}` | passe à l'étape suivante (`step` : à cette étape, à partir de 0) ; commence la quête si besoin |
| `{"action": "quest_done", "quest": "pont"}` | termine la quête, même si elle n'avait pas commencé |
| `{"check": "quest_active", "quest": "pont"}` | la quête est en cours |
| `{"check": "quest_done", "quest": "pont"}` | la quête est terminée |

Une quête terminée le reste : elle ne recommence pas. Une quête qui commence
ou se termine est annoncée en haut de l'écran (« Nouvelle quête : … »,
« Quête terminée : … ») pendant trois secondes de jeu ; un script en affiche
d'autres avec `self.engine.ui.notify("…")`.

Le journal est rangé dans la mémoire de la partie (`self.game["quetes"]`) : il
est sauvegardé avec elle et vidé par une nouvelle partie. Un script s'en sert
aussi : `self.engine.quests.start("pont")`, `.step(…)`, `.done(…)`,
`.is_active(…)`, `.is_done(…)`, `.active()`, `.finished()` ; les événements
`quest.started`, `quest.step` et `quest.done` sont publiés sur le bus.

**Page Quêtes** : touche **L** (bouton **Back** de la manette), ou « Quêtes »
dans la pause. Elle montre les quêtes en cours (titre et étape en cours), puis
les quêtes terminées. La même touche la referme. Un `menus/quests.json` du
projet la remplace : l'élément d'`id` `active` y devient les quêtes en cours,
`finished` les quêtes terminées (sous `finished_title`).

## Murs, zones et portes (TileMapEd)

Ils se dessinent avec les outils d'objets de TileMapEd (voir le
[tutoriel](../tutoriels/carte-de-tuiles.md)).

- Un calque d'objets nommé « Collisions » (ou avec la propriété `collision`)
  donne les murs. Le bord de la carte est un mur.
- Un mur avec la propriété `traversable` (booléen vrai) est une **plateforme
  traversable** : il ne bloque que ce qui arrive par-dessus. Dans un
  [jeu de plateforme](#jeu-de-plateforme), on la traverse en sautant
  par-dessous et on s'y pose en retombant ; bas + saut la fait traverser vers
  le bas.
- Les autres calques d'objets donnent des **zones** : on y entre sans être arrêté.
- Une zone avec la propriété `cible` (fichier d'une scène) est une **porte** ;
  `arrivee` nomme l'objet de la carte d'arrivée où le joueur apparaît ;
  `transition` et `couleur_transition` remplacent le fondu du projet pour
  cette porte (voir [Transitions de scène](#transitions-de-scene)).
- Une zone avec la propriété `dialogue` se lit avec la touche Action (un panneau).
- Un objet avec la propriété `particules` émet un effet (une cheminée : `fumée`).
- Une zone avec la propriété `meteo` change la météo (voir [Météo](#meteo)).
- Une zone avec la propriété `action` exécute des actions quand le joueur y
  entre, `action_sortie` quand il en sort (voir [Actions sans script](#actions-sans-script)).
- Une zone avec la propriété `graphe` (un fichier `logic/*.graph`) exécute les
  événements `enter` et `exit` de ce [graphe de nœuds](#graphes-de-nuds), à la
  place ou en plus de `action` et `action_sortie`.

Une carte tournée dans ScenEd (rotation du Transform) l'est aussi dans le jeu,
avec ses murs et ses zones : elle tourne autour de son coin haut-gauche. Les
tuiles retournées ou tournées dans Tiled, et les objets tournés, sont lus
comme dans Tiled.

### Cartes isométriques

Une carte Tiled d'orientation **isométrique** (cases en losanges) se joue
comme une autre : il suffit de la poser dans la scène (composant Rendu de
tilemap). Le jeu reste **dans l'espace de la carte**, celui des objets de
Tiled : une case y est un carré de « hauteur de tuile » de côté (32 × 32 pour
des tuiles de 64 × 32). Les positions des entités, les murs, les zones et les
portes, la physique, l'IA et la recherche de chemin s'y comptent, comme sur
une carte ordinaire ; seul l'affichage est projeté en losanges.

- **Sol et décor** : le premier calque de tuiles est le sol, dessiné sous
  tout le reste. Les calques suivants (arbres, murs, rochers : des tuiles
  plus hautes qu'une case, calées sur le bas de leur losange comme dans
  Tiled) sont **triés avec les entités** : ce qui est plus bas à l'écran
  passe devant. Le héros passe donc derrière un arbre en remontant, devant en
  redescendant. La propriété de calque `trier` (booléen) change ce choix.
- **Entités** : une entité a ses **pieds** sur sa position (le bas de son
  image), et c'est leur profondeur qui compte pour le tri. Son collider est
  une boîte de l'espace de la carte autour des pieds. Le réglage **Pieds
  au-dessus du bas de l'image** du Sprite (`foot`, en pixels de l'image)
  remonte ce point dans l'image : pour un bâtiment dessiné sur son emprise
  au sol, c'est la distance du coin bas du losange à son centre (la moitié
  de la hauteur du losange), et la position de l'entité est alors le centre
  de l'emprise. ScenEd montre l'image à la même place.
- **Joueur** : il va en huit directions à l'écran : la flèche droite le mène à
  droite de l'écran (en diagonale dans la carte), à sa vitesse. Avec
  **Suivre les axes isométriques** (composant Contrôle du joueur), droite et
  gauche suivent un axe de la carte, haut et bas l'autre (des diagonales de
  l'écran), comme dans les jeux qui se jouent « en losange ».
- **Animations** : à quatre ou huit directions, choisies d'après le
  déplacement à l'écran (voir [Animations](#animations)).
- **Caméra** : elle suit le joueur et reste dans le rectangle qui contient le
  losange de la carte ; la zone morte est en pixels de l'écran.
- **Décor estompé** : une tuile triée (un arbre, un mur) qui passe devant le
  joueur et le cache devient transparente, puis revient quand il en sort.
  Seuls ses pixels opaques comptent : le coin transparent de l'image d'une
  maison ne la fait pas pâlir. La propriété de calque `estomper` (booléen) à
  faux l'en empêche.
- **Ombre** : chaque personnage animé a une petite ombre au sol, sous ses
  pieds, qui aide à voir où il se tient. Sa largeur suit la partie visible
  de l'image (la première image d'une planche), pas la case entière : une
  case élargie pour un coup de hache ne donne pas une ombre trop grande. Une
  unité cachée par le brouillard cache aussi son ombre.
- **Objets tuiles** (une maison, un rocher posés dans un calque d'objets,
  voir [l'éditeur](editeur.md#objets-tuiles)) : triés avec les entités selon
  leur **emprise au sol**. Un personnage derrière la maison passe derrière
  elle, à côté ou devant il passe devant, même quand l'emprise est longue et
  étroite. Ils s'estompent comme le décor.

**Estrades et escaliers** (hauteur) : un calque de tuiles qui a la
propriété `niveau` (entier, 1 et plus) est un **niveau** : chacune de ses
cases peintes est un sol à cette hauteur (une estrade, un toit). Une tuile
qui a la propriété `escalier` relie le niveau de son calque (0 sans
propriété) à celui du dessus. Dans le jeu :

- on ne monte et ne descend que par les escaliers : le bord d'une estrade
  est un mur, d'en bas comme d'en haut ;
- un personnage sur une estrade est dessiné plus haut (son ombre aussi), et
  de plus en plus haut en montant l'escalier ; il passe devant le bloc qui
  le porte, et ce bloc ne s'estompe pas sous ses pieds ;
- la recherche de chemin (IA, déplacement à la souris) passe par les
  escaliers, et un clic sur le dessus d'une estrade vise l'estrade ;
- la hauteur d'un niveau à l'écran est la propriété de carte
  `hauteur_niveau` (pixels), par défaut la hauteur d'une case : un bloc de
  64 × 64 sur des cases de 64 × 32 a son dessus juste là.

Le calque de niveau n'est pas décalé : ses tuiles se dessinent comme les
autres (le bloc d'estrade porte lui-même ses côtés). Ce qui est posé *sur*
l'estrade (un arbre) va dans un calque de même niveau, décalé vers le haut
de la hauteur du niveau (décalage vertical du calque, comme dans Tiled).
Le modèle isométrique a une petite estrade et son escalier.

**Effets d'écran** (composant Ambiance, voir `orvyx.runtime.post`) : une
dernière passe sur toute l'image du monde (l'interface reste nette) ajoute le
**bloom** (ce qui dépasse le **seuil** de luminosité rayonne), l'**aberration
chromatique** (rouge et bleu décalés vers les bords), les **gros pixels** (en
pixels du jeu), l'**écran cathodique** (bords bombés, lignes de balayage), le
**grain** de film et l'**ondulation de chaleur**. Un script les fait varier
comme le reste de l'ambiance : `self.ambience({"heat": 0.6}, fade=3)`.

**Shaders du projet** (voir `orvyx.core.shaders`) : un fichier `.glsl` du
projet (dans `assets/shaders`) décrit un effet par une fonction
`vec4 effect(vec4 color, vec2 uv, vec2 pixel)` ; Orvyx fournit `time`,
`resolution` et `pick(uv)` (la couleur de l'image en `uv`). Le composant
**Shader** le branche sur le sprite de l'entité (le flash, le contour et la
dissolution s'y ajoutent), le composant **Shader d'écran** sur tout l'écran,
après l'éclairage et les effets d'écran. Chaque `uniform` du fichier devient
un réglage du composant dans l'inspecteur ; le commentaire qui suit sa
déclaration le décrit (`uniform float force; // Force : 0 .. 2 = 1`, une
couleur : `uniform vec3 lueur; // Lueur = #ffd080`). En jeu, un fichier
modifié est rechargé aussitôt ; une erreur de compilation est écrite dans le
journal avec la ligne du fichier, et l'image est dessinée sans l'effet. Dans
ScenEd, le bouton **Aperçu…** du composant montre l'effet sans lancer le jeu :
le sprite de l'entité (ou l'image de la scène, pour un shader d'écran) passé
par le shader, animé, avec les réglages de l'inspecteur ; le fichier y est
relu dès qu'il change et une erreur s'affiche sous l'image. La
compilation du jeu emporte les shaders avec les autres fichiers du projet.

**Styles de transition** (voir `orvyx.core.transitions`) : le voile d'un
changement de scène s'opacifie (`fade`), ou tombe en carrés (`dissolve`),
balaie l'écran (`wipe`), se referme en iris (`circle`) ou en losange
(`diamond`), descend en stores (`blinds`). Le style par défaut se règle dans
la section `transition` du manifeste (`"style": "circle"`), celui d'une porte
par sa propriété `style_transition`, celui d'une action `goto` par
`fade_style`.

**Effets visuels** (voir `orvyx.runtime.visual_fx`) : toutes les images du
monde sont dessinées par un même shader, qui ajoute des effets sans coûter
plus cher. Une entité qui reçoit un coup **brille** un instant (flash blanc ;
`flash` de la Santé le désactive) ; le **corps** d'une unité morte se défait en
grains bordés de braises. Le composant **Effets visuels** (`VisualFx`) ajoute
au sprite un **contour** (épaisseur en pixels de l'image, couleur), une
**ondulation au vent** (le haut de l'image bouge, le pied reste : arbres,
herbes, bannières) et une **couleur de camp** (les pixels d'une teinte, le
bleu par défaut, prennent la couleur choisie en gardant leurs ombres : une
seule planche pour tous les joueurs). Un script peut en jouer :
`engine.render.drawable_of(entité).set_effects(outline=1, outline_color="#ffd040")`.
Le contour se dessine dans les bords transparents de l'image. Sur une carte
graphique trop ancienne pour le shader, les images sont dessinées sans effets.

**Relief** (collines en pente douce, voir `orvyx.core.relief`) : une carte
isométrique peut avoir une hauteur par **coin de case**, un niveau de 0 (la
plaine) à 35. Chaque niveau monte le sol de `relief_step` pixels à l'écran
(par défaut un quart de case). On le modèle dans TileMapEd avec l'outil
[Relief](editeur.md#relief) ; il est rangé dans les propriétés de la carte
`relief` (une ligne de chiffres par rangée de coins) et `relief_step`. Deux
coins voisins ne diffèrent jamais de plus d'un niveau : les collines montent
en pente douce. Dans le jeu :

- une case dont les coins n'ont pas le même niveau est une **pente** : son
  losange se déforme et prend la lumière de la pente (elle vient du
  haut-gauche de l'écran : le versant qui lui fait face est plus clair,
  l'autre plus sombre) ; c'est ce qui fait voir le relief ;
- les tuiles des calques triés (arbres, murs) montent de la hauteur du
  centre de leur case ; les personnages, leurs ombres, le brouillard et les
  lumières montent avec le sol sous eux ; un clic vise le point du sol vu
  sous la souris ;
- le jeu, lui, reste à plat : physique, chemins et zones ne changent pas ;
- **combat** : un coup porté d'au moins un niveau plus haut que la cible fait
  1,25 fois ses dégâts, d'au moins un niveau plus bas 0,75 fois ;
- **construction** : on ne bâtit pas sur une pente de plus d'un demi-niveau
  sous le bâtiment (le joueur comme l'ordinateur) ; un plateau plat, même
  haut, convient.

Le relief et les estrades vont ensemble sur une même carte, mais une estrade
posée sur une pente ne suit pas la pente : gardez le sol plat sous elles.
La démo « Les Marches » a des collines des deux côtés de la rivière.

**Déplacement à la souris** (sur toute carte) : avec **Déplacement à la
souris** (composant Contrôle du joueur, coché dans le modèle isométrique), un
clic sur la carte y envoie le joueur, qui contourne les murs (la recherche de
chemin de l'IA) ; une marque au sol montre où il va. Une touche de
déplacement reprend la main ; bloqué en chemin (un personnage, une porte
fermée), il s'arrête.

**Tuiles solides** (sur toute carte, isométrique ou non) : une tuile qui a la
propriété `solide` (`true`, ou un nombre entre 0 et 1 : le côté d'un carré
centré dans la case) est un mur partout où elle est peinte ; les cases
pleines voisines d'une rangée font un seul mur. Voir [l'éditeur](editeur.md#tuiles-solides).

**Tuiles d'eau** : une tuile qui a la propriété `eau` (`true`) est de l'eau,
là où les **bateaux** naviguent (voir les bateaux du jeu de stratégie). Les
modèles Stratégie la mettent sur leurs tuiles d'eau pleine (qui sont aussi
solides : les autres unités n'y vont pas). Dans TileMapEd, la case **Eau**
sous le jeu de tuiles la pose sur la tuile choisie (un coin bleu la marque
dans le jeu de tuiles). Un port doit avoir l'avant sur une tuile d'eau et
l'arrière sur la terre ferme : sur une rive en pente douce, marquer aussi
d'eau les tuiles de rive à moitié dans l'eau.

Un projet créé avec la vue **Isométrique** (lanceur) part d'une telle carte,
de ses tuiles et d'un joueur prêt à jouer ; TileMapEd et ScenEd éditent les
cartes isométriques en losanges (voir [l'éditeur](editeur.md#cartes-isometriques)).

**Cartes décalées** (*staggered* dans Tiled) : des losanges rangés en
quinconce, une rangée (ou une colonne) sur deux décalée d'une demi-case ; la
carte est un rectangle à l'écran. Le jeu la joue comme la carte isométrique
équivalente : tout ce qui précède vaut aussi pour elle (tri, tuiles solides,
estrades, recherche de chemin), on ne sort pas de son rectangle et la caméra
y reste. Les entités de la scène sont dans l'espace de cette carte
isométrique, comme ScenEd les montre ; les objets de la carte (portes, zones)
restent en pixels de l'écran, comme dans Tiled.

Les cartes hexagonales de Tiled ne sont pas encore prises en charge : la
vérification du projet le signale.

### La démo « Le Village »

Orvyx est livré avec un petit jeu isométrique, dans le dossier
`orvyx/examples/village` du paquet installé, fait avec le modèle
« Isométrique », sans script. L'Ancienne (Dialogue) a perdu son médaillon :
la clé de sa maison est dans un coffre sur la colline (une estrade et son
escalier), où rôde un loup qui poursuit le héros ; la porte verrouillée
s'ouvre avec la clé ; l'intérieur de la maison est une carte **décalée**
(staggered), avec ses meubles en objets tuiles et le coffre du médaillon ;
le rapporter finit la quête. Les maisons et le puits sont des objets tuiles
triés par leur emprise, les arbres du décor trié et estompé. Le héros va au
clavier ou à la souris (clic pour aller). La démo est écrite par l'outil
`tools/examples/village.py` du dépôt.

### Transitions de scène

Chaque changement de scène se fait au noir : l'écran se couvre en 0,3 s, la
nouvelle scène est chargée et la caméra rejoint le joueur, puis l'écran se
découvre en 0,3 s. Il en va de même pour une porte, l'action `goto`, « Nouvelle
partie » (après une première partie), « Continuer », « Reprendre la
sauvegarde », « Recommencer » et l'ouverture du menu de défaite. Pendant le
fondu, les touches et la manette sont ignorées : le joueur ne bouge pas, un
menu ne reçoit pas deux fois la même touche. Une fois l'écran découvert, les
zones restent ignorées un court instant : arriver sur une porte ne renvoie
pas aussitôt en arrière.

Le fondu se règle à trois endroits, du plus général au plus précis :

| Où | Réglages |
|---|---|
| Manifeste du projet | `"transition": {"duration": 0.3, "color": "#000000"}` dans `engine` ; `"transition": false` : jamais de fondu |
| Porte (TileMapEd) | propriétés `transition` (secondes, 0 : aucun fondu) et `couleur_transition` (`#rrggbb`) |
| Action `goto` | réglages `fade` (secondes) et `fade_color` |

La durée est celle de chaque moitié : 0,3 s pour se couvrir, autant pour se
découvrir. **Jeu → Vérifier le projet** signale une durée ou une couleur mal
écrite. Un script peut faire son propre fondu :
`self.engine.transition.fade(lambda: …, duration=0.5, color="#ffffff")` fait
l'action au noir ; les événements `transition.covered` et `transition.done`
sont publiés sur le bus.

## Commandes

Le jeu ne lit pas les touches mais des **actions**. Par défaut :

| Action | Clavier | Manette |
|---|---|---|
| `move_up`, `move_down`, `move_left`, `move_right` | flèches, ZQSD et WASD | stick gauche, croix |
| `confirm` | Entrée, Espace | A |
| `cancel` | Retour arrière, X | B |
| `attack` | J, C | X |
| `jump` | Espace | A |
| `inventory` | I, Tab | Y |
| `quests` | L | Back |
| `pause` | P, Échap | Start |

La section `input` du manifeste (ou **Jeu → Paramètres du jeu**, voir
[l'éditeur](editeur.md#parametres-du-jeu)) change ces touches ou ajoute des
actions au jeu :

```json
"input": {
  "dash": {"keys": ["LSHIFT"], "buttons": ["b"], "label": "Foncer"}
}
```

- `keys` : noms des touches de pyglet (`A`…`Z`, `_0`…`_9`, `F1`…`F12`,
  `UP`, `SPACE`, `ENTER`, `LSHIFT`, `LCTRL`, `NUM_0`…) ;
- `buttons` : `a`, `b`, `x`, `y`, `start`, `back`, `guide`, `leftshoulder`,
  `rightshoulder`, `leftthumb`, `rightthumb` ;
- `axes` : `leftstick_up` (et `_down`, `_left`, `_right`), de même pour
  `rightstick` et `dpad`, ainsi que `lefttrigger` et `righttrigger` ;
- `label` : nom montré au joueur. Sans `label`, c'est le texte
  `input.<action>` des fichiers de langue, sinon le nom de l'action.

Une liste donnée remplace celle par défaut ; les autres restent. Un script lit
une action avec `self.pressed("dash")` (vient d'être appuyée) ou
`self.held("dash")` (tenue) ; un [graphe de nœuds](#graphes-de-nuds), sans
script, avec les événements `pressed:dash`, `held:dash` et `released:dash`.

**Le joueur change ses touches** dans **Options → Commandes** : valider une
ligne, puis appuyer sur la nouvelle touche (Échap annule). Une touche déjà
prise par une autre action est refusée, avec un message. Seules `confirm` et
`jump` peuvent partager une touche : Espace parle à qui est à portée, sinon
saute. Une pression qui ferme un menu ou ouvre un dialogue ne sert pas aussi
au jeu.
**Commandes par défaut** rend celles du jeu. Ses choix sont gardés dans ses
réglages (voir plus bas), avec la langue et les volumes.

Quand une manette est branchée, chaque ligne montre aussi ses boutons
(« Attaque : J, C · X ») ; valider la ligne à la manette, puis appuyer sur
le nouveau bouton (Start annule). Choisir un bouton pour une direction
(`move_up`…) garde le stick et la croix.

### Manette

- Une manette **branchée pendant le jeu** est reconnue tout de suite ; une
  manette **débranchée** pendant la partie ouvre la pause (événements
  `input.pad_connected` et `input.pad_disconnected`).
- **Conduite** : les gâchettes sont dosées, la droite accélère et la gauche
  freine, en plus du stick et des touches.
- **Vibrations** : la manette vibre un peu quand le joueur est touché ;
  l'action `rumble` (`strength` de 0 à 1, `duration` en secondes) la fait
  vibrer quand on veut (un coffre qui s'ouvre, une explosion). Le joueur les
  coupe dans **Options → Vibrations**, case qui n'apparaît qu'avec une
  manette branchée (test `controller`) ; son choix est gardé dans ses
  réglages.
- **Entités cliquables** : quand la scène n'a pas de joueur à diriger (un
  tower defense), les directions passent d'une entité cliquable à la plus
  proche dans cette direction, encadrée en jaune, et `confirm` la clique.
  Bouger la souris retire le cadre. Les flèches du clavier font de même.

La [vérification du projet](editeur.md#verifier-le-projet) signale une
touche, un bouton ou un axe inconnu (erreur), une touche liée à plusieurs
actions du jeu, et un script qui lit une action que le jeu ne définit pas
(avertissements).

## Menus

Échap ou P ouvre la pause (Reprendre, Sauvegarder, Options, Menu principal,
Quitter le jeu).
`"title_screen": true` dans la section `engine` du manifeste ouvre le jeu sur
un menu titre. Options règle le plein écran, la langue, les volumes et les
[commandes](#commandes). En plein écran, l'écran garde sa résolution et
l'image du jeu est agrandie du plus grand entier qui l'y fait tenir (×2 pour
un jeu en 960×540 sur un écran de 1920×1080 ou de 3440×1440) : le jeu montre
un peu plus autour, sans que les pixels rapetissent.

**Défaite** : quand le joueur tombe à 0, le menu « Vous êtes tombé » s'ouvre
une seconde plus tard (le temps de le voir tomber ; il ne bouge plus), et le
jeu se fige dessous. Il propose :

- **Reprendre la sauvegarde** (s'il y en a une ; action `load_game`) ;
- **Recommencer** : la scène repart telle qu'elle est enregistrée, le joueur
  à sa place de départ avec toute sa vie ; la mémoire de la partie (variables)
  est gardée (action `restart`) ;
- **Menu principal** (si le jeu a un menu titre) et **Quitter le jeu**.

Si le jeu a un [score](#score-et-meilleurs-scores), il l'affiche, et
« Nouveau record ! » s'il bat la table.

Retour arrière et Échap ne le ferment pas. Un menu `menus/defeat.json` du
projet le remplace (voir [Menus à soi](#menus-a-soi)) : dans ScreenEd, ouvrir
« defeat » part de celui du moteur.

Le jeu retient ces réglages d'un lancement à l'autre. Ils sont enregistrés
dans le dossier du joueur, pas dans le projet, et chaque joueur a donc les
siens :

| Système | Fichier |
|---|---|
| Linux | `~/.local/share/<nom du jeu>/settings.json` |
| macOS | `~/Library/Application Support/<nom du jeu>/settings.json` |
| Windows | `%LOCALAPPDATA%\<nom du jeu>\settings.json` |

Seuls les réglages que le joueur a changés y sont écrits. Les autres suivent
le manifeste : la langue par défaut et le plein écran. Si le fichier est
abîmé, le jeu démarre quand même avec les valeurs du manifeste.

Le jeu lancé avec F5 depuis l'éditeur utilise aussi ce fichier. Pour
retrouver les valeurs du manifeste, supprime-le.

### Sauvegarde

« Sauvegarder », dans la pause, enregistre la partie. « Continuer » apparaît
alors en tête du menu titre et la reprend. Une sauvegarde contient :

- la scène où se trouve le joueur ;
- sa position et sa santé ;
- dans cette scène, les PNJ et les ennemis : leur position, leur vie, l'état
  de leur Cerveau et le temps passé dedans (un garde en « Halte » reprend en
  « Halte », sans refaire ses actions d'entrée) ;
- l'inventaire, l'argent et le journal de quêtes ;
- les entités retirées pour de bon : un ennemi vaincu, un objet ramassé ne
  reviennent ni quand on repasse dans la scène, ni à la reprise (seulement
  avec une « Nouvelle partie ») ;
- la mémoire des scripts (`self.state` et `self.game`) de toutes les scènes
  visitées : un coffre ouvert reste vide, un garde écarté reste écarté ;
- dans un jeu de stratégie : les unités formées et les bâtiments posés en
  cours de partie, les réserves de chaque camp, les chantiers et leur
  avancement, les files de formation et les points de ralliement, ce qui
  reste dans chaque gisement, le travail des ouvriers et les ordres des
  unités, où en est l'IA de chaque camp, ce que le brouillard a déjà
  dévoilé et la position de la vue libre.

La sauvegarde est `saves/partie.json`, dans le même dossier du joueur que les
réglages. « Nouvelle partie » repart de zéro mais ne l'efface pas : on peut
toujours revenir à « Continuer ». Si le fichier est abîmé, ou si sa scène a
disparu du projet, « Continuer » ne fait rien, le signale dans la console, et
la ligne disparaît du menu.

Pour ramasser un objet, l'action `{"action": "remove"}` (ou `"entity":
"Gemme"`) le retire pour de bon. Un script peut appeler
`self.engine.remove_entity(entite)` ; avec `forever=False`, l'entité revient
quand on repasse dans la scène.

Ce que la sauvegarde ne garde pas : la position des entités des autres scènes
(elles reprennent leur place de départ, sauf celles déplacées par l'action
`move` avec `"keep": true`, comme le garde de la démo), les dialogues en cours,
les projectiles et les particules ; dans un jeu de stratégie, la sélection,
les groupes et le chemin déjà calculé des unités (elles le recalculent). Une
sauvegarde d'une version précédente d'Orvyx se relit : ce qu'elle ne
contient pas reprend son état de départ.

Un manager (ou un script qui en ajoute un) garde son propre état en
définissant `export_state()`, qui rend un dictionnaire JSON (ou `None` :
rien à garder), et `import_state(etat)`, appelée à la reprise une fois la
scène et ses entités en place.

### Menus à soi

Les menus titre, pause et options sont décrits en JSON, comme ceux qu'on
ajoute. Un fichier `menus/<nom>.json` du projet ajoute un menu, ou remplace
celui du moteur qui a le même nom (`title`, `pause`, `options`, `defeat`). Le menu titre
de la démo (`menus/title.json`) :

```json
{
  "opaque": true,
  "back": false,
  "background": {"color": "#10142e", "image": "assets/ui/fond_titre.png"},
  "size": 26,
  "flow": {"anchor": "top", "y": "52%", "spacing": 54},
  "elements": [
    {"type": "image", "image": "assets/ui/logo.png", "anchor": "top", "y": "8%", "width": 600},
    {"type": "button", "text": "menu.continue", "action": {"action": "continue"},
     "if": {"check": "saved"}, "hide_if_failed": true},
    {"type": "button", "text": "menu.new_game", "action": {"action": "new_game"}},
    {"type": "button", "text": "menu.options", "action": {"action": "open_menu", "menu": "options"}},
    {"type": "button", "text": "menu.quit", "action": {"action": "quit"}}
  ]
}
```

| Élément (`type`) | Effet |
|---|---|
| `text` | un texte |
| `image` | une image du projet (`width`, `height` : sa taille ; une seule garde ses proportions) |
| `button` | un bouton : ses `action` sont des [actions sans script](#actions-sans-script) |
| `slider` | un curseur : `value` vaut `music_volume` ou `sound_volume` |
| `checkbox` | une case à cocher : `value` vaut `fullscreen` |
| `choice` | une valeur qu'on fait défiler : `value` vaut `language` |
| `bar` | la barre de vie de l'entité nommée `entity` (`player` : le joueur), `width` × `height` pixels (160 × 10), `color` et `back` ; cachée quand l'entité n'est pas là ou qu'elle est morte (la vie d'un boss, au HUD) |

**Placement** : `anchor` accroche l'élément à un bord ou à un coin de la
fenêtre (`top_left`, `top`, `top_right`, `left`, `center`, `right`,
`bottom_left`, `bottom`, `bottom_right`) ; `x` et `y` le décalent, en pixels
ou en pourcentage de la fenêtre (`"8%"`), y vers le bas. Les éléments sans
`anchor` se suivent dans la **colonne** du menu (`flow` : ancrage, position,
écart `spacing`) ; `margin` ajoute de l'espace après un élément.

**Style** : `size` (taille du texte), `color`, `selected_color` (élément
choisi), `font` (nom de police ou fichier `.ttf` du projet), sur un élément ou
pour tout le menu. Le menu a un fond (`background` : couleur, image étirée
sur la fenêtre) ; `opaque` cache le jeu, sinon il reste visible, assombri.
`back: false` empêche Retour arrière de fermer le menu (menu titre).

**Textes** : un texte est une clé de `texts` du fichier de langue (ou le
texte lui-même), traduit dans la langue du jeu ; `{title}` est le titre du
jeu, `{value}` la valeur d'un curseur, d'une case ou d'un choix
(`"options.music"` : « Musique : {value} % »), et `{nom}` la variable de
partie `nom` (« Pièces : {pieces} » ; 0 tant qu'elle n'existe pas) ;
`{items[cle]}` est le nombre d'objets `cle` de l'inventaire (« × {items[cle]} »).

**HUD** : un menu `menus/hud.json` est dessiné par-dessus le jeu pendant
qu'on joue, sans le mettre en pause ni prendre les touches : des textes et
des images placés par ancrage, par exemple une icône de pièce et
« × {pieces} » en haut à droite. Ses textes suivent les variables de la
partie. `"health_bar": false` y cache la barre de vie du moteur.

```json
{
  "health_bar": true,
  "elements": [
    {"type": "image", "image": "assets/ui/piece.png", "anchor": "top_right",
     "x": -90, "y": 24, "width": 16, "height": 16},
    {"type": "text", "text": "× {pieces}", "anchor": "top_right", "x": -50, "y": 24}
  ]
}
```

**Conditions et navigation** : `if` n'affiche un élément que si sa condition
est vraie (`{"check": "saved"}` : il y a une sauvegarde ;
`{"check": "title_screen"}` : le jeu a un menu titre ; `{"check": "languages"}` :
il a plusieurs langues). `hide_if_failed` cache un bouton dont l'action a
échoué (« Continuer » avec une sauvegarde abîmée) ; `after` change son texte
selon le résultat (`{"ok": "menu.saved", "failed": "menu.save_failed"}`).
Haut et bas (clavier, croix ou stick) parcourent les boutons, curseurs, cases
et choix dans l'ordre de la liste (ou de `order`), gauche et droite règlent une
valeur, Entrée ou A valide. La souris choisit ce qu'elle survole et le valide
d'un clic ; sur un curseur, le clic règle la valeur.

Un fichier de menu illisible (JSON invalide) est ignoré : le jeu garde le
menu du moteur. Une erreur dans un menu (type d'élément ou action inconnus…)
est signalée dans la console, sans arrêter le jeu.

## Dialogues et langues

Un personnage parle s'il a un composant « Dialogue » (clé, nom affiché) ou
l'étiquette `dialogue:<clé>`. Entrée, Espace ou le bouton A près de lui ouvre
une bulle ; la même touche fait défiler les répliques.

Les répliques sont dans `lang/<langue>.json`, une langue par fichier :

```json
{
  "language": "Français",
  "texts": {"Ancien": "Ancien"},
  "dialogues": {"ancien": ["Ah, te voilà !", "Le coffre est dans la clairière."]}
}
```

`texts` traduit les textes isolés (titre du jeu, noms) : la clé est le texte
dans la langue par défaut. Les langues proposées sont celles de la section
`i18n` du manifeste. Les menus du moteur sont déjà traduits en français,
anglais, allemand, espagnol et italien. Ces fichiers se remplissent dans
**LangEd** (voir [l'éditeur](editeur.md#langed)), sans écrire de JSON à la
main.

### Choix, conditions et actions

Un dialogue peut proposer des choix au joueur, ne montrer une réplique que
sous condition et faire des [actions](#actions-sans-script). Ses étapes sont
alors des textes (une réplique) ou des objets :

```json
"marchand": [
  "Bonjour, voyageur !",
  {"text": "Une potion ? Dix pièces.", "choices": [
    {"text": "Acheter", "if": {"if": "pieces", "ge": 10},
     "actions": [{"action": "add", "var": "pieces", "value": -10}],
     "then": ["Merci !"]},
    {"text": "Partir", "end": true}
  ]},
  {"text": "À bientôt.", "actions": [{"action": "set", "var": "vu_marchand"}]}
]
```

| Étape | Effet |
|---|---|
| `"texte"` | une réplique |
| `{"text": …}` | une réplique ; `speaker` change le nom affiché, `if` ne la montre que si la condition est vraie, `actions` se font quand le joueur passe à la suite |
| `{"choices": [...]}` | des choix, sous la question `text` (ou sous la réplique d'avant) ; un choix a un `text`, et peut avoir `if` (proposé seulement si…), `actions` et `then` (les répliques qui suivent ce choix) ; le dialogue reprend ensuite après les choix |
| `{"if": …, "then": [...], "else": [...]}` | un embranchement |
| `{"actions": [...]}` | des actions, sans réplique |

Toute étape et tout choix peut finir le dialogue (`"end": true`) ou continuer
par un autre (`"goto": "clé"`). Les choix se parcourent avec haut et bas
(flèches, croix ou stick de la manette) et se valident avec Entrée ou A.
Dans les conditions et les actions, `"self"` est le personnage qui parle :
`{"if": "ecarte", "entity": "self"}` lit sa mémoire. Un dialogue qui n'a
rien à montrer (toutes ses conditions sont fausses) ne s'ouvre pas.

**Langues** : la structure (choix, conditions, actions) est celle du fichier
de la langue par défaut. Les autres langues reprennent la même structure avec
leurs textes ; un texte manquant s'affiche dans la langue par défaut.

Ces dialogues se construisent dans LangEd, sans écrire de JSON (voir
[dialogues à choix](editeur.md#dialogues-a-choix)).

L'ancien format, une simple liste de répliques, reste valable. Une erreur
dans un dialogue (action inconnue, choix sans texte…) est signalée dans le
journal, sans arrêter le jeu.

## Sons

- Un composant « Source audio » en lecture automatique et en boucle donne la
  musique de la scène ; si la scène suivante a la même, elle continue.
- Sans boucle, le son est joué une fois à l'arrivée dans la scène.
- Les sons de l'interface et du jeu se règlent dans le manifeste :
  `"sounds": {"menu": "...", "confirm": "...", "dialog": "..."}` (section
  `engine`). Les autres clés : `jump` (le joueur saute), `pickup` (objet
  ramassé), `checkpoint` (point de reprise atteint), `hit` (une entité est
  touchée).
- Des composants ont leur son : le Tir (« Son », au départ), l'Attaque (quand
  elle touche), le Gisement (à chaque geste de récolte), l'Ouvrier (« Son de
  la construction »), le Soigneur, le Camp (« Alerte »). En stratégie, ces
  sons ne sont joués que si le joueur voit leur source (dans la vue, hors du
  brouillard), et un même son ne repart pas avant 0,12 s :
  `self.engine.sound.play_at(chemin, x, y)` fait de même dans un script.
- `orvyx.core.sfx` fabrique des bruitages par le code (WAV) :
  `sfx.write_all(dossier)` écrit hache, pioche, cueillette, éclaboussure,
  marteau, épées, arc, catapulte, cor et soin ; les briques (`noise`, `tone`,
  `decay`, `lowpass`, `mix`…) en font d'autres.

`"font"` (section `engine`) choisit la police des textes : un nom de police, ou
un fichier `.ttf` du projet (conseillé : il voyage avec le jeu).

## Particules

Le composant « Particules » émet un effet : feu, fumée, neige, pluie, eau,
étincelles ou poussière. « Tout l'écran » couvre la zone visible (neige,
pluie) ; sinon l'émetteur suit l'entité, dans la zone Largeur × Hauteur.

Choisir l'effet dans l'inspecteur affiche ses réglages, qu'on modifie ensuite
sans code :

| Réglage | Effet |
|---|---|
| Particules par seconde | débit (émission continue) |
| Vitesse | vitesse de départ moyenne (pixels par seconde) |
| Direction (°) | direction moyenne : 0 à droite, 90 vers le haut, -90 vers le bas |
| Dispersion (°) | angle dans lequel partent les particules (0 : toutes dans la direction, 360 : partout) |
| Durée de vie (s) | durée de vie moyenne |
| Taille au début, à la fin | côté d'une particule, en pixels |
| Couleur au début, à la fin | couleurs (l'effet garde ses fondus d'apparition et de disparition) |
| Gravité | accélération vers le bas (négative : vers le haut) |
| Émission | continue, ou en rafales : « Par rafale » particules toutes les « Rafale toutes les (s) » secondes (0 : une seule rafale) |

Un réglage qu'on ne touche pas garde la valeur de l'effet ; changer d'effet
remet tous les réglages à ceux du nouvel effet. Les réglages de l'émetteur
« Météo » d'une scène s'appliquent à sa neige ou à sa pluie.

Des composants de stratégie émettent aussi des particules : la **Traînée**
d'un Tir (`fire` : une flèche enflammée, `smoke` : la fumée d'un boulet),
l'**Effet de la construction** de l'Ouvrier (une gerbe à chaque coup de
marteau, au pied du chantier) et **Brûle** du Bâtiment : sous la moitié de
sa vie il flambe, détruit sa ruine fume 20 s. Dans un script,
`particles.emit(…, front=(x, y))` dessine les particules à la profondeur du
point `(x, y)` (devant le bâtiment d'où elles montent).

Sur une carte, un objet (point ou zone) avec la propriété `particules` émet
aussi un effet (`debit` : particules par seconde) ; `hauteur` (pixels) monte
le point d'émission à l'écran, au sommet d'une cheminée par exemple. En
isométrique, les particules se déplacent à l'écran : la fumée monte droit, la
neige tombe droit, quelle que soit l'orientation de la carte.

### Aperçu

Le bouton **Aperçu…** du composant ouvre une fenêtre qui anime l'effet, avec
des curseurs pour la largeur, la hauteur, le débit, la vitesse, la durée de
vie, les tailles et la gravité :

- chaque changement s'applique tout de suite à la scène (l'inspecteur suit),
  et s'annule avec Ctrl+Z — un glissement de curseur s'annule d'un coup ;
- **Pause** fige l'animation, **Rejouer** repart de zéro, **Rafale** émet
  une rafale tout de suite ;
- un effet « tout l'écran » est montré dans un cadre de la taille de la vue
  du jeu (fenêtre du projet, zoom de la caméra principale).

L'aperçu simule les particules exactement comme le moteur : ce qu'on y règle
est ce qu'on verra en jeu.

## Météo

La neige et la pluie « tout l'écran » d'une scène sont sa **météo**. Une
scène qui n'en a pas n'en montre pas : dans la démo, la neige s'arrête en
entrant dans la maison et reprend en sortant.

Pendant la partie, la météo change jusqu'au prochain changement de scène :

- par une **zone** de carte, quand le joueur y entre :

    | Propriété | Valeur |
    |---|---|
    | `meteo` | `neige`, `pluie` ou `aucune` |
    | `intensite` | 1 : normale (par défaut), 0,5 : légère, 2 : tempête (3 au plus) |
    | `fondu` | durée de la transition en secondes (1 par défaut, 0 : immédiate) |

- par un **script** :

    ```python
    self.weather("pluie", intensity=2, fade=3)   # un orage arrive en 3 s
    self.weather(None)                           # le temps se lève
    ```

L'intensité multiplie le débit de l'effet. Passer de la neige à la pluie fait
disparaître l'une pendant que l'autre arrive. Pour qu'une météo dure d'une
scène à l'autre, un script peut la noter dans `self.game` et la remettre dans
son `start()`.

## Éclairage et effets d'écran

Une scène peut avoir son **ambiance** : une entité avec un composant
**Ambiance** règle la lumière et l'aspect de toute l'image.

| Réglage | Effet |
|---|---|
| Lumière ambiante | là où aucune lampe n'éclaire : blanc pour le plein jour, bleu sombre pour la nuit, orangé pour le crépuscule |
| Halo des lampes | lueur que les lampes ajoutent aux couleurs qu'elles éclairent (0 : aucune) |
| Vignettage | bords de l'écran assombris en douceur, de 0 à 1 |
| Saturation | 0 : noir et blanc, 1 : normal, plus : couleurs plus vives |
| Contraste, Luminosité | 1 : normal |
| Teinte | couleur multipliée à toute l'image (blanc : aucune) |

Les **lampes** éclairent la scène assombrie :

- une entité avec un composant **Lumière** (couleur, portée en pixels,
  intensité, vacillement pour une flamme, décalage) : la lampe la suit, une
  torche portée par le héros par exemple ;
- un objet de carte (point ou zone) avec la propriété `lumiere` :

    | Propriété | Valeur |
    |---|---|
    | `lumiere` | une couleur (`#ffb860`) ou `oui` pour une lumière chaude |
    | `rayon` | portée, en pixels de la carte (par défaut : la taille de l'objet, 64 au moins) |
    | `intensite` | 1 par défaut, jusqu'à 3 |
    | `scintillement` | 0 (fixe) à 1 (flamme très vive) |

L'interface (barres de vie, menus, dialogues) n'est pas assombrie. Une scène
sans ambiance ni lampe est dessinée telle quelle, sans coût supplémentaire.

Un **script** change l'ambiance, d'un coup ou peu à peu :

```python
self.ambience({"ambient": "#202848", "vignette": 0.5}, fade=5)   # la nuit tombe en 5 s
self.ambience(None)                                              # retour à celle de la scène
```

## Actions sans script

Les zones de carte, les [dialogues](#choix-conditions-et-actions) (et bientôt
les menus et l'IA) agissent sur
le jeu sans script, avec des **actions** écrites en JSON. Une porte, par
exemple, dans la propriété `action` d'une zone :

```json
{"action": "goto", "scene": "scenes/maison.scene", "spawn": "Entrée"}
```

Plusieurs actions s'écrivent en liste ; elles se font dans l'ordre.

| Action | Réglages | Effet |
|---|---|---|
| `set` | `var`, `value` (vrai par défaut), `entity` | change une variable |
| `add` | `var`, `value` (1 par défaut), `entity` | ajoute un nombre à une variable |
| `toggle` | `var`, `entity` | passe une variable de vrai à faux, ou l'inverse |
| `goto` | `scene`, `spawn`, `fade`, `fade_color` | va dans une scène, à l'objet de carte `spawn`, avec un fondu (voir [Transitions de scène](#transitions-de-scene)) |
| `sound` | `path`, `volume` | joue un son du projet |
| `camera_shake` | `intensity`, `duration` | fait trembler la vue (voir [Caméra](#camera)) |
| `remove` | `entity` (celle de l'action par défaut) | la retire du jeu pour de bon : un objet ramassé (voir [Sauvegarde](#sauvegarde)) |
| `dialog` | `key`, `entity`, `speaker` | ouvre un dialogue du fichier de langue |
| `open_menu` | `menu` (`title`, `pause`, `options`, ou un menu du projet) | ouvre un [menu](#menus-a-soi) |
| `close_menu` | `all` | ferme le menu du dessus (`all` : tous) |
| `move` | `entity`, `x`/`y`, `to` ou `dx`/`dy`, `keep` | déplace une entité ; avec `"keep": true`, elle y reste quand on revient dans la scène ou qu'on reprend la partie |
| `weather` | `effect`, `intensity`, `fade` | change la météo |
| `save` | `slot` | sauvegarde la partie |
| `quit` | | quitte le jeu |
| `call` | `entity`, `method`, `args` | appelle une méthode des scripts de l'entité |
| `emit` | `event`, `args` | publie un événement du moteur |
| `damage` | `amount` (1 par défaut), `entity` (le joueur par défaut) | retire de la vie (voir [Vie et dégâts](#vie-et-degats)) |
| `heal` | `amount` (toute la vie par défaut), `entity` (le joueur par défaut) | rend de la vie |
| `new_game` | | lance une nouvelle partie |
| `load_game` | `slot` | reprend la sauvegarde (menu de défaite) |
| `give`, `take`, `use_item` | `item`, `count` | objets du joueur (voir [Inventaire](#inventaire)) |
| `buy`, `sell`, `shop` | `item`, `price`, `count` ; `items`, `sell`, `title` | achat, vente, boutique (voir [Monnaie et boutique](#monnaie-et-boutique)) |
| `quest_start`, `quest_step`, `quest_done` | `quest`, `step` | quêtes du joueur (voir [Journal de quêtes](#journal-de-quetes)) |
| `restart` | | recommence la scène, le joueur soigné |
| `continue` | | reprend la sauvegarde |
| `wait` | `seconds` | attend avant les actions suivantes (le temps s'arrête quand le jeu est en pause) |
| `graph` | `path`, `event` (`start` par défaut) | exécute un [graphe de nœuds](#graphes-de-nuds) |
| `boost` | `factor` (2 par défaut), `duration` (0,3 s par défaut), `entity` (le joueur par défaut) | le joueur fonce : sa vitesse est multipliée un court instant |
| `fire` | `entity` (`self` par défaut) | l'entité tire tout de suite avec son composant Tir |
| `shooter` | `entity` (le joueur par défaut), tout réglage du Tir (`count`, `spread`, `cooldown`…) | change le tir de l'entité : une amélioration ramassée |
| `scroll` | `x`, `y` (pixels par seconde) | change le défilement automatique de la vue (0 : elle s'arrête, pour un boss) |
| `spawn` | `prefab` ; `at` (objet de carte ou entité, `self` par défaut), `x`, `y` (décalage), `name` | fait apparaître une copie d'un [modèle d'entité](#modeles-dentites-et-generateurs) |
| `spawner` | `entity` (`self` par défaut), `run` (`true`, `false` ou `"restart"`) | démarre, arrête ou fait recommencer un Générateur |
| `wave` | — | fait partir la prochaine vague de générateurs tout de suite |
| `build` | `prefab`, `entity` (l'emplacement, `self` par défaut), `free` | construit une tour sur un emplacement, en la payant (sauf `free`) |
| `upgrade_tower` | `entity` (`self` par défaut) | améliore une tour construite, en payant l'amélioration |
| `sell_tower` | `entity` (`self` par défaut) | vend une tour construite : une part de son prix revient |
| `race` | `run` (`true` par défaut, ou `false`) | fait partir la [course](#tours-de-piste) (chronos à zéro) ou l'arrête |
| `effect` | `kind`, `duration` (3 par défaut), `strength`, `entity` (le joueur par défaut) | donne un [effet](#effets) : `slow`, `haste`, `poison`, `regen` ou `stun` |
| `cure` | `kind` (tous sans), `entity` (le joueur par défaut) | retire un effet |
| `score` | `points` | ajoute des points au [score](#score-et-meilleurs-scores) (négatif : en retire) |
| `record_score` | `board` (`main` par défaut) | fait entrer le score dans la table des meilleurs scores |
| `rumble` | `strength` (0 à 1, 1 par défaut), `duration` (secondes, 0,5 par défaut) | fait vibrer la [manette](#manette), sauf si le joueur a coupé les vibrations |
| `difficulty` | `level` (`easy`, `normal`, `hard`) | niveau de l'ordinateur pour cette partie et les suivantes (à la place de celui des Camps) ; dans un menu titre, avant `new_game` : `[{"action": "difficulty", "level": "hard"}, {"action": "new_game"}]` ; la variable `difficulty` le donne |
| `send_units` | `to` (objet de carte), `camp` (2 par défaut) | envoie les unités de combat d'un camp vers ce point, en attaquant en chemin (voir [Stratégie en temps réel](#strategie-en-temps-reel)) |

Les variables sont celles des scripts : la mémoire de la partie
(`self.game`), ou celle d'une entité (`self.state`) quand `entity` la nomme.
Dans `entity`, `"self"` est l'entité d'où vient l'action, `"player"` le joueur.
Elles sont sauvegardées avec la partie.

**Conditions** : `"if"` sur une action ne la fait que si la condition est
vraie (sinon, celles de `"else"`) :

```json
[{"action": "goto", "scene": "scenes/maison.scene", "if": "cle_trouvee",
  "else": {"action": "dialog", "key": "porte_fermee"}},
 {"if": {"if": "pieces", "ge": 10}, "then": [{"action": "add", "var": "pieces", "value": -10}]}]
```

Une condition est un nom de variable (`"cle_trouvee"`, ou `"!cle_trouvee"`
pour l'inverse), une comparaison `{"if": "pieces", "ge": 10}` (`eq`, `ne`,
`lt`, `le`, `gt`, `ge`, `in`), `{"not": …}`, `{"all": [...]}`, `{"any": [...]}`,
ou un test du moteur : `{"check": "scene", "scene": "scenes/maison.scene"}`,
`{"check": "in_zone", "zone": "Pré"}`, `{"check": "saved"}`,
`{"check": "has_item", "item": "cle"}`,
`{"check": "quest_active", "quest": "pont"}` (`quest_done` : terminée),
`{"check": "player_near", "distance": 40}` (le joueur est à moins de 40 pixels
de l'entité ; `player_far` : à plus de), `{"check": "health_below", "percent": 30}`,
`{"check": "waves_done"}` (la dernière vague est finie),
`{"check": "race_finished"}` (le joueur a passé l'arrivée),
`{"check": "camp_defeated", "camp": 2}` (ce camp n'a plus ni unité ni bâtiment),
`{"check": "controller"}` (une manette est branchée),
`{"check": "has_effect", "kind": "poison"}` (le joueur a cet [effet](#effets)),
`{"check": "has_scores"}` (la table des meilleurs scores n'est pas vide) et
`{"check": "new_record"}` (le dernier score la bat).
Les transitions de l'IA ont en plus `sees_player`, `timer` (`seconds`) et
`event` (`event`), voir [États et transitions](#etats-et-transitions).

Une action inconnue ou qui échoue est écrite dans la console (avec la zone
d'où elle vient) ; les suivantes se font quand même. Un script peut aussi
s'en servir : `self.run([...])`, `self.check(condition)`.

### Graphes de nœuds

Les mêmes actions et conditions, en nœuds reliés à la souris dans
[LogicEd](editeur.md#logiced) : des fichiers `logic/*.graph` (JSON). Un
graphe commence par un ou plusieurs **événements** nommés ; l'action `graph`
en exécute un :

```json
{"action": "graph", "path": "logic/porte.graph", "event": "start"}
```

| Nœud | Ports | Traduction |
|---|---|---|
| Événement | une sortie | point de départ, nommé (`start`…) |
| Action | entrée, sortie | l'action elle-même (tout le tableau ci-dessus) |
| Condition | entrée, « si », sorties « vrai » et « faux » | `{"if": …, "then": […], "else": […]}` |
| Séquence | entrée, sorties 1, 2… | les sorties l'une après l'autre |
| Attente | entrée, sortie | `{"action": "wait", "seconds": …}` |
| Test, Non, Toutes, Au moins une | valeurs | une condition, `not`, `all`, `any`, reliée au « si » d'une Condition |

Un nœud atteint par deux chemins est traduit deux fois ; une boucle est une
erreur. Une attente dans une séquence retarde aussi les sorties suivantes.
La traduction est faite au chargement : le jeu exécute des listes d'actions
ordinaires, et un graphe modifié est relu au prochain appel.

**Brancher un graphe sur le jeu**, sans action `graph` :

- sur une **entité**, avec le composant « Logic » (réglage `graph`) :
  l'entité est le `self` de ses actions. Ses événements :

    | Événement | Quand |
    |---|---|
    | `start` | la scène vient d'être chargée |
    | `pressed:dash` | l'action d'entrée `dash` vient d'être appuyée (voir [Commandes](#commandes)) |
    | `held:dash` | elle est tenue (à chaque image) |
    | `released:dash` | elle vient d'être relâchée |
    | `enter:Pont`, `exit:Pont` | le joueur entre dans la zone de carte « Pont », en sort |

    Pendant un dialogue ou un menu, les actions d'entrée ne déclenchent rien.

- sur une **zone** de TileMapEd, avec la propriété `graphe` : ses événements
  `enter` et `exit` s'exécutent quand le joueur y entre et en sort, comme
  `action` et `action_sortie` (qui restent valables, seules ou avec un graphe).

Dans la démo, le héros fonce avec Maj (ou le bouton B) grâce au graphe
`logic/heros.graph` : `pressed:dash` → Condition (« pas déjà en train de
foncer ») → `set fonce` → `boost` → son → Attente 0,6 s → `set fonce false`.
La porte de la maison est le graphe `logic/porte_maison.graph` : `enter` →
`goto`.

Pendant que le jeu lancé par F5 tourne, les nœuds qui viennent de s'exécuter
**s'allument** dans LogicEd. La [vérification du projet](editeur.md#verifier-le-projet)
signale une action d'entrée inconnue (`pressed:foncer` sans action `foncer`),
une zone nommée qui n'est pas dans les cartes de la scène, et un graphe de
zone absent ou sans événement `enter` ni `exit`.

## Scripts

Le composant « Script » donne un fichier `.py` du projet. Il définit une classe
dérivée de `Behaviour` ; le moteur appelle ses méthodes :

```python
from orvyx.runtime.script import Behaviour


class Coffre(Behaviour):
    def on_interact(self, player):          # touche Action devant l'entité
        if self.state.get("ouvert"):
            self.say("Le coffre est vide.")
        else:
            self.state["ouvert"] = True     # gardé si l'on revient
            self.burst("étincelles")
            self.say("Tu trouves une épée !")
        return True                         # le script s'en est occupé
```

| Méthode | Appelée quand |
|---|---|
| `start()` | la scène commence |
| `update(dt)` | à chaque image (pas pendant la pause) |
| `on_interact(player)` | le joueur appuie sur Action devant l'entité |
| `on_zone_enter(zone)`, `on_zone_exit(zone)` | l'entité entre dans une zone, en sort |
| `on_collision(other)` | l'entité touche un mur ou une autre entité |
| `on_dialog_end(key)` | un dialogue de l'entité se ferme |
| `stop()` | la scène se termine |
| `on_reload()` | le fichier du script vient d'être modifié et relu (voir plus bas) |

Raccourcis : `self.say(...)`, `self.talk(clé)`, `self.burst(effet)`,
`self.emit(effet)`, `self.weather(météo)`, `self.play_sound(fichier)`, `self.move_to(x, y)`,
`self.find(nom)`, `self.player`, `self.text(clé)`, `self.run(actions)`,
`self.check(condition)`, `self.pressed(action)`, `self.held(action)`. `self.state` est la mémoire
de l'entité, `self.game` celle de la partie (quêtes) ; « Nouvelle partie » les
vide. La sauvegarde les garde, à condition d'y ranger des valeurs simples :
nombres, textes, `True`/`False`, `None`, listes et dictionnaires. Le reste
(une entité, un objet Python) n'est pas sauvegardé, avec un avertissement
dans la console. Un script peut importer ses voisins du même dossier.

Une erreur dans un script est écrite dans la console (fichier et ligne) et
arrête ce script seulement ; le jeu continue. Le détail des classes est dans
l'[API du moteur](../api/runtime.md).

### Modifier un script pendant que le jeu tourne

Quand un fichier `.py` d'un dossier de scripts est enregistré, le jeu lancé
par F5 le relit en moins d'une seconde, sans redémarrer :

- les comportements de ce script sont remplacés par la nouvelle version ;
- ils gardent leurs attributs (`self.compteur`…) et leur `self.state` ;
- `start()` n'est pas rappelé, `on_reload()` l'est ;
- un module voisin modifié (`outils.py`) fait relire les scripts du dossier ;
- un script arrêté par une erreur reprend dès qu'il est corrigé.

Si la nouvelle version contient une erreur, l'ancienne continue et l'erreur
s'affiche dans la console. Les fichiers `lang/*.json` sont relus de la même
façon : une réplique corrigée s'affiche au dialogue suivant.

Un jeu exporté ne surveille pas ses fichiers.

## Captures d'écran

`orvyx.runtime.capture` joue le jeu quelques secondes, sans ouvrir de fenêtre,
et enregistre l'image en PNG (images de documentation, tests) :

```python
from orvyx.runtime import capture
from pyglet.window import key

capture.capture("mon_jeu", "village.png", seconds=2, actions={
    0.1: lambda engine: engine.input.on_key_press(key.ENTER, 0),   # « Nouvelle partie »
})
```

Sans écran (serveur, intégration continue), le dessin se fait hors écran par
EGL ; il faut seulement importer `orvyx.runtime` avant `pyglet.window`. Les
cartes isométriques se capturent de la même façon.
