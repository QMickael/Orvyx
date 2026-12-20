# Installation

## Voraussetzungen {#prerequis}

- **Python 3.10** oder neuer
- Windows, macOS oder Linux

## Mit pip {#avec-pip}

```bash
pip install orvyx
```

Dieser Befehl installiert den Editor, die Engine und den Befehl `orvyx`. Die
Code-Analyse von CodEd (pyright) bringt ihr eigenes Node.js mit: Sonst muss
nichts installiert werden.

Den Editor starten:

```bash
orvyx open          # oder: orvyx-editor
```

Zum Einstieg bietet der Projektstarter des Editors die mit Orvyx gelieferten
[Beispiele](exemples.md) an.

!!! tip "In einer virtuellen Umgebung"
    Um Orvyx von Ihren anderen Projekten zu trennen:

    ```bash
    python -m venv .venv
    source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install orvyx
    ```

    Mit [pipx](https://pipx.pypa.io/) macht `pipx install orvyx` den Befehl
    `orvyx` überall verfügbar.

## Optionen {#options}

| Befehl | Fügt hinzu |
|---|---|
| `pip install "orvyx[terminal]"` | pyte, für das eingebaute Terminal von CodEd (Linux und macOS) |
| `pip install "orvyx[build]"` | PyInstaller, um eine ausführbare Datei des Spiels zu erstellen (`orvyx build`, Menü **Spiel → Spiel erstellen**) |
| `pip install "orvyx[docs]"` | mkdocs und seine Erweiterungen, um die Dokumentation lokal zu lesen (`mkdocs serve`) |

Mehrere auf einmal: `pip install "orvyx[terminal,build]"`.

Optionale Programme, mit dem Paketmanager des Systems zu installieren:

- **gifsicle**: optimiert die von SpritEd exportierten GIFs (ohne ihn bleiben sie gültig, nur größer).

## Die Installation prüfen {#verifier-linstallation}

```bash
orvyx doctor
```

`doctor` prüft die Python-Version, die Abhängigkeiten und Qt und meldet
fehlende optionale Werkzeuge.

## Aus den Quellen {#depuis-les-sources}

```bash
git clone https://github.com/QMickael/orvyx
cd orvyx
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
orvyx open
```

Siehe [Tests und Beiträge](dev/tests.md), um die Tests auszuführen.
