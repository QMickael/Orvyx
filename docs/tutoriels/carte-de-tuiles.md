# Une carte de tuiles

**TileMapEd** dessine des cartes faites de tuiles, au format JSON de
[Tiled](https://www.mapeditor.org/) (`.tmj`) : une carte créée dans Orvyx
s'ouvre dans Tiled, et inversement.

## 1. Créer la carte

1. Ouvrez **TileMapEd**.
2. **Fichier → Nouvelle carte…** (++ctrl+n++) : largeur et hauteur en tuiles,
   taille d'une tuile en pixels (proposée d'après le réglage « Taille des tuiles »).

## 2. Ajouter un jeu de tuiles

Un jeu de tuiles (*tileset*) est une image découpée en cases. Dans le panneau
**Tilesets**, le bouton **+** importe une image PNG ; ses tuiles apparaissent
dans le panneau.

Cliquez sur une tuile pour la choisir. En glissant sur plusieurs tuiles, vous
choisissez un **motif** à poser d'un coup avec le **Tampon** (++t++).

## 3. Dessiner

| Outil | Raccourci | Effet |
|---|---|---|
| Crayon | ++b++ | pose la tuile choisie |
| Gomme | ++e++ | efface |
| Remplissage | ++f++ | remplit la zone contiguë |
| Sélection | ++s++ | sélection rectangulaire |
| Pipette | ++i++ | choisit la tuile sous le curseur |
| Tampon | ++t++ | pose le motif choisi |

Pour se déplacer dans la carte : clic milieu, ou ++space++ + clic gauche. La
molette zoome autour du curseur ; ++g++ affiche ou masque la grille.

## 4. Les calques

Le panneau **Calques** les empile : calques de tuiles, d'objets (zones,
points) et d'images. Chaque calque a sa visibilité, son verrou et son opacité ;
un double-clic le renomme, le clic droit le duplique ou le supprime. Les
outils dessinent sur le calque actif.

## 4 bis. Murs, portes et zones : les objets

Les calques d'objets ne se dessinent pas en jeu : ils disent au moteur où
sont les murs (calque nommé « Collisions ») et les zones (les autres calques).
Ajoutez un calque d'objets (**+** du panneau Calques), puis :

| Outil | Raccourci | Geste |
|---|---|---|
| Objet rectangle, ellipse | ++r++, ++c++ | glisser ; un clic = une tuile |
| Objet point | ++p++ | clic (au centre de la tuile) |
| Objet polygone | ++o++ | un clic par sommet ; double-clic ou ++enter++ pour finir |
| Sélection d'objets | ++v++ | clic pour choisir, glisser pour déplacer |

Avec la sélection : les carrés des coins redimensionnent, le rond au-dessus
fait tourner l'objet sur son centre (++shift++ : par 15°), ++delete++ le
supprime, les flèches le décalent d'un pixel (++shift++ : d'une tuile). Les
objets se calent sur la grille (bouton aimant ; ++ctrl++ maintenu : sans).

Le panneau **Objet** montre le nom, la position, la taille, la rotation et les
**propriétés** de l'objet choisi. Le **+** de son en-tête propose celles que
lit le moteur :

- `cible` et `arrivee` : une **porte** (scène d'arrivée, nom de l'objet où le
  joueur apparaît) ;
- `dialogue` : un panneau qu'on lit avec la touche Action ;
- `particules` (et `debit`) : un effet, par exemple `fumée` sur une cheminée.
- `meteo` (et `intensite`, `fondu`) : une zone qui change la météo quand le
  joueur y entre, par exemple `pluie` à l'entrée d'une forêt.
- `action` et `action_sortie` : des actions quand le joueur entre et sort ;
  `graphe` : la même chose avec un graphe de nœuds de LogicEd (événements
  `enter` et `exit`).

« Autre propriété… » en ajoute une libre, que vos scripts peuvent lire.

## 5. Enregistrer et exporter

- **Fichier → Enregistrer** (++ctrl+s++) / **Enregistrer sous…**
  (++ctrl+shift+s++) : fichier `.tmj`, par exemple dans `assets/tilemaps/` ;
- **Fichier → Exporter** : image PNG de la carte, ou JSON.

**Carte → Redimensionner…** change la taille de la carte (les tuiles qui
sortent de la nouvelle taille sont perdues).

## 6. Placer la carte dans une scène

Dans ScenEd, ajoutez une entité, puis le composant **Rendu de tilemap** dans
l'inspecteur ; choisissez le fichier `.tmj` (ou glissez-le depuis le panneau
Projet sur le champ). La carte s'affiche dans la vue, **coin haut-gauche sur
la position de l'entité**, à l'échelle du Transform, derrière les autres
entités. Elle se met à jour quand vous l'enregistrez dans TileMapEd.

Seuls les calques de tuiles et d'images sont dessinés : les calques d'objets
(collisions, événements) ne se voient pas en jeu.

!!! tip
    Verrouillez l'entité de la carte (cadenas de la hiérarchie) : un clic
    dans la vue sélectionnera alors les entités posées dessus, pas la carte.
