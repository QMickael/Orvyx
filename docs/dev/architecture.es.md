# Arquitectura

```text
orvyx/
├── core/        modelo compartido, sin Qt: proyecto, escena, sprite, mapa, deshacer, escritura atómica
├── runtime/     motor del juego (pyglet 3 + pymunk 7): Engine, bus de eventos, managers/
├── cli/         comando `orvyx`
└── editor/
    ├── app.py           OrvyxApp: la aplicación y sus servicios
    ├── backend/         servicios sin interfaz: ajustes, sesión, proyecto, archivos, ejecución del juego
    ├── commands/        comandos (guardar, deshacer, ejecutar el juego…)
    ├── i18n/            traducciones (Qt)
    └── ui/
        ├── common/      Design System: tema, barras, paneles, iconos
        ├── main_window.py, sidebar.py, window_session.py
        ├── launcher/    lanzador de proyectos
        ├── dialogs/     preferencias, acerca de, nuevo juego, compilación
        └── tabs/        los siete editores (base.py: su interfaz común)
```

## Principios {#principes}

- **`core/` no depende de Qt.** La línea de comandos, el motor y el editor
  leen y escriben los mismos formatos con el mismo código: una escena creada
  con `orvyx init` se abre tal cual en ScenEd.
- **La aplicación lleva los servicios.** `OrvyxApp` crea de una vez por todas
  `settings`, `theme`, `language`, `project_manager`, `file_manager`,
  `session` y `commands`; los editores los reciben a través de `app`.
- **Los editores tienen una interfaz común** (`BaseEditorTab`): tema, idioma,
  cierre (`can_close`, `can_leave_project`), sesión (`session_state`,
  `restore_session_state`) y comandos estándar (`open_document`,
  `save_document`, `undo_edit`…). La ventana principal no conoce nada más.
- **La ventana principal ensambla, no trabaja**: menús, barra lateral,
  editores, conexiones. Las acciones son [comandos](commandes.md).
- **Los editores grandes están divididos**: CodEd, por ejemplo, separa
  `widgets/`, `lsp/` (servidor pyright), `syntax/`, `commands/` y
  `documents.py` (archivos abiertos); la pestaña solo los ensambla.

## Señales que conviene conocer {#signaux-a-connaitre}

| Emisor | Señal | Uso |
|---|---|---|
| `app.project_manager` | `project_opened(root)`, `project_closed` | los editores siguen el proyecto |
| `app.settings` | `changed(key, value)` | un ajuste modificado se aplica en caliente |
| `ThemeManager` | `theme_changed(name)` | los componentes se vuelven a estilizar |
| `app.signals` | `language_changed(lang)` | menús reconstruidos; los widgets reciben también `LanguageChange` |

## Sesión y ajustes {#session-et-reglages}

- **Ajustes** (`backend/settings.py`): esquema tipado y validado (`Setting`),
  migraciones de formato, archivo `settings.json`.
- **Sesión** (`backend/session.py`): instantánea no validada (ventana,
  proyecto, estado de cada editor), archivo `session.json`, releído con
  prudencia.
- Las rutas vienen de `backend/paths.py` (carpetas estándar del sistema).
