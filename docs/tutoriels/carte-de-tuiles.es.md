# Un mapa de casillas

**TileMapEd** dibuja mapas hechos de casillas, en el formato JSON de
[Tiled](https://www.mapeditor.org/) (`.tmj`): un mapa creado en Orvyx se abre
en Tiled, y al revés.

## 1. Crear el mapa {#1-creer-la-carte}

1. Abre **TileMapEd**.
2. **Archivo → Nuevo mapa…** (++ctrl+n++): ancho y alto en casillas, tamaño
   de una casilla en píxeles (propuesto según el ajuste «Tamaño de las
   casillas»).

## 2. Añadir un tileset {#2-ajouter-un-jeu-de-tuiles}

Un tileset (juego de casillas) es una imagen cortada en celdas. En el panel
**Tilesets**, el botón **+** importa una imagen PNG; sus casillas aparecen en
el panel.

Haz clic en una casilla para elegirla. Arrastrando sobre varias casillas,
eliges un **patrón** que colocar de una vez con el **Sello** (++t++).

## 3. Dibujar {#3-dessiner}

| Herramienta | Atajo | Efecto |
|---|---|---|
| Lápiz | ++b++ | coloca la casilla elegida |
| Goma | ++e++ | borra |
| Relleno | ++f++ | rellena la zona contigua |
| Selección | ++s++ | selección rectangular |
| Cuentagotas | ++i++ | elige la casilla bajo el cursor |
| Sello | ++t++ | coloca el patrón elegido |

Para moverte por el mapa: clic central, o ++space++ + clic izquierdo. La
rueda hace zoom alrededor del cursor; ++g++ muestra u oculta la cuadrícula.

## 4. Las capas {#4-les-calques}

El panel **Capas** las apila: capas de casillas, de objetos (zonas, puntos) y
de imágenes. Cada capa tiene su visibilidad, su bloqueo y su opacidad; un
doble clic la renombra, el clic derecho la duplica o la elimina. Las
herramientas dibujan en la capa activa.

## 4 bis. Muros, puertas y zonas: los objetos {#4-bis-murs-portes-et-zones-les-objets}

Las capas de objetos no se dibujan en el juego: le dicen al motor dónde
están los muros (capa llamada «Collisions») y las zonas (las demás capas).
Añade una capa de objetos (**+** del panel Capas) y luego:

| Herramienta | Atajo | Gesto |
|---|---|---|
| Objeto rectángulo, elipse | ++r++, ++c++ | arrastrar; un clic = una casilla |
| Objeto punto | ++p++ | clic (en el centro de la casilla) |
| Objeto polígono | ++o++ | un clic por vértice; doble clic o ++enter++ para terminar |
| Selección de objetos | ++v++ | clic para elegir, arrastrar para mover |

Con la selección: los cuadrados de las esquinas redimensionan, el círculo de
arriba gira el objeto sobre su centro (++shift++: de 15° en 15°),
++delete++ lo elimina, las flechas lo desplazan un píxel (++shift++: una
casilla). Los objetos se ajustan a la cuadrícula (botón imán; con ++ctrl++
pulsado: sin ajuste).

El panel **Objeto** muestra el nombre, la posición, el tamaño, la rotación y
las **propiedades** del objeto elegido. El **+** de su cabecera propone las
que lee el motor:

- `cible` y `arrivee`: una **puerta** (escena de llegada, nombre del objeto
  donde aparece el jugador);
- `dialogue`: un cartel que se lee con la tecla Acción;
- `particules` (y `debit`): un efecto, por ejemplo `fumée` (humo) en una
  chimenea;
- `meteo` (y `intensite`, `fondu`): una zona que cambia el clima cuando el
  jugador entra, por ejemplo `pluie` (lluvia) a la entrada de un bosque;
- `action` y `action_sortie`: acciones cuando el jugador entra y sale;
  `graphe`: lo mismo con un grafo de nodos de LogicEd (eventos `enter` y
  `exit`).

«Otra propiedad…» añade una libre, que tus scripts pueden leer.

!!! note
    Los nombres y valores de las propiedades son palabras clave del motor:
    se escriben así, sea cual sea el idioma del editor.

## 5. Guardar y exportar {#5-enregistrer-et-exporter}

- **Archivo → Guardar** (++ctrl+s++) / **Guardar como…** (++ctrl+shift+s++):
  un archivo `.tmj`, por ejemplo en `assets/tilemaps/`;
- **Archivo → Exportar**: una imagen PNG del mapa, o JSON.

**Mapa → Redimensionar…** cambia el tamaño del mapa (las casillas que quedan
fuera del nuevo tamaño se pierden).

## 6. Colocar el mapa en una escena {#6-placer-la-carte-dans-une-scene}

En ScenEd, añade una entidad y luego el componente **Renderizador de tilemap**
en el inspector; elige el archivo `.tmj` (o arrástralo desde el panel
Proyecto al campo). El mapa aparece en la vista, **con la esquina superior
izquierda en la posición de la entidad**, a la escala del Transform, detrás
de las demás entidades. Se actualiza cuando lo guardas en TileMapEd.

Solo se dibujan las capas de casillas y de imágenes: las capas de objetos
(colisiones, eventos) no se ven en el juego.

!!! tip
    Bloquea la entidad del mapa (candado de la jerarquía): un clic en la
    vista seleccionará entonces las entidades colocadas encima, no el mapa.
