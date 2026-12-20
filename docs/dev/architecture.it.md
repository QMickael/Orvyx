# Architettura

```text
orvyx/
├── core/        modello condiviso, senza Qt: progetto, scena, sprite, mappa, annulla, scrittura atomica
├── runtime/     motore del gioco (pyglet 3 + pymunk 7): Engine, bus degli eventi, managers/
├── cli/         comando `orvyx`
└── editor/
    ├── app.py           OrvyxApp: l'applicazione e i suoi servizi
    ├── backend/         servizi senza interfaccia: impostazioni, sessione, progetto, file, avvio del gioco
    ├── commands/        comandi (salva, annulla, avvia il gioco…)
    ├── i18n/            traduzioni (Qt)
    └── ui/
        ├── common/      Design System: tema, barre, pannelli, icone
        ├── main_window.py, sidebar.py, window_session.py
        ├── launcher/    avvio progetti
        ├── dialogs/     preferenze, informazioni, nuovo gioco, compilazione
        └── tabs/        i sette editor (base.py: la loro interfaccia comune)
```

## Principi {#principes}

- **`core/` non dipende da Qt.** La riga di comando, il motore e l'editor
  leggono e scrivono gli stessi formati con lo stesso codice: una scena
  creata con `orvyx init` si apre così com'è in ScenEd.
- **L'applicazione porta i servizi.** `OrvyxApp` crea una volta per tutte
  `settings`, `theme`, `language`, `project_manager`, `file_manager`,
  `session` e `commands`; gli editor li ricevono tramite `app`.
- **Gli editor hanno un'interfaccia comune** (`BaseEditorTab`): tema, lingua,
  chiusura (`can_close`, `can_leave_project`), sessione (`session_state`,
  `restore_session_state`) e comandi standard (`open_document`,
  `save_document`, `undo_edit`…). La finestra principale non conosce altro.
- **La finestra principale assembla, non lavora**: menu, barra laterale,
  editor, connessioni. Le azioni sono [comandi](commandes.md).
- **Gli editor grandi sono suddivisi**: CodEd, ad esempio, separa `widgets/`,
  `lsp/` (server pyright), `syntax/`, `commands/` e `documents.py` (file
  aperti); la scheda si limita ad assemblarli.

## Segnali da conoscere {#signaux-a-connaitre}

| Emettitore | Segnale | Uso |
|---|---|---|
| `app.project_manager` | `project_opened(root)`, `project_closed` | gli editor seguono il progetto |
| `app.settings` | `changed(key, value)` | un'impostazione modificata si applica subito |
| `ThemeManager` | `theme_changed(name)` | i componenti si ristilizzano |
| `app.signals` | `language_changed(lang)` | menu ricostruiti; i widget ricevono anche `LanguageChange` |

## Sessione e impostazioni {#session-et-reglages}

- **Impostazioni** (`backend/settings.py`): schema tipizzato e validato
  (`Setting`), migrazioni di formato, file `settings.json`.
- **Sessione** (`backend/session.py`): istantanea non validata (finestra,
  progetto, stato di ogni editor), file `session.json`, riletta con
  prudenza.
- I percorsi vengono da `backend/paths.py` (cartelle standard del sistema).
