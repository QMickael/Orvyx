# Il motore di gioco

«Avvia il gioco» (F5) apre il progetto in una finestra pyglet. «Avvia da
questa scena» (Maiusc+F5, in ScenEd) lo apre direttamente nella scena
mostrata, senza menu del titolo; `orvyx run PROGETTO --scene
scenes/casa.scene` fa lo stesso.

Il motore legge ciò che gli editor hanno prodotto: non c'è nulla da
programmare per vedere un personaggio camminare, parlare o attraversare una
porta. Questa pagina dice cosa legge e dove regolarlo.

!!! note "Nomi nei file"
    Le parole chiave del motore (etichette come `joueur`, proprietà di mappa
    come `cible`, i nomi delle azioni e delle condizioni) si scrivono così
    come sono, qualunque sia la lingua dell'editor o del gioco. Le demo e
    molti esempi usano nomi francesi (`Pont`, `ancien`, `pieces`…): sono solo
    nomi scelti dal progetto.

## Chi è chi {#qui-est-qui}

| Ruolo | Come lo riconosce il motore (ScenEd) |
|---|---|
| Giocatore | componente «Controllo del giocatore», o etichetta `joueur` / `player` |
| PNG | etichetta `pnj` / `npc`, o componente «Cervello» senza etichetta di nemico |
| Nemico | etichetta `ennemi` / `enemy` |
| Oggetto | entità con uno Sprite, senza nessuno dei ruoli sopra (forziere, decoro) |

Il giocatore si muove con le frecce, ZQSD, WASD o un controller, alla
velocità del suo «Controllo del giocatore». Un'«Animazione» lo anima; una
«Telecamera» principale lo segue.

### Platform {#jeu-de-plateforme}

Quando il progetto attiva la **gravità** (avvio progetti o **Gioco →
Impostazioni del gioco**) e il giocatore ha un «Corpo rigido» non statico, si
controlla come in un platform: le frecce regolano solo la sua corsa, la
gravità lo fa cadere e l'azione `jump` (Spazio, A) lo fa saltare. Nel suo
«Controllo del giocatore»:

- **Altezza del salto**: in pixel (72 per impostazione predefinita),
  qualunque sia la gravità;
- **Salti in aria**: 1 per un doppio salto, 0 per impostazione predefinita.

Il salto è indulgente, come nella maggior parte dei giochi del genere: parte
ancora un decimo di secondo dopo aver lasciato un bordo, e una pressione
appena prima di atterrare salta appena atterrato. Rilasciare il tasto durante
la salita dà un salto più corto. Il terreno è tutto ciò su cui poggia: muri
della mappa (livello delle collisioni) e altri corpi. Dare al giocatore un
«Attrito» nullo evita che resti attaccato ai muri.

L'animazione riproduce `jump` in salita e `fall` in caduta, se lo
spritesheet le ha (altrimenti `walk` o `idle`).

**Schiacciare un nemico**: il giocatore che ricade su un nemico dotato di
Salute gli toglie **Danno ricadendo su un nemico** punti (1 per impostazione
predefinita) e rimbalza, senza essere ferito dal suo danno da contatto. A 0,
il nemico lo ferisce come al solito. Il motore pubblica `health.stomp`
(giocatore, nemico).

