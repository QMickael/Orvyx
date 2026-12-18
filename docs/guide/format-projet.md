# Format d'un projet

Un projet Orvyx est un dossier ; aucun fichier n'est caché ni binaire, tout se
versionne avec git.

## Le manifeste `.orvyx`

Fichier JSON à la racine, nommé d'après le projet :

```json
{
  "name": "aventure",
  "title": "aventure",
  "author": "",
  "version": "0.1",
  "template": "Platformer",
  "icon": "",
  "engine": {
    "width": 1280, "height": 720, "fps": 60,
    "fullscreen": false, "render_mode": "nearest", "gravity": true,
    "transition": {"duration": 0.3, "color": "#000000"}
  },
  "i18n": {"default": "en", "languages": ["en"]},
  "scenes": ["scenes/main.scene"],
  "assets": {"sprites": [], "tilemaps": [], "sounds": []}
}
```

`render_mode` vaut `nearest` (pixel art, par défaut pour un nouveau projet) ou
`linear` (mise à l'échelle lisse, pour des images détaillées) ; absent : `linear`.
En `linear`, le moteur donne aux pixels transparents de chaque image la couleur
de leur voisin visible : pas de liseré sombre autour des sprites ni de joint
entre les tuiles qui se touchent quand le zoom n'est pas entier.
`view` (facultatif) rappelle la vue choisie à la création : `orthogonal` (par
défaut) ou `isometric` ; TileMapEd la propose pour les nouvelles cartes.
La première scène de `scenes` est celle que charge le jeu. `transition` règle
le fondu des changements de scène (voir [Transitions de
scène](moteur.md#transitions-de-scene)) ; absent, c'est 0,3 s au noir.

La section facultative `input` règle les [commandes](moteur.md#commandes) :
elle change les touches des actions du moteur ou en ajoute.

```json
"input": {
  "dash": {"keys": ["LSHIFT"], "buttons": ["b"], "label": "Foncer"},
  "attack": {"keys": ["K"]}
}
```

## Les scènes `.scene`

JSON : nom, taille, couleur de fond et arbre des entités. Chaque entité a un
identifiant stable (`uid`), un nom, des drapeaux (visible, verrouillé), des
composants (`type_id` + propriétés) et des enfants.

Les chemins de fichiers (image d'un sprite…) sont **relatifs à la racine du
projet** quand le fichier est dans le projet : `assets/sprites/joueur.png`.

## Les cartes `.tmj`

Format JSON de [Tiled](https://doc.mapeditor.org/fr/latest/reference/json-map-format/),
lisible par Tiled et par la plupart des moteurs. Les chemins des jeux de
tuiles sont **relatifs au fichier de la carte** (`../tilesets/village.png`).

Le composant *Rendu de tilemap* d'une scène lit les `.tmj`, les `.json` de
Tiled et le format natif `.omap`.

## Les sprites

SpritEd enregistre des PNG : une image, ou une planche pour un sprite animé
(voir le [tutoriel](../tutoriels/sprite-dans-une-scene.md)). Il exporte aussi
des GIF et des planches PNG. Le modèle connaît aussi un format natif `.osprite` (calques et
animation), que l'éditeur n'utilise pas encore.

## Les menus `menus/*.json`

Facultatifs. Chaque fichier décrit un écran du jeu ; `menus/title.json`,
`menus/pause.json`, `menus/options.json`, `menus/inventory.json`, `menus/shop.json` et
`menus/defeat.json`
remplacent les menus du moteur.
Le format est décrit dans [Menus à soi](moteur.md#menus-a-soi) ; ScreenEd
les construit sans écrire de JSON.

## Les objets `items/*.json`

Facultatifs. Un fichier par objet du jeu, son nom de fichier est
l'identifiant de l'objet (`items/potion.json` → `potion`) :

```json
{"name": "item.potion", "description": "item.potion.desc",
 "icon": "assets/items/potion.png", "stack": true, "price": 10,
 "use": [{"action": "heal", "amount": 3}], "consume": true}
```

`name` et `description` sont des textes ou des clés des fichiers de langue ;
`stack` : on peut en avoir plusieurs ; `use` : actions quand le joueur
l'utilise ; `consume` : l'utiliser le retire. **Jeu → Objets du jeu…** les
édite sans ouvrir de JSON (voir [Inventaire](moteur.md#inventaire)).

## Les quêtes `quests/*.json`

Facultatives. Un fichier par quête, son nom de fichier est l'identifiant de la
quête (`quests/pont.json` → `pont`) :

```json
{"title": "quest.pont", "description": "quest.pont.desc",
 "steps": ["quest.pont.1", "quest.pont.2"]}
```

`title` (obligatoire), `description` et chaque étape de `steps` sont des
textes ou des clés des fichiers de langue. **Jeu → Quêtes du jeu…** les édite
sans ouvrir de JSON (voir [Journal de quêtes](moteur.md#journal-de-quetes)).

## `main.py`

Point d'entrée du jeu, créé avec le projet : il charge le projet et ouvre la
fenêtre du moteur. C'est lui que lancent `orvyx run`, le bouton
**Lancer le jeu** et l'exécutable construit.
