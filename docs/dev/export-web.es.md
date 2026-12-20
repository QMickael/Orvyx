# Estudio: exportar un juego para el navegador

*Estudio del ticket 11.7 (diciembre de 2026). Describe el estado de las
herramientas en esa fecha: hay que revisarlo antes de empezar el trabajo.*

## En resumen {#en-bref}

**Sí, la exportación web merece la pena, con pyglet 3 y Pyodide.** Es la
única vía que conserva un solo motor: el juego que se ejecuta en el navegador
es el mismo código que el de `orvyx run` y `orvyx build`. Las demás vías
obligan a reescribir el renderizado (pygbag) o todo el motor (otro motor de
renderizado). La recomendación es empezar por **un ticket de prueba de
concepto** (un proyecto nuevo, luego la demo, en Chromium) antes de construir
el comando `orvyx export --platform web`.

## Lo que necesita el motor {#ce-que-le-moteur-demande}

El runtime de Orvyx (`orvyx/runtime`, `orvyx/core`) es Python puro. Sus
dependencias:

| Dependencia | Función | En el navegador |
|---|---|---|
| pyglet 3 | ventana, renderizado, sonido, entradas | backend Pyodide integrado (WebGL 2, Web Audio, mandos del navegador) |
| pymunk 7 | física | ruedas wasm para Pyodide publicadas (7.2.0) |
| Pillow | imágenes | paquete oficial de Pyodide |
| platformdirs | carpeta de datos del jugador | innecesario: almacenamiento del navegador en su lugar |

El runtime no lanza hilos ni subprocesos. Solo llama directamente a OpenGL en
`capture.py` (herramienta de prueba, sin sentido en un navegador). Dibuja
únicamente con la API de pyglet (sprites, formas, textos), lo que evita tener
que reescribir shaders para WebGL.

## Las vías estudiadas {#les-voies-etudiees}

### 1. pyglet 3 en Pyodide (recomendada) {#1-pyglet-3-dans-pyodide-recommandee}

pyglet 3 contiene un backend para navegador: ventana
`pyglet.window.emscripten`, renderizado `pyglet.graphics.api.webgl`, bucle
asíncrono `pyglet.app.async_app` (marcado por `requestAnimationFrame`), sonido
`pyglet.media.drivers.pyodide_js`, mandos `pyglet.input.emscripten` y
almacenamiento persistente (`pyglet.storage`, sincronizado con el
navegador). La versión fijada por Orvyx (3.0.dev13) ya lo tiene.

**Viabilidad**: buena sobre el papel. Ninguna pieza del motor es
incompatible.

**Límites conocidos**:

- pyglet 3 sigue en versión preliminar, y su documentación dice que el
  soporte del navegador aún está en desarrollo. Solo se prueba
  automáticamente en Chromium.
- Pyodide debe ejecutarse en el hilo principal de la página (no en un Web
  Worker): un cálculo largo congela la página.
- El bucle de juego pasa a ser asíncrono: `launch_project` necesita una
  variante `async` (sin `pyglet.app.run()` bloqueante).
- Primera carga pesada: el intérprete de Pyodide, pymunk, Pillow y pyglet
  suman entre 15 y 25 MB que descargar antes de que empiece el juego (luego
  el navegador los guarda en caché).
- CPython compilado en wasm es unas 2 o 3 veces más lento que en nativo. Las
  escenas de la demo son pequeñas, pero habrá que medir la IA y la física de
  escenas grandes.
- El sonido solo arranca tras un primer gesto del jugador (regla de los
  navegadores), igual que la pantalla completa: el menú de título se encarga
  de ello de forma natural.
- Las partidas guardadas y los ajustes del jugador deben pasar por
  `pyglet.storage` en lugar de `platformdirs`
  (`runtime/paths.game_user_dir`).
- Los scripts del proyecto se cargan desde los archivos del juego:
  funcionan si los datos se copian en el sistema de archivos de Pyodide. Un
  script que importa un módulo ausente en Pyodide falla.
- La recarga en caliente de los scripts y el archivo de estado del editor no
  tienen sentido en un navegador: siguen desactivados, como en un
  ejecutable.

### 2. pygbag {#2-pygbag}

pygbag empaqueta juegos **pygame-ce** para el navegador (SDL2 compilado en
wasm). No admite pyglet: habría que reescribir el renderizado, el sonido y
las entradas de Orvyx para pygame, y después mantener dos motores.
**Descartado.**

### 3. Otro motor de renderizado {#3-un-autre-moteur-de-rendu}

Traducir los proyectos Orvyx a un motor web (Phaser, Godot exportado a
HTML5…) haría perder los scripts Python, y cada función del motor tendría que
escribirse dos veces. **Descartado.**

## Esfuerzo estimado (vía 1) {#effort-estime-voie-1}

1. **Prueba de concepto**: una página HTML que carga Pyodide, instala
   pyglet, pymunk y Orvyx, copia un proyecto nuevo en el sistema de archivos
   y lanza un bucle asíncrono. Medir el tamaño, el tiempo de carga y los
   fotogramas por segundo de la demo. *Un ticket.*
2. **Motor**: `launch_project` asíncrono, datos del jugador en
   `pyglet.storage`, rutas de los datos del juego. *Un ticket.*
3. **Comando**: `orvyx export PROYECTO --platform web` escribe una carpeta
   autónoma (`index.html`, archivo de datos, ruedas) que se puede abrir con
   un simple servidor HTTP o publicar (itch.io, GitHub Pages). Menú **Juego →
   Exportar para la web** en el editor. *Un ticket.*
4. **Prueba automática**: la misma prueba de arranque que para `orvyx build`
   (`ORVYX_SELF_TEST`, ver más abajo), ejecutada en Chromium sin pantalla.
   *Un ticket.*

Es decir, unos cuatro tickets, el primero de los cuales decide lo que sigue:
si el rendimiento o el tamaño son malos con la demo, nos quedamos ahí.

## Recomendación {#recommandation}

- Hacer la exportación web con **pyglet 3 + Pyodide**, empezando por la
  prueba de concepto.
- Situarla **después del isométrico** (11.12, 11.13), para que las demos del
  Sprint 12 sirvan de juegos de medida.
- Revisar la versión fijada de pyglet al mismo tiempo: el soporte web mejora
  con cada versión preliminar.

## Prueba de la compilación nativa {#test-du-build-natif}

El ticket 11.7 añade también la prueba de principio a fin de `orvyx build`
(`tests/test_export.py`, marcador `build`). Construye una copia de la demo,
comprueba el paquete producido (ejecutable, `.desktop`, todos los datos del
juego) y luego lanza el ejecutable con `ORVYX_SELF_TEST=1`: el juego arranca
sin ventana visible, dibuja un fotograma y se cierra escribiendo
`[Orvyx] Test de démarrage réussi`. Se omite si faltan PyInstaller o la demo.
Esta prueba encontró dos errores, ya corregidos: las carpetas `items/` y
`quests/` no se incluían, y un Orvyx instalado en modo editable
(`pip install -e`) daba un ejecutable que fallaba al arrancar (faltaba
`platformdirs`).
