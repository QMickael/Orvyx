# Pruebas y contribuciones

## Preparar el entorno {#installer-lenvironnement}

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pip install -r docs/requirements.txt     # para la documentación
```

## Ejecutar las pruebas {#lancer-les-tests}

```bash
.venv/bin/python -m pytest
```

Las pruebas se ejecutan sin pantalla (`QT_QPA_PLATFORM=offscreen`) y nunca
escriben en la configuración del usuario: `tests/conftest.py` redirige los
ajustes, la sesión y los colores favoritos a una carpeta temporal, simula el
arranque de pyright (una prueba aparte lanza el servidor real) y destruye los
widgets después de cada prueba.

La prueba de principio a fin de `orvyx build` (`tests/test_export.py`,
marcador `build`) construye un ejecutable real de la demo con PyInstaller
(unos 30 segundos); se omite si faltan PyInstaller o `~/Bureau/demo_rpg`.
Para saltarla: `.venv/bin/python -m pytest -m "not build"`.

Algunas pruebas vigilan las reglas del proyecto:

| Prueba | Comprueba |
|---|---|
| `test_aucune_couleur_en_dur` (por editor) | colores tomados de los roles del tema |
| `test_i18n.py` | todos los textos extraídos y traducidos |
| `test_docstrings.py` | cada elemento público tiene un docstring |
| `test_raccourcis_*` | ningún atajo ambiguo |
| `test_le_paquet_contient_les_ressources` | el paquete pip contiene lo que lee el editor |

## Estilo {#style}

- Código verificado con [ruff](https://docs.astral.sh/ruff/): `.venv/bin/python -m ruff check orvyx tests`.
- Docstrings en **estilo Google** (`Args:`, `Returns:`, `Raises:`), textos en francés.
- Comentarios y mensajes de commit en francés.

## Documentación {#documentation}

```bash
mkdocs serve           # http://127.0.0.1:8000, recargado con cada cambio
mkdocs build --strict  # construcción completa, falla con la menor advertencia
```

La referencia de la API se genera a partir de los docstrings (mkdocstrings):
basta con documentarlos para actualizarla.
