<div align="center">

```
 ██████╗ ██████╗ ██╗   ██╗██╗   ██╗██╗  ██╗
██╔═══██╗██╔══██╗██║   ██║╚██╗ ██╔╝╚██╗██╔╝
██║   ██║██████╔╝██║   ██║ ╚████╔╝  ╚███╔╝ 
██║   ██║██╔══██╗╚██╗ ██╔╝ ██╔██╗  ██╔██╗  
╚██████╔╝██║  ██║ ╚████╔╝ ██╔╝ ██╗██╔╝ ██╗
 ╚═════╝ ╚═╝  ╚═╝  ╚═══╝  ╚═╝  ╚═╝╚═╝  ╚═╝
```

**Motor y editor de juegos 2D en Python**

[Français](https://github.com/QMickael/orvyx/blob/main/README.md) · [English](https://github.com/QMickael/orvyx/blob/main/README.en.md) · [Deutsch](https://github.com/QMickael/orvyx/blob/main/README.de.md) · **Español** · [Italiano](https://github.com/QMickael/orvyx/blob/main/README.it.md)

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![PySide6](https://img.shields.io/badge/Editor-PySide6-41CD52?style=flat-square&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![pyglet](https://img.shields.io/badge/Motor-pyglet_+_pymunk-7B2FBE?style=flat-square)](https://pyglet.org)
[![Documentation](https://img.shields.io/badge/Docs-readthedocs-8CA1AF?style=flat-square&logo=readthedocs&logoColor=white)](https://my-game-engine-with-python.readthedocs.io/fr/latest/)
[![Licence](https://img.shields.io/badge/Licencia-MIT-22c55e?style=flat-square)](https://github.com/QMickael/orvyx/blob/main/LICENSE.md)
[![PyPI](https://img.shields.io/pypi/v/orvyx?style=flat-square&label=PyPI&color=f59e0b)](https://pypi.org/project/orvyx/)

</div>

---

## ¿Qué es Orvyx?

Un motor de juegos 2D escrito en Python, acompañado de un editor completo: se
crea un proyecto, se dibujan sus sprites, se componen sus escenas y sus mapas
de tiles, se ajustan los diálogos, los menús y la IA, y luego se lanza el
juego — sin salir del editor, y a menudo sin escribir una línea de código.

![El editor, con el ejemplo isométrico «Le Village» abierto en ScenEd](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/editeur.png)

El motor (pyglet y pymunk) se encarga de la física, las animaciones, los
mapas de Tiled (ortogonales, isométricos y escalonados), las colisiones, la
cámara, los diálogos con opciones, las misiones, el inventario, la tienda,
los menús, el guardado, las partículas, el tiempo atmosférico, la búsqueda de
camino, la IA por estados, los mandos y los controles configurables. El juego
se compila en un ejecutable autónomo con `orvyx build`.

> **Versión alfa (0.2).** Todo lo anterior funciona y está probado, pero los
> formatos y la API aún pueden cambiar antes de la 1.0.

## Ocho juegos de ejemplo

Incluidos en el paquete y hechos sin scripts de juego: se abren desde el
lanzador del editor (**Ejemplos**) o con `orvyx example`.

| | |
|---|---|
| ![Hop Hop](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/platformer.png) **Hop Hop** — plataformas: tres niveles, plataformas móviles, pinchos, enemigos que aplastar | ![Baston !](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/brawler.png) **Baston !** — beat'em up: combos, guardia, oleadas de enemigos, jefe |
| ![Le Donjon](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/dungeon.png) **Le Donjon** — vista desde arriba: llaves, puertas, palancas, bloque empujable, jefe | ![Le Village](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/village.png) **Le Village** — isométrico: misión, colina y escalera, interior en mapa escalonado |
| ![Escadrille](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/shmup.png) **Escadrille** — shoot'em up: desplazamiento automático, disparos en abanico, jefe en espiral | ![Les Remparts](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/tower_defense.png) **Les Remparts** — tower defense: torres que construir y mejorar, oleadas de goblins y orcos |
| ![Grand Prix](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/racing.png) **Grand Prix** — carreras vistas desde arriba: rivales, vueltas y cronos, hierba, barro y hielo | ![Deux Rives](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/strategy.png) **Deux Rives** — estrategia en tiempo real: recolección, construcción, ejércitos contra el ordenador, niebla de guerra |

## El editor

Siete editores reunidos en una misma ventana:

| Editor | Para… |
|---|---|
| **ScenEd** | componer las escenas: entidades, componentes (sprite, física, cámara, diálogo, IA…), jerarquía |
| **TileMapEd** | dibujar mapas de tiles (compatibles con [Tiled](https://www.mapeditor.org/)), tiles automáticas, objetos, isométrico |
| **SpritEd** | dibujar sprites en pixel art, con capas, hojas y animaciones |
| **CodEd** | escribir el código Python del juego: autocompletado y errores (pyright), formato (ruff), terminal |
| **LangEd** | traducir los textos del juego y escribir sus diálogos |
| **ScreenEd** | componer los menús y la interfaz del juego (título, pausa, opciones, HUD) |
| **LogicEd** | enlazar entradas, zonas, diálogos e IA con grafos de nodos |

Los editores siguen el proyecto abierto y comparten el mismo tema (14 a
elegir, claros y oscuros) y el mismo idioma (francés, inglés, alemán, español
o italiano, elegido según el sistema en el primer arranque). Al arrancar se
muestra un lanzador de proyectos; la sesión (proyecto, archivos abiertos,
disposición de los paneles) se restaura al volver a abrir.

## Instalación

```bash
pip install orvyx
orvyx open          # lanza el editor (o: orvyx-editor)
orvyx doctor        # comprueba la instalación
```

Python 3.10 o más reciente, en Windows, macOS o Linux. pyright incluye su
propio Node.js: no hay nada más que instalar. Opciones:
`pip install "orvyx[terminal]"` (terminal de CodEd, Linux y macOS),
`pip install "orvyx[build]"` (PyInstaller, para `orvyx build`).

## Línea de comandos

| Comando | Efecto |
|---|---|
| `orvyx open` | lanza el editor |
| `orvyx init NOMBRE [--template PLANTILLA]` | crea un proyecto (`empty`, `platformer`, `top-down`, `shmup`, `tower-defense`, `racing`, `strategy`, `rpg`) |
| `orvyx example [NOMBRE [CARPETA]]` | lista los ejemplos, o copia uno |
| `orvyx run PROYECTO [--scene ESCENA]` | lanza el juego |
| `orvyx check PROYECTO` | comprueba las referencias del proyecto |
| `orvyx build PROYECTO` | compila un ejecutable en `PROYECTO/dist/` |
| `orvyx clean PROYECTO` | borra `build/` y `dist/` |
| `orvyx doctor` | comprueba la instalación |
| `orvyx --version` | muestra la versión |

Los mensajes del comando están en francés por ahora.

## Documentación

Todo está en **[my-game-engine-with-python.readthedocs.io](https://my-game-engine-with-python.readthedocs.io/fr/latest/es/)**, en
español, inglés, francés, alemán e italiano: instalación, tutoriales (primer
proyecto, sprite, mapa de tiles, código), guía del editor, atajos, formato de
un proyecto, guía para desarrolladores y referencia de la API.

## Organización del código

```text
orvyx/
├── core/        modelo compartido, sin Qt: proyecto, escena, sprite, mapa, deshacer
├── runtime/     motor del juego (pyglet + pymunk), en managers
├── cli/         el comando `orvyx`
├── examples/    los ocho juegos de ejemplo
└── editor/
    ├── app.py       OrvyxApp: la aplicación y sus servicios
    ├── backend/     ajustes, sesión, proyecto, archivos, lanzamiento del juego
    ├── commands/    comandos (guardar, deshacer, ejecutar el juego…)
    ├── i18n/        traducciones (Qt)
    └── ui/          Sistema de diseño (common/), ventana, lanzador, diálogos, los 7 editores (tabs/)
```

`core/` no depende de Qt: la línea de comandos, el motor y el editor leen y
escriben los mismos formatos con el mismo código. Detalles en [la
arquitectura](https://my-game-engine-with-python.readthedocs.io/fr/latest/es/dev/architecture/).

## Contribuir

```bash
git clone https://github.com/QMickael/orvyx
cd orvyx
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest                    # pruebas (sin pantalla)

pip install -r docs/requirements.txt
mkdocs serve                        # documentación en local
```

Las pruebas también vigilan las reglas del proyecto: ningún color fijo en el
código (todo pasa por el tema), textos traducidos, docstrings (estilo Google)
en todo elemento público. Ver [Pruebas y
contribuciones](https://my-game-engine-with-python.readthedocs.io/fr/latest/es/dev/tests/). El código, sus
comentarios y sus docstrings están escritos en francés.

## Novedades

Ver el [CHANGELOG](https://github.com/QMickael/orvyx/blob/main/CHANGELOG.md).

## Hoja de ruta

Lo que está hecho y lo que viene: [ROADMAP.md](https://github.com/QMickael/orvyx/blob/main/orvyx/editor/assets/ROADMAP.md)
(también en el editor: Ayuda → Acerca de → Hoja de ruta).

## Licencia

MIT — ver [LICENSE.md](https://github.com/QMickael/orvyx/blob/main/LICENSE.md).
