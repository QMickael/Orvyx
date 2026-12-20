# Formato de un proyecto

Un proyecto Orvyx es una carpeta; ningún archivo está oculto ni es binario,
todo se puede versionar con git.

## El manifiesto `.orvyx` {#le-manifeste-orvyx}

Archivo JSON en la raíz, con el nombre del proyecto:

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

`render_mode` vale `nearest` (pixel art, por defecto en un proyecto nuevo) o
`linear` (escalado suave, para imágenes detalladas); si falta: `linear`. En
`linear`, el motor da a los píxeles transparentes de cada imagen el color de
su vecino visible: ni borde oscuro alrededor de los sprites ni juntas entre
casillas contiguas cuando el zoom no es entero.
`view` (opcional) recuerda la vista elegida al crear el proyecto:
`orthogonal` (por defecto) o `isometric`; TileMapEd la propone para los mapas
nuevos.
La primera escena de `scenes` es la que carga el juego. `transition` ajusta
el fundido de los cambios de escena (ver [Transiciones de
escena](moteur.md#transitions-de-scene)); si falta, son 0,3 s a negro.

La sección opcional `input` ajusta los [controles](moteur.md#commandes):
cambia las teclas de las acciones del motor o añade otras.

```json
"input": {
  "dash": {"keys": ["LSHIFT"], "buttons": ["b"], "label": "Foncer"},
  "attack": {"keys": ["K"]}
}
```

## Las escenas `.scene` {#les-scenes-scene}

JSON: nombre, tamaño, color de fondo y árbol de entidades. Cada entidad tiene
un identificador estable (`uid`), un nombre, indicadores (visible,
bloqueada), componentes (`type_id` + propiedades) e hijos.

Las rutas de archivo (imagen de un sprite…) son **relativas a la raíz del
proyecto** cuando el archivo está en el proyecto:
`assets/sprites/jugador.png`.

## Los mapas `.tmj` {#les-cartes-tmj}

Formato JSON de [Tiled](https://doc.mapeditor.org/en/latest/reference/json-map-format/),
legible por Tiled y por la mayoría de los motores. Las rutas de los tilesets
son **relativas al archivo del mapa** (`../tilesets/village.png`).

El componente *Renderizador de tilemap* de una escena lee los `.tmj`, los
`.json` de Tiled y el formato nativo `.omap`.

## Los sprites {#les-sprites}

SpritEd guarda PNG: una imagen, o una hoja para un sprite animado (ver el
[tutorial](../tutoriels/sprite-dans-une-scene.md)). También exporta GIF y
hojas PNG. El modelo conoce además un formato nativo `.osprite` (capas y
animación), que el editor aún no utiliza.

## Los menús `menus/*.json` {#les-menus-menusjson}

Opcionales. Cada archivo describe una pantalla del juego; `menus/title.json`,
`menus/pause.json`, `menus/options.json`, `menus/inventory.json`,
`menus/shop.json` y `menus/defeat.json` sustituyen a los menús del motor. El
formato se describe en [Menús propios](moteur.md#menus-a-soi); ScreenEd los
construye sin escribir JSON.

## Los objetos `items/*.json` {#les-objets-itemsjson}

Opcionales. Un archivo por objeto del juego; su nombre de archivo es el
identificador del objeto (`items/potion.json` → `potion`):

```json
{"name": "item.potion", "description": "item.potion.desc",
 "icon": "assets/items/potion.png", "stack": true, "price": 10,
 "use": [{"action": "heal", "amount": 3}], "consume": true}
```

`name` y `description` son textos o claves de los archivos de idioma;
`stack`: se pueden tener varios; `use`: acciones cuando el jugador lo usa;
`consume`: usarlo lo retira. **Juego → Objetos del juego…** los edita sin
abrir JSON (ver [Inventario](moteur.md#inventaire)).

## Las misiones `quests/*.json` {#les-quetes-questsjson}

Opcionales. Un archivo por misión; su nombre de archivo es el identificador
de la misión (`quests/pont.json` → `pont`):

```json
{"title": "quest.pont", "description": "quest.pont.desc",
 "steps": ["quest.pont.1", "quest.pont.2"]}
```

`title` (obligatorio), `description` y cada paso de `steps` son textos o
claves de los archivos de idioma. **Juego → Misiones del juego…** las edita
sin abrir JSON (ver [Diario de misiones](moteur.md#journal-de-quetes)).

## `main.py` {#mainpy}

Punto de entrada del juego, creado con el proyecto: carga el proyecto y abre
la ventana del motor. Es lo que ejecutan `orvyx run`, el botón **Ejecutar el
juego** y el ejecutable compilado.
