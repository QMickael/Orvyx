# Installation

## Prérequis

- **Python 3.10** ou plus récent
- Windows, macOS ou Linux

## Avec pip

```bash
pip install orvyx
```

Cette commande installe l'éditeur, le moteur et la commande `orvyx`. L'analyse
du code de CodEd (pyright) embarque son propre Node.js : rien d'autre à installer.

Lancer l'éditeur :

```bash
orvyx open          # ou : orvyx-editor
```

Pour commencer, le lanceur de l'éditeur propose les [exemples](exemples.md)
livrés avec Orvyx.

!!! tip "Dans un environnement virtuel"
    Pour isoler Orvyx de vos autres projets :

    ```bash
    python -m venv .venv
    source .venv/bin/activate      # Windows : .venv\Scripts\activate
    pip install orvyx
    ```

    Avec [pipx](https://pipx.pypa.io/), `pipx install orvyx` rend la commande
    `orvyx` disponible partout.

## Options

| Commande | Ajoute |
|---|---|
| `pip install "orvyx[terminal]"` | pyte, pour le terminal intégré de CodEd (Linux et macOS) |
| `pip install "orvyx[build]"` | PyInstaller, pour construire un exécutable du jeu (`orvyx build`, menu **Jeu → Compiler le jeu**) |
| `pip install "orvyx[docs]"` | mkdocs et ses extensions, pour lire la documentation en local (`mkdocs serve`) |

Plusieurs à la fois : `pip install "orvyx[terminal,build]"`.

Programmes facultatifs, à installer avec le gestionnaire de paquets du système :

- **gifsicle** : optimise les GIF exportés par SpritEd (sans lui, ils restent valides, simplement plus lourds).

## Vérifier l'installation

```bash
orvyx doctor
```

`doctor` vérifie la version de Python, les dépendances et Qt, et signale les
outils optionnels absents.

## Depuis les sources

```bash
git clone https://github.com/QMickael/orvyx
cd orvyx
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
orvyx open
```

Voir [Tests et contributions](dev/tests.md) pour lancer les tests.
