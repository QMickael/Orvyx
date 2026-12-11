# Licence

## Orvyx

Orvyx (l'éditeur, le moteur et la ligne de commande) est distribué sous
**licence MIT** :

```text
MIT License

Copyright (c) 2026 Mickael

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

## Vos jeux

Les jeux faits avec Orvyx (scènes, cartes, images, sons, scripts) sont à
vous : la licence d'Orvyx ne s'applique pas à leur contenu. Un jeu exporté
(`orvyx build`) embarque le moteur d'Orvyx (MIT) et ses bibliothèques :
pyglet, pymunk et Pillow, sous licences permissives (voir plus bas). Il
n'embarque ni Qt ni l'éditeur. Gardez les mentions de licence de ces
bibliothèques avec le jeu distribué.

## Bibliothèques utilisées

Orvyx s'appuie sur ces bibliothèques libres, chacune sous sa propre licence :

| Bibliothèque | Rôle | Licence |
|---|---|---|
| [pyglet](https://github.com/pyglet/pyglet) | fenêtre, rendu, son du moteur | BSD (3 clauses) |
| [pymunk](https://github.com/viblo/pymunk) | physique du moteur | MIT |
| [Pillow](https://github.com/python-pillow/Pillow) | images | MIT-CMU (HPND) |
| [PySide6](https://doc.qt.io/qtforpython-6/) (Qt for Python) | interface de l'éditeur | LGPL v3 (ou GPL) |
| [QtAwesome](https://github.com/spyder-ide/qtawesome) | icônes de l'éditeur | MIT (icônes : licences de leurs polices) |
| [qt-themes](https://pypi.org/project/qt-themes/) | thèmes de l'éditeur | MIT |
| [platformdirs](https://github.com/tox-dev/platformdirs) | dossiers de réglages | MIT |
| [pygifsicle](https://github.com/LucaCappelletti94/pygifsicle) | export GIF de SpritEd | MIT |
| [pyright](https://github.com/microsoft/pyright) | autocomplétion de CodEd | MIT |
| [Ruff](https://github.com/astral-sh/ruff) | formatage et vérification dans CodEd | MIT |
| [pyte](https://github.com/selectel/pyte) | terminal de CodEd | LGPL v3 |

PySide6 et pyte sont sous **LGPL v3** : Orvyx les utilise tels quels, comme
bibliothèques installées à part (`pip`), sans les modifier, ce que la LGPL
permet à un logiciel sous licence MIT. Leur code source est disponible à
leurs adresses ci-dessus.
