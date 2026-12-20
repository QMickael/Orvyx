# Programar con CodEd

**CodEd** es el editor de código del editor Orvyx, pensado para Python.

## El explorador {#lexplorateur}

A la izquierda, el **Explorador** muestra la carpeta del proyecto abierto. Un
clic abre un archivo; el clic derecho crea un archivo o una carpeta, renombra,
elimina o copia la ruta. Los archivos abiertos se resaltan.

Sin proyecto, **Archivo → Abrir carpeta…** (++ctrl+k++ y luego ++ctrl+o++)
permite trabajar en cualquier carpeta; **Cerrar carpeta** vuelve al proyecto.

## Escribir código {#ecrire-du-code}

CodEd se apoya en [pyright](https://github.com/microsoft/pyright), que
analiza la carpeta de trabajo (su estado aparece en la barra de estado:
«LSP ✓ pyright»):

- **autocompletado** mientras escribes;
- **errores** subrayados, con el mensaje al pasar el ratón;
- **ayuda al pasar el ratón** sobre un nombre;
- **ir a la definición**: ++f12++.

El editor cierra automáticamente paréntesis y comillas, comenta o descomenta
la selección (++ctrl+slash++) e indenta con ++tab++ / ++shift+tab++.

## Buscar, formatear {#rechercher-formater}

- ++ctrl+f++: buscar y reemplazar (mayúsculas, expresiones regulares);
- ++ctrl+shift+f++: formatear el archivo con
  [ruff](https://docs.astral.sh/ruff/) (también se hace al guardar).

## La estructura del archivo {#la-structure-du-fichier}

El panel **Estructura del archivo** (++ctrl+shift+o++) lista las clases,
funciones, métodos y constantes del archivo mostrado; un clic lleva el cursor
allí.
