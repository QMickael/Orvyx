# Architektur

```text
orvyx/
├── core/        gemeinsames Modell, ohne Qt: Projekt, Szene, Sprite, Karte, Rückgängig, atomares Schreiben
├── runtime/     Spiel-Engine (pyglet 3 + pymunk 7): Engine, Ereignisbus, managers/
├── cli/         Befehl `orvyx`
└── editor/
    ├── app.py           OrvyxApp: die Anwendung und ihre Dienste
    ├── backend/         Dienste ohne Oberfläche: Einstellungen, Sitzung, Projekt, Dateien, Spielstart
    ├── commands/        Befehle (speichern, rückgängig, Spiel starten…)
    ├── i18n/            Übersetzungen (Qt)
    └── ui/
        ├── common/      Design System: Design, Leisten, Bereiche, Symbole
        ├── main_window.py, sidebar.py, window_session.py
        ├── launcher/    Projektstarter
        ├── dialogs/     Einstellungen, Über, neues Spiel, Erstellen
        └── tabs/        die sieben Editoren (base.py: ihre gemeinsame Schnittstelle)
```

## Grundsätze {#principes}

- **`core/` hängt nicht von Qt ab.** Befehlszeile, Engine und Editor lesen
  und schreiben dieselben Formate mit demselben Code: Eine mit `orvyx init`
  erstellte Szene öffnet sich unverändert in ScenEd.
- **Die Anwendung trägt die Dienste.** `OrvyxApp` erstellt ein für alle Mal
  `settings`, `theme`, `language`, `project_manager`, `file_manager`,
  `session` und `commands`; die Editoren erhalten sie über `app`.
- **Die Editoren haben eine gemeinsame Schnittstelle** (`BaseEditorTab`):
  Design, Sprache, Schließen (`can_close`, `can_leave_project`), Sitzung
  (`session_state`, `restore_session_state`) und Standardbefehle
  (`open_document`, `save_document`, `undo_edit`…). Das Hauptfenster kennt
  nichts anderes.
- **Das Hauptfenster setzt zusammen, es arbeitet nicht**: Menüs,
  Seitenleiste, Editoren, Verbindungen. Die Aktionen sind
  [Befehle](commandes.md).
- **Große Editoren sind aufgeteilt**: CodEd trennt zum Beispiel `widgets/`,
  `lsp/` (pyright-Server), `syntax/`, `commands/` und `documents.py`
  (geöffnete Dateien); der Tab setzt sie nur zusammen.

## Wichtige Signale {#signaux-a-connaitre}

| Sender | Signal | Verwendung |
|---|---|---|
| `app.project_manager` | `project_opened(root)`, `project_closed` | die Editoren folgen dem Projekt |
| `app.settings` | `changed(key, value)` | eine geänderte Einstellung wirkt sofort |
| `ThemeManager` | `theme_changed(name)` | die Komponenten gestalten sich neu |
| `app.signals` | `language_changed(lang)` | Menüs neu aufgebaut; Widgets erhalten auch `LanguageChange` |

## Sitzung und Einstellungen {#session-et-reglages}

- **Einstellungen** (`backend/settings.py`): typisiertes, validiertes Schema
  (`Setting`), Formatmigrationen, Datei `settings.json`.
- **Sitzung** (`backend/session.py`): nicht validierte Momentaufnahme
  (Fenster, Projekt, Zustand jedes Editors), Datei `session.json`, vorsichtig
  wieder eingelesen.
- Die Pfade kommen aus `backend/paths.py` (Standardordner des Systems).
