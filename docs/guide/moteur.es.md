# El motor de juego

«Ejecutar el juego» (F5) abre el proyecto en una ventana de pyglet.
«Ejecutar desde esta escena» (Mayús+F5, en ScenEd) lo abre directamente en
la escena mostrada, sin menú de título; `orvyx run PROYECTO --scene
scenes/casa.scene` hace lo mismo.

El motor lee lo que han producido los editores: no hay nada que programar
para ver a un personaje caminar, hablar o cruzar una puerta. Esta página
dice lo que lee y dónde ajustarlo.

!!! note "Nombres en los archivos"
    Las palabras clave del motor (etiquetas como `joueur`, propiedades de
    mapa como `cible`, los nombres de las acciones y condiciones) se
    escriben tal cual, sea cual sea el idioma del editor o del juego. Las
    demos y muchos ejemplos usan nombres franceses (`Pont`, `ancien`,
    `pieces`…): son solo nombres elegidos por el proyecto.

## Quién es quién {#qui-est-qui}

| Papel | Cómo lo reconoce el motor (ScenEd) |
|---|---|
| Jugador | componente «Control del jugador», o etiqueta `joueur` / `player` |
| PNJ | etiqueta `pnj` / `npc`, o componente «Cerebro» sin etiqueta de enemigo |
| Enemigo | etiqueta `ennemi` / `enemy` |
| Objeto | entidad con un Sprite, sin ninguno de los papeles anteriores (cofre, decorado) |

El jugador se mueve con las flechas, ZQSD, WASD o un mando, a la velocidad de
su «Control del jugador». Una «Animación» lo anima; una «Cámara» principal lo
sigue.

### Juego de plataformas {#jeu-de-plateforme}

Cuando el proyecto activa la **gravedad** (lanzador o **Juego → Ajustes del
juego**) y el jugador tiene un «Cuerpo rígido» no estático, se controla como
en un juego de plataformas: las flechas solo regulan su carrera, la gravedad
lo hace caer y la acción `jump` (Espacio, A) lo hace saltar. En su «Control
del jugador»:

- **Altura del salto**: en píxeles (72 por defecto), sea cual sea la
  gravedad;
- **Saltos en el aire**: 1 para un doble salto, 0 por defecto.

El salto es indulgente, como en la mayoría de los juegos del género: aún sale
una décima de segundo después de dejar un borde, y una pulsación justo antes
de aterrizar salta en cuanto aterriza. Soltar la tecla durante la subida da
un salto más corto. El suelo es todo aquello sobre lo que está apoyado: muros
del mapa (capa de colisiones) y otros cuerpos. Dar al jugador un
«Rozamiento» nulo evita que se quede pegado a los muros.

La animación reproduce `jump` en la subida y `fall` en la caída, si la hoja
las tiene (si no, `walk` o `idle`).

**Aplastar a un enemigo**: el jugador que cae sobre un enemigo con Salud le
quita **Daño al caer sobre un enemigo** puntos (1 por defecto) y rebota, sin
sufrir su daño por contacto. Con 0, el enemigo lo hiere como de costumbre. El
motor publica `health.stomp` (jugador, enemigo).

