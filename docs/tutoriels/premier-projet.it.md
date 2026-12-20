# Primo progetto

Questo tutorial crea un progetto, ne fa il giro e avvia il gioco.

## 1. Creare il progetto {#1-creer-le-projet}

Avvia l'editor (`orvyx open`). Si apre l'**avvio progetti**: elenca i
progetti recenti e permette di crearne uno.

1. Fai clic su **Nuovo**.
2. Inserisci un **Nome del progetto** (ad esempio `avventura`) e scegli la
   sua **Posizione**: il progetto verrà creato in una cartella con il suo
   nome.
3. Scegli un **Modello**:
    - **Vuoto**: una scena vuota;
    - **Platform**: un primo livello giocabile, con la gravità: una mappa
      (`maps/main.tmj`: terreno, mattoni, un'asse attraversabile, spuntoni,
      una bandiera di checkpoint, una porta), un eroe animato che corre e
      salta, la sua telecamera, monete, uno slime da schiacciare, un cielo e
      colline in parallasse;
    - **Vista dall'alto**: un giocatore e una telecamera, senza gravità;
    - **Sparatutto**: un livello che scorre da solo (`maps/main.tmj`:
      roccia, percorsi dei caccia), un'astronave che resta nello schermo e
      spara con il tasto di attacco, droni, caccia a zigzag, torrette, un
      potenziamento dell'arma, un cuore, un boss alla fine, stelle in
      parallasse e il punteggio nell'HUD;
    - **Tower defense**: una strada (`maps/main.tmj`), sei postazioni per
      torri, goblin e orchi che arrivano in tre ondate, due torri da
      costruire e potenziare (modelli di entità, in `prefabs/`), una
      bandiera per chiamare l'ondata successiva, e vite, denaro e ondata
      nell'HUD;
    - **Corse**: un circuito (`maps/main.tmj`: strada, erba, sabbia, fango,
      ghiaccio, pneumatici), l'auto del giocatore e tre avversari, porte da
      attraversare in ordine, tre giri, un conto alla rovescia, e nell'HUD il
      cronometro, il giro migliore e la posizione;
    - **Strategia**: due schieramenti, ciascuno con un centro cittadino,
      abitanti e un miliziano, alberi, bacche, oro e pietra; raccogli,
      costruisci e addestri un esercito contro un avversario guidato dal
      computer, con nebbia di guerra e minimappa;
    - **GdR**: come Vista dall'alto, con un personaggio non giocante.
4. Scegli la **Vista** (Vuoto, Vista dall'alto, GdR e Strategia; un platform
   si vede sempre di lato):
    - **Ortogonale**: tessere quadrate, viste di lato o dall'alto;
    - **Isometrico**: tessere a rombo, viste di sbieco. Il progetto riceve
      una mappa iniziale (`maps/main.tmj`, 16 × 16 celle di 64 × 32), le sue
      tessere di terreno e di decoro, due terreni pronti da dipingere
      («Sentiero» e «Acqua», vedi [Tessere
      automatiche](../guide/editeur.md#tuiles-automatiques)) e, secondo il
      modello, il giocatore, la sua telecamera e un personaggio, pronti a
      giocare. Vedi [Mappe isometriche](../guide/moteur.md#cartes-isometriques).
      Il modello **Strategia** isometrico gioca la stessa partita su una
      mappa a rombi di 40 × 26 celle: edifici, unità, alberi e miniere sono
      disegnati in isometrico, tutto conta il doppio (dimensioni, velocità,
      portate) e il rendering è smussato.
5. Se serve, imposta la **Risoluzione** della finestra di gioco, i
   fotogrammi al secondo, la gravità e le lingue del gioco.
6. Fai clic su **Crea e apri**.

!!! tip
    L'avvio progetti si riapre in qualsiasi momento con **Gioco → Avvio
    progetti…** (++ctrl+alt+o++). Si può anche disattivare all'avvio:
    l'editor riapre allora direttamente l'ultimo progetto.

## 2. Il giro del progetto {#2-le-tour-du-projet}

Il progetto è una normale cartella:

```text
avventura/
├── avventura.orvyx     ← il manifesto del progetto (JSON)
├── main.py             ← punto di ingresso del gioco
├── scenes/
│   └── main.scene      ← la scena principale
├── assets/
│   ├── sprites/
│   ├── tilemaps/
│   └── sounds/
└── scripts/
```

Nell'editor, la barra a sinistra dà accesso ai sette editor. **ScenEd** si
apre sulla scena principale; il suo pannello **Progetto** mostra queste
cartelle, come l'esplora risorse di **CodEd**. I dettagli sono in
[Formato di un progetto](../guide/format-projet.md).

## 3. Avviare il gioco {#3-lancer-le-jeu}

Fai clic sul pulsante ▶ della barra a sinistra, oppure su **Gioco → Avvia il
gioco** (++f5++). Il gioco si apre nella sua finestra; lo stesso pulsante
(diventato ■) lo ferma. I messaggi e gli errori del gioco compaiono nella
console di ScenEd.

## 4. Salvare {#4-enregistrer}

- ++ctrl+s++ salva il documento dell'editor mostrato (la scena, la mappa…);
- il pulsante del dischetto nella barra a sinistra, oppure **Gioco → Salva
  tutto** (++ctrl+alt+s++), salva tutti gli editor e il progetto.

Alla chiusura, l'editor propone di salvare ciò che non è salvato e ricorda la
disposizione dei pannelli e i file aperti per la volta successiva.

Seguito: [uno sprite in una scena](sprite-dans-une-scene.md).
