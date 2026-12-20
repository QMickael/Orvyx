# Instalación

## Requisitos {#prerequis}

- **Python 3.10** o más reciente
- Windows, macOS o Linux

## Con pip {#avec-pip}

```bash
pip install orvyx
```

Este comando instala el editor, el motor y el comando `orvyx`. El análisis de
código de CodEd (pyright) incluye su propio Node.js: no hay que instalar nada
más.

Iniciar el editor:

```bash
orvyx open          # o: orvyx-editor
```

Para empezar, el lanzador del editor propone los [ejemplos](exemples.md) que
vienen con Orvyx.

!!! tip "En un entorno virtual"
    Para separar Orvyx de tus otros proyectos:

    ```bash
    python -m venv .venv
    source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install orvyx
    ```

    Con [pipx](https://pipx.pypa.io/), `pipx install orvyx` deja el comando
    `orvyx` disponible en todas partes.

## Opciones {#options}

| Comando | Añade |
|---|---|
| `pip install "orvyx[terminal]"` | pyte, para el terminal integrado de CodEd (Linux y macOS) |
| `pip install "orvyx[build]"` | PyInstaller, para compilar un ejecutable del juego (`orvyx build`, menú **Juego → Compilar el juego**) |
| `pip install "orvyx[docs]"` | mkdocs y sus extensiones, para leer la documentación en local (`mkdocs serve`) |

Varias a la vez: `pip install "orvyx[terminal,build]"`.

Programas opcionales, que se instalan con el gestor de paquetes del sistema:

- **gifsicle**: optimiza los GIF exportados por SpritEd (sin él, siguen siendo válidos, solo que más pesados).

## Comprobar la instalación {#verifier-linstallation}

```bash
orvyx doctor
```

`doctor` comprueba la versión de Python, las dependencias y Qt, e indica las
herramientas opcionales que faltan.

## Desde el código fuente {#depuis-les-sources}

```bash
git clone https://github.com/QMickael/orvyx
cd orvyx
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
orvyx open
```

Consulta [Pruebas y contribuciones](dev/tests.md) para ejecutar las pruebas.
