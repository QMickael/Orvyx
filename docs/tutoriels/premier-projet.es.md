# Primer proyecto

Este tutorial crea un proyecto, lo recorre y ejecuta el juego.

## 1. Crear el proyecto {#1-creer-le-projet}

Inicia el editor (`orvyx open`). Se abre el **lanzador de proyectos**: lista
los proyectos recientes y permite crear uno.

1. Haz clic en **Nuevo**.
2. Escribe un **Nombre del proyecto** (por ejemplo `aventura`) y elige su
   **Ubicación**: el proyecto se creará en una carpeta con su nombre.
3. Elige una **Plantilla**:
    - **Vacío**: una escena vacía;
    - **Plataformas**: un primer nivel jugable, con gravedad: un mapa
      (`maps/main.tmj`: suelo, ladrillos, una tabla atravesable, pinchos,
      una bandera de control, una puerta), un héroe animado que corre y
      salta, su cámara, monedas, una babosa que aplastar, un cielo y colinas
      en paralaje;
    - **Vista desde arriba**: un jugador y una cámara, sin gravedad;
    - **Shoot'em up**: un nivel que se desplaza solo (`maps/main.tmj`: roca,
      caminos de los cazas), una nave que se queda en la pantalla y dispara
      con la tecla de ataque, drones, cazas en zigzag, torretas, una mejora
      del disparo, un corazón, un jefe al final, estrellas en paralaje y la
      puntuación en el HUD;
    - **Tower defense**: un camino (`maps/main.tmj`), seis emplazamientos de
      torre, goblins y orcos que llegan en tres oleadas, dos torres que
      construir y mejorar (plantillas de entidad, en `prefabs/`), una
      bandera para llamar a la siguiente oleada, y las vidas, el dinero y la
      oleada en el HUD;
    - **Carreras**: un circuito (`maps/main.tmj`: carretera, hierba, arena,
      barro, hielo, neumáticos), el coche del jugador y tres rivales, puertas
      que cruzar en orden, tres vueltas, una cuenta atrás, y el cronómetro,
      la mejor vuelta y la posición en el HUD;
    - **Estrategia**: dos bandos, cada uno con un centro urbano, aldeanos y
      un miliciano, árboles, bayas, oro y piedra; recolectas, construyes y
      entrenas un ejército contra un rival controlado por el ordenador, con
      niebla de guerra y minimapa;
    - **RPG**: como Vista desde arriba, con un personaje no jugador.
4. Elige la **Vista** (Vacío, Vista desde arriba, RPG y Estrategia; un juego
   de plataformas siempre se ve de lado):
    - **Ortogonal**: casillas cuadradas, vistas de lado o desde arriba;
    - **Isométrico**: casillas en rombo, vistas en diagonal. El proyecto
      recibe un mapa inicial (`maps/main.tmj`, 16 × 16 celdas de 64 × 32),
      sus casillas de suelo y de decorado, dos terrenos listos para pintar
      («Camino» y «Agua», ver [Casillas
      automáticas](../guide/editeur.md#tuiles-automatiques)) y, según la
      plantilla, el jugador, su cámara y un personaje, listos para jugar.
      Ver [Mapas isométricos](../guide/moteur.md#cartes-isometriques).
      La plantilla **Estrategia** isométrica juega la misma partida en un
      mapa de rombos de 40 × 26 celdas: edificios, unidades, árboles y minas
      se dibujan en isométrico, todo cuenta el doble (tamaños, velocidades,
      alcances) y el renderizado es suavizado.
5. Si hace falta, ajusta la **Resolución** de la ventana del juego, los
   fotogramas por segundo, la gravedad y los idiomas del juego.
6. Haz clic en **Crear y abrir**.

!!! tip
    El lanzador se vuelve a abrir en cualquier momento con **Juego →
    Lanzador de proyectos…** (++ctrl+alt+o++). También se puede desactivar
    al iniciar: el editor abre entonces directamente el último proyecto.

## 2. Un recorrido por el proyecto {#2-le-tour-du-projet}

El proyecto es una carpeta normal:

```text
aventura/
├── aventura.orvyx      ← el manifiesto del proyecto (JSON)
├── main.py             ← punto de entrada del juego
├── scenes/
│   └── main.scene      ← la escena principal
├── assets/
│   ├── sprites/
│   ├── tilemaps/
│   └── sounds/
└── scripts/
```

En el editor, la barra de la izquierda da acceso a los siete editores.
**ScenEd** se abre con la escena principal; su panel **Proyecto** muestra
estas carpetas, igual que el explorador de **CodEd**. Los detalles están en
[Formato de un proyecto](../guide/format-projet.md).

## 3. Ejecutar el juego {#3-lancer-le-jeu}

Haz clic en el botón ▶ de la barra de la izquierda, o en **Juego → Ejecutar
el juego** (++f5++). El juego se abre en su propia ventana; el mismo botón
(ahora ■) lo detiene. Los mensajes y errores del juego aparecen en la consola
de ScenEd.

## 4. Guardar {#4-enregistrer}

- ++ctrl+s++ guarda el documento del editor que se muestra (la escena, el
  mapa…);
- el botón del disquete de la barra de la izquierda, o **Juego → Guardar
  todo** (++ctrl+alt+s++), guarda todos los editores y el proyecto.

Al cerrar, el editor propone guardar lo que no está guardado y recuerda la
disposición de sus paneles y los archivos abiertos para la próxima vez.

Siguiente: [un sprite en una escena](sprite-dans-une-scene.md).
