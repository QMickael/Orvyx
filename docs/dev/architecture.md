# Architecture

```text
orvyx/
├── core/        modèle partagé, sans Qt : projet, scène, sprite, carte, annulation, écriture atomique
├── runtime/     moteur du jeu (pyglet 3 + pymunk 7) : Engine, bus d'événements, managers/
├── cli/         commande `orvyx`
└── editor/
    ├── app.py           OrvyxApp : l'application et ses services
    ├── backend/         services sans interface : réglages, session, projet, fichiers, lancement du jeu
    ├── commands/        commandes (enregistrer, annuler, lancer le jeu…)
    ├── i18n/            traductions (Qt)
    └── ui/
        ├── common/      Design System : thème, barres, panneaux, icônes
        ├── main_window.py, sidebar.py, window_session.py
        ├── launcher/    lanceur de projets
        ├── dialogs/     préférences, à propos, nouveau jeu, construction
        └── tabs/        les quatre éditeurs (base.py : leur interface commune)
```

## Principes

- **`core/` ne dépend pas de Qt.** La ligne de commande, le moteur et l'éditeur
  lisent et écrivent les mêmes formats avec le même code : une scène créée par
  `orvyx init` s'ouvre telle quelle dans ScenEd.
- **L'application porte les services.** `OrvyxApp` crée une fois pour toutes
  `settings`, `theme`, `language`, `project_manager`, `file_manager`, `session`
  et `commands` ; les éditeurs les reçoivent par `app`.
- **Les éditeurs ont une interface commune** (`BaseEditorTab`) : thème, langue,
  fermeture (`can_close`, `can_leave_project`), session (`session_state`,
  `restore_session_state`) et commandes standard (`open_document`,
  `save_document`, `undo_edit`…). La fenêtre principale ne connaît rien d'autre.
- **La fenêtre principale assemble, elle ne travaille pas** : menus, barre
  latérale, éditeurs, connexions. Les actions sont des
  [commandes](commandes.md).
- **Les gros éditeurs sont découpés** : CodEd, par exemple, sépare `widgets/`,
  `lsp/` (serveur pyright), `syntax/`, `commands/` et `documents.py` (fichiers
  ouverts) ; l'onglet ne fait que les assembler.

## Signaux à connaître

| Émetteur | Signal | Usage |
|---|---|---|
| `app.project_manager` | `project_opened(root)`, `project_closed` | les éditeurs suivent le projet |
| `app.settings` | `changed(key, value)` | un réglage modifié s'applique à chaud |
| `ThemeManager` | `theme_changed(name)` | les composants se restylent |
| `app.signals` | `language_changed(lang)` | menus reconstruits ; les widgets reçoivent aussi `LanguageChange` |

## Session et réglages

- **Réglages** (`backend/settings.py`) : schéma typé et validé (`Setting`),
  migrations de format, fichier `settings.json`.
- **Session** (`backend/session.py`) : instantané non validé (fenêtre, projet,
  état de chaque éditeur), fichier `session.json`, relu avec prudence.
- Les chemins viennent de `backend/paths.py` (dossiers standards du système).