Los muros que el mapa marca como `traversable` son plataformas que se
atraviesan desde abajo (ver [Muros, zonas y
puertas](#murs-zones-et-portes-tilemaped)).

### Plataformas móviles {#plateformes-mobiles}

El componente **Plataforma móvil** hace que una entidad vaya y venga sola,
sin script:

- **Ruta**: un polígono del mapa (sus vértices en orden), o puntos llamados
  «Trajet 1», «Trajet 2»… (el campo vale entonces «Trajet»), como la
  patrulla de las IA. Parte de su posición y va al primer punto;
- sin ruta, **Distancia X** y **Distancia Y**: va de su posición a esa
  distancia y luego vuelve;
- **Velocidad** en píxeles por segundo, **Pausa** en cada extremo;
- **Al final**: volver por el mismo camino, empezar de nuevo desde el
  principio, detenerse o desaparecer;
- **Acciones al final de la ruta**: se ejecutan una vez que ha llegado
  definitivamente (detenerse, desaparecer); un enemigo de tower defense hace
  perder allí una vida.

Con un colisionador («Colisionador de caja», sin «Cuerpo rígido» o con un
cuerpo estático), es un muro que se mueve: el jugador apoyado encima se va
con ella, tanto si va de lado como si sube o baja. Sus subentidades (su
imagen) la siguen. La [comprobación del proyecto](editeur.md#verifier-le-projet)
señala una ruta que no está en los mapas.

### La demo «Hop Hop» {#la-demo-hop-hop}

Orvyx incluye una demo de plataformas, en la carpeta
`orvyx/examples/platformer` del paquete instalado: tres niveles, un menú de
título, un HUD que cuenta las monedas (`menus/hud.json`) y una pantalla de
victoria (`menus/victory.json`). Tiene todo lo anterior: salto, tablas
atravesables, plataformas móviles (incluido un ascensor), pinchos, vacío,
banderas de control, babosas que aplastar, monedas y corazones. Ábrela en el
editor para ver cómo está hecha, o cópiala para partir de ella.

Sus niveles se describen en texto, con las piezas de la plantilla
**Plataformas** (módulo `orvyx.core.platformer_template`): un carácter por
celda (`#` suelo, `=` tabla, `^` pinchos, `o` moneda, `E` babosa,
`M` plataforma móvil, `C` bandera, `D` puerta, `P` salida). La misma función
escribe el primer nivel de un nuevo proyecto de plataformas.

## Animaciones {#animations}

El componente **Animación** elige la imagen mostrada de una entidad según lo
que hace (`idle` quieta, `walk` caminando, `attack` atacando, `jump` y
`fall` en el aire en un [juego de plataformas](#jeu-de-plateforme), `death`
reproducida una vez por su cuerpo cuando muere, ver [Morir](#mourir)) y la
dirección a la que mira (`down`, `left`, `right`, `up`). El jugador y las
entidades dirigidas por la IA lo hacen solos. Su **hoja** es:

- un archivo `.oanim`, hecho en el panel **Animaciones** de SpritEd: corte
  libre, fotogramas y duración de cada uno por dirección, en bucle o no;
- o una imagen cortada en **columnas** × **filas** (una fila por dirección),
  con la lista de columnas de cada animación y una cadencia en fotogramas por
  segundo.

**Ocho direcciones**: una hoja también puede tener las diagonales
`down_left`, `down_right`, `up_left` y `up_right` (en «Direcciones de las
filas», por ejemplo
`down,down_left,left,up_left,up,up_right,right,down_right`). Al caminar, la
dirección viene entonces del movimiento **en pantalla**: la diagonal si la
hoja la tiene, si no la más cercana de las cuatro. Parada, la imagen conserva
la dirección de su último paso.

## Cámara {#camera}

La cámara principal (componente **Cámara** con «Cámara principal» marcada, a
menudo colocada bajo el jugador) da la vista del juego: su zoom, su color de
fondo y la forma en que sigue al jugador:

| Ajuste | Efecto |
|---|---|
| Suavizado del seguimiento (s) | la vista alcanza al jugador con suavidad: en ese tiempo recorre unos dos tercios del camino (0,15 s por defecto; 0: se pega al jugador) |
| Ancho y alto de la zona muerta | rectángulo en el centro de la vista, en píxeles del mundo, donde el jugador se mueve sin que la vista lo siga (0: ninguna); ScenEd lo dibuja con puntos en el marco de la cámara |
| Temblor cuando golpean al jugador (px) | la vista tiembla un cuarto de segundo con cada golpe recibido (3 por defecto; 0: nunca) |
| Desplazamiento automático X e Y (px/s) | la vista avanza sola a esta velocidad, sin seguir a nadie, hasta el borde del mapa (shoot'em up, ver [Disparos y desplazamiento](#tirs-et-defilement)); 0: sigue a su entidad |
| Vista libre (flechas, bordes de la pantalla) | la vista no sigue a nadie: las flechas, el stick y el ratón en el borde de la ventana la mueven (juego de estrategia, ver [Estrategia en tiempo real](#strategie-en-temps-reel)) |
| Velocidad de la vista libre | en píxeles de pantalla por segundo (480 por defecto); en vista libre, la **rueda** acerca y aleja alrededor del punto bajo el ratón, de la mitad al doble del zoom ajustado |
| Minimapa | un pequeño mapa del mundo arriba a la derecha (juego de estrategia, ver [Mapa y niebla](#carte-et-brouillard)) |
| Niebla de guerra | lo que no ven las unidades y edificios del jugador queda oculto (ver [Mapa y niebla](#carte-et-brouillard)) |

La vista nunca sale del mapa: en el borde se detiene, y vuelve a moverse en
cuanto el jugador regresa hacia el centro. Un mapa más pequeño que la vista
se centra. Al llegar por una puerta y al reanudar una partida, la vista se
coloca de golpe sobre el jugador, mientras la pantalla está en negro (ver
[Transiciones de escena](#transitions-de-scene)).

La acción `{"action": "camera_shake", "intensity": 6, "duration": 0.4}` hace
temblar la vista (`intensity` en píxeles, 4 por defecto; `duration` en
segundos, 0,3 por defecto): una explosión, un desprendimiento… Un script
también puede llamar a `self.engine.camera.shake(6, 0.4)`.

### Fondo en paralaje {#fond-en-parallaxe}

Una entidad con un componente **Paralaje** es una capa de imagen que se
desplaza más despacio que el mundo cuando la cámara se mueve: un cielo fijo,
montañas lentas, colinas un poco más rápidas. La plantilla de proyecto
**Plataformas** tiene dos: un cielo con nubes y unas colinas.

| Ajuste | Efecto |
|---|---|
| Imagen | la imagen de la capa (PNG, JPEG); su tamaño se multiplica por la escala del Transform |
| Desplazamiento horizontal / vertical | parte del movimiento de la cámara que sigue la capa: 0, se queda fija en pantalla (un cielo); 0,5, va la mitad de rápido que el mundo; 1, como el mundo; más de 1, más rápido (un primer plano) |
| Repetir horizontalmente / verticalmente | la imagen se repite para cubrir toda la vista, sin hueco entre dos copias |
| Desplazamiento X / Y | desplaza la capa respecto a la posición de la entidad |
| Deriva (px/s) | desplazamiento continuo, incluso cuando la cámara no se mueve: nubes que pasan (la deriva se detiene cuando el juego está en pausa) |
| Profundidad | orden de las capas: cuanto mayor, más atrás |
| Delante de la escena | la capa pasa por delante de los personajes (follaje en primer plano); si no, está detrás del mapa |
| Opacidad | de 0 a 1 |

**Colocación**: cuando la vista muestra la esquina superior izquierda del
nivel, la capa está donde está colocada la entidad en ScenEd (la esquina
superior izquierda de la imagen en la posición de la entidad); después, se
desliza con la cámara según su factor. ScenEd muestra las capas en la escena,
como al empezar el juego cuando la vista está centrada en la escena; mover la
vista las hace deslizarse como en el juego.

![El cielo y las colinas de la plantilla Plataformas en ScenEd](images/parallaxe-scened.png)

## Comportamientos de los PNJ y de los enemigos {#comportements-des-pnj-et-des-ennemis}

El componente **Cerebro** (*Brain*) hace actuar a una entidad sin script. Su
comportamiento se elige en el inspector:

| Comportamiento | Lo que hace |
|---|---|
| Quedarse quieta | nada |
| Deambular | va a un punto al azar de su **zona de deambular** (un objeto del mapa, nombrado en el campo), si no de un círculo de **radio de deambular** alrededor de su puesto; se detiene **Pausa** segundos y vuelve a empezar |
| Patrullar | sigue la **ruta de patrulla**: un polígono del mapa (sus vértices en orden), o puntos llamados «Ronde 1», «Ronde 2»… (el campo vale entonces «Ronde»); pausa en cada punto |
| Ida y vuelta | camina recto (hacia la derecha, o hacia la izquierda si mira a la izquierda) y da media vuelta contra un muro, otra entidad o, en un juego de plataformas, al borde del vacío |
| Perseguir al jugador | cuando lo ve (a menos de **Alcance de visión**, sin muro entre ellos), corre hacia él; abandona cuando está a más de **Abandona a partir de** |
| Huir del jugador | cuando lo ve, huye hasta **Abandona a partir de** |
| Volver al puesto | vuelve a su posición de partida y se queda allí |

**En calma** dice lo que hace una entidad que persigue o huye cuando el
jugador no está a la vista: quedarse quieta, deambular, patrullar, ir y venir
o volver al puesto. Camina a **Velocidad** y corre a **Velocidad de carrera**
(píxeles por segundo). **Espejo hacia la izquierda** voltea su imagen cuando
va hacia la izquierda (imagen dibujada mirando a la derecha).

Los muros se rodean de dos maneras:

- **Búsqueda de camino**: cuando un muro corta la línea recta hacia su
  objetivo (el jugador al que persigue, su puesto, el siguiente punto de su
  patrulla o de su deambular), la entidad calcula un camino que lo rodea (un
  A\* sobre una cuadrícula sacada de los muros de los mapas). **Celda de
  búsqueda de camino** ajusta el tamaño de las celdas (8 píxeles por
  defecto): más pequeña, la entidad pasa por pasillos más estrechos, pero el
  cálculo es más largo; 0 la desactiva. Una celda solo está libre si el
  colisionador de la entidad cabe en ella sin tocar un muro. El camino se
  recalcula cuando el jugador se aleja más de dos celdas del objetivo.
- **Esquiva**: a cada paso, la entidad mira hacia delante y toma la
  dirección libre más cercana a la que quería. Así pasa junto a las demás
  entidades, y es lo que hace cuando no existe ningún camino (el jugador está
  encerrado, por ejemplo).

Con un «Cuerpo rígido» y un colisionador, la física también la detiene
contra los muros, como al jugador. Durante un diálogo con ella, se detiene.

**En un juego de plataformas** (gravedad del proyecto, «Cuerpo rígido» no
estático), la entidad cae y se queda en el suelo: solo apunta a la posición
horizontal de su objetivo (el jugador, su puesto, un punto de su patrulla),
sin búsqueda de camino, y se detiene contra un muro. **Media vuelta al borde
del vacío** (marcada por defecto) la detiene al borde de una plataforma en
lugar de dejarla caer; «Ida y vuelta» da media vuelta allí, como los enemigos
que recorren una plataforma.

Para ver lo que piensa cada IA, ejecuta el juego con la variable de entorno
`ORVYX_DEBUG=ai`: su estado se escribe encima de ella y el camino que sigue
se traza con puntos azules.

En la demo, el lobo del bosque («Tanière du loup») deambula, persigue al
héroe que se acerca y abandona cuando se aleja.

### Estados y transiciones {#etats-et-transitions}

Un Cerebro también puede pasar de un comportamiento a otro: es una **máquina
de estados**, que se dibuja en el panel **Estados de la IA** de ScenEd (bajo
la vista, cuando la entidad elegida tiene un Cerebro; **Vista → Estados de la
IA** lo vuelve a abrir). El grafo es el de [LogicEd](editeur.md#logiced): un
nodo por estado, sus acciones de entrada y de salida en nodos debajo, sus
transiciones como enlaces (rueda: zoom; botón central o ++space++: mover la
vista).

- **＋ Estado** añade un estado; cada uno tiene un **nombre** y un
  **comportamiento** (los de la tabla anterior). Sus ajustes (velocidad,
  alcance de visión, ruta de patrulla…) son los del componente mientras se
  dejen vacíos. **Mirar al jugador**: quieto, se gira hacia el jugador que ve.
- El estado marcado con ▶ es el de partida (botón ▶: el estado elegido pasa a
  serlo).
- Una **transición** lleva de un estado a otro cuando su condición es
  verdadera: arrastrar el **+** de un estado hasta la entrada de otro la crea,
  o **＋** bajo la lista de transiciones; arrastrar la salida de una
  transición («→ Halte») hasta otro estado la redirige; un clic en un enlace
  la elige. La condición se elige en una lista: el jugador está cerca o lejos
  (píxeles), a la vista, la vida de la entidad baja de un porcentaje, un
  tiempo pasado en el estado (segundos), un evento publicado (por ejemplo
  `dialog.ended`, el fin de un diálogo con ella), una variable del juego o del
  personaje… Las transiciones se prueban en el orden de la lista.
- **Al entrar** y **Al salir**: acciones (las mismas que en las zonas y los
  diálogos, ver [Acciones sin script](#actions-sans-script)), por ejemplo
  reproducir un sonido o cambiar una variable. Se encadenan en nodos bajo el
  estado; un clic en una la elige en la lista, donde se ajusta.

Un estado al que no llega ninguna transición tiene un borde amarillo y se
señala encima del grafo. Todo se deshace (++ctrl+z++).

**Vista → Mostrar el estado de las IA en el juego**: el juego lanzado desde
el editor escribe encima de cada entidad el estado en que se encuentra (o, sin
estados, lo que hace).

En la demo, el **guardia del puente** se queda en su puesto mientras no
tengas el permiso del anciano; una vez apartado, patrulla el camino del
pueblo (puntos «Ronde du garde 1», «2», «3» del mapa), se detiene y se gira
hacia el héroe que se acerca — se puede hablar con él — y luego retoma su
patrulla cuando el héroe se aleja. Sus tres estados:

| Estado | Comportamiento | Transición |
|---|---|---|
| ▶ Au poste (en el puesto) | Quedarse quieto, mirar al jugador | hacia Ronde cuando su variable `ecarte` es verdadera |
| Ronde (patrulla) | Patrullar («Ronde du garde») | hacia Halte cuando el jugador está a menos de 40 px |
| Halte (alto) | Quedarse quieto, mirar al jugador | hacia Ronde cuando el jugador está a más de 56 px |

En el archivo de la escena, son las propiedades `states` y `start` del
componente:

```json
{"start": "Ronde", "states": [
  {"name": "Ronde", "behaviour": "patrol", "path": "Ronde du garde",
   "transitions": [{"to": "Halte", "when": {"check": "player_near", "distance": 40}}]},
  {"name": "Halte", "behaviour": "idle", "look": true,
   "enter": [{"action": "sound", "path": "assets/sounds/halte.wav"}],
   "transitions": [{"to": "Ronde", "when": {"check": "player_far", "distance": 56}}]}]}
```

## Vida y daño {#vie-et-degats}

Una entidad tiene vida con el componente **Salud** (`Health`: vida actual y
máxima; la barra del jugador está arriba a la izquierda de la pantalla).
Pierde vida al contacto con una entidad que tiene el componente **Daño por
contacto** (`Damage`):

| Ajuste | Por defecto | Efecto |
|---|---|---|
| Daño (`amount`) | 1 | puntos de vida quitados en cada golpe |
| Hiere (`target`) | al jugador | `player`, `enemies` (entidades con la etiqueta `ennemi`) o `all` |
| Alcance (`reach`) | 10 px | separación máxima entre los dos colisionadores |
| Recarga (`cooldown`) | 1 s | como mucho un golpe por recarga, para cada víctima |
| Retroceso (`knockback`) | 140 px/s | la víctima sale despedida (necesita un `RigidBody`); los muros la detienen |

Tras un golpe, la víctima es **invulnerable** un breve momento (ajuste
«Invulnerable tras un golpe» de su Salud, 0,6 s por defecto) y **parpadea**
(«Parpadea al ser golpeado»). Con 0, está muerta: ya no recibe golpes ni
hiere a nadie.

Sin componente: las acciones `damage` y `heal` (ver [Acciones sin
script](#actions-sans-script)), por ejemplo una fuente que cura en la
propiedad `action` de una zona:

```json
[{"action": "heal"}, {"action": "sound", "path": "assets/sounds/confirm.wav"}]
```

### Atacar {#attaquer}

El componente **Ataque** (`Attack`) golpea una caja delante de la entidad,
en la dirección a la que mira: **Alcance delante** (14 px por defecto) por
**Ancho** (16 px), a partir del borde de su colisionador. El jugador ataca con
**J** o **C** en el teclado, el botón **X** del mando (acción de entrada
`attack`); no durante un diálogo. Cada objetivo alcanzado (ajuste **Hiere**:
los enemigos por defecto) pierde **Daño** puntos y retrocede; una ráfaga de
partículas (**Efecto**, chispas por defecto) marca el golpe. **Recarga**
(0,4 s) separa dos ataques. Si la Animación de la entidad tiene
**Fotogramas de ataque**, se reproducen durante el golpe.

Para un juego de lucha (beat'em up), algunos ajustes más:

- **Aturde durante** (0,2 s): el objetivo alcanzado no se mueve ni ataca, y
  reproduce sus **Fotogramas aturdido** si los tiene;
- **Preparación**: el golpe sale tras este tiempo (los fotogramas de ataque
  ya se reproducen); un golpe recibido mientras tanto lo anula. Útil para
  que se vean venir los golpes de un enemigo;
- **Golpes en un combo**: los ataques encadenados sin esperar forman un combo
  (2.º golpe, 3.er golpe: **Fotogramas del 2.º golpe**, **del 3.er golpe**).
  Los primeros golpes apenas empujan, para que el objetivo siga al alcance;
  el último añade **Daño extra del último golpe** y empuja el doble de
  lejos;
- **Temblor de cámara al impactar**: la cámara tiembla esos píxeles cuando el
  golpe acierta.

Una entidad **Imperturbable** (ajuste de su Salud, para un jefe) ni queda
aturdida ni se interrumpe su preparación con los golpes, y apenas retrocede:
hay que bloquear sus golpes (la guardia) en lugar de impedirlos.

**Un enemigo que golpea**: dale un Ataque que hiera al jugador y un Cerebro
que lo persiga. En lugar de echársele encima, se coloca a su lado, a su
altura, lo mira y golpea al final de cada recarga. La acción **Atacar**
(`attack`) hace golpear a una entidad desde un estado del Cerebro o un grafo.

**La guardia**: marca **Puede ponerse en guardia** en el Control del jugador.
Manteniendo **V**, **H** o el botón **RB** (acción de entrada `guard`), se
detiene (**Fotogramas de la guardia**) y los golpes que vienen de delante no
lo hieren: solo retrocede un poco.

**Solo izquierda o derecha**: una entidad cuya hoja solo tiene las
direcciones `right,left` (o cuyo Cerebro voltea la imagen) solo mira de lado;
subir o bajar no la gira. Es el caso de los personajes de un beat'em up, que
se mueven sobre un suelo visto en diagonal.

### Morir {#mourir}

Con 0, la entidad está muerta: ya no recibe golpes ni hiere. Lo que ajusta su
Salud:

- **Efecto al morir**: una ráfaga de partículas (polvo por defecto);
- **Acciones al morir**: [acciones](#actions-sans-script) (`"self"`: la
  entidad muerta), por ejemplo contar los lobos ahuyentados:
  `{"action": "add", "var": "loups_chasses"}`;
- **Desaparece al morir** (marcada por defecto): sale del juego; vuelve
  cuando se recarga la escena.
- **Imagen de los restos**: una imagen que queda en su lugar, colocada como
  su Sprite (misma escala, mismos pies): la ruina de un edificio destruido.
  Hazla del mismo ancho y con la misma base que la imagen del edificio:
  SpritEd la hace por ti (Imagen → **Hacer ruinas…**);
- **Los restos permanecen (s)** (4 por defecto): la duración de esos restos.
  Sin imagen de restos, si su [Animación](#animations) tiene **Fotogramas de
  muerte**, lo que queda es su cuerpo: reproduce la muerte una sola vez (el
  último fotograma queda, tumbado por ejemplo). En ambos casos, se
  desvanecen durante el último segundo. La entidad, en cambio, ya ha salido
  del juego: cuerpos y ruinas no se pueden seleccionar, no bloquean el paso,
  y la niebla los oculta como a la entidad que fueron. 0: no queda nada.

Si su Cerebro tiene un estado llamado «Mort» (o «dead»), pasa a él en lugar de
desaparecer. El jugador, en cambio, se queda: se abre el [menú de
derrota](#menus).

Un script también lo usa: `engine.health.hit(entidad, 2)`,
`engine.health.heal(entidad)`, `engine.health.attack(entidad)`,
`engine.remove_entity(entidad)`. El motor publica `health.hit` (entidad,
puntos perdidos, origen), `health.healed` (entidad, puntos devueltos),
`health.dead` (entidad, origen), `health.attack` (atacante, entidades
alcanzadas) y `entity.removed` (entidad). La condición `{"check":
"health_below", "percent": 30}` lee esa vida: un lobo herido puede pasar a un
estado «Fuite» (huida) de su Cerebro.

### Efectos {#effets}

Un **efecto** dura unos segundos sobre una entidad (el jugador, un enemigo):

| Efecto | Lo que hace | Fuerza por defecto |
|---|---|---|
| `slow` (ralentizado) | velocidad multiplicada por 1 − fuerza | 0,5 |
| `haste` (prisa) | velocidad multiplicada por 1 + fuerza | 0,5 |
| `poison` (veneno) | pierde «fuerza» puntos de vida por segundo | 1 |
| `regen` (regeneración) | recupera «fuerza» puntos de vida por segundo | 1 |
| `stun` (aturdido) | no se mueve ni ataca | — |

La velocidad cuenta para el jugador, los personajes y los enemigos, los que
siguen un camino (un tower defense) y los vehículos. El veneno no hace
invulnerable y puede matar. Un efecto que se repite se prolonga (ganan la
duración más larga y la fuerza mayor). Un jefe **imperturbable** no queda
aturdido. La entidad toma un tinte (azul ralentizada, verde envenenada…) y
luego recupera el suyo.

Un efecto se da:

- **al herir**: el componente **Efecto infligido** (`Afflict`: efecto,
  duración, fuerza — 0 para la de por defecto —, probabilidad de 0 a 1) se
  lo da a quien hiere la entidad, por contacto (Daño por contacto), con sus
  golpes (Ataque) o sus proyectiles (Tirador). Una araña envenena, una torre
  de escarcha ralentiza, un martillo aturde;
- con la acción **`effect`** (`{"action": "effect", "kind": "haste",
  "duration": 5}`, sobre el jugador por defecto, `entity` para otra): una
  poción de velocidad, una fuente que regenera. **`cure`** quita un efecto
  (`kind`), o todos: un antídoto;
- con un script: `engine.effects.apply(entidad, "poison", 3)`,
  `engine.effects.cure(entidad)`, `engine.effects.has(entidad, "slow")`.

La prueba `{"check": "has_effect", "kind": "poison"}` dice si el jugador (o
`entity`) tiene el efecto; sin `kind`, si tiene alguno. El motor publica
`effect.started` y `effect.ended` (entidad, efecto). Los efectos desconocidos
en una acción los señala la [comprobación del
proyecto](editeur.md#verifier-le-projet).

### Puntuación y mejores puntuaciones {#score-et-meilleurs-scores}

La **puntuación** es la variable de partida `score` (`{score}` en un HUD):

- una entidad vencida da los **Puntos** de su Salud (0 por defecto; el
  jugador no da nada);
- la acción `score` añade puntos (`{"action": "score", "points": 50}`, o los
  quita con un número negativo, sin bajar de 0); `add` sobre la variable
  también funciona;
- un script: `engine.score.add(50)`.

La **tabla de mejores puntuaciones** guarda las 10 mejores, con su fecha, en
`scores.json`, en la carpeta del jugador (junto a sus [ajustes](#menus)):
sobrevive a una partida nueva y a volver a lanzar el juego. La puntuación
entra sola cuando se abre el menú `defeat` o `victory` (si el juego tiene una
variable `score`), o con la acción `record_score` (`board`: una tabla por
modo de juego, `main` por defecto). Una misma partida solo entra una vez.

Variables que se mantienen al día, para el HUD y los menús:

- `meilleur_score`: la mejor de la tabla, o la puntuación en curso en cuanto
  la supera (el «HI-SCORE» de los juegos arcade);
- `nouveau_record`: verdadero si la última puntuación registrada bate la
  tabla (prueba `new_record`);
- `classement`: su puesto en la tabla (0: no ha entrado).

El menú de derrota del motor muestra la puntuación y un nuevo récord cuando
lo hay. El menú `scores` muestra la tabla (la última puntuación registrada en
color); el menú de título del motor lleva a ella con «Mejores puntuaciones»
en cuanto no está vacía (prueba `has_scores`). Un script lee la tabla con
`engine.score.table()` y `engine.score.best()`, y la vacía con
`engine.score.clear()`. El motor publica `score.changed` (puntuación) y
`score.recorded` (puntuación, puesto, tabla).

### Arenas y oleadas de enemigos {#arenes-et-vagues-dennemis}

En un beat'em up, el jugador avanza hasta que una banda lo detiene: la
pantalla se bloquea, llegan enemigos en oleadas y se sigue adelante cuando
están todos en el suelo. Para hacerlo sin script:

1. En el mapa, traza una zona con la propiedad `arene` (o `arena`) marcada:
   la **arena**. Opcional: la propiedad `fin` (o `on_clear`), acciones en
   JSON que hacer cuando se abre (una flecha «GO», un sonido, una variable).
2. Da a los enemigos de la arena el componente **Oleada de enemigos**
   (`Wave`): **Zona de la arena** (su nombre), **Oleada** (1, 2, 3…),
   **Retraso tras el inicio de la oleada**, y por dónde **Llega**: en su
   sitio, o por el borde izquierdo o derecho de la pantalla (a su altura).

Estos enemigos no entran en el juego al cargar la escena. Cuando el jugador
entra en la arena (y la vista cabe entera en ella, para que la cámara no
salte), esta se cierra: la cámara ya no sale de la arena, unos muros
invisibles retienen a todos entre sus bordes y llega la primera oleada.
Cuando todos sus enemigos están vencidos, llega la siguiente; tras la última,
la arena se abre. Los enemigos vencidos definitivamente no vuelven: una arena
vaciada ya no se cierra. Eventos: `arena.started`, `wave.started` (arena,
número), `wave.spawned` (entidad), `arena.cleared`. La [comprobación del
proyecto](editeur.md#verifier-le-projet) señala una arena que no se
encuentra.

Para la **vida de un jefe**, añade al HUD (`menus/hud.json`) un elemento
`bar` que lleve su nombre: solo aparece con él (ver [Menús
propios](#menus-a-soi)). Para una **puntuación**, bastan las acciones al
morir de un enemigo: `{"action": "add", "var": "score", "value": 100}`, y
`{score}` en un texto del HUD.

Las imágenes de las entidades se ordenan por profundidad: la que está más
abajo en la pantalla pasa delante. Una imagen **En el suelo** (ajuste del
Sprite: una losa, una alfombra, un charco) se dibuja bajo todas las demás,
justo encima del mapa.

Un script también puede hacer entrar una entidad durante la partida:
`engine.add_entity(entidad)` (refuerzos, un proyectil). Se gestiona como las
de la escena: imagen y animación, cuerpo, Cerebro, vida, daño, ataque,
disparo, objeto recogible, plataforma móvil, grafo, script, partículas.

### La demo «Baston !» {#la-demo-baston}

Orvyx incluye una demo de beat'em up, en la carpeta `orvyx/examples/brawler`
del paquete instalado: una calle, tres arenas y sus oleadas, tres tipos de
enemigos y un jefe. Todo está hecho con los componentes del motor, sin
scripts:

- el héroe: Control del jugador con guardia, Ataque en combo de tres golpes,
  Salud, una cámara que lo sigue;
- el **Voyou** (matón) prepara sus golpes (se le puede interrumpir); el
  **Rapide** (rápido) tiene un Cerebro de dos estados: retrocede cuando lo
  golpean (`health.hit`) y luego vuelve (temporizador); el **Boss** es
  imperturbable y pasa a «Furie» (furia) por debajo de la mitad de su vida
  (`health_below`), más rápido, haciendo temblar la pantalla;
- las arenas y las oleadas (componente Oleada de enemigos), la puntuación
  (acciones al morir), «GO →» cuando se abre una arena (una variable y la
  condición `if` de un texto del HUD), la vida del jefe en el HUD (elemento
  `bar`).

Sus imágenes las dibuja la herramienta `tools/examples/brawler.py` del
repositorio, que también escribe el mapa y la escena.

### Plantillas de entidad y generadores {#modeles-dentites-et-generateurs}

Una **plantilla de entidad** es una entidad reutilizable, guardada sola en un
archivo `prefabs/<nombre>.entity`, con sus componentes y subentidades. En
ScenEd, clic derecho en una entidad de la jerarquía → **Guardar como
plantilla de entidad…**. Una plantilla arrastrada desde el panel Proyecto a
la vista (o con doble clic) coloca allí una copia: una entidad normal, que ya
no sigue a la plantilla después.

Durante el juego, se hacen aparecer copias de una plantilla:

- con la acción `spawn`: `{"action": "spawn", "prefab": "prefabs/gobelin.entity", "at": "Porte"}`
  (en un objeto del mapa o una entidad, `self` por defecto, desplazada `x` e
  `y`);
- con un **Generador** (`Spawner`), colocado donde deben aparecer las
  copias:

| Ajuste | Efecto |
|---|---|
| Plantilla de entidad | la plantilla que copiar |
| Empieza | **con la escena**, **cuando está en pantalla**, o **solo con la acción `spawner`** |
| Oleada | 0: arranca según «Empieza»; 1, 2, 3…: arranca con esa oleada (ver [Tower defense](#tower-defense)) |
| Cuántos | número de copias (0: sin fin) |
| Tiempo entre dos, el primero tras | la cadencia, y el retraso antes de la primera copia |
| Como mucho a la vez | el generador espera a que se vaya una copia antes de hacer otra (0: sin límite) |
| Dispersión al azar | las copias aparecen hasta ese número de píxeles de él |
| Acciones cuando se han ido todos | cuando lo ha hecho aparecer todo y todas sus copias han salido del juego (vencidas, recogidas…): abrir una puerta, lanzar la siguiente oleada |

Una copia tiene todo lo que tiene la plantilla: un enemigo con una
**Plataforma móvil** sobre una ruta la sigue desde el generador, un Tirador
dispara, un script arranca. Las copias no se guardan en la escena. Eventos:
`entity.spawned` (copia, generador), `spawner.done` (generador). Un script:
`self.engine.spawns.spawn("prefabs/gobelin.entity", x, y)`.

### Tower defense {#tower-defense}

Las piezas de un tower defense, sin scripts:

- **los enemigos**: una plantilla de entidad con una Plataforma móvil sobre
  el camino del mapa (**Al final: Desaparecer**, **Acciones al final de la
  ruta**: `{"action": "add", "var": "vies", "value": -1}`), una Salud y, en
  **Al morir**, la recompensa: `{"action": "add", "var": "argent", "value": 5}`;
- **las oleadas**: Generadores al principio del camino, con un número de
  **Oleada**. La oleada 1 sale con la escena; cuando todos los generadores de
  una oleada han terminado, sale la siguiente, tras el retraso de sus
  generadores (el tiempo de construir). La acción `wave` lanza la siguiente
  enseguida: una bandera **Clicable** (`Clickable`, **Acciones al hacer
  clic**) permite al jugador llamar a una oleada antes de tiempo. Las
  variables `vague` y `vagues` se muestran en el HUD; `spawner.waves_done` se
  publica tras la última;
- **las torres**: una plantilla de entidad con un componente **Torre**
  (`Tower`: **Precio**, **Mejora a** otra plantilla, **Se vende** por una
  parte de lo que costó) y un **Tirador** con un **Alcance** y un
  **Objetivo**;
- **los emplazamientos**: una entidad con un **Emplazamiento de torre**
  (`BuildSpot`, hasta cuatro torres propuestas). Un clic encima abre el menú
  `build` (el juego está en pausa): las torres y su precio; sobre una torre
  construida, **Mejorar** o **Vender**. El dinero es el del inventario: sin
  dinero suficiente, se rechaza;
- **la derrota**: en las acciones al final de la ruta, tras la vida perdida,
  `{"if": {"if": "vies", "le": 0}, "then": {"action": "open_menu", "menu": "defeat"}}`.

Un clic izquierdo en una entidad **Clicable** ejecuta sus acciones; la zona
clicable es su colisionador, si no un cuadrado de **Tamaño clicable**
píxeles.

La plantilla **Tower defense** (módulo `orvyx.core.td_template`,
`orvyx init --template tower-defense`) describe el nivel en texto, un
carácter por celda de 16 px: `S` salida del camino, `1` a `9` sus puntos de
paso en orden (en línea recta de uno a otro), `E` la base al final, `o` un
emplazamiento de torre, `T` un árbol, `F` la bandera de la siguiente oleada.
Los enemigos y las torres son plantillas de entidad (`prefabs/gobelin.entity`,
`prefabs/archer.entity`…): modifica una y cambian todas sus copias. Se
proponen tres torres: el arquero, el cañón (lento, pero fuerte) y la de
escarcha, que [ralentiza](#effets) a los enemigos alcanzados. Las vidas y el
dinero iniciales están en el grafo `logic/partie.graph` (en la Base), que se
relanza cada vez que se carga la escena; el menú `victory` se abre cuando
termina la última oleada (prueba `waves_done`).

### La demo «Les Remparts» {#la-demo-les-remparts}

Orvyx incluye una demo de tower defense, en la carpeta
`orvyx/examples/tower_defense` del paquete instalado: dos mapas hechos con la
plantilla Tower defense, sin scripts.

- **Le gué** (el vado): un camino en S, cuatro oleadas; cuando termina la
  última, el mapa siguiente (`goto` en las acciones de los generadores de la
  última oleada, con la prueba `waves_done`);
- **La passe** (el paso): un largo camino en espiral, cinco oleadas más
  densas y luego el menú de victoria.

Los textos del HUD (`hud.status`: vidas, oro, oleada) y de la victoria están
traducidos al francés y al inglés. La demo la escribe la herramienta
`tools/examples/tower_defense.py` del repositorio; un jugador automático la
termina en las pruebas (`tests/test_demo_tower_defense.py`).

### Disparos y desplazamiento {#tirs-et-defilement}

Para un **shoot'em up** (o torretas, un jefe que riega la pantalla), el
componente **Tirador** (`Shooter`) hace que una entidad lance proyectiles:

| Ajuste | Efecto |
|---|---|
| Dispara | **solo, cuando está en pantalla** (un enemigo), **mientras se mantiene la tecla de ataque** (el jugador: J, C, botón X), o **solo con la acción `fire`** |
| Hiere | al jugador, a los enemigos o a todos (como el daño por contacto); nunca al tirador |
| Daño | puntos de vida quitados por proyectil |
| Imagen, color, tamaño | la imagen del proyectil, dibujada hacia la derecha y girada en su dirección; sin imagen, un cuadrado de ese color; el tamaño es su diámetro de colisión |
| Velocidad, dirección (°) | 0: hacia la derecha, 90: hacia arriba, 180: hacia la izquierda |
| Apunta a su objetivo | dispara hacia su objetivo en lugar de la dirección |
| Alcance | 0: apunta a todas partes; si no, solo a los objetivos a menos de esa distancia del cañón, y un tirador «solo» solo dispara cuando uno de ellos está ahí (una torre) |
| Objetivo | el más cercano, el más avanzado en su ruta (de Plataforma móvil), el menos avanzado, el más débil o el más fuerte |
| Proyectiles por disparo, ángulo entre proyectiles | una ráfaga en abanico, centrada en la dirección |
| Gira en cada disparo (°) | la dirección gira de un disparo a otro: espirales |
| Tiempo entre dos disparos, primer disparo tras | la cadencia, y el retraso antes del primer disparo |
| Origen del disparo X e Y | desplazamiento del cañón respecto a la entidad |
| Radio del daño de área | al impactar, los objetivos a menos de ese radio también resultan heridos (una piedra de catapulta); 0: solo el objetivo |
| Daño a edificios (×) | el daño a una entidad que tiene un Edificio se multiplica por esto (4: una máquina de asedio) |
| Duración, detenido por los muros, efecto al impactar, sonido | — |

Un proyectil desaparece al alcanzar una entidad a la que hiere, fuera de la
vista, contra un muro o al final de su duración. No son entidades: puede
haber cientos. Eventos: `projectile.fired` (tirador, número),
`projectile.hit` (entidad alcanzada, tirador). Un script puede lanzar uno él
mismo: `self.engine.projectiles.shoot(x, y, vx, vy, target="player")`.

El **desplazamiento** se ajusta en la cámara principal (colocada sola en la
escena, no bajo el jugador): **Desplazamiento automático X** (o Y para un
desplazamiento vertical), en píxeles por segundo. La vista avanza hasta el
borde del mapa y luego publica `camera.scroll_end`. La acción `scroll` lo
ajusta en el juego: `{"action": "scroll", "x": 0}` lo detiene delante de un
jefe.

En el jugador, **Se queda en la pantalla** (Control del jugador): lo arrastra
el desplazamiento y no sale de la vista; las flechas lo mueven dentro de la
pantalla. Pon a su Rigid Body una gravedad de 0 (o desactiva la gravedad del
proyecto).

Los enemigos se colocan a lo largo del nivel con una **Plataforma móvil**
(`Mover`) con **Espera a estar en pantalla** marcado: solo arrancan cuando
la vista los alcanza. **Al final: Desaparecer** los quita del juego al final
de su trayecto (una nave que cruza la pantalla). Un enemigo con un Tirador
«solo» solo dispara cuando está en pantalla.

Para las **mejoras**, un objeto recogible (Pickup) cuyas acciones cambian el
disparo: `{"action": "shooter", "count": 3, "spread": 15}`. Para un
**jefe**, combina una Salud imperturbable, un Tirador que gira, una
Plataforma móvil que vuelve a empezar y, en sus acciones al morir,
`open_menu` hacia tu menú de victoria.

En la cámara, las **Acciones al final del desplazamiento** (`on_scroll_end`)
se ejecutan cuando la vista llega al final del mapa: pasar al nivel
siguiente (`wait` y luego `goto`), hacer entrar a un jefe…

La plantilla **Shoot'em up** (módulo `orvyx.core.shmup_template`,
`orvyx init --template shmup`) describe los niveles en texto, un carácter
por celda de 16 px: `#` roca (un muro que hiere al contacto), `P` salida,
`d` dron que cruza la pantalla, `z` caza en zigzag (puntos «Fighter N path
1», «… 2»… en el mapa), `t` torreta que apunta, `u` mejora del disparo,
`h` corazón, `B` jefe. Cada enemigo vencido añade puntos a la variable
`score`. El zoom de la cámara se elige para que la vista tenga unos 180
píxeles de alto. Elige el renderizado «Pixel art» al crear el proyecto.

### La demo «Escadrille» {#la-demo-escadrille}

Orvyx incluye una demo de shoot'em up, en la carpeta `orvyx/examples/shmup`
del paquete instalado: dos niveles con desplazamiento, hechos con la
plantilla Shoot'em up, sin scripts:

- la nave: Control del jugador «Se queda en la pantalla», Tirador con la
  tecla de ataque (conservado de un nivel a otro, como la vida), Salud;
- los **drones** cruzan la pantalla disparando recto, los **cazas** siguen un
  zigzag del mapa y apuntan, las **torretas** apuntan desde el suelo; todos
  esperan a que la vista los alcance;
- la **mejora** da tres disparos en abanico (acción `shooter`);
- al final del primer nivel, la cámara pasa al segundo (acciones al final
  del desplazamiento); al final del segundo, el **jefe** sube y baja
  disparando en espiral; vencido, abre el menú de victoria (puntuación).

La demo la escribe la herramienta `tools/examples/shmup.py` del repositorio.

### Carreras vistas desde arriba {#course-vue-de-dessus}

En el jugador, el **Desplazamiento** «Vehículo» (Control del jugador,
`steering`) lo conduce como un coche: arriba acelera, abajo frena y luego
retrocede, izquierda y derecha giran; parado, el volante no hace nada, y
marcha atrás se invierte. Su imagen mira hacia la derecha y gira con él (la
rotación del Transform es su rumbo). Los ajustes:

| Campo | Función |
|---|---|
| Velocidad | velocidad máxima en la carretera (píxeles por segundo) |
| Aceleración del vehículo | píxeles por segundo²; el freno es 2,5 veces más fuerte |
| Giro del vehículo | grados por segundo, a toda velocidad |
| Agarre del vehículo | de 0 a 1: con 1, va hacia donde mira; más bajo, derrapa |

Con un cuerpo físico (RigidBody y colisionador), los muros lo detienen y le
quitan su velocidad; sin él, los atraviesa. Un colisionador redondo es el
que mejor sigue a un vehículo que gira.

El **suelo** cuenta: las tiles pintadas con una **superficie** (ver
[Superficies](editeur.md#surfaces)) multiplican su velocidad máxima (hierba,
barro: frena suavemente hasta el nuevo límite) y le quitan agarre y
respuesta del acelerador (hielo). En un script,
`engine.world.surface_at(x, y)` devuelve la superficie de un punto. La
conducción en sí está en `orvyx.runtime.vehicle` (`Vehicle`), sin pyglet.

### Vueltas al circuito {#tours-de-piste}

Una carrera se traza con **Puertas de carrera** (componente `RaceGate`): un
rectángulo (ancho × alto) centrado en la entidad y girado con ella. La de
**orden 0** es la línea de salida y llegada (un tablero de ajedrez en
ScenEd); las demás (1, 2, 3…, numeradas en ScenEd) se cruzan en orden, los
huecos en la serie no molestan. Una vuelta cuenta cuando el corredor vuelve a
cruzar la línea tras haberlas cruzado todas: atajar o recorrer la pista al
revés no cuenta. Cruzar es entrar en el rectángulo: haz puertas lo bastante
anchas para cubrir la pista, y coloca la salida justo antes de la línea.

Un componente **Carrera** (`Race`, uno solo por escena, en la línea por
ejemplo) ajusta el número de **vueltas**, la **salida** (con la escena, o
con la acción `race`) y acciones **en cada vuelta** y **a la llegada** del
jugador (abrir un menú de victoria, pasar a la carrera siguiente…). Para el
HUD, las variables de partida `tour`, `tours`, `chrono` (tiempo de carrera,
`1:05.32`), `chrono_tour` (vuelta en curso) y `meilleur_tour` (`-` antes de
la primera) siguen al jugador. La prueba `race_finished` dice si ha cruzado
la meta.

Antes de la salida, una **cuenta atrás** (`countdown` de la Carrera, 3
segundos por defecto, 0 para ninguna) deja a los corredores en la parrilla;
la variable `depart` vale `3`, `2`, `1`, luego «Partez !» («¡Ya!») durante un
segundo, y queda vacía el resto del tiempo: basta con un texto del HUD que la
muestre en grande. `place` y `coureurs` dan el puesto del jugador y el número
de corredores.

Los **rivales** son entidades con un **Piloto de carreras** (`RaceDriver`):
conducen como el jugador (velocidad, aceleración, giro, agarre, mismas
superficies) y apuntan al centro de la siguiente puerta. Añade puertas en las
curvas para que sigan la pista en lugar de atajar por la hierba. **Prudencia
en las curvas** (0 a 1): cuánto levantan el pie cuando la curva es cerrada.
Bloqueados contra un muro, retroceden para liberarse; al llegar, se detienen
en punto muerto. Dales un cuerpo físico (RigidBody y colisionador redondo)
para que choquen con los muros y con los demás corredores.

En un script, `engine.race` mantiene a los corredores (`racer(entidad)`:
vuelta, tiempos de vuelta, mejor vuelta), `standings()` (la clasificación) y
`place_of(entidad)`; `join(entidad)` hace correr a otra entidad. Publica
`race.countdown` (segundos que quedan), `race.started`, `race.checkpoint`
(entidad, orden), `race.lap` (entidad, vuelta, tiempo) y `race.finished`
(entidad, tiempo, puesto).

La plantilla **Carreras** (módulo `orvyx.core.race_template`,
`orvyx init --template racing`) describe el circuito en texto, un carácter
por celda de 16 px: `#` carretera, `.` hierba, `:` arena, `~` barro, `i`
hielo (superficies de tiles), `W` neumáticos y `T` árboles (muros), `0` la
línea de meta, `1` a `9` las puertas, `P` la salida del jugador, `R` la de
un rival. Una puerta cruza la carretera a lo ancho, en toda su anchura. La
cámara sigue el coche del jugador, con una vista de unos 180 píxeles de
alto. Elige el renderizado «Pixel art» al crear el proyecto. Unos pianos
rojos y blancos bordean la pista (capa «Kerbs»); `winter=True` (función
`write_track`) pone nieve en lugar de la hierba y abetos nevados en lugar de
los árboles.

### La demo «Grand Prix» {#la-demo-grand-prix}

Orvyx incluye una demo de carreras, en la carpeta `orvyx/examples/racing`
del paquete instalado: dos circuitos hechos con la plantilla Carreras, sin
scripts.

- **Le Parc** (el parque): un circuito almenado, tres vueltas contra tres
  rivales, charcos de barro y árboles; a la llegada, el menú propone el
  circuito siguiente (un botón que solo aparece en esta escena, prueba
  `scene`);
- **Le Lac gelé** (el lago helado): dos largas rectas sobre el hielo, dos
  vueltas contra cuatro rivales más rápidos.

Los trazados los dibuja la herramienta `tools/examples/racing.py` del
repositorio a partir de las curvas de cada circuito (una puerta antes y
después de cada curva); un jugador automático termina la carrera en las
pruebas (`tests/test_demo_racing.py`).

### Estrategia en tiempo real {#strategie-en-temps-reel}

Las piezas de un juego de estrategia al estilo de Age of Empires, sin
scripts:

- **los bandos**: una **Unidad** (`Unit`) o un **Edificio** pertenece a un
  bando, del 1 al 8. El bando 1 es el del jugador, los demás son sus
  rivales. El objetivo **Los otros bandos** (`foes`) de un Ataque, un Tirador
  o un Daño por contacto hiere a las entidades de un bando distinto del suyo;
- **las unidades**: una entidad con el componente **Unidad** (bando,
  **Velocidad**, **Alcance de visión**, **Tamaño de selección** sin
  colisionador), una Salud y un Ataque (cuerpo a cuerpo) o un Tirador (a
  distancia, **Dispara**: «Con la acción fire», **Apunta a su objetivo**
  marcado, **Detenido por los muros** desmarcado);
- **la selección**: un clic izquierdo en una de tus unidades la elige, un
  rectángulo trazado con el ratón elige todas las que cubre, Mayús añade a la
  selección (o quita la unidad pulsada), un clic en el suelo vacía la
  selección. Una elipse del color del bando marca las unidades elegidas;
  aparece una barra de vida encima de las unidades elegidas o heridas. En un
  mapa isométrico, se hace clic en la **imagen** de una unidad, un edificio o
  un recurso (su parte visible; la de delante si dos se solapan), la elipse
  está bajo sus pies, y el rectángulo elige las unidades cuyo centro del
  cuerpo está dentro;
- **las órdenes**: un clic derecho en el suelo envía allí a las unidades
  elegidas, en formación alrededor del punto, de cara a la marcha: en
  primera fila las que golpean de cerca, luego los tiradores, luego las demás
  (sanadores, obreros, máquinas); rodean los muros. Un clic derecho en un
  rival les hace atacarlo. Una unidad cuerpo a cuerpo va al contacto; una
  unidad que dispara se detiene a su **Alcance**. Por el camino no atacan;
  con **Ctrl + clic derecho**, **avanzan atacando** lo que se cruzan (marca
  roja);
- **la respuesta**: una unidad en reposo ataca por sí misma al rival más
  cercano que entra en su vista, lo persigue un poco y luego vuelve a su
  puesto;
- **los grupos**: Ctrl + una cifra memoriza la selección, la cifra la
  recupera; dos veces seguidas, la vista va a ella;
- **la vista**: una cámara en **Vista libre** se mueve con las flechas, el
  stick o el ratón en el borde de la ventana (ver [Cámara](#camera));
- **el final de la partida**: un bando que ya no tiene ninguna unidad ni
  edificio vivo queda derrotado (prueba `{"check": "camp_defeated",
  "camp": 2}`). Derrotado el bando del jugador, se abre el menú de derrota;
  derrotados todos sus rivales, el menú `victory` del proyecto, si tiene
  uno. Justo antes, el **balance** de la partida se guarda en variables del
  juego, para esos menús: `stat_time` («12:34»), y para el jugador
  `stat_trained` (unidades entrenadas), `stat_lost`, `stat_killed`,
  `stat_built` (edificios construidos), `stat_buildings_lost`, `stat_razed`
  (edificios rivales destruidos), `stat_gathered` (recursos recogidos),
  `stat_researched`; las mismas como `stat_foe_…` para sus rivales juntos
  («Unidades eliminadas {stat_killed} — {stat_foe_killed}»).
  `self.engine.economy.stat(bando, "killed")` las lee en el juego.

La acción `{"action": "send_units", "to": "Gué", "camp": 2}` envía las
unidades de combate de un bando (2 por defecto) hacia un punto del mapa:
avanzan atacando lo que se cruzan (un ataque previsto en un grafo, por
ejemplo). Un script pasa por `self.engine.units`: `select`, `order_move`
(`attack=True`: atacando), `order_attack`, `stop`.

Con mando, el stick mueve la vista, pero la selección y las órdenes se hacen
con el ratón.

#### Economía y producción {#economie-et-production}

Cuatro recursos: **comida**, **madera**, **oro** y **piedra**.

- **el bando**: una entidad con el componente **Bando** (cualquiera,
  invisible si hace falta) da las **reservas iniciales** de un bando y su
  **Población máxima**. Las reservas del jugador están en las variables
  `nourriture`, `bois`, `or`, `pierre`, `population` y `population_max`
  (para mostrar en el HUD: `{bois}`);
- **los yacimientos**: un **Yacimiento** (`Deposit`: recurso, **Cantidad**,
  0 para inagotable) es un árbol, un arbusto, una mina. Vaciado, desaparece;
- **los obreros**: una Unidad con el componente **Obrero** (`Worker`:
  **Carga como mucho**, **Recogida por segundo**, **Velocidad de
  construcción**, **Construye 1** a **12**: plantillas de entidad de
  edificios). Un clic derecho en un yacimiento: recogen, llevan al depósito
  más cercano que recibe ese recurso y vuelven; vaciado el yacimiento, pasan
  al más cercano del mismo recurso. Un clic derecho en una obra: la
  construyen. Un obrero no responde a los ataques;
- **los edificios**: un **Edificio** (`Building`: bando, **Cuesta** de cada
  recurso, **Tiempo de construcción**, **Aloja** población, **Recibe** tal
  recurso, **Entrena la unidad 1** a **4**) bloquea el paso de las unidades.
  Con un obrero elegido, el panel de la parte inferior de la pantalla muestra
  lo que construye: un clic en un edificio hace que siga al ratón (rojo: no
  hay sitio o no hay con qué pagarlo), un clic lo coloca y el obrero va a
  construirlo; el clic derecho cancela. Una obra empieza con el 10 % de su
  vida y no aloja, ni recibe, ni entrena nada antes de estar terminada;
- **las murallas**: un edificio **Colocado en línea (muros)** se coloca
  arrastrando el ratón: pulsar, arrastrar y soltar coloca un tramo por celda
  a lo largo de la línea (los que no caben o no se pueden pagar están en
  rojo y no se colocan). Los obreros pasan de un tramo terminado a la obra
  vecina. Una **Puerta (deja pasar a su bando)** solo bloquea a los otros
  bandos. Una unidad que ya no tiene camino (una muralla cerrada) va recto y
  se detiene en el primer edificio; si es rival y ella avanza atacando (o
  lucha por sí misma), lo ataca. La plantilla Estrategia tiene una
  **empalizada** y una **puerta**;
- **los barcos**: una Unidad con **Navega** marcado solo va por las tiles de
  agua (propiedad `eau`): tiene su propia cuadrícula de caminos y se detiene
  en la orilla. Un edificio con **Construido en la orilla** marcado (un
  puerto) se coloca a caballo sobre la orilla, la parte trasera en tierra y
  la delantera en el agua; los barcos que entrena salen al agua. Un
  yacimiento con **En el agua** marcado (peces) solo lo recogen los obreros
  que navegan, y entregan a un edificio de la orilla; los obreros a pie no lo
  recogen. La IA no construye puertos. La plantilla Estrategia tiene un
  puerto, el barco de pesca, la galera (arqueros) y bancos de peces («F» en
  su mapa);
- **las tecnologías**: una plantilla de entidad con el componente
  **Tecnología** (`Technology`: **Tiempo de investigación**, costes, **Solo
  las entidades con** tal componente, **Efecto 1** a **3**) se pone en un
  **Entrena** del edificio, como una unidad: aparece en su panel, se paga,
  ocupa su sitio en la cola. Una vez terminada la investigación, cada efecto
  «`Componente.ajuste+valor`» (`Attack.amount+2`, `Unit.speed+6`,
  `Health.maximum+10`: la vida sigue) se suma a las entidades del bando,
  presentes y entrenadas después. Una tecnología solo se investiga una vez
  por bando (`economy.has_researched`, evento `economy.researched`); la IA no
  las investiga. La plantilla Estrategia tiene una forja (forjado, emplumado,
  cota de malla), la herboristería en la iglesia y la carretilla en el
  centro urbano;
- **los sanadores**: una Unidad con el componente **Sanador** (`Healer`:
  **Cura** tanta vida cada vez, **Tiempo entre dos curas**, **Alcance de las
  curas**, **También repara edificios**) devuelve la vida a las unidades
  heridas de su bando: en reposo, va por sí mismo a curar a la más cercana
  que ve; un clic derecho en un aliado herido lo envía allí. No lucha. El
  monje de la plantilla Estrategia (entrenado en la iglesia) es uno;
- **el entrenamiento**: con un edificio elegido, el panel muestra las
  unidades que entrena (una **Unidad** también tiene un precio, un **Tiempo
  de entrenamiento** y una **Población**). Un clic las pone en cola (5 como
  mucho), un clic en la cola cancela la última y reembolsa; un clic derecho
  en el suelo fija el punto de reunión. Un entrenamiento espera mientras la
  población está al máximo (construye casas). Una barra azul encima del
  edificio muestra cómo va el entrenamiento (o la investigación), y cuántas
  esperan en la cola;
- **las teclas**: los botones del panel (construir, entrenar, investigar)
  tienen cada uno una tecla, escrita en su esquina: E, R, T, Y, U, F, G, B,
  N, M, K, O, en orden (las letras que dejan libres los movimientos de la
  vista, tanto en AZERTY como en QWERTY).

Un script pasa por `self.engine.economy`: `stock`, `add`, `pay`, `gather`,
`build`, `place`, `train`, `cancel`, `set_rally`. Eventos:
`economy.changed`, `economy.delivered`, `building.placed`,
`building.completed`, `unit.trained`, `economy.refused`.

#### Rivales controlados por el ordenador {#adversaires-menes-par-lordinateur}

En el componente **Bando** de un rival, **Controlado por el ordenador**:
**Fácil**, **Normal** o **Difícil** (**No**: nadie lo controla; el bando 1,
el del jugador, nunca lo está). La IA juega con las mismas reglas que el
jugador, con los obreros, edificios y plantillas de entidad de su bando. A
intervalos regulares (más a menudo en difícil):

- envía a sus obreros en reposo a recoger el recurso que más le falta: una
  parte fija de cada recurso (sobre todo comida y madera), más lo que le
  falta para su próxima tecnología (el oro de una investigación, por
  ejemplo); como mucho cada 10 s, pasa un recolector del recurso mejor
  servido al que falta;
- entrena obreros hasta tener **Ordenador: obreros deseados**;
- construye una casa cuando la población se acerca al máximo, edificios que
  entrenan combatientes (de tipos distintos: uno en fácil, dos en normal,
  tres en difícil), un depósito cerca de los yacimientos demasiado lejos de
  los suyos; deja un paso alrededor; un **puerto** en su lado del agua (el
  camino recto de su base al puerto no cruza el agua; sin sitio, prueba los
  bancos siguientes y vuelve a intentarlo 20 s después), frente a los peces
  cercanos a su base, una vez entrenados 8 obreros (luego dos barcos de
  pesca); nunca barcos de guerra;
- entrena combatientes hasta el tamaño de su próximo ataque (y dos más);
  pasada la mitad, ya no toca lo que ahorra para su próxima tecnología;
- **investiga** (normal y difícil) las tecnologías que puede pagar dos
  veces;
- **defiende**: si alcanzan uno de sus edificios o unidades, o si un rival
  se acerca a sus edificios, sus combatientes en reposo van a atacarlo; con
  tres rivales o más cerca de su base, también hace volver a su ejército
  que había salido a atacar;
- **ataca**: pasado **Ordenador: primer ataque tras**, en cuanto tiene
  **Ordenador: ataca con** combatientes en reposo, avanzan atacando hacia el
  edificio rival más cercano. Cada ataque hace mayor el siguiente. También
  salen **oleadas** a intervalos regulares (5 min en fácil, 3 en normal, 2
  en difícil tras el último ataque) con lo que tiene, al menos la mitad; uno
  de cada dos ataques es una **incursión** contra los obreros rivales.

La dificultad también cambia la velocidad de recogida de sus obreros (× 0,7
en fácil, × 1,3 en difícil), y el tamaño y el momento de sus ataques.
Eventos: `strategy.attack` (bando, unidades, objetivo), `strategy.defend`
(bando, rival).

#### Mapa y niebla {#carte-et-brouillard}

Dos casillas de la cámara principal:

- **Minimapa**: arriba a la derecha de la pantalla, el mundo en pequeño: el
  suelo, los muros, los yacimientos (color de su recurso), las unidades y los
  edificios (color de su bando), la niebla y el marco de la vista. Un clic (o
  un arrastre) encima lleva allí la vista, un clic derecho envía allí las
  unidades elegidas. En un mapa isométrico, muestra el mapa tal como se ve,
  en rombo. Mide 170 px de lado, menos en una ventana pequeña (como mucho un
  cuarto de su ancho y el 30 % de su alto);
- **Niebla de guerra**: el mapa está cubierto de celdas de 32 px, **negras**
  mientras nunca se han visto, **oscurecidas** una vez vistas, **claras** al
  alcance de visión de una unidad (**Alcance de visión** de la Unidad) o de
  un edificio (**Alcance de visión** del Edificio) del jugador. En una celda
  oscurecida se ven el terreno, los yacimientos y los edificios rivales, no
  las unidades rivales (ni su barra de vida). En un mapa isométrico, las
  celdas siguen siendo cuadradas en el espacio del mapa: se dibujan como
  rombos. Los bordes están suavizados: cada celda se funde con sus vecinas.

Cuando una unidad o un edificio del jugador es alcanzado por un rival, el
juego da la alerta: el sonido **Alerta** del Bando del jugador, el mensaje
«Vous êtes attaqué !» («¡Te atacan!») bajo la barra de recursos, un cuadrado
rojo que parpadea en el minimapa (`minimap.ping(x, y)`) y el evento
`camp.attacked`. No más de una alerta cada 12 s, salvo en otro lugar del
mapa.

Un script pasa por `self.engine.fog`: `visible_at(x, y)`,
`shown(entidad)`, `reveal_all()` (revelarlo todo, al final de la partida por
ejemplo).

#### La plantilla Estrategia {#le-modele-strategie}

La plantilla **Estrategia** (módulo `orvyx.core.rts_template`,
`orvyx init --template strategy`) crea una partida de dos bandos: cada uno
tiene un centro urbano (recibe todos los recursos y entrena aldeanos), tres
aldeanos y un miliciano; el rival lo controla el ordenador (Normal). Los
aldeanos construyen casas, granjas (un edificio que también es un yacimiento
de comida), almacén, cuartel (milicianos), campo de tiro (arqueros), torre
de vigía (dispara, como el centro urbano), forja (tecnologías), iglesia
(monjes), taller de asedio (catapultas), puerto (barcos de pesca, galeras),
empalizadas y puertas. Cada bando tiene sus plantillas de entidad
(`prefabs/1/`, `prefabs/2/`) y sus imágenes, de su color. El mapa se
describe en texto, un carácter por celda de 16 px: `.` hierba, `~` agua,
`F` peces en el agua, `T` árbol, `B` arbusto de bayas, `G` oro, `P` piedra,
`1` a `4` el centro urbano de un bando. La cámara está en vista libre, con
minimapa y niebla; el HUD muestra las reservas; los menús `victory` y
`defeat` muestran el balance de la partida, el jugador frente a sus rivales.

### La demo «Deux Rives» {#la-demo-deux-rives}

Orvyx incluye una demo de estrategia, en la carpeta `orvyx/examples/strategy`
del paquete instalado: dos mapas hechos con la plantilla Estrategia, sin
scripts.

- **La Plaine** (la llanura): un rival fácil, al otro lado de una gran
  llanura salpicada de bosquecillos y minas; tras la victoria, el menú
  propone el mapa siguiente;
- **Les Deux Rives** (las dos orillas): un río que se cruza por tres vados,
  dos rivales (normal y difícil), que también luchan entre sí.

### Trampas y puntos de control {#pieges-et-points-de-reprise}

En TileMapEd, unas zonas (una capa de objetos que no es «Collisions») hacen
trampas y puntos de control, sin scripts:

- una zona con la propiedad `degats` (un número) hiere al jugador que está
  en ella, una vez por periodo de invulnerabilidad: **pinchos**, **lava**. Lo
  empuja, hacia arriba en un juego de plataformas, hacia atrás si no;
- con además la propiedad `reprise` (booleano verdadero), lo devuelve a su
  último punto de control en lugar de empujarlo: un **agujero**;
- una zona con la propiedad `checkpoint` (booleano verdadero) es un **punto
  de control**: entrar en ella memoriza el sitio donde está el jugador.

El jugador vuelve al último punto de control de la escena cuando cae en un
agujero, cuando elige «Recommencer» (Volver a empezar) tras una derrota y
con la acción `respawn`. Sin ningún punto de control alcanzado, vuelve al
sitio por donde entró en la escena. Los puntos alcanzados se conservan con la
partida (partida guardada incluida). El motor publica `checkpoint.reached`
(nombre de la zona) y `player.respawned` (jugador).

## Objetos recogibles {#objets-a-ramasser}

El componente **Objeto recogible** hace una moneda, una llave o un corazón:
el jugador lo recoge al tocarlo (a **Alcance** píxeles), y desaparece para
siempre (no vuelve ni con la escena, ni al cargar una partida guardada). Lo
que hace, en orden:

- **Objeto** y **Número**: da un objeto del [inventario](#inventaire);
- **Suma a la variable** y **Cantidad**: cuenta las monedas (`pieces`), o
  añade dinero (`argent`);
- **Cura**: devuelve puntos de vida al jugador;
- **Acciones al recogerlo**: [acciones](#actions-sans-script) (`"self"`: el
  objeto), por ejemplo abrir una puerta cuando se coge la llave;
- **Sonido** y **Efecto**: un efecto de sonido y una ráfaga de partículas.

El motor publica `pickup.collected` (objeto, jugador). La [comprobación del
proyecto](editeur.md#verifier-le-projet) señala un objeto o una acción
desconocidos.

## Inventario {#inventaire}

Los objetos del juego se describen en `items/*.json` (ver [el formato del
proyecto](format-projet.md#les-objets-itemsjson)): nombre y descripción
(traducidos), icono, se apila o no, precio, acciones al usarlo, se consume o
no. **Juego → Objetos del juego…** los edita en el editor.

El jugador los recibe sin scripts:

| Acción o prueba | Efecto |
|---|---|
| `{"action": "give", "item": "potion", "count": 2}` | da objetos (uno solo si no se apila) |
| `{"action": "take", "item": "cle"}` | quita objetos; falla si no hay suficientes |
| `{"action": "use_item", "item": "potion"}` | el jugador lo usa (sus acciones, luego desaparece si se consume) |
| `{"check": "has_item", "item": "cle", "count": 1}` | el jugador tiene al menos tantos |

El inventario se guarda en la memoria de la partida
(`self.game["inventaire"]`): se guarda con ella. Un script también lo usa:
`self.engine.inventory.give("potion")`, `.take(…)`, `.has(…)`, `.use(…)`,
`.contents`.

**Menú Inventario**: tecla **I** o **Tab** (botón **Y** del mando), o
«Inventario» en la pausa. Muestra cada objeto (icono, nombre, número) y la
descripción del elegido; Intro lo usa (una poción cura). La misma tecla lo
cierra. Un `menus/inventory.json` del proyecto lo sustituye: el elemento de
`id` `items` pasa a ser la lista de objetos, el elemento `description` la
descripción.

### Cofres, puertas, interruptores, bloques {#coffres-portes-interrupteurs-blocs}

Las piezas de una mazmorra, sin scripts, cada una un componente que añadir a
una entidad que tiene una imagen:

- **Cofre** (`Chest`): el jugador lo abre con **Intro**, **Espacio** o el
  botón **A** cuando está muy cerca. Recibe el **Objeto dentro** (**Número**
  veces), la imagen pasa a ser la **Imagen abierto**, se hacen las
  **Acciones al abrir**. Un cofre abierto sigue abierto (incluso tras guardar
  la partida).
- **Puerta cerrada con llave** (`Lock`): dale una caja de colisión, y es un
  obstáculo. Con un **Objeto llave**, el jugador que la toca teniendo la
  llave la abre (la llave se gasta si **Usa la llave** está marcado); sin la
  llave, Intro delante de ella muestra el **Mensaje sin la llave** («C'est
  fermé à clé.», «Está cerrada con llave.»). Con **Se abre cuando la variable
  es verdadera**, se abre sola cuando esa variable de partida se vuelve
  verdadera (un interruptor, una misión). Una puerta abierta desaparece para
  siempre.
- **Interruptor** (`Switch`): mantiene una **Variable** de partida
  (verdadera: encendido). Una **palanca** cambia con Intro; una **losa** está
  encendida mientras alguien (el jugador, un bloque, un enemigo) está encima
  (marca **En el suelo** en su Sprite: se dibuja bajo los personajes).
  Encendido, muestra la **Imagen encendido**; sus **Acciones al encender** y
  **al apagar** se hacen en cada cambio.
- **Bloque empujable** (`Pushable`): un obstáculo (caja de colisión, sin
  cuerpo rígido) que el jugador empuja caminando contra él durante **Empujar
  durante** segundos: se desliza un **Paso** (16 px), si el sitio está libre.
  Su posición se recuerda.

Un enigma clásico: un bloque empujable sobre una losa cuya variable abre una
puerta (`variable` de la puerta = la de la losa). Eventos: `chest.opened`
(cofre, objeto), `lock.opened`, `switch.changed` (interruptor, encendido),
`block.pushed`. La [comprobación del proyecto](editeur.md#verifier-le-projet)
señala un objeto o una llave desconocidos.

### La demo «Le Donjon» {#la-demo-le-donjon}

Orvyx incluye una aventura de acción vista desde arriba, en la carpeta
`orvyx/examples/dungeon` del paquete instalado, hecha con la plantilla
**Vista desde arriba**: cinco salas, sin scripts.

1. **La entrada**: un cofre da una llave pequeña, que abre la puerta del
   estanque.
2. **El estanque**: agua (tiles automáticas), gelatinas; una palanca abre la
   reja del este; al norte, la puerta del guardián pide la llave grande.
3. **El enigma**: un bloque empujable al final de un pasillo, sobre una losa
   que abre la reja de un cofre (una llave pequeña).
4. **La cripta**, tras una puerta cerrada con llave: esqueletos (Ataque con
   preparación, Cerebro que persigue) y el cofre de la llave grande.
5. **El guardián**: una gelatina gigante cuyo Cerebro retrocede tras cada
   golpe recibido y pasa a «Furie» (furia) por debajo de la mitad de su vida;
   vencida (acciones al morir), abre la reja de la escalera, que termina la
   partida.

El HUD cuenta las llaves pequeñas (`{items[cle]}`), muestra la llave grande
cuando se tiene (condición `has_item`) y la vida del guardián durante el
combate.

La plantilla **Vista desde arriba** (módulo `orvyx.core.topdown_template`)
describe los mapas en texto, un carácter por celda: `#` muro, `~` agua, `S`
escalera de salida, `P` salida del jugador, `e` gelatina, `h` corazón, `k`
cofre con llave, `L` puerta cerrada con llave, `l` palanca y `g` su reja,
`_` losa y `G` su reja, `O` bloque. Un proyecto nuevo Vista desde arriba
recibe una primera sala. La demo la escribe la herramienta
`tools/examples/dungeon.py` del repositorio.

### Dinero y tienda {#monnaie-et-boutique}

El dinero del jugador es la variable de partida `argent`: se da con
`{"action": "add", "var": "argent", "value": 3}`, se comprueba con
`{"if": "argent", "ge": 10}`. Se muestra en el inventario.

| Acción | Efecto |
|---|---|
| `{"action": "buy", "item": "potion"}` | compra un objeto a su precio (`price`: otro precio, `count`: varios); falla sin dinero suficiente |
| `{"action": "sell", "item": "epee"}` | vende un objeto (la mitad de su precio, o `price`) |
| `{"action": "shop", "items": ["potion", {"item": "epee", "price": 8}], "sell": true, "title": "Chez Lise"}` | abre la tienda |

La tienda (menú `shop`) muestra el dinero del jugador, una línea por objeto
(icono, nombre, precio) y la descripción del elegido; Intro lo compra. Sin
dinero suficiente, la compra se rechaza: «No hay suficiente dinero.» (igual
para un objeto que no se apila y que ya se tiene). Con `"sell": true`,
«Vender» pasa a la lista de objetos del jugador que tienen precio. Desde un
diálogo con opciones, la acción `shop` en las acciones de una opción abre la
tienda (`"end": true` termina el diálogo a la vez). Un `menus/shop.json` del
proyecto sustituye la maquetación (elementos `title`, `money`, `items`,
`description`, `message` y `mode`).

## Diario de misiones {#journal-de-quetes}

Las misiones se describen en `quests/*.json` (ver [el formato del
proyecto](format-projet.md#les-quetes-questsjson)): un título, una
descripción y etapas, textos o claves de los archivos de idioma (traducidos).
**Juego → Misiones del juego…** las edita en el editor.

Se hacen avanzar sin scripts, desde un diálogo, una zona, un menú o un estado
de la IA:

| Acción o prueba | Efecto |
|---|---|
| `{"action": "quest_start", "quest": "pont"}` | empieza la misión (nada si ya está empezada o terminada) |
| `{"action": "quest_step", "quest": "pont"}` | pasa a la etapa siguiente (`step`: a esa etapa, contando desde 0); empieza la misión si hace falta |
| `{"action": "quest_done", "quest": "pont"}` | termina la misión, aunque no hubiera empezado |
| `{"check": "quest_active", "quest": "pont"}` | la misión está en curso |
| `{"check": "quest_done", "quest": "pont"}` | la misión está terminada |

Una misión terminada sigue terminada: no vuelve a empezar. Una misión que
empieza o termina se anuncia arriba de la pantalla («Nueva misión: …»,
«Misión completada: …») durante tres segundos de juego; un script muestra
otros avisos con `self.engine.ui.notify("…")`.

El diario se guarda en la memoria de la partida (`self.game["quetes"]`): se
guarda con ella y lo vacía una partida nueva. Un script también lo usa:
`self.engine.quests.start("pont")`, `.step(…)`, `.done(…)`,
`.is_active(…)`, `.is_done(…)`, `.active()`, `.finished()`; los eventos
`quest.started`, `quest.step` y `quest.done` se publican en el bus.

**Página Misiones**: tecla **L** (botón **Back** del mando), o «Misiones» en
la pausa. Muestra las misiones en curso (título y etapa en curso), luego las
misiones terminadas. La misma tecla la cierra. Un `menus/quests.json` del
proyecto la sustituye: el elemento de `id` `active` pasa a ser las misiones
en curso, `finished` las terminadas (bajo `finished_title`).

## Muros, zonas y puertas (TileMapEd) {#murs-zones-et-portes-tilemaped}

Se dibujan con las herramientas de objetos de TileMapEd (ver el
[tutorial](../tutoriels/carte-de-tuiles.md)).

- Una capa de objetos llamada «Collisions» (o con la propiedad `collision`)
  da los muros. El borde del mapa es un muro.
- Un muro con la propiedad `traversable` (booleano verdadero) es una
  **plataforma atravesable**: solo bloquea lo que llega por encima. En un
  [juego de plataformas](#jeu-de-plateforme), se atraviesa saltando desde
  abajo y uno se posa en ella al caer; abajo + salto la atraviesa hacia
  abajo.
- Las demás capas de objetos dan **zonas**: se entra en ellas sin que nada
  te detenga.
- Una zona con la propiedad `cible` (archivo de una escena) es una
  **puerta**; `arrivee` nombra el objeto del mapa de llegada donde aparece el
  jugador; `transition` y `couleur_transition` sustituyen el fundido del
  proyecto para esa puerta (ver [Transiciones de
  escena](#transitions-de-scene)).
- Una zona con la propiedad `dialogue` se lee con la tecla Acción (un
  cartel).
- Un objeto con la propiedad `particules` emite un efecto (una chimenea:
  `fumée`).
- Una zona con la propiedad `meteo` cambia el tiempo (ver [Tiempo
  atmosférico](#meteo)).
- Una zona con la propiedad `action` ejecuta acciones cuando el jugador
  entra, `action_sortie` cuando sale (ver [Acciones sin
  script](#actions-sans-script)).
- Una zona con la propiedad `graphe` (un archivo `logic/*.graph`) ejecuta los
  eventos `enter` y `exit` de ese [grafo de nodos](#graphes-de-nuds), en
  lugar de o además de `action` y `action_sortie`.

Un mapa girado en ScenEd (rotación del Transform) también lo está en el
juego, con sus muros y sus zonas: gira alrededor de su esquina superior
izquierda. Las tiles volteadas o giradas en Tiled, y los objetos girados, se
leen como en Tiled.

### Mapas isométricos {#cartes-isometriques}

Un mapa de Tiled de orientación **isométrica** (celdas en rombo) se juega
como cualquier otro: basta con colocarlo en la escena (componente
Renderizador de tilemap). El juego sigue **en el espacio del mapa**, el de
los objetos de Tiled: una celda es ahí un cuadrado de «alto de tile» de lado
(32 × 32 para tiles de 64 × 32). Las posiciones de las entidades, los muros,
las zonas y las puertas, la física, la IA y la búsqueda de camino se cuentan
ahí, como en un mapa normal; solo la visualización se proyecta en rombos.

- **Suelo y decorado**: la primera capa de tiles es el suelo, dibujado bajo
  todo lo demás. Las capas siguientes (árboles, muros, rocas: tiles más altas
  que una celda, apoyadas en la parte inferior de su rombo como en Tiled) se
  **ordenan con las entidades**: lo que está más abajo en la pantalla pasa
  delante. Así, el héroe pasa detrás de un árbol al subir y delante al bajar.
  La propiedad de capa `trier` (booleano) cambia esta elección.
- **Entidades**: una entidad tiene los **pies** en su posición (la parte
  inferior de su imagen), y es su profundidad la que cuenta para ordenar. Su
  colisionador es una caja del espacio del mapa alrededor de los pies. El
  ajuste **Pies por encima de la base de la imagen** del Sprite (`foot`, en
  píxeles de la imagen) sube ese punto en la imagen: para un edificio dibujado
  sobre su huella en el suelo, es la distancia de la esquina inferior del
  rombo a su centro (la mitad del alto del rombo), y la posición de la
  entidad es entonces el centro de la huella. ScenEd muestra la imagen en el
  mismo sitio.
- **Jugador**: va en ocho direcciones en pantalla: la flecha derecha lo lleva
  a la derecha de la pantalla (en diagonal en el mapa), a su velocidad. Con
  **Seguir los ejes isométricos** (componente Control del jugador), derecha e
  izquierda siguen un eje del mapa, arriba y abajo el otro (diagonales de la
  pantalla), como en los juegos que se juegan «en rombo».
- **Animaciones**: de cuatro u ocho direcciones, elegidas según el
  desplazamiento en pantalla (ver [Animaciones](#animations)).
- **Cámara**: sigue al jugador y se queda en el rectángulo que contiene el
  rombo del mapa; la zona muerta está en píxeles de la pantalla.
- **Decorado difuminado**: una tile ordenada (un árbol, un muro) que pasa por
  delante del jugador y lo oculta se vuelve transparente, y vuelve cuando él
  sale. Solo cuentan sus píxeles opacos: la esquina transparente de la imagen
  de una casa no la hace palidecer. La propiedad de capa `estomper`
  (booleano) a falso lo impide.
- **Sombra**: cada personaje animado tiene una pequeña sombra en el suelo,
  bajo sus pies, que ayuda a ver dónde está. Su ancho sigue la parte visible
  de la imagen (el primer fotograma de una hoja), no la celda entera: una
  celda ensanchada para un hachazo no da una sombra demasiado grande. Una
  unidad oculta por la niebla también oculta su sombra.
- **Objetos tile** (una casa, una roca colocadas en una capa de objetos, ver
  [el editor](editeur.md#objets-tuiles)): ordenados con las entidades según
  su **huella en el suelo**. Un personaje detrás de la casa pasa detrás de
  ella; al lado o delante, pasa delante, incluso cuando la huella es larga y
  estrecha. Se difuminan como el decorado.

**Tarimas y escaleras** (altura): una capa de tiles que tiene la propiedad
`niveau` (entero, 1 o más) es un **nivel**: cada una de sus celdas pintadas
es un suelo a esa altura (una tarima, un tejado). Una tile que tiene la
propiedad `escalier` une el nivel de su capa (0 sin propiedad) con el de
encima. En el juego:

- solo se sube y se baja por las escaleras: el borde de una tarima es un
  muro, desde abajo como desde arriba;
- un personaje sobre una tarima se dibuja más arriba (su sombra también), y
  cada vez más arriba al subir la escalera; pasa delante del bloque que lo
  sostiene, y ese bloque no se difumina bajo sus pies;
- la búsqueda de camino (IA, desplazamiento con el ratón) pasa por las
  escaleras, y un clic en la parte de arriba de una tarima apunta a la
  tarima;
- la altura de un nivel en pantalla es la propiedad de mapa
  `hauteur_niveau` (píxeles), por defecto el alto de una celda: un bloque de
  64 × 64 sobre celdas de 64 × 32 tiene su parte de arriba justo ahí.

La capa de nivel no se desplaza: sus tiles se dibujan como las demás (el
bloque de la tarima lleva él mismo sus lados). Lo que se coloca *sobre* la
tarima (un árbol) va en una capa del mismo nivel, desplazada hacia arriba la
altura del nivel (desplazamiento vertical de la capa, como en Tiled). La
plantilla isométrica tiene una pequeña tarima y su escalera.

**Efectos de pantalla** (componente Ambiente, ver `orvyx.runtime.post`): una
última pasada sobre toda la imagen del mundo (la interfaz sigue nítida)
añade el **bloom** (lo que supera el **umbral** de luminosidad irradia), la
**aberración cromática** (rojo y azul desplazados hacia los bordes), los
**píxeles gordos** (en píxeles del juego), la **pantalla de tubo** (bordes
abombados, líneas de barrido), el **grano** de película y la **ondulación de
calor**. Un script los hace variar como el resto del ambiente:
`self.ambience({"heat": 0.6}, fade=3)`.

**Shaders del proyecto** (ver `orvyx.core.shaders`): un archivo `.glsl` del
proyecto (en `assets/shaders`) describe un efecto con una función
`vec4 effect(vec4 color, vec2 uv, vec2 pixel)`; Orvyx proporciona `time`,
`resolution` y `pick(uv)` (el color de la imagen en `uv`). El componente
**Shader** lo conecta al sprite de la entidad (el destello, el contorno y la
disolución se le añaden), el componente **Shader de pantalla** a toda la
pantalla, tras la iluminación y los efectos de pantalla. Cada `uniform` del
archivo pasa a ser un ajuste del componente en el inspector; el comentario
que sigue a su declaración lo describe
(`uniform float force; // Force : 0 .. 2 = 1`, un color:
`uniform vec3 lueur; // Lueur = #ffd080`). En el juego, un archivo modificado
se recarga enseguida; un error de compilación se escribe en el registro con
la línea del archivo, y la imagen se dibuja sin el efecto. En ScenEd, el
botón **Vista previa…** del componente muestra el efecto sin lanzar el juego:
el sprite de la entidad (o la imagen de la escena, para un shader de
pantalla) pasado por el shader, animado, con los ajustes del inspector; el
archivo se vuelve a leer en cuanto cambia y un error se muestra bajo la
imagen. La compilación del juego se lleva los shaders con los demás archivos
del proyecto.

**Estilos de transición** (ver `orvyx.core.transitions`): el velo de un
cambio de escena se vuelve opaco (`fade`), o cae en cuadrados (`dissolve`),
barre la pantalla (`wipe`), se cierra en iris (`circle`) o en rombo
(`diamond`), baja como persianas (`blinds`). El estilo por defecto se ajusta
en la sección `transition` del manifiesto (`"style": "circle"`), el de una
puerta con su propiedad `style_transition`, el de una acción `goto` con
`fade_style`.

**Efectos visuales** (ver `orvyx.runtime.visual_fx`): todas las imágenes del
mundo las dibuja un mismo shader, que añade efectos sin coste extra. Una
entidad que recibe un golpe **brilla** un instante (destello blanco; `flash`
de la Salud lo desactiva); el **cuerpo** de una unidad muerta se deshace en
granos bordeados de brasas. El componente **Efectos visuales** (`VisualFx`)
añade al sprite un **contorno** (grosor en píxeles de la imagen, color), una
**ondulación al viento** (la parte de arriba de la imagen se mueve, la base se
queda: árboles, hierbas, estandartes) y un **color de bando** (los píxeles de
un tono, el azul por defecto, toman el color elegido conservando sus sombras:
una sola hoja para todos los jugadores). Un script puede jugar con ellos:
`engine.render.drawable_of(entidad).set_effects(outline=1, outline_color="#ffd040")`.
El contorno se dibuja en los bordes transparentes de la imagen. En una
tarjeta gráfica demasiado antigua para el shader, las imágenes se dibujan sin
efectos.

**Relieve** (colinas en pendiente suave, ver `orvyx.core.relief`): un mapa
isométrico puede tener una altura por **esquina de celda**, un nivel de 0 (la
llanura) a 35. Cada nivel sube el suelo `relief_step` píxeles en pantalla
(por defecto un cuarto de celda). Se modela en TileMapEd con la herramienta
[Relieve](editeur.md#relief); se guarda en las propiedades del mapa `relief`
(una línea de cifras por fila de esquinas) y `relief_step`. Dos esquinas
vecinas nunca difieren en más de un nivel: las colinas suben en pendiente
suave. En el juego:

- una celda cuyas esquinas no tienen el mismo nivel es una **pendiente**: su
  rombo se deforma y toma la luz de la pendiente (viene de arriba a la
  izquierda de la pantalla: la ladera que la mira es más clara, la otra más
  oscura); es lo que hace ver el relieve;
- las tiles de las capas ordenadas (árboles, muros) suben la altura del
  centro de su celda; los personajes, sus sombras, la niebla y las luces
  suben con el suelo bajo ellos; un clic apunta al punto del suelo que se ve
  bajo el ratón;
- el juego, en cambio, sigue plano: la física, los caminos y las zonas no
  cambian;
- **combate**: un golpe dado desde al menos un nivel más alto que el objetivo
  hace 1,25 veces su daño, desde al menos un nivel más bajo, 0,75 veces;
- **construcción**: no se construye en una pendiente de más de medio nivel
  bajo el edificio (ni el jugador ni el ordenador); una meseta plana, aunque
  sea alta, sirve.

El relieve y las tarimas van juntos en un mismo mapa, pero una tarima
colocada en una pendiente no sigue la pendiente: mantén el suelo plano bajo
ellas. La demo «Les Marches» tiene colinas a ambos lados del río.

**Desplazamiento con el ratón** (en cualquier mapa): con **Desplazamiento con
el ratón** (componente Control del jugador, marcado en la plantilla
isométrica), un clic en el mapa envía allí al jugador, que rodea los muros
(la búsqueda de camino de la IA); una marca en el suelo muestra adónde va.
Una tecla de desplazamiento retoma el control; bloqueado por el camino (un
personaje, una puerta cerrada), se detiene.

**Tiles sólidas** (en cualquier mapa, isométrico o no): una tile que tiene la
propiedad `solide` (`true`, o un número entre 0 y 1: el lado de un cuadrado
centrado en la celda) es un muro allí donde esté pintada; las celdas llenas
vecinas de una fila forman un solo muro. Ver [el
editor](editeur.md#tuiles-solides).

**Tiles de agua**: una tile que tiene la propiedad `eau` (`true`) es agua,
por donde navegan los **barcos** (ver los barcos del juego de estrategia). Las
plantillas Estrategia la ponen en sus tiles de agua llena (que también son
sólidas: las demás unidades no van allí). En TileMapEd, la casilla **Agua**
bajo el tileset la pone en la tile elegida (una esquina azul la marca en el
tileset). Un puerto debe tener la parte delantera en una tile de agua y la
trasera en tierra firme: en una orilla en pendiente suave, marca también como
agua las tiles de orilla que están medio en el agua.

Un proyecto creado con la vista **Isométrico** (lanzador) parte de un mapa
así, sus tiles y un jugador listo para jugar; TileMapEd y ScenEd editan los
mapas isométricos en rombos (ver [el editor](editeur.md#cartes-isometriques)).

**Mapas escalonados** (*staggered* en Tiled): rombos colocados al tresbolillo,
una fila (o columna) de cada dos desplazada media celda; el mapa es un
rectángulo en pantalla. El juego lo juega como el mapa isométrico
equivalente: todo lo anterior vale también para él (orden, tiles sólidas,
tarimas, búsqueda de camino), no se sale de su rectángulo y la cámara se
queda en él. Las entidades de la escena están en el espacio de ese mapa
isométrico, como las muestra ScenEd; los objetos del mapa (puertas, zonas)
siguen en píxeles de la pantalla, como en Tiled.

Los mapas hexagonales de Tiled aún no son compatibles: la comprobación del
proyecto lo señala.

### La demo «Le Village» {#la-demo-le-village}

Orvyx incluye un pequeño juego isométrico, en la carpeta
`orvyx/examples/village` del paquete instalado, hecho con la plantilla
«Isométrico», sin scripts. La Anciana (Diálogo) ha perdido su medallón: la
llave de su casa está en un cofre en la colina (una tarima y su escalera),
donde merodea un lobo que persigue al héroe; la puerta cerrada se abre con la
llave; el interior de la casa es un mapa **escalonado** (staggered), con sus
muebles como objetos tile y el cofre del medallón; devolverlo termina la
misión. Las casas y el pozo son objetos tile ordenados por su huella, los
árboles son decorado ordenado y difuminado. El héroe se mueve con el teclado
o con el ratón (clic para ir). La demo la escribe la herramienta
`tools/examples/village.py` del repositorio.

### Transiciones de escena {#transitions-de-scene}

Cada cambio de escena pasa por negro: la pantalla se cubre en 0,3 s, se carga
la nueva escena y la cámara alcanza al jugador, y luego la pantalla se
descubre en 0,3 s. Lo mismo ocurre con una puerta, la acción `goto`, «Nueva
partida» (tras una primera partida), «Continuar», «Cargar la partida
guardada», «Volver a empezar» y la apertura del menú de derrota. Durante el
fundido, las teclas y el mando se ignoran: el jugador no se mueve, un menú no
recibe dos veces la misma tecla. Una vez descubierta la pantalla, las zonas
siguen ignoradas un breve instante: llegar sobre una puerta no te devuelve
enseguida atrás.

El fundido se ajusta en tres sitios, del más general al más preciso:

| Dónde | Ajustes |
|---|---|
| Manifiesto del proyecto | `"transition": {"duration": 0.3, "color": "#000000"}` en `engine`; `"transition": false`: nunca hay fundido |
| Puerta (TileMapEd) | propiedades `transition` (segundos, 0: sin fundido) y `couleur_transition` (`#rrggbb`) |
| Acción `goto` | ajustes `fade` (segundos) y `fade_color` |

La duración es la de cada mitad: 0,3 s para cubrirse, otro tanto para
descubrirse. **Juego → Comprobar el proyecto** señala una duración o un
color mal escritos. Un script puede hacer su propio fundido:
`self.engine.transition.fade(lambda: …, duration=0.5, color="#ffffff")` hace
la acción en negro; los eventos `transition.covered` y `transition.done` se
publican en el bus.

## Controles {#commandes}

El juego no lee teclas sino **acciones**. Por defecto:

| Acción | Teclado | Mando |
|---|---|---|
| `move_up`, `move_down`, `move_left`, `move_right` | flechas, ZQSD y WASD | stick izquierdo, cruceta |
| `confirm` | Intro, Espacio | A |
| `cancel` | Retroceso, X | B |
| `attack` | J, C | X |
| `jump` | Espacio | A |
| `inventory` | I, Tab | Y |
| `quests` | L | Back |
| `pause` | P, Esc | Start |

La sección `input` del manifiesto (o **Juego → Ajustes del juego**, ver [el
editor](editeur.md#parametres-du-jeu)) cambia esas teclas o añade acciones al
juego:

```json
"input": {
  "dash": {"keys": ["LSHIFT"], "buttons": ["b"], "label": "Foncer"}
}
```

- `keys`: nombres de teclas de pyglet (`A`…`Z`, `_0`…`_9`, `F1`…`F12`, `UP`,
  `SPACE`, `ENTER`, `LSHIFT`, `LCTRL`, `NUM_0`…);
- `buttons`: `a`, `b`, `x`, `y`, `start`, `back`, `guide`, `leftshoulder`,
  `rightshoulder`, `leftthumb`, `rightthumb`;
- `axes`: `leftstick_up` (y `_down`, `_left`, `_right`), igual para
  `rightstick` y `dpad`, así como `lefttrigger` y `righttrigger`;
- `label`: nombre que se muestra al jugador. Sin `label`, es el texto
  `input.<acción>` de los archivos de idioma, si no el nombre de la acción.

Una lista dada sustituye a la de por defecto; las demás se quedan. Un script
lee una acción con `self.pressed("dash")` (se acaba de pulsar) o
`self.held("dash")` (mantenida); un [grafo de nodos](#graphes-de-nuds), sin
script, con los eventos `pressed:dash`, `held:dash` y `released:dash`.

**El jugador cambia sus teclas** en **Opciones → Controles**: validar una
línea y luego pulsar la nueva tecla (Esc cancela). Una tecla ya usada por
otra acción se rechaza, con un mensaje. Solo `confirm` y `jump` pueden
compartir tecla: Espacio habla con quien está al alcance, si no salta. Una
pulsación que cierra un menú o abre un diálogo no sirve además al juego.
**Controles por defecto** devuelve los del juego. Sus elecciones se guardan
en sus ajustes (ver más abajo), con el idioma y los volúmenes.

Cuando hay un mando conectado, cada línea muestra también sus botones
(«Ataque: J, C · X»); validar la línea con el mando y luego pulsar el nuevo
botón (Start cancela). Elegir un botón para una dirección (`move_up`…)
conserva el stick y la cruceta.

### Mando {#manette}

- Un mando **conectado durante el juego** se reconoce enseguida; un mando
  **desconectado** durante la partida abre la pausa (eventos
  `input.pad_connected` e `input.pad_disconnected`).
- **Conducción**: los gatillos son progresivos, el derecho acelera y el
  izquierdo frena, además del stick y las teclas.
- **Vibraciones**: el mando vibra un poco cuando golpean al jugador; la
  acción `rumble` (`strength` de 0 a 1, `duration` en segundos) lo hace
  vibrar cuando se quiera (un cofre que se abre, una explosión). El jugador
  las desactiva en **Opciones → Vibraciones**, casilla que solo aparece con
  un mando conectado (prueba `controller`); su elección se guarda en sus
  ajustes.
- **Entidades clicables**: cuando la escena no tiene jugador que dirigir (un
  tower defense), las direcciones pasan de una entidad clicable a la más
  cercana en esa dirección, enmarcada en amarillo, y `confirm` hace clic en
  ella. Mover el ratón quita el marco. Las flechas del teclado hacen lo
  mismo.

La [comprobación del proyecto](editeur.md#verifier-le-projet) señala una
tecla, un botón o un eje desconocido (error), una tecla asociada a varias
acciones del juego y un script que lee una acción que el juego no define
(avisos).

## Menús {#menus}

Esc o P abre la pausa (Reanudar, Guardar, Opciones, Menú principal, Salir
del juego). `"title_screen": true` en la sección `engine` del manifiesto abre
el juego con un menú de título. Opciones ajusta la pantalla completa, el
idioma, los volúmenes y los [controles](#commandes). En pantalla completa, la
pantalla mantiene su resolución y la imagen del juego se amplía por el mayor
número entero con el que cabe (×2 para un juego en 960×540 en una pantalla de
1920×1080 o de 3440×1440): el juego muestra un poco más alrededor, sin que los
píxeles encojan.

**Derrota**: cuando el jugador cae a 0, el menú «Has caído» se abre un
segundo después (el tiempo de verlo caer; ya no se mueve), y el juego se
congela debajo. Propone:

- **Cargar la partida guardada** (si la hay; acción `load_game`);
- **Volver a empezar**: la escena vuelve a empezar tal como está guardada, el
  jugador en su sitio de salida con toda su vida; la memoria de la partida
  (variables) se conserva (acción `restart`);
- **Menú principal** (si el juego tiene un menú de título) y **Salir del
  juego**.

Si el juego tiene [puntuación](#score-et-meilleurs-scores), la muestra, y
«¡Nuevo récord!» si bate la tabla.

Retroceso y Esc no lo cierran. Un menú `menus/defeat.json` del proyecto lo
sustituye (ver [Menús propios](#menus-a-soi)): en ScreenEd, abrir «defeat»
parte del del motor.

El juego recuerda estos ajustes de un lanzamiento a otro. Se guardan en la
carpeta del jugador, no en el proyecto, así que cada jugador tiene los suyos:

| Sistema | Archivo |
|---|---|
| Linux | `~/.local/share/<nombre del juego>/settings.json` |
| macOS | `~/Library/Application Support/<nombre del juego>/settings.json` |
| Windows | `%LOCALAPPDATA%\<nombre del juego>\settings.json` |

Solo se escriben ahí los ajustes que el jugador ha cambiado. Los demás siguen
el manifiesto: el idioma por defecto y la pantalla completa. Si el archivo
está dañado, el juego arranca igualmente con los valores del manifiesto.

El juego lanzado con F5 desde el editor también usa este archivo. Para
recuperar los valores del manifiesto, bórralo.

### Guardar la partida {#sauvegarde}

«Guardar», en la pausa, guarda la partida. «Continuar» aparece entonces
arriba del menú de título y la reanuda. Una partida guardada contiene:

- la escena donde está el jugador;
- su posición y su salud;
- en esa escena, los PNJ y los enemigos: su posición, su vida, el estado de
  su Cerebro y el tiempo pasado en él (un guardia en «Halte» sigue en
  «Halte», sin repetir sus acciones de entrada);
- el inventario, el dinero y el diario de misiones;
- las entidades quitadas para siempre: un enemigo vencido, un objeto recogido
  no vuelven ni al volver a pasar por la escena, ni al cargar (solo con una
  «Nueva partida»);
- la memoria de los scripts (`self.state` y `self.game`) de todas las escenas
  visitadas: un cofre abierto sigue vacío, un guardia apartado sigue
  apartado;
- en un juego de estrategia: las unidades entrenadas y los edificios
  colocados durante la partida, las reservas de cada bando, las obras y su
  avance, las colas de entrenamiento y los puntos de reunión, lo que queda en
  cada yacimiento, el trabajo de los obreros y las órdenes de las unidades,
  cómo va la IA de cada bando, lo que la niebla ya ha revelado y la posición
  de la vista libre.

La partida guardada es `saves/partie.json`, en la misma carpeta del jugador
que los ajustes. «Nueva partida» empieza de cero pero no la borra: siempre se
puede volver a «Continuar». Si el archivo está dañado, o si su escena ha
desaparecido del proyecto, «Continuar» no hace nada, lo señala en la consola
y la línea desaparece del menú.

Para recoger un objeto, la acción `{"action": "remove"}` (o `"entity":
"Gemme"`) lo quita para siempre. Un script puede llamar a
`self.engine.remove_entity(entidad)`; con `forever=False`, la entidad vuelve
cuando se vuelve a pasar por la escena.

Lo que la partida guardada no conserva: la posición de las entidades de las
otras escenas (vuelven a su sitio de salida, salvo las movidas por la acción
`move` con `"keep": true`, como el guardia de la demo), los diálogos en
curso, los proyectiles y las partículas; en un juego de estrategia, la
selección, los grupos y el camino ya calculado de las unidades (lo vuelven a
calcular). Una partida guardada de una versión anterior de Orvyx se puede
leer: lo que no contiene vuelve a su estado inicial.

Un manager (o un script que añade uno) conserva su propio estado definiendo
`export_state()`, que devuelve un diccionario JSON (o `None`: nada que
conservar), e `import_state(estado)`, llamada al cargar una vez que la escena
y sus entidades están en su sitio.

### Menús propios {#menus-a-soi}

Los menús de título, pausa y opciones se describen en JSON, como los que se
añaden. Un archivo `menus/<nombre>.json` del proyecto añade un menú, o
sustituye al del motor que tiene el mismo nombre (`title`, `pause`,
`options`, `defeat`). El menú de título de la demo (`menus/title.json`):

```json
{
  "opaque": true,
  "back": false,
  "background": {"color": "#10142e", "image": "assets/ui/fond_titre.png"},
  "size": 26,
  "flow": {"anchor": "top", "y": "52%", "spacing": 54},
  "elements": [
    {"type": "image", "image": "assets/ui/logo.png", "anchor": "top", "y": "8%", "width": 600},
    {"type": "button", "text": "menu.continue", "action": {"action": "continue"},
     "if": {"check": "saved"}, "hide_if_failed": true},
    {"type": "button", "text": "menu.new_game", "action": {"action": "new_game"}},
    {"type": "button", "text": "menu.options", "action": {"action": "open_menu", "menu": "options"}},
    {"type": "button", "text": "menu.quit", "action": {"action": "quit"}}
  ]
}
```

| Elemento (`type`) | Efecto |
|---|---|
| `text` | un texto |
| `image` | una imagen del proyecto (`width`, `height`: su tamaño; con uno solo conserva sus proporciones) |
| `button` | un botón: sus `action` son [acciones sin script](#actions-sans-script) |
| `slider` | un deslizador: `value` vale `music_volume` o `sound_volume` |
| `checkbox` | una casilla: `value` vale `fullscreen` |
| `choice` | un valor que se hace desfilar: `value` vale `language` |
| `bar` | la barra de vida de la entidad llamada `entity` (`player`: el jugador), `width` × `height` píxeles (160 × 10), `color` y `back`; oculta cuando la entidad no está o está muerta (la vida de un jefe, en el HUD) |

**Colocación**: `anchor` engancha el elemento a un borde o una esquina de la
ventana (`top_left`, `top`, `top_right`, `left`, `center`, `right`,
`bottom_left`, `bottom`, `bottom_right`); `x` e `y` lo desplazan, en píxeles
o en porcentaje de la ventana (`"8%"`), y hacia abajo. Los elementos sin
`anchor` se suceden en la **columna** del menú (`flow`: anclaje, posición,
separación `spacing`); `margin` añade espacio tras un elemento.

**Estilo**: `size` (tamaño del texto), `color`, `selected_color` (elemento
elegido), `font` (nombre de fuente o archivo `.ttf` del proyecto), en un
elemento o para todo el menú. El menú tiene un fondo (`background`: color,
imagen estirada sobre la ventana); `opaque` oculta el juego, si no sigue
visible, oscurecido. `back: false` impide que Retroceso cierre el menú (menú
de título).

**Textos**: un texto es una clave de `texts` del archivo de idioma (o el
propio texto), traducido al idioma del juego; `{title}` es el título del
juego, `{value}` el valor de un deslizador, una casilla o una elección
(`"options.music"`: «Música: {value} %»), y `{nombre}` la variable de partida
`nombre` («Monedas: {pieces}»; 0 mientras no existe); `{items[cle]}` es el
número de objetos `cle` del inventario («× {items[cle]}»).

**HUD**: un menú `menus/hud.json` se dibuja encima del juego mientras se
juega, sin ponerlo en pausa ni coger las teclas: textos e imágenes colocados
por anclaje, por ejemplo un icono de moneda y «× {pieces}» arriba a la
derecha. Sus textos siguen las variables de la partida. `"health_bar": false`
oculta ahí la barra de vida del motor.

```json
{
  "health_bar": true,
  "elements": [
    {"type": "image", "image": "assets/ui/piece.png", "anchor": "top_right",
     "x": -90, "y": 24, "width": 16, "height": 16},
    {"type": "text", "text": "× {pieces}", "anchor": "top_right", "x": -50, "y": 24}
  ]
}
```

**Condiciones y navegación**: `if` solo muestra un elemento si su condición
es verdadera (`{"check": "saved"}`: hay una partida guardada;
`{"check": "title_screen"}`: el juego tiene un menú de título;
`{"check": "languages"}`: tiene varios idiomas). `hide_if_failed` oculta un
botón cuya acción ha fallado («Continuar» con una partida guardada dañada);
`after` cambia su texto según el resultado
(`{"ok": "menu.saved", "failed": "menu.save_failed"}`). Arriba y abajo
(teclado, cruceta o stick) recorren los botones, deslizadores, casillas y
elecciones en el orden de la lista (o de `order`), izquierda y derecha
ajustan un valor, Intro o A valida. El ratón elige lo que sobrevuela y lo
valida con un clic; en un deslizador, el clic ajusta el valor.

Un archivo de menú ilegible (JSON no válido) se ignora: el juego conserva el
menú del motor. Un error en un menú (tipo de elemento o acción desconocidos…)
se señala en la consola, sin detener el juego.

## Diálogos e idiomas {#dialogues-et-langues}

Un personaje habla si tiene un componente «Diálogo» (clave, nombre mostrado)
o la etiqueta `dialogue:<clave>`. Intro, Espacio o el botón A cerca de él abre
un bocadillo; la misma tecla hace pasar las réplicas.

Las réplicas están en `lang/<idioma>.json`, un idioma por archivo:

```json
{
  "language": "Français",
  "texts": {"Ancien": "Ancien"},
  "dialogues": {"ancien": ["Ah, te voilà !", "Le coffre est dans la clairière."]}
}
```

`texts` traduce los textos sueltos (título del juego, nombres): la clave es el
texto en el idioma por defecto. Los idiomas propuestos son los de la sección
`i18n` del manifiesto. Los menús del motor ya están traducidos al francés,
inglés, alemán, español e italiano. Estos archivos se rellenan en **LangEd**
(ver [el editor](editeur.md#langed)), sin escribir JSON a mano.

### Opciones, condiciones y acciones {#choix-conditions-et-actions}

Un diálogo puede proponer opciones al jugador, mostrar una réplica solo bajo
condición y hacer [acciones](#actions-sans-script). Sus etapas son entonces
textos (una réplica) u objetos:

```json
"marchand": [
  "Bonjour, voyageur !",
  {"text": "Une potion ? Dix pièces.", "choices": [
    {"text": "Acheter", "if": {"if": "pieces", "ge": 10},
     "actions": [{"action": "add", "var": "pieces", "value": -10}],
     "then": ["Merci !"]},
    {"text": "Partir", "end": true}
  ]},
  {"text": "À bientôt.", "actions": [{"action": "set", "var": "vu_marchand"}]}
]
```

| Etapa | Efecto |
|---|---|
| `"texto"` | una réplica |
| `{"text": …}` | una réplica; `speaker` cambia el nombre mostrado, `if` solo la muestra si la condición es verdadera, `actions` se hacen cuando el jugador pasa a lo siguiente |
| `{"choices": [...]}` | opciones, bajo la pregunta `text` (o bajo la réplica anterior); una opción tiene un `text`, y puede tener `if` (propuesta solo si…), `actions` y `then` (las réplicas que siguen a esa opción); el diálogo continúa después tras las opciones |
| `{"if": …, "then": [...], "else": [...]}` | una bifurcación |
| `{"actions": [...]}` | acciones, sin réplica |

Toda etapa y toda opción puede terminar el diálogo (`"end": true`) o
continuar con otro (`"goto": "clave"`). Las opciones se recorren con arriba y
abajo (flechas, cruceta o stick del mando) y se validan con Intro o A. En las
condiciones y las acciones, `"self"` es el personaje que habla:
`{"if": "ecarte", "entity": "self"}` lee su memoria. Un diálogo que no tiene
nada que mostrar (todas sus condiciones son falsas) no se abre.

**Idiomas**: la estructura (opciones, condiciones, acciones) es la del
archivo del idioma por defecto. Los demás idiomas retoman la misma estructura
con sus textos; un texto que falta se muestra en el idioma por defecto.

Estos diálogos se construyen en LangEd, sin escribir JSON (ver [diálogos con
opciones](editeur.md#dialogues-a-choix)).

El formato antiguo, una simple lista de réplicas, sigue siendo válido. Un
error en un diálogo (acción desconocida, opción sin texto…) se señala en el
registro, sin detener el juego.

## Sonidos {#sons}

- Un componente «Fuente de audio» en reproducción automática y en bucle da la
  música de la escena; si la escena siguiente tiene la misma, continúa.
- Sin bucle, el sonido se reproduce una vez al llegar a la escena.
- Los sonidos de la interfaz y del juego se ajustan en el manifiesto:
  `"sounds": {"menu": "...", "confirm": "...", "dialog": "..."}` (sección
  `engine`). Las demás claves: `jump` (el jugador salta), `pickup` (objeto
  recogido), `checkpoint` (punto de control alcanzado), `hit` (una entidad
  recibe un golpe).
- Algunos componentes tienen su sonido: el Tirador («Sonido», al disparar),
  el Ataque (cuando acierta), el Yacimiento (en cada gesto de recogida), el
  Obrero («Sonido de la construcción»), el Sanador, el Bando («Alerta»). En
  estrategia, estos sonidos solo se reproducen si el jugador ve su origen (en
  la vista, fuera de la niebla), y un mismo sonido no vuelve a sonar antes de
  0,12 s: `self.engine.sound.play_at(ruta, x, y)` hace lo mismo en un
  script.
- `orvyx.core.sfx` fabrica efectos de sonido por código (WAV):
  `sfx.write_all(carpeta)` escribe hacha, pico, recolección, salpicadura,
  martillo, espadas, arco, catapulta, cuerno y curación; las piezas
  (`noise`, `tone`, `decay`, `lowpass`, `mix`…) hacen otros.

`"font"` (sección `engine`) elige la fuente de los textos: un nombre de
fuente, o un archivo `.ttf` del proyecto (recomendado: viaja con el juego).

## Partículas {#particules}

El componente «Partículas» emite un efecto: fuego, humo, nieve, lluvia,
agua, chispas o polvo. «Toda la pantalla» cubre la zona visible (nieve,
lluvia); si no, el emisor sigue a la entidad, en la zona Ancho × Alto.

Elegir el efecto en el inspector muestra sus ajustes, que luego se modifican
sin código:

| Ajuste | Efecto |
|---|---|
| Partículas por segundo | caudal (emisión continua) |
| Velocidad | velocidad media de salida (píxeles por segundo) |
| Dirección (°) | dirección media: 0 a la derecha, 90 hacia arriba, -90 hacia abajo |
| Dispersión (°) | ángulo en el que salen las partículas (0: todas en la dirección, 360: por todas partes) |
| Duración (s) | duración de vida media |
| Tamaño al principio, al final | lado de una partícula, en píxeles |
| Color al principio, al final | colores (el efecto conserva sus fundidos de aparición y desaparición) |
| Gravedad | aceleración hacia abajo (negativa: hacia arriba) |
| Emisión | continua, o en ráfagas: «Por ráfaga» partículas cada «Ráfaga cada (s)» segundos (0: una sola ráfaga) |

Un ajuste que no se toca conserva el valor del efecto; cambiar de efecto
devuelve todos los ajustes a los del nuevo efecto. Los ajustes del emisor
«Tiempo» de una escena se aplican a su nieve o a su lluvia.

Algunos componentes de estrategia también emiten partículas: la **Estela**
de un Tirador (`fire`: una flecha en llamas, `smoke`: el humo de una bala),
el **Efecto de la construcción** del Obrero (una ráfaga en cada martillazo,
al pie de la obra) y **Arde** del Edificio: por debajo de la mitad de su vida
arde, destruido su ruina humea 20 s. En un script,
`particles.emit(…, front=(x, y))` dibuja las partículas a la profundidad del
punto `(x, y)` (delante del edificio del que suben).

En un mapa, un objeto (punto o zona) con la propiedad `particules` también
emite un efecto (`debit`: partículas por segundo); `hauteur` (píxeles) sube
el punto de emisión en pantalla, a lo alto de una chimenea por ejemplo. En
isométrico, las partículas se mueven en pantalla: el humo sube recto, la
nieve cae recta, sea cual sea la orientación del mapa.

### Vista previa {#apercu}

El botón **Vista previa…** del componente abre una ventana que anima el
efecto, con deslizadores para el ancho, el alto, el caudal, la velocidad, la
duración, los tamaños y la gravedad:

- cada cambio se aplica enseguida a la escena (el inspector lo sigue), y se
  deshace con Ctrl+Z — un arrastre de deslizador se deshace de una vez;
- **Pausa** congela la animación, **Repetir** vuelve a empezar de cero,
  **Ráfaga** emite una ráfaga enseguida;
- un efecto «toda la pantalla» se muestra en un marco del tamaño de la vista
  del juego (ventana del proyecto, zoom de la cámara principal).

La vista previa simula las partículas exactamente como el motor: lo que se
ajusta ahí es lo que se verá en el juego.

## Tiempo atmosférico {#meteo}

La nieve y la lluvia «toda la pantalla» de una escena son su **tiempo
atmosférico**. Una escena que no tiene no lo muestra: en la demo, la nieve se
detiene al entrar en la casa y vuelve al salir.

Durante la partida, el tiempo cambia hasta el siguiente cambio de escena:

- con una **zona** del mapa, cuando el jugador entra en ella:

    | Propiedad | Valor |
    |---|---|
    | `meteo` | `neige` (nieve), `pluie` (lluvia) o `aucune` (ninguno) |
    | `intensite` | 1: normal (por defecto), 0,5: ligero, 2: tormenta (3 como mucho) |
    | `fondu` | duración de la transición en segundos (1 por defecto, 0: inmediata) |

- con un **script**:

    ```python
    self.weather("pluie", intensity=2, fade=3)   # llega una tormenta en 3 s
    self.weather(None)                           # el cielo se despeja
    ```

La intensidad multiplica el caudal del efecto. Pasar de la nieve a la lluvia
hace desaparecer una mientras llega la otra. Para que un tiempo dure de una
escena a otra, un script puede anotarlo en `self.game` y volver a ponerlo en
su `start()`.

## Iluminación y efectos de pantalla {#eclairage-et-effets-decran}

Una escena puede tener su **ambiente**: una entidad con un componente
**Ambiente** ajusta la luz y el aspecto de toda la imagen.

| Ajuste | Efecto |
|---|---|
| Luz ambiental | donde no ilumina ninguna lámpara: blanco para pleno día, azul oscuro para la noche, anaranjado para el atardecer |
| Halo de las lámparas | brillo que las lámparas añaden a los colores que iluminan (0: ninguno) |
| Viñeteado | bordes de la pantalla oscurecidos suavemente, de 0 a 1 |
| Saturación | 0: blanco y negro, 1: normal, más: colores más vivos |
| Contraste, Brillo | 1: normal |
| Tinte | color multiplicado por toda la imagen (blanco: ninguno) |

Las **lámparas** iluminan la escena oscurecida:

- una entidad con un componente **Luz** (color, alcance en píxeles,
  intensidad, parpadeo para una llama, desplazamiento): la lámpara la sigue,
  una antorcha que lleva el héroe por ejemplo;
- un objeto del mapa (punto o zona) con la propiedad `lumiere`:

    | Propiedad | Valor |
    |---|---|
    | `lumiere` | un color (`#ffb860`) u `oui` para una luz cálida |
    | `rayon` | alcance, en píxeles del mapa (por defecto: el tamaño del objeto, 64 como mínimo) |
    | `intensite` | 1 por defecto, hasta 3 |
    | `scintillement` | 0 (fija) a 1 (llama muy viva) |

La interfaz (barras de vida, menús, diálogos) no se oscurece. Una escena sin
ambiente ni lámparas se dibuja tal cual, sin coste extra.

Un **script** cambia el ambiente, de golpe o poco a poco:

```python
self.ambience({"ambient": "#202848", "vignette": 0.5}, fade=5)   # cae la noche en 5 s
self.ambience(None)                                              # vuelta al de la escena
```

## Acciones sin script {#actions-sans-script}

Las zonas del mapa y los [diálogos](#choix-conditions-et-actions) (y pronto
los menús y la IA) actúan sobre el juego sin script, con **acciones**
escritas en JSON. Una puerta, por ejemplo, en la propiedad `action` de una
zona:

```json
{"action": "goto", "scene": "scenes/maison.scene", "spawn": "Entrée"}
```

Varias acciones se escriben en una lista; se hacen en orden.

| Acción | Ajustes | Efecto |
|---|---|---|
| `set` | `var`, `value` (verdadero por defecto), `entity` | cambia una variable |
| `add` | `var`, `value` (1 por defecto), `entity` | suma un número a una variable |
| `toggle` | `var`, `entity` | pasa una variable de verdadero a falso, o al revés |
| `goto` | `scene`, `spawn`, `fade`, `fade_color` | va a una escena, al objeto del mapa `spawn`, con un fundido (ver [Transiciones de escena](#transitions-de-scene)) |
| `sound` | `path`, `volume` | reproduce un sonido del proyecto |
| `camera_shake` | `intensity`, `duration` | hace temblar la vista (ver [Cámara](#camera)) |
| `remove` | `entity` (la de la acción por defecto) | la quita del juego para siempre: un objeto recogido (ver [Guardar la partida](#sauvegarde)) |
| `dialog` | `key`, `entity`, `speaker` | abre un diálogo del archivo de idioma |
| `open_menu` | `menu` (`title`, `pause`, `options`, o un menú del proyecto) | abre un [menú](#menus-a-soi) |
| `close_menu` | `all` | cierra el menú de arriba (`all`: todos) |
| `move` | `entity`, `x`/`y`, `to` o `dx`/`dy`, `keep` | mueve una entidad; con `"keep": true`, se queda ahí cuando se vuelve a la escena o se carga la partida |
| `weather` | `effect`, `intensity`, `fade` | cambia el tiempo |
| `save` | `slot` | guarda la partida |
| `quit` | | sale del juego |
| `call` | `entity`, `method`, `args` | llama a un método de los scripts de la entidad |
| `emit` | `event`, `args` | publica un evento del motor |
| `damage` | `amount` (1 por defecto), `entity` (el jugador por defecto) | quita vida (ver [Vida y daño](#vie-et-degats)) |
| `heal` | `amount` (toda la vida por defecto), `entity` (el jugador por defecto) | devuelve vida |
| `new_game` | | empieza una partida nueva |
| `load_game` | `slot` | carga la partida guardada (menú de derrota) |
| `give`, `take`, `use_item` | `item`, `count` | objetos del jugador (ver [Inventario](#inventaire)) |
| `buy`, `sell`, `shop` | `item`, `price`, `count`; `items`, `sell`, `title` | compra, venta, tienda (ver [Dinero y tienda](#monnaie-et-boutique)) |
| `quest_start`, `quest_step`, `quest_done` | `quest`, `step` | misiones del jugador (ver [Diario de misiones](#journal-de-quetes)) |
| `restart` | | vuelve a empezar la escena, con el jugador curado |
| `continue` | | carga la partida guardada |
| `wait` | `seconds` | espera antes de las acciones siguientes (el tiempo se detiene cuando el juego está en pausa) |
| `graph` | `path`, `event` (`start` por defecto) | ejecuta un [grafo de nodos](#graphes-de-nuds) |
| `boost` | `factor` (2 por defecto), `duration` (0,3 s por defecto), `entity` (el jugador por defecto) | el jugador acelera: su velocidad se multiplica un breve instante |
| `fire` | `entity` (`self` por defecto) | la entidad dispara enseguida con su componente Tirador |
| `shooter` | `entity` (el jugador por defecto), cualquier ajuste del Tirador (`count`, `spread`, `cooldown`…) | cambia el disparo de la entidad: una mejora recogida |
| `scroll` | `x`, `y` (píxeles por segundo) | cambia el desplazamiento automático de la vista (0: se detiene, para un jefe) |
| `spawn` | `prefab`; `at` (objeto del mapa o entidad, `self` por defecto), `x`, `y` (desplazamiento), `name` | hace aparecer una copia de una [plantilla de entidad](#modeles-dentites-et-generateurs) |
| `spawner` | `entity` (`self` por defecto), `run` (`true`, `false` o `"restart"`) | arranca, detiene o hace volver a empezar un Generador |
| `wave` | — | lanza enseguida la próxima oleada de generadores |
| `build` | `prefab`, `entity` (el emplazamiento, `self` por defecto), `free` | construye una torre en un emplazamiento, pagándola (salvo `free`) |
| `upgrade_tower` | `entity` (`self` por defecto) | mejora una torre construida, pagando la mejora |
| `sell_tower` | `entity` (`self` por defecto) | vende una torre construida: se recupera una parte de su precio |
| `race` | `run` (`true` por defecto, o `false`) | da la salida de la [carrera](#tours-de-piste) (cronos a cero) o la detiene |
| `effect` | `kind`, `duration` (3 por defecto), `strength`, `entity` (el jugador por defecto) | da un [efecto](#effets): `slow`, `haste`, `poison`, `regen` o `stun` |
| `cure` | `kind` (todos sin él), `entity` (el jugador por defecto) | quita un efecto |
| `score` | `points` | añade puntos a la [puntuación](#score-et-meilleurs-scores) (negativo: los quita) |
| `record_score` | `board` (`main` por defecto) | mete la puntuación en la tabla de mejores puntuaciones |
| `rumble` | `strength` (0 a 1, 1 por defecto), `duration` (segundos, 0,5 por defecto) | hace vibrar el [mando](#manette), salvo si el jugador ha desactivado las vibraciones |
| `difficulty` | `level` (`easy`, `normal`, `hard`) | nivel del ordenador para esta partida y las siguientes (en lugar del de los Bandos); en un menú de título, antes de `new_game`: `[{"action": "difficulty", "level": "hard"}, {"action": "new_game"}]`; la variable `difficulty` lo da |
| `send_units` | `to` (objeto del mapa), `camp` (2 por defecto) | envía las unidades de combate de un bando hacia ese punto, atacando por el camino (ver [Estrategia en tiempo real](#strategie-en-temps-reel)) |

Las variables son las de los scripts: la memoria de la partida
(`self.game`), o la de una entidad (`self.state`) cuando `entity` la nombra.
En `entity`, `"self"` es la entidad de la que viene la acción, `"player"` el
jugador. Se guardan con la partida.

**Condiciones**: `"if"` en una acción solo la hace si la condición es
verdadera (si no, las de `"else"`):

```json
[{"action": "goto", "scene": "scenes/maison.scene", "if": "cle_trouvee",
  "else": {"action": "dialog", "key": "porte_fermee"}},
 {"if": {"if": "pieces", "ge": 10}, "then": [{"action": "add", "var": "pieces", "value": -10}]}]
```

Una condición es un nombre de variable (`"cle_trouvee"`, o `"!cle_trouvee"`
para lo contrario), una comparación `{"if": "pieces", "ge": 10}` (`eq`,
`ne`, `lt`, `le`, `gt`, `ge`, `in`), `{"not": …}`, `{"all": [...]}`,
`{"any": [...]}`, o una prueba del motor:
`{"check": "scene", "scene": "scenes/maison.scene"}`,
`{"check": "in_zone", "zone": "Pré"}`, `{"check": "saved"}`,
`{"check": "has_item", "item": "cle"}`,
`{"check": "quest_active", "quest": "pont"}` (`quest_done`: terminada),
`{"check": "player_near", "distance": 40}` (el jugador está a menos de 40
píxeles de la entidad; `player_far`: a más),
`{"check": "health_below", "percent": 30}`, `{"check": "waves_done"}` (la
última oleada ha terminado), `{"check": "race_finished"}` (el jugador ha
cruzado la meta), `{"check": "camp_defeated", "camp": 2}` (ese bando ya no
tiene unidades ni edificios), `{"check": "controller"}` (hay un mando
conectado), `{"check": "has_effect", "kind": "poison"}` (el jugador tiene
ese [efecto](#effets)), `{"check": "has_scores"}` (la tabla de mejores
puntuaciones no está vacía) y `{"check": "new_record"}` (la última
puntuación la bate). Las transiciones de la IA tienen además `sees_player`,
`timer` (`seconds`) y `event` (`event`), ver [Estados y
transiciones](#etats-et-transitions).

Una acción desconocida o que falla se escribe en la consola (con la zona de
la que viene); las siguientes se hacen igualmente. Un script también puede
usarlas: `self.run([...])`, `self.check(condición)`.

### Grafos de nodos {#graphes-de-nuds}

Las mismas acciones y condiciones, en nodos enlazados con el ratón en
[LogicEd](editeur.md#logiced): archivos `logic/*.graph` (JSON). Un grafo
empieza con uno o varios **eventos** con nombre; la acción `graph` ejecuta
uno:

```json
{"action": "graph", "path": "logic/porte.graph", "event": "start"}
```

| Nodo | Puertos | Traducción |
|---|---|---|
| Evento | una salida | punto de partida, con nombre (`start`…) |
| Acción | entrada, salida | la acción en sí (toda la tabla de arriba) |
| Condición | entrada, «si», salidas «verdadero» y «falso» | `{"if": …, "then": […], "else": […]}` |
| Secuencia | entrada, salidas 1, 2… | las salidas una tras otra |
| Espera | entrada, salida | `{"action": "wait", "seconds": …}` |
| Prueba, No, Todas, Al menos una | valores | una condición, `not`, `all`, `any`, enlazada al «si» de una Condición |

Un nodo al que se llega por dos caminos se traduce dos veces; un bucle es un
error. Una espera en una secuencia también retrasa las salidas siguientes.
La traducción se hace al cargar: el juego ejecuta listas de acciones
normales, y un grafo modificado se vuelve a leer en la siguiente llamada.

**Conectar un grafo al juego**, sin acción `graph`:

- en una **entidad**, con el componente «Logic» (ajuste `graph`): la entidad
  es el `self` de sus acciones. Sus eventos:

    | Evento | Cuándo |
    |---|---|
    | `start` | la escena se acaba de cargar |
    | `pressed:dash` | la acción de entrada `dash` se acaba de pulsar (ver [Controles](#commandes)) |
    | `held:dash` | se mantiene pulsada (en cada fotograma) |
    | `released:dash` | se acaba de soltar |
    | `enter:Pont`, `exit:Pont` | el jugador entra en la zona del mapa «Pont», sale de ella |

    Durante un diálogo o un menú, las acciones de entrada no disparan nada.

- en una **zona** de TileMapEd, con la propiedad `graphe`: sus eventos
  `enter` y `exit` se ejecutan cuando el jugador entra y sale de ella, como
  `action` y `action_sortie` (que siguen siendo válidas, solas o con un
  grafo).

En la demo, el héroe acelera con Mayús (o el botón B) gracias al grafo
`logic/heros.graph`: `pressed:dash` → Condición («no está ya acelerando») →
`set fonce` → `boost` → sonido → Espera 0,6 s → `set fonce false`. La puerta
de la casa es el grafo `logic/porte_maison.graph`: `enter` → `goto`.

Mientras el juego lanzado con F5 está en marcha, los nodos que se acaban de
ejecutar **se iluminan** en LogicEd. La [comprobación del
proyecto](editeur.md#verifier-le-projet) señala una acción de entrada
desconocida (`pressed:foncer` sin acción `foncer`), una zona con nombre que
no está en los mapas de la escena, y un grafo de zona ausente o sin evento
`enter` ni `exit`.

## Scripts {#scripts}

El componente «Script» indica un archivo `.py` del proyecto. Define una
clase derivada de `Behaviour`; el motor llama a sus métodos:

```python
from orvyx.runtime.script import Behaviour


class Coffre(Behaviour):
    def on_interact(self, player):          # tecla Acción delante de la entidad
        if self.state.get("ouvert"):
            self.say("Le coffre est vide.")
        else:
            self.state["ouvert"] = True     # se conserva si se vuelve
            self.burst("étincelles")
            self.say("Tu trouves une épée !")
        return True                         # el script se ha ocupado
```

| Método | Llamado cuando |
|---|---|
| `start()` | empieza la escena |
| `update(dt)` | en cada fotograma (no durante la pausa) |
| `on_interact(player)` | el jugador pulsa Acción delante de la entidad |
| `on_zone_enter(zone)`, `on_zone_exit(zone)` | la entidad entra en una zona, sale de ella |
| `on_collision(other)` | la entidad toca un muro u otra entidad |
| `on_dialog_end(key)` | se cierra un diálogo de la entidad |
| `stop()` | termina la escena |
| `on_reload()` | el archivo del script se acaba de modificar y volver a leer (ver más abajo) |

Atajos: `self.say(...)`, `self.talk(clave)`, `self.burst(efecto)`,
`self.emit(efecto)`, `self.weather(tiempo)`, `self.play_sound(archivo)`,
`self.move_to(x, y)`, `self.find(nombre)`, `self.player`,
`self.text(clave)`, `self.run(acciones)`, `self.check(condición)`,
`self.pressed(acción)`, `self.held(acción)`. `self.state` es la memoria de
la entidad, `self.game` la de la partida (misiones); «Nueva partida» las
vacía. La partida guardada las conserva, siempre que se guarden en ellas
valores simples: números, textos, `True`/`False`, `None`, listas y
diccionarios. El resto (una entidad, un objeto Python) no se guarda, con un
aviso en la consola. Un script puede importar a sus vecinos de la misma
carpeta.

Un error en un script se escribe en la consola (archivo y línea) y solo
detiene ese script; el juego continúa. El detalle de las clases está en la
[API del motor](../api/runtime.md).

### Modificar un script mientras el juego está en marcha {#modifier-un-script-pendant-que-le-jeu-tourne}

Cuando se guarda un archivo `.py` de una carpeta de scripts, el juego
lanzado con F5 lo vuelve a leer en menos de un segundo, sin reiniciarse:

- los comportamientos de ese script se sustituyen por la nueva versión;
- conservan sus atributos (`self.compteur`…) y su `self.state`;
- `start()` no se vuelve a llamar, `on_reload()` sí;
- un módulo vecino modificado (`outils.py`) hace volver a leer los scripts
  de la carpeta;
- un script detenido por un error se reanuda en cuanto se corrige.

Si la nueva versión contiene un error, la antigua sigue funcionando y el
error se muestra en la consola. Los archivos `lang/*.json` se vuelven a leer
del mismo modo: una réplica corregida aparece en el siguiente diálogo.

Un juego exportado no vigila sus archivos.

## Capturas de pantalla {#captures-decran}

`orvyx.runtime.capture` juega el juego unos segundos, sin abrir ninguna
ventana, y guarda la imagen en PNG (imágenes de documentación, pruebas):

```python
from orvyx.runtime import capture
from pyglet.window import key

capture.capture("mon_jeu", "village.png", seconds=2, actions={
    0.1: lambda engine: engine.input.on_key_press(key.ENTER, 0),   # «Nueva partida»
})
```

Sin pantalla (servidor, integración continua), el dibujo se hace fuera de
pantalla mediante EGL; solo hay que importar `orvyx.runtime` antes de
`pyglet.window`. Los mapas isométricos se capturan de la misma forma.
