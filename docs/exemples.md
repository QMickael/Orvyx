# Exemples

Orvyx est livré avec huit petits jeux complets, faits sans script de jeu :
tout passe par les composants, les cartes, les dialogues, les quêtes et les
menus du projet. Ils sont là pour jouer, et surtout pour voir comment un jeu
de chaque genre est construit.

## Les ouvrir

- **Dans l'éditeur** : le lanceur de projets → **Exemples** ; choisir un jeu,
  puis **Copier et ouvrir…** et un dossier. L'exemple y est copié (`village`,
  puis `village 2`… s'il y est déjà) et ouvert ; **F5** le lance.
- **En ligne de commande** : `orvyx example` liste les exemples ;
  `orvyx example village ~/jeux` copie « Le Village » dans `~/jeux/village`,
  puis `orvyx run ~/jeux/village` le lance.

Les exemples installés avec le paquet (`orvyx/examples/`) ne sont jamais
modifiés : on travaille toujours sur une copie. Pas besoin de réseau.

## Les jeux

| Dossier | Jeu | Genre | Ce qu'il montre |
|---|---|---|---|
| `platformer` | Hop Hop | plateforme | trois niveaux, plateformes mobiles, pics, limaces à écraser, pièces, drapeaux de reprise — [détails](guide/moteur.md#la-demo-hop-hop) |
| `brawler` | Baston ! | beat'em up | défilement latéral, enchaînements, garde, vagues d'ennemis dans des arènes, boss à états — [détails](guide/moteur.md#la-demo-baston) |
| `shmup` | Escadrille | shoot'em up | défilement automatique, tirs en éventail et visés, ennemis qui attendent l'écran, amélioration du tir, boss en spirale — [détails](guide/moteur.md#la-demo-escadrille) |
| `tower_defense` | Les Remparts | tower defense | deux cartes, tours à construire, améliorer et vendre, vagues de gobelins et d'orcs, drapeau pour appeler la vague suivante — [détails](guide/moteur.md#la-demo-les-remparts) |
| `racing` | Grand Prix | course vue de dessus | deux circuits, adversaires, tours, chronos et meilleur tour, herbe, boue et glace, compte à rebours — [détails](guide/moteur.md#la-demo-grand-prix) |
| `strategy` | Deux Rives | stratégie en temps réel | deux cartes, récolte, construction, formation, adversaires menés par l'ordinateur, brouillard de guerre, minicarte — [détails](guide/moteur.md#la-demo-deux-rives) |
| `dungeon` | Le Donjon | vue de dessus | clés et portes, leviers et dalles, coffres, bloc à pousser, boss — [détails](guide/moteur.md#la-demo-le-donjon) |
| `village` | Le Village | isométrique | quête, colline et escalier, objets tuiles triés et estompés, intérieur en carte décalée, souris — [détails](guide/moteur.md#la-demo-le-village) |

Chaque exemple est vérifié par les tests du dépôt (`tests/test_exemples.py`) :
`orvyx check` sans problème, quelques secondes de jeu sans fenêtre et une
capture comparée à une image de référence ; un joueur automatique finit en
plus chaque jeu de bout en bout (`tests/test_demo_*.py`). Les exemples sont
écrits par les outils `tools/examples/*.py` du dépôt.
