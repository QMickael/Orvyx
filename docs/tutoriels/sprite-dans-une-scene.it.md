# Uno sprite in una scena

Disegniamo una moneta in **SpritEd**, poi la mettiamo nella scena con
**ScenEd**.

## 1. Disegnare lo sprite {#1-dessiner-le-sprite}

1. Apri **SpritEd** (barra a sinistra).
2. **File → Nuovo sprite…** (++ctrl+n++): scegli una dimensione (i pulsanti
   da 8×8 a 128×128 la compilano con un clic), il numero di fotogrammi
   dell'animazione e uno sfondo trasparente.
3. Disegna con la **Matita** (++p++): clic sinistro per il colore principale,
   clic destro per il colore secondario; ++x++ li scambia. Il **Riempimento**
   (++f++), la **Linea** (++l++), il **Rettangolo** (++r++) e il **Cerchio**
   (++c++) sono nella barra degli strumenti.
4. La rotellina zooma; **Adatta alla vista** (++ctrl+0++) reinquadra lo
   sprite.

I colori che riusi spesso si conservano nel pannello **Colori preferiti**
(clic su una casella vuota per riempirla).

## 2. Salvarlo nel progetto {#2-lenregistrer-dans-le-projet}

**File → Salva** (++ctrl+s++) e scegli `assets/sprites/moneta.png` nella
cartella del progetto. Poi ++ctrl+s++ riscrive questo file senza chiedere
nulla; **File → Salva con nome…** (++ctrl+shift+s++) ne crea un altro.

!!! warning "Cosa viene salvato"
    Il salvataggio produce un **PNG con tutti i livelli uniti**: i livelli
    non vengono conservati. Uno sprite di un solo fotogramma dà un PNG di quel
    fotogramma; uno sprite animato, uno **spritesheet** (tutti i fotogrammi
    affiancati, sulla stessa griglia dello spritesheet importato, se viene da
    uno).

### Ritoccare uno spritesheet esistente {#retoucher-une-planche-existante}

**File → Apri** apre un'immagine come uno sprite di un solo fotogramma. Per
uno spritesheet (ad esempio 3 fotogrammi × 4 direzioni da 16 px), **File →
Importa uno spritesheet…** chiede la dimensione di un fotogramma — dedotta
dalla dimensione dello spritesheet — e lo taglia in fotogrammi
dell'animazione, da sinistra a destra e poi dall'alto in basso. ++ctrl+s++
riscrive poi lo spritesheet con la stessa disposizione, e SpritEd lo ritaglia
alla successiva apertura dell'editor.

## 3. Metterlo nella scena {#3-le-placer-dans-la-scene}

Apri **ScenEd**. Nel pannello **Progetto** (sotto la gerarchia), espandi
`assets/sprites`:

- **trascina** `moneta.png` nella vista: viene creata un'entità «moneta» nel
  punto in cui la rilasci, con un componente **Sprite** che mostra
  l'immagine;
- oppure fai **doppio clic** sul file: l'entità viene creata al centro della
  scena.

Per cambiare l'immagine di un'entità esistente, trascina un file sul campo
**Risorsa** del suo componente Sprite, nell'**Ispettore**, oppure usa il suo
pulsante «…». Il percorso viene salvato relativo al progetto
(`assets/sprites/moneta.png`), che resta così spostabile.

## 4. Regolare {#4-ajuster}

Nell'Ispettore:

- **Transform**: posizione, rotazione, scala (una moneta di 16 px in scala 3
  misura 48 px nella scena);
- **Sprite**: opacità e tinta;
- **Aggiungi un componente**: collider, corpo rigido, script…

Nella vista, lo strumento **Seleziona** (++q++) sposta l'entità; le sue
maniglie la ridimensionano (se ha un collider) o la ruotano. Attiva la
**calamita** per agganciare le posizioni alla griglia. ++ctrl+z++ annulla.

Salva la scena con ++ctrl+s++.
