# Orvyx

**Orvyx** è un motore di giochi 2D scritto in Python, accompagnato da un
editor completo: crei un progetto, disegni i suoi sprite, componi le sue scene
e le sue mappe di tessere, imposti i dialoghi, i menu e l'IA, poi avvii il
gioco — senza uscire dall'editor e spesso senza scrivere una sola riga di
codice.

!!! warning "Versione alfa"
    Orvyx è in fase di sviluppo: i formati e le impostazioni possono ancora
    cambiare da una versione all'altra.

## L'editor {#lediteur}

Sette editor, riuniti in un'unica finestra:

| Editor | Per… |
|---|---|
| **ScenEd** | comporre le scene: entità, componenti (sprite, collider, telecamera, IA…), gerarchia |
| **TileMapEd** | disegnare mappe di tessere, ortogonali o isometriche (formato compatibile con [Tiled](https://www.mapeditor.org/)) |
| **SpritEd** | disegnare sprite in pixel art, con livelli e animazione |
| **CodEd** | scrivere il codice Python del gioco (completamento, errori, formattazione) |
| **LangEd** | tradurre i testi e i dialoghi del gioco |
| **ScreenEd** | comporre i menu del gioco (titolo, pausa, opzioni…) |
| **LogicEd** | descrivere la logica del gioco con grafi a nodi, senza codice |

Tutti seguono il progetto aperto e condividono lo stesso tema (14 a scelta,
chiari e scuri) e la stessa lingua (inglese, francese, tedesco, spagnolo o
italiano).

## Il motore {#le-moteur}

Il motore fa girare il gioco: disegna le scene e le mappe, e gestisce la
fisica, le collisioni, le animazioni, l'illuminazione e gli effetti visivi, i
suoni, l'IA dei personaggi, i dialoghi, i menu, i salvataggi e i controller.
Gli stessi componenti servono per platform, giochi d'azione visti dall'alto,
sparatutto, tower defense, corse e strategia in tempo reale; gli
[esempi](exemples.md) ne mostrano uno per tipo.

## Da dove cominciare {#par-ou-commencer}

- [Installare Orvyx](installation.md)
- [Creare un primo progetto](tutoriels/premier-projet.md)
- [Le scorciatoie da tastiera](guide/raccourcis.md)
- Contribuire: [l'architettura del codice](dev/architecture.md)

## Sotto il cofano {#sous-le-capot}

- Editor: [PySide6](https://doc.qt.io/qtforpython-6/) (Qt 6)
- Motore: [pyglet](https://pyglet.org/) (finestra, rendering) e [pymunk](https://www.pymunk.org/) (fisica)
- Analisi del codice in CodEd: [pyright](https://github.com/microsoft/pyright); formattazione: [ruff](https://docs.astral.sh/ruff/)
