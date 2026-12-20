# Architecture

```text
orvyx/
├── core/        shared model, without Qt: project, scene, sprite, map, undo, atomic writing
├── runtime/     game engine (pyglet 3 + pymunk 7): Engine, event bus, managers/
├── cli/         `orvyx` command
└── editor/
    ├── app.py           OrvyxApp: the application and its services
    ├── backend/         services without a UI: settings, session, project, files, game launch
    ├── commands/        commands (save, undo, run the game…)
    ├── i18n/            translations (Qt)
    └── ui/
        ├── common/      Design System: theme, bars, panels, icons
        ├── main_window.py, sidebar.py, window_session.py
        ├── launcher/    project launcher
        ├── dialogs/     preferences, about, new game, build
        └── tabs/        the seven editors (base.py: their common interface)
```

## Principles {#principes}

- **`core/` does not depend on Qt.** The command line, the engine and the
  editor read and write the same formats with the same code: a scene created
  by `orvyx init` opens as is in ScenEd.
- **The application holds the services.** `OrvyxApp` creates once and for all
  `settings`, `theme`, `language`, `project_manager`, `file_manager`,
  `session` and `commands`; the editors receive them through `app`.
- **The editors share a common interface** (`BaseEditorTab`): theme,
  language, closing (`can_close`, `can_leave_project`), session
  (`session_state`, `restore_session_state`) and standard commands
  (`open_document`, `save_document`, `undo_edit`…). The main window knows
  nothing else.
- **The main window assembles, it does not do the work**: menus, sidebar,
  editors, connections. Actions are [commands](commandes.md).
- **Large editors are split up**: CodEd, for example, separates `widgets/`,
  `lsp/` (pyright server), `syntax/`, `commands/` and `documents.py` (open
  files); the tab only assembles them.

## Signals to know {#signaux-a-connaitre}

| Emitter | Signal | Use |
|---|---|---|
| `app.project_manager` | `project_opened(root)`, `project_closed` | editors follow the project |
| `app.settings` | `changed(key, value)` | a changed setting applies live |
| `ThemeManager` | `theme_changed(name)` | components restyle themselves |
| `app.signals` | `language_changed(lang)` | menus rebuilt; widgets also receive `LanguageChange` |

## Session and settings {#session-et-reglages}

- **Settings** (`backend/settings.py`): typed and validated schema
  (`Setting`), format migrations, `settings.json` file.
- **Session** (`backend/session.py`): unvalidated snapshot (window, project,
  state of each editor), `session.json` file, read back carefully.
- Paths come from `backend/paths.py` (the system's standard folders).
