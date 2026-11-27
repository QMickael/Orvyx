# Coder avec CodEd

**CodEd** est l'éditeur de code de l'éditeur Orvyx, pensé pour Python.

## L'explorateur

À gauche, l'**Explorateur** montre le dossier du projet ouvert. Un clic ouvre
un fichier ; le clic droit crée un fichier ou un dossier, renomme, supprime ou
copie le chemin. Les fichiers ouverts sont mis en avant.

Sans projet, **Fichier → Ouvrir un dossier…** (++ctrl+k++ puis ++ctrl+o++)
permet de travailler sur n'importe quel dossier ; **Fermer le dossier** revient
au projet.

## Écrire du code

CodEd s'appuie sur [pyright](https://github.com/microsoft/pyright), qui analyse
le dossier de travail (son état s'affiche dans la barre d'état : « LSP ✓ pyright ») :

- **complétion** pendant la frappe ;
- **erreurs** soulignées, avec le message au survol ;
- **aide au survol** d'un nom ;
- **aller à la définition** : ++f12++.

L'éditeur ferme automatiquement parenthèses et guillemets, commente ou
décommente la sélection (++ctrl+slash++), et indente avec ++tab++ / ++shift+tab++.

## Rechercher, formater

- ++ctrl+f++ : rechercher et remplacer (casse, expressions régulières) ;
- ++ctrl+shift+f++ : formater le fichier avec [ruff](https://docs.astral.sh/ruff/)
  (fait aussi à chaque enregistrement).

## La structure du fichier

Le panneau **Structure du fichier** (++ctrl+shift+o++) liste les classes,
fonctions, méthodes et constantes du fichier affiché ; un clic y amène le
curseur.
