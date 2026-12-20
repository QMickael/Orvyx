# Programmare con CodEd

**CodEd** è l'editor di codice dell'editor Orvyx, pensato per Python.

## L'esplora risorse {#lexplorateur}

A sinistra, l'**Esplora risorse** mostra la cartella del progetto aperto. Un
clic apre un file; il clic destro crea un file o una cartella, rinomina,
elimina o copia il percorso. I file aperti sono evidenziati.

Senza progetto, **File → Apri cartella…** (++ctrl+k++ poi ++ctrl+o++)
permette di lavorare su qualsiasi cartella; **Chiudi cartella** torna al
progetto.

## Scrivere codice {#ecrire-du-code}

CodEd si basa su [pyright](https://github.com/microsoft/pyright), che
analizza la cartella di lavoro (il suo stato compare nella barra di stato:
«LSP ✓ pyright»):

- **completamento** durante la digitazione;
- **errori** sottolineati, con il messaggio al passaggio del mouse;
- **aiuto al passaggio del mouse** su un nome;
- **vai alla definizione**: ++f12++.

L'editor chiude automaticamente parentesi e virgolette, commenta o
decommenta la selezione (++ctrl+slash++) e indenta con ++tab++ /
++shift+tab++.

## Cercare, formattare {#rechercher-formater}

- ++ctrl+f++: trova e sostituisci (maiuscole, espressioni regolari);
- ++ctrl+shift+f++: formatta il file con [ruff](https://docs.astral.sh/ruff/)
  (fatto anche a ogni salvataggio).

## La struttura del file {#la-structure-du-fichier}

Il pannello **Struttura del file** (++ctrl+shift+o++) elenca le classi,
funzioni, metodi e costanti del file mostrato; un clic vi porta il cursore.