I muri che la mappa segna come `traversable` sono piattaforme che si
attraversano dal basso (vedi [Muri, zone e
porte](#murs-zones-et-portes-tilemaped)).

### Piattaforme mobili {#plateformes-mobiles}

Il componente **Piattaforma mobile** fa andare e venire un'entità da sola,
senza script:

- **Percorso**: un poligono della mappa (i suoi vertici in ordine), o punti
  chiamati «Trajet 1», «Trajet 2»… (il campo vale allora «Trajet»), come la
  ronda delle IA. Parte dalla sua posizione e va al primo punto;
- senza percorso, **Distanza X** e **Distanza Y**: va dalla sua posizione a
  quella distanza, poi torna;
- **Velocità** in pixel al secondo, **Pausa** a ogni estremità;
- **Alla fine**: tornare per la stessa strada, ripartire dall'inizio,
  fermarsi o sparire;
- **Azioni alla fine del percorso**: eseguite una volta arrivata
  definitivamente (fermarsi, sparire); un nemico di tower defense vi fa
  perdere una vita.

Con un collider («Collider a scatola», senza «Corpo rigido» o con un corpo
statico), è un muro che si muove: il giocatore che ci sta sopra viene
trasportato, che vada di lato, salga o scenda. Le sue sotto-entità (la sua
immagine) la seguono. La [verifica del progetto](editeur.md#verifier-le-projet)
segnala un percorso introvabile nelle mappe.

### La demo «Hop Hop» {#la-demo-hop-hop}

Orvyx viene fornito con una demo di platform, nella cartella
`orvyx/examples/platformer` del pacchetto installato: tre livelli, un menu
del titolo, un HUD che conta le monete (`menus/hud.json`) e una schermata di
vittoria (`menus/victory.json`). C'è tutto quanto sopra: salto, assi
attraversabili, piattaforme mobili (tra cui un ascensore), spuntoni, vuoto,
bandiere di checkpoint, slime da schiacciare, monete e cuori. Aprila
nell'editor per vedere come è fatta, o copiala per partire da lei.

I suoi livelli sono descritti in testo, con i mattoni del modello
**Platform** (modulo `orvyx.core.platformer_template`): un carattere per
casella (`#` terreno, `=` asse, `^` spuntoni, `o` moneta, `E` slime,
`M` piattaforma mobile, `C` bandiera, `D` porta, `P` partenza). La stessa
funzione scrive il primo livello di un nuovo progetto Platform.

## Animazioni {#animations}

Il componente **Animazione** sceglie l'immagine mostrata di un'entità secondo
ciò che fa (`idle` ferma, `walk` in cammino, `attack` in attacco, `jump` e
`fall` in aria in un [platform](#jeu-de-plateforme), `death` riprodotta una
volta dal suo corpo quando muore, vedi [Morire](#mourir)) e la direzione in
cui guarda (`down`, `left`, `right`, `up`). Il giocatore e le entità guidate
dall'IA lo fanno da soli. Il suo **spritesheet** è:

- un file `.oanim`, fatto nel pannello **Animazioni** di SpritEd: taglio
  libero, fotogrammi e durata di ciascuno per direzione, in ciclo o no;
- oppure un'immagine tagliata in **colonne** × **righe** (una riga per
  direzione), con l'elenco delle colonne di ogni animazione e una cadenza in
  fotogrammi al secondo.

**Otto direzioni**: uno spritesheet può avere anche le diagonali
`down_left`, `down_right`, `up_left` e `up_right` (in «Direzioni delle
righe», ad esempio
`down,down_left,left,up_left,up,up_right,right,down_right`). In cammino, la
direzione viene allora dallo spostamento **sullo schermo**: la diagonale se
lo spritesheet ce l'ha, altrimenti la più vicina delle quattro. Da ferma,
l'immagine mantiene la direzione del suo ultimo passo.

## Telecamera {#camera}

La telecamera principale (componente **Telecamera** con «Telecamera
principale» spuntata, spesso posta sotto il giocatore) dà la vista del
gioco: il suo zoom, il suo colore di sfondo e il modo in cui segue il
giocatore:

| Impostazione | Effetto |
|---|---|
| Smorzamento dell'inseguimento (s) | la vista raggiunge il giocatore dolcemente: in quel tempo percorre circa due terzi della strada (0,15 s per impostazione predefinita; 0: resta attaccata al giocatore) |
| Larghezza e altezza della zona morta | rettangolo al centro della vista, in pixel del mondo, dove il giocatore si muove senza che la vista lo segua (0: nessuna); ScenEd lo disegna a puntini nella cornice della telecamera |
| Scossa quando il giocatore viene colpito (px) | la vista trema per un quarto di secondo a ogni colpo ricevuto (3 per impostazione predefinita; 0: mai) |
| Scorrimento automatico X e Y (px/s) | la vista avanza da sola a questa velocità, senza seguire nessuno, fino al bordo della mappa (sparatutto, vedi [Colpi e scorrimento](#tirs-et-defilement)); 0: segue la sua entità |
| Vista libera (frecce, bordi dello schermo) | la vista non segue nessuno: le frecce, lo stick e il mouse sul bordo della finestra la spostano (gioco di strategia, vedi [Strategia in tempo reale](#strategie-en-temps-reel)) |
| Velocità della vista libera | in pixel dello schermo al secondo (480 per impostazione predefinita); in vista libera, la **rotellina** ingrandisce e riduce attorno al punto sotto il mouse, dalla metà al doppio dello zoom impostato |
| Minimappa | una piccola mappa del mondo in alto a destra (gioco di strategia, vedi [Mappa e nebbia](#carte-et-brouillard)) |
| Nebbia di guerra | ciò che le unità e gli edifici del giocatore non vedono è nascosto (vedi [Mappa e nebbia](#carte-et-brouillard)) |

La vista non esce mai dalla mappa: al bordo si ferma, e riparte appena il
giocatore torna verso il centro. Una mappa più piccola della vista viene
centrata. All'arrivo da una porta e alla ripresa di una partita, la vista si
posiziona di colpo sul giocatore, mentre lo schermo è nero (vedi
[Transizioni di scena](#transitions-de-scene)).

L'azione `{"action": "camera_shake", "intensity": 6, "duration": 0.4}` fa
tremare la vista (`intensity` in pixel, 4 per impostazione predefinita;
`duration` in secondi, 0,3 per impostazione predefinita): un'esplosione, una
frana… Uno script può anche chiamare `self.engine.camera.shake(6, 0.4)`.

### Sfondo in parallasse {#fond-en-parallaxe}

Un'entità con un componente **Parallasse** è un livello d'immagine che scorre
più lentamente del mondo quando la telecamera si muove: un cielo fisso,
montagne lente, colline un po' più rapide. Il modello di progetto
**Platform** ne ha due: un cielo con nuvole e delle colline.

| Impostazione | Effetto |
|---|---|
| Immagine | l'immagine del livello (PNG, JPEG); la sua dimensione è moltiplicata per la scala del Transform |
| Scorrimento orizzontale / verticale | parte dello spostamento della telecamera che il livello segue: 0, resta fisso sullo schermo (un cielo); 0,5, va a metà velocità del mondo; 1, come il mondo; più di 1, più veloce (un primo piano) |
| Ripeti in orizzontale / in verticale | l'immagine si ripete per coprire tutta la vista, senza spazi tra due copie |
| Scostamento X / Y | sposta il livello rispetto alla posizione dell'entità |
| Deriva (px/s) | scorrimento continuo, anche quando la telecamera non si muove: nuvole che passano (la deriva si ferma quando il gioco è in pausa) |
| Profondità | ordine dei livelli: maggiore, più lontano |
| Davanti alla scena | il livello passa davanti ai personaggi (fogliame in primo piano); altrimenti è dietro la mappa |
| Opacità | da 0 a 1 |

**Posizionamento**: quando la vista mostra l'angolo in alto a sinistra del
livello, il livello d'immagine è dove l'entità è posata in ScenEd (l'angolo
in alto a sinistra dell'immagine sulla posizione dell'entità); poi scivola
con la telecamera secondo il suo fattore. ScenEd mostra i livelli nella
scena, come all'avvio del gioco quando la vista è centrata sulla scena;
spostare la vista li fa scivolare come nel gioco.

![Il cielo e le colline del modello Platform in ScenEd](images/parallaxe-scened.png)

## Comportamenti dei PNG e dei nemici {#comportements-des-pnj-et-des-ennemis}

Il componente **Cervello** (*Brain*) fa agire un'entità senza script. Si
sceglie il suo comportamento nell'ispettore:

| Comportamento | Cosa fa |
|---|---|
| Restare ferma | niente |
| Vagabondare | va verso un punto a caso della sua **zona di vagabondaggio** (un oggetto della mappa, nominato nel campo), altrimenti di un cerchio di **raggio di vagabondaggio** attorno alla sua postazione; si ferma **Pausa** secondi, ricomincia |
| Fare la ronda | segue il **percorso di ronda**: un poligono della mappa (i suoi vertici in ordine), o punti chiamati «Ronde 1», «Ronde 2»… (il campo vale allora «Ronde»); pausa a ogni punto |
| Avanti e indietro | cammina dritta davanti a sé (verso destra, o verso sinistra se guarda a sinistra) e fa dietrofront contro un muro, un'altra entità o, in un platform, sul bordo del vuoto |
| Inseguire il giocatore | quando lo vede (a meno della **Portata visiva**, senza muri tra loro), corre verso di lui; rinuncia quando è oltre **Rinuncia oltre** |
| Fuggire dal giocatore | quando lo vede, fugge fino a **Rinuncia oltre** |
| Tornare alla postazione | torna alla sua posizione di partenza e ci resta |

**A riposo** dice cosa fa un'entità che insegue o fugge quando il giocatore
non è in vista: restare ferma, vagabondare, fare la ronda, andare avanti e
indietro o tornare alla postazione. Cammina a **Velocità** e corre a
**Velocità di corsa** (pixel al secondo). **Specchia verso sinistra** gira la
sua immagine quando va verso sinistra (immagine disegnata rivolta a destra).

I muri vengono aggirati in due modi:

- **Ricerca del percorso**: quando un muro taglia la linea retta verso il suo
  obiettivo (il giocatore che insegue, la sua postazione, il punto successivo
  della ronda o del vagabondaggio), l'entità calcola un percorso che lo
  aggira (un A\* su una griglia ricavata dai muri delle mappe). **Casella di
  ricerca del percorso** regola la dimensione delle caselle (8 pixel per
  impostazione predefinita): più piccola, l'entità passa in corridoi più
  stretti, ma il calcolo è più lungo; 0 la disattiva. Una casella è libera
  solo se il collider dell'entità ci sta senza toccare un muro. Il percorso
  viene ricalcolato quando il giocatore si allontana di più di due caselle
  dall'obiettivo.
- **Schivata**: a ogni passo, l'entità guarda davanti a sé e prende la
  direzione libera più vicina a quella che voleva. È così che passa accanto
  alle altre entità, ed è ciò che fa quando non esiste alcun percorso (il
  giocatore è rinchiuso, ad esempio).

Con un «Corpo rigido» e un collider, la fisica la ferma anche contro i muri,
come il giocatore. Durante un dialogo con lei, si ferma.

**In un platform** (gravità del progetto, «Corpo rigido» non statico),
l'entità cade e resta a terra: mira solo alla posizione orizzontale del suo
obiettivo (il giocatore, la sua postazione, un punto della ronda), senza
ricerca del percorso, e si ferma contro un muro. **Dietrofront sul bordo del
vuoto** (spuntato per impostazione predefinita) la ferma sul bordo di una
piattaforma invece di lasciarla cadere; «Avanti e indietro» vi fa
dietrofront, come i nemici che percorrono una piattaforma.

Per vedere cosa pensa ogni IA, avvia il gioco con la variabile d'ambiente
`ORVYX_DEBUG=ai`: il suo stato è scritto sopra di lei e il percorso che segue
è tracciato a puntini blu.

Nella demo, il lupo della foresta («Tanière du loup») vagabonda, insegue
l'eroe che si avvicina e rinuncia quando si allontana.

### Stati e transizioni {#etats-et-transitions}

Un Cervello può anche passare da un comportamento all'altro: è una
**macchina a stati**, che si disegna nel pannello **Stati dell'IA** di ScenEd
(sotto la vista, quando l'entità scelta ha un Cervello; **Vista → Stati
dell'IA** lo riapre). Il grafo è quello di [LogicEd](editeur.md#logiced): un
nodo per stato, le sue azioni di entrata e di uscita in nodi sotto di esso,
le sue transizioni come collegamenti (rotellina: zoom; tasto centrale o
++space++: sposta la vista).

- **＋ Stato** aggiunge uno stato; ognuno ha un **nome** e un
  **comportamento** (quelli della tabella sopra). Le sue impostazioni
  (velocità, portata visiva, percorso di ronda…) sono quelle del componente
  finché le si lascia vuote. **Guarda il giocatore**: fermo, si gira verso il
  giocatore che vede.
- Lo stato segnato ▶ è quello di partenza (pulsante ▶: lo stato scelto lo
  diventa).
- Una **transizione** porta da uno stato a un altro quando la sua condizione
  è vera: trascinare il **+** di uno stato sull'ingresso di un altro la crea,
  oppure **＋** sotto l'elenco delle transizioni; trascinare l'uscita di una
  transizione («→ Halte») su un altro stato la reindirizza; un clic su un
  collegamento la sceglie. La condizione si sceglie da un elenco: il
  giocatore è vicino o lontano (pixel), in vista, la vita dell'entità scende
  sotto una percentuale, un tempo passato nello stato (secondi), un evento
  pubblicato (ad esempio `dialog.ended`, la fine di un dialogo con lei), una
  variabile del gioco o del personaggio… Le transizioni vengono provate
  nell'ordine dell'elenco.
- **All'entrata** e **All'uscita**: azioni (le stesse delle zone e dei
  dialoghi, vedi [Azioni senza script](#actions-sans-script)), ad esempio
  riprodurre un suono o cambiare una variabile. Si concatenano in nodi sotto
  lo stato; un clic su una la sceglie nell'elenco, dove si regola.

Uno stato che nessuna transizione raggiunge ha un bordo giallo ed è segnalato
sopra il grafo. Tutto si annulla (++ctrl+z++).

**Vista → Mostra lo stato delle IA in gioco**: il gioco avviato dall'editor
scrive sopra ogni entità lo stato in cui si trova (o, senza stati, ciò che
fa).

Nella demo, la **guardia del ponte** resta alla sua postazione finché non si
ha il permesso dell'anziano; una volta spostata, fa la ronda sulla strada del
villaggio (punti «Ronde du garde 1», «2», «3» della mappa), si ferma e si
gira verso l'eroe che si avvicina — si può parlarle — poi riprende la ronda
quando l'eroe si allontana. I suoi tre stati:

| Stato | Comportamento | Transizione |
|---|---|---|
| ▶ Au poste (in postazione) | Restare fermo, guardare il giocatore | verso Ronde quando la sua variabile `ecarte` è vera |
| Ronde (ronda) | Fare la ronda («Ronde du garde») | verso Halte quando il giocatore è a meno di 40 px |
| Halte (alt) | Restare fermo, guardare il giocatore | verso Ronde quando il giocatore è a più di 56 px |

Nel file della scena, sono le proprietà `states` e `start` del componente:

```json
{"start": "Ronde", "states": [
  {"name": "Ronde", "behaviour": "patrol", "path": "Ronde du garde",
   "transitions": [{"to": "Halte", "when": {"check": "player_near", "distance": 40}}]},
  {"name": "Halte", "behaviour": "idle", "look": true,
   "enter": [{"action": "sound", "path": "assets/sounds/halte.wav"}],
   "transitions": [{"to": "Ronde", "when": {"check": "player_far", "distance": 56}}]}]}
```

## Vita e danni {#vie-et-degats}

Un'entità ha vita con il componente **Salute** (`Health`: vita attuale e
massima; la barra del giocatore è in alto a sinistra dello schermo). Ne perde
al contatto con un'entità che ha il componente **Danno da contatto**
(`Damage`):

| Impostazione | Predefinito | Effetto |
|---|---|---|
| Danno (`amount`) | 1 | punti vita tolti a ogni colpo |
| Ferisce (`target`) | il giocatore | `player`, `enemies` (entità con l'etichetta `ennemi`) o `all` |
| Portata (`reach`) | 10 px | distanza massima tra i due collider |
| Ricarica (`cooldown`) | 1 s | al massimo un colpo per ricarica, per ogni vittima |
| Contraccolpo (`knockback`) | 140 px/s | la vittima viene respinta (le serve un `RigidBody`); i muri la fermano |

Dopo un colpo, la vittima è **invulnerabile** per un breve momento
(impostazione «Invulnerabile dopo un colpo» della sua Salute, 0,6 s per
impostazione predefinita) e **lampeggia** («Lampeggia quando colpito»). A 0,
è morta: non riceve più colpi e non ferisce più nessuno.

Senza componente: le azioni `damage` e `heal` (vedi [Azioni senza
script](#actions-sans-script)), ad esempio una sorgente che cura nella
proprietà `action` di una zona:

```json
[{"action": "heal"}, {"action": "sound", "path": "assets/sounds/confirm.wav"}]
```

### Attaccare {#attaquer}

Il componente **Attacco** (`Attack`) colpisce un riquadro davanti all'entità,
nella direzione in cui guarda: **Portata davanti** (14 px per impostazione
predefinita) per **Larghezza** (16 px), a partire dal bordo del suo collider.
Il giocatore attacca con **J** o **C** sulla tastiera, il pulsante **X** del
controller (azione di input `attack`); non durante un dialogo. Ogni bersaglio
colpito (impostazione **Ferisce**: i nemici per impostazione predefinita)
perde **Danno** punti e indietreggia; una raffica di particelle (**Effetto**,
scintille per impostazione predefinita) segna il colpo. **Ricarica** (0,4 s)
separa due attacchi. Se l'Animazione dell'entità ha dei **Fotogrammi di
attacco**, vengono riprodotti durante il colpo.

Per un picchiaduro (beat'em up), qualche impostazione in più:

- **Stordisce per** (0,2 s): il bersaglio colpito non si muove né attacca, e
  riproduce i suoi **Fotogrammi stordito** se ne ha;
- **Caricamento**: il colpo parte dopo questo tempo (i fotogrammi di attacco
  sono già in riproduzione); un colpo ricevuto nel frattempo lo annulla.
  Utile perché si vedano arrivare i colpi di un nemico;
- **Colpi in una combo**: attacchi concatenati senza aspettare formano una
  combo (2º colpo, 3º colpo: **Fotogrammi del 2º colpo**, **del 3º colpo**).
  I primi colpi respingono appena, perché il bersaglio resti a portata;
  l'ultimo aggiunge **Danno extra dell'ultimo colpo** e respinge il doppio;
- **Tremolio della telecamera all'impatto**: la telecamera trema di questi
  pixel quando il colpo va a segno.

Un'entità **Imperturbabile** (impostazione della sua Salute, per un boss) non
viene né stordita né interrotta nel caricamento dai colpi, e indietreggia
appena: bisogna parare i suoi colpi (la guardia) invece di impedirli.

**Un nemico che colpisce**: dagli un Attacco che ferisce il giocatore e un
Cervello che lo insegue. Invece di corrergli addosso, si mette accanto a lui,
alla sua altezza, lo guarda e colpisce alla fine di ogni ricarica. L'azione
**Attacca** (`attack`) fa colpire un'entità da uno stato del Cervello o da un
grafo.

**La guardia**: spunta **Può mettersi in guardia** nel Controllo del
giocatore. Tenendo premuto **V**, **H** o il pulsante **RB** (azione di input
`guard`), si ferma (**Fotogrammi della guardia**) e i colpi che arrivano da
davanti non lo feriscono: indietreggia solo un po'.

**Solo sinistra o destra**: un'entità il cui spritesheet ha solo le
direzioni `right,left` (o il cui Cervello capovolge l'immagine) guarda solo
di lato; salire o scendere non la gira. È il caso dei personaggi di un
picchiaduro, che si muovono su un terreno visto di sbieco.

### Morire {#mourir}

A 0, l'entità è morta: non riceve più colpi e non ferisce più. Ciò che regola
la sua Salute:

- **Effetto alla morte**: una raffica di particelle (polvere per
  impostazione predefinita);
- **Azioni alla morte**: [azioni](#actions-sans-script) (`"self"`: l'entità
  morta), ad esempio contare i lupi scacciati:
  `{"action": "add", "var": "loups_chasses"}`;
- **Scompare alla morte** (spuntato per impostazione predefinita): lascia il
  gioco; torna quando si ricarica la scena.
- **Immagine dei resti**: un'immagine lasciata al suo posto, posata come il
  suo Sprite (stessa scala, stessi piedi): la rovina di un edificio
  distrutto. Falla della stessa larghezza e con la stessa base dell'immagine
  dell'edificio: SpritEd la fa per te (Immagine → **Crea rovine…**);
- **I resti restano (s)** (4 per impostazione predefinita): la durata di
  questi resti. Senza immagine dei resti, se la sua
  [Animazione](#animations) ha dei **Fotogrammi della morte**, resta il suo
  corpo: riproduce la morte una sola volta (l'ultimo fotogramma resta,
  sdraiato ad esempio). In entrambi i casi, svaniscono durante l'ultimo
  secondo. L'entità, invece, ha già lasciato il gioco: corpi e rovine non si
  selezionano, non bloccano il passaggio, e la nebbia li nasconde come
  l'entità che erano. 0: non resta nulla.

Se il suo Cervello ha uno stato chiamato «Mort» (o «dead»), vi passa invece di
sparire. Il giocatore invece resta: si apre il [menu di sconfitta](#menus).

Anche uno script lo usa: `engine.health.hit(entità, 2)`,
`engine.health.heal(entità)`, `engine.health.attack(entità)`,
`engine.remove_entity(entità)`. Il motore pubblica `health.hit` (entità,
punti persi, origine), `health.healed` (entità, punti restituiti),
`health.dead` (entità, origine), `health.attack` (attaccante, entità colpite)
ed `entity.removed` (entità). La condizione `{"check": "health_below",
"percent": 30}` legge questa vita: un lupo ferito può passare a uno stato
«Fuite» (fuga) del suo Cervello.

### Effetti {#effets}

Un **effetto** dura qualche secondo su un'entità (il giocatore, un nemico):

| Effetto | Cosa fa | Forza predefinita |
|---|---|---|
| `slow` (rallentato) | velocità moltiplicata per 1 − forza | 0,5 |
| `haste` (fretta) | velocità moltiplicata per 1 + forza | 0,5 |
| `poison` (veleno) | perde «forza» punti vita al secondo | 1 |
| `regen` (rigenerazione) | recupera «forza» punti vita al secondo | 1 |
| `stun` (stordito) | non si muove né attacca | — |

La velocità conta per il giocatore, i personaggi e i nemici, quelli che
seguono un percorso (un tower defense) e i veicoli. Il veleno non rende
invulnerabili e può uccidere. Un effetto ripreso viene prolungato (vincono la
durata più lunga e la forza maggiore). Un boss **imperturbabile** non viene
stordito. L'entità prende una tinta (blu rallentata, verde avvelenata…), poi
ritrova la sua.

Un effetto si dà:

- **ferendo**: il componente **Effetto inflitto** (`Afflict`: effetto,
  durata, forza — 0 per quella predefinita —, probabilità da 0 a 1) lo dà a
  chi l'entità ferisce, al contatto (Danno da contatto), con i suoi colpi
  (Attacco) o i suoi proiettili (Tiratore). Un ragno avvelena, una torre di
  gelo rallenta, un martello stordisce;
- con l'azione **`effect`** (`{"action": "effect", "kind": "haste",
  "duration": 5}`, sul giocatore per impostazione predefinita, `entity` per
  un'altra): una pozione di velocità, una sorgente che rigenera. **`cure`**
  toglie un effetto (`kind`), o tutti: un antidoto;
- con uno script: `engine.effects.apply(entità, "poison", 3)`,
  `engine.effects.cure(entità)`, `engine.effects.has(entità, "slow")`.

Il test `{"check": "has_effect", "kind": "poison"}` dice se il giocatore (o
`entity`) ha l'effetto; senza `kind`, se ne ha uno. Il motore pubblica
`effect.started` ed `effect.ended` (entità, effetto). Gli effetti sconosciuti
in un'azione sono segnalati dalla [verifica del
progetto](editeur.md#verifier-le-projet).

### Punteggio e migliori punteggi {#score-et-meilleurs-scores}

Il **punteggio** è la variabile di partita `score` (`{score}` in un HUD):

- un'entità sconfitta frutta i **Punti** della sua Salute (0 per
  impostazione predefinita; il giocatore non frutta nulla);
- l'azione `score` ne aggiunge (`{"action": "score", "points": 50}`, o ne
  toglie con un numero negativo, senza scendere sotto 0); funziona anche
  `add` sulla variabile;
- uno script: `engine.score.add(50)`.

La **classifica dei migliori punteggi** conserva i 10 migliori, con la data,
in `scores.json`, nella cartella del giocatore (accanto alle sue
[impostazioni](#menus)): sopravvive a una nuova partita e al riavvio del
gioco. Il punteggio vi entra da solo quando si apre il menu `defeat` o
`victory` (se il gioco ha una variabile `score`), oppure con l'azione
`record_score` (`board`: una classifica per modalità di gioco, `main` per
impostazione predefinita). Una stessa partita entra una sola volta.

Variabili tenute aggiornate, per l'HUD e i menu:

- `meilleur_score`: il migliore della classifica, o il punteggio in corso
  appena lo supera (l'«HI-SCORE» dei giochi arcade);
- `nouveau_record`: vero se l'ultimo punteggio registrato batte la
  classifica (test `new_record`);
- `classement`: il suo posto in classifica (0: non è entrato).

Il menu di sconfitta del motore mostra il punteggio e un nuovo record quando
c'è. Il menu `scores` mostra la classifica (l'ultimo punteggio registrato a
colori); il menu del titolo del motore vi porta con «Migliori punteggi» appena
non è vuota (test `has_scores`). Uno script legge la classifica con
`engine.score.table()` e `engine.score.best()`, e la svuota con
`engine.score.clear()`. Il motore pubblica `score.changed` (punteggio) e
`score.recorded` (punteggio, posto, classifica).

### Arene e ondate di nemici {#arenes-et-vagues-dennemis}

In un picchiaduro, il giocatore avanza finché una banda lo ferma: lo schermo
si blocca, i nemici arrivano a ondate, e si riparte quando sono tutti a
terra. Per farlo senza script:

1. Nella mappa, traccia una zona con la proprietà `arene` (o `arena`)
   spuntata: l'**arena**. Facoltativo: la proprietà `fin` (o `on_clear`),
   azioni in JSON da eseguire quando si apre (una freccia «GO», un suono,
   una variabile).
2. Dai ai nemici dell'arena il componente **Ondata di nemici** (`Wave`):
   **Zona dell'arena** (il suo nome), **Ondata** (1, 2, 3…), **Ritardo dopo
   l'inizio dell'ondata**, e da dove **Arriva**: al suo posto, o dal bordo
   sinistro o destro dello schermo (alla sua altezza).

Questi nemici non entrano nel gioco al caricamento della scena. Quando il
giocatore entra nell'arena (e la vista ci sta tutta, perché la telecamera non
salti), questa si chiude: la telecamera non esce più dall'arena, muri
invisibili trattengono tutti tra i suoi bordi, e arriva la prima ondata.
Quando i suoi nemici sono tutti sconfitti, arriva l'ondata successiva; dopo
l'ultima, l'arena si apre. I nemici sconfitti definitivamente non tornano:
un'arena svuotata non si chiude più. Eventi: `arena.started`, `wave.started`
(arena, numero), `wave.spawned` (entità), `arena.cleared`. La [verifica del
progetto](editeur.md#verifier-le-projet) segnala un'arena introvabile.

Per la **vita di un boss**, aggiungi all'HUD (`menus/hud.json`) un elemento
`bar` che porta il suo nome: compare solo con lui (vedi [Menu
propri](#menus-a-soi)). Per un **punteggio**, bastano le azioni alla morte
di un nemico: `{"action": "add", "var": "score", "value": 100}`, e `{score}`
in un testo dell'HUD.

Le immagini delle entità sono ordinate per profondità: quella più in basso
sullo schermo passa davanti. Un'immagine **A terra** (impostazione dello
Sprite: una lastra, un tappeto, una pozzanghera) è disegnata sotto tutte le
altre, appena sopra la mappa.

Uno script può anche far entrare un'entità durante la partita:
`engine.add_entity(entità)` (rinforzi, un proiettile). Viene gestita come
quelle della scena: immagine e animazione, corpo, Cervello, vita, danni,
attacco, sparo, oggetto da raccogliere, piattaforma mobile, grafo, script,
particelle.

### La demo «Baston !» {#la-demo-baston}

Orvyx viene fornito con una demo di picchiaduro, nella cartella
`orvyx/examples/brawler` del pacchetto installato: una strada, tre arene con
le loro ondate, tre tipi di nemici e un boss. Tutto è fatto con i componenti
del motore, senza script:

- l'eroe: Controllo del giocatore con la guardia, Attacco in combo di tre
  colpi, Salute, una telecamera che lo segue;
- il **Voyou** (teppista) carica i suoi colpi (lo si può interrompere); il
  **Rapide** (veloce) ha un Cervello a due stati: indietreggia quando viene
  colpito (`health.hit`), poi torna (timer); il **Boss** è imperturbabile e
  passa in «Furie» (furia) sotto metà vita (`health_below`), più veloce,
  facendo tremare lo schermo;
- le arene e le ondate (componente Ondata di nemici), il punteggio (azioni
  alla morte), «GO →» quando un'arena si apre (una variabile, e la
  condizione `if` di un testo dell'HUD), la vita del boss nell'HUD (elemento
  `bar`).

Le sue immagini sono disegnate dallo strumento `tools/examples/brawler.py`
del repository, che scrive anche la mappa e la scena.

### Modelli di entità e generatori {#modeles-dentites-et-generateurs}

Un **modello di entità** è un'entità riutilizzabile, salvata da sola in un
file `prefabs/<nome>.entity`, con i suoi componenti e le sue sotto-entità. In
ScenEd, clic destro su un'entità della gerarchia → **Salva come modello di
entità…**. Un modello trascinato dal pannello Progetto nella vista (o con un
doppio clic) vi posa una copia: un'entità normale, che poi non segue più il
modello.

Durante il gioco, si fanno comparire copie di un modello:

- con l'azione `spawn`: `{"action": "spawn", "prefab": "prefabs/gobelin.entity", "at": "Porte"}`
  (su un oggetto della mappa o un'entità, `self` per impostazione
  predefinita, spostata di `x` e `y`);
- con un **Generatore** (`Spawner`), posato dove devono comparire le copie:

| Impostazione | Effetto |
|---|---|
| Modello di entità | il modello da copiare |
| Parte | **con la scena**, **quando è sullo schermo**, o **solo con l'azione `spawner`** |
| Ondata | 0: parte secondo «Parte»; 1, 2, 3…: parte con quell'ondata (vedi [Tower defense](#tower-defense)) |
| Quanti | numero di copie (0: senza fine) |
| Tempo tra due, il primo dopo | la cadenza, e il ritardo prima della prima copia |
| Al massimo insieme | il generatore aspetta che una copia se ne vada prima di farne un'altra (0: senza limite) |
| Dispersione casuale | le copie compaiono fino a questo numero di pixel da lui |
| Azioni quando tutti se ne sono andati | quando ha fatto comparire tutto e tutte le sue copie hanno lasciato il gioco (sconfitte, raccolte…): aprire una porta, avviare l'ondata successiva |

Una copia ha tutto ciò che ha il modello: un nemico con una **Piattaforma
mobile** su un percorso lo segue dal generatore, un Tiratore spara, uno
script parte. Le copie non vengono salvate nella scena. Eventi:
`entity.spawned` (copia, generatore), `spawner.done` (generatore). Uno
script: `self.engine.spawns.spawn("prefabs/gobelin.entity", x, y)`.

### Tower defense {#tower-defense}

I mattoni di un tower defense, senza script:

- **i nemici**: un modello di entità con una Piattaforma mobile sul percorso
  della mappa (**Alla fine: Sparire**, **Azioni alla fine del percorso**:
  `{"action": "add", "var": "vies", "value": -1}`), una Salute e, in **Alla
  morte**, la taglia: `{"action": "add", "var": "argent", "value": 5}`;
- **le ondate**: Generatori all'inizio del percorso, con un numero di
  **Ondata**. L'ondata 1 parte con la scena; quando tutti i generatori di
  un'ondata hanno finito, parte la successiva, dopo il ritardo dei suoi
  generatori (il tempo di costruire). L'azione `wave` fa partire subito la
  prossima: una bandiera **Cliccabile** (`Clickable`, **Azioni al clic**)
  permette al giocatore di chiamare un'ondata in anticipo. Le variabili
  `vague` e `vagues` si mostrano nell'HUD; `spawner.waves_done` viene
  pubblicato dopo l'ultima;
- **le torri**: un modello di entità con un componente **Torre** (`Tower`:
  **Prezzo**, **Si potenzia in** un altro modello, **Rivenduta** per una
  parte di ciò che è costata) e un **Tiratore** con una **Portata** e un
  **Bersaglio**;
- **le postazioni**: un'entità con una **Postazione per torre**
  (`BuildSpot`, fino a quattro torri proposte). Un clic sopra apre il menu
  `build` (il gioco è in pausa): le torri e il loro prezzo; su una torre
  costruita, **Potenzia** o **Vendi**. Il denaro è quello dell'inventario:
  senza denaro sufficiente, viene rifiutato;
- **la sconfitta**: nelle azioni alla fine del percorso, dopo la vita persa,
  `{"if": {"if": "vies", "le": 0}, "then": {"action": "open_menu", "menu": "defeat"}}`.

Un clic sinistro su un'entità **Cliccabile** esegue le sue azioni; la zona
cliccabile è il suo collider, altrimenti un quadrato di **Dimensione
cliccabile** pixel.

Il modello **Tower defense** (modulo `orvyx.core.td_template`,
`orvyx init --template tower-defense`) descrive il livello in testo, un
carattere per casella di 16 px: `S` partenza della strada, `1`–`9` i suoi
punti di passaggio in ordine (in linea retta dall'uno all'altro), `E` la
base alla fine, `o` una postazione per torre, `T` un albero, `F` la bandiera
dell'ondata successiva. I nemici e le torri sono modelli di entità
(`prefabs/gobelin.entity`, `prefabs/archer.entity`…): modificane uno, e
cambiano tutte le sue copie. Sono proposte tre torri: l'arciere, il cannone
(lento, ma forte) e il gelo, che [rallenta](#effets) i nemici colpiti. Le
vite e il denaro iniziali sono nel grafo `logic/partie.graph` (sulla Base),
rilanciato a ogni caricamento della scena; il menu `victory` si apre quando
l'ultima ondata è finita (test `waves_done`).

### La demo «Les Remparts» {#la-demo-les-remparts}

Orvyx viene fornito con una demo di tower defense, nella cartella
`orvyx/examples/tower_defense` del pacchetto installato: due mappe fatte con
il modello Tower defense, senza script.

- **Le gué** (il guado): una strada a S, quattro ondate; quando l'ultima è
  finita, la mappa successiva (`goto` nelle azioni dei generatori
  dell'ultima ondata, con il test `waves_done`);
- **La passe** (il passo): una lunga strada a spirale, cinque ondate più
  fitte, poi il menu di vittoria.

I testi dell'HUD (`hud.status`: vite, oro, ondata) e della vittoria sono
tradotti in francese e in inglese. La demo è scritta dallo strumento
`tools/examples/tower_defense.py` del repository; un giocatore automatico la
finisce nei test (`tests/test_demo_tower_defense.py`).

### Spari e scorrimento {#tirs-et-defilement}

Per uno **sparatutto** (o torrette, un boss che innaffia lo schermo), il
componente **Tiratore** (`Shooter`) fa lanciare proiettili a un'entità:

| Impostazione | Effetto |
|---|---|
| Spara | **da solo, quando è sullo schermo** (un nemico), **finché si tiene premuto il tasto di attacco** (il giocatore: J, C, pulsante X), o **solo con l'azione `fire`** |
| Ferisce | il giocatore, i nemici o tutti (come il danno da contatto); mai il tiratore |
| Danno | punti vita tolti per proiettile |
| Immagine, colore, dimensione | l'immagine del proiettile, disegnata verso destra e ruotata nella sua direzione; senza immagine, un quadrato di questo colore; la dimensione è il suo diametro di collisione |
| Velocità, direzione (°) | 0: verso destra, 90: verso l'alto, 180: verso sinistra |
| Mira al bersaglio | spara verso il suo bersaglio invece che nella direzione |
| Portata | 0: mira ovunque; altrimenti, solo i bersagli a meno di questa distanza dalla bocca da fuoco, e un tiratore «da solo» spara solo quando uno di essi è lì (una torre) |
| Bersaglio | il più vicino, il più avanzato sul suo percorso (di Piattaforma mobile), il meno avanzato, il più debole o il più forte |
| Proiettili per sparo, angolo tra i proiettili | una salva a ventaglio, centrata sulla direzione |
| Ruota a ogni sparo (°) | la direzione ruota da uno sparo all'altro: spirali |
| Tempo tra due spari, primo sparo dopo | la cadenza, e il ritardo prima del primo sparo |
| Origine dello sparo X e Y | spostamento della bocca da fuoco rispetto all'entità |
| Raggio del danno ad area | all'impatto, anche i bersagli entro questo raggio vengono feriti (un masso di catapulta); 0: solo il bersaglio |
| Danno agli edifici (×) | il danno a un'entità che ha un Edificio è moltiplicato per questo (4: una macchina d'assedio) |
| Durata, fermato dai muri, effetto all'impatto, suono | — |

Un proiettile scompare quando colpisce un'entità che ferisce, fuori dalla
vista, contro un muro o alla fine della sua durata. Non sono entità: se ne
possono avere centinaia. Eventi: `projectile.fired` (tiratore, numero),
`projectile.hit` (entità colpita, tiratore). Uno script può lanciarne uno da
sé: `self.engine.projectiles.shoot(x, y, vx, vy, target="player")`.

Lo **scorrimento** si regola sulla telecamera principale (posata da sola
nella scena, non sotto il giocatore): **Scorrimento automatico X** (o Y per
uno scorrimento verticale), in pixel al secondo. La vista avanza fino al
bordo della mappa, poi pubblica `camera.scroll_end`. L'azione `scroll` lo
regola in gioco: `{"action": "scroll", "x": 0}` lo ferma davanti a un boss.

Sul giocatore, **Resta nello schermo** (Controllo del giocatore): viene
trascinato dallo scorrimento e non esce dalla vista; le frecce lo spostano
nello schermo. Dai al suo Rigid Body una gravità di 0 (o disattiva la
gravità del progetto).

I nemici si posano lungo il livello con una **Piattaforma mobile** (`Mover`)
con **Aspetta di essere sullo schermo** spuntato: partono solo quando la
vista li raggiunge. **Alla fine: Sparire** li toglie dal gioco alla fine del
tragitto (un'astronave che attraversa lo schermo). Un nemico con un Tiratore
«da solo» spara solo quando è sullo schermo.

Per i **potenziamenti**, un oggetto da raccogliere (Pickup) le cui azioni
cambiano lo sparo: `{"action": "shooter", "count": 3, "spread": 15}`. Per un
**boss**, combina una Salute imperturbabile, un Tiratore che ruota, una
Piattaforma mobile che ricomincia dall'inizio e, nelle sue azioni alla
morte, `open_menu` verso il tuo menu di vittoria.

Sulla telecamera, le **Azioni alla fine dello scorrimento**
(`on_scroll_end`) vengono eseguite quando la vista arriva alla fine della
mappa: passare al livello successivo (`wait` poi `goto`), far entrare un
boss…

Il modello **Sparatutto** (modulo `orvyx.core.shmup_template`,
`orvyx init --template shmup`) descrive i livelli in testo, un carattere per
casella di 16 px: `#` roccia (un muro che ferisce al contatto), `P`
partenza, `d` drone che attraversa lo schermo, `z` caccia a zigzag (punti
«Fighter N path 1», «… 2»… sulla mappa), `t` torretta che mira, `u`
potenziamento dello sparo, `h` cuore, `B` boss. Ogni nemico sconfitto
aggiunge punti alla variabile `score`. Lo zoom della telecamera è scelto
perché la vista sia alta circa 180 pixel. Scegli il rendering «Pixel art»
alla creazione del progetto.

### La demo «Escadrille» {#la-demo-escadrille}

Orvyx viene fornito con una demo di sparatutto, nella cartella
`orvyx/examples/shmup` del pacchetto installato: due livelli a scorrimento,
fatti con il modello Sparatutto, senza script:

- l'astronave: Controllo del giocatore «Resta nello schermo», Tiratore sul
  tasto di attacco (conservato da un livello all'altro, come la vita),
  Salute;
- i **droni** attraversano lo schermo sparando dritto, i **caccia** seguono
  uno zigzag della mappa e mirano, le **torrette** mirano da terra; tutti
  aspettano che la vista li raggiunga;
- il **potenziamento** dà tre spari a ventaglio (azione `shooter`);
- alla fine del primo livello, la telecamera passa al secondo (azioni alla
  fine dello scorrimento); alla fine del secondo, il **boss** sale e scende
  sparando a spirale; sconfitto, apre il menu di vittoria (punteggio).

La demo è scritta dallo strumento `tools/examples/shmup.py` del repository.

### Corse viste dall'alto {#course-vue-de-dessus}

Sul giocatore, il **Movimento** «Veicolo» (Controllo del giocatore,
`steering`) lo guida come un'auto: su accelera, giù frena poi va in
retromarcia, sinistra e destra sterzano; da fermo, il volante non fa nulla,
e in retromarcia si inverte. La sua immagine guarda a destra e ruota con lui
(la rotazione del Transform è la sua direzione di marcia). Le impostazioni:

| Campo | Ruolo |
|---|---|
| Velocità | velocità massima su strada (pixel al secondo) |
| Accelerazione del veicolo | pixel al secondo²; il freno è 2,5 volte più forte |
| Sterzata del veicolo | gradi al secondo, a piena velocità |
| Aderenza del veicolo | da 0 a 1: a 1, va dove guarda; più basso, sbanda |

Con un corpo fisico (RigidBody e collider), i muri lo fermano e gli tolgono
velocità; senza, li attraversa. Un collider rotondo segue meglio un veicolo
che sterza.

Il **terreno** conta: le tile dipinte con una **superficie** (vedi
[Superfici](editeur.md#surfaces)) moltiplicano la sua velocità massima
(erba, fango: rallenta dolcemente fino al nuovo limite) e tolgono aderenza e
risposta dell'acceleratore (ghiaccio). In uno script,
`engine.world.surface_at(x, y)` restituisce la superficie di un punto. La
guida in sé è in `orvyx.runtime.vehicle` (`Vehicle`), senza pyglet.

### Giri di pista {#tours-de-piste}

Una gara si traccia con le **Porte di gara** (componente `RaceGate`): un
rettangolo (larghezza × altezza) centrato sull'entità e ruotato con essa.
Quella di **ordine 0** è la linea di partenza e di arrivo (una scacchiera in
ScenEd); le altre (1, 2, 3…, numerate in ScenEd) si attraversano in ordine,
i buchi nella sequenza non danno fastidio. Un giro conta quando il pilota
ripassa la linea dopo averle attraversate tutte: tagliare la pista o farla
al contrario non conta. Attraversare significa entrare nel rettangolo: fai
porte abbastanza larghe da coprire la pista, e posiziona la partenza appena
prima della linea.

Un componente **Gara** (`Race`, uno solo per scena, sulla linea ad esempio)
regola il numero di **giri**, la **partenza** (con la scena, o con l'azione
`race`) e azioni **a ogni giro** e **all'arrivo** del giocatore (aprire un
menu di vittoria, passare alla gara successiva…). Per l'HUD, le variabili di
partita `tour`, `tours`, `chrono` (tempo di gara, `1:05.32`), `chrono_tour`
(giro in corso) e `meilleur_tour` (`-` prima del primo) seguono il
giocatore. Il test `race_finished` dice se ha tagliato il traguardo.

Prima della partenza, un **conto alla rovescia** (`countdown` della Gara, 3
secondi per impostazione predefinita, 0 per nessuno) lascia i piloti sulla
griglia; la variabile `depart` vale `3`, `2`, `1`, poi «Partez !» («Via!»)
per un secondo, e resta vuota il resto del tempo: basta un testo dell'HUD
che la mostri in grande. `place` e `coureurs` danno la posizione del
giocatore e il numero di piloti.

Gli **avversari** sono entità con un **Pilota** (`RaceDriver`): guidano
come il giocatore (velocità, accelerazione, sterzata, aderenza, stesse
superfici) e mirano al centro della porta successiva. Aggiungi porte nelle
curve perché seguano la pista invece di tagliare per l'erba. **Prudenza
nelle curve** (da 0 a 1): quanto alzano il piede quando la curva è stretta.
Bloccati contro un muro, fanno retromarcia per liberarsi; arrivati, si
fermano per inerzia. Dai loro un corpo fisico (RigidBody e collider rotondo)
perché urtino i muri e gli altri piloti.

In uno script, `engine.race` tiene i piloti (`racer(entità)`: giro, tempi
dei giri, giro migliore), `standings()` (la classifica) e
`place_of(entità)`; `join(entità)` fa correre un'altra entità. Pubblica
`race.countdown` (secondi rimanenti), `race.started`, `race.checkpoint`
(entità, ordine), `race.lap` (entità, giro, tempo) e `race.finished`
(entità, tempo, posizione).

Il modello **Corse** (modulo `orvyx.core.race_template`,
`orvyx init --template racing`) descrive il circuito in testo, un carattere
per casella di 16 px: `#` strada, `.` erba, `:` sabbia, `~` fango, `i`
ghiaccio (superfici delle tile), `W` pneumatici e `T` alberi (muri), `0` la
linea d'arrivo, `1`–`9` le porte, `P` la partenza del giocatore, `R` quella
di un avversario. Una porta attraversa la strada per tutta la sua larghezza.
La telecamera segue l'auto del giocatore, con una vista alta circa 180
pixel. Scegli il rendering «Pixel art» alla creazione del progetto. Cordoli
rossi e bianchi bordano la pista (livello «Kerbs»); `winter=True` (funzione
`write_track`) mette la neve al posto dell'erba e abeti innevati al posto
degli alberi.

### La demo «Grand Prix» {#la-demo-grand-prix}

Orvyx viene fornito con una demo di corse, nella cartella
`orvyx/examples/racing` del pacchetto installato: due circuiti fatti con il
modello Corse, senza script.

- **Le Parc** (il parco): un circuito a greca, tre giri contro tre
  avversari, pozze di fango e alberi; all'arrivo, il menu propone il
  circuito successivo (un pulsante che compare solo su questa scena, test
  `scene`);
- **Le Lac gelé** (il lago ghiacciato): due lunghi rettilinei sul ghiaccio,
  due giri contro quattro avversari più veloci.

I tracciati sono disegnati dallo strumento `tools/examples/racing.py` del
repository a partire dalle curve di ogni circuito (una porta prima e dopo
ogni curva); un giocatore automatico finisce la gara nei test
(`tests/test_demo_racing.py`).

### Strategia in tempo reale {#strategie-en-temps-reel}

I mattoni di un gioco di strategia alla Age of Empires, senza script:

- **gli schieramenti**: un'**Unità** (`Unit`) o un **Edificio** appartiene
  a uno schieramento, da 1 a 8. Lo schieramento 1 è quello del giocatore,
  gli altri sono i suoi avversari. Il bersaglio **Gli altri schieramenti**
  (`foes`) di un Attacco, di un Tiratore o di un Danno da contatto ferisce le
  entità di uno schieramento diverso dal proprio;
- **le unità**: un'entità con il componente **Unità** (schieramento,
  **Velocità**, **Raggio visivo**, **Dimensione di selezione** senza
  collider), una Salute, e un Attacco (corpo a corpo) o un Tiratore (a
  distanza, **Spara**: «Con l'azione fire», **Mira al bersaglio** spuntato,
  **Fermato dai muri** non spuntato);
- **la selezione**: un clic sinistro su una delle tue unità la sceglie, un
  rettangolo tracciato con il mouse sceglie tutte quelle che copre, Maiusc
  aggiunge alla selezione (o toglie l'unità cliccata), un clic sul terreno
  svuota la selezione. Un'ellisse del colore dello schieramento segna le
  unità scelte; una barra della vita compare sopra le unità scelte o ferite.
  Su una mappa isometrica, si clicca sull'**immagine** di un'unità, di un
  edificio o di una risorsa (la sua parte visibile; quella davanti se due si
  sovrappongono), l'ellisse è sotto i suoi piedi, e il rettangolo sceglie le
  unità il cui centro del corpo è dentro;
- **gli ordini**: un clic destro sul terreno vi manda le unità scelte, in
  formazione attorno al punto, rivolte nel senso di marcia: in prima fila
  quelle che colpiscono da vicino, poi i tiratori, poi le altre (guaritori,
  operai, macchine); aggirano i muri. Un clic destro su un avversario lo fa
  attaccare. Un'unità corpo a corpo va a contatto; un'unità che spara si
  ferma alla sua **Portata**. Lungo la strada non attaccano; con **Ctrl +
  clic destro**, **avanzano attaccando** ciò che incrociano (segno rosso);
- **la reazione**: un'unità a riposo attacca da sola l'avversario più vicino
  che entra nella sua vista, lo insegue un po', poi torna alla sua
  postazione;
- **i gruppi**: Ctrl + una cifra memorizza la selezione, la cifra la
  richiama; due volte di seguito, la vista ci va;
- **la vista**: una telecamera in **Vista libera** si sposta con le frecce,
  lo stick o il mouse sul bordo della finestra (vedi
  [Telecamera](#camera));
- **la fine della partita**: uno schieramento che non ha più né unità né
  edifici vivi è sconfitto (test `{"check": "camp_defeated", "camp": 2}`).
  Sconfitto lo schieramento del giocatore, si apre il menu di sconfitta;
  sconfitti tutti i suoi avversari, il menu `victory` del progetto, se ne ha
  uno. Subito prima, il **bilancio** della partita viene messo in variabili
  del gioco, per questi menu: `stat_time` («12:34»), e per il giocatore
  `stat_trained` (unità addestrate), `stat_lost`, `stat_killed`,
  `stat_built` (edifici costruiti), `stat_buildings_lost`, `stat_razed`
  (edifici avversari distrutti), `stat_gathered` (risorse raccolte),
  `stat_researched`; le stesse come `stat_foe_…` per i suoi avversari
  insieme («Unità uccise {stat_killed} — {stat_foe_killed}»).
  `self.engine.economy.stat(schieramento, "killed")` le legge in gioco.

L'azione `{"action": "send_units", "to": "Gué", "camp": 2}` manda le unità
da combattimento di uno schieramento (2 per impostazione predefinita) verso
un punto della mappa: avanzano attaccando ciò che incrociano (un attacco
previsto in un grafo, ad esempio). Uno script passa per `self.engine.units`:
`select`, `order_move` (`attack=True`: attaccando), `order_attack`, `stop`.

Con il controller, lo stick sposta la vista, ma la selezione e gli ordini si
fanno con il mouse.

#### Economia e produzione {#economie-et-production}

Quattro risorse: **cibo**, **legno**, **oro** e **pietra**.

- **lo schieramento**: un'entità con il componente **Schieramento**
  (qualsiasi, invisibile se serve) dà le **riserve iniziali** di uno
  schieramento e la sua **Popolazione massima**. Le riserve del giocatore
  sono nelle variabili `nourriture`, `bois`, `or`, `pierre`, `population` e
  `population_max` (da mostrare nell'HUD: `{bois}`);
- **i giacimenti**: un **Giacimento** (`Deposit`: risorsa, **Quantità**, 0
  per inesauribile) è un albero, un cespuglio, una miniera. Esaurito,
  scompare;
- **gli operai**: un'Unità con il componente **Operaio** (`Worker`: **Porta
  al massimo**, **Raccolta al secondo**, **Velocità di costruzione**,
  **Costruisce 1**–**12**: modelli di entità di edifici). Un clic destro su
  un giacimento: raccolgono, portano al deposito più vicino che riceve
  quella risorsa e ci tornano; esaurito il giacimento, passano al più vicino
  della stessa risorsa. Un clic destro su un cantiere: lo costruiscono. Un
  operaio non reagisce agli attacchi;
- **gli edifici**: un **Edificio** (`Building`: schieramento, **Costa** di
  ogni risorsa, **Tempo di costruzione**, **Ospita** popolazione, **Riceve**
  tale risorsa, **Addestra l'unità 1**–**4**) blocca il passaggio delle
  unità. Con un operaio scelto, il pannello in basso sullo schermo mostra ciò
  che costruisce: un clic su un edificio lo fa seguire il mouse (rosso: non
  c'è posto o non c'è di che pagarlo), un clic lo posa e l'operaio va a
  costruirlo; il clic destro annulla. Un cantiere parte con il 10 % della sua
  vita e non ospita, non riceve né addestra nulla prima di essere finito;
- **le mura**: un edificio **Posato in linea (muri)** si posa trascinando il
  mouse: premere, trascinare, rilasciare posa un pezzo per casella lungo la
  linea (quelli senza posto o che non si possono pagare sono rossi e non
  vengono posati). Gli operai passano da un pezzo finito al cantiere vicino.
  Una **Porta (lascia passare il suo schieramento)** blocca solo gli altri
  schieramenti. Un'unità che non ha più un percorso (un muro chiuso) va
  dritta e si ferma al primo edificio; se è avversario e lei avanza
  attaccando (o combatte da sola), lo attacca. Il modello Strategia ha una
  **palizzata** e una **porta**;
- **le navi**: un'Unità con **Naviga** spuntato va solo sulle tile d'acqua
  (proprietà `eau`): ha la sua griglia di percorsi e si ferma alla riva. Un
  edificio con **Costruito sulla riva** spuntato (un porto) si posa a
  cavallo della riva, il retro a terra, il davanti in acqua; le navi che
  addestra escono in acqua. Un giacimento con **In acqua** spuntato (pesci) è
  raccolto solo dagli operai che navigano, che consegnano a un edificio della
  riva; gli operai a piedi non lo raccolgono. L'IA non costruisce porti. Il
  modello Strategia ha un porto, la barca da pesca, la galea (arcieri) e
  banchi di pesci («F» sulla sua mappa);
- **le tecnologie**: un modello di entità con il componente **Tecnologia**
  (`Technology`: **Tempo di ricerca**, costi, **Solo le entità con** tale
  componente, **Effetto 1**–**3**) si mette in un **Addestra** dell'edificio,
  come un'unità: compare nel suo pannello, si paga, prende posto nella coda.
  Finita la ricerca, ogni effetto «`Componente.impostazione+valore`»
  (`Attack.amount+2`, `Unit.speed+6`, `Health.maximum+10`: la vita segue) si
  aggiunge alle entità dello schieramento, presenti e addestrate in seguito.
  Una tecnologia si ricerca una sola volta per schieramento
  (`economy.has_researched`, evento `economy.researched`); l'IA non le
  ricerca. Il modello Strategia ha una fucina (forgiatura, impennatura,
  cotta di maglia), l'erboristeria alla chiesa e la carriola al centro
  cittadino;
- **i guaritori**: un'Unità con il componente **Guaritore** (`Healer`:
  **Cura** tanta vita ogni volta, **Tempo tra due cure**, **Portata delle
  cure**, **Ripara anche gli edifici**) ridà vita alle unità ferite del suo
  schieramento: a riposo, va da solo a curare la più vicina che vede; un
  clic destro su un alleato ferito ve lo manda. Non combatte. Il monaco del
  modello Strategia (addestrato alla chiesa) è uno di loro;
- **l'addestramento**: con un edificio scelto, il pannello mostra le unità
  che addestra (anche un'**Unità** ha un prezzo, un **Tempo di
  addestramento** e una **Popolazione**). Un clic le mette in coda (5 al
  massimo), un clic sulla coda annulla l'ultima e rimborsa; un clic destro
  sul terreno fissa il punto di raccolta. Un addestramento aspetta finché la
  popolazione è al massimo (costruisci case). Una barra blu sopra l'edificio
  mostra a che punto è l'addestramento (o la ricerca), e quante unità
  aspettano in coda;
- **i tasti**: i pulsanti del pannello (costruire, addestrare, ricercare)
  hanno ciascuno un tasto, scritto nel loro angolo: E, R, T, Y, U, F, G, B,
  N, M, K, O, in ordine (le lettere che gli spostamenti della vista lasciano
  libere, in AZERTY come in QWERTY).

Uno script passa per `self.engine.economy`: `stock`, `add`, `pay`, `gather`,
`build`, `place`, `train`, `cancel`, `set_rally`. Eventi:
`economy.changed`, `economy.delivered`, `building.placed`,
`building.completed`, `unit.trained`, `economy.refused`.

#### Avversari guidati dal computer {#adversaires-menes-par-lordinateur}

Sul componente **Schieramento** di un avversario, **Guidato dal computer**:
**Facile**, **Normale** o **Difficile** (**No**: nessuno lo guida; lo
schieramento 1, quello del giocatore, non lo è mai). L'IA gioca con le stesse
regole del giocatore, con gli operai, gli edifici e i modelli di entità del
suo schieramento. A intervalli regolari (più spesso in difficile):

- manda i suoi operai a riposo a raccogliere la risorsa che le manca di più:
  una quota fissa di ogni risorsa (soprattutto cibo e legno), più ciò che le
  manca per la sua prossima tecnologia (l'oro di una ricerca, ad esempio);
  al massimo ogni 10 s, sposta un raccoglitore dalla risorsa più servita a
  quella che manca;
- addestra operai fino ad averne **Computer: operai voluti**;
- costruisce una casa quando la popolazione si avvicina al massimo, edifici
  che addestrano combattenti (di tipi diversi: uno in facile, due in
  normale, tre in difficile), un deposito vicino ai giacimenti troppo
  lontani dai suoi; lascia un passaggio attorno; un **porto** dal suo lato
  dell'acqua (il percorso dritto dalla sua base al porto non attraversa
  l'acqua; senza posto, prova i banchi successivi, poi riprova 20 s dopo),
  di fronte ai pesci vicini alla sua base, una volta addestrati 8 operai
  (poi due barche da pesca); mai navi da guerra;
- addestra combattenti fino alla dimensione del suo prossimo attacco (più
  due); superata la metà, non tocca più ciò che risparmia per la sua
  prossima tecnologia;
- **ricerca** (normale e difficile) le tecnologie che può pagare due volte;
- **difende**: se viene colpito uno dei suoi edifici o una delle sue unità,
  o se un avversario si avvicina ai suoi edifici, i suoi combattenti a riposo
  vanno ad attaccarlo; con tre avversari o più vicino alla sua base,
  richiama anche il suo esercito partito all'attacco;
- **attacca**: passato **Computer: primo attacco dopo**, appena ha
  **Computer: attacca con** combattenti a riposo, questi avanzano attaccando
  verso l'edificio avversario più vicino. Ogni attacco rende il successivo
  più grosso. Partono anche **ondate** a intervalli regolari (5 min in
  facile, 3 in normale, 2 in difficile dopo l'ultimo attacco) con ciò che
  ha, almeno la metà; un attacco su due è un'**incursione** contro gli
  operai avversari.

La difficoltà cambia anche la velocità di raccolta dei suoi operai (× 0,7 in
facile, × 1,3 in difficile), la dimensione e il momento dei suoi attacchi.
Eventi: `strategy.attack` (schieramento, unità, bersaglio),
`strategy.defend` (schieramento, avversario).

#### Mappa e nebbia {#carte-et-brouillard}

Due caselle della telecamera principale:

- **Minimappa**: in alto a destra dello schermo, il mondo in piccolo: il
  terreno, i muri, i giacimenti (colore della loro risorsa), le unità e gli
  edifici (colore del loro schieramento), la nebbia e la cornice della
  vista. Un clic (o un trascinamento) sopra vi porta la vista, un clic
  destro vi manda le unità scelte. Su una mappa isometrica, mostra la mappa
  come la si vede, a rombo. Misura 170 px di lato, meno in una finestra
  piccola (al massimo un quarto della sua larghezza e il 30 % della sua
  altezza);
- **Nebbia di guerra**: la mappa è coperta di caselle di 32 px, **nere**
  finché non sono mai state viste, **scurite** una volta viste, **chiare**
  entro il raggio visivo di un'unità (**Raggio visivo** dell'Unità) o di un
  edificio (**Raggio visivo** dell'Edificio) del giocatore. In una casella
  scurita si vedono il terreno, i giacimenti e gli edifici avversari, non le
  unità avversarie (né la loro barra della vita). Su una mappa isometrica, le
  caselle restano quadrate nello spazio della mappa: sono disegnate come
  rombi. I bordi sono sfumati: ogni casella si fonde con le sue vicine.

Quando un'unità o un edificio del giocatore viene colpito da un avversario,
il gioco dà l'allarme: il suono **Allarme** dello Schieramento del
giocatore, il messaggio «Vous êtes attaqué !» («Sei sotto attacco!») sotto la
barra delle risorse, un quadrato rosso che lampeggia sulla minimappa
(`minimap.ping(x, y)`) e l'evento `camp.attacked`. Non più di un allarme
ogni 12 s, tranne in un altro punto della mappa.

Uno script passa per `self.engine.fog`: `visible_at(x, y)`,
`shown(entità)`, `reveal_all()` (rivelare tutto, a fine partita ad
esempio).

#### Il modello Strategia {#le-modele-strategie}

Il modello **Strategia** (modulo `orvyx.core.rts_template`,
`orvyx init --template strategy`) crea una partita a due schieramenti:
ognuno ha un centro cittadino (riceve tutte le risorse e addestra
abitanti), tre abitanti e un miliziano; l'avversario è guidato dal computer
(Normale). Gli abitanti costruiscono case, fattorie (un edificio che è anche
un giacimento di cibo), magazzino, caserma (miliziani), poligono di tiro
(arcieri), torre di guardia (spara, come il centro cittadino), fucina
(tecnologie), chiesa (monaci), officina d'assedio (catapulte), porto (barche
da pesca, galee), palizzate e porte. Ogni schieramento ha i suoi modelli di
entità (`prefabs/1/`, `prefabs/2/`) e le sue immagini, del suo colore. La
mappa è descritta in testo, un carattere per casella di 16 px: `.` erba,
`~` acqua, `F` pesci nell'acqua, `T` albero, `B` cespuglio di bacche, `G`
oro, `P` pietra, `1`–`4` il centro cittadino di uno schieramento. La
telecamera è in vista libera, con minimappa e nebbia; l'HUD mostra le
riserve; i menu `victory` e `defeat` mostrano il bilancio della partita, il
giocatore di fronte ai suoi avversari.

### La demo «Deux Rives» {#la-demo-deux-rives}

Orvyx viene fornito con una demo di strategia, nella cartella
`orvyx/examples/strategy` del pacchetto installato: due mappe fatte con il
modello Strategia, senza script.

- **La Plaine** (la pianura): un avversario facile, dall'altra parte di una
  grande pianura disseminata di boschetti e miniere; alla vittoria, il menu
  propone la mappa successiva;
- **Les Deux Rives** (le due rive): un fiume che si attraversa a tre guadi,
  due avversari (normale e difficile), che combattono anche tra loro.

### Trappole e punti di controllo {#pieges-et-points-de-reprise}

In TileMapEd, delle zone (un livello di oggetti che non è «Collisions»)
fanno trappole e punti di controllo, senza script:

- una zona con la proprietà `degats` (un numero) ferisce il giocatore che vi
  si trova, una volta per periodo di invulnerabilità: **spuntoni**, **lava**.
  Viene respinto, verso l'alto in un platform, all'indietro altrimenti;
- con in più la proprietà `reprise` (booleano vero), viene riportato al suo
  ultimo punto di controllo invece di essere respinto: una **buca**;
- una zona con la proprietà `checkpoint` (booleano vero) è un **punto di
  controllo**: entrarci memorizza il punto in cui si trova il giocatore.

Il giocatore torna all'ultimo punto di controllo della scena quando cade in
una buca, quando sceglie «Recommencer» (Ricomincia) dopo una sconfitta, e
con l'azione `respawn`. Senza punti di controllo raggiunti, torna da dove è
entrato nella scena. I punti raggiunti sono conservati con la partita
(salvataggio compreso). Il motore pubblica `checkpoint.reached` (nome della
zona) e `player.respawned` (giocatore).

## Oggetti da raccogliere {#objets-a-ramasser}

Il componente **Oggetto da raccogliere** fa una moneta, una chiave o un
cuore: il giocatore lo raccoglie toccandolo (entro **Portata** pixel), e
scompare per sempre (non torna né con la scena, né al caricamento di un
salvataggio). Cosa fa, in ordine:

- **Oggetto** e **Numero**: dà un oggetto dell'[inventario](#inventaire);
- **Aggiunge alla variabile** e **Quantità**: conta le monete (`pieces`), o
  aggiunge denaro (`argent`);
- **Cura**: restituisce punti vita al giocatore;
- **Azioni alla raccolta**: [azioni](#actions-sans-script) (`"self"`:
  l'oggetto), ad esempio aprire una porta quando si prende la chiave;
- **Suono** ed **Effetto**: un effetto sonoro e una raffica di particelle.

Il motore pubblica `pickup.collected` (oggetto, giocatore). La [verifica del
progetto](editeur.md#verifier-le-projet) segnala un oggetto o un'azione
sconosciuti.

## Inventario {#inventaire}

Gli oggetti del gioco sono descritti in `items/*.json` (vedi [il formato del
progetto](format-projet.md#les-objets-itemsjson)): nome e descrizione
(tradotti), icona, impilabile o no, prezzo, azioni quando lo si usa,
consumabile o no. **Gioco → Oggetti del gioco…** li modifica nell'editor.

Il giocatore li riceve senza script:

| Azione o test | Effetto |
|---|---|
| `{"action": "give", "item": "potion", "count": 2}` | dà oggetti (uno solo se non è impilabile) |
| `{"action": "take", "item": "cle"}` | ne toglie; fallisce se non ce ne sono abbastanza |
| `{"action": "use_item", "item": "potion"}` | il giocatore lo usa (le sue azioni, poi scompare se è consumabile) |
| `{"check": "has_item", "item": "cle", "count": 1}` | il giocatore ne ha almeno tanti |

L'inventario è conservato nella memoria della partita
(`self.game["inventaire"]`): viene salvato con essa. Anche uno script lo usa:
`self.engine.inventory.give("potion")`, `.take(…)`, `.has(…)`, `.use(…)`,
`.contents`.

**Menu Inventario**: tasto **I** o **Tab** (pulsante **Y** del controller), o
«Inventario» nella pausa. Mostra ogni oggetto (icona, nome, numero) e la
descrizione di quello scelto; Invio lo usa (una pozione cura). Lo stesso
tasto lo richiude. Un `menus/inventory.json` del progetto lo sostituisce:
l'elemento con `id` `items` diventa l'elenco degli oggetti, l'elemento
`description` la descrizione.

### Forzieri, porte, interruttori, blocchi {#coffres-portes-interrupteurs-blocs}

I mattoni di un dungeon, senza script, ognuno un componente da aggiungere a
un'entità che ha un'immagine:

- **Forziere** (`Chest`): il giocatore lo apre con **Invio**, **Spazio** o il
  pulsante **A** quando è vicinissimo. Riceve l'**Oggetto dentro** (**Numero**
  volte), l'immagine diventa l'**Immagine aperto**, vengono eseguite le
  **Azioni all'apertura**. Un forziere aperto resta aperto (anche dopo un
  salvataggio).
- **Porta chiusa a chiave** (`Lock`): dalle una scatola di collisione, ed è
  un ostacolo. Con un **Oggetto chiave**, il giocatore che la tocca avendo la
  chiave la apre (la chiave viene consumata se **Usa la chiave** è spuntato);
  senza chiave, Invio davanti a lei mostra il **Messaggio senza chiave**
  («C'est fermé à clé.», «È chiusa a chiave.»). Con **Si apre quando la
  variabile è vera**, si apre da sola quando quella variabile di partita
  diventa vera (un interruttore, una missione). Una porta aperta scompare per
  sempre.
- **Interruttore** (`Switch`): tiene una **Variabile** di partita (vera:
  acceso). Una **leva** si commuta con Invio; una **piastra** è accesa finché
  qualcuno (il giocatore, un blocco, un nemico) ci sta sopra (spunta **A
  terra** nel suo Sprite: è disegnata sotto i personaggi). Acceso, mostra
  l'**Immagine acceso**; le sue **Azioni all'accensione** e **allo
  spegnimento** vengono eseguite a ogni cambio.
- **Blocco da spingere** (`Pushable`): un ostacolo (scatola di collisione,
  senza corpo rigido) che il giocatore spinge camminandoci contro per
  **Spingi per** secondi: scivola di un **Passo** (16 px), se il posto è
  libero. La sua posizione viene ricordata.

Un enigma classico: un blocco da spingere su una piastra la cui variabile
apre una porta (`variable` della porta = quella della piastra). Eventi:
`chest.opened` (forziere, oggetto), `lock.opened`, `switch.changed`
(interruttore, acceso), `block.pushed`. La [verifica del
progetto](editeur.md#verifier-le-projet) segnala un oggetto o una chiave
sconosciuti.

### La demo «Le Donjon» {#la-demo-le-donjon}

Orvyx viene fornito con un'avventura d'azione vista dall'alto, nella cartella
`orvyx/examples/dungeon` del pacchetto installato, fatta con il modello
**Vista dall'alto**: cinque stanze, senza script.

1. **L'ingresso**: un forziere dà una chiave piccola, che apre la porta della
   vasca.
2. **La vasca**: acqua (tile automatiche), gelatine; una leva apre la grata
   a est; a nord, la porta del guardiano vuole la chiave grande.
3. **L'enigma**: un blocco da spingere in fondo a un corridoio, su una
   piastra che apre la grata di un forziere (una chiave piccola).
4. **La cripta**, dietro una porta chiusa a chiave: scheletri (Attacco con
   caricamento, Cervello che insegue) e il forziere della chiave grande.
5. **Il guardiano**: una gelatina gigante il cui Cervello indietreggia dopo
   ogni colpo ricevuto e passa in «Furie» (furia) sotto metà vita; sconfitta
   (azioni alla morte), apre la grata della scala, che conclude la partita.

L'HUD conta le chiavi piccole (`{items[cle]}`), mostra la chiave grande
quando la si ha (condizione `has_item`) e la vita del guardiano durante il
combattimento.

Il modello **Vista dall'alto** (modulo `orvyx.core.topdown_template`)
descrive le mappe in testo, un carattere per casella: `#` muro, `~` acqua,
`S` scala d'uscita, `P` partenza, `e` gelatina, `h` cuore, `k` forziere con
chiave, `L` porta chiusa a chiave, `l` leva e `g` la sua grata, `_` piastra
e `G` la sua grata, `O` blocco. Un nuovo progetto Vista dall'alto ne riceve
una prima stanza. La demo è scritta dallo strumento
`tools/examples/dungeon.py` del repository.

### Denaro e negozio {#monnaie-et-boutique}

Il denaro del giocatore è la variabile di partita `argent`: lo si dà con
`{"action": "add", "var": "argent", "value": 3}`, lo si verifica con
`{"if": "argent", "ge": 10}`. Viene mostrato nell'inventario.

| Azione | Effetto |
|---|---|
| `{"action": "buy", "item": "potion"}` | compra un oggetto al suo prezzo (`price`: un altro prezzo, `count`: più d'uno); fallisce senza denaro sufficiente |
| `{"action": "sell", "item": "epee"}` | vende un oggetto (metà del suo prezzo, o `price`) |
| `{"action": "shop", "items": ["potion", {"item": "epee", "price": 8}], "sell": true, "title": "Chez Lise"}` | apre il negozio |

Il negozio (menu `shop`) mostra il denaro del giocatore, una riga per
oggetto (icona, nome, prezzo) e la descrizione di quello scelto; Invio lo
compra. Senza denaro sufficiente, l'acquisto viene rifiutato: «Denaro
insufficiente.» (lo stesso per un oggetto non impilabile che si ha già). Con
`"sell": true`, «Vendi» passa all'elenco degli oggetti del giocatore che
hanno un prezzo. Da un dialogo a scelte, l'azione `shop` nelle azioni di una
scelta apre il negozio (`"end": true` termina il dialogo allo stesso tempo).
Un `menus/shop.json` del progetto sostituisce l'impaginazione (elementi
`title`, `money`, `items`, `description`, `message` e `mode`).

## Diario delle missioni {#journal-de-quetes}

Le missioni sono descritte in `quests/*.json` (vedi [il formato del
progetto](format-projet.md#les-quetes-questsjson)): un titolo, una
descrizione e delle tappe, testi o chiavi dei file di lingua (tradotti).
**Gioco → Missioni del gioco…** le modifica nell'editor.

Le si fa avanzare senza script, da un dialogo, una zona, un menu o uno stato
dell'IA:

| Azione o test | Effetto |
|---|---|
| `{"action": "quest_start", "quest": "pont"}` | inizia la missione (niente se è già iniziata o finita) |
| `{"action": "quest_step", "quest": "pont"}` | passa alla tappa successiva (`step`: a questa tappa, contando da 0); inizia la missione se serve |
| `{"action": "quest_done", "quest": "pont"}` | termina la missione, anche se non era iniziata |
| `{"check": "quest_active", "quest": "pont"}` | la missione è in corso |
| `{"check": "quest_done", "quest": "pont"}` | la missione è terminata |

Una missione terminata resta terminata: non ricomincia. Una missione che
inizia o finisce viene annunciata in alto sullo schermo («Nuova missione: …»,
«Missione completata: …») per tre secondi di gioco; uno script ne mostra
altri con `self.engine.ui.notify("…")`.

Il diario è conservato nella memoria della partita (`self.game["quetes"]`):
viene salvato con essa e svuotato da una nuova partita. Anche uno script lo
usa: `self.engine.quests.start("pont")`, `.step(…)`, `.done(…)`,
`.is_active(…)`, `.is_done(…)`, `.active()`, `.finished()`; gli eventi
`quest.started`, `quest.step` e `quest.done` sono pubblicati sul bus.

**Pagina Missioni**: tasto **L** (pulsante **Back** del controller), o
«Missioni» nella pausa. Mostra le missioni in corso (titolo e tappa in
corso), poi le missioni terminate. Lo stesso tasto la richiude. Un
`menus/quests.json` del progetto la sostituisce: l'elemento con `id` `active`
diventa le missioni in corso, `finished` quelle terminate (sotto
`finished_title`).

## Muri, zone e porte (TileMapEd) {#murs-zones-et-portes-tilemaped}

Si disegnano con gli strumenti per oggetti di TileMapEd (vedi il
[tutorial](../tutoriels/carte-de-tuiles.md)).

- Un livello di oggetti chiamato «Collisions» (o con la proprietà
  `collision`) dà i muri. Il bordo della mappa è un muro.
- Un muro con la proprietà `traversable` (booleano vero) è una **piattaforma
  attraversabile**: blocca solo ciò che arriva dall'alto. In un
  [platform](#jeu-de-plateforme), la si attraversa saltando da sotto e ci si
  posa ricadendo; giù + salto la fa attraversare verso il basso.
- Gli altri livelli di oggetti danno **zone**: ci si entra senza essere
  fermati.
- Una zona con la proprietà `cible` (file di una scena) è una **porta**;
  `arrivee` nomina l'oggetto della mappa di arrivo dove compare il
  giocatore; `transition` e `couleur_transition` sostituiscono la
  dissolvenza del progetto per quella porta (vedi [Transizioni di
  scena](#transitions-de-scene)).
- Una zona con la proprietà `dialogue` si legge con il tasto Azione (un
  cartello).
- Un oggetto con la proprietà `particules` emette un effetto (un camino:
  `fumée`).
- Una zona con la proprietà `meteo` cambia il meteo (vedi [Meteo](#meteo)).
- Una zona con la proprietà `action` esegue azioni quando il giocatore vi
  entra, `action_sortie` quando ne esce (vedi [Azioni senza
  script](#actions-sans-script)).
- Una zona con la proprietà `graphe` (un file `logic/*.graph`) esegue gli
  eventi `enter` ed `exit` di quel [grafo di nodi](#graphes-de-nuds), al
  posto o in aggiunta di `action` e `action_sortie`.

Una mappa ruotata in ScenEd (rotazione del Transform) lo è anche nel gioco,
con i suoi muri e le sue zone: ruota attorno al suo angolo in alto a
sinistra. Le tile capovolte o ruotate in Tiled, e gli oggetti ruotati,
vengono letti come in Tiled.

### Mappe isometriche {#cartes-isometriques}

Una mappa di Tiled con orientamento **isometrico** (caselle a rombo) si gioca
come le altre: basta posarla nella scena (componente Renderer della
tilemap). Il gioco resta **nello spazio della mappa**, quello degli oggetti di
Tiled: una casella vi è un quadrato con lato pari all'«altezza della tile»
(32 × 32 per tile di 64 × 32). Le posizioni delle entità, i muri, le zone e
le porte, la fisica, l'IA e la ricerca del percorso vi si calcolano, come su
una mappa normale; solo la visualizzazione è proiettata a rombi.

- **Terreno e scenario**: il primo livello di tile è il terreno, disegnato
  sotto tutto il resto. I livelli successivi (alberi, muri, rocce: tile più
  alte di una casella, allineate sul fondo del loro rombo come in Tiled) sono
  **ordinati con le entità**: ciò che è più in basso sullo schermo passa
  davanti. L'eroe passa quindi dietro un albero salendo, davanti scendendo.
  La proprietà di livello `trier` (booleano) cambia questa scelta.
- **Entità**: un'entità ha i **piedi** sulla sua posizione (il fondo della
  sua immagine), ed è la loro profondità che conta per l'ordinamento. Il suo
  collider è un riquadro dello spazio della mappa attorno ai piedi.
  L'impostazione **Piedi sopra il fondo dell'immagine** dello Sprite
  (`foot`, in pixel dell'immagine) alza quel punto nell'immagine: per un
  edificio disegnato sulla sua impronta a terra, è la distanza dall'angolo
  inferiore del rombo al suo centro (metà dell'altezza del rombo), e la
  posizione dell'entità è allora il centro dell'impronta. ScenEd mostra
  l'immagine nello stesso punto.
- **Giocatore**: si muove in otto direzioni sullo schermo: la freccia destra
  lo porta a destra dello schermo (in diagonale nella mappa), alla sua
  velocità. Con **Segui gli assi isometrici** (componente Controllo del
  giocatore), destra e sinistra seguono un asse della mappa, su e giù l'altro
  (diagonali dello schermo), come nei giochi che si giocano «sul rombo».
- **Animazioni**: a quattro o otto direzioni, scelte in base allo
  spostamento sullo schermo (vedi [Animazioni](#animations)).
- **Telecamera**: segue il giocatore e resta nel rettangolo che contiene il
  rombo della mappa; la zona morta è in pixel dello schermo.
- **Scenario sfumato**: una tile ordinata (un albero, un muro) che passa
  davanti al giocatore e lo nasconde diventa trasparente, poi torna quando
  lui ne esce. Contano solo i suoi pixel opachi: l'angolo trasparente
  dell'immagine di una casa non la fa impallidire. La proprietà di livello
  `estomper` (booleano) a falso lo impedisce.
- **Ombra**: ogni personaggio animato ha una piccola ombra a terra, sotto i
  piedi, che aiuta a vedere dove si trova. La sua larghezza segue la parte
  visibile dell'immagine (il primo fotogramma di uno spritesheet), non la
  casella intera: una casella allargata per un colpo d'ascia non dà un'ombra
  troppo grande. Un'unità nascosta dalla nebbia nasconde anche la sua ombra.
- **Oggetti tile** (una casa, una roccia posate in un livello di oggetti,
  vedi [l'editor](editeur.md#objets-tuiles)): ordinati con le entità secondo
  la loro **impronta a terra**. Un personaggio dietro la casa passa dietro di
  essa, accanto o davanti passa davanti, anche quando l'impronta è lunga e
  stretta. Sfumano come lo scenario.

**Pedane e scale** (altezza): un livello di tile che ha la proprietà
`niveau` (intero, da 1 in su) è un **piano**: ognuna delle sue caselle
dipinte è un terreno a quell'altezza (una pedana, un tetto). Una tile che ha
la proprietà `escalier` collega il piano del suo livello (0 senza proprietà)
a quello superiore. Nel gioco:

- si sale e si scende solo dalle scale: il bordo di una pedana è un muro, da
  sotto come da sopra;
- un personaggio su una pedana è disegnato più in alto (anche la sua ombra),
  e sempre più in alto salendo la scala; passa davanti al blocco che lo
  sostiene, e quel blocco non sfuma sotto i suoi piedi;
- la ricerca del percorso (IA, spostamento con il mouse) passa per le scale,
  e un clic sulla parte superiore di una pedana mira alla pedana;
- l'altezza di un piano sullo schermo è la proprietà della mappa
  `hauteur_niveau` (pixel), per impostazione predefinita l'altezza di una
  casella: un blocco di 64 × 64 su caselle di 64 × 32 ha la sua parte
  superiore proprio lì.

Il livello del piano non è spostato: le sue tile si disegnano come le altre
(il blocco della pedana porta da sé i suoi lati). Ciò che è posato *sulla*
pedana (un albero) va in un livello dello stesso piano, spostato verso l'alto
dell'altezza del piano (spostamento verticale del livello, come in Tiled). Il
modello isometrico ha una piccola pedana e la sua scala.

**Effetti dello schermo** (componente Atmosfera, vedi `orvyx.runtime.post`):
un ultimo passaggio su tutta l'immagine del mondo (l'interfaccia resta
nitida) aggiunge il **bloom** (ciò che supera la **soglia** di luminosità
irradia), l'**aberrazione cromatica** (rosso e blu spostati verso i bordi), i
**pixel grossi** (in pixel del gioco), lo **schermo a tubo catodico** (bordi
bombati, linee di scansione), la **grana** della pellicola e l'**ondulazione
del calore**. Uno script li fa variare come il resto dell'atmosfera:
`self.ambience({"heat": 0.6}, fade=3)`.

**Shader del progetto** (vedi `orvyx.core.shaders`): un file `.glsl` del
progetto (in `assets/shaders`) descrive un effetto con una funzione
`vec4 effect(vec4 color, vec2 uv, vec2 pixel)`; Orvyx fornisce `time`,
`resolution` e `pick(uv)` (il colore dell'immagine in `uv`). Il componente
**Shader** lo collega allo sprite dell'entità (il lampo, il contorno e la
dissoluzione vi si aggiungono), il componente **Shader dello schermo** a
tutto lo schermo, dopo l'illuminazione e gli effetti dello schermo. Ogni
`uniform` del file diventa un'impostazione del componente nell'ispettore; il
commento che segue la sua dichiarazione la descrive
(`uniform float force; // Force : 0 .. 2 = 1`, un colore:
`uniform vec3 lueur; // Lueur = #ffd080`). In gioco, un file modificato viene
ricaricato subito; un errore di compilazione è scritto nel registro con la
riga del file, e l'immagine è disegnata senza l'effetto. In ScenEd, il
pulsante **Anteprima…** del componente mostra l'effetto senza avviare il
gioco: lo sprite dell'entità (o l'immagine della scena, per uno shader dello
schermo) passato attraverso lo shader, animato, con le impostazioni
dell'ispettore; il file viene riletto appena cambia e un errore compare sotto
l'immagine. La compilazione del gioco porta con sé gli shader insieme agli
altri file del progetto.

**Stili di transizione** (vedi `orvyx.core.transitions`): il velo di un
cambio di scena diventa opaco (`fade`), o cade a quadrati (`dissolve`),
spazza lo schermo (`wipe`), si richiude a iride (`circle`) o a rombo
(`diamond`), scende a veneziana (`blinds`). Lo stile predefinito si regola
nella sezione `transition` del manifest (`"style": "circle"`), quello di una
porta con la sua proprietà `style_transition`, quello di un'azione `goto` con
`fade_style`.

**Effetti visivi** (vedi `orvyx.runtime.visual_fx`): tutte le immagini del
mondo sono disegnate da uno stesso shader, che aggiunge effetti senza costi
extra. Un'entità che riceve un colpo **brilla** per un istante (lampo bianco;
`flash` della Salute lo disattiva); il **corpo** di un'unità morta si sfalda
in granelli bordati di braci. Il componente **Effetti visivi** (`VisualFx`)
aggiunge allo sprite un **contorno** (spessore in pixel dell'immagine,
colore), un'**ondulazione al vento** (la parte alta dell'immagine si muove, il
piede resta: alberi, erbe, stendardi) e un **colore di schieramento** (i
pixel di una tinta, il blu per impostazione predefinita, prendono il colore
scelto mantenendo le loro ombre: un solo spritesheet per tutti i giocatori).
Uno script può giocarci:
`engine.render.drawable_of(entità).set_effects(outline=1, outline_color="#ffd040")`.
Il contorno si disegna nei bordi trasparenti dell'immagine. Su una scheda
grafica troppo vecchia per lo shader, le immagini sono disegnate senza
effetti.

**Rilievo** (colline in dolce pendenza, vedi `orvyx.core.relief`): una mappa
isometrica può avere un'altezza per **angolo di casella**, un livello da 0
(la pianura) a 35. Ogni livello alza il terreno di `relief_step` pixel sullo
schermo (per impostazione predefinita un quarto di casella). Lo si modella in
TileMapEd con lo strumento [Rilievo](editeur.md#relief); è memorizzato nelle
proprietà della mappa `relief` (una riga di cifre per fila di angoli) e
`relief_step`. Due angoli vicini non differiscono mai di più di un livello:
le colline salgono in dolce pendenza. Nel gioco:

- una casella i cui angoli non hanno lo stesso livello è un **pendio**: il
  suo rombo si deforma e prende la luce del pendio (viene dall'alto a
  sinistra dello schermo: il versante che le sta di fronte è più chiaro,
  l'altro più scuro); è ciò che fa vedere il rilievo;
- le tile dei livelli ordinati (alberi, muri) salgono dell'altezza del
  centro della loro casella; i personaggi, le loro ombre, la nebbia e le luci
  salgono con il terreno sotto di loro; un clic mira al punto del terreno che
  si vede sotto il mouse;
- il gioco invece resta piatto: fisica, percorsi e zone non cambiano;
- **combattimento**: un colpo inferto da almeno un livello più in alto del
  bersaglio fa 1,25 volte i suoi danni, da almeno un livello più in basso
  0,75 volte;
- **costruzione**: non si costruisce su un pendio di più di mezzo livello
  sotto l'edificio (né il giocatore né il computer); un altopiano piatto,
  anche alto, va bene.

Rilievo e pedane vanno insieme su una stessa mappa, ma una pedana posata su
un pendio non segue il pendio: mantieni il terreno piatto sotto di esse. La
demo «Les Marches» ha colline su entrambi i lati del fiume.

**Spostamento con il mouse** (su qualsiasi mappa): con **Spostamento con il
mouse** (componente Controllo del giocatore, spuntato nel modello
isometrico), un clic sulla mappa vi manda il giocatore, che aggira i muri (la
ricerca del percorso dell'IA); un segno a terra mostra dove va. Un tasto di
movimento riprende il controllo; bloccato lungo il percorso (un personaggio,
una porta chiusa), si ferma.

**Tile solide** (su qualsiasi mappa, isometrica o no): una tile che ha la
proprietà `solide` (`true`, o un numero tra 0 e 1: il lato di un quadrato
centrato nella casella) è un muro ovunque sia dipinta; le caselle piene
vicine in una fila formano un solo muro. Vedi [l'editor](editeur.md#tuiles-solides).

**Tile d'acqua**: una tile che ha la proprietà `eau` (`true`) è acqua, dove
navigano le **navi** (vedi le navi del gioco di strategia). I modelli
Strategia la mettono sulle loro tile d'acqua piena (che sono anche solide: le
altre unità non ci vanno). In TileMapEd, la casella **Acqua** sotto il
tileset la imposta sulla tile scelta (un angolo blu la segna nel tileset). Un
porto deve avere il davanti su una tile d'acqua e il retro sulla terraferma:
su una riva in dolce pendenza, segna come acqua anche le tile di riva che
sono per metà nell'acqua.

Un progetto creato con la vista **Isometrico** (avvio progetti) parte da una
mappa del genere, dalle sue tile e da un giocatore pronto a giocare;
TileMapEd e ScenEd modificano le mappe isometriche a rombi (vedi
[l'editor](editeur.md#cartes-isometriques)).

**Mappe sfalsate** (*staggered* in Tiled): rombi disposti a quinconce, una
riga (o colonna) su due spostata di mezza casella; la mappa è un rettangolo
sullo schermo. Il gioco la gioca come la mappa isometrica equivalente: tutto
quanto precede vale anche per lei (ordinamento, tile solide, pedane, ricerca
del percorso), non si esce dal suo rettangolo e la telecamera vi resta. Le
entità della scena sono nello spazio di quella mappa isometrica, come le
mostra ScenEd; gli oggetti della mappa (porte, zone) restano in pixel dello
schermo, come in Tiled.

Le mappe esagonali di Tiled non sono ancora supportate: la verifica del
progetto lo segnala.

### La demo «Le Village» {#la-demo-le-village}

Orvyx viene fornito con un piccolo gioco isometrico, nella cartella
`orvyx/examples/village` del pacchetto installato, fatto con il modello
«Isometrico», senza script. L'Anziana (Dialogo) ha perso il suo medaglione:
la chiave di casa sua è in un forziere sulla collina (una pedana e la sua
scala), dove si aggira un lupo che insegue l'eroe; la porta chiusa a chiave
si apre con la chiave; l'interno della casa è una mappa **sfalsata**
(staggered), con i mobili come oggetti tile e il forziere del medaglione;
riportarlo conclude la missione. Le case e il pozzo sono oggetti tile
ordinati per impronta, gli alberi scenario ordinato e sfumato. L'eroe si
muove con la tastiera o con il mouse (clic per andare). La demo è scritta
dallo strumento `tools/examples/village.py` del repository.

### Transizioni di scena {#transitions-de-scene}

Ogni cambio di scena passa per il nero: lo schermo si copre in 0,3 s, la
nuova scena viene caricata e la telecamera raggiunge il giocatore, poi lo
schermo si scopre in 0,3 s. Lo stesso vale per una porta, l'azione `goto`,
«Nuova partita» (dopo una prima partita), «Continua», «Carica il
salvataggio», «Ricomincia» e l'apertura del menu di sconfitta. Durante la
dissolvenza, i tasti e il controller sono ignorati: il giocatore non si
muove, un menu non riceve due volte lo stesso tasto. Una volta scoperto lo
schermo, le zone restano ignorate per un breve istante: arrivare su una porta
non rimanda subito indietro.

La dissolvenza si regola in tre punti, dal più generale al più preciso:

| Dove | Impostazioni |
|---|---|
| Manifest del progetto | `"transition": {"duration": 0.3, "color": "#000000"}` in `engine`; `"transition": false`: mai dissolvenza |
| Porta (TileMapEd) | proprietà `transition` (secondi, 0: nessuna dissolvenza) e `couleur_transition` (`#rrggbb`) |
| Azione `goto` | impostazioni `fade` (secondi) e `fade_color` |

La durata è quella di ciascuna metà: 0,3 s per coprirsi, altrettanto per
scoprirsi. **Gioco → Verifica il progetto** segnala una durata o un colore
scritti male. Uno script può fare la propria dissolvenza:
`self.engine.transition.fade(lambda: …, duration=0.5, color="#ffffff")`
esegue l'azione nel nero; gli eventi `transition.covered` e
`transition.done` sono pubblicati sul bus.

## Comandi {#commandes}

Il gioco non legge i tasti ma delle **azioni**. Per impostazione predefinita:

| Azione | Tastiera | Controller |
|---|---|---|
| `move_up`, `move_down`, `move_left`, `move_right` | frecce, ZQSD e WASD | stick sinistro, croce direzionale |
| `confirm` | Invio, Spazio | A |
| `cancel` | Backspace, X | B |
| `attack` | J, C | X |
| `jump` | Spazio | A |
| `inventory` | I, Tab | Y |
| `quests` | L | Back |
| `pause` | P, Esc | Start |

La sezione `input` del manifest (o **Gioco → Impostazioni del gioco**, vedi
[l'editor](editeur.md#parametres-du-jeu)) cambia questi tasti o aggiunge
azioni al gioco:

```json
"input": {
  "dash": {"keys": ["LSHIFT"], "buttons": ["b"], "label": "Foncer"}
}
```

- `keys`: nomi dei tasti di pyglet (`A`…`Z`, `_0`…`_9`, `F1`…`F12`, `UP`,
  `SPACE`, `ENTER`, `LSHIFT`, `LCTRL`, `NUM_0`…);
- `buttons`: `a`, `b`, `x`, `y`, `start`, `back`, `guide`, `leftshoulder`,
  `rightshoulder`, `leftthumb`, `rightthumb`;
- `axes`: `leftstick_up` (e `_down`, `_left`, `_right`), lo stesso per
  `rightstick` e `dpad`, oltre a `lefttrigger` e `righttrigger`;
- `label`: nome mostrato al giocatore. Senza `label`, è il testo
  `input.<azione>` dei file di lingua, altrimenti il nome dell'azione.

Un elenco indicato sostituisce quello predefinito; gli altri restano. Uno
script legge un'azione con `self.pressed("dash")` (appena premuta) o
`self.held("dash")` (tenuta); un [grafo di nodi](#graphes-de-nuds), senza
script, con gli eventi `pressed:dash`, `held:dash` e `released:dash`.

**Il giocatore cambia i suoi tasti** in **Opzioni → Comandi**: convalidare una
riga, poi premere il nuovo tasto (Esc annulla). Un tasto già usato da
un'altra azione viene rifiutato, con un messaggio. Solo `confirm` e `jump`
possono condividere un tasto: Spazio parla con chi è a portata, altrimenti
salta. Una pressione che chiude un menu o apre un dialogo non serve anche al
gioco. **Comandi predefiniti** ripristina quelli del gioco. Le sue scelte
sono conservate nelle sue impostazioni (vedi sotto), con la lingua e i
volumi.

Quando è collegato un controller, ogni riga mostra anche i suoi pulsanti
(«Attacco: J, C · X»); convalidare la riga con il controller, poi premere il
nuovo pulsante (Start annulla). Scegliere un pulsante per una direzione
(`move_up`…) mantiene lo stick e la croce direzionale.

### Controller {#manette}

- Un controller **collegato durante il gioco** viene riconosciuto subito; un
  controller **scollegato** durante la partita apre la pausa (eventi
  `input.pad_connected` e `input.pad_disconnected`).
- **Guida**: i grilletti sono analogici, il destro accelera e il sinistro
  frena, oltre allo stick e ai tasti.
- **Vibrazioni**: il controller vibra un po' quando il giocatore viene
  colpito; l'azione `rumble` (`strength` da 0 a 1, `duration` in secondi) lo
  fa vibrare quando si vuole (un forziere che si apre, un'esplosione). Il
  giocatore le disattiva in **Opzioni → Vibrazioni**, casella che compare
  solo con un controller collegato (test `controller`); la sua scelta è
  conservata nelle sue impostazioni.
- **Entità cliccabili**: quando la scena non ha un giocatore da guidare (un
  tower defense), le direzioni passano da un'entità cliccabile alla più
  vicina in quella direzione, incorniciata in giallo, e `confirm` la clicca.
  Muovere il mouse toglie la cornice. Le frecce della tastiera fanno lo
  stesso.

La [verifica del progetto](editeur.md#verifier-le-projet) segnala un tasto,
un pulsante o un asse sconosciuto (errore), un tasto legato a più azioni del
gioco e uno script che legge un'azione che il gioco non definisce (avvisi).

## Menu {#menus}

Esc o P apre la pausa (Riprendi, Salva, Opzioni, Menu principale, Esci dal
gioco). `"title_screen": true` nella sezione `engine` del manifest apre il
gioco su un menu del titolo. Opzioni regola lo schermo intero, la lingua, i
volumi e i [comandi](#commandes). A schermo intero, lo schermo mantiene la
sua risoluzione e l'immagine del gioco è ingrandita del più grande numero
intero con cui ci sta (×2 per un gioco in 960×540 su uno schermo di 1920×1080
o di 3440×1440): il gioco mostra un po' di più attorno, senza che i pixel
rimpiccioliscano.

**Sconfitta**: quando il giocatore scende a 0, il menu «Sei caduto» si apre
un secondo dopo (il tempo di vederlo cadere; non si muove più), e il gioco si
blocca sotto. Propone:

- **Carica il salvataggio** (se ce n'è uno; azione `load_game`);
- **Ricomincia**: la scena riparte così com'è salvata, il giocatore al suo
  posto di partenza con tutta la vita; la memoria della partita (variabili)
  viene conservata (azione `restart`);
- **Menu principale** (se il gioco ha un menu del titolo) ed **Esci dal
  gioco**.

Se il gioco ha un [punteggio](#score-et-meilleurs-scores), lo mostra, e
«Nuovo record!» se batte la classifica.

Backspace ed Esc non lo chiudono. Un menu `menus/defeat.json` del progetto lo
sostituisce (vedi [Menu propri](#menus-a-soi)): in ScreenEd, aprire «defeat»
parte da quello del motore.

Il gioco ricorda queste impostazioni da un avvio all'altro. Sono salvate
nella cartella del giocatore, non nel progetto, quindi ogni giocatore ha le
sue:

| Sistema | File |
|---|---|
| Linux | `~/.local/share/<nome del gioco>/settings.json` |
| macOS | `~/Library/Application Support/<nome del gioco>/settings.json` |
| Windows | `%LOCALAPPDATA%\<nome del gioco>\settings.json` |

Vi sono scritte solo le impostazioni che il giocatore ha cambiato. Le altre
seguono il manifest: la lingua predefinita e lo schermo intero. Se il file è
danneggiato, il gioco parte comunque con i valori del manifest.

Anche il gioco avviato con F5 dall'editor usa questo file. Per ritrovare i
valori del manifest, cancellalo.

### Salvataggio {#sauvegarde}

«Salva», nella pausa, salva la partita. «Continua» compare allora in cima al
menu del titolo e la riprende. Un salvataggio contiene:

- la scena in cui si trova il giocatore;
- la sua posizione e la sua salute;
- in questa scena, i PNG e i nemici: la loro posizione, la loro vita, lo
  stato del loro Cervello e il tempo passato in esso (una guardia in «Halte»
  riprende in «Halte», senza rifare le sue azioni di entrata);
- l'inventario, il denaro e il diario delle missioni;
- le entità tolte per sempre: un nemico sconfitto, un oggetto raccolto non
  tornano né ripassando dalla scena, né al caricamento (solo con una «Nuova
  partita»);
- la memoria degli script (`self.state` e `self.game`) di tutte le scene
  visitate: un forziere aperto resta vuoto, una guardia spostata resta
  spostata;
- in un gioco di strategia: le unità addestrate e gli edifici posati durante
  la partita, le riserve di ogni schieramento, i cantieri e il loro
  avanzamento, le code di addestramento e i punti di raccolta, ciò che resta
  in ogni giacimento, il lavoro degli operai e gli ordini delle unità, a che
  punto è l'IA di ogni schieramento, ciò che la nebbia ha già svelato e la
  posizione della vista libera.

Il salvataggio è `saves/partie.json`, nella stessa cartella del giocatore
delle impostazioni. «Nuova partita» riparte da zero ma non lo cancella: si
può sempre tornare a «Continua». Se il file è danneggiato, o se la sua scena
è scomparsa dal progetto, «Continua» non fa nulla, lo segnala nella console,
e la riga scompare dal menu.

Per raccogliere un oggetto, l'azione `{"action": "remove"}` (o `"entity":
"Gemme"`) lo toglie per sempre. Uno script può chiamare
`self.engine.remove_entity(entità)`; con `forever=False`, l'entità torna
quando si ripassa dalla scena.

Ciò che il salvataggio non conserva: la posizione delle entità delle altre
scene (riprendono il loro posto di partenza, tranne quelle spostate
dall'azione `move` con `"keep": true`, come la guardia della demo), i dialoghi
in corso, i proiettili e le particelle; in un gioco di strategia, la
selezione, i gruppi e il percorso già calcolato delle unità (lo ricalcolano).
Un salvataggio di una versione precedente di Orvyx viene riletto: ciò che non
contiene riprende il suo stato iniziale.

Un manager (o uno script che ne aggiunge uno) conserva il proprio stato
definendo `export_state()`, che restituisce un dizionario JSON (o `None`:
niente da conservare), e `import_state(stato)`, chiamata al caricamento una
volta che la scena e le sue entità sono al loro posto.

### Menu propri {#menus-a-soi}

I menu del titolo, della pausa e delle opzioni sono descritti in JSON, come
quelli che si aggiungono. Un file `menus/<nome>.json` del progetto aggiunge un
menu, o sostituisce quello del motore che ha lo stesso nome (`title`,
`pause`, `options`, `defeat`). Il menu del titolo della demo
(`menus/title.json`):

```json
{
  "opaque": true,
  "back": false,
  "background": {"color": "#10142e", "image": "assets/ui/fond_titre.png"},
  "size": 26,
  "flow": {"anchor": "top", "y": "52%", "spacing": 54},
  "elements": [
    {"type": "image", "image": "assets/ui/logo.png", "anchor": "top", "y": "8%", "width": 600},
    {"type": "button", "text": "menu.continue", "action": {"action": "continue"},
     "if": {"check": "saved"}, "hide_if_failed": true},
    {"type": "button", "text": "menu.new_game", "action": {"action": "new_game"}},
    {"type": "button", "text": "menu.options", "action": {"action": "open_menu", "menu": "options"}},
    {"type": "button", "text": "menu.quit", "action": {"action": "quit"}}
  ]
}
```

| Elemento (`type`) | Effetto |
|---|---|
| `text` | un testo |
| `image` | un'immagine del progetto (`width`, `height`: la sua dimensione; indicandone una sola mantiene le proporzioni) |
| `button` | un pulsante: le sue `action` sono [azioni senza script](#actions-sans-script) |
| `slider` | un cursore: `value` vale `music_volume` o `sound_volume` |
| `checkbox` | una casella: `value` vale `fullscreen` |
| `choice` | un valore che si fa scorrere: `value` vale `language` |
| `bar` | la barra della vita dell'entità chiamata `entity` (`player`: il giocatore), `width` × `height` pixel (160 × 10), `color` e `back`; nascosta quando l'entità non c'è o è morta (la vita di un boss, nell'HUD) |

**Posizionamento**: `anchor` aggancia l'elemento a un bordo o a un angolo
della finestra (`top_left`, `top`, `top_right`, `left`, `center`, `right`,
`bottom_left`, `bottom`, `bottom_right`); `x` e `y` lo spostano, in pixel o
in percentuale della finestra (`"8%"`), y verso il basso. Gli elementi senza
`anchor` si susseguono nella **colonna** del menu (`flow`: ancoraggio,
posizione, distanza `spacing`); `margin` aggiunge spazio dopo un elemento.

**Stile**: `size` (dimensione del testo), `color`, `selected_color`
(elemento scelto), `font` (nome del carattere o file `.ttf` del progetto), su
un elemento o per tutto il menu. Il menu ha uno sfondo (`background`:
colore, immagine stirata sulla finestra); `opaque` nasconde il gioco,
altrimenti resta visibile, scurito. `back: false` impedisce a Backspace di
chiudere il menu (menu del titolo).

**Testi**: un testo è una chiave di `texts` del file di lingua (o il testo
stesso), tradotto nella lingua del gioco; `{title}` è il titolo del gioco,
`{value}` il valore di un cursore, una casella o una scelta
(`"options.music"`: «Musica: {value} %»), e `{nome}` la variabile di partita
`nome` («Monete: {pieces}»; 0 finché non esiste); `{items[cle]}` è il numero
di oggetti `cle` dell'inventario («× {items[cle]}»).

**HUD**: un menu `menus/hud.json` è disegnato sopra il gioco mentre si gioca,
senza metterlo in pausa né prendere i tasti: testi e immagini posizionati per
ancoraggio, ad esempio un'icona di moneta e «× {pieces}» in alto a destra. I
suoi testi seguono le variabili della partita. `"health_bar": false` vi
nasconde la barra della vita del motore.

```json
{
  "health_bar": true,
  "elements": [
    {"type": "image", "image": "assets/ui/piece.png", "anchor": "top_right",
     "x": -90, "y": 24, "width": 16, "height": 16},
    {"type": "text", "text": "× {pieces}", "anchor": "top_right", "x": -50, "y": 24}
  ]
}
```

**Condizioni e navigazione**: `if` mostra un elemento solo se la sua
condizione è vera (`{"check": "saved"}`: c'è un salvataggio;
`{"check": "title_screen"}`: il gioco ha un menu del titolo;
`{"check": "languages"}`: ha più lingue). `hide_if_failed` nasconde un
pulsante la cui azione è fallita («Continua» con un salvataggio
danneggiato); `after` cambia il suo testo secondo il risultato
(`{"ok": "menu.saved", "failed": "menu.save_failed"}`). Su e giù (tastiera,
croce direzionale o stick) percorrono pulsanti, cursori, caselle e scelte
nell'ordine dell'elenco (o di `order`), sinistra e destra regolano un valore,
Invio o A convalida. Il mouse sceglie ciò che sorvola e lo convalida con un
clic; su un cursore, il clic regola il valore.

Un file di menu illeggibile (JSON non valido) viene ignorato: il gioco
mantiene il menu del motore. Un errore in un menu (tipo di elemento o azione
sconosciuti…) è segnalato nella console, senza fermare il gioco.

## Dialoghi e lingue {#dialogues-et-langues}

Un personaggio parla se ha un componente «Dialogo» (chiave, nome mostrato) o
l'etichetta `dialogue:<chiave>`. Invio, Spazio o il pulsante A vicino a lui
apre un fumetto; lo stesso tasto fa scorrere le battute.

Le battute sono in `lang/<lingua>.json`, una lingua per file:

```json
{
  "language": "Français",
  "texts": {"Ancien": "Ancien"},
  "dialogues": {"ancien": ["Ah, te voilà !", "Le coffre est dans la clairière."]}
}
```

`texts` traduce i testi isolati (titolo del gioco, nomi): la chiave è il
testo nella lingua predefinita. Le lingue proposte sono quelle della sezione
`i18n` del manifest. I menu del motore sono già tradotti in francese,
inglese, tedesco, spagnolo e italiano. Questi file si compilano in **LangEd**
(vedi [l'editor](editeur.md#langed)), senza scrivere JSON a mano.

### Scelte, condizioni e azioni {#choix-conditions-et-actions}

Un dialogo può proporre scelte al giocatore, mostrare una battuta solo a una
condizione ed eseguire [azioni](#actions-sans-script). Le sue tappe sono
allora testi (una battuta) o oggetti:

```json
"marchand": [
  "Bonjour, voyageur !",
  {"text": "Une potion ? Dix pièces.", "choices": [
    {"text": "Acheter", "if": {"if": "pieces", "ge": 10},
     "actions": [{"action": "add", "var": "pieces", "value": -10}],
     "then": ["Merci !"]},
    {"text": "Partir", "end": true}
  ]},
  {"text": "À bientôt.", "actions": [{"action": "set", "var": "vu_marchand"}]}
]
```

| Tappa | Effetto |
|---|---|
| `"testo"` | una battuta |
| `{"text": …}` | una battuta; `speaker` cambia il nome mostrato, `if` la mostra solo se la condizione è vera, `actions` vengono eseguite quando il giocatore passa oltre |
| `{"choices": [...]}` | scelte, sotto la domanda `text` (o sotto la battuta precedente); una scelta ha un `text`, e può avere `if` (proposta solo se…), `actions` e `then` (le battute che seguono quella scelta); il dialogo riprende poi dopo le scelte |
| `{"if": …, "then": [...], "else": [...]}` | una diramazione |
| `{"actions": [...]}` | azioni, senza battuta |

Ogni tappa e ogni scelta può terminare il dialogo (`"end": true`) o
continuare con un altro (`"goto": "chiave"`). Le scelte si percorrono con su
e giù (frecce, croce direzionale o stick del controller) e si convalidano con
Invio o A. Nelle condizioni e nelle azioni, `"self"` è il personaggio che
parla: `{"if": "ecarte", "entity": "self"}` legge la sua memoria. Un dialogo
che non ha nulla da mostrare (tutte le sue condizioni sono false) non si
apre.

**Lingue**: la struttura (scelte, condizioni, azioni) è quella del file della
lingua predefinita. Le altre lingue riprendono la stessa struttura con i loro
testi; un testo mancante si mostra nella lingua predefinita.

Questi dialoghi si costruiscono in LangEd, senza scrivere JSON (vedi
[dialoghi a scelte](editeur.md#dialogues-a-choix)).

Il vecchio formato, un semplice elenco di battute, resta valido. Un errore in
un dialogo (azione sconosciuta, scelta senza testo…) è segnalato nel
registro, senza fermare il gioco.

## Suoni {#sons}

- Un componente «Sorgente audio» in riproduzione automatica e in loop dà la
  musica della scena; se la scena successiva ha la stessa, continua.
- Senza loop, il suono viene riprodotto una volta all'arrivo nella scena.
- I suoni dell'interfaccia e del gioco si regolano nel manifest:
  `"sounds": {"menu": "...", "confirm": "...", "dialog": "..."}` (sezione
  `engine`). Le altre chiavi: `jump` (il giocatore salta), `pickup` (oggetto
  raccolto), `checkpoint` (punto di controllo raggiunto), `hit` (un'entità
  viene colpita).
- Alcuni componenti hanno il loro suono: il Tiratore («Suono», allo sparo),
  l'Attacco (quando va a segno), il Giacimento (a ogni gesto di raccolta),
  l'Operaio («Suono della costruzione»), il Guaritore, lo Schieramento
  («Allarme»). In strategia, questi suoni vengono riprodotti solo se il
  giocatore vede la loro origine (nella vista, fuori dalla nebbia), e uno
  stesso suono non riparte prima di 0,12 s:
  `self.engine.sound.play_at(percorso, x, y)` fa lo stesso in uno script.
- `orvyx.core.sfx` fabbrica effetti sonori con il codice (WAV):
  `sfx.write_all(cartella)` scrive ascia, piccone, raccolta, schizzo,
  martello, spade, arco, catapulta, corno e cura; i mattoni (`noise`,
  `tone`, `decay`, `lowpass`, `mix`…) ne fanno altri.

`"font"` (sezione `engine`) sceglie il carattere dei testi: un nome di
carattere, o un file `.ttf` del progetto (consigliato: viaggia con il gioco).

## Particelle {#particules}

Il componente «Particelle» emette un effetto: fuoco, fumo, neve, pioggia,
acqua, scintille o polvere. «Tutto lo schermo» copre la zona visibile (neve,
pioggia); altrimenti l'emettitore segue l'entità, nella zona Larghezza ×
Altezza.

Scegliere l'effetto nell'ispettore mostra le sue impostazioni, che poi si
modificano senza codice:

| Impostazione | Effetto |
|---|---|
| Particelle al secondo | portata (emissione continua) |
| Velocità | velocità media di partenza (pixel al secondo) |
| Direzione (°) | direzione media: 0 a destra, 90 verso l'alto, -90 verso il basso |
| Dispersione (°) | angolo in cui partono le particelle (0: tutte nella direzione, 360: ovunque) |
| Durata (s) | durata di vita media |
| Dimensione all'inizio, alla fine | lato di una particella, in pixel |
| Colore all'inizio, alla fine | colori (l'effetto mantiene le sue dissolvenze di comparsa e scomparsa) |
| Gravità | accelerazione verso il basso (negativa: verso l'alto) |
| Emissione | continua, o a raffiche: «Per raffica» particelle ogni «Raffica ogni (s)» secondi (0: una sola raffica) |

Un'impostazione che non si tocca mantiene il valore dell'effetto; cambiare
effetto riporta tutte le impostazioni a quelle del nuovo effetto. Le
impostazioni dell'emettitore «Meteo» di una scena si applicano alla sua neve
o alla sua pioggia.

Anche alcuni componenti di strategia emettono particelle: la **Scia** di un
Tiratore (`fire`: una freccia infuocata, `smoke`: il fumo di una palla di
cannone), l'**Effetto della costruzione** dell'Operaio (una raffica a ogni
colpo di martello, ai piedi del cantiere) e **Brucia** dell'Edificio: sotto
metà vita è in fiamme, distrutto la sua rovina fuma per 20 s. In uno script,
`particles.emit(…, front=(x, y))` disegna le particelle alla profondità del
punto `(x, y)` (davanti all'edificio da cui salgono).

Su una mappa, anche un oggetto (punto o zona) con la proprietà `particules`
emette un effetto (`debit`: particelle al secondo); `hauteur` (pixel) alza il
punto di emissione sullo schermo, in cima a un camino ad esempio. In
isometrico, le particelle si muovono sullo schermo: il fumo sale dritto, la
neve cade dritta, qualunque sia l'orientamento della mappa.

### Anteprima {#apercu}

Il pulsante **Anteprima…** del componente apre una finestra che anima
l'effetto, con cursori per la larghezza, l'altezza, la portata, la velocità,
la durata, le dimensioni e la gravità:

- ogni modifica si applica subito alla scena (l'ispettore segue), e si
  annulla con Ctrl+Z — un trascinamento di cursore si annulla in un colpo
  solo;
- **Pausa** blocca l'animazione, **Riproduci di nuovo** riparte da zero,
  **Raffica** emette subito una raffica;
- un effetto «tutto lo schermo» è mostrato in una cornice delle dimensioni
  della vista del gioco (finestra del progetto, zoom della telecamera
  principale).

L'anteprima simula le particelle esattamente come il motore: ciò che vi si
regola è ciò che si vedrà in gioco.

## Meteo {#meteo}

La neve e la pioggia «tutto lo schermo» di una scena sono il suo **meteo**.
Una scena che non ne ha non ne mostra: nella demo, la neve si ferma entrando
in casa e riprende uscendo.

Durante la partita, il meteo cambia fino al cambio di scena successivo:

- con una **zona** della mappa, quando il giocatore vi entra:

    | Proprietà | Valore |
    |---|---|
    | `meteo` | `neige` (neve), `pluie` (pioggia) o `aucune` (nessuno) |
    | `intensite` | 1: normale (predefinito), 0,5: leggero, 2: tempesta (3 al massimo) |
    | `fondu` | durata della transizione in secondi (1 per impostazione predefinita, 0: immediata) |

- con uno **script**:

    ```python
    self.weather("pluie", intensity=2, fade=3)   # un temporale arriva in 3 s
    self.weather(None)                           # il tempo si rasserena
    ```

L'intensità moltiplica la portata dell'effetto. Passare dalla neve alla
pioggia fa sparire l'una mentre arriva l'altra. Perché un meteo duri da una
scena all'altra, uno script può annotarlo in `self.game` e rimetterlo nel suo
`start()`.

## Illuminazione ed effetti dello schermo {#eclairage-et-effets-decran}

Una scena può avere la sua **atmosfera**: un'entità con un componente
**Atmosfera** regola la luce e l'aspetto di tutta l'immagine.

| Impostazione | Effetto |
|---|---|
| Luce ambientale | dove nessuna lampada illumina: bianco per il pieno giorno, blu scuro per la notte, arancione per il crepuscolo |
| Alone delle lampade | bagliore che le lampade aggiungono ai colori che illuminano (0: nessuno) |
| Vignettatura | bordi dello schermo scuriti dolcemente, da 0 a 1 |
| Saturazione | 0: bianco e nero, 1: normale, di più: colori più vivi |
| Contrasto, Luminosità | 1: normale |
| Tinta | colore moltiplicato su tutta l'immagine (bianco: nessuna) |

Le **lampade** illuminano la scena scurita:

- un'entità con un componente **Luce** (colore, portata in pixel, intensità,
  tremolio per una fiamma, spostamento): la lampada la segue, una torcia
  portata dall'eroe ad esempio;
- un oggetto della mappa (punto o zona) con la proprietà `lumiere`:

    | Proprietà | Valore |
    |---|---|
    | `lumiere` | un colore (`#ffb860`) o `oui` per una luce calda |
    | `rayon` | portata, in pixel della mappa (predefinito: la dimensione dell'oggetto, almeno 64) |
    | `intensite` | 1 per impostazione predefinita, fino a 3 |
    | `scintillement` | da 0 (fissa) a 1 (fiamma molto viva) |

L'interfaccia (barre della vita, menu, dialoghi) non viene scurita. Una scena
senza atmosfera né lampade è disegnata così com'è, senza costi aggiuntivi.

Uno **script** cambia l'atmosfera, di colpo o poco a poco:

```python
self.ambience({"ambient": "#202848", "vignette": 0.5}, fade=5)   # la notte cala in 5 s
self.ambience(None)                                              # ritorno a quella della scena
```

## Azioni senza script {#actions-sans-script}

Le zone della mappa e i [dialoghi](#choix-conditions-et-actions) (e presto i
menu e l'IA) agiscono sul gioco senza script, con **azioni** scritte in
JSON. Una porta, ad esempio, nella proprietà `action` di una zona:

```json
{"action": "goto", "scene": "scenes/maison.scene", "spawn": "Entrée"}
```

Più azioni si scrivono in un elenco; vengono eseguite in ordine.

| Azione | Impostazioni | Effetto |
|---|---|---|
| `set` | `var`, `value` (vero per impostazione predefinita), `entity` | cambia una variabile |
| `add` | `var`, `value` (1 per impostazione predefinita), `entity` | aggiunge un numero a una variabile |
| `toggle` | `var`, `entity` | passa una variabile da vero a falso, o il contrario |
| `goto` | `scene`, `spawn`, `fade`, `fade_color` | va in una scena, all'oggetto della mappa `spawn`, con una dissolvenza (vedi [Transizioni di scena](#transitions-de-scene)) |
| `sound` | `path`, `volume` | riproduce un suono del progetto |
| `camera_shake` | `intensity`, `duration` | fa tremare la vista (vedi [Telecamera](#camera)) |
| `remove` | `entity` (quella dell'azione per impostazione predefinita) | la toglie dal gioco per sempre: un oggetto raccolto (vedi [Salvataggio](#sauvegarde)) |
| `dialog` | `key`, `entity`, `speaker` | apre un dialogo del file di lingua |
| `open_menu` | `menu` (`title`, `pause`, `options`, o un menu del progetto) | apre un [menu](#menus-a-soi) |
| `close_menu` | `all` | chiude il menu in cima (`all`: tutti) |
| `move` | `entity`, `x`/`y`, `to` o `dx`/`dy`, `keep` | sposta un'entità; con `"keep": true`, vi resta quando si torna nella scena o si riprende la partita |
| `weather` | `effect`, `intensity`, `fade` | cambia il meteo |
| `save` | `slot` | salva la partita |
| `quit` | | esce dal gioco |
| `call` | `entity`, `method`, `args` | chiama un metodo degli script dell'entità |
| `emit` | `event`, `args` | pubblica un evento del motore |
| `damage` | `amount` (1 per impostazione predefinita), `entity` (il giocatore per impostazione predefinita) | toglie vita (vedi [Vita e danni](#vie-et-degats)) |
| `heal` | `amount` (tutta la vita per impostazione predefinita), `entity` (il giocatore per impostazione predefinita) | restituisce vita |
| `new_game` | | avvia una nuova partita |
| `load_game` | `slot` | carica il salvataggio (menu di sconfitta) |
| `give`, `take`, `use_item` | `item`, `count` | oggetti del giocatore (vedi [Inventario](#inventaire)) |
| `buy`, `sell`, `shop` | `item`, `price`, `count`; `items`, `sell`, `title` | acquisto, vendita, negozio (vedi [Denaro e negozio](#monnaie-et-boutique)) |
| `quest_start`, `quest_step`, `quest_done` | `quest`, `step` | missioni del giocatore (vedi [Diario delle missioni](#journal-de-quetes)) |
| `restart` | | ricomincia la scena, con il giocatore curato |
| `continue` | | carica il salvataggio |
| `wait` | `seconds` | aspetta prima delle azioni successive (il tempo si ferma quando il gioco è in pausa) |
| `graph` | `path`, `event` (`start` per impostazione predefinita) | esegue un [grafo di nodi](#graphes-de-nuds) |
| `boost` | `factor` (2 per impostazione predefinita), `duration` (0,3 s per impostazione predefinita), `entity` (il giocatore per impostazione predefinita) | il giocatore scatta: la sua velocità viene moltiplicata per un breve istante |
| `fire` | `entity` (`self` per impostazione predefinita) | l'entità spara subito con il suo componente Tiratore |
| `shooter` | `entity` (il giocatore per impostazione predefinita), qualsiasi impostazione del Tiratore (`count`, `spread`, `cooldown`…) | cambia lo sparo dell'entità: un potenziamento raccolto |
| `scroll` | `x`, `y` (pixel al secondo) | cambia lo scorrimento automatico della vista (0: si ferma, per un boss) |
| `spawn` | `prefab`; `at` (oggetto della mappa o entità, `self` per impostazione predefinita), `x`, `y` (spostamento), `name` | fa comparire una copia di un [modello di entità](#modeles-dentites-et-generateurs) |
| `spawner` | `entity` (`self` per impostazione predefinita), `run` (`true`, `false` o `"restart"`) | avvia, ferma o fa ricominciare un Generatore |
| `wave` | — | fa partire subito la prossima ondata di generatori |
| `build` | `prefab`, `entity` (la postazione, `self` per impostazione predefinita), `free` | costruisce una torre su una postazione, pagandola (tranne con `free`) |
| `upgrade_tower` | `entity` (`self` per impostazione predefinita) | potenzia una torre costruita, pagando il potenziamento |
| `sell_tower` | `entity` (`self` per impostazione predefinita) | vende una torre costruita: torna una parte del suo prezzo |
| `race` | `run` (`true` per impostazione predefinita, o `false`) | fa partire la [gara](#tours-de-piste) (cronometri a zero) o la ferma |
| `effect` | `kind`, `duration` (3 per impostazione predefinita), `strength`, `entity` (il giocatore per impostazione predefinita) | dà un [effetto](#effets): `slow`, `haste`, `poison`, `regen` o `stun` |
| `cure` | `kind` (tutti senza), `entity` (il giocatore per impostazione predefinita) | toglie un effetto |
| `score` | `points` | aggiunge punti al [punteggio](#score-et-meilleurs-scores) (negativo: ne toglie) |
| `record_score` | `board` (`main` per impostazione predefinita) | fa entrare il punteggio nella classifica dei migliori punteggi |
| `rumble` | `strength` (da 0 a 1, 1 per impostazione predefinita), `duration` (secondi, 0,5 per impostazione predefinita) | fa vibrare il [controller](#manette), tranne se il giocatore ha disattivato le vibrazioni |
| `difficulty` | `level` (`easy`, `normal`, `hard`) | livello del computer per questa partita e le successive (al posto di quello degli Schieramenti); in un menu del titolo, prima di `new_game`: `[{"action": "difficulty", "level": "hard"}, {"action": "new_game"}]`; la variabile `difficulty` lo indica |
| `send_units` | `to` (oggetto della mappa), `camp` (2 per impostazione predefinita) | manda le unità da combattimento di uno schieramento verso quel punto, attaccando lungo la strada (vedi [Strategia in tempo reale](#strategie-en-temps-reel)) |

Le variabili sono quelle degli script: la memoria della partita
(`self.game`), o quella di un'entità (`self.state`) quando `entity` la
nomina. In `entity`, `"self"` è l'entità da cui viene l'azione, `"player"` il
giocatore. Sono salvate con la partita.

**Condizioni**: `"if"` su un'azione la esegue solo se la condizione è vera
(altrimenti, quelle di `"else"`):

```json
[{"action": "goto", "scene": "scenes/maison.scene", "if": "cle_trouvee",
  "else": {"action": "dialog", "key": "porte_fermee"}},
 {"if": {"if": "pieces", "ge": 10}, "then": [{"action": "add", "var": "pieces", "value": -10}]}]
```

Una condizione è un nome di variabile (`"cle_trouvee"`, o `"!cle_trouvee"`
per il contrario), un confronto `{"if": "pieces", "ge": 10}` (`eq`, `ne`,
`lt`, `le`, `gt`, `ge`, `in`), `{"not": …}`, `{"all": [...]}`,
`{"any": [...]}`, o un test del motore:
`{"check": "scene", "scene": "scenes/maison.scene"}`,
`{"check": "in_zone", "zone": "Pré"}`, `{"check": "saved"}`,
`{"check": "has_item", "item": "cle"}`,
`{"check": "quest_active", "quest": "pont"}` (`quest_done`: terminata),
`{"check": "player_near", "distance": 40}` (il giocatore è a meno di 40
pixel dall'entità; `player_far`: a più di),
`{"check": "health_below", "percent": 30}`, `{"check": "waves_done"}`
(l'ultima ondata è finita), `{"check": "race_finished"}` (il giocatore ha
tagliato il traguardo), `{"check": "camp_defeated", "camp": 2}` (questo
schieramento non ha più né unità né edifici), `{"check": "controller"}` (è
collegato un controller), `{"check": "has_effect", "kind": "poison"}` (il
giocatore ha questo [effetto](#effets)), `{"check": "has_scores"}` (la
classifica dei migliori punteggi non è vuota) e `{"check": "new_record"}`
(l'ultimo punteggio la batte). Le transizioni dell'IA hanno in più
`sees_player`, `timer` (`seconds`) ed `event` (`event`), vedi [Stati e
transizioni](#etats-et-transitions).

Un'azione sconosciuta o che fallisce è scritta nella console (con la zona da
cui viene); le successive vengono eseguite comunque. Anche uno script può
usarle: `self.run([...])`, `self.check(condizione)`.

### Grafi di nodi {#graphes-de-nuds}

Le stesse azioni e condizioni, in nodi collegati con il mouse in
[LogicEd](editeur.md#logiced): file `logic/*.graph` (JSON). Un grafo inizia
con uno o più **eventi** con un nome; l'azione `graph` ne esegue uno:

```json
{"action": "graph", "path": "logic/porte.graph", "event": "start"}
```

| Nodo | Porte | Traduzione |
|---|---|---|
| Evento | un'uscita | punto di partenza, con un nome (`start`…) |
| Azione | entrata, uscita | l'azione stessa (tutta la tabella sopra) |
| Condizione | entrata, «se», uscite «vero» e «falso» | `{"if": …, "then": […], "else": […]}` |
| Sequenza | entrata, uscite 1, 2… | le uscite una dopo l'altra |
| Attesa | entrata, uscita | `{"action": "wait", "seconds": …}` |
| Test, Non, Tutte, Almeno una | valori | una condizione, `not`, `all`, `any`, collegata al «se» di una Condizione |

Un nodo raggiunto da due percorsi è tradotto due volte; un ciclo è un errore.
Un'attesa in una sequenza ritarda anche le uscite successive. La traduzione
avviene al caricamento: il gioco esegue normali elenchi di azioni, e un grafo
modificato viene riletto alla chiamata successiva.

**Collegare un grafo al gioco**, senza azione `graph`:

- su un'**entità**, con il componente «Logic» (impostazione `graph`):
  l'entità è il `self` delle sue azioni. I suoi eventi:

    | Evento | Quando |
    |---|---|
    | `start` | la scena è appena stata caricata |
    | `pressed:dash` | l'azione di input `dash` è appena stata premuta (vedi [Comandi](#commandes)) |
    | `held:dash` | è tenuta premuta (a ogni fotogramma) |
    | `released:dash` | è appena stata rilasciata |
    | `enter:Pont`, `exit:Pont` | il giocatore entra nella zona della mappa «Pont», ne esce |

    Durante un dialogo o un menu, le azioni di input non attivano nulla.

- su una **zona** di TileMapEd, con la proprietà `graphe`: i suoi eventi
  `enter` ed `exit` vengono eseguiti quando il giocatore vi entra e ne esce,
  come `action` e `action_sortie` (che restano valide, da sole o con un
  grafo).

Nella demo, l'eroe scatta con Maiusc (o il pulsante B) grazie al grafo
`logic/heros.graph`: `pressed:dash` → Condizione («non sta già scattando»)
→ `set fonce` → `boost` → suono → Attesa 0,6 s → `set fonce false`. La
porta della casa è il grafo `logic/porte_maison.graph`: `enter` → `goto`.

Mentre il gioco avviato con F5 è in esecuzione, i nodi appena eseguiti **si
illuminano** in LogicEd. La [verifica del progetto](editeur.md#verifier-le-projet)
segnala un'azione di input sconosciuta (`pressed:foncer` senza azione
`foncer`), una zona con nome che non è nelle mappe della scena, e un grafo
di zona assente o senza evento `enter` né `exit`.

## Script {#scripts}

Il componente «Script» indica un file `.py` del progetto. Definisce una
classe derivata da `Behaviour`; il motore chiama i suoi metodi:

```python
from orvyx.runtime.script import Behaviour


class Coffre(Behaviour):
    def on_interact(self, player):          # tasto Azione davanti all'entità
        if self.state.get("ouvert"):
            self.say("Le coffre est vide.")
        else:
            self.state["ouvert"] = True     # conservato se si torna
            self.burst("étincelles")
            self.say("Tu trouves une épée !")
        return True                         # lo script se n'è occupato
```

| Metodo | Chiamato quando |
|---|---|
| `start()` | la scena comincia |
| `update(dt)` | a ogni fotogramma (non durante la pausa) |
| `on_interact(player)` | il giocatore preme Azione davanti all'entità |
| `on_zone_enter(zone)`, `on_zone_exit(zone)` | l'entità entra in una zona, ne esce |
| `on_collision(other)` | l'entità tocca un muro o un'altra entità |
| `on_dialog_end(key)` | un dialogo dell'entità si chiude |
| `stop()` | la scena finisce |
| `on_reload()` | il file dello script è appena stato modificato e riletto (vedi sotto) |

Scorciatoie: `self.say(...)`, `self.talk(chiave)`, `self.burst(effetto)`,
`self.emit(effetto)`, `self.weather(meteo)`, `self.play_sound(file)`,
`self.move_to(x, y)`, `self.find(nome)`, `self.player`,
`self.text(chiave)`, `self.run(azioni)`, `self.check(condizione)`,
`self.pressed(azione)`, `self.held(azione)`. `self.state` è la memoria
dell'entità, `self.game` quella della partita (missioni); «Nuova partita» le
svuota. Il salvataggio le conserva, a condizione di metterci valori
semplici: numeri, testi, `True`/`False`, `None`, liste e dizionari. Il resto
(un'entità, un oggetto Python) non viene salvato, con un avviso nella
console. Uno script può importare i suoi vicini della stessa cartella.

Un errore in uno script è scritto nella console (file e riga) e ferma solo
quello script; il gioco continua. Il dettaglio delle classi è nell'[API del
motore](../api/runtime.md).

### Modificare uno script mentre il gioco è in esecuzione {#modifier-un-script-pendant-que-le-jeu-tourne}

Quando un file `.py` di una cartella di script viene salvato, il gioco
avviato con F5 lo rilegge in meno di un secondo, senza riavviarsi:

- i comportamenti di quello script vengono sostituiti dalla nuova versione;
- mantengono i loro attributi (`self.compteur`…) e il loro `self.state`;
- `start()` non viene richiamato, `on_reload()` sì;
- un modulo vicino modificato (`outils.py`) fa rileggere gli script della
  cartella;
- uno script fermato da un errore riprende appena viene corretto.

Se la nuova versione contiene un errore, la vecchia continua e l'errore
compare nella console. I file `lang/*.json` vengono riletti allo stesso
modo: una battuta corretta compare al dialogo successivo.

Un gioco esportato non sorveglia i suoi file.

## Screenshot {#captures-decran}

`orvyx.runtime.capture` gioca il gioco per qualche secondo, senza aprire
finestre, e salva l'immagine in PNG (immagini della documentazione, test):

```python
from orvyx.runtime import capture
from pyglet.window import key

capture.capture("mon_jeu", "village.png", seconds=2, actions={
    0.1: lambda engine: engine.input.on_key_press(key.ENTER, 0),   # «Nuova partita»
})
```

Senza schermo (server, integrazione continua), il disegno avviene fuori
schermo tramite EGL; basta importare `orvyx.runtime` prima di
`pyglet.window`. Le mappe isometriche si catturano allo stesso modo.
