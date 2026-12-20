# Installazione

## Requisiti {#prerequis}

- **Python 3.10** o più recente
- Windows, macOS o Linux

## Con pip {#avec-pip}

```bash
pip install orvyx
```

Questo comando installa l'editor, il motore e il comando `orvyx`. L'analisi
del codice di CodEd (pyright) include il proprio Node.js: non c'è altro da
installare.

Avviare l'editor:

```bash
orvyx open          # oppure: orvyx-editor
```

Per cominciare, l'avvio progetti dell'editor propone gli [esempi](exemples.md)
forniti con Orvyx.

!!! tip "In un ambiente virtuale"
    Per tenere Orvyx separato dagli altri progetti:

    ```bash
    python -m venv .venv
    source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install orvyx
    ```

    Con [pipx](https://pipx.pypa.io/), `pipx install orvyx` rende il comando
    `orvyx` disponibile ovunque.

## Opzioni {#options}

| Comando | Aggiunge |
|---|---|
| `pip install "orvyx[terminal]"` | pyte, per il terminale integrato di CodEd (Linux e macOS) |
| `pip install "orvyx[build]"` | PyInstaller, per compilare un eseguibile del gioco (`orvyx build`, menu **Gioco → Compila il gioco**) |
| `pip install "orvyx[docs]"` | mkdocs e le sue estensioni, per leggere la documentazione in locale (`mkdocs serve`) |

Più di una alla volta: `pip install "orvyx[terminal,build]"`.

Programmi facoltativi, da installare con il gestore di pacchetti del sistema:

- **gifsicle**: ottimizza le GIF esportate da SpritEd (senza, restano valide, solo più pesanti).

## Verificare l'installazione {#verifier-linstallation}

```bash
orvyx doctor
```

`doctor` verifica la versione di Python, le dipendenze e Qt, e segnala gli
strumenti facoltativi mancanti.

## Dai sorgenti {#depuis-les-sources}

```bash
git clone https://github.com/QMickael/orvyx
cd orvyx
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
orvyx open
```

Vedi [Test e contributi](dev/tests.md) per eseguire i test.
