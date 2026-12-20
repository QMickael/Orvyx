# Esempi

Orvyx viene fornito con otto piccoli giochi completi, fatti senza script di
gioco: tutto passa per i componenti, le mappe, i dialoghi, le missioni e i
menu del progetto. Servono per giocare e soprattutto per vedere come è
costruito un gioco di ogni genere.

## Aprirli {#les-ouvrir}

- **Nell'editor**: l'avvio progetti → **Esempi**; scegli un gioco, poi
  **Copia e apri…** e una cartella. L'esempio viene copiato lì (`village`,
  poi `village 2`… se c'è già) e aperto; **F5** lo avvia.
- **Dalla riga di comando**: `orvyx example` elenca gli esempi;
  `orvyx example village ~/giochi` copia «Le Village» in `~/giochi/village`,
  poi `orvyx run ~/giochi/village` lo avvia.

Gli esempi installati con il pacchetto (`orvyx/examples/`) non vengono mai
modificati: si lavora sempre su una copia. Non serve la rete.

## I giochi {#les-jeux}

| Cartella | Gioco | Genere | Cosa mostra |
|---|---|---|---|
| `platformer` | Hop Hop | platform | tre livelli, piattaforme mobili, spuntoni, slime da schiacciare, monete, bandiere di checkpoint — [dettagli](guide/moteur.md#la-demo-hop-hop) |
| `brawler` | Baston ! | picchiaduro | scorrimento laterale, combo, guardia, ondate di nemici nelle arene, un boss a stati — [dettagli](guide/moteur.md#la-demo-baston) |
| `shmup` | Escadrille | sparatutto | scorrimento automatico, colpi a ventaglio e mirati, nemici che aspettano lo schermo, un potenziamento dell'arma, un boss a spirale — [dettagli](guide/moteur.md#la-demo-escadrille) |
| `tower_defense` | Les Remparts | tower defense | due mappe, torri da costruire, potenziare e vendere, ondate di goblin e orchi, una bandiera per chiamare l'ondata successiva — [dettagli](guide/moteur.md#la-demo-les-remparts) |
| `racing` | Grand Prix | corse viste dall'alto | due circuiti, avversari, giri, tempi e giro migliore, erba, fango e ghiaccio, un conto alla rovescia — [dettagli](guide/moteur.md#la-demo-grand-prix) |
| `strategy` | Deux Rives | strategia in tempo reale | due mappe, raccolta, costruzione, addestramento, avversari guidati dal computer, nebbia di guerra, minimappa — [dettagli](guide/moteur.md#la-demo-deux-rives) |
| `dungeon` | Le Donjon | vista dall'alto | chiavi e porte, leve e piastre a pressione, forzieri, un blocco da spingere, un boss — [dettagli](guide/moteur.md#la-demo-le-donjon) |
| `village` | Le Village | isometrico | una missione, una collina con scala, oggetti tessera ordinati e sfumati, un interno su mappa sfalsata, controllo col mouse — [dettagli](guide/moteur.md#la-demo-le-village) |

Ogni esempio è verificato dai test del repository (`tests/test_exemples.py`):
`orvyx check` senza problemi, qualche secondo di gioco senza finestra e una
cattura confrontata con un'immagine di riferimento; inoltre un giocatore
automatico finisce ogni gioco dall'inizio alla fine (`tests/test_demo_*.py`).
Gli esempi sono scritti dagli strumenti `tools/examples/*.py` del repository.
