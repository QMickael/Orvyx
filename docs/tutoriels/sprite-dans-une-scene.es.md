# Un sprite en una escena

Dibujamos una moneda en **SpritEd** y luego la colocamos en la escena con
**ScenEd**.

## 1. Dibujar el sprite {#1-dessiner-le-sprite}

1. Abre **SpritEd** (barra de la izquierda).
2. **Archivo → Nuevo sprite…** (++ctrl+n++): elige un tamaño (los botones de
   8×8 a 128×128 lo rellenan con un clic), el número de fotogramas de la
   animación y un fondo transparente.
3. Dibuja con el **Lápiz** (++p++): clic izquierdo para el color principal,
   clic derecho para el color secundario; ++x++ los intercambia. El
   **Relleno** (++f++), la **Línea** (++l++), el **Rectángulo** (++r++) y el
   **Círculo** (++c++) están en la barra de herramientas.
4. La rueda del ratón hace zoom; **Ajustar a la vista** (++ctrl+0++) vuelve a
   encuadrar el sprite.

Los colores que reutilizas a menudo se guardan en el panel **Colores
favoritos** (clic en una casilla vacía para rellenarla).

## 2. Guardarlo en el proyecto {#2-lenregistrer-dans-le-projet}

**Archivo → Guardar** (++ctrl+s++) y elige `assets/sprites/moneda.png` en la
carpeta del proyecto. Después, ++ctrl+s++ reescribe ese archivo sin
preguntar; **Archivo → Guardar como…** (++ctrl+shift+s++) crea otro.

!!! warning "Lo que se guarda"
    Al guardar se obtiene un **PNG con todas las capas fusionadas**: las
    capas no se conservan. Un sprite de un solo fotograma da un PNG de ese
    fotograma; un sprite animado, una **hoja de sprites** (todos los
    fotogramas uno al lado de otro, en la misma cuadrícula que la hoja
    importada si viene de una).

### Retocar una hoja existente {#retoucher-une-planche-existante}

**Archivo → Abrir** abre una imagen como un sprite de un solo fotograma. Para
una hoja (por ejemplo 3 fotogramas × 4 direcciones de 16 px), **Archivo →
Importar una hoja de sprites…** pide el tamaño de un fotograma — deducido del
tamaño de la hoja — y la corta en fotogramas de la animación, de izquierda a
derecha y luego de arriba abajo. ++ctrl+s++ reescribe después la hoja con la
misma disposición, y SpritEd la vuelve a cortar la próxima vez que se abre el
editor.

## 3. Colocarlo en la escena {#3-le-placer-dans-la-scene}

Abre **ScenEd**. En el panel **Proyecto** (bajo la jerarquía), despliega
`assets/sprites`:

- **arrastra** `moneda.png` a la vista: se crea una entidad «moneda» donde la
  sueltas, con un componente **Sprite** que muestra la imagen;
- o haz **doble clic** en el archivo: la entidad se crea en el centro de la
  escena.

Para cambiar la imagen de una entidad existente, arrastra un archivo al campo
**Recurso** de su componente Sprite, en el **Inspector**, o usa su botón «…».
La ruta se guarda relativa al proyecto (`assets/sprites/moneda.png`), que así
se puede mover.

## 4. Ajustar {#4-ajuster}

En el Inspector:

- **Transform**: posición, rotación, escala (una moneda de 16 px a escala 3
  mide 48 px en la escena);
- **Sprite**: opacidad y tinte;
- **Añadir un componente**: colisionador, cuerpo rígido, script…

En la vista, la herramienta **Seleccionar** (++q++) mueve la entidad; sus
tiradores la redimensionan (si tiene un colisionador) o la giran. Activa el
**imán** para ajustar las posiciones a la cuadrícula. ++ctrl+z++ deshace.

Guarda la escena con ++ctrl+s++.
