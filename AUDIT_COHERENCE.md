# Audit de cohérence croisée des quatre éditeurs (Sprint 6, ticket 6.1)

Date : 2026-11-27. Branche : `sprint6/audit`.

Question posée : un éditeur a-t-il divergé du Design System pendant les
migrations successives (Sprints 1 à 5) ?

## Méthode

1. Recherche systématique, dans `orvyx/editor/ui/` hors `common/`, de ce que la
   règle d'or interdit de recréer : barres d'outils, barres d'état, docks,
   menus, listes et arbres, icônes (`qtawesome` direct), polices, tailles
   d'icônes, marges, espacements, tailles fixes, couleurs.
2. Comparaison éditeur par éditeur de l'usage du Design System
   (`OrvyxToolBar`, `OrvyxStatusBar`, `OrvyxDockWidget`, `Spacing`, `Metrics`,
   `get_icon`, `BaseEditorTab`).
3. Comparaison des actions et raccourcis (barres, menus, `keyPressEvent`) avec
   `docs/guide/raccourcis.md`.
4. Relecture des tests de garde (`test_aucune_couleur_en_dur`…) : que
   couvrent-ils vraiment ?

## Constat général

La structure est homogène : les quatre éditeurs sont des `BaseEditorTab` avec
une `QMainWindow` interne, une `OrvyxToolBar`, une `OrvyxStatusBar` et des
panneaux `OrvyxDockWidget` ; aucun ne recrée de barre ou de dock ; aucune
couleur en dur ni ancienne API de thème dans leurs fichiers ; icônes toutes
passées par `get_icon`.

| | CodEd | ScenEd | SpritEd | TileMapEd |
|---|---|---|---|---|
| Barre / état / docks du Design System | ✅ | ✅ | ✅ | ✅ |
| Couleurs par rôles, icônes par `get_icon` | ✅ | ✅ | ✅ | ✅ (sauf `current_theme`, corrigé) |
| Nouveau / Ouvrir / Enregistrer dans la barre | ✅ | ✅ | ✅ | ❌ → corrigé |
| Zoom : taille réelle + ajuster dans la barre, ± au menu | — | ✅ | ✅ | ❌ → corrigé |
| Actions de menu | copie locale | copie locale | copie locale | code en ligne → **un seul** `add_menu_action` |

Les divergences se concentraient sur **TileMapEd**, premier éditeur migré
(Sprint 3.1) : les choix faits ensuite pour les autres (boutons Fichier dans la
barre, zoom ± retiré au profit du menu) n'y avaient pas été reportés.

## Corrigé dans ce ticket

