# FAQ

**L'autocomplétion de CodEd ne marche pas.**
Ouvrez un projet (ou **Fichier → Ouvrir un dossier…**) : pyright n'analyse que
le dossier de travail. La barre d'état indique son état (« LSP ✓ pyright »).

**Le jeu ne démarre pas, ou s'arrête aussitôt.**
Regardez la console de ScenEd : les erreurs du jeu y apparaissent avec leur
fichier et leur ligne (un double-clic les ouvre). **Jeu → Vérifier le projet**
signale aussi les problèmes du projet (scène introuvable, image manquante…).

**« Compiler le jeu » échoue.**
Installez PyInstaller : `pip install "orvyx[build]"`, puis vérifiez avec `orvyx doctor`.

**Mes calques ont disparu après l'enregistrement d'un sprite.**
SpritEd enregistre pour l'instant un PNG de l'image affichée, calques fusionnés.

**Où sont mes réglages ?**
Dans le dossier de configuration de l'utilisateur (`~/.config/orvyx` sous Linux) :
`settings.json` et `session.json`.
