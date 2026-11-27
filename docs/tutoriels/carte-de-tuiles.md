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

## 4. Les couches

Le panneau **Couches** empile les calques : calques de tuiles, d'objets (zones,
points) et d'images. Chaque couche a sa visibilité, son verrou et son opacité ;
un double-clic la renomme, le clic droit la duplique ou la supprime. Les
outils dessinent sur la couche active.

## 5. Enregistrer et exporter

- **Fichier → Enregistrer** (++ctrl+s++) / **Enregistrer sous…**
  (++ctrl+shift+s++) : fichier `.tmj`, par exemple dans `assets/tilemaps/` ;
- **Fichier → Exporter** : image PNG de la carte, ou JSON.

**Carte → Redimensionner…** change la taille de la carte (les tuiles qui
sortent de la nouvelle taille sont perdues).
