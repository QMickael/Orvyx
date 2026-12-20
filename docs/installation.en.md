# Installation

## Requirements {#prerequis}

- **Python 3.10** or newer
- Windows, macOS or Linux

## With pip {#avec-pip}

```bash
pip install orvyx
```

This command installs the editor, the engine and the `orvyx` command. CodEd's
code analysis (pyright) ships its own Node.js: nothing else to install.

Start the editor:

```bash
orvyx open          # or: orvyx-editor
```

To get started, the editor's launcher offers the [examples](exemples.md)
that come with Orvyx.

!!! tip "In a virtual environment"
    To keep Orvyx apart from your other projects:

    ```bash
    python -m venv .venv
    source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install orvyx
    ```

    With [pipx](https://pipx.pypa.io/), `pipx install orvyx` makes the `orvyx`
    command available everywhere.

## Options {#options}

| Command | Adds |
|---|---|
| `pip install "orvyx[terminal]"` | pyte, for CodEd's built-in terminal (Linux and macOS) |
| `pip install "orvyx[build]"` | PyInstaller, to build an executable of the game (`orvyx build`, menu **Game → Build Game**) |
| `pip install "orvyx[docs]"` | mkdocs and its extensions, to read the documentation locally (`mkdocs serve`) |

Several at once: `pip install "orvyx[terminal,build]"`.

Optional programs, to install with the system's package manager:

- **gifsicle**: optimizes the GIFs exported by SpritEd (without it, they are still valid, just larger).

## Check the installation {#verifier-linstallation}

```bash
orvyx doctor
```

`doctor` checks the Python version, the dependencies and Qt, and reports
missing optional tools.

## From source {#depuis-les-sources}

```bash
git clone https://github.com/QMickael/orvyx
cd orvyx
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
orvyx open
```

See [Tests and contributions](dev/tests.md) to run the tests.
