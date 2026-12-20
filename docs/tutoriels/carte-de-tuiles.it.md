# Una mappa di tessere

**TileMapEd** disegna mappe fatte di tessere, nel formato JSON di
[Tiled](https://www.mapeditor.org/) (`.tmj`): una mappa creata in Orvyx si
apre in Tiled, e viceversa.

## 1. Creare la mappa {#1-creer-la-carte}

1. Apri **TileMapEd**.
2. **File → Nuova mappa…** (++ctrl+n++): larghezza e altezza in tessere,
   dimensione di una tessera in pixel (proposta secondo l'impostazione
   «Dimensione delle tessere»).

## 2. Aggiungere un tileset {#2-ajouter-un-jeu-de-tuiles}

Un tileset (set di tessere) è un'immagine tagliata in caselle. Nel pannello
**Tileset**, il pulsante **+** importa un'immagine PNG; le sue tessere
compaiono nel pannello.

Fai clic su una tessera per sceglierla. Trascinando su più tessere, scegli un
**motivo** da posare in una volta con il **Timbro** (++t++).

## 3. Disegnare {#3-dessiner}

| Strumento | Scorciatoia | Effetto |
|---|---|---|
| Matita | ++b++ | posa la tessera scelta |
| Gomma | ++e++ | cancella |
| Riempimento | ++f++ | riempie la zona contigua |
| Selezione | ++s++ | selezione rettangolare |
| Contagocce | ++i++ | sceglie la tessera sotto il cursore |
| Timbro | ++t++ | posa il motivo scelto |

Per spostarsi nella mappa: clic centrale, oppure ++space++ + clic sinistro.
La rotellina zooma attorno al cursore; ++g++ mostra o nasconde la griglia.

## 4. I livelli {#4-les-calques}

Il pannello **Livelli** li impila: livelli di tessere, di oggetti (zone,
punti) e di immagini. Ogni livello ha la sua visibilità, il suo blocco e la
sua opacità; un doppio clic lo rinomina, il clic destro lo duplica o lo
elimina. Gli strumenti disegnano sul livello attivo.

## 4 bis. Muri, porte e zone: gli oggetti {#4-bis-murs-portes-et-zones-les-objets}

I livelli di oggetti non si disegnano nel gioco: dicono al motore dove sono i
muri (livello chiamato «Collisions») e le zone (gli altri livelli). Aggiungi
un livello di oggetti (**+** del pannello Livelli), poi:

| Strumento | Scorciatoia | Gesto |
|---|---|---|
| Oggetto rettangolo, ellisse | ++r++, ++c++ | trascinare; un clic = una tessera |
| Oggetto punto | ++p++ | clic (al centro della tessera) |
| Oggetto poligono | ++o++ | un clic per vertice; doppio clic o ++enter++ per finire |
| Selezione oggetti | ++v++ | clic per scegliere, trascinare per spostare |

Con la selezione: i quadratini agli angoli ridimensionano, il cerchio sopra
fa ruotare l'oggetto sul suo centro (++shift++: a passi di 15°), ++delete++
lo elimina, le frecce lo spostano di un pixel (++shift++: di una tessera).
Gli oggetti si agganciano alla griglia (pulsante calamita; tenendo premuto
++ctrl++: senza).

Il pannello **Oggetto** mostra il nome, la posizione, la dimensione, la
rotazione e le **proprietà** dell'oggetto scelto. Il **+** della sua
intestazione propone quelle che il motore legge:

- `cible` e `arrivee`: una **porta** (scena di arrivo, nome dell'oggetto in
  cui compare il giocatore);
- `dialogue`: un cartello che si legge con il tasto Azione;
- `particules` (e `debit`): un effetto, ad esempio `fumée` (fumo) su un
  camino;
- `meteo` (e `intensite`, `fondu`): una zona che cambia il meteo quando il
  giocatore ci entra, ad esempio `pluie` (pioggia) all'ingresso di un bosco;
- `action` e `action_sortie`: azioni quando il giocatore entra ed esce;
  `graphe`: la stessa cosa con un grafo a nodi di LogicEd (eventi `enter` e
  `exit`).

«Altra proprietà…» ne aggiunge una libera, che i tuoi script possono leggere.

!!! note
    I nomi e i valori delle proprietà sono parole chiave del motore: si
    scrivono così, qualunque sia la lingua dell'editor.

## 5. Salvare ed esportare {#5-enregistrer-et-exporter}

- **File → Salva** (++ctrl+s++) / **Salva con nome…** (++ctrl+shift+s++): un
  file `.tmj`, ad esempio in `assets/tilemaps/`;
- **File → Esporta**: un'immagine PNG della mappa, oppure JSON.

**Mappa → Ridimensiona…** cambia la dimensione della mappa (le tessere che
escono dalla nuova dimensione vanno perse).

## 6. Mettere la mappa in una scena {#6-placer-la-carte-dans-une-scene}

In ScenEd, aggiungi un'entità, poi il componente **Renderer della tilemap**
nell'ispettore; scegli il file `.tmj` (o trascinalo dal pannello Progetto sul
campo). La mappa compare nella vista, **con l'angolo in alto a sinistra sulla
posizione dell'entità**, alla scala del Transform, dietro le altre entità. Si
aggiorna quando la salvi in TileMapEd.

Si disegnano solo i livelli di tessere e di immagini: i livelli di oggetti
(collisioni, eventi) non si vedono nel gioco.

!!! tip
    Blocca l'entità della mappa (lucchetto della gerarchia): un clic nella
    vista selezionerà allora le entità posate sopra, non la mappa.