| # | Écart | Correction |
|---|---|---|
| 1 | **Quatre implémentations** de l'action de menu (`_menu_action` dans ScenEd, SpritEd, CodEd ; code en ligne dans TileMapEd) et de sa remise à zéro | `BaseEditorTab.add_menu_action` / `reset_menu_actions`, attribut `tr_context` ; les quatre éditeurs l'utilisent |
| 2 | TileMapEd : pas de Nouveau / Ouvrir / Enregistrer dans la barre (seulement au menu) | ajoutés, comme ailleurs ; le menu Fichier reprend les actions de la barre |
| 3 | TileMapEd : zoom ± dans la barre, pas de « Taille réelle » (++ctrl+1++), libellé « Fit » | aligné sur SpritEd et ScenEd : « Taille réelle » + « Ajuster à la vue » dans la barre, zoom ± au menu **Vue** ; `TilemapCanvas.zoom_reset` |
| 4 | TileMapEd : actions des menus Carte et Exporter recréées à chaque changement de langue sans être libérées | passent par `add_menu_action` (libérées par `reset_menu_actions`) |
| 5 | TileMapEd : branche Ctrl+Z / Ctrl+Y morte dans `TilemapCanvas.keyPressEvent` (le raccourci de l'onglet passe avant) qui contournait les commandes | supprimée |
| 6 | TileMapEd : `apply_theme(app.current_theme)` (ancienne API) | `apply_theme()` |
| 7 | **Préférences** : `ThemedComboBox` peignait ses menus en couleurs sombres fixes (`#2b2b2b`…), illisibles dans les thèmes clairs | `OrvyxComboBox` dans le Design System (`common/combobox.py`), couleurs par rôles ; `ThemedComboBox` supprimé |
| 8 | **À propos** : ancienne API (`icon_color`, `text_color`, `current_theme`) et `qtawesome` direct ; le bouton GitHub affiché ne suivait pas le thème (un second bouton, jamais affiché, le faisait) | `ThemeManager` ; un seul bouton, recoloré avec le titre au changement de thème |
| 9 | **Tests de garde aveugles** : depuis le découpage de CodEd (Sprint 4.2), `test_coded` ne lisait que le dossier racine (`glob`), pas `widgets/`, `lsp/`, `syntax/`, `commands/` | `tests/test_coherence.py` : règles vérifiées sur tous les fichiers des quatre éditeurs (`rglob`), plus dialogues, lanceur et fenêtre ; actions communes et raccourcis identiques ; pas de raccourci en double après un changement de langue |

`theme.py` (ancienne API) n'a plus aucun utilisateur dans l'éditeur ; seul
`tests/test_theme_manager.py` s'en sert comme référence de non-régression.

## Restant, non corrigé (par priorité)

### 1. Tailles en pixels hors `Metrics` (effort moyen, impact visuel)

Petits boutons, lignes de liste et barres codés en dur, avec des valeurs qui
diffèrent d'un éditeur à l'autre pour le même usage :

| Usage | Valeurs relevées |
|---|---|
| Petit bouton d'icône dans un panneau | 18 (`scene_editor/inspector_panel.py`), 20 (`tilemap_editor/layers_panel.py`), 22 (`sprite_editor/layers_widget.py`, `palette_panel.py`, `sprite_editor_tab.py`), 22–28 (`code_editor/widgets/find_bar.py`) |
| Ligne d'un calque | 36 (TileMapEd) / 40 (SpritEd) |
| Barre d'onglets / de recherche CodEd | 34, 36, 40 (`file_tabs.py`, `find_bar.py`) |
| Curseur d'opacité | 56 (TileMapEd) / 48 (SpritEd) |
| Barre latérale | icônes 20, hauteur 80, marges 4 (`sidebar.py`) |

Proposition : `Metrics.BUTTON_SM`, `Metrics.LIST_ROW_HEIGHT`, `Metrics.ICON_XL`,
puis remplacement et capture avant/après — à faire avec validation visuelle,
c'est un changement d'apparence.

### 2. « Enregistrer sous » inégal (fonctionnel)

TileMapEd (++ctrl+shift+s++) et CodEd (premier enregistrement) l'ont ;
ScenEd et SpritEd non. À trancher : l'ajouter à `BaseEditorTab` comme
commande standard (`file.save_as`) ?

### 3. Dialogues hors Design System (faible)

`dialogs/settings_dialog.py`, `dialogs/about_dialog.py`,
`sprite_editor/export_dialog.py`, `sprite_editor/preview_window.py` :
espacements et tailles fixes en dur (`setSpacing(12)`, `setFixedWidth(140)`…).
« À propos » garde aussi des textes non traduits et une date figée.

### 4. Polices des canevas (faible)

Messages « aucune carte / scène » (13 px) et étiquettes d'entités de ScenEd :
`QFont()` construit à la main dans `scene_canvas.py` et `tilemap_canvas.py`,
au lieu de `get_font`. Même taille des deux côtés : pas de divergence visible.

### 5. Menus contextuels (acceptable)

Sept `QMenu(self)` créés directement (hiérarchie, inspecteur, calques,
timeline, arbre de fichiers). Ils héritent du style de l'application, mais
certains ont des icônes (hiérarchie, timeline, calques de TileMapEd) et
d'autres non (inspecteur, arbre de fichiers de CodEd). Pas de composant à
extraire tant qu'ils restent simples ; harmoniser les icônes au besoin.
