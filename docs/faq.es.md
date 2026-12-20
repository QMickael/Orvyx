# Preguntas frecuentes

**El autocompletado de CodEd no funciona.**
Abre un proyecto (o **Archivo → Abrir carpeta…**): pyright solo analiza la
carpeta de trabajo. La barra de estado indica su estado («LSP ✓ pyright»).

**El juego no arranca, o se detiene enseguida.**
Mira la consola de ScenEd: los errores del juego aparecen allí con su archivo
y su línea (un doble clic los abre). **Juego → Comprobar el proyecto** también
indica los problemas del proyecto (escena no encontrada, imagen que falta…).

**«Compilar el juego» falla.**
Instala PyInstaller: `pip install "orvyx[build]"`, y compruébalo con
`orvyx doctor`.

**Mis capas han desaparecido al guardar un sprite.**
Por ahora, SpritEd guarda un PNG de la imagen mostrada, con las capas
fusionadas.

**¿Dónde están mis ajustes?**
En la carpeta de configuración del usuario (`~/.config/orvyx` en Linux):
`settings.json` y `session.json`.
