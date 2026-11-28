# Un sprite dans une scène

On dessine une pièce dans **SpritEd**, puis on la place dans la scène avec **ScenEd**.

## 1. Dessiner le sprite

1. Ouvrez **SpritEd** (barre de gauche).
2. **Fichier → Nouveau sprite…** (++ctrl+n++) : choisissez une taille (les
   boutons 8×8 à 128×128 la remplissent en un clic), le nombre d'images de
   l'animation, et un fond transparent.
3. Dessinez avec le **Crayon** (++p++) : clic gauche pour la couleur principale,
   clic droit pour la couleur secondaire ; ++x++ échange les deux. Le
   **Remplissage** (++f++), la **Ligne** (++l++), le **Rectangle** (++r++) et le
   **Cercle** (++c++) sont dans la barre d'outils.
4. La molette zoome ; **Ajuster à la vue** (++ctrl+0++) recadre le sprite.

Les couleurs que vous réutilisez souvent se rangent dans le panneau
**Couleurs favorites** (clic sur une case vide pour la remplir).

## 2. L'enregistrer dans le projet

**Fichier → Enregistrer** (++ctrl+s++) et choisissez
`assets/sprites/piece.png` dans le dossier du projet. Ensuite, ++ctrl+s++
réécrit ce fichier sans rien demander ; **Fichier → Enregistrer sous…**
(++ctrl+shift+s++) en crée un autre.

!!! warning "Ce qui est enregistré"
    L'enregistrement produit un **PNG, tous calques fusionnés** : les calques
    ne sont pas conservés. Un sprite d'une seule image donne un PNG de cette
    image ; un sprite animé, une **planche** (toutes les images côte à côte,
    sur la même grille que la planche importée s'il en vient une).

### Retoucher une planche existante

**Fichier → Ouvrir** ouvre une image comme un sprite d'une seule image. Pour
une planche (par exemple 3 images × 4 directions de 16 px),
**Fichier → Importer une planche…** demande la taille d'une image —
devinée d'après la taille de la planche — et la découpe en images de
l'animation, de gauche à droite puis de haut en bas. ++ctrl+s++ réécrit
ensuite la planche avec la même disposition, et SpritEd la redécoupe à
l'ouverture suivante de l'éditeur.

## 3. Le placer dans la scène

Ouvrez **ScenEd**. Dans le panneau **Projet** (sous la hiérarchie), dépliez
`assets/sprites` :

- **glissez** `piece.png` dans la vue : une entité « piece » est créée à
  l'endroit du dépôt, avec un composant **Sprite** qui affiche l'image ;
- ou **double-cliquez** dessus : l'entité est créée au centre de la scène.

Pour changer l'image d'une entité existante, glissez un fichier sur le champ
**Ressource** de son composant Sprite, dans l'**Inspecteur**, ou utilisez son
bouton « … ». Le chemin est enregistré relativement au projet
(`assets/sprites/piece.png`), qui reste ainsi déplaçable.

## 4. Ajuster

Dans l'Inspecteur :

- **Transform** : position, rotation, échelle (une pièce de 16 px à l'échelle 3
  mesure 48 px dans la scène) ;
- **Sprite** : opacité et teinte ;
- **Ajouter un composant** : collider, corps rigide, script…

Dans la vue, l'outil **Sélection** (++q++) déplace l'entité ; ses poignées la
redimensionnent (si elle a un collider) ou la font tourner. Activez l'**aimant**
pour caler les positions sur la grille. ++ctrl+z++ annule.

Enregistrez la scène avec ++ctrl+s++.
