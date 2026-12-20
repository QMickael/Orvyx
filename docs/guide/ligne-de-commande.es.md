# Línea de comandos

El comando `orvyx` se instala con el paquete.

| Comando | Efecto |
|---|---|
| `orvyx open` | inicia el editor |
| `orvyx init NOMBRE [--template PLANTILLA]` | crea un proyecto en la carpeta actual (plantillas: `empty`, `platformer`, `top-down`, `shmup`, `tower-defense`, `racing`, `strategy`, `rpg`) — mismo formato que el editor |
| `orvyx run PROYECTO [--scene ESCENA] [--scale N]` | ejecuta el juego de un proyecto; con `--scene scenes/casa.scene`, directamente en esa escena, sin menú de título; con `--scale 2`, en una ventana el doble de grande (de 1 a 4, píxeles nítidos) |
| `orvyx check PROYECTO` | comprueba las referencias del proyecto (escenas, imágenes, sonidos, diálogos, menús, objetos del mapa, acciones, scripts) y escribe los problemas; código 1 si hay un error |
| `orvyx build PROYECTO` | compila un ejecutable autónomo en `PROYECTO/dist/` (PyInstaller: `pip install "orvyx[build]"`) |
| `orvyx clean PROYECTO` | elimina las carpetas `build/` y `dist/` |
| `orvyx example [NOMBRE [CARPETA]]` | sin nombre, lista los [ejemplos](../exemples.md); con él, copia el ejemplo en `CARPETA/NOMBRE` (carpeta actual por defecto) |
| `orvyx doctor` | comprueba la instalación |
| `orvyx version`, `orvyx --version` | muestra la versión |
| `orvyx export PROYECTO` | aún no disponible (usar `build`) |

`orvyx build` incluye el manifiesto y las carpetas `assets/`, `scenes/`,
`scripts/`, `maps/`, `lang/`, `menus/`, `items/` y `quests/`, así como
los módulos importados por los scripts del proyecto; el editor y Qt nunca se
incluyen. En Linux, también escribe un archivo `.desktop`. Termina con el
código 1 en caso de error (`main.py` ausente, PyInstaller que falta,
compilación fallida). En el editor, **Juego → Compilar el juego** lo guarda
todo y luego lanza la misma compilación en segundo plano, con su salida en
directo.

Para comprobar un ejecutable sin abrir ventana, lánzalo con la variable
`ORVYX_SELF_TEST=1`: el juego dibuja un fotograma, escribe
`[Orvyx] Test de démarrage réussi` y termina con el código 0 (código distinto
de cero en caso de error). La exportación para el navegador aún no existe: ver
[el estudio](../dev/export-web.md).

`orvyx check` hace la misma comprobación que **Juego → Comprobar el
proyecto** en el editor. Cada línea indica el archivo, el lugar y el problema:

```text
✖ maps/village.tmj (objet « Sortie ouest » (calque Événements)) : erreur : la porte mène à une scène absente : scenes/foret.scene

1 erreur(s), 0 avertissement(s)
```

(Por ahora, los mensajes del comando están en francés.) Las advertencias
solas (traducción que falta, estado de IA nunca alcanzado…) no hacen fallar
el comando: se puede usar antes de `orvyx build`, o en una integración
continua.
