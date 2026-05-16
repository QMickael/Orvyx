# Update

## Version interne : v0.0.0.1a (Austerlitz)

0. = Version de l'éditeur Orvyx
0. = Version de TileMapEd 
0. = Version de SpritEd
1a = Version de CodEd

## Orvyx: -- Roadmap
En cours

## TileMapEd: -- Roadmap
En cours

## SpritEd: -- Roadmap 
En cours

## CodEd — Roadmap

### v0.0.0.1a — État actuel (alpha)

#### Éditeur de base
- Ouverture multi-onglets avec TabBar scrollable
- Fermeture intelligente des onglets (dialog save / discard / cancel)
- Numéros de lignes (gutter)
- Mise en évidence de la ligne active
- Indentation Tab → 4 espaces, Shift+Tab pour désindenter
- Indentation de blocs multi-lignes (sélection + Tab)
- Commentaire / décommentaire rapide (Ctrl+/)
- Auto-closing des paires `( ) [ ] { } " ' \``
- Sélection entourée par une paire (sélection + frappe d'un ouvrant)
- Suppression intelligente des paires (Backspace entre deux délimiteurs)
- Encodage UTF-8 / Latin-1 avec détection automatique

#### Coloration syntaxique
- Python natif (keywords, builtins, strings, triple-quotes, commentaires,
  décorateurs, noms de fonctions/classes, méthodes, self/cls, nombres)

#### LSP — Pyright
- Démarrage / arrêt propre du serveur (subprocess stdio JSON-RPC)
- Handshake initialize / initialized
- Synchronisation temps réel (didOpen, didChange avec debounce 300 ms, didClose)
- Diagnostics en temps réel (soulignage WaveUnderline rouge/jaune/bleu par sévérité)
- Hover documentation (QToolTip après 600 ms)
- Auto-complétion (QCompleter popup, dédupliquée)
- Go to definition (F12, navigation + centerCursor)
- Annulation des requêtes obsolètes (cancelRequest)
- Indicateur d'état LSP dans la barre de statut

#### Recherche
- Find/Replace intégré (Ctrl+F)
- Navigation suivant / précédent (Entrée / Shift+Entrée / ▲▼)
- Sensibilité à la casse (toggle Aa)
- Mode regex (toggle .*)
- Remplacer une occurrence / toutes les occurrences
- Highlights inline (vert pour toutes, orange pour l'occurrence courante)
- Pré-remplissage avec la sélection courante

#### Gestion de projet
- Explorateur de fichiers (QTreeView + QFileSystemModel)
- Ouverture de dossier (Ctrl+Shift+O)
- Menu contextuel arborescence :
  - Nouveau fichier (crée + ouvre l'onglet)
  - Nouveau dossier
  - Renommer (ferme l'onglet si ouvert)
  - Supprimer (fichier ou dossier récursif, avec confirmation)
  - Copier le chemin absolu
- Fichiers ouverts mis en évidence dans l'arbre (OpenFilesDelegate)

#### Interface
- Interface PyQt6 complète avec thèmes clair/sombre
- Icônes QtAwesome (undo, redo, outline, format)
- Barre de statut : position curseur, langage, encodage, nb onglets, état LSP
- Panneau outline (classes, fonctions, méthodes, async, constantes, décorateurs)
  avec navigation par clic
- Toggle outline animé (QVariantAnimation, Ctrl+Shift+O)
- Barre de menu : Fichier (Nouveau, Ouvrir dossier, Sauvegarder, Fermer onglet),
  Édition (Rechercher, Formater)
- Boutons Undo / Redo liés au document actif

#### Outils
- Formatage via Ruff (Ctrl+Shift+F, rechargement sans perte de position curseur)

#### Session
- Sauvegarde et restauration de session (fichiers ouverts, dossier racine,
  onglet actif) dans `~/.config/orvyx/coded_session.json`

---

### v0.0.0.2 — Productivité développeur

Objectif : rendre l'éditeur autonome pour une session de travail complète
sans quitter CodEd.

#### Terminal intégré
- Panel terminal dock en bas (QProcess + QPlainTextEdit en mode terminal)
- Exécution du fichier Python courant (F5)
- Toggle show/hide (Ctrl+`)
- Working directory = racine du projet

#### Exécution Python
- Run file (F5) avec sortie dans le terminal intégré
- Sélection de l'interpréteur Python (chemin `.venv` détecté automatiquement)
- Indicateur d'interpréteur actif dans la barre de statut

#### Recherche globale projet
- Recherche texte dans tous les fichiers du projet (Ctrl+Shift+F remplace le
  raccourci format, format déplacé en Ctrl+Alt+F)
- Panel de résultats avec nom de fichier, numéro de ligne, extrait
- Clic sur un résultat → ouvrir le fichier à la bonne ligne
- Filtres : extensions, sensibilité à la casse, regex

#### Coloration syntaxique étendue
- JSON
- YAML / TOML
- Markdown (titres, bold, italic, code inline, blocs)
- Shell / Bash

### LSP — compléments
- Signature help (`textDocument/signatureHelp`) affiché sous le curseur
- Go to references (`textDocument/references`) dans un panel dédié
- Breadcrumbs de navigation (chemin classe > méthode dans la barre de statut)

#### Éditeur — compléments
- Pliage de blocs (folding) sur les classes et fonctions Python
- Ouverture rapide fichier (Ctrl+P) avec fuzzy search dans le projet
- Historique de navigation back/forward (Alt+← / Alt+→)
- Détection des modifications externes (QFileSystemWatcher)

#### UX
- Palette de commandes (Ctrl+Shift+P) avec les actions principales
- Autosave sur timer configurable (toutes les X secondes)
- Drag & drop de fichiers depuis l'arborescence vers la zone d'onglets

---

### v0.0.0.3 — Qualité & Outillage avancé

Objectif : niveau outillage comparable à un éditeur pro léger.

#### Débogueur intégré (DAP)
- Client Debug Adapter Protocol (debugpy)
- Breakpoints visuels dans le gutter (clic gauche)
- Run in debug mode (F9)
- Panel Variables / Call Stack / Watch
- Step over / into / out (F10 / F11 / Shift+F11)
- Console de debug interactive

#### Git intégré
- Indicateurs de modifications dans le gutter (lignes ajoutées / modifiées /
  supprimées, comme VS Code)
- Statut du dépôt dans la barre de statut (branche courante, nb de modifs)
- Panel Git : staged, unstaged, untracked
- Actions : stage, unstage, commit, diff inline
- Diff viewer (split view ancien / nouveau)

#### Coloration syntaxique étendue
- C / C++
- JavaScript / TypeScript
- HTML / CSS
- Lua
- Rust

#### LSP — compléments
- Rename symbol (`textDocument/rename`)
- Code actions / quick fixes (`textDocument/codeAction`)
- Peek definition (aperçu inline sans changer d'onglet)
- Support multi-serveurs (un LSP par langage actif)

#### Éditeur — compléments
- Multi-curseur (Alt+clic, Ctrl+D pour sélectionner occurrence suivante)
- Mini-map de code (aperçu scrollable sur le côté droit)
- Split editor (vue côte à côte de deux fichiers)
- Snippets configurables (JSON)
- Support `.editorconfig`

#### Gestion de projet avancée
- Support `.gitignore` dans l'arborescence (fichiers ignorés grisés ou cachés)
- Workspace multi-projets (plusieurs dossiers racines ouverts simultanément)
- Filtres d'affichage dans l'arbre (extensions, patterns)

#### UX / Performance
- Chargement lazy des gros fichiers (> 1 Mo) sans bloquer l'UI
- Raccourcis clavier personnalisables (JSON)
- Thèmes personnalisables (JSON, couleurs par token de syntaxe)
- Console de logs développeur (messages LSP, erreurs internes)
