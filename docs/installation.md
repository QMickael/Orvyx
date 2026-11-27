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
orvyx open
```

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
| `pip install "orvyx[build]"` | PyInstaller, pour construire un exécutable du jeu (`orvyx build`, menu **Jeu → Compiler le jeu**) |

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
