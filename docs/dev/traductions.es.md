# Traducciones

El editor usa el sistema de traducción de Qt. Los textos se escriben **en
inglés** en el código, con un contexto por editor (`SceneEd`, `TileMapEd`,
`SpritEd`, `CodEd`, `MainWindow`, `Components`…):

```python
from orvyx.editor.i18n import translate, QT_TRANSLATE_NOOP

QLabel(translate("TileMapEd", "Add layer"))                  # traducido enseguida
TOOLS = {"pencil": QT_TRANSLATE_NOOP("TileMapEd", "Pencil")}  # marcado, traducido después
translate("CodEd", "File {name} is not saved").format(name=n) # variables: .format() después
```

!!! warning "Trampas de `lupdate`"
    Solo reconoce `translate` y `QT_TRANSLATE_NOOP` con estos nombres exactos
    (sin alias), con un contexto y un texto **literales**. Si no, el texto se
    ignora sin avisar.

## Idiomas {#langues}

Inglés (idioma de los textos del código, sin archivo), francés (`orvyx_fr`),
alemán (`orvyx_de`), español (`orvyx_es`) e italiano (`orvyx_it`). Tono:
«Sie» en alemán, «tú» en español, «tu» en italiano. En el primer inicio, el
editor toma el idioma del sistema (`system_language()` en
`orvyx/editor/backend/settings.py`), o el inglés si no.

Los textos que el motor muestra en los juegos (menús, opciones, nombres de
las teclas) están en `orvyx/runtime/texts.py` (`BUILTIN_TEXTS`), una entrada
por idioma.

## Actualizar las traducciones {#mettre-a-jour-les-traductions}

```bash
# 1. Extraer los textos del código (conserva las traducciones existentes)
.venv/bin/pyside6-lupdate $(git ls-files 'orvyx/*.py') \
    -source-language en -target-language fr -no-obsolete \
    -ts orvyx/editor/i18n/orvyx_fr.ts
# 2. Traducir (aplicación gráfica)
.venv/bin/pyside6-linguist orvyx/editor/i18n/orvyx_fr.ts
# 3. Compilar el archivo que carga el editor
.venv/bin/pyside6-lrelease orvyx/editor/i18n/orvyx_fr.ts -qm orvyx/editor/i18n/orvyx_fr.qm
```

Repetir los tres pasos para cada idioma (`de`, `es`, `it`).

`tests/test_i18n.py` falla si un texto del código no está traducido o si el
`.qm` no se ha vuelto a compilar.

## Añadir un idioma {#ajouter-une-langue}

Por ejemplo el portugués:

1. Paso 1 con `-target-language pt -ts orvyx/editor/i18n/orvyx_pt.ts`.
2. Traducir, compilar en `orvyx_pt.qm`.
3. Añadir `"pt": "Português"` a `LANGUAGES` (`orvyx/editor/i18n/language.py`).
4. Añadir la entrada `"pt"` de `BUILTIN_TEXTS` (`orvyx/runtime/texts.py`).
5. Para la documentación: el idioma en `mkdocs.yml` (extensión `i18n`) y las
   páginas `*.pt.md` junto a las páginas francesas.

## La documentación {#la-documentation}

El sitio está escrito en francés (`page.md`) y traducido página por página
(`page.en.md`, `page.de.md`, `page.es.md`, `page.it.md`), gracias a
[mkdocs-static-i18n](https://ultrabug.github.io/mkdocs-static-i18n/). Una
página sin traducir se muestra en francés. Los títulos del menú se traducen
en `mkdocs.yml` (`nav_translations`). Las capturas de pantalla son comunes a
todos los idiomas, y la referencia de la API recoge los docstrings del
código, en francés.
