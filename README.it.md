<div align="center">

```
 ██████╗ ██████╗ ██╗   ██╗██╗   ██╗██╗  ██╗
██╔═══██╗██╔══██╗██║   ██║╚██╗ ██╔╝╚██╗██╔╝
██║   ██║██████╔╝██║   ██║ ╚████╔╝  ╚███╔╝ 
██║   ██║██╔══██╗╚██╗ ██╔╝ ██╔██╗  ██╔██╗  
╚██████╔╝██║  ██║ ╚████╔╝ ██╔╝ ██╗██╔╝ ██╗
 ╚═════╝ ╚═╝  ╚═╝  ╚═══╝  ╚═╝  ╚═╝╚═╝  ╚═╝
```

**Motore ed editor di giochi 2D in Python**

[Français](https://github.com/QMickael/orvyx/blob/main/README.md) · [English](https://github.com/QMickael/orvyx/blob/main/README.en.md) · [Deutsch](https://github.com/QMickael/orvyx/blob/main/README.de.md) · [Español](https://github.com/QMickael/orvyx/blob/main/README.es.md) · **Italiano**

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![PySide6](https://img.shields.io/badge/Editor-PySide6-41CD52?style=flat-square&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![pyglet](https://img.shields.io/badge/Motore-pyglet_+_pymunk-7B2FBE?style=flat-square)](https://pyglet.org)
[![Documentation](https://img.shields.io/badge/Docs-readthedocs-8CA1AF?style=flat-square&logo=readthedocs&logoColor=white)](https://my-game-engine-with-python.readthedocs.io/fr/latest/)
[![Licence](https://img.shields.io/badge/Licenza-MIT-22c55e?style=flat-square)](https://github.com/QMickael/orvyx/blob/main/LICENSE.md)
[![PyPI](https://img.shields.io/pypi/v/orvyx?style=flat-square&label=PyPI&color=f59e0b)](https://pypi.org/project/orvyx/)

</div>

---

## Che cos'è Orvyx?

Un motore di giochi 2D scritto in Python, accompagnato da un editor completo:
si crea un progetto, si disegnano gli sprite, si compongono le scene e le
mappe di tile, si regolano i dialoghi, i menu e l'IA, poi si avvia il gioco —
senza uscire dall'editor, e spesso senza scrivere una riga di codice.

![L'editor, con l'esempio isometrico «Le Village» aperto in ScenEd](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/editeur.png)

Il motore (pyglet e pymunk) gestisce la fisica, le animazioni, le mappe di
Tiled (ortogonali, isometriche e sfalsate), le collisioni, la telecamera, i
dialoghi a scelte, le missioni, l'inventario, il negozio, i menu, il
salvataggio, le particelle, il meteo, la ricerca del percorso, l'IA a stati,
i controller e i comandi personalizzabili. Il gioco si compila in un
eseguibile autonomo con `orvyx build`.

> **Versione alfa (0.2).** Tutto quanto sopra funziona ed è testato, ma i
> formati e l'API possono ancora cambiare prima della 1.0.

## Otto giochi di esempio

Forniti con il pacchetto e fatti senza script di gioco: si aprono dall'avvio
progetti dell'editor (**Esempi**) o con `orvyx example`.

| | |
|---|---|
| ![Hop Hop](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/platformer.png) **Hop Hop** — platform: tre livelli, piattaforme mobili, spuntoni, nemici da schiacciare | ![Baston !](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/brawler.png) **Baston !** — picchiaduro: combo, guardia, ondate di nemici, boss |
| ![Le Donjon](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/dungeon.png) **Le Donjon** — vista dall'alto: chiavi, porte, leve, blocco da spingere, boss | ![Le Village](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/village.png) **Le Village** — isometrico: missione, collina e scala, interno in mappa sfalsata |
| ![Escadrille](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/shmup.png) **Escadrille** — sparatutto: scorrimento automatico, spari a ventaglio, boss a spirale | ![Les Remparts](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/tower_defense.png) **Les Remparts** — tower defense: torri da costruire e potenziare, ondate di goblin e orchi |
| ![Grand Prix](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/racing.png) **Grand Prix** — corse viste dall'alto: avversari, giri e cronometri, erba, fango e ghiaccio | ![Deux Rives](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/strategy.png) **Deux Rives** — strategia in tempo reale: raccolta, costruzione, eserciti contro il computer, nebbia di guerra |

## L'editor

Sette editor riuniti in un'unica finestra:

| Editor | Per… |
|---|---|
| **ScenEd** | comporre le scene: entità, componenti (sprite, fisica, telecamera, dialogo, IA…), gerarchia |
| **TileMapEd** | disegnare mappe di tile (compatibili con [Tiled](https://www.mapeditor.org/)), tile automatiche, oggetti, isometrico |
| **SpritEd** | disegnare sprite in pixel art, con livelli, spritesheet e animazioni |
| **CodEd** | scrivere il codice Python del gioco: completamento automatico ed errori (pyright), formattazione (ruff), terminale |
| **LangEd** | tradurre i testi del gioco e scriverne i dialoghi |
| **ScreenEd** | comporre i menu e l'interfaccia del gioco (titolo, pausa, opzioni, HUD) |
| **LogicEd** | collegare input, zone, dialoghi e IA con grafi di nodi |

Gli editor seguono il progetto aperto e condividono lo stesso tema (14 a
scelta, chiari e scuri) e la stessa lingua (francese, inglese, tedesco,
spagnolo o italiano, scelta in base al sistema al primo avvio). All'avvio
compare un avvio progetti; la sessione (progetto, file aperti, disposizione
dei pannelli) viene ripristinata alla riapertura.

## Installazione

```bash
pip install orvyx
orvyx open          # avvia l'editor (oppure: orvyx-editor)
orvyx doctor        # verifica l'installazione
```

Python 3.10 o più recente, su Windows, macOS o Linux. pyright include il suo
Node.js: non serve installare altro. Opzioni:
`pip install "orvyx[terminal]"` (terminale di CodEd, Linux e macOS),
`pip install "orvyx[build]"` (PyInstaller, per `orvyx build`).

## Riga di comando

| Comando | Effetto |
|---|---|
| `orvyx open` | avvia l'editor |
| `orvyx init NOME [--template MODELLO]` | crea un progetto (`empty`, `platformer`, `top-down`, `shmup`, `tower-defense`, `racing`, `strategy`, `rpg`) |
| `orvyx example [NOME [CARTELLA]]` | elenca gli esempi, o ne copia uno |
| `orvyx run PROGETTO [--scene SCENA]` | avvia il gioco |
| `orvyx check PROGETTO` | verifica i riferimenti del progetto |
| `orvyx build PROGETTO` | compila un eseguibile in `PROGETTO/dist/` |
| `orvyx clean PROGETTO` | elimina `build/` e `dist/` |
| `orvyx doctor` | verifica l'installazione |
| `orvyx --version` | mostra la versione |

I messaggi del comando sono per ora in francese.

## Documentazione

Tutto è su **[my-game-engine-with-python.readthedocs.io](https://my-game-engine-with-python.readthedocs.io/fr/latest/it/)**, in
italiano, inglese, francese, tedesco e spagnolo: installazione, tutorial
(primo progetto, sprite, mappa di tile, codice), guida dell'editor,
scorciatoie, formato di un progetto, guida per sviluppatori e riferimento
dell'API.

## Organizzazione del codice

```text
orvyx/
├── core/        modello condiviso, senza Qt: progetto, scena, sprite, mappa, annulla
├── runtime/     motore del gioco (pyglet + pymunk), in manager
├── cli/         il comando `orvyx`
├── examples/    gli otto giochi di esempio
└── editor/
    ├── app.py       OrvyxApp: l'applicazione e i suoi servizi
    ├── backend/     impostazioni, sessione, progetto, file, avvio del gioco
    ├── commands/    comandi (salva, annulla, avvia il gioco…)
    ├── i18n/        traduzioni (Qt)
    └── ui/          Design system (common/), finestra, avvio progetti, dialoghi, i 7 editor (tabs/)
```

`core/` non dipende da Qt: la riga di comando, il motore e l'editor leggono
e scrivono gli stessi formati con lo stesso codice. Dettagli
nell'[architettura](https://my-game-engine-with-python.readthedocs.io/fr/latest/it/dev/architecture/).

## Contribuire

```bash
git clone https://github.com/QMickael/orvyx
cd orvyx
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest                    # test (senza schermo)

pip install -r docs/requirements.txt
mkdocs serve                        # documentazione in locale
```

I test vigilano anche sulle regole del progetto: nessun colore scritto nel
codice (tutto passa per il tema), testi tradotti, docstring (stile Google) su
ogni elemento pubblico. Vedi [Test e
contributi](https://my-game-engine-with-python.readthedocs.io/fr/latest/it/dev/tests/). Il codice, i suoi
commenti e le sue docstring sono scritti in francese.

## Novità

Vedi il [CHANGELOG](https://github.com/QMickael/orvyx/blob/main/CHANGELOG.md).

## Roadmap

Ciò che è fatto e ciò che verrà: [ROADMAP.md](https://github.com/QMickael/orvyx/blob/main/orvyx/editor/assets/ROADMAP.md)
(anche nell'editor: Aiuto → Informazioni → Roadmap).

## Licenza

MIT — vedi [LICENSE.md](https://github.com/QMickael/orvyx/blob/main/LICENSE.md).
