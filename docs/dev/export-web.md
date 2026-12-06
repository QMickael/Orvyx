# Étude : exporter un jeu pour le navigateur

*Étude du ticket 11.7 (décembre 2026). Elle décrit l'état des outils à cette
date : à revoir avant de lancer le travail.*

## En bref

**Oui, l'export web vaut la peine, avec pyglet 3 et Pyodide.** C'est la
seule voie qui garde un seul moteur : le jeu qui tourne dans le navigateur
est le même code que celui de `orvyx run` et de `orvyx build`. Les autres
voies imposent de réécrire le rendu (pygbag) ou tout le moteur (autre moteur
de rendu). La recommandation est de commencer par **un ticket de preuve de
concept** (un projet neuf, puis la démo, dans Chromium) avant de bâtir la
commande `orvyx export --platform web`.

## Ce que le moteur demande

Le runtime d'Orvyx (`orvyx/runtime`, `orvyx/core`) est en Python pur. Ses
dépendances :

| Dépendance | Rôle | Dans le navigateur |
|---|---|---|
| pyglet 3 | fenêtre, rendu, son, entrées | backend Pyodide intégré (WebGL 2, Web Audio, manettes du navigateur) |
| pymunk 7 | physique | roues wasm pour Pyodide publiées (7.2.0) |
| Pillow | images | paquet officiel de Pyodide |
| platformdirs | dossier des données du joueur | inutile : stockage du navigateur à la place |

Le runtime ne lance ni fil ni sous-processus. Il n'appelle OpenGL
directement que dans `capture.py` (outil de test, sans objet dans un
navigateur). Il dessine seulement par l'API de pyglet (sprites, formes,
textes), ce qui évite d'avoir à réécrire des shaders pour WebGL.

## Les voies étudiées

### 1. pyglet 3 dans Pyodide (recommandée)

pyglet 3 contient un backend navigateur : fenêtre `pyglet.window.emscripten`,
rendu `pyglet.graphics.api.webgl`, boucle asynchrone `pyglet.app.async_app`
(cadencée par `requestAnimationFrame`), son `pyglet.media.drivers.pyodide_js`,
manettes `pyglet.input.emscripten` et stockage persistant (`pyglet.storage`,
synchronisé avec le navigateur). La version épinglée par Orvyx
(3.0.dev13) l'a déjà.

**Faisabilité** : bonne sur le papier. Aucune brique du moteur n'est
incompatible.

**Limites connues** :

- pyglet 3 est encore en préversion, et sa documentation dit que le support
  du navigateur est encore en cours de développement. Il n'est testé
  automatiquement que dans Chromium.
- Pyodide doit tourner sur le fil principal de la page (pas dans un Web
  Worker) : un calcul long fige la page.
- La boucle de jeu devient asynchrone : `launch_project` doit avoir une
  variante `async` (pas de `pyglet.app.run()` bloquant).
- Premier chargement lourd : l'interpréteur Pyodide, pymunk, Pillow et pyglet
  font entre 15 et 25 Mo à télécharger avant que le jeu démarre (le
  navigateur les garde ensuite en cache).
- CPython compilé en wasm est environ 2 à 3 fois plus lent qu'en natif. Les
  scènes de la démo sont petites, mais l'IA et la physique de grandes
  scènes seront à mesurer.
- Le son ne démarre qu'après un premier geste du joueur (règle des
  navigateurs), tout comme le plein écran : le menu titre s'en charge
  naturellement.
- Les sauvegardes et les réglages du joueur doivent passer par
  `pyglet.storage` au lieu de `platformdirs` (`runtime/paths.game_user_dir`).
- Les scripts du projet sont chargés depuis les fichiers du jeu : ils
  marchent si les données sont copiées dans le système de fichiers de
  Pyodide. Un script qui importe un module absent de Pyodide échoue.
- Le rechargement à chaud des scripts et le fichier d'état de l'éditeur
  n'ont pas de sens dans un navigateur : ils restent désactivés, comme dans un
  exécutable.

### 2. pygbag

pygbag empaquette des jeux **pygame-ce** pour le navigateur (SDL2 compilé
en wasm). Il ne gère pas pyglet : il faudrait réécrire le rendu, le son et les
entrées d'Orvyx pour pygame, puis maintenir deux moteurs. **Écarté.**

### 3. Un autre moteur de rendu

Traduire les projets Orvyx vers un moteur web (Phaser, Godot exporté en
HTML5…) ferait perdre les scripts Python, et chaque fonction du moteur
serait à écrire deux fois. **Écarté.**

## Effort estimé (voie 1)

1. **Preuve de concept** : une page HTML qui charge Pyodide, installe pyglet,
   pymunk et Orvyx, copie un projet neuf dans le système de fichiers et lance
   une boucle asynchrone. Mesurer la taille, le temps de chargement et
   l'image par seconde de la démo. *Un ticket.*
2. **Moteur** : `launch_project` asynchrone, données du joueur dans
   `pyglet.storage`, chemins des données du jeu. *Un ticket.*
3. **Commande** : `orvyx export PROJET --platform web` écrit un dossier
   autonome (`index.html`, archive des données, roues) qu'on peut ouvrir avec
   un simple serveur HTTP ou publier (itch.io, GitHub Pages). Menu **Jeu →
   Exporter pour le web** dans l'éditeur. *Un ticket.*
4. **Test automatique** : le même test de démarrage que pour `orvyx build`
   (`ORVYX_SELF_TEST`, voir ci-dessous), lancé dans Chromium sans écran.
   *Un ticket.*

Soit environ quatre tickets, dont le premier décide de la suite : si les
performances ou la taille sont mauvaises sur la démo, on s'arrête là.

## Recommandation

- Faire l'export web avec **pyglet 3 + Pyodide**, en commençant par la preuve
  de concept.
- Le placer **après l'isométrique** (11.12, 11.13), pour que les démos du
  Sprint 12 puissent servir de jeux de mesure.
- Revoir l'épinglage de pyglet au même moment : le support web progresse à
  chaque préversion.

## Test du build natif

Le ticket 11.7 ajoute aussi le test de bout en bout de `orvyx build`
(`tests/test_export.py`, marqueur `build`). Il construit une copie de la démo,
vérifie le paquet produit (exécutable, `.desktop`, toutes les données du jeu)
puis lance l'exécutable avec `ORVYX_SELF_TEST=1` : le jeu démarre sans fenêtre
visible, fait une image puis quitte en écrivant
`[Orvyx] Test de démarrage réussi`. Il est ignoré si PyInstaller ou la démo
manquent. Ce test a trouvé deux bogues, corrigés : les dossiers `items/` et
`quests/` n'étaient pas embarqués, et un Orvyx installé en mode éditable
(`pip install -e`) donnait un exécutable qui plantait au démarrage
(`platformdirs` manquant).
