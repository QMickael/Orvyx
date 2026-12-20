# Ejemplos

Orvyx incluye ocho pequeños juegos completos, hechos sin scripts de juego:
todo pasa por los componentes, los mapas, los diálogos, las misiones y los
menús del proyecto. Están para jugarlos y, sobre todo, para ver cómo se
construye un juego de cada género.

## Abrirlos {#les-ouvrir}

- **En el editor**: el lanzador de proyectos → **Ejemplos**; elige un juego,
  luego **Copiar y abrir…** y una carpeta. El ejemplo se copia allí
  (`village`, luego `village 2`… si ya está) y se abre; **F5** lo ejecuta.
- **En la línea de comandos**: `orvyx example` lista los ejemplos;
  `orvyx example village ~/juegos` copia «Le Village» en `~/juegos/village`,
  y después `orvyx run ~/juegos/village` lo ejecuta.

Los ejemplos instalados con el paquete (`orvyx/examples/`) nunca se
modifican: siempre se trabaja sobre una copia. No hace falta red.

## Los juegos {#les-jeux}

| Carpeta | Juego | Género | Lo que muestra |
|---|---|---|---|
| `platformer` | Hop Hop | plataformas | tres niveles, plataformas móviles, pinchos, babosas que aplastar, monedas, banderas de control — [detalles](guide/moteur.md#la-demo-hop-hop) |
| `brawler` | Baston ! | beat'em up | desplazamiento lateral, combos, guardia, oleadas de enemigos en arenas, un jefe con estados — [detalles](guide/moteur.md#la-demo-baston) |
| `shmup` | Escadrille | shoot'em up | desplazamiento automático, disparos en abanico y apuntados, enemigos que esperan a la pantalla, una mejora del disparo, un jefe en espiral — [detalles](guide/moteur.md#la-demo-escadrille) |
| `tower_defense` | Les Remparts | tower defense | dos mapas, torres que construir, mejorar y vender, oleadas de goblins y orcos, una bandera para llamar a la siguiente oleada — [detalles](guide/moteur.md#la-demo-les-remparts) |
| `racing` | Grand Prix | carreras vistas desde arriba | dos circuitos, rivales, vueltas, tiempos y mejor vuelta, hierba, barro y hielo, una cuenta atrás — [detalles](guide/moteur.md#la-demo-grand-prix) |
| `strategy` | Deux Rives | estrategia en tiempo real | dos mapas, recolección, construcción, entrenamiento, rivales controlados por el ordenador, niebla de guerra, minimapa — [detalles](guide/moteur.md#la-demo-deux-rives) |
| `dungeon` | Le Donjon | vista desde arriba | llaves y puertas, palancas y placas de presión, cofres, un bloque que empujar, un jefe — [detalles](guide/moteur.md#la-demo-le-donjon) |
| `village` | Le Village | isométrico | una misión, una colina con escalera, objetos de casilla ordenados y atenuados, un interior en un mapa escalonado, control con el ratón — [detalles](guide/moteur.md#la-demo-le-village) |

Cada ejemplo se comprueba con las pruebas del repositorio
(`tests/test_exemples.py`): `orvyx check` sin problemas, unos segundos de
juego sin ventana y una captura comparada con una imagen de referencia;
además, un jugador automático termina cada juego de principio a fin
(`tests/test_demo_*.py`). Los ejemplos los escriben las herramientas
`tools/examples/*.py` del repositorio.
