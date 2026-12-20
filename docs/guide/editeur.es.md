# El editor

## La ventana {#la-fenetre}

- **Lanzador de proyectos** (al iniciar, o **Juego → Lanzador de
  proyectos…**, Ctrl+Alt+O): proyectos recientes, nuevo proyecto, abrir una
  carpeta, y los [ejemplos](../exemples.md) incluidos, para copiarlos y
  abrirlos.
- **Menú Juego**: proyectos (lanzador, nuevo, importar, cerrar), guardar
  todo, ejecutar, comprobar, objetos del juego, misiones del juego, compilar
  y exportar el juego, salir.
- **Menú Ajustes → Preferencias**: ver [Preferencias](#preferences).
- **Barra de la izquierda**: los siete editores; debajo, **Guardar todo**,
  **Ejecutar el juego** / **Detener el juego** y **Compilar el juego** (el
  martillo: un ejecutable, ver [la línea de comandos](ligne-de-commande.md)).

Cada editor tiene sus propios menús, su barra de herramientas y su barra de
estado. Sus **paneles** (jerarquía, capas, explorador…) se mueven, se
desacoplan en ventanas o se cierran; el menú **Vista** del editor los vuelve
a abrir. La disposición se recuerda de una sesión a otra, igual que los
archivos abiertos, la pestaña mostrada y el tamaño de la ventana.

### Listas de opciones {#listes-de-choix}

Los campos que nombran algo del proyecto proponen una lista en lugar de un
nombre que escribir: escenas, menús, sonidos, claves de diálogo y de texto,
variables ya usadas, entidades de la escena, objetos de los mapas (zona de
deambular, ruta de patrulla, punto de llegada). Siempre se puede escribir un
nombre; la lista se filtra a medida.

| Dónde | Campos |
|---|---|
| Inspector de ScenEd | Cerebro: zona de deambular, ruta de patrulla; Dialogue: clave |
| Estados de la IA | zona, patrulla, acciones de entrada y de salida, condiciones de las transiciones |
| Acciones (en todas partes) | `var`, `entity`, `scene`, `spawn` (objetos de la escena elegida), `path` (sonidos), `key` (diálogos), `menu`, `to`, `effect`, `item`, `quest` |
| Condiciones (en todas partes) | variable, escena, zona, objeto, misión |
| TileMapEd, propiedades | `cible`, `arrivee` (objetos de la escena de destino), `dialogue`, `particules`, `meteo`, `graphe` |
| LogicEd, eventos | acciones de entrada (`pressed:dash`…), zonas (`enter:Pont`) |
| ScreenEd | texto de un elemento (claves de texto), acciones, condición «Visible si» |

Un valor **desconocido** se escribe en rojo, con una información emergente:
una escena, un diálogo o un objeto que no existen, o una variable que lee una
condición sin que ninguna acción ni ningún script le dé un valor (la
condición sería siempre falsa). Escribir una variable nueva (`set`) no se
señala, y un texto de menú solo se señala si parece una clave
(`menu.credits`). Las listas se vuelven a leer cuando cambia un archivo del
proyecto; LangEd y ScenEd añaden lo que aún no está guardado (diálogos,
entidades, mapas de la escena abierta).

### Objetos del juego {#objets-du-jeu}

**Juego → Objetos del juego…** abre la lista de objetos (`items/*.json`): ＋
crea uno (su identificador se convierte en el nombre del archivo), － lo
elimina. Para el objeto elegido: nombre y descripción (un texto, o una clave
de los archivos de idioma, con su traducción debajo), icono (una imagen del
proyecto, con su vista previa), apilable, precio, se gasta al usarlo, y las
acciones al usarlo (el mismo editor que en LangEd). Cada cambio se guarda en
el acto. Ver [Inventario](moteur.md#inventaire).

### Ajustes del juego {#parametres-du-jeu}

**Juego → Ajustes del juego** abre los ajustes del manifiesto. La pestaña
**Controles** muestra una fila por acción: las del motor (`move_up`,
`attack`, `pause`…), luego las del proyecto, con sus teclas y su mando. ＋
añade una acción del proyecto (`dash`, `interact`…), － la quita;
**Asignaciones por defecto** devuelve a una acción del motor sus teclas
originales. Para la acción elegida:

- **Nombre que ve el jugador**: el de la página «Controles» de las opciones
  (un texto, o una clave de los archivos de idioma);
- **Teclas**: **Añadir una tecla…** espera a que pulses la tecla deseada
  (Esc cancela); **Quitar la tecla** quita la elegida;
- **Mando**: los botones y los ejes (direcciones de los sticks y de la
  cruceta, gatillos) que marcar.

Una tecla o un botón asignado a varias acciones del juego se escribe en rojo,
con la lista de conflictos bajo la tabla. «Cancelar» (`cancel`) solo sirve en
los menús: puede compartir una tecla con una acción del juego. Cada cambio se
guarda en el acto en el manifiesto (sección `input`).

### Misiones del juego {#quetes-du-jeu}

**Juego → Misiones del juego…** abre la lista de misiones
(`quests/*.json`): ＋ crea una (su identificador se convierte en el nombre
del archivo), － la elimina. Para la misión elegida: título y descripción (un
texto, o una clave de los archivos de idioma, con su traducción debajo), y
después la lista de pasos: ＋ añade un paso tras el elegido, － lo quita, ↑ y
↓ lo mueven; un doble clic modifica su texto. Cada cambio se guarda en el
acto. Las acciones `quest_start`, `quest_step`, `quest_done` y las
condiciones `quest_active`, `quest_done` se eligen en el editor de acciones
(LangEd, ScreenEd, estados de la IA), con la lista de misiones del proyecto.
Ver [Diario de misiones](moteur.md#journal-de-quetes).

### Comprobar el proyecto {#verifier-le-projet}

**Juego → Comprobar el proyecto** lo guarda todo y luego busca referencias
rotas, que si no solo se verían en el juego:

- una puerta (`cible`, acción `goto`) hacia una escena que no existe, o un
  punto de llegada que no existe en el mapa de esa escena;
- una imagen, un sonido, una fuente, un mapa o un script que no se encuentran
  (manifiesto, componentes, tilesets, menús);
- un diálogo desconocido (componente Dialogue, propiedad `dialogue`, acción
  `dialog`, `goto` de un diálogo), un menú desconocido (`open_menu`), un
  efecto de partículas o de clima desconocido;
- una zona de deambular o una ruta de patrulla de la IA que no está en los
  mapas de la escena, un estado de IA no válido;
- una acción o una condición mal escrita (JSON no válido, ajuste que falta),
  o una entidad, un objeto de mapa, un objeto del juego o una misión que
  nombra y que no existe;
- un objeto del juego o una misión ilegible o mal formados (una misión sin
  título, pasos que no son textos);
- un grafo de nodos ilegible, un nodo no válido, un enlace imposible, un
  bucle, o un grafo lanzado (acción `graph`) que falta o no tiene el evento
  deseado;
- un error de sintaxis en un script.

Son **errores**. Las **advertencias** señalan más bien un olvido: traducción
que falta, estado de IA nunca alcanzado, rama de diálogo imposible, nodo que
ningún evento ejecuta, texto de menú que parece una clave desconocida.

Un doble clic en un problema abre su archivo en el lugar correcto: la entidad
en ScenEd (y el estado erróneo en el panel de estados de la IA), el objeto en
TileMapEd, el diálogo o el texto en LangEd, el elemento en ScreenEd, el nodo
en LogicEd, la línea en CodEd. **Volver a comprobar** relanza la comprobación
tras corregir. La misma comprobación existe en la línea de comandos:
`orvyx check`.

## ScenEd {#scened}

Compone las escenas del juego.

- **Jerarquía**: el árbol de entidades. Por defecto, las **agrupa por
  tipo**: Mundo (cámara, mapa, bandos, ambiente), Edificios, Unidades,
  Recursos, Personajes, Objetos, Otros; edificios y unidades por bando cuando
  la escena tiene varios; tres o más entidades con el mismo nombre seguido de
  un número («Árbol 1», «Árbol 2»…) se reúnen, plegadas («Árbol ×120»). El
  ojo de un grupo muestra u oculta todo el grupo; clic derecho en un grupo:
  **Elegir todo el grupo**. El botón de capas de la cabecera vuelve al
  **orden de la escena**, donde se arrastra y suelta para cambiar el padre o
  el orden. Un clic en el ojo o en el candado oculta o bloquea una entidad;
  doble clic o ++f2++ para renombrar; clic derecho para añadir un hijo,
  duplicar, eliminar.
- **Vista**: la escena y sus entidades (mapas, sprites, colisionadores,
  cámaras). Herramientas Seleccionar, Mover, Desplazar, Zoom; cuadrícula,
  imán, visualización de colisionadores, cámaras y nombres. Una entidad
  animada (componente Animation) se dibuja con su primer fotograma en reposo,
  como la muestra el juego, no con toda su hoja. Una entidad sin imagen
  (música, clima, partículas, grupo…) es una **insignia** redonda con el
  icono de su tipo; las insignias colocadas en el mismo sitio se alinean una
  al lado de otra. Una cámara muestra el marco de su vista, con su insignia
  en la esquina: ya no tapa al jugador al que sigue, y se elige por su
  insignia. Cada nombre se coloca donde no se solapa con otro nombre ni con
  una insignia; **Vista → Mostrar todos los nombres**, desmarcada, solo
  muestra el de la entidad bajo el ratón y el de la selección.

    ![La escena del pueblo de la demo en ScenEd](images/scened-village.png)
- **Inspector**: los componentes de la entidad seleccionada — Transform,
  Sprite, Cuerpo rígido, Colisionador de caja o de círculo, Cámara, Script,
  Logic (un [grafo de nodos](#logiced) conectado a la entidad), Fuente de
  audio, Renderizador de tilemap, Partículas (botón **Vista previa…**: el
  efecto animado, ajustado con deslizadores, ver
  [Partículas](moteur.md#apercu)).
- **Proyecto**: los archivos del proyecto. Doble clic en una escena para
  abrirla; arrastra una imagen a la vista para crear una entidad Sprite.
- **Estados de la IA** (bajo la vista): la máquina de estados del componente
  Cerebro de la entidad seleccionada, en nodos (estados, acciones de entrada
  y de salida) y enlaces (transiciones), en el mismo editor de grafos que
  [LogicEd](#logiced) (ver [Estados y
  transiciones](moteur.md#etats-et-transitions)).

Todos los cambios se deshacen (++ctrl+z++) y se rehacen (++ctrl+y++ o
++ctrl+shift+z++), en una sola lista para toda la escena: vista, jerarquía,
inspector y Estados de la IA. Tres cambios hechos en tres paneles se deshacen
en orden inverso, sea cual sea el panel donde esté el cursor, incluso en un
campo de texto. Un cambio continuo (arrastrar una entidad o un estado,
escribir un valor, mover un deslizador) se deshace de una vez. El menú
**Edición** y la información emergente dicen lo que se va a deshacer
(«Deshacer: Mover el estado Patrulla»); la barra de estado confirma lo que se
ha deshecho.

### Ver la IA {#voir-lia}

Cuando la entidad seleccionada tiene un Cerebro, la vista dibuja lo que hace:

| Dibujo | Color | Qué |
|---|---|---|
| círculo discontinuo | amarillo | alcance de visión (persecución, huida, prueba «ve al jugador») |
| círculo punteado | rojo | distancia a la que se abandona una persecución |
| zona translúcida | verde | zona de deambular (objeto del mapa); sin zona, círculo del radio de deambular |
| puntos numerados y unidos | acento | ruta de patrulla, en orden (la patrulla vuelve al primero) |
| círculo de raya y punto | naranja | distancia de una transición: «→ Alto: jugador a menos de 40 px» |

Con un estado elegido en el panel «Estados de la IA», solo lo que hace ese
estado; si no, todo lo que hacen sus estados.

**En el juego**: mientras el juego lanzado desde el editor (++f5++,
++shift+f5++) se ejecuta en la escena abierta, el estado en que se encuentra
cada IA se rodea de un halo verde en el panel, con «● en juego»: se ve al
guardia pasar de «Patrulla» a «Alto» cuando el héroe se acerca. El juego
escribe ese estado en un archivo temporal (variable `ORVYX_STATUS_FILE`) que
el editor vuelve a leer; un juego exportado no lo escribe.

### Ver los disparos {#voir-les-tirs}

Cuando la entidad seleccionada tiene un Tirador (ver [Disparos y
desplazamiento](moteur.md#tirs-et-defilement)), la vista dibuja una flecha
por proyectil, desde el cañón (origen del disparo X e Y): una ráfaga en
abanico se ve tal cual. Una línea de puntos prolonga la flecha central hasta
el alcance (velocidad × duración de vida). Cuando la dirección gira con cada
disparo, los tres disparos siguientes se dibujan cada vez más pálidos: la
espiral se intuye antes de ejecutar el juego.

El color dice a quién hieren los proyectiles: rojo al jugador, verde a los
enemigos, naranja a todos. La etiqueta resume el resto: cuándo dispara la
entidad, el alcance, «apunta a su objetivo» (la flecha muestra entonces la
dirección sin objetivo), la rotación.

**Escena → Ejecutar desde esta escena** (++shift+f5++) ejecuta el juego
directamente en la escena mostrada, sin menú de título: práctico para probar
una sala sin recorrer todo el juego. La escena se guarda primero si se ha
modificado. ++f5++ siempre ejecuta el juego desde el principio.

### Consola {#console}

El panel **Consola**, en una pestaña junto a los estados de la IA, muestra lo
que dice el juego lanzado con ▶: sus `print`, sus errores y su registro
(nivel, módulo, mensaje). Los errores aparecen en rojo, las advertencias en
naranja; su número se muestra en la pestaña («Consola (2)»). El registro
sigue siendo legible una vez cerrado el juego.

- La lista de arriba a la izquierda elige los niveles mostrados (todos,
  advertencias y errores, solo errores); el campo de al lado busca en los
  mensajes.
- **Borrar al ejecutar** (marcada por defecto) vacía la consola en cada
  ejecución; desmarcada, las partidas se acumulan. La escoba de la cabecera
  la vacía al instante.
- **Doble clic** en un mensaje que cita un archivo: un error de script (su
  traza de Python), `scripts/coffre.py:12`… El archivo se abre en la línea
  correcta: un script en CodEd, un mapa en TileMapEd. En una traza, la línea
  que cuenta es la del proyecto (el script culpable), no la del motor.
- También se leen allí los errores de un script modificado mientras el juego
  se ejecuta (la versión anterior sigue funcionando), y las advertencias de
  las acciones con lo que las ha provocado: «Action (zona Puits): acción
  desconocida…», «Cambio de escena imposible (puerta Sortie)…».

La consola solo lee: no envía nada al juego.

Cuando la escena contiene un **mapa isométrico**, la vista lo muestra en
rombos y las entidades se colocan **en coordenadas del mapa**: una entidad
tiene los pies en su posición, sus colisionadores son rombos, la cuadrícula
sigue las celdas del mapa y el imán coloca las entidades en el centro de una
celda. Las entidades se dibujan de atrás hacia delante, como en el juego, y
el marco de una cámara se queda dentro del mapa, como en el juego.

## TileMapEd {#tilemaped}

Dibuja mapas de casillas en formato Tiled (`.tmj`): panel **Capas**
(casillas, objetos, imágenes), panel **Tilesets** (imágenes cortadas en
casillas), herramientas lápiz, goma, relleno, selección, cuentagotas, sello;
herramientas de objetos (muros, puertas, zonas, puntos, objetos de casilla) y
panel **Objeto** para sus propiedades. Ver el
[tutorial](../tutoriels/carte-de-tuiles.md).

### Mapas isométricos {#cartes-isometriques}

**Nuevo mapa** propone la orientación: **Ortogonal** (casillas cuadradas),
**Isométrico** (casillas en rombo, el doble de anchas que de altas; se
propone la vista del proyecto) o **Isométrico escalonado** (ver más abajo).
En un mapa isométrico, todo se hace en rombos, como en Tiled: la cuadrícula,
la casilla bajo el ratón, el rectángulo de selección, el sello, la goma y el
relleno. Las casillas conservan su tamaño y se alinean con la parte inferior
de su rombo: un árbol de 64 × 96 sobresale hacia arriba.

Los objetos (muros, puertas, zonas, puntos) se quedan en el **espacio del
mapa**, el del juego: allí una celda es un cuadrado de lado «altura de
casilla». Un rectángulo se dibuja por tanto como un rombo, y el imán los
ajusta a las celdas. Las casillas automáticas se pintan igual. El mapa
guardado sigue siendo un mapa de Tiled normal, que se vuelve a abrir tal cual
en Tiled. **Exportar a PNG** da todo el mapa, incluidas las casillas altas de
la primera fila.

**Isométrico escalonado** (*staggered* de Tiled): rombos al tresbolillo, un
mapa rectangular. Todo se hace también en rombos, pero los objetos están en
píxeles de pantalla, como en Tiled: el imán los ajusta de media celda en
media celda. Un mapa escalonado hecho en Tiled (filas o columnas escalonadas,
pares o impares) se abre y se guarda tal cual.

### Casillas sólidas {#tuiles-solides}

Bajo el panel **Tilesets**, **Sólida** hace infranqueable la casilla
elegida: basta con pintarla, sin muro que dibujar debajo en la capa
«Collisions». El porcentaje ajusta su **huella en el suelo**: 100 % bloquea
toda la celda (agua, un bloque de piedra), menos es un cuadrado centrado (el
tronco de un árbol, 40 %). Las casillas sólidas se marcan con una esquina de
color en el tileset; en el mapa, sus muros se trazan con puntos (rombos en
isométrico). Se puede deshacer; es la propiedad de casilla `solide` de Tiled,
que también se ajusta en Tiled.

**Parte superior** ajusta los **acantilados y muros altos**: cuántos píxeles
se dibuja la parte superior de la casilla por encima de su celda (un bloque
de acantilado de 44 px: 44). En pantalla, esa parte superior tapa el suelo de
detrás; el motor prolonga allí el muro, para que ninguna unidad se quede ahí
pareciendo caminar sobre la meseta. La prolongación va hacia la parte de
arriba de la pantalla (el norte y el oeste en isométrico) y se detiene contra
una celda vecina igual de alta: una meseta hecha de estas casillas solo se
prolonga por sus bordes traseros. La casilla también pasa a ser sólida. Es la
propiedad de casilla `falaise` de Tiled.

### Superficies {#surfaces}

Al lado, la lista **Superficie** dice lo que la casilla elegida hace a los
vehículos de una carrera: **Carretera** (nada), **Hierba** (más lento),
**Arena** (más lento, derrapa un poco), **Barro** (mucho más lento),
**Hielo** (derrapa). Las casillas con superficie se marcan con una esquina de
color abajo a la izquierda. Se puede deshacer; son las propiedades de casilla
`vitesse` (multiplica la velocidad máxima) y `glisse` (de 0 a 1) de Tiled: si
se ajustan a mano en Tiled, la lista muestra **Personalizada** y las conserva.
Lo que cambia en el juego: ver [Carreras vistas desde
arriba](moteur.md#course-vue-de-dessus).

### Tarimas y escaleras {#estrades-et-escaliers}

Clic derecho en una capa de casillas, **Nivel…**: 0 para el suelo, 1 o más
para una **tarima** (cada celda pintada de la capa es un suelo a esa altura);
el nivel se muestra junto al nombre de la capa. Bajo **Tilesets**,
**Escalera** convierte la casilla elegida en una escalera, que une el nivel
de su capa con el de encima. Ambos se pueden deshacer, y son las propiedades
`niveau` (capa) y `escalier` (casilla) de Tiled. Lo que cambia en el juego:
ver [Tarimas y escaleras](moteur.md#cartes-isometriques).

### Relieve {#relief}

En un mapa isométrico, la herramienta **Relieve** (`H`, una montaña) modela
colinas: actúa sobre las **esquinas** de las celdas, y la pastilla muestra el
nivel de la esquina apuntada.

- clic: sube un nivel las esquinas bajo el pincel; clic derecho: las hunde;
- Mayús + clic: aplana al nivel de la primera esquina tocada (una meseta);
- Ctrl + clic: suaviza (cada esquina toma la media de sus vecinas).

Al arrastrar, cada esquina solo se toca una vez por pincelada; las vecinas
siguen para que la pendiente siga siendo suave (como mucho un nivel entre dos
esquinas vecinas). Una pincelada se deshace de una vez. TileMapEd y ScenEd
muestran el relieve como el juego (casillas del suelo deformadas e
iluminadas, cuadrícula posada sobre el suelo). Lo que cambia en el juego: ver
[Relieve](moteur.md#cartes-isometriques).

### Objetos de casilla {#objets-tuiles}

La herramienta **Objeto de casilla** (`J`) coloca la casilla elegida en
**Tilesets** en la capa de objetos activa, libremente, fuera de la cuadrícula
de las capas de casillas: una casa, una roca, un árbol de varias casillas.
Con el imán, la parte inferior de la imagen se ajusta a la celda pulsada (su
esquina delantera en isométrico); sin él (Ctrl), se coloca al píxel. Se
selecciona haciendo clic en su imagen y se mueve arrastrándolo o con las
flechas.

Su **huella en el suelo** se traza con puntos cuando está seleccionado: es
ella la que lo ordena con los personajes en el juego, y la que forma su muro
si su casilla es sólida. En isométrico, mide por defecto tantas celdas de
lado como casillas de ancho tiene la imagen (una casa de 128 px: 2 × 2
celdas); la propiedad de objeto `emprise` la fija a mano (`3x1`). Son los
objetos de casilla de Tiled, que se vuelven a abrir tal cual en Tiled; ScenEd
también los muestra.

### Casillas automáticas {#tuiles-automatiques}

El panel **Terrenos** (pestaña junto a «Objeto») coloca solas las casillas de
borde y de esquina: pintas un camino, un río, y las transiciones con la
hierba se ajustan.

1. Dibuja en el tileset un bloque de 4 × 4 casillas del **modelo de 16
   casillas**: la casilla de la fila *r*, columna *c* del bloque tiene el
   terreno en las esquinas de la máscara 4*r* + *c* (1 arriba izquierda,
   2 arriba derecha, 4 abajo derecha, 8 abajo izquierda). La primera casilla
   es todo fondo, la última todo terreno. En isométrico, las esquinas son los
   vértices del rombo: arriba izquierda es el de arriba, arriba derecha el de
   la derecha, abajo derecha el de abajo y abajo izquierda el de la
   izquierda. Un proyecto isométrico ya tiene dos terrenos en su suelo,
   «Camino» y «Agua» (con una orilla de arena): pasa directamente al paso 4.
   Si amplías la imagen del tileset, TileMapEd ve las nuevas casillas al
   volver a abrirlo.
2. Elige la primera casilla del bloque en **Tilesets** y luego `+` en
   **Terrenos**: nombra el conjunto («Camino»), el fondo («Hierba») y el
   terreno («Tierra»).
3. Para que el pincel reconozca las casillas ya colocadas, elige un terreno,
   luego una casilla del tileset (la hierba del mapa) y **Casilla elegida:
   casilla llena de este terreno**.
4. Haz clic en un terreno: la herramienta **Terreno** (`A`) lo pinta. Cada
   celda pintada y sus vecinas toman la casilla que corresponde; las
   casillas fuera del conjunto (un puente, otra casilla) no se tocan. Pintar
   el fondo borra.

Un proyecto **Vista desde arriba** ya tiene dos terrenos del **modelo
«bordes»**, «Muros» y «Agua»: una celda de muro (o de agua) tiene sus cuatro
bordes del terreno, sus vecinas un reborde del lado del muro (una orilla del
lado del agua). Pintar «Muros» sobre el suelo hace un muro o un pilar de una
celda; un pasillo de una celda sigue siendo un pasillo. El muro y el agua
llenos son casillas sólidas. El bloque de este modelo tiene la casilla de
máscara 4*r* + *c* (1 arriba, 2 derecha, 4 abajo, 8 izquierda); la función
`orvyx.core.autotile.edge_template` crea el conjunto.

Los conjuntos se guardan en el mapa en el formato de Tiled (*wang sets*): los
hechos en Tiled (esquinas, bordes, bordes y esquinas) también se pintan en
Orvyx, y el mapa vuelto a abrir en Tiled conserva sus casillas y sus
terrenos.

## SpritEd {#sprited}

Dibuja en pixel art: **Capas** (visibilidad, opacidad, orden),
**Fotogramas** de la animación (velocidad en fotogramas por segundo, papel
cebolla), **Colores favoritos**, simetrías, tramado, cuadrícula de casillas
para las hojas, vista previa animada. Importa una hoja PNG, cortada en
fotogramas de la animación: en cuadrícula regular (tamaño de un fotograma),
o en **figuras separadas** cuando los fotogramas no están alineados (cada
grupo de píxeles sobre el fondo, transparente o con textura como la hierba,
se convierte en un fotograma; se ordenan por filas, con los pies alineados,
en un nuevo sprite que guardar); exporta en GIF o en hoja PNG. Imagen →
**Hacer ruinas…** hace la ruina del edificio dibujado (la parte baja de sus
muros, calcinada, sobre un suelo quemado, con escombros), del mismo tamaño,
para el ajuste «Imagen de los restos» del componente Salud. Ver el
[tutorial](../tutoriels/sprite-dans-une-scene.md).

### Animaciones {#animations}

El panel **Animaciones** (pestaña junto a «Fotogramas») hace las animaciones
de una hoja y las guarda en un archivo `.oanim`, que lee el componente
**Animation** de una entidad (campo «Hoja»).

- **Hoja**: la imagen PNG, cortada en celdas; ajusta el tamaño de una
  **celda**, el **margen** alrededor de la cuadrícula y el **espaciado**
  entre celdas. La cuadrícula se dibuja sobre la hoja.
- **Animaciones**: `+` añade `idle`, luego `walk`, luego `attack` (los
  nombres que reproduce el juego: quieto, andando, atacando); renómbralas,
  marca **En bucle** o no (un ataque se reproduce una vez).
- **Direcciones**: elige **Abajo**, **Izquierda**, **Derecha** o **Arriba** y
  luego haz clic en las celdas de la hoja en orden: cada una se convierte en
  un fotograma de la animación para esa dirección. Los fotogramas de
  **Todas** sirven para las direcciones que no tienen los suyos. Las
  direcciones en negrita tienen sus fotogramas.
- **Fotogramas**: cada uno tiene su **duración** (en milisegundos); **Para
  todos los fotogramas** da la misma duración a toda la animación. Las
  flechas cambian el orden, `−` quita el fotograma elegido.
- **Vista previa**: la animación elegida se reproduce en la dirección
  elegida.

Deshacer / rehacer (Ctrl+Z, Ctrl+Y) se aplica al panel cuando tiene el foco.
Los botones del título crean, abren y guardan el `.oanim`; la hoja se anota
en él relativa al archivo: mantenlos juntos.

## CodEd {#coded}

Editor de código con explorador del proyecto, estructura del archivo,
autocompletado, errores y definiciones (pyright), formato (ruff), búsqueda y
reemplazo. Ver el [tutorial](../tutoriels/coder-avec-coded.md).

Coloreado e indentación según el archivo:

| Archivo | Coloreado | Intro |
|---|---|---|
| Python (`.py`) | palabras clave, cadenas, funciones, clases, comentarios… | mantiene la indentación, un nivel más tras `:` o un paréntesis de apertura |
| JSON (`.json`) | claves, cadenas, números, `true` / `false` / `null` | un nivel más tras `{` o `[`; entre `{}`, la llave de cierre pasa a su propia línea; escribir `}` o `]` al principio de línea quita un nivel |
| YAML (`.yml`, `.yaml`) | claves, valores, listas, comentarios, anclas y etiquetas | un nivel más tras una clave sin valor (`nav:`), `|` o `>` |
| Markdown (`.md`) | títulos, negrita, cursiva, código, enlaces, listas, citas | una lista continúa (`- `, `1. ` → `2. `); Intro en un elemento vacío termina la lista |

En JSON y en YAML, un nivel vale el del archivo (2 espacios por defecto); en
los demás, el del ajuste **Tamaño de las tabulaciones**. Un JSON que no se
puede leer se subraya en rojo en el lugar del error (una coma olvidada: al
final del elemento que la precede), con el mensaje en la barra de estado.

### Imágenes {#images}

Una imagen (`.png`, `.jpg`, `.gif`, `.bmp`, `.webp`…) abierta desde el
explorador se muestra en una pestaña, en solo lectura, sobre un damero que
muestra la transparencia. Primero llena la vista (una imagen pequeña se
amplía con píxeles nítidos: × 2, × 3…). La **rueda** hace zoom alrededor del
puntero, **arrastrar** mueve la imagen, el **doble clic** vuelve a «llenar la
vista». La barra de estado indica su tamaño y el zoom. Si se modifica en
otro sitio (en SpritEd, por ejemplo), se actualiza sola. Para retocarla,
ábrela en SpritEd.

### Terminal {#terminal}

**Vista › Terminal** (``Ctrl+` ``, o el botón a la derecha de la barra de
herramientas) abre en la parte inferior de CodEd un terminal de verdad: tu
shell, en la carpeta del proyecto, con el entorno virtual del proyecto
activado si tiene uno (`.venv`, `venv` o `env`). Los programas interactivos
funcionan como en cualquier otro sitio: `python`, `git log` y su paginador,
`pytest` y sus colores, `vim`…

- El **+** de la cabecera abre otro terminal, en una pestaña nueva; `exit` o
  la cruz de la pestaña lo cierra.
- **Ctrl+Mayús+C** copia la selección (hecha con el ratón; doble clic: una
  palabra), **Ctrl+Mayús+V** pega. Las demás teclas van al programa: Ctrl+C
  lo interrumpe, Ctrl+Z lo suspende, Tab completa.
- La rueda, la barra de desplazamiento y **Mayús+Re Pág / Av Pág** suben por
  el historial (5000 líneas); escribir vuelve abajo.
- Ampliar o reducir el panel cambia el tamaño del terminal: el programa se
  vuelve a dibujar con el nuevo ancho.

La fuente es la del código (su tamaño puede ser distinto: ajuste **Tamaño del
texto del terminal**), los colores los del tema. El ajuste **Shell del
terminal** lanza un programa distinto de tu shell habitual. El terminal
necesita el paquete `pyte` (instalado con el extra `orvyx[terminal]`) y un
sistema POSIX (Linux, macOS); si no, el panel dice lo que falta. Los
terminales se detienen con el editor.

## LangEd {#langed}

Los textos y los diálogos del juego (`lang/*.json`), todos los idiomas lado a
lado. Una columna por idioma; el idioma por defecto va primero.

- **Textos**: una fila por clave (nombre de un personaje, texto de un
  script). Doble clic en una celda para rellenarla, en la clave para
  renombrarla.
- **Diálogos**: a la izquierda los diálogos (`garde`, `ancien`…). A la
  derecha, arriba, el **árbol de pasos** del diálogo; abajo, sus textos en
  cada idioma, una fila por texto, para traducir. Para un diálogo sin
  opciones, **Añadir una réplica** (++ctrl+enter++) inserta una fila tras la
  elegida, en todos los idiomas.

### Diálogos con opciones {#dialogues-a-choix}

La barra del árbol añade, tras el paso elegido (o en la rama o la opción
elegida):

| Botón | Añade |
|---|---|
| Réplica | una réplica |
| Opción | una pregunta y dos respuestas; ▸ **Añadir una opción** añade otra |
| Condición (si / si no) | una bifurcación, con sus ramas **Entonces** y **Si no** |
| Acciones | acciones sin réplica |

Subir, Bajar y Quitar actúan sobre el paso elegido. A la derecha, sus
ajustes:

- **Texto** (en el idioma por defecto) y **Nombre mostrado**;
- **Condición**, elegida en una lista: siempre, variable verdadera o falsa
  (de la partida o de este personaje), comparación (`pieces ≥ 10`), escena,
  zona, partida guardada, u otra condición escrita en JSON;
- **Acciones**, elegidas en la lista de acciones del motor (`set`, `add`,
  `goto`, `move`…), con un campo por ajuste;
- **Fin del diálogo**, y **Luego el diálogo** (continuar con otro).

Un paso que nunca se puede alcanzar (tras un fin, o cuya condición siempre es
falsa en ese lugar, como «no visto» en la rama «visto») se marca con una
alerta, con el motivo en una información emergente.

**Reproducir el diálogo** (▶) lo lee como el juego: se hace clic en las
opciones, el registro anota las réplicas, las opciones y las acciones. Las
variables del juego se ajustan en la tabla; `set`, `add` y `toggle` las
cambian, las demás acciones solo se anotan. **Volver a reproducir** empieza
de nuevo conservando las variables: tras una compra, un mercader que «ya no
habla» no muestra nada más. La lista de arriba elige el idioma.

La estructura es la misma en todos los idiomas; un texto nuevo está vacío en
los demás idiomas y se señala como traducción que falta.

**Mostrar como grafo de nodos** (botón de la barra) muestra el mismo diálogo
en nodos, en el editor de grafos de [LogicEd](#logiced): un nodo **Inicio**,
luego las réplicas, las **Opciones** (una salida por respuesta, hacia un nodo
por respuesta cuya salida lleva a lo que sigue), las **Condiciones** (salidas
«verdadero» y «falso») y las **Acciones**; la salida «luego» de cada paso
lleva al siguiente. Los nodos se colocan solos. Un clic elige el paso, que se
ajusta en el mismo formulario; arrastrar una salida hasta la entrada de un
paso **mueve** ese paso a ese lugar (tras una réplica, al principio de una
rama o de la continuación de una respuesta), en todos los idiomas. El archivo
de idioma no cambia: la vista en árbol y la vista en grafo son dos maneras de
ver el mismo diálogo, y pasar de una a otra no modifica nada.
- **Traducciones que faltan**: una celda vacía cuando otro idioma tiene el
  texto se resalta; un diálogo incompleto tiene un icono de alerta. La barra
  de estado las cuenta, y el botón de alerta solo muestra esas. En el idioma
  por defecto, una celda vacía no es una falta: el juego muestra la clave
  («Ancien»).
- **Añadir un idioma** (++ctrl+n++): su código (`es`, `pt-BR`…). El archivo
  `lang/<código>.json` se crea y el manifiesto se actualiza al guardar.

Cada cambio se puede deshacer (++ctrl+z++). **Guardar** escribe todos los
archivos; **Volver a leer los archivos** recupera los del disco (modificados
a mano o por otra herramienta). El juego en marcha los vuelve a leer solo
(ver el [motor](moteur.md)).

## ScreenEd {#screened}

Los menús del juego (`menus/*.json`, ver [menús
propios](moteur.md#menus-a-soi)), construidos con el ratón.

- **Menús** (a la izquierda): los del proyecto y los del motor (título,
  pausa, opciones, marcados «motor»); doble clic para abrir uno. Guardar un
  menú del motor crea el archivo del proyecto que lo sustituye. **Nuevo
  menú** (++ctrl+n++) crea uno, por ejemplo `credits`.
- **Elementos**: la paleta (texto, imagen, botón, deslizador, casilla de
  verificación, opción); doble clic para añadir un elemento tras el elegido.
- **Zona de colocación**: el menú a la resolución del juego (ventana del
  proyecto), con los textos en el idioma por defecto. Un clic elige un
  elemento (en el fondo: el menú), arrastrar lo mueve; ++ctrl+1++ tamaño
  real, ++ctrl+0++ ajustar.
- **Inspector** (a la derecha): texto, tamaño, colores, fuente; la
  **acción** de un botón y la condición de visualización, elegidas en listas
  (como en los diálogos de LangEd); el anclaje y la posición. Sin elemento
  elegido: el fondo, la columna y el estilo de todo el menú.
- **Orden de navegación**: el orden en que arriba y abajo recorren los
  elementos en el juego; las flechas lo cambian.
- La barra de estado cuenta los **problemas** que señalaría el juego (acción
  desconocida, imagen sin archivo…); la información emergente los detalla.

Todos los cambios se deshacen (++ctrl+z++). **Vista previa en el juego** (▶,
o ++shift+f5++ cuando ScreenEd está a la vista) guarda el menú y ejecuta el
juego directamente en él.

## LogicEd {#logiced}

La lógica del juego **en nodos**, sin scripts: grafos `logic/*.graph`,
construidos con el ratón. Un grafo se traduce en
[acciones](moteur.md#actions-sans-script): hace exactamente lo que haría la
misma lista escrita a mano, y ambas pueden usarse a la vez. La acción `graph`
lanza un grafo desde una zona, un menú, un diálogo o un script (ver [Grafos
de nodos](moteur.md#graphes-de-nuds)).

- **Grafos** (a la izquierda): los del proyecto; doble clic para abrir uno.
  **Nuevo grafo** (++ctrl+n++) crea uno, con un evento `start`.
- **Nodos**: la paleta, por categoría (eventos, flujo, acciones,
  condiciones), con una **búsqueda** (++ctrl+f++); ++enter++ añade el primer
  nodo encontrado, un doble clic el elegido. Si hay un solo nodo elegido, el
  nuevo se coloca a su derecha y se une a su primera salida libre: así se
  encadena una serie de acciones con el teclado. Un clic derecho en el fondo
  añade un nodo en ese lugar.
- **El grafo**: arrastrar un nodo lo mueve; tirar de un puerto a otro crea
  un enlace. Los puertos **triangulares** son el orden de ejecución (una
  salida lleva a un solo nodo), los **redondos** son condiciones (verdadero o
  falso) que se unen al «si» de un nodo Condición. Se rechaza un enlace entre
  dos tipos de puertos distintos. Rectángulo sobre el fondo o ++ctrl++ +
  clic: selección múltiple; rueda: zoom; botón central, o ++space++ +
  arrastrar: mover la vista; ++ctrl+0++ muestra todo el grafo.
- **Marcos de comentario** (++c++): alrededor de los nodos elegidos; mover
  un marco lleva consigo los nodos que contiene, su esquina lo redimensiona.
- **Inspector** (a la derecha): los ajustes del nodo elegido (evento; acción
  y ajustes, con las listas del proyecto como en LangEd; condición; duración;
  número de salidas). Sin nodo elegido: los **problemas** del grafo (doble
  clic: ir al nodo) y su **traducción** en acciones, evento por evento.
- Un nodo **no válido** (acción desconocida, ajuste que falta, bucle…) tiene
  un borde rojo y un ⚠; su información emergente dice por qué. Un nodo que
  nada ejecuta tiene un borde amarillo. La [comprobación del
  proyecto](#verifier-le-projet) también lee los grafos y abre el nodo
  correcto.

++ctrl+c++, ++ctrl+x++, ++ctrl+v++ (en el centro de la vista), ++ctrl+d++
(duplicar), ++delete++; todos los cambios se deshacen (++ctrl+z++). El
portapapeles contiene JSON: se pueden pegar nodos de un grafo a otro.

**Entradas y zonas.** Un evento es de uno de estos tipos (inspector, o
directamente en la paleta):

| Tipo | Nombre en el archivo | Se dispara |
|---|---|---|
| Evento con nombre | `start`, `ouvrir`… | `start`: al cargar la escena; si no, con la acción `graph` |
| Acción pulsada / mantenida / soltada | `pressed:dash`, `held:dash`, `released:dash` | cuando el jugador pulsa la acción de entrada (lista de controles del juego) |
| El jugador entra en / sale de una zona | `enter`, `exit`, `enter:Pont` | sin nombre: la zona que lleva el grafo; con nombre: esa zona de la escena |

Un grafo se conecta a una entidad con el componente **Logic** del inspector
de ScenEd (sus eventos de entrada, de zona con nombre y `start`), o a una
zona de TileMapEd con la propiedad **`graphe`** (sus eventos `enter` y
`exit`), ver [Grafos de nodos](moteur.md#graphes-de-nuds).

**El juego en directo.** Mientras el juego lanzado con ++f5++ está en marcha,
cada nodo que se ejecuta **se ilumina** con un halo que se apaga en un
segundo: se ve el camino seguido (la rama «verdadero» o «falso», la
espera…). No se escribe nada en el juego exportado.

## Preferencias {#preferences}

**Ajustes → Preferencias**, por secciones; **Guardar** lo aplica todo,
**Valores por defecto** restablece los de la sección mostrada. Una
información emergente explica los ajustes que lo necesitan.

- **General**: carpeta de proyectos, lanzador al iniciar; **guardado
  automático** (desactivado por defecto) cada *N* minutos: los documentos
  modificados que ya tienen un archivo se guardan sin ningún diálogo (un
  archivo «Sin título» espera a que lo guardes); **preguntar antes de
  eliminar** entidades y capas (si no, esas eliminaciones se deshacen con
  Ctrl+Z); **buscar actualizaciones** (desactivado por defecto): como mucho
  una vez al día, Orvyx pregunta a PyPI su última versión y anuncia, una sola
  vez, una versión más reciente con el comando para instalarla. No se envía
  nada más.
- **Interfaz**: idioma, tema, tamaño del texto, **escala de la interfaz**
  (automática, o de 100 % a 200 % para una pantalla de alta densidad; se
  aplica en el siguiente inicio — la variable de entorno `QT_SCALE_FACTOR`,
  si está definida, tiene prioridad).
- **Ejecutar el juego**: **antes de ejecutar**, guardar todo (por defecto),
  preguntar o no guardar nada — el juego lee los archivos; **comprobar el
  proyecto** primero (si hay un error, se muestran los problemas en lugar del
  juego); **mostrar la consola** al ejecutar; **tamaño de la ventana del
  juego** (× 1 a × 4): la ventana se amplía, los píxeles siguen nítidos, el
  juego conserva su tamaño.
- **ScenEd**: cuadrícula (visualización, paso, color), imán,
  colisionadores, cámaras, todos los nombres — los mismos que los botones de
  su barra de herramientas, conservados de una sesión a otra —, fondo
  alrededor de la escena.
- **TileMapEd**: tamaño de las casillas de un mapa nuevo, cuadrícula y su
  color, objetos ajustados a la cuadrícula, herramienta al iniciar,
  **opacidad de las demás capas** (la capa que se edita destaca).
- **SpritEd**: tamaño de un sprite nuevo, zoom al abrir (llenar la vista, o
  × 1 a × 16), cuadrícula de píxeles y su color, damero de transparencia
  (tamaño, colores), número de colores favoritos (10 a 40).
- **CodEd**: fuente y tamaño, tabulaciones, números de línea, coloreado,
  ajuste de línea, espacios y tabulaciones visibles, **columna de la regla**
  (0: ninguna), **formatear el Python al guardar** (ruff), **análisis del
  Python** (pyright: autocompletado, errores, definiciones; para desactivar
  en una máquina pequeña), shell y tamaño del texto del terminal.

- **Atajos de teclado**: ver [Atajos de teclado](raccourcis.md).

El **zoom con la rueda** (General) ajusta la velocidad del zoom de ScenEd y
TileMapEd. Un color «Auto» sigue el tema.

## Temas e idioma {#themes-et-langue}

Catorce temas (Dracula, Nord, Monokai, One Dark, GitHub, Catppuccin…): todo
el editor los sigue, vistas de dibujo incluidas. La interfaz existe en
inglés, francés, alemán, español e italiano (Ajustes → Idioma); el cambio se
aplica sin reiniciar. En el primer inicio, el editor toma el idioma del
sistema si es uno de estos; si no, el inglés.
