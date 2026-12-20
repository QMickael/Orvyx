# Orvyx

**Orvyx** es un motor de juegos 2D escrito en Python, acompañado de un editor
completo: creas un proyecto, dibujas sus sprites, compones sus escenas y sus
mapas de casillas, configuras los diálogos, los menús y la IA, y después
ejecutas el juego — sin salir del editor y, a menudo, sin escribir una sola
línea de código.

!!! warning "Versión alfa"
    Orvyx está en desarrollo: los formatos y los ajustes aún pueden cambiar de
    una versión a otra.

## El editor {#lediteur}

Siete editores, reunidos en una misma ventana:

| Editor | Para… |
|---|---|
| **ScenEd** | componer las escenas: entidades, componentes (sprite, colisionador, cámara, IA…), jerarquía |
| **TileMapEd** | dibujar mapas de casillas, ortogonales o isométricos (formato compatible con [Tiled](https://www.mapeditor.org/)) |
| **SpritEd** | dibujar sprites en pixel art, con capas y animación |
| **CodEd** | escribir el código Python del juego (autocompletado, errores, formato) |
| **LangEd** | traducir los textos y los diálogos del juego |
| **ScreenEd** | componer los menús del juego (título, pausa, opciones…) |
| **LogicEd** | describir la lógica del juego con grafos de nodos, sin código |

Todos siguen el proyecto abierto y comparten el mismo tema (14 a elegir,
claros y oscuros) y el mismo idioma (inglés, francés, alemán, español o
italiano).

## El motor {#le-moteur}

El motor ejecuta el juego: dibuja las escenas y los mapas, y se ocupa de la
física, las colisiones, las animaciones, la iluminación y los efectos
visuales, los sonidos, la IA de los personajes, los diálogos, los menús, las
partidas guardadas y los mandos. Los mismos componentes sirven para juegos de
plataformas, de acción vista desde arriba, shoot'em ups, tower defense,
carreras o estrategia en tiempo real; los [ejemplos](exemples.md) muestran
uno de cada.

## Por dónde empezar {#par-ou-commencer}

- [Instalar Orvyx](installation.md)
- [Crear un primer proyecto](tutoriels/premier-projet.md)
- [Los atajos de teclado](guide/raccourcis.md)
- Contribuir: [la arquitectura del código](dev/architecture.md)

## Bajo el capó {#sous-le-capot}

- Editor: [PySide6](https://doc.qt.io/qtforpython-6/) (Qt 6)
- Motor: [pyglet](https://pyglet.org/) (ventana, renderizado) y [pymunk](https://www.pymunk.org/) (física)
- Análisis del código en CodEd: [pyright](https://github.com/microsoft/pyright); formato: [ruff](https://docs.astral.sh/ruff/)
