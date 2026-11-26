# FAQ

**L'autocomplétion de CodEd ne marche pas.**
Ouvrez un projet (ou **Fichier → Ouvrir un dossier…**) : pyright n'analyse que
le dossier de travail. La barre d'état indique son état (« LSP ✓ pyright »).

**Le jeu s'ouvre mais la fenêtre reste vide.**
C'est normal pour l'instant : le moteur charge la scène mais ne la dessine pas encore.

**« Compiler le jeu » échoue.**
Installez PyInstaller : `pip install "orvyx[build]"`, puis vérifiez avec `orvyx doctor`.

**Mes calques ont disparu après l'enregistrement d'un sprite.**
SpritEd enregistre pour l'instant un PNG de l'image affichée, calques fusionnés.

**Où sont mes réglages ?**
Dans le dossier de configuration de l'utilisateur (`~/.config/orvyx` sous Linux) :
`settings.json` et `session.json`.
