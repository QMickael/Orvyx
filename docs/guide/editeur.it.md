# L'editor

## La finestra {#la-fenetre}

- **Avvio progetti** (all'avvio, oppure **Gioco → Avvio progetti…**,
  Ctrl+Alt+O): progetti recenti, nuovo progetto, apri una cartella, e gli
  [esempi](../exemples.md) forniti, da copiare e poi aprire.
- **Menu Gioco**: progetti (avvio, nuovo, importa, chiudi), salva tutto,
  avvia, verifica, oggetti del gioco, missioni del gioco, compila ed esporta
  il gioco, esci.
- **Menu Impostazioni → Preferenze**: vedi [Preferenze](#preferences).
- **Barra a sinistra**: i sette editor; sotto, **Salva tutto**, **Avvia il
  gioco** / **Ferma il gioco** e **Compila il gioco** (il martello: un
  eseguibile, vedi [la riga di comando](ligne-de-commande.md)).

Ogni editor ha i propri menu, la propria barra degli strumenti e la propria
barra di stato. I suoi **pannelli** (gerarchia, livelli, esplora risorse…) si
spostano, si staccano in finestre o si chiudono; il menu **Vista**
dell'editor li riapre. La disposizione viene ricordata da una sessione
all'altra, come i file aperti, la scheda mostrata e la dimensione della
finestra.

### Elenchi di scelte {#listes-de-choix}

I campi che nominano qualcosa del progetto propongono un elenco invece di un
nome da digitare: scene, menu, suoni, chiavi di dialogo e di testo, variabili
già usate, entità della scena, oggetti delle mappe (zona di vagabondaggio,
percorso di ronda, punto di arrivo). Si può sempre digitare un nome; l'elenco
si filtra man mano.

| Dove | Campi |
|---|---|
| Ispettore di ScenEd | Cervello: zona di vagabondaggio, percorso di ronda; Dialogue: chiave |
| Stati dell'IA | zona, ronda, azioni di entrata e di uscita, condizioni delle transizioni |
| Azioni (ovunque) | `var`, `entity`, `scene`, `spawn` (oggetti della scena scelta), `path` (suoni), `key` (dialoghi), `menu`, `to`, `effect`, `item`, `quest` |
| Condizioni (ovunque) | variabile, scena, zona, oggetto, missione |
| TileMapEd, proprietà | `cible`, `arrivee` (oggetti della scena di destinazione), `dialogue`, `particules`, `meteo`, `graphe` |
| LogicEd, eventi | azioni di input (`pressed:dash`…), zone (`enter:Pont`) |
| ScreenEd | testo di un elemento (chiavi di testo), azioni, condizione «Visibile se» |

Un valore **sconosciuto** è scritto in rosso, con un suggerimento: una scena,
un dialogo o un oggetto che non esistono, oppure una variabile letta da una
condizione mentre nessuna azione e nessuno script le dà un valore (la
condizione sarebbe sempre falsa). Scrivere una variabile nuova (`set`) non
viene segnalato, e un testo di menu viene segnalato solo se somiglia a una
chiave (`menu.credits`). Gli elenchi vengono riletti quando un file del
progetto cambia; LangEd e ScenEd vi aggiungono ciò che non è ancora salvato
(dialoghi, entità, mappe della scena aperta).

### Oggetti del gioco {#objets-du-jeu}

**Gioco → Oggetti del gioco…** apre l'elenco degli oggetti (`items/*.json`):
＋ ne crea uno (il suo identificatore diventa il nome del file), － lo
elimina. Per l'oggetto scelto: nome e descrizione (un testo, o una chiave dei
file di lingua, con la sua traduzione sotto), icona (un'immagine del
progetto, con anteprima), impilabile, prezzo, si consuma quando viene usato,
e le azioni quando viene usato (lo stesso editor di LangEd). Ogni modifica
viene salvata subito. Vedi [Inventario](moteur.md#inventaire).

### Impostazioni del gioco {#parametres-du-jeu}

**Gioco → Impostazioni del gioco** apre le impostazioni del manifesto. La
scheda **Comandi** mostra una riga per azione: quelle del motore (`move_up`,
`attack`, `pause`…), poi quelle del progetto, con i loro tasti e il
controller. ＋ aggiunge un'azione del progetto (`dash`, `interact`…), － la
rimuove; **Assegnazioni predefinite** ridà a un'azione del motore i suoi
tasti originali. Per l'azione scelta:

- **Nome mostrato al giocatore**: quello della pagina «Comandi» delle opzioni
  (un testo, o una chiave dei file di lingua);
- **Tasti**: **Aggiungi un tasto…** aspetta che tu prema il tasto voluto
  (Esc annulla); **Rimuovi il tasto** toglie quello scelto;
- **Controller**: i pulsanti e gli assi (direzioni degli stick e della
  croce, grilletti) da spuntare.

Un tasto o un pulsante assegnato a più azioni del gioco è scritto in rosso,
con l'elenco dei conflitti sotto la tabella. «Annulla» (`cancel`) serve solo
nei menu: può condividere un tasto con un'azione del gioco. Ogni modifica
viene salvata subito nel manifesto (sezione `input`).

### Missioni del gioco {#quetes-du-jeu}

**Gioco → Missioni del gioco…** apre l'elenco delle missioni
(`quests/*.json`): ＋ ne crea una (il suo identificatore diventa il nome del
file), － la elimina. Per la missione scelta: titolo e descrizione (un testo,
o una chiave dei file di lingua, con la sua traduzione sotto), poi l'elenco
dei passi: ＋ aggiunge un passo dopo quello scelto, － lo toglie, ↑ e ↓ lo
spostano; un doppio clic ne modifica il testo. Ogni modifica viene salvata
subito. Le azioni `quest_start`, `quest_step`, `quest_done` e le condizioni
`quest_active`, `quest_done` si scelgono nell'editor delle azioni (LangEd,
ScreenEd, stati dell'IA), con l'elenco delle missioni del progetto. Vedi
[Diario delle missioni](moteur.md#journal-de-quetes).

### Verificare il progetto {#verifier-le-projet}

**Gioco → Verifica il progetto** salva tutto, poi cerca i riferimenti
interrotti, che altrimenti si vedrebbero solo nel gioco:

- una porta (`cible`, azione `goto`) verso una scena assente, o un punto di
  arrivo che non esiste nella mappa di quella scena;
- un'immagine, un suono, un carattere, una mappa o uno script introvabili
  (manifesto, componenti, tileset, menu);
- un dialogo sconosciuto (componente Dialogue, proprietà `dialogue`, azione
  `dialog`, `goto` di un dialogo), un menu sconosciuto (`open_menu`), un
  effetto di particelle o di meteo sconosciuto;
- una zona di vagabondaggio o un percorso di ronda dell'IA introvabili nelle
  mappe della scena, uno stato dell'IA non valido;
- un'azione o una condizione scritta male (JSON non valido, impostazione
  mancante), oppure un'entità, un oggetto di mappa, un oggetto del gioco o una
  missione che nomina e che non esiste;
- un oggetto del gioco o una missione illeggibili o mal formati (una missione
  senza titolo, passi che non sono testi);
- un grafo a nodi illeggibile, un nodo non valido, un collegamento
  impossibile, un ciclo, oppure un grafo avviato (azione `graph`) assente o
  senza l'evento voluto;
- un errore di sintassi in uno script.

Questi sono **errori**. Gli **avvisi** segnalano piuttosto una dimenticanza:
traduzione mancante, stato dell'IA mai raggiunto, ramo di dialogo
impossibile, nodo che nessun evento esegue, testo di menu che somiglia a una
chiave sconosciuta.

Un doppio clic su un problema apre il suo file nel punto giusto: l'entità in
ScenEd (e lo stato errato nel pannello degli stati dell'IA), l'oggetto in
TileMapEd, il dialogo o il testo in LangEd, l'elemento in ScreenEd, il nodo
in LogicEd, la riga in CodEd. **Verifica di nuovo** rilancia la verifica dopo
la correzione. La stessa verifica esiste dalla riga di comando:
`orvyx check`.

## ScenEd {#scened}

Compone le scene del gioco.

- **Gerarchia**: l'albero delle entità. Per impostazione predefinita le
  **raggruppa per tipo**: Mondo (telecamera, mappa, schieramenti, atmosfera),
  Edifici, Unità, Risorse, Personaggi, Oggetti, Altro; edifici e unità per
  schieramento quando la scena ne ha più d'uno; tre o più entità con lo
  stesso nome seguito da un numero («Albero 1», «Albero 2»…) vengono riunite,
  chiuse («Albero ×120»). L'occhio di un gruppo mostra o nasconde tutto il
  gruppo; clic destro su un gruppo: **Scegli tutto il gruppo**. Il pulsante
  dei livelli nell'intestazione torna all'**ordine della scena**, dove si
  trascina e rilascia per cambiare il genitore o l'ordine. Un clic
  sull'occhio o sul lucchetto nasconde o blocca un'entità; doppio clic o
  ++f2++ per rinominare; clic destro per aggiungere un figlio, duplicare,
  eliminare.
- **Vista**: la scena e le sue entità (mappe, sprite, collider, telecamere).
  Strumenti Seleziona, Sposta, Scorri, Zoom; griglia, calamita,
  visualizzazione di collider, telecamere e nomi. Un'entità animata
  (componente Animation) è disegnata con il suo primo fotogramma a riposo,
  come la mostra il gioco, non con tutto lo spritesheet. Un'entità senza
  immagine (musica, meteo, particelle, gruppo…) è un **badge** rotondo con
  l'icona del suo tipo; i badge posati nello stesso punto si allineano uno
  accanto all'altro. Una telecamera mostra la cornice della sua vista, con il
  suo badge nell'angolo: non nasconde più il giocatore che segue, e si
  sceglie dal suo badge. Ogni nome è posato dove non si sovrappone né a un
  altro nome né a un badge; **Vista → Mostra tutti i nomi**, deselezionato,
  mostra solo quello dell'entità sotto il mouse e della selezione.

    ![La scena del villaggio della demo in ScenEd](images/scened-village.png)
- **Ispettore**: i componenti dell'entità selezionata — Transform, Sprite,
  Corpo rigido, Collider a scatola o a cerchio, Telecamera, Script, Logic (un
  [grafo a nodi](#logiced) collegato all'entità), Sorgente audio, Renderer
  della tilemap, Particelle (pulsante **Anteprima…**: l'effetto animato,
  regolato con cursori, vedi [Particelle](moteur.md#apercu)).
- **Progetto**: i file del progetto. Doppio clic su una scena per aprirla;
  trascina un'immagine nella vista per creare un'entità Sprite.
- **Stati dell'IA** (sotto la vista): la macchina a stati del componente
  Cervello dell'entità selezionata, in nodi (stati, azioni di entrata e di
  uscita) e collegamenti (transizioni), nello stesso editor di grafi di
  [LogicEd](#logiced) (vedi [Stati e
  transizioni](moteur.md#etats-et-transitions)).

Tutte le modifiche si annullano (++ctrl+z++) e si ripristinano (++ctrl+y++ o
++ctrl+shift+z++), in un unico elenco per tutta la scena: vista, gerarchia,
ispettore e Stati dell'IA. Tre modifiche fatte in tre pannelli si annullano
in ordine inverso, qualunque sia il pannello in cui si trova il cursore,
anche in un campo di testo. Una modifica continua (trascinare un'entità o uno
stato, digitare un valore, regolare un cursore) si annulla in una volta. Il
menu **Modifica** e il suggerimento dicono cosa verrà annullato («Annulla:
Sposta lo stato Ronda»); la barra di stato conferma cosa è stato annullato.

### Vedere l'IA {#voir-lia}

Quando l'entità selezionata ha un Cervello, la vista disegna cosa fa:

| Disegno | Colore | Cosa |
|---|---|---|
| cerchio tratteggiato | giallo | portata visiva (inseguimento, fuga, test «vede il giocatore») |
| cerchio punteggiato | rosso | distanza di abbandono di un inseguimento |
| zona trasparente | verde | zona di vagabondaggio (oggetto della mappa); senza zona, cerchio del raggio di vagabondaggio |
| punti numerati e collegati | accento | percorso di ronda, in ordine (la ronda torna al primo) |
| cerchio tratto-punto | arancione | distanza di una transizione: «→ Alt: giocatore a meno di 40 px» |

Con uno stato scelto nel pannello «Stati dell'IA», solo ciò che fa quello
stato; altrimenti tutto ciò che fanno i suoi stati.

**In gioco**: mentre il gioco avviato dall'editor (++f5++, ++shift+f5++)
gira sulla scena aperta, lo stato in cui si trova ogni IA è circondato da un
alone verde nel pannello, con «● in gioco»: si vede la guardia passare da
«Ronda» ad «Alt» quando l'eroe si avvicina. Il gioco scrive questo stato in
un file temporaneo (variabile `ORVYX_STATUS_FILE`) che l'editor rilegge; un
gioco esportato non lo scrive.

### Vedere i colpi {#voir-les-tirs}

Quando l'entità selezionata ha un Tiratore (vedi [Colpi e
scorrimento](moteur.md#tirs-et-defilement)), la vista disegna una freccia per
proiettile, a partire dalla bocca da fuoco (origine del colpo X e Y): una
raffica a ventaglio si vede così com'è. Una linea punteggiata prolunga la
freccia centrale fino alla portata (velocità × durata). Quando la direzione
ruota a ogni colpo, i tre colpi successivi sono disegnati sempre più pallidi:
la spirale si intuisce prima di avviare il gioco.

Il colore dice chi feriscono i proiettili: rosso il giocatore, verde i
nemici, arancione tutti. L'etichetta riassume il resto: quando l'entità
spara, la portata, «mira al bersaglio» (la freccia mostra allora la direzione
senza bersaglio), la rotazione.

**Scena → Avvia da questa scena** (++shift+f5++) avvia il gioco direttamente
nella scena mostrata, senza menu del titolo: comodo per provare una stanza
senza attraversare tutto il gioco. La scena viene prima salvata se è stata
modificata. ++f5++ avvia sempre il gioco dall'inizio.

### Console {#console}

Il pannello **Console**, in una scheda accanto agli stati dell'IA, mostra
cosa dice il gioco avviato con ▶: i suoi `print`, i suoi errori e il suo
registro (livello, modulo, messaggio). Gli errori sono in rosso, gli avvisi
in arancione; il loro numero compare sulla scheda («Console (2)»). Il
registro resta leggibile una volta chiuso il gioco.

- L'elenco in alto a sinistra sceglie i livelli mostrati (tutti, avvisi ed
  errori, solo errori); il campo accanto cerca nei messaggi.
- **Svuota all'avvio** (spuntata per impostazione predefinita) svuota la
  console a ogni avvio; deselezionata, le partite si accumulano. La scopa
  nell'intestazione la svuota subito.
- **Doppio clic** su un messaggio che cita un file: un errore di script (il
  suo traceback Python), `scripts/coffre.py:12`… Il file si apre alla riga
  giusta: uno script in CodEd, una mappa in TileMapEd. In un traceback conta
  la riga del progetto (lo script colpevole), non quella del motore.
- Vi si leggono anche gli errori di uno script modificato mentre il gioco
  gira (la vecchia versione continua), e gli avvisi delle azioni con ciò che
  li ha provocati: «Action (zona Puits): azione sconosciuta…», «Cambio di
  scena impossibile (porta Sortie)…».

La console si limita a leggere: non invia nulla al gioco.

Quando la scena contiene una **mappa isometrica**, la vista la mostra a rombi
e le entità si posizionano **in coordinate della mappa**: un'entità ha i
piedi sulla sua posizione, i suoi collider sono rombi, la griglia segue le
celle della mappa e la calamita posa le entità al centro di una cella. Le
entità sono disegnate da dietro in avanti, come nel gioco, e la cornice di
una telecamera resta dentro la mappa, come nel gioco.

## TileMapEd {#tilemaped}

Disegna mappe di tessere in formato Tiled (`.tmj`): pannello **Livelli**
(tessere, oggetti, immagini), pannello **Tileset** (immagini tagliate in
tessere), strumenti matita, gomma, riempimento, selezione, contagocce,
timbro; strumenti per gli oggetti (muri, porte, zone, punti, oggetti
tessera) e pannello **Oggetto** per le loro proprietà. Vedi il
[tutorial](../tutoriels/carte-de-tuiles.md).

### Mappe isometriche {#cartes-isometriques}

**Nuova mappa** propone l'orientamento: **Ortogonale** (tessere quadrate),
**Isometrica** (tessere a rombo, larghe il doppio dell'altezza; viene
proposta la vista del progetto) o **Isometrica sfalsata** (vedi sotto). Su
una mappa isometrica tutto si fa a rombi, come in Tiled: la griglia, la
casella sotto il mouse, il rettangolo di selezione, il timbro, la gomma e il
riempimento. Le tessere conservano la loro dimensione e sono allineate al
fondo del loro rombo: un albero di 64 × 96 sporge verso l'alto.

Gli oggetti (muri, porte, zone, punti) restano nello **spazio della mappa**,
quello del gioco: lì una casella è un quadrato di lato «altezza della
tessera». Un rettangolo si disegna quindi come un rombo, e la calamita li
aggancia alle caselle. Le tessere automatiche si dipingono allo stesso modo.
La mappa salvata resta una normale mappa Tiled, che si riapre così com'è in
Tiled. **Esporta in PNG** dà tutta la mappa, comprese le tessere alte della
prima fila.

**Isometrica sfalsata** (*staggered* di Tiled): rombi a quinconce, una mappa
rettangolare. Anche qui tutto si fa a rombi, ma gli oggetti sono in pixel
dello schermo, come in Tiled: la calamita li aggancia di mezza casella in
mezza casella. Una mappa sfalsata fatta in Tiled (righe o colonne sfalsate,
pari o dispari) si apre e si salva così com'è.

### Tessere solide {#tuiles-solides}

Sotto il pannello **Tileset**, **Solida** rende invalicabile la tessera
scelta: basta dipingerla, senza disegnare un muro sotto nel livello
«Collisions». La percentuale regola la sua **impronta a terra**: 100 %
blocca tutta la casella (acqua, un blocco di pietra), meno è un quadrato
centrato (il tronco di un albero, 40 %). Le tessere solide sono segnate da un
angolo colorato nel tileset; sulla mappa, i loro muri sono tracciati a
puntini (rombi in isometrico). Annullabile; è la proprietà di tessera
`solide` di Tiled, che si può impostare anche in Tiled.

**Sommità** regola **scogliere e muri alti**: di quanti pixel la sommità
della tessera è disegnata sopra la sua casella (un blocco di scogliera da
44 px: 44). Sullo schermo, questa sommità nasconde il terreno dietro; il
motore vi prolunga il muro, perché nessuna unità ci stia sembrando di
camminare sull'altopiano. Il prolungamento va verso l'alto dello schermo
(nord e ovest in isometrico) e si ferma contro una casella vicina altrettanto
alta: un altopiano fatto di queste tessere viene prolungato solo sui bordi
posteriori. La tessera diventa anche solida. È la proprietà di tessera
`falaise` di Tiled.

### Superfici {#surfaces}

Accanto, l'elenco **Superficie** dice cosa fa la tessera scelta ai veicoli
di una corsa: **Strada** (niente), **Erba** (più lento), **Sabbia** (più
lento, scivola un po'), **Fango** (molto più lento), **Ghiaccio** (scivola).
Le tessere che hanno una superficie sono segnate da un angolo colorato in
basso a sinistra. Annullabile; sono le proprietà di tessera `vitesse`
(moltiplica la velocità massima) e `glisse` (da 0 a 1) di Tiled: se impostate
a mano in Tiled, l'elenco mostra **Personalizzata** e le conserva. Cosa cambia
nel gioco: vedi [Corse viste dall'alto](moteur.md#course-vue-de-dessus).

### Pedane e scale {#estrades-et-escaliers}

Clic destro su un livello di tessere, **Quota…**: 0 per il terreno, 1 e oltre
per una **pedana** (ogni casella dipinta del livello è un terreno a
quell'altezza); la quota è mostrata accanto al nome del livello. Sotto
**Tileset**, **Scala** fa della tessera scelta una scala, che collega la quota
del suo livello a quella superiore. Entrambi sono annullabili, e sono le
proprietà `niveau` (livello) ed `escalier` (tessera) di Tiled. Cosa cambia nel
gioco: vedi [Pedane e scale](moteur.md#cartes-isometriques).

### Rilievo {#relief}

Su una mappa isometrica, lo strumento **Rilievo** (`H`, una montagna) modella
colline: agisce sugli **angoli** delle caselle, e il pallino mostra la quota
dell'angolo puntato.

- clic: alza di una quota gli angoli sotto il pennello; clic destro: li
  abbassa;
- Maiusc + clic: spiana alla quota del primo angolo toccato (un altopiano);
- Ctrl + clic: ammorbidisce (ogni angolo prende la media dei vicini).

Trascinando, ogni angolo viene toccato una sola volta per pennellata; i
vicini seguono perché il pendio resti dolce (al massimo una quota tra due
angoli vicini). Una pennellata si annulla in blocco. TileMapEd e ScenEd
mostrano il rilievo come il gioco (tessere del terreno deformate e
illuminate, griglia posata sul terreno). Cosa cambia nel gioco: vedi
[Rilievo](moteur.md#cartes-isometriques).

### Oggetti tessera {#objets-tuiles}

Lo strumento **Oggetto tessera** (`J`) posa la tessera scelta in **Tileset**
sul livello di oggetti attivo, liberamente, fuori dalla griglia dei livelli
di tessere: una casa, una roccia, un albero di più tessere. Con la calamita,
il fondo dell'immagine si aggancia alla casella cliccata (il suo angolo
anteriore in isometrico); senza (Ctrl), si posa al pixel. Lo si seleziona
cliccando sulla sua immagine e lo si sposta trascinandolo o con le frecce.

La sua **impronta a terra** è tracciata a puntini quando è selezionato: è
quella che lo ordina con i personaggi nel gioco, e che forma il suo muro se
la sua tessera è solida. In isometrico, misura per impostazione predefinita
tante caselle di lato quante tessere di larghezza ha l'immagine (una casa di
128 px: 2 × 2 caselle); la proprietà di oggetto `emprise` la imposta a mano
(`3x1`). Sono gli oggetti tessera di Tiled, che si riaprono così come sono in
Tiled; anche ScenEd li mostra.

### Tessere automatiche {#tuiles-automatiques}

Il pannello **Terreni** (scheda accanto a «Oggetto») posa da solo le tessere
di bordo e d'angolo: dipingi un sentiero, un fiume, e le transizioni con
l'erba seguono.

1. Disegna nel tileset un blocco di 4 × 4 tessere del **modello a 16
   tessere**: la tessera della riga *r*, colonna *c* del blocco ha il terreno
   agli angoli della maschera 4*r* + *c* (1 in alto a sinistra, 2 in alto a
   destra, 4 in basso a destra, 8 in basso a sinistra). La prima tessera è
   tutta sfondo, l'ultima tutta terreno. In isometrico, gli angoli sono i
   vertici del rombo: in alto a sinistra è quello in alto, in alto a destra
   quello a destra, in basso a destra quello in basso e in basso a sinistra
   quello a sinistra. Un progetto isometrico ha già due terreni nel suo
   suolo, «Sentiero» e «Acqua» (con una riva di sabbia): passa direttamente
   al punto 4. Se ingrandisci l'immagine del tileset, TileMapEd vede le nuove
   tessere quando lo riapri.
2. Scegli la prima tessera del blocco in **Tileset**, poi `+` in
   **Terreni**: dai un nome all'insieme («Sentiero»), allo sfondo («Erba») e
   al terreno («Terra»).
3. Perché il pennello riconosca le tessere già posate, scegli un terreno,
   poi una tessera del tileset (l'erba della mappa), e **Tessera scelta:
   tessera piena di questo terreno**.
4. Fai clic su un terreno: lo strumento **Terreno** (`A`) lo dipinge. Ogni
   casella dipinta e le sue vicine prendono la tessera giusta; le tessere
   fuori dall'insieme (un ponte, un'altra tessera) non vengono toccate.
   Dipingere lo sfondo cancella.

Un progetto **Vista dall'alto** ha già due terreni del **modello «bordi»**,
«Muri» e «Acqua»: una casella di muro (o d'acqua) ha i suoi quattro bordi del
terreno, le vicine un bordino dal lato del muro (una riva dal lato
dell'acqua). Dipingere «Muri» sul terreno fa un muro o un pilastro di una
casella; un corridoio di una casella resta un corridoio. Il muro e l'acqua
pieni sono tessere solide. Il blocco di questo modello ha la tessera di
maschera 4*r* + *c* (1 in alto, 2 a destra, 4 in basso, 8 a sinistra); la
funzione `orvyx.core.autotile.edge_template` crea l'insieme.

Gli insiemi sono salvati nella mappa nel formato di Tiled (*wang set*):
quelli fatti in Tiled (angoli, bordi, bordi e angoli) si dipingono anche in
Orvyx, e la mappa riaperta in Tiled conserva tessere e terreni.

## SpritEd {#sprited}

Disegna in pixel art: **Livelli** (visibilità, opacità, ordine),
**Fotogrammi** dell'animazione (velocità in fotogrammi al secondo, onion
skin), **Colori preferiti**, simmetrie, retinatura, griglia di tessere per gli
spritesheet, anteprima animata. Importa uno spritesheet PNG, tagliato in
fotogrammi dell'animazione: in una griglia regolare (dimensione di un
fotogramma), oppure in **figure separate** quando i fotogrammi non sono
allineati (ogni gruppo di pixel sullo sfondo, trasparente o con una texture
come l'erba, diventa un fotogramma; vengono disposti per righe, piedi
allineati, in un nuovo sprite da salvare); esporta in GIF o in spritesheet
PNG. Immagine → **Crea rovine…** crea la rovina dell'edificio disegnato (la
parte bassa dei muri, carbonizzata, su un terreno bruciato, con detriti),
della stessa dimensione, per l'impostazione «Immagine dei resti» del
componente Salute. Vedi il [tutorial](../tutoriels/sprite-dans-une-scene.md).

### Animazioni {#animations}

Il pannello **Animazioni** (scheda accanto a «Fotogrammi») crea le animazioni
di uno spritesheet e le salva in un file `.oanim`, che il componente
**Animation** di un'entità legge (campo «Spritesheet»).

- **Spritesheet**: l'immagine PNG, tagliata in caselle; imposta la
  dimensione di una **casella**, il **margine** attorno alla griglia e la
  **spaziatura** tra le caselle. La griglia è disegnata sullo spritesheet.
- **Animazioni**: `+` aggiunge `idle`, poi `walk`, poi `attack` (i nomi che
  il gioco riproduce: fermo, in cammino, in attacco); rinominale, spunta
  **In ciclo** o no (un attacco si riproduce una volta).
- **Direzioni**: scegli **Giù**, **Sinistra**, **Destra** o **Su**, poi fai
  clic sulle caselle dello spritesheet in ordine: ognuna diventa un
  fotogramma dell'animazione per quella direzione. I fotogrammi di **Tutte**
  servono alle direzioni che non hanno i propri. Le direzioni in grassetto
  hanno i loro fotogrammi.
- **Fotogrammi**: ognuno ha la sua **durata** (in millisecondi); **Per tutti
  i fotogrammi** dà la stessa durata a tutta l'animazione. Le frecce cambiano
  l'ordine, `−` toglie il fotogramma scelto.
- **Anteprima**: l'animazione scelta si riproduce nella direzione scelta.

Annulla / ripeti (Ctrl+Z, Ctrl+Y) si applica al pannello quando ha il focus.
I pulsanti del titolo creano, aprono e salvano il `.oanim`; lo spritesheet vi
è annotato relativo al file: tienili insieme.

## CodEd {#coded}

Editor di codice con esplora risorse del progetto, struttura del file,
completamento, errori e definizioni (pyright), formattazione (ruff), ricerca
e sostituzione. Vedi il [tutorial](../tutoriels/coder-avec-coded.md).

Colorazione e indentazione secondo il file:

| File | Colorazione | Invio |
|---|---|---|
| Python (`.py`) | parole chiave, stringhe, funzioni, classi, commenti… | mantiene l'indentazione, un livello in più dopo `:` o una parentesi aperta |
| JSON (`.json`) | chiavi, stringhe, numeri, `true` / `false` / `null` | un livello in più dopo `{` o `[`; tra `{}`, la graffa di chiusura va sulla sua riga; digitare `}` o `]` a inizio riga toglie un livello |
| YAML (`.yml`, `.yaml`) | chiavi, valori, elenchi, commenti, ancore ed etichette | un livello in più dopo una chiave senza valore (`nav:`), `|` o `>` |
| Markdown (`.md`) | titoli, grassetto, corsivo, codice, link, elenchi, citazioni | un elenco continua (`- `, `1. ` → `2. `); Invio su un elemento vuoto termina l'elenco |

In JSON e in YAML, un livello vale quello del file (2 spazi per impostazione
predefinita); altrove, quello dell'impostazione **Dimensione delle
tabulazioni**. Un JSON che non si legge viene sottolineato in rosso nel punto
dell'errore (una virgola dimenticata: alla fine dell'elemento che la
precede), con il messaggio nella barra di stato.

### Immagini {#images}

Un'immagine (`.png`, `.jpg`, `.gif`, `.bmp`, `.webp`…) aperta
dall'esplora risorse viene mostrata in una scheda, in sola lettura, su una
scacchiera che mostra la trasparenza. Per prima cosa riempie la vista
(un'immagine piccola viene ingrandita con pixel nitidi: × 2, × 3…). La
**rotellina** zooma attorno al puntatore, il **trascinamento** sposta
l'immagine, il **doppio clic** torna a «riempi la vista». La barra di stato
indica la dimensione e lo zoom. Se viene modificata altrove (in SpritEd, ad
esempio), si aggiorna da sola. Per ritoccarla, aprila in SpritEd.

### Terminale {#terminal}

**Vista › Terminale** (``Ctrl+` ``, o il pulsante a destra della barra degli
strumenti) apre in fondo a CodEd un vero terminale: la tua shell, nella
cartella del progetto, con l'ambiente virtuale del progetto attivato se ne ha
uno (`.venv`, `venv` o `env`). I programmi interattivi funzionano come
ovunque: `python`, `git log` e il suo pager, `pytest` e i suoi colori,
`vim`…

- Il **+** dell'intestazione apre un altro terminale, in una nuova scheda;
  `exit` o la croce della scheda lo chiude.
- **Ctrl+Maiusc+C** copia la selezione (fatta con il mouse; doppio clic: una
  parola), **Ctrl+Maiusc+V** incolla. Gli altri tasti vanno al programma:
  Ctrl+C lo interrompe, Ctrl+Z lo sospende, Tab completa.
- La rotellina, la barra di scorrimento e **Maiusc+Pag su / giù** risalgono
  nella cronologia (5000 righe); digitare riporta in fondo.
- Ingrandire o ridurre il pannello cambia la dimensione del terminale: il
  programma si ridisegna alla nuova larghezza.

Il carattere è quello del codice (la sua dimensione può differire:
impostazione **Dimensione del testo del terminale**), i colori quelli del
tema. L'impostazione **Shell del terminale** avvia un programma diverso dalla
tua shell abituale. Il terminale ha bisogno del pacchetto `pyte` (installato
con l'extra `orvyx[terminal]`) e di un sistema POSIX (Linux, macOS);
altrimenti il pannello dice cosa manca. I terminali si fermano con l'editor.

## LangEd {#langed}

I testi e i dialoghi del gioco (`lang/*.json`), tutte le lingue affiancate.
Una colonna per lingua; la lingua predefinita viene per prima.

- **Testi**: una riga per chiave (nome di un personaggio, testo di uno
  script). Doppio clic su una casella per riempirla, sulla chiave per
  rinominarla.
- **Dialoghi**: a sinistra i dialoghi (`garde`, `ancien`…). A destra, in
  alto, l'**albero dei passi** del dialogo; in basso, i suoi testi in ogni
  lingua, una riga per testo, da tradurre. Per un dialogo senza scelte,
  **Aggiungi una battuta** (++ctrl+enter++) inserisce una riga dopo quella
  scelta, in tutte le lingue.

### Dialoghi a scelta {#dialogues-a-choix}

La barra dell'albero aggiunge, dopo il passo scelto (o nel ramo o nella
scelta scelti):

| Pulsante | Aggiunge |
|---|---|
| Battuta | una battuta |
| Scelta | una domanda e due risposte; ▸ **Aggiungi una scelta** ne aggiunge un'altra |
| Condizione (se / altrimenti) | una diramazione, con i rami **Allora** e **Altrimenti** |
| Azioni | azioni senza battuta |

Su, Giù e Rimuovi agiscono sul passo scelto. A destra, le sue impostazioni:

- **Testo** (nella lingua predefinita) e **Nome visualizzato**;
- **Condizione**, scelta in un elenco: sempre, variabile vera o falsa (della
  partita o di questo personaggio), confronto (`pieces ≥ 10`), scena, zona,
  salvataggio, o un'altra condizione scritta in JSON;
- **Azioni**, scelte nell'elenco delle azioni del motore (`set`, `add`,
  `goto`, `move`…), con un campo per impostazione;
- **Fine del dialogo**, e **Poi il dialogo** (continuare con un altro).

Un passo che non può mai essere raggiunto (dopo una fine, o la cui
condizione è sempre falsa in quel punto, come «non visto» nel ramo «visto»)
è segnato da un avviso, con il motivo nel suggerimento.

**Riproduci il dialogo** (▶) lo legge come il gioco: si fa clic sulle
scelte, il registro annota battute, scelte e azioni. Le variabili del gioco
si impostano nella tabella; `set`, `add` e `toggle` le cambiano, le altre
azioni vengono solo annotate. **Riproduci di nuovo** riparte dall'inizio
mantenendo le variabili: dopo un acquisto, un mercante che «non parla più»
non mostra più nulla. L'elenco in alto sceglie la lingua.

La struttura è la stessa in tutte le lingue; un testo nuovo è vuoto nelle
altre lingue e segnalato come traduzione mancante.

**Mostra come grafo a nodi** (pulsante della barra) mostra lo stesso dialogo
a nodi, nell'editor di grafi di [LogicEd](#logiced): un nodo **Inizio**, poi
le battute, le **Scelte** (un'uscita per risposta, verso un nodo per risposta
la cui uscita porta a ciò che segue), le **Condizioni** (uscite «vero» e
«falso») e le **Azioni**; l'uscita «poi» di ogni passo porta al successivo. I
nodi si dispongono da soli. Un clic sceglie il passo, che si imposta nello
stesso modulo; trascinare un'uscita sull'ingresso di un passo **sposta**
quel passo in quel punto (dopo una battuta, all'inizio di un ramo o del
seguito di una risposta), in tutte le lingue. Il file di lingua non cambia:
la vista ad albero e la vista a grafo sono due modi di vedere lo stesso
dialogo, e passare dall'una all'altra non modifica nulla.
- **Traduzioni mancanti**: una casella vuota quando un'altra lingua ha il
  testo viene evidenziata; un dialogo incompleto ha un'icona di avviso. La
  barra di stato le conta, e il pulsante di avviso mostra solo quelle. Nella
  lingua predefinita, una casella vuota non è una mancanza: il gioco mostra
  la chiave («Ancien»).
- **Aggiungi una lingua** (++ctrl+n++): il suo codice (`es`, `pt-BR`…). Il
  file `lang/<codice>.json` viene creato e il manifesto aggiornato al
  salvataggio.

Ogni modifica si annulla (++ctrl+z++). **Salva** scrive tutti i file;
**Rileggi i file** riprende quelli del disco (modificati a mano o da un altro
strumento). Il gioco avviato li rilegge da solo (vedi il
[motore](moteur.md)).

## ScreenEd {#screened}

I menu del gioco (`menus/*.json`, vedi [menu propri](moteur.md#menus-a-soi)),
costruiti con il mouse.

- **Menu** (a sinistra): quelli del progetto e quelli del motore (titolo,
  pausa, opzioni, segnati «motore»); doppio clic per aprirne uno. Salvare un
  menu del motore crea il file del progetto che lo sostituisce. **Nuovo
  menu** (++ctrl+n++) ne crea uno, ad esempio `credits`.
- **Elementi**: la tavolozza (testo, immagine, pulsante, cursore, casella di
  controllo, scelta); doppio clic per aggiungere un elemento dopo quello
  scelto.
- **Area di posizionamento**: il menu alla risoluzione del gioco (finestra
  del progetto), testi nella lingua predefinita. Un clic sceglie un elemento
  (sullo sfondo: il menu), il trascinamento lo sposta; ++ctrl+1++ dimensione
  reale, ++ctrl+0++ adatta.
- **Ispettore** (a destra): testo, dimensione, colori, carattere;
  l'**azione** di un pulsante e la condizione di visualizzazione, scelte da
  elenchi (come nei dialoghi di LangEd); l'ancoraggio e la posizione. Senza
  elemento scelto: lo sfondo, la colonna e lo stile di tutto il menu.
- **Ordine di navigazione**: l'ordine in cui su e giù percorrono gli
  elementi nel gioco; le frecce lo cambiano.
- La barra di stato conta i **problemi** che il gioco segnalerebbe (azione
  sconosciuta, immagine senza file…); il suggerimento li dettaglia.

Tutte le modifiche si annullano (++ctrl+z++). **Anteprima nel gioco** (▶, o
++shift+f5++ quando ScreenEd è mostrato) salva il menu e avvia il gioco
direttamente su di esso.

## LogicEd {#logiced}

La logica del gioco **a nodi**, senza script: grafi `logic/*.graph`,
costruiti con il mouse. Un grafo si traduce in
[azioni](moteur.md#actions-sans-script): fa esattamente ciò che farebbe lo
stesso elenco scritto a mano, e i due possono servire fianco a fianco.
L'azione `graph` avvia un grafo da una zona, un menu, un dialogo o uno script
(vedi [Grafi a nodi](moteur.md#graphes-de-nuds)).

- **Grafi** (a sinistra): quelli del progetto; doppio clic per aprirne uno.
  **Nuovo grafo** (++ctrl+n++) ne crea uno, con un evento `start`.
- **Nodi**: la tavolozza, per categoria (eventi, flusso, azioni,
  condizioni), con una **ricerca** (++ctrl+f++); ++enter++ aggiunge il primo
  nodo trovato, un doppio clic quello scelto. Se è scelto un solo nodo, il
  nuovo si posiziona alla sua destra e si collega alla sua prima uscita
  libera: si concatena una serie di azioni da tastiera. Un clic destro sullo
  sfondo aggiunge un nodo in quel punto.
- **Il grafo**: trascinare un nodo lo sposta; tirare da una porta all'altra
  crea un collegamento. Le porte **triangolari** sono l'ordine di esecuzione
  (un'uscita porta a un solo nodo), quelle **rotonde** sono condizioni (vero
  o falso) da collegare al «se» di un nodo Condizione. Un collegamento tra due
  tipi di porte diversi viene rifiutato. Rettangolo sullo sfondo o ++ctrl++ +
  clic: selezione multipla; rotellina: zoom; tasto centrale, oppure ++space++
  + trascinamento: sposta la vista; ++ctrl+0++ mostra tutto il grafo.
- **Cornici di commento** (++c++): attorno ai nodi scelti; spostare una
  cornice porta con sé i nodi che contiene, il suo angolo la ridimensiona.
- **Ispettore** (a destra): le impostazioni del nodo scelto (evento; azione e
  impostazioni, con gli elenchi del progetto come in LangEd; condizione;
  durata; numero di uscite). Senza nodo scelto: i **problemi** del grafo
  (doppio clic: vai al nodo) e la sua **traduzione** in azioni, evento per
  evento.
- Un nodo **non valido** (azione sconosciuta, impostazione mancante,
  ciclo…) ha un bordo rosso e un ⚠; il suo suggerimento dice perché. Un nodo
  che nulla esegue ha un bordo giallo. La [verifica del
  progetto](#verifier-le-projet) legge anche i grafi e apre il nodo giusto.

++ctrl+c++, ++ctrl+x++, ++ctrl+v++ (al centro della vista), ++ctrl+d++
(duplica), ++delete++; tutte le modifiche si annullano (++ctrl+z++). Gli
appunti contengono JSON: si possono incollare nodi da un grafo all'altro.

**Input e zone.** Un evento è di uno di questi tipi (ispettore, o
direttamente nella tavolozza):

| Tipo | Nome nel file | Si attiva |
|---|---|---|
| Evento con nome | `start`, `ouvrir`… | `start`: al caricamento della scena; altrimenti con l'azione `graph` |
| Azione premuta / tenuta / rilasciata | `pressed:dash`, `held:dash`, `released:dash` | quando il giocatore preme l'azione di input (elenco dei comandi del gioco) |
| Il giocatore entra in / esce da una zona | `enter`, `exit`, `enter:Pont` | senza nome: la zona che porta il grafo; con un nome: quella zona della scena |

Un grafo si collega a un'entità con il componente **Logic** dell'ispettore di
ScenEd (i suoi eventi di input, di zona con nome e `start`), oppure a una
zona di TileMapEd con la proprietà **`graphe`** (i suoi eventi `enter` ed
`exit`), vedi [Grafi a nodi](moteur.md#graphes-de-nuds).

**Il gioco in diretta.** Mentre il gioco avviato con ++f5++ gira, ogni nodo
che viene eseguito **si accende** di un alone che svanisce in un secondo: si
vede il percorso seguito (il ramo «vero» o «falso», l'attesa…). Nel gioco
esportato non viene scritto nulla.

## Preferenze {#preferences}

**Impostazioni → Preferenze**, per sezioni; **Salva** applica tutto,
**Valori predefiniti** ripristina quelli della sezione mostrata. Un
suggerimento spiega le impostazioni che lo richiedono.

- **Generale**: cartella dei progetti, avvio progetti all'apertura;
  **salvataggio automatico** (disattivato per impostazione predefinita) ogni
  *N* minuti: i documenti modificati che hanno già un file vengono salvati,
  senza alcun dialogo (un file «Senza titolo» aspetta di essere salvato);
  **chiedi prima di eliminare** entità e livelli (altrimenti queste
  eliminazioni si annullano con Ctrl+Z); **cerca aggiornamenti** (disattivato
  per impostazione predefinita): al massimo una volta al giorno, Orvyx chiede
  a PyPI la sua ultima versione e annuncia, una sola volta, una versione più
  recente con il comando per installarla. Non viene inviato nient'altro.
- **Interfaccia**: lingua, tema, dimensione del testo, **scala
  dell'interfaccia** (automatica, o dal 100 % al 200 % per uno schermo ad alta
  densità; applicata al prossimo avvio — la variabile d'ambiente
  `QT_SCALE_FACTOR`, se definita, ha la precedenza).
- **Avvia il gioco**: **prima di avviare**, salva tutto (predefinito),
  chiedi, o non salvare nulla — il gioco legge i file; **verifica il
  progetto** prima (se c'è un errore, vengono mostrati i problemi invece del
  gioco); **mostra la console** all'avvio; **dimensione della finestra di
  gioco** (× 1 a × 4): la finestra viene ingrandita, i pixel restano nitidi,
  il gioco mantiene la sua dimensione.
- **ScenEd**: griglia (visualizzazione, passo, colore), calamita, collider,
  telecamere, tutti i nomi — gli stessi dei pulsanti della sua barra degli
  strumenti, conservati da una sessione all'altra —, sfondo attorno alla
  scena.
- **TileMapEd**: dimensione delle tessere di una nuova mappa, griglia e suo
  colore, oggetti agganciati alla griglia, strumento all'avvio, **opacità
  degli altri livelli** (il livello che si modifica risalta).
- **SpritEd**: dimensione di un nuovo sprite, zoom all'apertura (riempi la
  vista, o × 1 a × 16), griglia dei pixel e suo colore, scacchiera della
  trasparenza (dimensione, colori), numero di colori preferiti (da 10 a 40).
- **CodEd**: carattere e dimensione, tabulazioni, numeri di riga,
  colorazione, a capo automatico, spazi e tabulazioni visibili, **colonna
  del righello** (0: nessuna), **formattazione del Python al salvataggio**
  (ruff), **analisi del Python** (pyright: completamento, errori,
  definizioni; da disattivare su una macchina piccola), shell e dimensione
  del testo del terminale.

- **Scorciatoie da tastiera**: vedi [Scorciatoie da tastiera](raccourcis.md).

Lo **zoom con la rotellina** (Generale) regola la velocità dello zoom di
ScenEd e TileMapEd. Un colore «Auto» segue il tema.

## Temi e lingua {#themes-et-langue}

Quattordici temi (Dracula, Nord, Monokai, One Dark, GitHub, Catppuccin…):
tutto l'editor li segue, viste di disegno comprese. L'interfaccia esiste in
inglese, francese, tedesco, spagnolo e italiano (Impostazioni → Lingua); il
cambio si applica senza riavviare. Al primo avvio, l'editor prende la lingua
del sistema se è una di queste, altrimenti l'inglese.
