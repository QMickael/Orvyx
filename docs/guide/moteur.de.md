# Die Spiel-Engine

„Spiel starten“ (F5) öffnet das Projekt in einem pyglet-Fenster. „Ab dieser
Szene starten“ (Umschalt+F5, in ScenEd) öffnet es direkt in der angezeigten
Szene, ohne Titelmenü; `orvyx run PROJEKT --scene scenes/haus.scene` tut
dasselbe.

Die Engine liest, was die Editoren erzeugt haben: Es gibt nichts zu
programmieren, um eine Figur laufen, sprechen oder durch eine Tür gehen zu
sehen. Diese Seite sagt, was sie liest und wo man es einstellt.

!!! note "Namen in den Dateien"
    Die Schlüsselwörter der Engine (Tags wie `joueur`, Karteneigenschaften
    wie `cible`, die Namen der Aktionen und Bedingungen) werden so
    geschrieben, wie sie sind, unabhängig von der Sprache des Editors oder
    des Spiels. Die Demos und viele Beispiele verwenden französische Namen
    (`Pont`, `ancien`, `pieces`…): Es sind einfach vom Projekt gewählte
    Namen.

## Wer ist wer {#qui-est-qui}

| Rolle | Woran die Engine sie erkennt (ScenEd) |
|---|---|
| Spieler | Komponente „Spielersteuerung“ oder Tag `joueur` / `player` |
| NSC | Tag `pnj` / `npc` oder Komponente „Gehirn“ ohne Gegner-Tag |
| Gegner | Tag `ennemi` / `enemy` |
| Objekt | Entität mit einem Sprite, ohne eine der Rollen oben (Truhe, Dekor) |

Der Spieler bewegt sich mit den Pfeiltasten, ZQSD, WASD oder einem
Controller, mit der Geschwindigkeit seiner „Spielersteuerung“. Eine
„Animation“ animiert ihn; eine Haupt-„Kamera“ folgt ihm.

### Jump'n'Run {#jeu-de-plateforme}

Wenn das Projekt die **Schwerkraft** aktiviert (Starter oder **Spiel →
Spieleinstellungen**) und der Spieler einen nicht statischen „Starrkörper“
hat, steuert er sich wie in einem Jump'n'Run: Die Pfeile regeln nur seinen
Lauf, die Schwerkraft lässt ihn fallen, und die Aktion `jump` (Leertaste, A)
lässt ihn springen. In seiner „Spielersteuerung“:

- **Sprunghöhe**: in Pixeln (standardmäßig 72), unabhängig von der
  Schwerkraft;
- **Sprünge in der Luft**: 1 für einen Doppelsprung, standardmäßig 0.

Der Sprung ist nachsichtig, wie in den meisten Spielen des Genres: Er gelingt
noch eine Zehntelsekunde nach dem Verlassen einer Kante, und ein Druck kurz
vor der Landung springt gleich bei der Landung. Die Taste beim Aufstieg
loszulassen ergibt einen kürzeren Sprung. Boden ist alles, worauf er steht:
die Mauern der Karte (Kollisionsebene) und andere Körper. Gibt man dem
Spieler eine „Reibung“ von null, bleibt er nicht an Mauern kleben.

Die Animation spielt `jump` beim Aufstieg und `fall` beim Fallen, wenn das
Spritesheet sie hat (sonst `walk` oder `idle`).

**Einen Gegner zerquetschen**: Ein Spieler, der auf einem Gegner mit
Gesundheit landet, zieht ihm **Schaden beim Landen auf einem Gegner** Punkte
ab (standardmäßig 1) und prallt ab, ohne von dessen Kontaktschaden verletzt
zu werden. Bei 0 verletzt ihn der Gegner wie gewohnt. Die Engine
veröffentlicht `health.stomp` (Spieler, Gegner).

Mauern, die die Karte als `traversable` markiert, sind Plattformen, durch
die man von unten hindurchkommt (siehe [Mauern, Bereiche und
Türen](#murs-zones-et-portes-tilemaped)).

### Bewegliche Plattformen {#plateformes-mobiles}

Die Komponente **Bewegliche Plattform** lässt eine Entität von selbst hin-
und herfahren, ohne Skript:

- **Weg**: ein Polygon der Karte (seine Eckpunkte in Reihenfolge) oder
  Punkte namens „Trajet 1“, „Trajet 2“… (das Feld lautet dann „Trajet“), wie
  die Patrouille der KI. Sie startet an ihrer Position und fährt zum ersten
  Punkt;
- ohne Weg **Abstand X** und **Abstand Y**: Sie fährt von ihrer Position bis
  zu diesem Abstand und kehrt dann zurück;
- **Geschwindigkeit** in Pixeln pro Sekunde, **Pause** an jedem Ende;
- **Am Ende**: auf demselben Weg zurück, von vorn beginnen, anhalten oder
  verschwinden;
- **Aktionen am Ende des Wegs**: ausgeführt, wenn sie endgültig angekommen
  ist (anhalten, verschwinden); ein Tower-Defense-Gegner kostet dort ein
  Leben.

Mit einem Collider („Box-Collider“, ohne „Starrkörper“ oder mit einem
statischen Körper) ist sie eine bewegliche Mauer: Der darauf stehende
Spieler wird mitgenommen, ob sie seitwärts, nach oben oder nach unten fährt.
Ihre Unterentitäten (ihr Bild) folgen ihr. Die
[Projektprüfung](editeur.md#verifier-le-projet) meldet einen Weg, der in den
Karten nicht gefunden wird.

### Die Demo „Hop Hop“ {#la-demo-hop-hop}

Orvyx wird mit einer Jump'n'Run-Demo geliefert, im Ordner
`orvyx/examples/platformer` des installierten Pakets: drei Level, ein
Titelmenü, ein HUD, das die Münzen zählt (`menus/hud.json`), und ein
Siegesbildschirm (`menus/victory.json`). Darin steckt alles oben Genannte:
Sprung, durchlässige Bretter, bewegliche Plattformen (darunter ein
Aufzug), Stacheln, Abgründe, Kontrollpunkt-Fahnen, Schleime zum
Draufspringen, Münzen und Herzen. Öffnen Sie sie im Editor, um zu sehen, wie
sie gemacht ist, oder kopieren Sie sie, um von ihr auszugehen.

Ihre Level sind als Text beschrieben, mit den Bausteinen der Vorlage
**Jump'n'Run** (Modul `orvyx.core.platformer_template`): ein Zeichen pro
Zelle (`#` Boden, `=` Brett, `^` Stacheln, `o` Münze, `E` Schleim,
`M` bewegliche Plattform, `C` Fahne, `D` Tür, `P` Start). Dieselbe Funktion
schreibt das erste Level eines neuen Jump'n'Run-Projekts.

## Animationen {#animations}

Die Komponente **Animation** wählt das angezeigte Bild einer Entität danach,
was sie tut (`idle` stehend, `walk` gehend, `attack` angreifend, `jump` und
`fall` in der Luft in einem [Jump'n'Run](#jeu-de-plateforme), `death` einmal
von ihrem Körper abgespielt, wenn sie stirbt, siehe [Sterben](#mourir)), und
nach der Richtung, in die sie schaut (`down`, `left`, `right`, `up`). Der
Spieler und die von der KI gesteuerten Entitäten tun das von selbst. Ihr
**Spritesheet** ist:

- eine `.oanim`-Datei, gemacht im Bereich **Animationen** von SpritEd: freie
  Aufteilung, Bilder und Dauer jedes Bildes pro Richtung, Schleife oder
  nicht;
- oder ein in **Spalten** × **Zeilen** zerlegtes Bild (eine Zeile pro
  Richtung), mit der Liste der Spalten jeder Animation und einer Rate in
  Bildern pro Sekunde.

**Acht Richtungen**: Ein Spritesheet kann auch die Diagonalen `down_left`,
`down_right`, `up_left` und `up_right` haben (in „Richtungen der Zeilen“, zum
Beispiel `down,down_left,left,up_left,up,up_right,right,down_right`). Beim
Gehen ergibt sich die Richtung dann aus der Bewegung **auf dem Bildschirm**:
die Diagonale, wenn das Spritesheet sie hat, sonst die nächste der vier. Im
Stand behält das Bild die Richtung seines letzten Schritts.

## Kamera {#camera}

Die Hauptkamera (Komponente **Kamera** mit angehakter „Hauptkamera“, oft
unter dem Spieler platziert) liefert die Ansicht des Spiels: ihren Zoom, ihre
Hintergrundfarbe und die Art, wie sie dem Spieler folgt:

| Einstellung | Wirkung |
|---|---|
| Glättung der Verfolgung (s) | die Ansicht holt den Spieler sanft ein: in dieser Zeit legt sie etwa zwei Drittel des Wegs zurück (standardmäßig 0,15 s; 0: sie klebt am Spieler) |
| Breite und Höhe der toten Zone | Rechteck in der Mitte der Ansicht, in Weltpixeln, in dem sich der Spieler bewegt, ohne dass die Ansicht folgt (0: keine); ScenEd zeichnet es gepunktet in den Rahmen der Kamera |
| Wackeln, wenn der Spieler getroffen wird (px) | die Ansicht zittert bei jedem erhaltenen Treffer eine Viertelsekunde (standardmäßig 3; 0: nie) |
| Automatisches Scrollen X und Y (px/s) | die Ansicht bewegt sich von selbst mit dieser Geschwindigkeit, ohne jemandem zu folgen, bis zum Kartenrand (Shoot 'em up, siehe [Schüsse und Scrollen](#tirs-et-defilement)); 0: sie folgt ihrer Entität |
| Freie Ansicht (Pfeile, Bildschirmränder) | die Ansicht folgt niemandem: Pfeile, Stick und die Maus am Fensterrand verschieben sie (Strategiespiel, siehe [Echtzeitstrategie](#strategie-en-temps-reel)) |
| Geschwindigkeit der freien Ansicht | in Bildschirmpixeln pro Sekunde (standardmäßig 480); in der freien Ansicht zoomt das **Mausrad** um den Punkt unter der Maus hinein und heraus, von der Hälfte bis zum Doppelten des eingestellten Zooms |
| Minikarte | eine kleine Weltkarte oben rechts (Strategiespiel, siehe [Karte und Nebel](#carte-et-brouillard)) |
| Nebel des Krieges | was die Einheiten und Gebäude des Spielers nicht sehen, ist verborgen (siehe [Karte und Nebel](#carte-et-brouillard)) |

Die Ansicht verlässt nie die Karte: Am Rand hält sie an und setzt sich
wieder in Bewegung, sobald der Spieler zur Mitte zurückkehrt. Eine Karte,
die kleiner als die Ansicht ist, wird zentriert. Bei der Ankunft durch eine
Tür und beim Fortsetzen eines Spielstands springt die Ansicht sofort auf den
Spieler, während der Bildschirm schwarz ist (siehe
[Szenenübergänge](#transitions-de-scene)).

Die Aktion `{"action": "camera_shake", "intensity": 6, "duration": 0.4}`
lässt die Ansicht zittern (`intensity` in Pixeln, standardmäßig 4; `duration`
in Sekunden, standardmäßig 0,3): eine Explosion, ein Steinschlag… Ein Skript
kann auch `self.engine.camera.shake(6, 0.4)` aufrufen.

### Parallaxe-Hintergrund {#fond-en-parallaxe}

Eine Entität mit einer Komponente **Parallaxe** ist eine Bildebene, die
langsamer scrollt als die Welt, wenn sich die Kamera bewegt: ein fester
Himmel, langsame Berge, etwas schnellere Hügel. Die Projektvorlage
**Jump'n'Run** hat zwei davon: einen Himmel mit Wolken und Hügel.

| Einstellung | Wirkung |
|---|---|
| Bild | das Bild der Ebene (PNG, JPEG); seine Größe wird mit der Skalierung des Transforms multipliziert |
| Horizontales / vertikales Scrollen | Anteil der Kamerabewegung, dem die Ebene folgt: 0, sie bleibt fest auf dem Bildschirm (ein Himmel); 0,5, sie bewegt sich halb so schnell wie die Welt; 1, wie die Welt; mehr als 1, schneller (ein Vordergrund) |
| Horizontal / vertikal wiederholen | das Bild wiederholt sich, um die ganze Ansicht zu bedecken, ohne Lücke zwischen zwei Kopien |
| Versatz X / Y | verschiebt die Ebene gegenüber der Position der Entität |
| Drift (px/s) | fortlaufendes Scrollen, auch wenn sich die Kamera nicht bewegt: vorbeiziehende Wolken (die Drift hält an, wenn das Spiel pausiert) |
| Tiefe | Reihenfolge der Ebenen: größer, weiter hinten |
| Vor der Szene | die Ebene liegt vor den Figuren (Laub im Vordergrund); sonst liegt sie hinter der Karte |
| Deckkraft | von 0 bis 1 |

**Platzierung**: Wenn die Ansicht die obere linke Ecke des Levels zeigt,
liegt die Ebene dort, wo die Entität in ScenEd platziert ist (die obere linke
Ecke des Bildes an der Position der Entität); danach gleitet sie gemäß ihrem
Faktor mit der Kamera. ScenEd zeigt die Ebenen in der Szene wie beim
Spielstart, wenn die Ansicht auf die Szene zentriert ist; die Ansicht zu
verschieben lässt sie wie im Spiel gleiten.

![Himmel und Hügel der Vorlage Jump'n'Run in ScenEd](images/parallaxe-scened.png)

## Verhalten von NSC und Gegnern {#comportements-des-pnj-et-des-ennemis}

Die Komponente **Gehirn** (*Brain*) lässt eine Entität ohne Skript handeln.
Man wählt ihr Verhalten im Inspektor:

| Verhalten | Was sie tut |
|---|---|
| Stillstehen | nichts |
| Umherstreifen | geht zu einem zufälligen Punkt ihres **Streifbereichs** (ein Kartenobjekt, im Feld benannt), sonst eines Kreises mit **Streifradius** um ihren Posten; hält **Pause** Sekunden an, beginnt von vorn |
| Patrouillieren | folgt dem **Patrouillenweg**: ein Polygon der Karte (seine Eckpunkte in Reihenfolge) oder Punkte namens „Ronde 1“, „Ronde 2“… (das Feld lautet dann „Ronde“); Pause an jedem Punkt |
| Hin und her | geht geradeaus (nach rechts, oder nach links, wenn sie nach links schaut) und kehrt an einer Mauer, einer anderen Entität oder, in einem Jump'n'Run, am Rand eines Abgrunds um |
| Den Spieler verfolgen | wenn sie ihn sieht (näher als **Sichtweite**, ohne Mauer dazwischen), läuft sie auf ihn zu; gibt auf, wenn er weiter weg ist als **Gibt auf ab** |
| Vor dem Spieler fliehen | wenn sie ihn sieht, flieht sie bis **Gibt auf ab** |
| Zum Posten zurückkehren | kehrt zu ihrer Startposition zurück und bleibt dort |

**In Ruhe** sagt, was eine verfolgende oder fliehende Entität tut, wenn der
Spieler nicht in Sicht ist: stillstehen, umherstreifen, patrouillieren, hin
und her gehen oder zum Posten zurückkehren. Sie geht mit **Geschwindigkeit**
und rennt mit **Laufgeschwindigkeit** (Pixel pro Sekunde). **Nach links
spiegeln** dreht ihr Bild um, wenn sie nach links geht (nach rechts
gezeichnetes Bild).

Mauern werden auf zwei Arten umgangen:

- **Wegfindung**: Wenn eine Mauer die gerade Linie zu ihrem Ziel schneidet
  (der verfolgte Spieler, ihr Posten, der nächste Punkt ihrer Patrouille
  oder ihres Umherstreifens), berechnet die Entität einen Weg darum herum
  (ein A\* auf einem aus den Mauern der Karten gewonnenen Raster).
  **Zelle der Wegfindung** regelt die Größe der Zellen (standardmäßig 8
  Pixel): kleiner, und die Entität kommt durch engere Gänge, aber die
  Berechnung dauert länger; 0 schaltet sie ab. Eine Zelle ist nur frei, wenn
  der Collider der Entität hineinpasst, ohne eine Mauer zu berühren. Der Weg
  wird neu berechnet, wenn sich der Spieler mehr als zwei Zellen vom Ziel
  entfernt.
- **Ausweichen**: Bei jedem Schritt schaut die Entität nach vorn und nimmt
  die freie Richtung, die der gewünschten am nächsten ist. So kommt sie an
  anderen Entitäten vorbei, und das tut sie, wenn kein Weg existiert (der
  Spieler ist zum Beispiel eingeschlossen).

Mit einem „Starrkörper“ und einem Collider hält die Physik sie auch an
Mauern auf, wie den Spieler. Während eines Dialogs mit ihr bleibt sie
stehen.

**In einem Jump'n'Run** (Schwerkraft des Projekts, nicht statischer
„Starrkörper“) fällt die Entität und bleibt am Boden: Sie zielt nur auf die
horizontale Position ihres Ziels (der Spieler, ihr Posten, ein Punkt ihrer
Patrouille), ohne Wegfindung, und hält an einer Mauer an. **Am Abgrund
umkehren** (standardmäßig angehakt) hält sie am Rand einer Plattform an,
statt sie fallen zu lassen; „Hin und her“ kehrt dort um, wie Gegner, die
eine Plattform abschreiten.

Um zu sehen, was jede KI denkt, starten Sie das Spiel mit der
Umgebungsvariable `ORVYX_DEBUG=ai`: Ihr Zustand steht über ihr, und der Weg,
dem sie folgt, wird in blauen Punkten gezeichnet.

In der Demo streift der Wolf des Waldes („Tanière du loup“) umher, verfolgt
den Helden, der sich nähert, und gibt auf, wenn er sich entfernt.

### Zustände und Übergänge {#etats-et-transitions}

Ein Gehirn kann auch von einem Verhalten zum anderen wechseln: Es ist eine
**Zustandsmaschine**, die man im Bereich **KI-Zustände** von ScenEd zeichnet
(unter der Ansicht, wenn die gewählte Entität ein Gehirn hat; **Ansicht →
KI-Zustände** öffnet ihn wieder). Der Graph ist der von
[LogicEd](editeur.md#logiced): ein Knoten pro Zustand, seine Eintritts- und
Austrittsaktionen als Knoten darunter, seine Übergänge als Verbindungen
(Mausrad: Zoom; mittlere Maustaste oder ++space++: Ansicht verschieben).

- **＋ Zustand** fügt einen Zustand hinzu; jeder hat einen **Namen** und ein
  **Verhalten** (die der Tabelle oben). Seine Einstellungen
  (Geschwindigkeit, Sichtweite, Patrouillenweg…) sind die der Komponente,
  solange man sie leer lässt. **Den Spieler ansehen**: Stillstehend dreht er
  sich zum Spieler, den er sieht.
- Der mit ▶ markierte Zustand ist der Startzustand (Schaltfläche ▶: der
  gewählte Zustand wird es).
- Ein **Übergang** führt von einem Zustand zu einem anderen, wenn seine
  Bedingung wahr ist: Das **+** eines Zustands zum Eingang eines anderen zu
  ziehen erstellt ihn, oder **＋** unter der Liste der Übergänge; den Ausgang
  eines Übergangs („→ Halte“) zu einem anderen Zustand zu ziehen leitet ihn
  um; ein Klick auf eine Verbindung wählt ihn. Die Bedingung wählt man aus
  einer Liste: Der Spieler ist nah oder fern (Pixel), in Sicht, die
  Gesundheit der Entität fällt unter einen Prozentsatz, eine im Zustand
  verbrachte Zeit (Sekunden), ein veröffentlichtes Ereignis (zum Beispiel
  `dialog.ended`, das Ende eines Dialogs mit ihr), eine Variable des Spiels
  oder der Figur… Die Übergänge werden in der Reihenfolge der Liste geprüft.
- **Beim Eintritt** und **Beim Austritt**: Aktionen (dieselben wie bei
  Bereichen und Dialogen, siehe [Aktionen ohne Skript](#actions-sans-script)),
  zum Beispiel einen Ton abspielen oder eine Variable ändern. Sie reihen sich
  als Knoten unter dem Zustand auf; ein Klick auf eine wählt sie in der
  Liste, wo sie eingestellt wird.

Ein Zustand, den kein Übergang erreicht, hat einen gelben Rand und wird über
dem Graphen gemeldet. Alles lässt sich rückgängig machen (++ctrl+z++).

**Ansicht → KI-Zustand im Spiel anzeigen**: Das aus dem Editor gestartete
Spiel schreibt über jede Entität den Zustand, in dem sie ist (oder, ohne
Zustände, was sie tut).

In der Demo bleibt der **Brückenwächter** auf seinem Posten, solange man die
Erlaubnis des Ältesten nicht hat; einmal beiseitegetreten, patrouilliert er
auf der Dorfstraße (Punkte „Ronde du garde 1“, „2“, „3“ der Karte), hält an
und dreht sich zum Helden, der sich nähert — man kann mit ihm sprechen —, und
nimmt dann seine Patrouille wieder auf, wenn sich der Held entfernt. Seine
drei Zustände:

| Zustand | Verhalten | Übergang |
|---|---|---|
| ▶ Au poste (auf Posten) | Stillstehen, den Spieler ansehen | zu Ronde, wenn seine Variable `ecarte` wahr ist |
| Ronde (Patrouille) | Patrouillieren („Ronde du garde“) | zu Halte, wenn der Spieler näher als 40 px ist |
| Halte (Halt) | Stillstehen, den Spieler ansehen | zu Ronde, wenn der Spieler weiter als 56 px entfernt ist |

In der Szenendatei sind das die Eigenschaften `states` und `start` der
Komponente:

```json
{"start": "Ronde", "states": [
  {"name": "Ronde", "behaviour": "patrol", "path": "Ronde du garde",
   "transitions": [{"to": "Halte", "when": {"check": "player_near", "distance": 40}}]},
  {"name": "Halte", "behaviour": "idle", "look": true,
   "enter": [{"action": "sound", "path": "assets/sounds/halte.wav"}],
   "transitions": [{"to": "Ronde", "when": {"check": "player_far", "distance": 56}}]}]}
```

## Leben und Schaden {#vie-et-degats}

Eine Entität hat Leben mit der Komponente **Gesundheit** (`Health`: aktuelles
und maximales Leben; die Leiste des Spielers ist oben links auf dem
Bildschirm). Sie verliert davon bei Kontakt mit einer Entität, die die
Komponente **Kontaktschaden** (`Damage`) hat:

| Einstellung | Standard | Wirkung |
|---|---|---|
| Schaden (`amount`) | 1 | pro Treffer abgezogene Lebenspunkte |
| Verletzt (`target`) | den Spieler | `player`, `enemies` (Entitäten mit Tag `ennemi`) oder `all` |
| Reichweite (`reach`) | 10 px | größter Abstand zwischen den beiden Collidern |
| Abklingzeit (`cooldown`) | 1 s | höchstens ein Treffer pro Abklingzeit, für jedes Opfer |
| Rückstoß (`knockback`) | 140 px/s | das Opfer wird zurückgestoßen (es braucht einen `RigidBody`); Mauern halten es auf |

Nach einem Treffer ist das Opfer kurz **unverwundbar** (Einstellung
„Unverwundbar nach einem Treffer“ seiner Gesundheit, standardmäßig 0,6 s) und
**blinkt** („Blinkt bei Treffer“). Bei 0 ist es tot: Es nimmt keine Treffer
mehr und verletzt niemanden mehr.

Ohne Komponente: die Aktionen `damage` und `heal` (siehe [Aktionen ohne
Skript](#actions-sans-script)), zum Beispiel eine heilende Quelle in der
Eigenschaft `action` eines Bereichs:

```json
[{"action": "heal"}, {"action": "sound", "path": "assets/sounds/confirm.wav"}]
```

### Angreifen {#attaquer}

Die Komponente **Angriff** (`Attack`) trifft eine Box vor der Entität, in
der Richtung, in die sie schaut: **Reichweite nach vorn** (standardmäßig
14 px) mal **Breite** (16 px), ab dem Rand ihres Colliders. Der Spieler greift
mit **J** oder **C** auf der Tastatur an, mit der Taste **X** des Controllers
(Eingabeaktion `attack`); nicht während eines Dialogs. Jedes getroffene Ziel
(Einstellung **Verletzt**: standardmäßig die Gegner) verliert **Schaden**
Punkte und weicht zurück; ein Partikelstoß (**Effekt**, standardmäßig Funken)
markiert den Treffer. **Abklingzeit** (0,4 s) trennt zwei Angriffe. Hat die
Animation der Entität **Angriffsbilder**, werden sie während des Schlags
abgespielt.

Für ein Kampfspiel (Beat 'em up) gibt es einige weitere Einstellungen:

- **Betäubt für** (0,2 s): Das getroffene Ziel bewegt sich nicht und greift
  nicht an und spielt seine **Bilder benommen**, falls es welche hat;
- **Ausholen**: Der Schlag erfolgt nach dieser Zeit (die Angriffsbilder
  laufen schon); ein in der Zwischenzeit erhaltener Treffer bricht ihn ab.
  Nützlich, damit man die Schläge eines Gegners kommen sieht;
- **Schläge in einer Kombo**: Ohne Warten aneinandergereihte Angriffe bilden
  eine Kombo (2. Schlag, 3. Schlag: **Bilder des 2. Schlags**, **des 3.
  Schlags**). Die ersten Schläge stoßen kaum zurück, damit das Ziel in
  Reichweite bleibt; der letzte fügt **Zusatzschaden des letzten Schlags**
  hinzu und stößt doppelt so weit zurück;
- **Kamerawackeln beim Treffer**: Die Kamera wackelt um diese Pixel, wenn der
  Schlag trifft.

Eine **standhafte** Entität (Einstellung ihrer Gesundheit, für einen Boss)
wird von Treffern weder betäubt noch beim Ausholen unterbrochen und weicht
kaum zurück: Man muss ihre Schläge blocken (die Deckung), statt sie zu
verhindern.

**Ein Gegner, der zuschlägt**: Geben Sie ihm einen Angriff, der den Spieler
verletzt, und ein Gehirn, das ihn verfolgt. Statt in ihn hineinzulaufen,
stellt er sich neben ihn, auf seine Höhe, schaut ihn an und schlägt am Ende
jeder Abklingzeit zu. Die Aktion **Angreifen** (`attack`) lässt eine Entität
aus einem Zustand des Gehirns oder einem Graphen zuschlagen.

**Die Deckung**: Haken Sie **Kann blocken** in der Spielersteuerung an. Hält
man **V**, **H** oder die Taste **RB** (Eingabeaktion `guard`), bleibt er
stehen (**Bilder der Deckung**), und Schläge von vorn verletzen ihn nicht:
Er weicht nur etwas zurück.

**Nur links oder rechts**: Eine Entität, deren Spritesheet nur die
Richtungen `right,left` hat (oder deren Gehirn das Bild spiegelt), schaut nur
zur Seite; nach oben oder unten zu gehen dreht sie nicht. Das ist bei den
Figuren eines Beat 'em up der Fall, die sich auf einem schräg gesehenen Boden
bewegen.

### Sterben {#mourir}

Bei 0 ist die Entität tot: Sie nimmt keine Treffer mehr und verletzt
niemanden mehr. Was ihre Gesundheit regelt:

- **Effekt beim Tod**: ein Partikelstoß (standardmäßig Staub);
- **Aktionen beim Tod**: [Aktionen](#actions-sans-script) (`"self"`: die
  tote Entität), zum Beispiel die vertriebenen Wölfe zählen:
  `{"action": "add", "var": "loups_chasses"}`;
- **Verschwindet beim Tod** (standardmäßig angehakt): Sie verlässt das
  Spiel; sie kommt zurück, wenn man die Szene neu lädt.
- **Bild der Überreste**: ein an ihrer Stelle gelassenes Bild, platziert wie
  ihr Sprite (gleiche Skalierung, gleiche Füße): die Ruine eines zerstörten
  Gebäudes. Machen Sie es so breit wie das Bild des Gebäudes und mit
  demselben unteren Rand: SpritEd erstellt es für Sie (Bild → **Ruinen
  erzeugen…**);
- **Überreste bleiben (s)** (standardmäßig 4): die Dauer dieser Überreste.
  Ohne Bild der Überreste bleibt, wenn ihre [Animation](#animations)
  **Todesbilder** hat, ihr Körper: Er spielt den Tod ein einziges Mal (das
  letzte Bild bleibt, zum Beispiel liegend). In beiden Fällen verblassen sie
  während der letzten Sekunde. Die Entität selbst hat das Spiel schon
  verlassen: Körper und Ruinen lassen sich nicht auswählen, versperren nicht
  den Weg, und der Nebel verbirgt sie wie die Entität, die sie waren. 0: Es
  bleibt nichts.

Hat ihr Gehirn einen Zustand namens „Mort“ (oder „dead“), wechselt sie dorthin,
statt zu verschwinden. Der Spieler bleibt: Das [Niederlagenmenü](#menus)
öffnet sich.

Ein Skript nutzt das ebenfalls: `engine.health.hit(entität, 2)`,
`engine.health.heal(entität)`, `engine.health.attack(entität)`,
`engine.remove_entity(entität)`. Die Engine veröffentlicht `health.hit`
(Entität, verlorene Punkte, Quelle), `health.healed` (Entität, zurückgegebene
Punkte), `health.dead` (Entität, Quelle), `health.attack` (Angreifer,
getroffene Entitäten) und `entity.removed` (Entität). Die Bedingung
`{"check": "health_below", "percent": 30}` liest dieses Leben: Ein
verwundeter Wolf kann in einen Zustand „Fuite“ (Flucht) seines Gehirns
wechseln.

### Effekte {#effets}

Ein **Effekt** wirkt einige Sekunden auf eine Entität (den Spieler, einen
Gegner):

| Effekt | Was er tut | Standardstärke |
|---|---|---|
| `slow` (verlangsamt) | Geschwindigkeit mal 1 − Stärke | 0,5 |
| `haste` (Eile) | Geschwindigkeit mal 1 + Stärke | 0,5 |
| `poison` (Gift) | verliert „Stärke“ Lebenspunkte pro Sekunde | 1 |
| `regen` (Regeneration) | gewinnt „Stärke“ Lebenspunkte pro Sekunde zurück | 1 |
| `stun` (betäubt) | bewegt sich nicht und greift nicht an | — |

Die Geschwindigkeit gilt für den Spieler, die Figuren und Gegner, die, die
einem Weg folgen (ein Tower Defense), und die Fahrzeuge. Gift macht nicht
unverwundbar und kann töten. Ein erneut erhaltener Effekt wird verlängert
(die längste Dauer und die größte Stärke gewinnen). Ein **standhafter** Boss
wird nicht betäubt. Die Entität nimmt eine Tönung an (blau verlangsamt, grün
vergiftet…) und erhält dann ihre eigene zurück.

Man gibt einen Effekt:

- **durch Verletzen**: Die Komponente **Zugefügter Effekt** (`Afflict`:
  Effekt, Dauer, Stärke — 0 für die Standardstärke —, Chance von 0 bis 1)
  gibt ihn dem, den die Entität verletzt, bei Kontakt (Kontaktschaden), durch
  ihre Schläge (Angriff) oder ihre Geschosse (Schütze). Eine Spinne
  vergiftet, ein Frostturm verlangsamt, ein Hammer betäubt;
- durch die Aktion **`effect`** (`{"action": "effect", "kind": "haste",
  "duration": 5}`, standardmäßig auf den Spieler, `entity` für eine andere):
  ein Geschwindigkeitstrank, eine regenerierende Quelle. **`cure`** entfernt
  einen Effekt (`kind`) oder alle: ein Gegengift;
- durch ein Skript: `engine.effects.apply(entität, "poison", 3)`,
  `engine.effects.cure(entität)`, `engine.effects.has(entität, "slow")`.

Der Test `{"check": "has_effect", "kind": "poison"}` sagt, ob der Spieler
(oder `entity`) den Effekt hat; ohne `kind`, ob er überhaupt einen hat. Die
Engine veröffentlicht `effect.started` und `effect.ended` (Entität, Effekt).
Unbekannte Effekte in einer Aktion meldet die
[Projektprüfung](editeur.md#verifier-le-projet).

### Punktestand und Bestenliste {#score-et-meilleurs-scores}

Der **Punktestand** ist die Spielvariable `score` (`{score}` in einem HUD):

- eine besiegte Entität bringt die **Punkte** ihrer Gesundheit
  (standardmäßig 0; der Spieler bringt nichts);
- die Aktion `score` fügt welche hinzu (`{"action": "score", "points": 50}`,
  oder zieht mit einer negativen Zahl welche ab, ohne unter 0 zu fallen);
  `add` auf die Variable geht auch;
- ein Skript: `engine.score.add(50)`.

Die **Bestenliste** behält die 10 besten, mit Datum, in `scores.json`, im
Ordner des Spielers (neben seinen [Einstellungen](#menus)): Sie überdauert
ein neues Spiel und den Neustart des Spiels. Der Punktestand kommt von selbst
hinein, wenn sich das Menü `defeat` oder `victory` öffnet (wenn das Spiel
eine Variable `score` hat), oder durch die Aktion `record_score` (`board`:
eine Liste pro Spielmodus, standardmäßig `main`). Dasselbe Spiel kommt nur
einmal hinein.

Aktuell gehaltene Variablen, für das HUD und die Menüs:

- `meilleur_score`: der beste der Liste oder der laufende Punktestand, sobald
  er ihn übertrifft (der „HI-SCORE“ der Arcade-Spiele);
- `nouveau_record`: wahr, wenn der zuletzt eingetragene Punktestand die
  Liste schlägt (Test `new_record`);
- `classement`: sein Platz in der Liste (0: nicht hineingekommen).

Das Niederlagenmenü der Engine zeigt den Punktestand und gegebenenfalls einen
neuen Rekord. Das Menü `scores` zeigt die Liste (der zuletzt eingetragene
Punktestand farbig); das Titelmenü der Engine führt über „Bestenliste“ dorthin,
sobald sie nicht leer ist (Test `has_scores`). Ein Skript liest die Liste mit
`engine.score.table()` und `engine.score.best()` und leert sie mit
`engine.score.clear()`. Die Engine veröffentlicht `score.changed`
(Punktestand) und `score.recorded` (Punktestand, Platz, Liste).

### Arenen und Gegnerwellen {#arenes-et-vagues-dennemis}

In einem Beat 'em up geht der Spieler voran, bis eine Bande ihn aufhält: Der
Bildschirm wird blockiert, Gegner kommen in Wellen, und es geht weiter, wenn
alle am Boden sind. So geht es ohne Skript:

1. Zeichnen Sie in der Karte einen Bereich mit angehakter Eigenschaft
   `arene` (oder `arena`): die **Arena**. Optional: die Eigenschaft `fin`
   (oder `on_clear`), Aktionen in JSON, die beim Öffnen ausgeführt werden
   (ein „GO“-Pfeil, ein Ton, eine Variable).
2. Geben Sie den Gegnern der Arena die Komponente **Gegnerwelle** (`Wave`):
   **Bereich der Arena** (ihr Name), **Welle** (1, 2, 3…), **Verzögerung nach
   Beginn der Welle** und woher er **Kommt**: an seiner Stelle oder vom
   linken oder rechten Bildschirmrand (auf seiner Höhe).

Diese Gegner kommen beim Laden der Szene nicht ins Spiel. Wenn der Spieler
die Arena betritt (und die Ansicht ganz hineinpasst, damit die Kamera nicht
springt), schließt sie sich: Die Kamera verlässt die Arena nicht mehr,
unsichtbare Mauern halten alle zwischen ihren Rändern, und die erste Welle
kommt. Sind ihre Gegner alle besiegt, kommt die nächste Welle; nach der
letzten öffnet sich die Arena. Endgültig besiegte Gegner kommen nicht zurück:
Eine geleerte Arena schließt sich nicht mehr. Ereignisse: `arena.started`,
`wave.started` (Arena, Nummer), `wave.spawned` (Entität), `arena.cleared`.
Die [Projektprüfung](editeur.md#verifier-le-projet) meldet eine nicht
gefundene Arena.

Für das **Leben eines Bosses** fügen Sie dem HUD (`menus/hud.json`) ein
Element `bar` hinzu, das seinen Namen trägt: Es erscheint nur mit ihm (siehe
[Eigene Menüs](#menus-a-soi)). Für einen **Punktestand** genügen die Aktionen
beim Tod eines Gegners: `{"action": "add", "var": "score", "value": 100}`
und `{score}` in einem Text des HUD.

Die Bilder der Entitäten werden nach Tiefe sortiert: Das, das auf dem
Bildschirm weiter unten ist, liegt vorn. Ein Bild **Am Boden**
(Sprite-Einstellung: eine Platte, ein Teppich, eine Pfütze) wird unter allen
anderen gezeichnet, direkt über der Karte.

Ein Skript kann auch während des Spiels eine Entität hinzufügen:
`engine.add_entity(entität)` (Verstärkung, ein Geschoss). Sie wird wie die
der Szene behandelt: Bild und Animation, Körper, Gehirn, Leben, Schaden,
Angriff, Schuss, aufsammelbares Objekt, bewegliche Plattform, Graph, Skript,
Partikel.

### Die Demo „Baston !“ {#la-demo-baston}

Orvyx wird mit einer Beat-'em-up-Demo geliefert, im Ordner
`orvyx/examples/brawler` des installierten Pakets: eine Straße, drei Arenen
und ihre Wellen, drei Arten von Gegnern und ein Boss. Alles ist mit den
Komponenten der Engine gemacht, ohne Skript:

- der Held: Spielersteuerung mit Deckung, Angriff als Kombo aus drei
  Schlägen, Gesundheit, eine Kamera, die ihm folgt;
- der **Voyou** (Schläger) holt zu seinen Schlägen aus (man kann ihn
  unterbrechen); der **Rapide** (Flinke) hat ein Gehirn mit zwei Zuständen:
  Er weicht zurück, wenn er getroffen wird (`health.hit`), und kommt dann
  wieder (Zeitgeber); der **Boss** ist standhaft und geht unter der Hälfte
  seines Lebens in „Furie“ über (`health_below`), schneller, und lässt den
  Bildschirm wackeln;
- die Arenen und Wellen (Komponente Gegnerwelle), der Punktestand (Aktionen
  beim Tod), „GO →“, wenn sich eine Arena öffnet (eine Variable und die
  Bedingung `if` eines HUD-Textes), das Leben des Bosses im HUD (Element
  `bar`).

Ihre Bilder zeichnet das Werkzeug `tools/examples/brawler.py` des
Repositorys, das auch die Karte und die Szene schreibt.

### Entitätsvorlagen und Erzeuger {#modeles-dentites-et-generateurs}

Eine **Entitätsvorlage** ist eine wiederverwendbare Entität, allein in einer
Datei `prefabs/<name>.entity` gespeichert, mit ihren Komponenten und
Unterentitäten. In ScenEd: Rechtsklick auf eine Entität der Hierarchie →
**Als Entitätsvorlage speichern…**. Eine aus dem Bereich Projekt in die
Ansicht gezogene (oder doppelt angeklickte) Vorlage setzt dort eine Kopie:
eine gewöhnliche Entität, die der Vorlage danach nicht mehr folgt.

Während des Spiels lässt man Kopien einer Vorlage erscheinen:

- mit der Aktion `spawn`: `{"action": "spawn", "prefab": "prefabs/gobelin.entity", "at": "Porte"}`
  (an einem Kartenobjekt oder einer Entität, standardmäßig `self`, um `x` und
  `y` versetzt);
- mit einem **Erzeuger** (`Spawner`), dort platziert, wo die Kopien
  erscheinen sollen:

| Einstellung | Wirkung |
|---|---|
| Entitätsvorlage | die zu kopierende Vorlage |
| Startet | **mit der Szene**, **wenn er auf dem Bildschirm ist** oder **nur mit der Aktion `spawner`** |
| Welle | 0: er startet gemäß „Startet“; 1, 2, 3…: er startet mit dieser Welle (siehe [Tower Defense](#tower-defense)) |
| Wie viele | Anzahl der Kopien (0: endlos) |
| Zeit zwischen zweien, die erste nach | die Rate und die Verzögerung vor der ersten Kopie |
| Höchstens gleichzeitig | der Erzeuger wartet, bis eine Kopie verschwindet, bevor er eine neue macht (0: unbegrenzt) |
| Zufällige Streuung | die Kopien erscheinen bis zu dieser Pixelzahl von ihm entfernt |
| Aktionen, wenn alle fort sind | wenn er alles hat erscheinen lassen und alle seine Kopien das Spiel verlassen haben (besiegt, aufgesammelt…): eine Tür öffnen, die nächste Welle starten |

Eine Kopie hat alles, was die Vorlage hat: Ein Gegner mit einer
**Beweglichen Plattform** auf einem Weg folgt ihm ab dem Erzeuger, ein Schütze
schießt, ein Skript startet. Die Kopien werden nicht in der Szene
gespeichert. Ereignisse: `entity.spawned` (Kopie, Erzeuger), `spawner.done`
(Erzeuger). Ein Skript:
`self.engine.spawns.spawn("prefabs/gobelin.entity", x, y)`.

### Tower Defense {#tower-defense}

Die Bausteine eines Tower Defense, ohne Skript:

- **die Gegner**: eine Entitätsvorlage mit einer Beweglichen Plattform auf
  dem Weg der Karte (**Am Ende: Verschwinden**, **Aktionen am Ende des
  Wegs**: `{"action": "add", "var": "vies", "value": -1}`), Gesundheit und
  unter **Beim Tod** die Prämie:
  `{"action": "add", "var": "argent", "value": 5}`;
- **die Wellen**: Erzeuger am Anfang des Wegs, mit einer **Wellen**-Nummer.
  Welle 1 startet mit der Szene; wenn alle Erzeuger einer Welle fertig sind,
  startet die nächste nach der Verzögerung ihrer Erzeuger (Zeit zum Bauen).
  Die Aktion `wave` startet die nächste sofort: Eine **anklickbare** Fahne
  (`Clickable`, **Aktionen beim Klick**) erlaubt es dem Spieler, eine Welle
  früher zu rufen. Die Variablen `vague` und `vagues` werden im HUD
  angezeigt; `spawner.waves_done` wird nach der letzten veröffentlicht;
- **die Türme**: eine Entitätsvorlage mit einer Komponente **Turm**
  (`Tower`: **Preis**, **Wird verbessert zu** einer anderen Vorlage,
  **Verkauft** für einen Teil dessen, was er gekostet hat) und einem
  **Schützen** mit einer **Reichweite** und einem **Ziel**;
- **die Bauplätze**: eine Entität mit einem **Turmplatz** (`BuildSpot`, bis
  zu vier angebotene Türme). Ein Klick darauf öffnet das Menü `build` (das
  Spiel pausiert): die Türme und ihr Preis; auf einem gebauten Turm
  **Verbessern** oder **Verkaufen**. Das Geld ist das des Inventars: Ohne
  genug Geld wird abgelehnt;
- **die Niederlage**: in den Aktionen am Ende des Wegs, nach dem verlorenen
  Leben,
  `{"if": {"if": "vies", "le": 0}, "then": {"action": "open_menu", "menu": "defeat"}}`.

Ein Linksklick auf eine **anklickbare** Entität führt ihre Aktionen aus; der
anklickbare Bereich ist ihr Collider, sonst ein Quadrat von **Anklickbare
Größe** Pixeln.

Die Vorlage **Tower Defense** (Modul `orvyx.core.td_template`,
`orvyx init --template tower-defense`) beschreibt das Level als Text, ein
Zeichen pro 16-px-Zelle: `S` Start der Straße, `1` bis `9` ihre Wegpunkte in
Reihenfolge (in gerader Linie von einem zum nächsten), `E` die Basis am Ende,
`o` ein Turmplatz, `T` ein Baum, `F` die Fahne der nächsten Welle. Gegner und
Türme sind Entitätsvorlagen (`prefabs/gobelin.entity`,
`prefabs/archer.entity`…): Ändern Sie eine, ändern sich alle ihre Kopien.
Drei Türme werden angeboten: der Bogenschütze, die Kanone (langsam, aber
stark) und der Frostturm, der getroffene Gegner [verlangsamt](#effets). Die
Startleben und das Startgeld stehen im Graphen `logic/partie.graph` (auf der
Basis), der bei jedem Laden der Szene neu startet; das Menü `victory` öffnet
sich, wenn die letzte Welle vorbei ist (Test `waves_done`).

### Die Demo „Les Remparts“ {#la-demo-les-remparts}

Orvyx wird mit einer Tower-Defense-Demo geliefert, im Ordner
`orvyx/examples/tower_defense` des installierten Pakets: zwei mit der
Vorlage Tower Defense gemachte Karten, ohne Skript.

- **Le gué** (die Furt): eine S-förmige Straße, vier Wellen; wenn die letzte
  vorbei ist, die nächste Karte (`goto` in den Aktionen der Erzeuger der
  letzten Welle, mit dem Test `waves_done`);
- **La passe** (der Pass): eine lange spiralförmige Straße, fünf dichtere
  Wellen, dann das Siegesmenü.

Die Texte des HUD (`hud.status`: Leben, Gold, Welle) und des Sieges sind ins
Französische und Englische übersetzt. Die Demo schreibt das Werkzeug
`tools/examples/tower_defense.py` des Repositorys; ein automatischer Spieler
beendet sie in den Tests (`tests/test_demo_tower_defense.py`).

### Schüsse und Scrollen {#tirs-et-defilement}

Für ein **Shoot 'em up** (oder Geschütztürme, einen Boss, der den
Bildschirm beschießt) lässt die Komponente **Schütze** (`Shooter`) eine
Entität Geschosse abfeuern:

| Einstellung | Wirkung |
|---|---|
| Schießt | **von selbst, wenn er auf dem Bildschirm ist** (ein Gegner), **solange die Angriffstaste gehalten wird** (der Spieler: J, C, Taste X) oder **nur mit der Aktion `fire`** |
| Verletzt | den Spieler, die Gegner oder alle (wie der Kontaktschaden); nie den Schützen |
| Schaden | abgezogene Lebenspunkte pro Geschoss |
| Bild, Farbe, Größe | das Bild des Geschosses, nach rechts gezeichnet und in seine Richtung gedreht; ohne Bild ein Quadrat in dieser Farbe; die Größe ist sein Kollisionsdurchmesser |
| Geschwindigkeit, Richtung (°) | 0: nach rechts, 90: nach oben, 180: nach links |
| Zielt auf sein Ziel | schießt auf sein Ziel statt in die Richtung |
| Reichweite | 0: er zielt überallhin; sonst nur auf Ziele, die näher als diese Entfernung an der Mündung sind, und ein Schütze „von selbst“ schießt nur, wenn eines davon da ist (ein Turm) |
| Ziel | das nächste, das auf seinem Weg (einer Beweglichen Plattform) am weitesten vorangekommene, das am wenigsten vorangekommene, das schwächste oder das stärkste |
| Geschosse pro Schuss, Winkel zwischen den Geschossen | eine fächerförmige Salve, um die Richtung zentriert |
| Dreht sich bei jedem Schuss (°) | die Richtung dreht sich von Schuss zu Schuss: Spiralen |
| Zeit zwischen zwei Schüssen, erster Schuss nach | die Rate und die Verzögerung vor dem ersten Schuss |
| Schussursprung X und Y | Versatz der Mündung gegenüber der Entität |
| Radius des Flächenschadens | beim Aufprall werden Ziele in diesem Radius ebenfalls verletzt (ein Katapultstein); 0: nur das Ziel |
| Schaden an Gebäuden (×) | der Schaden an einer Entität mit einem Gebäude wird damit multipliziert (4: eine Belagerungsmaschine) |
| Lebensdauer, von Mauern gestoppt, Aufprall-Effekt, Ton | — |

Ein Geschoss verschwindet, wenn es eine Entität trifft, die es verletzt,
außerhalb der Ansicht, an einer Mauer oder am Ende seiner Lebensdauer. Es
sind keine Entitäten: Man kann Hunderte davon haben. Ereignisse:
`projectile.fired` (Schütze, Anzahl), `projectile.hit` (getroffene Entität,
Schütze). Ein Skript kann selbst eines abfeuern:
`self.engine.projectiles.shoot(x, y, vx, vy, target="player")`.

Das **Scrollen** wird an der Hauptkamera eingestellt (allein in der Szene
platziert, nicht unter dem Spieler): **Automatisches Scrollen X** (oder Y
für vertikales Scrollen), in Pixeln pro Sekunde. Die Ansicht rückt bis zum
Kartenrand vor und veröffentlicht dann `camera.scroll_end`. Die Aktion
`scroll` stellt es im Spiel ein: `{"action": "scroll", "x": 0}` hält es vor
einem Boss an.

Beim Spieler: **Bleibt im Bildschirm** (Spielersteuerung): Er wird vom
Scrollen mitgenommen und verlässt die Ansicht nicht; die Pfeiltasten bewegen
ihn innerhalb des Bildschirms. Geben Sie seinem Rigid Body eine Schwerkraft
von 0 (oder schalten Sie die Schwerkraft des Projekts ab).

Die Gegner werden entlang des Levels mit einer **Beweglichen Plattform**
(`Mover`) mit angehaktem **Wartet, bis er auf dem Bildschirm ist**
platziert: Sie starten erst, wenn die Ansicht sie erreicht. **Am Ende:
Verschwinden** entfernt sie am Ende ihres Wegs aus dem Spiel (ein Schiff,
das den Bildschirm durchquert). Ein Gegner mit einem Schützen „von selbst“
schießt nur, wenn er auf dem Bildschirm ist.

Für **Verbesserungen** ein aufsammelbares Objekt (Pickup), dessen Aktionen
den Schuss ändern: `{"action": "shooter", "count": 3, "spread": 15}`. Für
einen **Boss** kombinieren Sie eine standhafte Gesundheit, einen sich
drehenden Schützen, eine Bewegliche Plattform, die von vorn beginnt, und in
seinen Aktionen beim Tod `open_menu` zu Ihrem Siegesmenü.

An der Kamera werden **Aktionen am Ende des Scrollens** (`on_scroll_end`)
ausgeführt, wenn die Ansicht das Ende der Karte erreicht: zum nächsten Level
wechseln (`wait` dann `goto`), einen Boss hereinholen…

Die Vorlage **Shoot 'em up** (Modul `orvyx.core.shmup_template`,
`orvyx init --template shmup`) beschreibt die Level als Text, ein Zeichen
pro 16-px-Zelle: `#` Fels (eine Mauer, die bei Kontakt verletzt), `P` Start,
`d` Drohne, die den Bildschirm durchquert, `z` Zickzack-Jäger (Punkte
„Fighter N path 1“, „… 2“… auf der Karte), `t` zielender Geschützturm,
`u` Schussverbesserung, `h` Herz, `B` Boss. Jeder besiegte Gegner fügt der
Variable `score` Punkte hinzu. Der Kamerazoom wird so gewählt, dass die
Ansicht etwa 180 Pixel hoch ist. Wählen Sie beim Erstellen des Projekts das
Rendering „Pixel-Art“.

### Die Demo „Escadrille“ {#la-demo-escadrille}

Orvyx wird mit einer Shoot-'em-up-Demo geliefert, im Ordner
`orvyx/examples/shmup` des installierten Pakets: zwei scrollende Level, mit
der Vorlage Shoot 'em up gemacht, ohne Skript:

- das Schiff: Spielersteuerung „Bleibt im Bildschirm“, Schütze auf der
  Angriffstaste (von einem Level zum nächsten behalten, wie das Leben),
  Gesundheit;
- die **Drohnen** durchqueren den Bildschirm und schießen geradeaus, die
  **Jäger** folgen einem Zickzack der Karte und zielen, die
  **Geschütztürme** zielen vom Boden aus; alle warten, bis die Ansicht sie
  erreicht;
- die **Verbesserung** gibt drei Schüsse im Fächer (Aktion `shooter`);
- am Ende des ersten Levels wechselt die Kamera zum zweiten (Aktionen am
  Ende des Scrollens); am Ende des zweiten fliegt der **Boss** auf und ab
  und schießt spiralförmig; besiegt, öffnet er das Siegesmenü (Punktestand).

Die Demo schreibt das Werkzeug `tools/examples/shmup.py` des Repositorys.

### Rennen von oben {#course-vue-de-dessus}

Beim Spieler steuert die **Bewegung** „Fahrzeug“ (Spielersteuerung,
`steering`) ihn wie ein Auto: Hoch beschleunigt, Runter bremst und fährt
dann rückwärts, Links und Rechts lenken; im Stand bewirkt das Lenkrad
nichts, und im Rückwärtsgang ist es umgekehrt. Sein Bild schaut nach rechts
und dreht sich mit ihm (die Rotation des Transform ist seine Fahrtrichtung).
Die Einstellungen:

| Feld | Rolle |
|---|---|
| Geschwindigkeit | Höchstgeschwindigkeit auf der Straße (Pixel pro Sekunde) |
| Fahrzeugbeschleunigung | Pixel pro Sekunde²; die Bremse ist 2,5-mal stärker |
| Fahrzeugdrehung | Grad pro Sekunde, bei voller Geschwindigkeit |
| Fahrzeughaftung | von 0 bis 1: bei 1 fährt es, wohin es schaut; darunter driftet es |

Mit einem Physikkörper (RigidBody und Collider) halten Mauern es auf und
nehmen ihm seine Geschwindigkeit; ohne fährt es hindurch. Ein runder
Collider folgt einem drehenden Fahrzeug am besten.

Der **Boden** zählt: Mit einer **Oberfläche** bemalte Kacheln (siehe
[Oberflächen](editeur.md#surfaces)) multiplizieren seine
Höchstgeschwindigkeit (Gras, Schlamm: Es bremst sanft bis zur neuen Grenze
ab) und nehmen Haftung und Gasannahme weg (Eis). Im Skript gibt
`engine.world.surface_at(x, y)` die Oberfläche eines Punkts zurück. Das
Fahren selbst steckt in `orvyx.runtime.vehicle` (`Vehicle`), ohne pyglet.

### Runden {#tours-de-piste}

Ein Rennen wird mit **Renntoren** (Komponente `RaceGate`) abgesteckt: ein
Rechteck (Breite × Höhe), auf die Entität zentriert und mit ihr gedreht.
Das mit **Reihenfolge 0** ist die Start- und Ziellinie (ein Schachbrett in
ScenEd); die anderen (1, 2, 3…, in ScenEd nummeriert) werden der Reihe nach
durchfahren, Lücken in der Folge stören nicht. Eine Runde zählt, wenn der
Fahrer die Linie wieder überquert, nachdem er alle durchfahren hat: Die
Strecke abzukürzen oder sie verkehrt herum zu fahren zählt nicht.
Durchfahren heißt, in das Rechteck einzufahren: Machen Sie die Tore breit
genug, um die Strecke abzudecken, und setzen Sie den Start knapp vor die
Linie.

Eine Komponente **Rennen** (`Race`, nur eine pro Szene, zum Beispiel auf der
Linie) legt die Anzahl der **Runden** fest, den **Start** (mit der Szene
oder mit der Aktion `race`) und Aktionen **bei jeder Runde** und **beim
Zieleinlauf** des Spielers (ein Siegesmenü öffnen, zum nächsten Rennen
wechseln…). Für das HUD folgen die Spielvariablen `tour`, `tours`, `chrono`
(Rennzeit, `1:05.32`), `chrono_tour` (laufende Runde) und `meilleur_tour`
(`-` vor der ersten) dem Spieler. Der Test `race_finished` sagt, ob er das
Ziel erreicht hat.

Vor dem Start hält ein **Countdown** (`countdown` des Rennens,
standardmäßig 3 Sekunden, 0 für keinen) die Fahrer in der Startaufstellung;
die Variable `depart` ist `3`, `2`, `1`, dann eine Sekunde lang
„Partez !“ („Los!“) und bleibt den Rest der Zeit leer: Ein HUD-Text, der sie
groß anzeigt, genügt. `place` und `coureurs` geben den Platz des Spielers
und die Anzahl der Fahrer.

Die **Gegner** sind Entitäten mit einem **Rennfahrer** (`RaceDriver`): Sie
fahren wie der Spieler (Geschwindigkeit, Beschleunigung, Drehung, Haftung,
gleiche Oberflächen) und zielen auf die Mitte des nächsten Tors. Fügen Sie
Tore in den Kurven hinzu, damit sie der Strecke folgen, statt über das Gras
abzukürzen. **Vorsicht in Kurven** (0 bis 1): wie sehr sie vom Gas gehen,
wenn die Kurve eng ist. An einer Mauer festgefahren, setzen sie zurück, um
freizukommen; im Ziel rollen sie aus. Geben Sie ihnen einen Physikkörper
(RigidBody und runder Collider), damit sie gegen Mauern und andere Fahrer
stoßen.

Im Skript hält `engine.race` die Fahrer (`racer(entität)`: Runde,
Rundenzeiten, beste Runde), `standings()` (die Wertung) und
`place_of(entität)`; `join(entität)` lässt eine andere Entität mitfahren. Es
veröffentlicht `race.countdown` (verbleibende Sekunden), `race.started`,
`race.checkpoint` (Entität, Reihenfolge), `race.lap` (Entität, Runde, Zeit)
und `race.finished` (Entität, Zeit, Platz).

Die Vorlage **Rennen** (Modul `orvyx.core.race_template`,
`orvyx init --template racing`) beschreibt die Strecke als Text, ein Zeichen
pro 16-px-Zelle: `#` Straße, `.` Gras, `:` Sand, `~` Schlamm, `i` Eis
(Kachel-Oberflächen), `W` Reifen und `T` Bäume (Mauern), `0` die Ziellinie,
`1` bis `9` die Tore, `P` der Start des Spielers, `R` der eines Gegners. Ein
Tor reicht quer über die ganze Breite der Straße. Die Kamera folgt dem Auto
des Spielers, mit einer etwa 180 Pixel hohen Ansicht. Wählen Sie beim
Erstellen des Projekts das Rendering „Pixel-Art“. Rot-weiße Randsteine
säumen die Strecke (Ebene „Kerbs“); `winter=True` (Funktion `write_track`)
setzt Schnee an die Stelle des Grases und verschneite Tannen an die Stelle
der Bäume.

### Die Demo „Grand Prix“ {#la-demo-grand-prix}

Orvyx wird mit einer Renn-Demo geliefert, im Ordner `orvyx/examples/racing`
des installierten Pakets: zwei mit der Vorlage Rennen gemachte Strecken,
ohne Skript.

- **Le Parc** (der Park): eine zinnenförmige Strecke, drei Runden gegen drei
  Gegner, Schlammbecken und Bäume; im Ziel bietet das Menü die nächste
  Strecke an (eine Schaltfläche, die nur in dieser Szene erscheint, Test
  `scene`);
- **Le Lac gelé** (der zugefrorene See): zwei lange Geraden auf dem Eis,
  zwei Runden gegen vier schnellere Gegner.

Die Pläne zeichnet das Werkzeug `tools/examples/racing.py` des Repositorys
aus den Kurven jeder Strecke (ein Tor vor und nach jeder Kurve); ein
automatischer Spieler beendet das Rennen in den Tests
(`tests/test_demo_racing.py`).

### Echtzeitstrategie {#strategie-en-temps-reel}

Die Bausteine eines Strategiespiels im Stil von Age of Empires, ohne Skript:

- **die Lager**: Eine **Einheit** (`Unit`) oder ein **Gebäude** gehört zu
  einem Lager, von 1 bis 8. Lager 1 ist das des Spielers, die anderen sind
  seine Gegner. Das Ziel **Die anderen Lager** (`foes`) eines Angriffs,
  eines Schützen oder eines Kontaktschadens verletzt Entitäten eines anderen
  Lagers als des eigenen;
- **die Einheiten**: eine Entität mit der Komponente **Einheit** (Lager,
  **Geschwindigkeit**, **Sichtweite**, **Auswahlgröße** ohne Collider),
  einer Gesundheit und einem Angriff (Nahkampf) oder einem Schützen
  (Fernkampf, **Schießt**: „Mit der Aktion fire“, **Zielt auf sein Ziel**
  angehakt, **Von Mauern gestoppt** nicht angehakt);
- **die Auswahl**: Ein Linksklick auf eine eigene Einheit wählt sie aus, ein
  mit der Maus gezogenes Rechteck wählt alle, die es überdeckt, Umschalt
  fügt zur Auswahl hinzu (oder entfernt die angeklickte Einheit), ein Klick
  auf den Boden leert die Auswahl. Eine Ellipse in der Farbe des Lagers
  markiert die ausgewählten Einheiten; über ausgewählten oder verwundeten
  Einheiten erscheint ein Lebensbalken. Auf einer isometrischen Karte klickt
  man auf das **Bild** einer Einheit, eines Gebäudes oder einer Ressource
  (seinen sichtbaren Teil; das vordere, wenn sich zwei überdecken), die
  Ellipse liegt unter ihren Füßen, und das Rechteck wählt die Einheiten, deren
  Körpermitte darin liegt;
- **die Befehle**: Ein Rechtsklick auf den Boden schickt die ausgewählten
  Einheiten dorthin, in Formation um den Punkt, in Marschrichtung: in der
  ersten Reihe die Nahkämpfer, dann die Schützen, dann die anderen (Heiler,
  Arbeiter, Maschinen); sie umgehen Mauern. Ein Rechtsklick auf einen Gegner
  lässt ihn angreifen. Eine Nahkampfeinheit geht auf Kontakt; eine
  schießende Einheit bleibt in ihrer **Reichweite** stehen. Unterwegs
  greifen sie nicht an; mit **Strg + Rechtsklick** **rücken sie angreifend
  vor** und bekämpfen, was ihnen begegnet (rote Markierung);
- **die Gegenwehr**: Eine ruhende Einheit greift von selbst den nächsten
  Gegner an, der in ihre Sicht kommt, verfolgt ihn ein Stück und kehrt dann
  auf ihren Posten zurück;
- **die Gruppen**: Strg + eine Ziffer merkt sich die Auswahl, die Ziffer ruft
  sie zurück; zweimal hintereinander springt die Ansicht dorthin;
- **die Ansicht**: Eine Kamera in **Freier Ansicht** bewegt sich mit den
  Pfeiltasten, dem Stick oder der Maus am Fensterrand (siehe
  [Kamera](#camera));
- **das Spielende**: Ein Lager, das keine lebende Einheit und kein Gebäude
  mehr hat, ist besiegt (Test `{"check": "camp_defeated", "camp": 2}`). Ist
  das Lager des Spielers besiegt, öffnet sich das Niederlagenmenü; sind alle
  seine Gegner besiegt, das Menü `victory` des Projekts, falls es eines hat.
  Kurz davor wird die **Bilanz** der Partie für diese Menüs in
  Spielvariablen gelegt: `stat_time` („12:34“) und für den Spieler
  `stat_trained` (ausgebildete Einheiten), `stat_lost`, `stat_killed`,
  `stat_built` (gebaute Gebäude), `stat_buildings_lost`, `stat_razed`
  (zerstörte gegnerische Gebäude), `stat_gathered` (gesammelte Ressourcen),
  `stat_researched`; dieselben als `stat_foe_…` für seine Gegner zusammen
  („Getötete Einheiten {stat_killed} — {stat_foe_killed}“).
  `self.engine.economy.stat(lager, "killed")` liest sie im Spiel.

Die Aktion `{"action": "send_units", "to": "Gué", "camp": 2}` schickt die
Kampfeinheiten eines Lagers (standardmäßig 2) zu einem Punkt der Karte: Sie
rücken angreifend vor (ein in einem Graphen geplanter Angriff zum Beispiel).
Ein Skript geht über `self.engine.units`: `select`, `order_move`
(`attack=True`: angreifend), `order_attack`, `stop`.

Mit dem Controller bewegt der Stick die Ansicht, aber Auswahl und Befehle
erfolgen mit der Maus.

#### Wirtschaft und Produktion {#economie-et-production}

Vier Ressourcen: **Nahrung**, **Holz**, **Gold** und **Stein**.

- **das Lager**: Eine Entität mit der Komponente **Lager** (irgendeine,
  notfalls unsichtbar) gibt die **Startvorräte** eines Lagers und seine
  **Maximale Bevölkerung** an. Die Vorräte des Spielers stehen in den
  Variablen `nourriture`, `bois`, `or`, `pierre`, `population` und
  `population_max` (im HUD anzuzeigen: `{bois}`);
- **die Vorkommen**: Ein **Rohstoffvorkommen** (`Deposit`: Ressource,
  **Menge**, 0 für unerschöpflich) ist ein Baum, ein Busch, eine Mine. Leer
  verschwindet es;
- **die Arbeiter**: eine Einheit mit der Komponente **Arbeiter** (`Worker`:
  **Trägt höchstens**, **Ernte pro Sekunde**, **Baugeschwindigkeit**,
  **Baut 1** bis **12**: Entitätsvorlagen von Gebäuden). Ein Rechtsklick auf
  ein Vorkommen: Sie sammeln, bringen es zum nächsten Lager, das diese
  Ressource annimmt, und kehren zurück; ist das Vorkommen leer, wechseln sie
  zum nächsten derselben Ressource. Ein Rechtsklick auf eine Baustelle: Sie
  bauen sie. Ein Arbeiter wehrt sich nicht;
- **die Gebäude**: Ein **Gebäude** (`Building`: Lager, **Kostet** von jeder
  Ressource, **Bauzeit**, **Beherbergt** Bevölkerung, **Nimmt an** eine
  bestimmte Ressource, **Bildet Einheit 1** bis **4** aus) versperrt den
  Einheiten den Weg. Ist ein Arbeiter ausgewählt, zeigt die Leiste unten am
  Bildschirm, was er baut: Ein Klick auf ein Gebäude lässt es der Maus folgen
  (rot: kein Platz oder nicht genug zum Bezahlen), ein Klick setzt es, und
  der Arbeiter geht bauen; Rechtsklick bricht ab. Eine Baustelle beginnt mit
  10 % ihres Lebens und beherbergt, nimmt an und bildet nichts aus, bevor sie
  fertig ist;
- **die Mauern**: Ein Gebäude **In einer Linie gesetzt (Mauern)** wird durch
  Ziehen mit der Maus gesetzt: Drücken, Ziehen, Loslassen setzt ein Stück pro
  Zelle entlang der Linie (die ohne Platz oder die nicht bezahlbaren sind rot
  und werden nicht gesetzt). Die Arbeiter gehen von einem fertigen Stück zur
  benachbarten Baustelle. Ein **Tor (lässt sein Lager durch)** blockiert nur
  die anderen Lager. Eine Einheit, die keinen Weg mehr hat (eine
  geschlossene Mauer), geht geradeaus und hält am ersten Gebäude; gehört es
  einem Gegner und rückt sie angreifend vor (oder kämpft von selbst), greift
  sie es an. Die Vorlage Strategie hat eine **Palisade** und ein **Tor**;
- **die Schiffe**: Eine Einheit mit angehaktem **Fährt zur See** fährt nur
  auf Wasserkacheln (Eigenschaft `eau`): Sie hat ihr eigenes Wegraster und
  hält am Ufer. Ein Gebäude mit angehaktem **Am Ufer gebaut** (ein Hafen)
  wird rittlings auf das Ufer gesetzt, hinten an Land, vorn im Wasser; die
  von ihm ausgebildeten Schiffe kommen auf dem Wasser heraus. Ein Vorkommen
  mit angehaktem **Im Wasser** (Fische) wird nur von seefahrenden Arbeitern
  gesammelt, und sie liefern an ein Gebäude am Ufer; Arbeiter zu Fuß sammeln
  es nicht. Die KI baut keinen Hafen. Die Vorlage Strategie hat einen Hafen,
  das Fischerboot, die Galeere (Bogenschützen) und Fischschwärme („F“ auf
  ihrer Karte);
- **die Technologien**: Eine Entitätsvorlage mit der Komponente
  **Technologie** (`Technology`: **Forschungszeit**, Kosten, **Nur
  Entitäten mit** einer bestimmten Komponente, **Effekt 1** bis **3**) kommt
  in ein **Bildet aus** des Gebäudes, wie eine Einheit: Sie erscheint in
  seiner Leiste, wird bezahlt, reiht sich in die Warteschlange ein. Ist die
  Forschung fertig, wird jeder Effekt „`Komponente.einstellung+wert`“
  (`Attack.amount+2`, `Unit.speed+6`, `Health.maximum+10`: das Leben zieht
  mit) den Entitäten des Lagers hinzugefügt, den vorhandenen und den später
  ausgebildeten. Eine Technologie wird nur einmal pro Lager erforscht
  (`economy.has_researched`, Ereignis `economy.researched`); die KI erforscht
  sie nicht. Die Vorlage Strategie hat eine Schmiede (Schmieden,
  Befiederung, Kettenhemd), die Kräuterkunde in der Kirche und die Schubkarre
  im Dorfzentrum;
- **die Heiler**: Eine Einheit mit der Komponente **Heiler** (`Healer`:
  **Heilt** so viel Leben auf einmal, **Zeit zwischen zwei Heilungen**,
  **Heilreichweite**, **Repariert auch Gebäude**) gibt den verwundeten
  Einheiten seines Lagers Leben zurück: In Ruhe geht er von selbst die
  nächste heilen, die er sieht; ein Rechtsklick auf einen verwundeten
  Verbündeten schickt ihn dorthin. Er kämpft nicht. Der Mönch der Vorlage
  Strategie (in der Kirche ausgebildet) ist einer;
- **die Ausbildung**: Ist ein Gebäude ausgewählt, zeigt die Leiste die
  Einheiten, die es ausbildet (eine **Einheit** hat ebenfalls einen Preis,
  eine **Ausbildungszeit** und eine **Bevölkerung**). Ein Klick reiht sie in
  die Warteschlange ein (höchstens 5), ein Klick auf die Warteschlange
  bricht die letzte ab und erstattet; ein Rechtsklick auf den Boden legt den
  Sammelpunkt fest. Eine Ausbildung wartet, solange die Bevölkerung am
  Maximum ist (bauen Sie Häuser). Ein blauer Balken über dem Gebäude zeigt
  den Stand der Ausbildung (oder Forschung) und wie viele in der
  Warteschlange warten;
- **die Tasten**: Die Schaltflächen der Leiste (bauen, ausbilden, forschen)
  haben jeweils eine Taste, in ihrer Ecke angegeben: E, R, T, Y, U, F, G, B,
  N, M, K, O, der Reihe nach (die Buchstaben, die die Bewegungen der Ansicht
  frei lassen, in AZERTY wie in QWERTY).

Ein Skript geht über `self.engine.economy`: `stock`, `add`, `pay`, `gather`,
`build`, `place`, `train`, `cancel`, `set_rally`. Ereignisse:
`economy.changed`, `economy.delivered`, `building.placed`,
`building.completed`, `unit.trained`, `economy.refused`.

#### Computergesteuerte Gegner {#adversaires-menes-par-lordinateur}

An der Komponente **Lager** eines Gegners, **Vom Computer gesteuert**:
**Leicht**, **Normal** oder **Schwer** (**Nein**: Niemand steuert es; Lager
1, das des Spielers, ist es nie). Die KI spielt nach denselben Regeln wie der
Spieler, mit den Arbeitern, Gebäuden und Entitätsvorlagen ihres Lagers. In
regelmäßigen Abständen (häufiger auf Schwer) tut sie Folgendes:

- Sie schickt ihre ruhenden Arbeiter, die Ressource zu sammeln, die ihr am
  meisten fehlt: einen festen Anteil jeder Ressource (vor allem Nahrung und
  Holz) plus das, was ihr für ihre nächste Technologie fehlt (das Gold einer
  Forschung zum Beispiel); höchstens alle 10 s verlegt sie einen Sammler von
  der am besten versorgten Ressource zu der, die fehlt;
- sie bildet Arbeiter aus, bis sie **Computer: gewünschte Arbeiter** hat;
- sie baut ein Haus, wenn die Bevölkerung sich dem Maximum nähert, Gebäude,
  die Kämpfer ausbilden (verschiedener Arten: eines auf Leicht, zwei auf
  Normal, drei auf Schwer), ein Lager bei Vorkommen, die zu weit von ihren
  eigenen entfernt sind; sie lässt einen Durchgang drumherum; einen
  **Hafen** auf ihrer Seite des Wassers (der gerade Weg von ihrer Basis zum
  Hafen kreuzt kein Wasser; ohne Platz versucht sie die nächsten Schwärme und
  dann 20 s später erneut), gegenüber Fischen nahe ihrer Basis, sobald 8
  Arbeiter ausgebildet sind (dann zwei Fischerboote); nie Kriegsschiffe;
- sie bildet Kämpfer bis zur Größe ihres nächsten Angriffs aus (plus zwei);
  ab der Hälfte rührt sie nicht mehr an, was sie für ihre nächste
  Technologie spart;
- sie **erforscht** (Normal und Schwer) die Technologien, die sie doppelt
  bezahlen kann;
- sie **verteidigt**: Wird eines ihrer Gebäude oder eine ihrer Einheiten
  getroffen oder nähert sich ein Gegner ihren Gebäuden, greifen ihre
  ruhenden Kämpfer ihn an; bei drei oder mehr Gegnern nahe ihrer Basis ruft
  sie auch ihre zum Angriff ausgezogene Armee zurück;
- sie **greift an**: Nach **Computer: erster Angriff nach** rücken, sobald
  sie **Computer: greift an mit** ruhenden Kämpfern hat, diese angreifend auf
  das nächste gegnerische Gebäude vor. Jeder Angriff macht den nächsten
  größer. **Wellen** brechen auch in regelmäßigen Abständen auf (5 min auf
  Leicht, 3 auf Normal, 2 auf Schwer nach dem letzten Angriff) mit dem, was
  sie hat, mindestens die Hälfte; jeder zweite Angriff ist ein **Überfall**
  auf die gegnerischen Arbeiter.

Der Schwierigkeitsgrad ändert auch die Sammelgeschwindigkeit ihrer Arbeiter
(× 0,7 auf Leicht, × 1,3 auf Schwer) sowie Größe und Zeitpunkt ihrer
Angriffe. Ereignisse: `strategy.attack` (Lager, Einheiten, Ziel),
`strategy.defend` (Lager, Gegner).

#### Karte und Nebel {#carte-et-brouillard}

Zwei Kontrollkästchen der Hauptkamera:

- **Minikarte**: oben rechts auf dem Bildschirm die Welt im Kleinen: der
  Boden, die Mauern, die Vorkommen (Farbe ihrer Ressource), die Einheiten und
  Gebäude (Farbe ihres Lagers), der Nebel und der Rahmen der Ansicht. Ein
  Klick (oder Ziehen) darauf bringt die Ansicht dorthin, ein Rechtsklick
  schickt die ausgewählten Einheiten dorthin. Auf einer isometrischen Karte
  zeigt sie die Karte so, wie man sie sieht, als Raute. Sie ist 170 px breit,
  weniger in einem kleinen Fenster (höchstens ein Viertel seiner Breite und
  30 % seiner Höhe);
- **Nebel des Krieges**: Die Karte ist mit 32-px-Zellen bedeckt, **schwarz**,
  solange sie nie gesehen wurden, **abgedunkelt**, sobald gesehen, **hell** in
  Sichtweite einer Einheit (**Sichtweite** der Einheit) oder eines Gebäudes
  (**Sichtweite** des Gebäudes) des Spielers. In einer abgedunkelten Zelle
  sieht man das Gelände, die Vorkommen und die gegnerischen Gebäude, nicht
  die gegnerischen Einheiten (noch ihren Lebensbalken). Auf einer
  isometrischen Karte bleiben die Zellen im Kartenraum quadratisch: Sie
  werden als Rauten gezeichnet. Die Ränder sind weichgezeichnet: Jede Zelle
  geht in ihre Nachbarn über.

Wird eine Einheit oder ein Gebäude des Spielers von einem Gegner getroffen,
schlägt das Spiel Alarm: der Ton **Alarm** des Lagers des Spielers, die
Meldung „Vous êtes attaqué !“ („Sie werden angegriffen!“) unter der
Ressourcenleiste, ein rot blinkendes Quadrat auf der Minikarte
(`minimap.ping(x, y)`) und das Ereignis `camp.attacked`. Höchstens ein Alarm
alle 12 s, außer an einer anderen Stelle der Karte.

Ein Skript geht über `self.engine.fog`: `visible_at(x, y)`,
`shown(entität)`, `reveal_all()` (alles aufdecken, zum Beispiel am
Spielende).

#### Die Vorlage Strategie {#le-modele-strategie}

Die Vorlage **Strategie** (Modul `orvyx.core.rts_template`,
`orvyx init --template strategy`) erstellt eine Partie mit zwei Lagern: Jedes
hat ein Dorfzentrum (es nimmt alle Ressourcen an und bildet Dorfbewohner
aus), drei Dorfbewohner und einen Milizionär; der Gegner wird vom Computer
gesteuert (Normal). Die Dorfbewohner bauen Häuser, Bauernhöfe (ein Gebäude,
das auch ein Nahrungsvorkommen ist), Lagerhaus, Kaserne (Milizionäre),
Schießstand (Bogenschützen), Wachturm (er schießt, wie das Dorfzentrum),
Schmiede (Technologien), Kirche (Mönche), Belagerungswerkstatt (Katapulte),
Hafen (Fischerboote, Galeeren), Palisaden und Tore. Jedes Lager hat seine
Entitätsvorlagen (`prefabs/1/`, `prefabs/2/`) und seine Bilder, in seiner
Farbe. Die Karte wird als Text beschrieben, ein Zeichen pro 16-px-Zelle:
`.` Gras, `~` Wasser, `F` Fische im Wasser, `T` Baum, `B` Beerenstrauch,
`G` Gold, `P` Stein, `1` bis `4` das Dorfzentrum eines Lagers. Die Kamera ist
in freier Ansicht, mit Minikarte und Nebel; das HUD zeigt die Vorräte; die
Menüs `victory` und `defeat` zeigen die Bilanz der Partie, der Spieler
gegenüber seinen Gegnern.

### Die Demo „Deux Rives“ {#la-demo-deux-rives}

Orvyx wird mit einer Strategie-Demo geliefert, im Ordner
`orvyx/examples/strategy` des installierten Pakets: zwei mit der Vorlage
Strategie gemachte Karten, ohne Skript.

- **La Plaine** (die Ebene): ein leichter Gegner, auf der anderen Seite
  einer großen Ebene voller Wäldchen und Minen; beim Sieg bietet das Menü die
  nächste Karte an;
- **Les Deux Rives** (die zwei Ufer): ein Fluss, den man an drei Furten
  überquert, zwei Gegner (Normal und Schwer), die auch untereinander kämpfen.

### Fallen und Kontrollpunkte {#pieges-et-points-de-reprise}

In TileMapEd machen Bereiche (eine Objektebene, die nicht „Collisions“ ist)
Fallen und Kontrollpunkte, ohne Skript:

- Ein Bereich mit der Eigenschaft `degats` (eine Zahl) verletzt den Spieler,
  der sich darin befindet, einmal pro Unverwundbarkeitsphase: **Stacheln**,
  **Lava**. Er wird zurückgestoßen, in einem Jump'n'Run nach oben, sonst nach
  hinten;
- mit zusätzlich der Eigenschaft `reprise` (Boolescher Wert wahr) wird er zu
  seinem letzten Kontrollpunkt zurückgebracht, statt zurückgestoßen zu
  werden: ein **Loch**;
- ein Bereich mit der Eigenschaft `checkpoint` (Boolescher Wert wahr) ist
  ein **Kontrollpunkt**: Ihn zu betreten merkt sich die Stelle, an der der
  Spieler steht.

Der Spieler kehrt zum letzten Kontrollpunkt der Szene zurück, wenn er in ein
Loch fällt, wenn er nach einer Niederlage „Recommencer“ (Neu beginnen) wählt
und mit der Aktion `respawn`. Ohne erreichten Kontrollpunkt kehrt er dorthin
zurück, wo er die Szene betreten hat. Die erreichten Punkte werden mit der
Partie behalten (Spielstand inbegriffen). Die Engine veröffentlicht
`checkpoint.reached` (Name des Bereichs) und `player.respawned` (Spieler).

## Aufsammelbare Objekte {#objets-a-ramasser}

Die Komponente **Aufsammelbares Objekt** macht eine Münze, einen Schlüssel
oder ein Herz: Der Spieler sammelt es auf, indem er es berührt (auf
**Reichweite** Pixel genau), und es verschwindet endgültig (es kommt weder
mit der Szene noch beim Laden eines Spielstands zurück). Was es tut, der
Reihe nach:

- **Gegenstand** und **Anzahl**: gibt einen Gegenstand des
  [Inventars](#inventaire);
- **Addiert zur Variable** und **Menge**: zählt Münzen (`pieces`) oder fügt
  Geld hinzu (`argent`);
- **Heilt**: gibt dem Spieler Lebenspunkte zurück;
- **Aktionen beim Aufsammeln**: [Aktionen](#actions-sans-script) (`"self"`:
  das Objekt), zum Beispiel eine Tür öffnen, wenn man den Schlüssel nimmt;
- **Ton** und **Effekt**: ein Geräusch und ein Partikelstoß.

Die Engine veröffentlicht `pickup.collected` (Objekt, Spieler). Die
[Projektprüfung](editeur.md#verifier-le-projet) meldet einen unbekannten
Gegenstand oder eine unbekannte Aktion.

## Inventar {#inventaire}

Die Gegenstände des Spiels werden in `items/*.json` beschrieben (siehe [das
Projektformat](format-projet.md#les-objets-itemsjson)): Name und
Beschreibung (übersetzt), Symbol, stapelbar oder nicht, Preis, Aktionen beim
Benutzen, verbrauchbar oder nicht. **Spiel → Gegenstände des Spiels…**
bearbeitet sie im Editor.

Der Spieler erhält sie ohne Skript:

| Aktion oder Test | Wirkung |
|---|---|
| `{"action": "give", "item": "potion", "count": 2}` | gibt Gegenstände (nur einen, wenn er nicht stapelbar ist) |
| `{"action": "take", "item": "cle"}` | entfernt welche; schlägt fehl, wenn nicht genug da sind |
| `{"action": "use_item", "item": "potion"}` | der Spieler benutzt ihn (seine Aktionen, dann verschwindet er, wenn er verbrauchbar ist) |
| `{"check": "has_item", "item": "cle", "count": 1}` | der Spieler hat mindestens so viele |

Das Inventar liegt im Speicher der Partie (`self.game["inventaire"]`): Es
wird mit ihr gespeichert. Ein Skript nutzt es ebenfalls:
`self.engine.inventory.give("potion")`, `.take(…)`, `.has(…)`, `.use(…)`,
`.contents`.

**Inventarmenü**: Taste **I** oder **Tab** (Taste **Y** des Controllers) oder
„Inventar“ im Pausenmenü. Es zeigt jeden Gegenstand (Symbol, Name, Anzahl)
und die Beschreibung des gewählten; Enter benutzt ihn (ein Trank heilt).
Dieselbe Taste schließt es. Ein `menus/inventory.json` des Projekts ersetzt
es: Das Element mit der `id` `items` wird zur Liste der Gegenstände, das
Element `description` zur Beschreibung.

### Truhen, Türen, Schalter, Blöcke {#coffres-portes-interrupteurs-blocs}

Die Bausteine eines Dungeons, ohne Skript, jeweils eine Komponente, die man
einer Entität mit Bild hinzufügt:

- **Truhe** (`Chest`): Der Spieler öffnet sie mit **Enter**, **Leertaste**
  oder der Taste **A**, wenn er ganz nah ist. Er erhält den **Gegenstand
  darin** (**Anzahl**-mal), das Bild wird zum **Bild geöffnet**, die
  **Aktionen beim Öffnen** werden ausgeführt. Eine geöffnete Truhe bleibt
  offen (auch nach einem Spielstand).
- **Verschlossene Tür** (`Lock`): Geben Sie ihr eine Kollisionsbox, dann ist
  sie ein Hindernis. Mit einem **Schlüsselgegenstand** öffnet der Spieler, der
  sie mit dem Schlüssel berührt, sie (der Schlüssel wird verbraucht, wenn
  **Verbraucht den Schlüssel** angehakt ist); ohne Schlüssel zeigt Enter vor
  ihr die **Meldung ohne Schlüssel** („C'est fermé à clé.“, „Es ist
  abgeschlossen.“). Mit **Öffnet sich, wenn die Variable wahr ist** öffnet sie
  sich von selbst, wenn diese Spielvariable wahr wird (ein Schalter, eine
  Quest). Eine geöffnete Tür verschwindet endgültig.
- **Schalter** (`Switch`): Er hält eine **Variable** der Partie (wahr: an).
  Ein **Hebel** schaltet mit Enter um; eine **Bodenplatte** ist an, solange
  jemand (der Spieler, ein Block, ein Gegner) darauf steht (haken Sie **Am
  Boden** in ihrem Sprite an: Sie wird unter den Figuren gezeichnet). An
  zeigt er das **Bild an**; seine **Aktionen beim Einschalten** und **beim
  Ausschalten** werden bei jeder Änderung ausgeführt.
- **Schiebeblock** (`Pushable`): ein Hindernis (Kollisionsbox, ohne starren
  Körper), das der Spieler schiebt, indem er **Schieben während** Sekunden
  dagegen läuft: Er rutscht um einen **Schritt** (16 px), wenn der Platz frei
  ist. Seine Position wird gespeichert.

Ein klassisches Rätsel: ein Schiebeblock auf eine Bodenplatte, deren
Variable eine Tür öffnet (`variable` der Tür = die der Platte). Ereignisse:
`chest.opened` (Truhe, Gegenstand), `lock.opened`, `switch.changed`
(Schalter, an), `block.pushed`. Die
[Projektprüfung](editeur.md#verifier-le-projet) meldet einen unbekannten
Gegenstand oder Schlüssel.

### Die Demo „Le Donjon“ {#la-demo-le-donjon}

Orvyx wird mit einem Action-Adventure von oben geliefert, im Ordner
`orvyx/examples/dungeon` des installierten Pakets, gemacht mit der Vorlage
**Von oben**: fünf Räume, ohne Skript.

1. **Der Eingang**: Eine Truhe gibt einen kleinen Schlüssel, der die Tür zum
   Becken öffnet.
2. **Das Becken**: Wasser (automatische Kacheln), Schleime; ein Hebel öffnet
   das Gitter im Osten; im Norden verlangt die Tür des Wächters den großen
   Schlüssel.
3. **Das Rätsel**: ein Schiebeblock am Ende eines Gangs, auf eine
   Bodenplatte, die das Gitter einer Truhe öffnet (ein kleiner Schlüssel).
4. **Die Krypta**, hinter einer verschlossenen Tür: Skelette (Angriff mit
   Ausholen, Gehirn, das verfolgt) und die Truhe mit dem großen Schlüssel.
5. **Der Wächter**: ein Riesenschleim, dessen Gehirn nach jedem erhaltenen
   Treffer zurückweicht und unter der Hälfte seines Lebens in „Furie“
   übergeht; besiegt (Aktionen beim Tod), öffnet er das Gitter der Treppe,
   die das Spiel beendet.

Das HUD zählt die kleinen Schlüssel (`{items[cle]}`), zeigt den großen
Schlüssel, wenn man ihn hat (Bedingung `has_item`), und das Leben des
Wächters während des Kampfes.

Die Vorlage **Von oben** (Modul `orvyx.core.topdown_template`) beschreibt die
Karten als Text, ein Zeichen pro Zelle: `#` Mauer, `~` Wasser, `S`
Ausgangstreppe, `P` Start, `e` Schleim, `h` Herz, `k` Schlüsseltruhe, `L`
verschlossene Tür, `l` Hebel und `g` sein Gitter, `_` Bodenplatte und `G`
ihr Gitter, `O` Block. Ein neues Projekt Von oben erhält einen ersten Raum.
Die Demo schreibt das Werkzeug `tools/examples/dungeon.py` des Repositorys.

### Geld und Laden {#monnaie-et-boutique}

Das Geld des Spielers ist die Spielvariable `argent`: Man gibt es mit
`{"action": "add", "var": "argent", "value": 3}`, man prüft es mit
`{"if": "argent", "ge": 10}`. Es wird im Inventar angezeigt.

| Aktion | Wirkung |
|---|---|
| `{"action": "buy", "item": "potion"}` | kauft einen Gegenstand zu seinem Preis (`price`: ein anderer Preis, `count`: mehrere); schlägt ohne genug Geld fehl |
| `{"action": "sell", "item": "epee"}` | verkauft einen Gegenstand (die Hälfte seines Preises oder `price`) |
| `{"action": "shop", "items": ["potion", {"item": "epee", "price": 8}], "sell": true, "title": "Chez Lise"}` | öffnet den Laden |

Der Laden (Menü `shop`) zeigt das Geld des Spielers, eine Zeile pro
Gegenstand (Symbol, Name, Preis) und die Beschreibung des gewählten; Enter
kauft ihn. Ohne genug Geld wird der Kauf abgelehnt: „Nicht genug Geld.“
(ebenso für einen nicht stapelbaren Gegenstand, den man schon hat). Mit
`"sell": true` wechselt „Verkaufen“ zur Liste der Gegenstände des Spielers,
die einen Preis haben. Aus einem Dialog mit Auswahl öffnet die Aktion `shop`
in den Aktionen einer Auswahl den Laden (`"end": true` beendet zugleich den
Dialog). Ein `menus/shop.json` des Projekts ersetzt das Layout (Elemente
`title`, `money`, `items`, `description`, `message` und `mode`).

## Questbuch {#journal-de-quetes}

Die Quests werden in `quests/*.json` beschrieben (siehe [das
Projektformat](format-projet.md#les-quetes-questsjson)): ein Titel, eine
Beschreibung und Schritte, Texte oder Schlüssel der Sprachdateien
(übersetzt). **Spiel → Quests des Spiels…** bearbeitet sie im Editor.

Man bringt sie ohne Skript voran, aus einem Dialog, einem Bereich, einem Menü
oder einem Zustand der KI:

| Aktion oder Test | Wirkung |
|---|---|
| `{"action": "quest_start", "quest": "pont"}` | beginnt die Quest (nichts, wenn sie schon begonnen oder beendet ist) |
| `{"action": "quest_step", "quest": "pont"}` | geht zum nächsten Schritt (`step`: zu diesem Schritt, ab 0 gezählt); beginnt die Quest, falls nötig |
| `{"action": "quest_done", "quest": "pont"}` | beendet die Quest, auch wenn sie nicht begonnen hatte |
| `{"check": "quest_active", "quest": "pont"}` | die Quest läuft |
| `{"check": "quest_done", "quest": "pont"}` | die Quest ist beendet |

Eine beendete Quest bleibt beendet: Sie beginnt nicht von vorn. Eine Quest,
die beginnt oder endet, wird oben am Bildschirm angekündigt („Neue Quest: …“,
„Quest abgeschlossen: …“), drei Sekunden Spielzeit lang; ein Skript zeigt
weitere mit `self.engine.ui.notify("…")` an.

Das Questbuch liegt im Speicher der Partie (`self.game["quetes"]`): Es wird
mit ihr gespeichert und von einem neuen Spiel geleert. Ein Skript nutzt es
ebenfalls: `self.engine.quests.start("pont")`, `.step(…)`, `.done(…)`,
`.is_active(…)`, `.is_done(…)`, `.active()`, `.finished()`; die Ereignisse
`quest.started`, `quest.step` und `quest.done` werden auf dem Bus
veröffentlicht.

**Seite Quests**: Taste **L** (Taste **Back** des Controllers) oder „Quests“
im Pausenmenü. Sie zeigt die laufenden Quests (Titel und aktueller Schritt),
dann die beendeten. Dieselbe Taste schließt sie. Ein `menus/quests.json` des
Projekts ersetzt sie: Das Element mit der `id` `active` wird zu den laufenden
Quests, `finished` zu den beendeten (unter `finished_title`).

## Mauern, Bereiche und Türen (TileMapEd) {#murs-zones-et-portes-tilemaped}

Sie werden mit den Objektwerkzeugen von TileMapEd gezeichnet (siehe das
[Tutorial](../tutoriels/carte-de-tuiles.md)).

- Eine Objektebene namens „Collisions“ (oder mit der Eigenschaft
  `collision`) liefert die Mauern. Der Kartenrand ist eine Mauer.
- Eine Mauer mit der Eigenschaft `traversable` (Boolescher Wert wahr) ist
  eine **durchlässige Plattform**: Sie blockiert nur, was von oben kommt. In
  einem [Jump'n'Run](#jeu-de-plateforme) springt man von unten hindurch und
  landet beim Herunterfallen darauf; Runter + Springen lässt einen nach unten
  hindurchfallen.
- Die anderen Objektebenen liefern **Bereiche**: Man betritt sie, ohne
  aufgehalten zu werden.
- Ein Bereich mit der Eigenschaft `cible` (Datei einer Szene) ist eine
  **Tür**; `arrivee` benennt das Objekt der Zielkarte, an dem der Spieler
  erscheint; `transition` und `couleur_transition` ersetzen die
  Überblendung des Projekts für diese Tür (siehe
  [Szenenübergänge](#transitions-de-scene)).
- Ein Bereich mit der Eigenschaft `dialogue` wird mit der Aktionstaste
  gelesen (ein Schild).
- Ein Objekt mit der Eigenschaft `particules` gibt einen Effekt aus (ein
  Schornstein: `fumée`).
- Ein Bereich mit der Eigenschaft `meteo` ändert das Wetter (siehe
  [Wetter](#meteo)).
- Ein Bereich mit der Eigenschaft `action` führt Aktionen aus, wenn der
  Spieler ihn betritt, `action_sortie`, wenn er ihn verlässt (siehe [Aktionen
  ohne Skript](#actions-sans-script)).
- Ein Bereich mit der Eigenschaft `graphe` (eine Datei `logic/*.graph`)
  führt die Ereignisse `enter` und `exit` dieses
  [Knotengraphen](#graphes-de-nuds) aus, anstelle von oder zusätzlich zu
  `action` und `action_sortie`.

Eine in ScenEd gedrehte Karte (Rotation des Transform) ist auch im Spiel
gedreht, mit ihren Mauern und Bereichen: Sie dreht sich um ihre obere linke
Ecke. In Tiled gespiegelte oder gedrehte Kacheln und gedrehte Objekte werden
wie in Tiled gelesen.

### Isometrische Karten {#cartes-isometriques}

Eine Tiled-Karte mit **isometrischer** Ausrichtung (rautenförmige Zellen)
spielt sich wie jede andere: Man setzt sie einfach in die Szene (Komponente
Tilemap-Renderer). Das Spiel bleibt **im Kartenraum**, dem Raum der Objekte
von Tiled: Eine Zelle ist dort ein Quadrat mit der Seitenlänge „Kachelhöhe“
(32 × 32 bei Kacheln von 64 × 32). Positionen der Entitäten, Mauern, Bereiche
und Türen, Physik, KI und Wegfindung werden dort gerechnet, wie auf einer
gewöhnlichen Karte; nur die Anzeige wird in Rauten projiziert.

- **Boden und Kulisse**: Die erste Kachelebene ist der Boden, unter allem
  anderen gezeichnet. Die folgenden Ebenen (Bäume, Mauern, Felsen: Kacheln,
  die höher als eine Zelle sind, wie in Tiled an der Unterkante ihrer Raute
  ausgerichtet) werden **mit den Entitäten sortiert**: Was auf dem Bildschirm
  weiter unten ist, liegt vorn. Der Held geht also hinter einem Baum hindurch,
  wenn er hinaufgeht, und davor, wenn er herunterkommt. Die Ebeneneigenschaft
  `trier` (Boolescher Wert) ändert diese Wahl.
- **Entitäten**: Eine Entität hat ihre **Füße** auf ihrer Position (der
  Unterkante ihres Bildes), und deren Tiefe zählt für die Sortierung. Ihr
  Collider ist eine Box im Kartenraum um die Füße. Die Sprite-Einstellung
  **Füße über der Bildunterkante** (`foot`, in Bildpixeln) hebt diesen Punkt
  im Bild an: Bei einem auf seiner Grundfläche gezeichneten Gebäude ist es
  der Abstand von der unteren Ecke der Raute zu ihrer Mitte (die halbe Höhe
  der Raute), und die Position der Entität ist dann die Mitte der
  Grundfläche. ScenEd zeigt das Bild an derselben Stelle.
- **Spieler**: Er bewegt sich in acht Richtungen auf dem Bildschirm: Die
  rechte Pfeiltaste führt ihn nach rechts auf dem Bildschirm (diagonal in der
  Karte), mit seiner Geschwindigkeit. Mit **Isometrischen Achsen folgen**
  (Komponente Spielersteuerung) folgen Rechts und Links einer Kartenachse,
  Hoch und Runter der anderen (Bildschirmdiagonalen), wie in Spielen, die
  „auf der Raute“ gespielt werden.
- **Animationen**: mit vier oder acht Richtungen, gewählt nach der Bewegung
  auf dem Bildschirm (siehe [Animationen](#animations)).
- **Kamera**: Sie folgt dem Spieler und bleibt in dem Rechteck, das die
  Raute der Karte enthält; die tote Zone ist in Bildschirmpixeln.
- **Ausgeblendete Kulisse**: Eine sortierte Kachel (ein Baum, eine Mauer),
  die vor den Spieler tritt und ihn verdeckt, wird durchsichtig und kehrt
  zurück, wenn er herauskommt. Nur ihre deckenden Pixel zählen: Die
  durchsichtige Ecke des Bildes eines Hauses lässt es nicht verblassen. Die
  Ebeneneigenschaft `estomper` (Boolescher Wert) auf falsch verhindert das.
- **Schatten**: Jede animierte Figur hat einen kleinen Schatten am Boden,
  unter ihren Füßen, der hilft zu sehen, wo sie steht. Seine Breite folgt dem
  sichtbaren Teil des Bildes (dem ersten Bild eines Spritesheets), nicht der
  ganzen Zelle: Eine für einen Axthieb verbreiterte Zelle ergibt keinen zu
  großen Schatten. Eine vom Nebel verborgene Einheit verbirgt auch ihren
  Schatten.
- **Kachelobjekte** (ein Haus, ein Felsen in einer Objektebene, siehe [den
  Editor](editeur.md#objets-tuiles)): mit den Entitäten nach ihrer
  **Grundfläche** sortiert. Eine Figur hinter dem Haus geht dahinter, daneben
  oder davor geht sie davor, selbst wenn die Grundfläche lang und schmal ist.
  Sie werden ausgeblendet wie die Kulisse.

**Podeste und Treppen** (Höhe): Eine Kachelebene mit der Eigenschaft
`niveau` (Ganzzahl, ab 1) ist eine **Stufe**: Jede ihrer bemalten Zellen ist
ein Boden in dieser Höhe (ein Podest, ein Dach). Eine Kachel mit der
Eigenschaft `escalier` verbindet die Stufe ihrer Ebene (0 ohne Eigenschaft)
mit der darüber. Im Spiel:

- Man steigt nur über die Treppen hinauf und hinunter: Der Rand eines Podests
  ist eine Mauer, von unten wie von oben;
- eine Figur auf einem Podest wird höher gezeichnet (ihr Schatten auch), und
  beim Treppensteigen immer höher; sie liegt vor dem Block, der sie trägt,
  und dieser Block wird unter ihren Füßen nicht ausgeblendet;
- die Wegfindung (KI, Bewegung mit der Maus) geht über die Treppen, und ein
  Klick auf die Oberseite eines Podests zielt auf das Podest;
- die Höhe einer Stufe auf dem Bildschirm ist die Karteneigenschaft
  `hauteur_niveau` (Pixel), standardmäßig die Höhe einer Zelle: Ein Block von
  64 × 64 auf Zellen von 64 × 32 hat seine Oberseite genau dort.

Die Stufenebene ist nicht versetzt: Ihre Kacheln werden wie die anderen
gezeichnet (der Podestblock trägt seine Seiten selbst). Was *auf* dem Podest
steht (ein Baum), kommt in eine Ebene derselben Stufe, um die Höhe der Stufe
nach oben versetzt (vertikaler Versatz der Ebene, wie in Tiled). Die
isometrische Vorlage hat ein kleines Podest und seine Treppe.

**Bildschirmeffekte** (Komponente Atmosphäre, siehe `orvyx.runtime.post`): Ein
letzter Durchgang über das ganze Bild der Welt (die Oberfläche bleibt scharf)
fügt **Bloom** hinzu (was die Helligkeits-**Schwelle** übersteigt, strahlt),
**chromatische Aberration** (Rot und Blau zu den Rändern verschoben), **große
Pixel** (in Spielpixeln), den **Röhrenbildschirm** (gewölbte Ränder,
Scanlines), Film-**Körnung** und **Hitzeflimmern**. Ein Skript lässt sie wie
den Rest der Atmosphäre variieren: `self.ambience({"heat": 0.6}, fade=3)`.

**Projekt-Shader** (siehe `orvyx.core.shaders`): Eine `.glsl`-Datei des
Projekts (in `assets/shaders`) beschreibt einen Effekt mit einer Funktion
`vec4 effect(vec4 color, vec2 uv, vec2 pixel)`; Orvyx stellt `time`,
`resolution` und `pick(uv)` bereit (die Farbe des Bildes bei `uv`). Die
Komponente **Shader** hängt ihn an das Sprite der Entität (Blitz, Kontur und
Auflösung kommen hinzu), die Komponente **Bildschirm-Shader** an den ganzen
Bildschirm, nach der Beleuchtung und den Bildschirmeffekten. Jedes `uniform`
der Datei wird zu einer Einstellung der Komponente im Inspektor; der
Kommentar nach seiner Deklaration beschreibt es
(`uniform float force; // Force : 0 .. 2 = 1`, eine Farbe:
`uniform vec3 lueur; // Lueur = #ffd080`). Im Spiel wird eine geänderte Datei
sofort neu geladen; ein Kompilierfehler wird mit der Zeile der Datei ins
Protokoll geschrieben, und das Bild wird ohne den Effekt gezeichnet. In ScenEd
zeigt die Schaltfläche **Vorschau…** der Komponente den Effekt, ohne das Spiel
zu starten: das Sprite der Entität (oder das Bild der Szene bei einem
Bildschirm-Shader), durch den Shader geschickt, animiert, mit den
Einstellungen des Inspektors; die Datei wird neu gelesen, sobald sie sich
ändert, und ein Fehler wird unter dem Bild angezeigt. Das Erstellen des
Spiels nimmt die Shader mit den anderen Dateien des Projekts mit.

**Übergangsstile** (siehe `orvyx.core.transitions`): Der Schleier eines
Szenenwechsels wird deckend (`fade`), oder fällt in Quadraten (`dissolve`),
wischt über den Bildschirm (`wipe`), schließt sich als Iris (`circle`) oder
als Raute (`diamond`), kommt als Jalousie herunter (`blinds`). Der
Standardstil wird im Abschnitt `transition` des Manifests eingestellt
(`"style": "circle"`), der einer Tür über ihre Eigenschaft
`style_transition`, der einer Aktion `goto` über `fade_style`.

**Visuelle Effekte** (siehe `orvyx.runtime.visual_fx`): Alle Bilder der Welt
werden von demselben Shader gezeichnet, der Effekte ohne Mehrkosten
hinzufügt. Eine Entität, die einen Treffer erhält, **leuchtet** kurz auf
(weißer Blitz; `flash` der Gesundheit schaltet es ab); der **Körper** einer
toten Einheit zerfällt in von Glut gesäumte Körner. Die Komponente **Visuelle
Effekte** (`VisualFx`) fügt dem Sprite eine **Kontur** (Dicke in Bildpixeln,
Farbe), ein **Wiegen im Wind** (der obere Teil des Bildes bewegt sich, der
Fuß bleibt: Bäume, Gräser, Banner) und eine **Lagerfarbe** hinzu (die Pixel
eines Farbtons, standardmäßig Blau, nehmen die gewählte Farbe an und behalten
ihre Schattierung: ein einziges Spritesheet für alle Spieler). Ein Skript
kann damit spielen:
`engine.render.drawable_of(entität).set_effects(outline=1, outline_color="#ffd040")`.
Die Kontur wird in die durchsichtigen Ränder des Bildes gezeichnet. Auf einer
für den Shader zu alten Grafikkarte werden die Bilder ohne Effekte
gezeichnet.

**Relief** (sanft ansteigende Hügel, siehe `orvyx.core.relief`): Eine
isometrische Karte kann pro **Zellenecke** eine Höhe haben, eine Stufe von 0
(die Ebene) bis 35. Jede Stufe hebt den Boden auf dem Bildschirm um
`relief_step` Pixel (standardmäßig eine Viertelzelle). Man formt es in
TileMapEd mit dem Werkzeug [Relief](editeur.md#relief); es wird in den
Karteneigenschaften `relief` (eine Zeile Ziffern pro Eckenreihe) und
`relief_step` gespeichert. Zwei benachbarte Ecken unterscheiden sich nie um
mehr als eine Stufe: Die Hügel steigen sanft an. Im Spiel:

- Eine Zelle, deren Ecken nicht dieselbe Stufe haben, ist ein **Hang**: Ihre
  Raute verformt sich und nimmt das Licht des Hangs an (es kommt von oben
  links auf dem Bildschirm: Der ihm zugewandte Hang ist heller, der andere
  dunkler); das macht das Relief sichtbar;
- die Kacheln der sortierten Ebenen (Bäume, Mauern) steigen um die Höhe der
  Mitte ihrer Zelle; Figuren, ihre Schatten, der Nebel und die Lichter
  steigen mit dem Boden unter ihnen; ein Klick zielt auf den Bodenpunkt, den
  man unter der Maus sieht;
- das Spiel selbst bleibt flach: Physik, Wege und Bereiche ändern sich nicht;
- **Kampf**: Ein Schlag von mindestens einer Stufe höher als das Ziel richtet
  das 1,25-Fache seines Schadens an, von mindestens einer Stufe tiefer das
  0,75-Fache;
- **Bauen**: Man baut nicht auf einem Hang von mehr als einer halben Stufe
  unter dem Gebäude (weder der Spieler noch der Computer); ein flaches
  Plateau, auch ein hohes, ist in Ordnung.

Relief und Podeste gehen auf derselben Karte zusammen, aber ein auf einen
Hang gesetztes Podest folgt dem Hang nicht: Halten Sie den Boden darunter
flach. Die Demo „Les Marches“ hat Hügel auf beiden Seiten des Flusses.

**Bewegung mit der Maus** (auf jeder Karte): Mit **Bewegung mit der Maus**
(Komponente Spielersteuerung, in der isometrischen Vorlage angehakt) schickt
ein Klick auf die Karte den Spieler dorthin, der Mauern umgeht (die
Wegfindung der KI); eine Markierung am Boden zeigt, wohin er geht. Eine
Bewegungstaste übernimmt wieder; unterwegs blockiert (eine Figur, eine
geschlossene Tür), bleibt er stehen.

**Feste Kacheln** (auf jeder Karte, isometrisch oder nicht): Eine Kachel mit
der Eigenschaft `solide` (`true` oder eine Zahl zwischen 0 und 1: die Seite
eines in der Zelle zentrierten Quadrats) ist überall, wo sie gemalt ist, eine
Mauer; benachbarte volle Zellen einer Reihe bilden eine einzige Mauer. Siehe
[den Editor](editeur.md#tuiles-solides).

**Wasserkacheln**: Eine Kachel mit der Eigenschaft `eau` (`true`) ist Wasser,
dort fahren die **Schiffe** (siehe die Schiffe des Strategiespiels). Die
Vorlagen Strategie setzen sie auf ihre vollen Wasserkacheln (die auch fest
sind: Die anderen Einheiten gehen nicht dorthin). In TileMapEd setzt das
Kontrollkästchen **Wasser** unter dem Tileset sie auf die gewählte Kachel
(eine blaue Ecke markiert sie im Tileset). Ein Hafen muss vorn auf einer
Wasserkachel und hinten auf festem Land stehen: An einem sanft abfallenden
Ufer markieren Sie auch die halb im Wasser liegenden Uferkacheln als Wasser.

Ein mit der Ansicht **Isometrisch** (Projektstarter) erstelltes Projekt geht
von einer solchen Karte aus, ihren Kacheln und einem spielbereiten Spieler;
TileMapEd und ScenEd bearbeiten isometrische Karten in Rauten (siehe [den
Editor](editeur.md#cartes-isometriques)).

**Versetzte Karten** (*staggered* in Tiled): Rauten im Versatz angeordnet,
jede zweite Reihe (oder Spalte) um eine halbe Zelle verschoben; die Karte ist
auf dem Bildschirm ein Rechteck. Das Spiel spielt sie wie die entsprechende
isometrische Karte: Alles Vorangehende gilt auch für sie (Sortierung, feste
Kacheln, Podeste, Wegfindung), man verlässt ihr Rechteck nicht, und die
Kamera bleibt darin. Die Entitäten der Szene liegen im Raum dieser
isometrischen Karte, wie ScenEd sie zeigt; die Objekte der Karte (Türen,
Bereiche) bleiben in Bildschirmpixeln, wie in Tiled.

Die hexagonalen Karten von Tiled werden noch nicht unterstützt: Die
Projektprüfung meldet es.

### Die Demo „Le Village“ {#la-demo-le-village}

Orvyx wird mit einem kleinen isometrischen Spiel geliefert, im Ordner
`orvyx/examples/village` des installierten Pakets, gemacht mit der Vorlage
„Isometrisch“, ohne Skript. Die Alte (Dialog) hat ihr Medaillon verloren:
Der Schlüssel zu ihrem Haus liegt in einer Truhe auf dem Hügel (ein Podest
und seine Treppe), wo ein Wolf herumstreift, der den Helden verfolgt; die
verschlossene Tür öffnet sich mit dem Schlüssel; das Innere des Hauses ist
eine **versetzte** Karte (staggered), mit ihren Möbeln als Kachelobjekte und
der Truhe des Medaillons; es zurückzubringen beendet die Quest. Die Häuser
und der Brunnen sind nach ihrer Grundfläche sortierte Kachelobjekte, die
Bäume sortierte und ausgeblendete Kulisse. Der Held bewegt sich mit Tastatur
oder Maus (Klick zum Hingehen). Die Demo schreibt das Werkzeug
`tools/examples/village.py` des Repositorys.

### Szenenübergänge {#transitions-de-scene}

Jeder Szenenwechsel geht über Schwarz: Der Bildschirm wird in 0,3 s bedeckt,
die neue Szene wird geladen und die Kamera holt den Spieler ein, dann wird
der Bildschirm in 0,3 s aufgedeckt. Dasselbe gilt für eine Tür, die Aktion
`goto`, „Neues Spiel“ (nach einer ersten Partie), „Fortsetzen“, „Spielstand
laden“, „Neu beginnen“ und das Öffnen des Niederlagenmenüs. Während der
Überblendung werden Tasten und Controller ignoriert: Der Spieler bewegt sich
nicht, ein Menü erhält dieselbe Taste nicht zweimal. Ist der Bildschirm
aufgedeckt, bleiben die Bereiche noch einen kurzen Moment ignoriert: Auf
einer Tür anzukommen schickt einen nicht sofort zurück.

Die Überblendung wird an drei Stellen eingestellt, von der allgemeinsten zur
genauesten:

| Wo | Einstellungen |
|---|---|
| Projektmanifest | `"transition": {"duration": 0.3, "color": "#000000"}` in `engine`; `"transition": false`: nie eine Überblendung |
| Tür (TileMapEd) | Eigenschaften `transition` (Sekunden, 0: keine Überblendung) und `couleur_transition` (`#rrggbb`) |
| Aktion `goto` | Einstellungen `fade` (Sekunden) und `fade_color` |

Die Dauer ist die jeder Hälfte: 0,3 s zum Bedecken, ebenso viel zum
Aufdecken. **Spiel → Projekt prüfen** meldet eine falsch geschriebene Dauer
oder Farbe. Ein Skript kann seine eigene Überblendung machen:
`self.engine.transition.fade(lambda: …, duration=0.5, color="#ffffff")`
führt die Aktion im Schwarz aus; die Ereignisse `transition.covered` und
`transition.done` werden auf dem Bus veröffentlicht.

## Steuerung {#commandes}

Das Spiel liest keine Tasten, sondern **Aktionen**. Standardmäßig:

| Aktion | Tastatur | Controller |
|---|---|---|
| `move_up`, `move_down`, `move_left`, `move_right` | Pfeiltasten, ZQSD und WASD | linker Stick, Steuerkreuz |
| `confirm` | Enter, Leertaste | A |
| `cancel` | Rücktaste, X | B |
| `attack` | J, C | X |
| `jump` | Leertaste | A |
| `inventory` | I, Tab | Y |
| `quests` | L | Back |
| `pause` | P, Esc | Start |

Der Abschnitt `input` des Manifests (oder **Spiel → Spieleinstellungen**,
siehe [den Editor](editeur.md#parametres-du-jeu)) ändert diese Tasten oder
fügt dem Spiel Aktionen hinzu:

```json
"input": {
  "dash": {"keys": ["LSHIFT"], "buttons": ["b"], "label": "Foncer"}
}
```

- `keys`: Tastennamen von pyglet (`A`…`Z`, `_0`…`_9`, `F1`…`F12`, `UP`,
  `SPACE`, `ENTER`, `LSHIFT`, `LCTRL`, `NUM_0`…);
- `buttons`: `a`, `b`, `x`, `y`, `start`, `back`, `guide`, `leftshoulder`,
  `rightshoulder`, `leftthumb`, `rightthumb`;
- `axes`: `leftstick_up` (und `_down`, `_left`, `_right`), ebenso für
  `rightstick` und `dpad`, sowie `lefttrigger` und `righttrigger`;
- `label`: dem Spieler gezeigter Name. Ohne `label` ist es der Text
  `input.<aktion>` der Sprachdateien, sonst der Name der Aktion.

Eine angegebene Liste ersetzt die Standardliste; die anderen bleiben. Ein
Skript liest eine Aktion mit `self.pressed("dash")` (gerade gedrückt) oder
`self.held("dash")` (gehalten); ein [Knotengraph](#graphes-de-nuds), ohne
Skript, mit den Ereignissen `pressed:dash`, `held:dash` und `released:dash`.

**Der Spieler ändert seine Tasten** unter **Optionen → Steuerung**: eine
Zeile bestätigen, dann die neue Taste drücken (Esc bricht ab). Eine schon von
einer anderen Aktion belegte Taste wird mit einer Meldung abgelehnt. Nur
`confirm` und `jump` können sich eine Taste teilen: Die Leertaste spricht mit
dem, der in Reichweite ist, sonst springt sie. Ein Druck, der ein Menü
schließt oder einen Dialog öffnet, wirkt nicht zusätzlich im Spiel.
**Standardsteuerung** stellt die des Spiels wieder her. Seine Wahl wird in
seinen Einstellungen gespeichert (siehe unten), mit der Sprache und den
Lautstärken.

Ist ein Controller angeschlossen, zeigt jede Zeile auch seine Tasten
(„Angriff: J, C · X“); die Zeile mit dem Controller bestätigen, dann die
neue Taste drücken (Start bricht ab). Eine Taste für eine Richtung
(`move_up`…) zu wählen, behält Stick und Steuerkreuz.

### Controller {#manette}

- Ein **während des Spiels angeschlossener** Controller wird sofort erkannt;
  ein während der Partie **abgezogener** Controller öffnet die Pause
  (Ereignisse `input.pad_connected` und `input.pad_disconnected`).
- **Fahren**: Die Trigger sind dosierbar, der rechte beschleunigt und der
  linke bremst, zusätzlich zu Stick und Tasten.
- **Vibration**: Der Controller vibriert leicht, wenn der Spieler getroffen
  wird; die Aktion `rumble` (`strength` von 0 bis 1, `duration` in Sekunden)
  lässt ihn vibrieren, wann man will (eine Truhe, die sich öffnet, eine
  Explosion). Der Spieler schaltet sie unter **Optionen → Vibration** ab, ein
  Kontrollkästchen, das nur bei angeschlossenem Controller erscheint (Test
  `controller`); seine Wahl wird in seinen Einstellungen gespeichert.
- **Anklickbare Entitäten**: Hat die Szene keinen zu steuernden Spieler (ein
  Tower Defense), springen die Richtungen von einer anklickbaren Entität zur
  nächsten in dieser Richtung, gelb umrahmt, und `confirm` klickt sie an. Die
  Maus zu bewegen entfernt den Rahmen. Die Pfeiltasten der Tastatur tun
  dasselbe.

Die [Projektprüfung](editeur.md#verifier-le-projet) meldet eine unbekannte
Taste, Schaltfläche oder Achse (Fehler), eine an mehrere Aktionen des Spiels
gebundene Taste und ein Skript, das eine Aktion liest, die das Spiel nicht
definiert (Warnungen).

## Menüs {#menus}

Esc oder P öffnet die Pause (Fortsetzen, Speichern, Optionen, Hauptmenü,
Spiel beenden). `"title_screen": true` im Abschnitt `engine` des Manifests
öffnet das Spiel mit einem Titelmenü. Optionen stellt Vollbild, Sprache,
Lautstärken und [Steuerung](#commandes) ein. Im Vollbild behält der
Bildschirm seine Auflösung, und das Bild des Spiels wird um die größte ganze
Zahl vergrößert, mit der es hineinpasst (×2 für ein Spiel in 960×540 auf
einem Bildschirm mit 1920×1080 oder 3440×1440): Das Spiel zeigt etwas mehr
drumherum, ohne dass die Pixel kleiner werden.

**Niederlage**: Fällt der Spieler auf 0, öffnet sich das Menü „Du bist
gefallen“ eine Sekunde später (Zeit, ihn fallen zu sehen; er bewegt sich
nicht mehr), und das Spiel friert darunter ein. Es bietet:

- **Spielstand laden** (falls vorhanden; Aktion `load_game`);
- **Neu beginnen**: Die Szene startet so, wie sie gespeichert ist, der
  Spieler an seinem Startplatz mit vollem Leben; der Speicher der Partie
  (Variablen) bleibt erhalten (Aktion `restart`);
- **Hauptmenü** (wenn das Spiel ein Titelmenü hat) und **Spiel beenden**.

Hat das Spiel einen [Punktestand](#score-et-meilleurs-scores), zeigt es ihn
an, und „Neuer Rekord!“, wenn er die Liste schlägt.

Rücktaste und Esc schließen es nicht. Ein Menü `menus/defeat.json` des
Projekts ersetzt es (siehe [Eigene Menüs](#menus-a-soi)): In ScreenEd geht
das Öffnen von „defeat“ von dem der Engine aus.

Das Spiel merkt sich diese Einstellungen von einem Start zum nächsten. Sie
werden im Ordner des Spielers gespeichert, nicht im Projekt, und jeder
Spieler hat daher seine eigenen:

| System | Datei |
|---|---|
| Linux | `~/.local/share/<Name des Spiels>/settings.json` |
| macOS | `~/Library/Application Support/<Name des Spiels>/settings.json` |
| Windows | `%LOCALAPPDATA%\<Name des Spiels>\settings.json` |

Nur die Einstellungen, die der Spieler geändert hat, werden dort
geschrieben. Die anderen folgen dem Manifest: die Standardsprache und das
Vollbild. Ist die Datei beschädigt, startet das Spiel trotzdem mit den
Werten des Manifests.

Das aus dem Editor mit F5 gestartete Spiel verwendet ebenfalls diese Datei.
Um die Werte des Manifests zurückzubekommen, löschen Sie sie.

### Speichern {#sauvegarde}

„Speichern“ im Pausenmenü speichert die Partie. „Fortsetzen“ erscheint dann
oben im Titelmenü und setzt sie fort. Ein Spielstand enthält:

- die Szene, in der sich der Spieler befindet;
- seine Position und seine Gesundheit;
- in dieser Szene die NPCs und Gegner: ihre Position, ihr Leben, den Zustand
  ihres Gehirns und die darin verbrachte Zeit (eine Wache in „Halte“ macht in
  „Halte“ weiter, ohne ihre Eintrittsaktionen zu wiederholen);
- das Inventar, das Geld und das Questbuch;
- endgültig entfernte Entitäten: Ein besiegter Gegner, ein aufgesammelter
  Gegenstand kommen weder zurück, wenn man wieder in die Szene kommt, noch
  beim Laden (nur mit „Neues Spiel“);
- den Speicher der Skripte (`self.state` und `self.game`) aller besuchten
  Szenen: Eine geöffnete Truhe bleibt leer, eine beiseitegetretene Wache
  bleibt beiseite;
- in einem Strategiespiel: die während der Partie ausgebildeten Einheiten
  und gesetzten Gebäude, die Vorräte jedes Lagers, die Baustellen und ihr
  Fortschritt, die Ausbildungswarteschlangen und Sammelpunkte, was in jedem
  Vorkommen bleibt, die Arbeit der Arbeiter und die Befehle der Einheiten,
  der Stand der KI jedes Lagers, was der Nebel schon aufgedeckt hat, und die
  Position der freien Ansicht.

Der Spielstand ist `saves/partie.json`, im selben Spielerordner wie die
Einstellungen. „Neues Spiel“ beginnt bei null, löscht ihn aber nicht: Man
kann immer zu „Fortsetzen“ zurückkehren. Ist die Datei beschädigt oder ist
ihre Szene aus dem Projekt verschwunden, tut „Fortsetzen“ nichts, meldet es
in der Konsole, und die Zeile verschwindet aus dem Menü.

Um einen Gegenstand aufzusammeln, entfernt die Aktion `{"action": "remove"}`
(oder `"entity": "Gemme"`) ihn endgültig. Ein Skript kann
`self.engine.remove_entity(entität)` aufrufen; mit `forever=False` kommt die
Entität zurück, wenn man wieder in die Szene kommt.

Was der Spielstand nicht behält: die Position der Entitäten anderer Szenen
(sie nehmen ihren Startplatz wieder ein, außer denen, die die Aktion `move`
mit `"keep": true` versetzt hat, wie die Wache der Demo), laufende Dialoge,
Geschosse und Partikel; in einem Strategiespiel die Auswahl, die Gruppen und
den schon berechneten Weg der Einheiten (sie berechnen ihn neu). Ein
Spielstand einer früheren Version von Orvyx wird gelesen: Was er nicht
enthält, nimmt seinen Anfangszustand an.

Ein Manager (oder ein Skript, das einen hinzufügt) behält seinen eigenen
Zustand, indem er `export_state()` definiert, das ein JSON-Wörterbuch
zurückgibt (oder `None`: nichts zu behalten), und `import_state(zustand)`, das
beim Laden aufgerufen wird, sobald die Szene und ihre Entitäten an ihrem
Platz sind.

### Eigene Menüs {#menus-a-soi}

Titel-, Pausen- und Optionsmenü werden in JSON beschrieben, wie die, die man
hinzufügt. Eine Projektdatei `menus/<name>.json` fügt ein Menü hinzu oder
ersetzt das Menü der Engine mit demselben Namen (`title`, `pause`,
`options`, `defeat`). Das Titelmenü der Demo (`menus/title.json`):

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

| Element (`type`) | Wirkung |
|---|---|
| `text` | ein Text |
| `image` | ein Bild des Projekts (`width`, `height`: seine Größe; nur eine Angabe behält die Proportionen) |
| `button` | eine Schaltfläche: ihre `action` sind [Aktionen ohne Skript](#actions-sans-script) |
| `slider` | ein Schieberegler: `value` ist `music_volume` oder `sound_volume` |
| `checkbox` | ein Kontrollkästchen: `value` ist `fullscreen` |
| `choice` | ein Wert, den man durchblättert: `value` ist `language` |
| `bar` | der Lebensbalken der Entität namens `entity` (`player`: der Spieler), `width` × `height` Pixel (160 × 10), `color` und `back`; verborgen, wenn die Entität nicht da oder tot ist (das Leben eines Bosses im HUD) |

**Platzierung**: `anchor` hängt das Element an einen Rand oder eine Ecke des
Fensters (`top_left`, `top`, `top_right`, `left`, `center`, `right`,
`bottom_left`, `bottom`, `bottom_right`); `x` und `y` versetzen es, in Pixeln
oder in Prozent des Fensters (`"8%"`), y nach unten. Elemente ohne `anchor`
folgen einander in der **Spalte** des Menüs (`flow`: Verankerung, Position,
Abstand `spacing`); `margin` fügt nach einem Element Platz hinzu.

**Stil**: `size` (Textgröße), `color`, `selected_color` (gewähltes Element),
`font` (Schriftname oder `.ttf`-Datei des Projekts), an einem Element oder
für das ganze Menü. Das Menü hat einen Hintergrund (`background`: Farbe, über
das Fenster gestrecktes Bild); `opaque` verbirgt das Spiel, sonst bleibt es
abgedunkelt sichtbar. `back: false` verhindert, dass die Rücktaste das Menü
schließt (Titelmenü).

**Texte**: Ein Text ist ein Schlüssel aus `texts` der Sprachdatei (oder der
Text selbst), in die Sprache des Spiels übersetzt; `{title}` ist der Titel
des Spiels, `{value}` der Wert eines Schiebereglers, Kontrollkästchens oder
einer Auswahl (`"options.music"`: „Musik: {value} %“), und `{name}` die
Spielvariable `name` („Münzen: {pieces}“; 0, solange sie nicht existiert);
`{items[cle]}` ist die Anzahl der Gegenstände `cle` im Inventar
(„× {items[cle]}“).

**HUD**: Ein Menü `menus/hud.json` wird während des Spielens über das Spiel
gezeichnet, ohne es zu pausieren oder die Tasten zu übernehmen: per
Verankerung platzierte Texte und Bilder, zum Beispiel ein Münzsymbol und
„× {pieces}“ oben rechts. Seine Texte folgen den Variablen der Partie.
`"health_bar": false` verbirgt dort den Lebensbalken der Engine.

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

**Bedingungen und Navigation**: `if` zeigt ein Element nur an, wenn seine
Bedingung wahr ist (`{"check": "saved"}`: Es gibt einen Spielstand;
`{"check": "title_screen"}`: Das Spiel hat ein Titelmenü;
`{"check": "languages"}`: Es hat mehrere Sprachen). `hide_if_failed`
verbirgt eine Schaltfläche, deren Aktion fehlgeschlagen ist („Fortsetzen“ mit
einem beschädigten Spielstand); `after` ändert ihren Text je nach Ergebnis
(`{"ok": "menu.saved", "failed": "menu.save_failed"}`). Hoch und Runter
(Tastatur, Steuerkreuz oder Stick) gehen die Schaltflächen, Schieberegler,
Kontrollkästchen und Auswahlen in der Reihenfolge der Liste (oder von
`order`) durch, Links und Rechts stellen einen Wert ein, Enter oder A
bestätigt. Die Maus wählt, worüber sie fährt, und bestätigt es mit einem
Klick; auf einem Schieberegler stellt der Klick den Wert ein.

Eine unlesbare Menüdatei (ungültiges JSON) wird ignoriert: Das Spiel behält
das Menü der Engine. Ein Fehler in einem Menü (unbekannter Elementtyp oder
unbekannte Aktion…) wird in der Konsole gemeldet, ohne das Spiel anzuhalten.

## Dialoge und Sprachen {#dialogues-et-langues}

Eine Figur spricht, wenn sie eine Komponente „Dialog“ (Schlüssel,
angezeigter Name) oder das Tag `dialogue:<schlüssel>` hat. Enter, Leertaste
oder die Taste A neben ihr öffnet eine Sprechblase; dieselbe Taste blättert
durch die Repliken.

Die Repliken stehen in `lang/<sprache>.json`, eine Sprache pro Datei:

```json
{
  "language": "Français",
  "texts": {"Ancien": "Ancien"},
  "dialogues": {"ancien": ["Ah, te voilà !", "Le coffre est dans la clairière."]}
}
```

`texts` übersetzt einzelne Texte (Titel des Spiels, Namen): Der Schlüssel ist
der Text in der Standardsprache. Die angebotenen Sprachen sind die des
Abschnitts `i18n` des Manifests. Die Menüs der Engine sind bereits ins
Französische, Englische, Deutsche, Spanische und Italienische übersetzt.
Diese Dateien werden in **LangEd** gefüllt (siehe [den
Editor](editeur.md#langed)), ohne JSON von Hand zu schreiben.

### Auswahl, Bedingungen und Aktionen {#choix-conditions-et-actions}

Ein Dialog kann dem Spieler eine Auswahl anbieten, eine Replik nur unter
einer Bedingung zeigen und [Aktionen](#actions-sans-script) ausführen. Seine
Schritte sind dann Texte (eine Replik) oder Objekte:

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

| Schritt | Wirkung |
|---|---|
| `"Text"` | eine Replik |
| `{"text": …}` | eine Replik; `speaker` ändert den angezeigten Namen, `if` zeigt sie nur, wenn die Bedingung wahr ist, `actions` werden ausgeführt, wenn der Spieler weitergeht |
| `{"choices": [...]}` | eine Auswahl, unter der Frage `text` (oder unter der vorigen Replik); eine Option hat einen `text` und kann `if` (nur angeboten, wenn…), `actions` und `then` (die Repliken, die auf diese Option folgen) haben; der Dialog geht danach nach der Auswahl weiter |
| `{"if": …, "then": [...], "else": [...]}` | eine Verzweigung |
| `{"actions": [...]}` | Aktionen, ohne Replik |

Jeder Schritt und jede Option kann den Dialog beenden (`"end": true`) oder
mit einem anderen fortfahren (`"goto": "schlüssel"`). Die Optionen werden mit
Hoch und Runter durchlaufen (Pfeiltasten, Steuerkreuz oder Stick des
Controllers) und mit Enter oder A bestätigt. In Bedingungen und Aktionen ist
`"self"` die sprechende Figur: `{"if": "ecarte", "entity": "self"}` liest
ihren Speicher. Ein Dialog, der nichts zu zeigen hat (alle seine Bedingungen
sind falsch), öffnet sich nicht.

**Sprachen**: Die Struktur (Auswahl, Bedingungen, Aktionen) ist die der Datei
der Standardsprache. Die anderen Sprachen übernehmen dieselbe Struktur mit
ihren Texten; ein fehlender Text wird in der Standardsprache angezeigt.

Diese Dialoge werden in LangEd gebaut, ohne JSON zu schreiben (siehe
[Dialoge mit Auswahl](editeur.md#dialogues-a-choix)).

Das alte Format, eine einfache Liste von Repliken, bleibt gültig. Ein Fehler
in einem Dialog (unbekannte Aktion, Option ohne Text…) wird im Protokoll
gemeldet, ohne das Spiel anzuhalten.

## Töne {#sons}

- Eine Komponente „Audioquelle“ mit automatischer Wiedergabe und Schleife
  liefert die Musik der Szene; hat die nächste Szene dieselbe, läuft sie
  weiter.
- Ohne Schleife wird der Ton einmal beim Betreten der Szene abgespielt.
- Die Töne der Oberfläche und des Spiels werden im Manifest eingestellt:
  `"sounds": {"menu": "...", "confirm": "...", "dialog": "..."}` (Abschnitt
  `engine`). Die anderen Schlüssel: `jump` (der Spieler springt), `pickup`
  (Gegenstand aufgesammelt), `checkpoint` (Kontrollpunkt erreicht), `hit`
  (eine Entität wird getroffen).
- Manche Komponenten haben ihren Ton: der Schütze („Ton“, beim Abfeuern),
  der Angriff (wenn er trifft), das Rohstoffvorkommen (bei jeder
  Sammelbewegung), der Arbeiter („Ton beim Bauen“), der Heiler, das Lager
  („Alarm“). In der Strategie werden diese Töne nur abgespielt, wenn der
  Spieler ihre Quelle sieht (in der Ansicht, außerhalb des Nebels), und
  derselbe Ton startet nicht vor 0,12 s erneut:
  `self.engine.sound.play_at(pfad, x, y)` tut dasselbe in einem Skript.
- `orvyx.core.sfx` erzeugt Geräusche per Code (WAV):
  `sfx.write_all(ordner)` schreibt Axt, Spitzhacke, Pflücken, Platschen,
  Hammer, Schwerter, Bogen, Katapult, Horn und Heilung; die Bausteine
  (`noise`, `tone`, `decay`, `lowpass`, `mix`…) machen weitere.

`"font"` (Abschnitt `engine`) wählt die Schrift der Texte: einen Schriftnamen
oder eine `.ttf`-Datei des Projekts (empfohlen: Sie reist mit dem Spiel).

## Partikel {#particules}

Die Komponente „Partikel“ gibt einen Effekt aus: Feuer, Rauch, Schnee,
Regen, Wasser, Funken oder Staub. „Ganzer Bildschirm“ deckt den sichtbaren
Bereich ab (Schnee, Regen); sonst folgt der Emitter der Entität, im Bereich
Breite × Höhe.

Den Effekt im Inspektor zu wählen, zeigt seine Einstellungen an, die man dann
ohne Code ändert:

| Einstellung | Wirkung |
|---|---|
| Partikel pro Sekunde | Rate (kontinuierliche Ausgabe) |
| Geschwindigkeit | mittlere Startgeschwindigkeit (Pixel pro Sekunde) |
| Richtung (°) | mittlere Richtung: 0 nach rechts, 90 nach oben, -90 nach unten |
| Streuung (°) | Winkel, in dem die Partikel starten (0: alle in die Richtung, 360: überallhin) |
| Lebensdauer (s) | mittlere Lebensdauer |
| Größe am Anfang, am Ende | Seitenlänge eines Partikels in Pixeln |
| Farbe am Anfang, am Ende | Farben (der Effekt behält sein Ein- und Ausblenden) |
| Schwerkraft | Beschleunigung nach unten (negativ: nach oben) |
| Ausgabe | kontinuierlich oder in Stößen: „Pro Stoß“ Partikel alle „Stoß alle (s)“ Sekunden (0: ein einziger Stoß) |

Eine Einstellung, die man nicht anrührt, behält den Wert des Effekts; den
Effekt zu wechseln, setzt alle Einstellungen auf die des neuen Effekts. Die
Einstellungen des Emitters „Wetter“ einer Szene gelten für ihren Schnee oder
Regen.

Auch Strategiekomponenten geben Partikel aus: die **Spur** eines Schützen
(`fire`: ein brennender Pfeil, `smoke`: der Rauch einer Kugel), der **Effekt
beim Bauen** des Arbeiters (ein Stoß bei jedem Hammerschlag, am Fuß der
Baustelle) und **Brennt** des Gebäudes: Unter der Hälfte seines Lebens steht
es in Flammen, zerstört raucht seine Ruine 20 s lang. In einem Skript
zeichnet `particles.emit(…, front=(x, y))` die Partikel in der Tiefe des
Punktes `(x, y)` (vor dem Gebäude, aus dem sie aufsteigen).

Auf einer Karte gibt ein Objekt (Punkt oder Bereich) mit der Eigenschaft
`particules` ebenfalls einen Effekt aus (`debit`: Partikel pro Sekunde);
`hauteur` (Pixel) hebt den Ausgabepunkt auf dem Bildschirm an, zum Beispiel
auf die Spitze eines Schornsteins. In der isometrischen Ansicht bewegen sich
die Partikel auf dem Bildschirm: Der Rauch steigt gerade auf, der Schnee
fällt gerade, wie auch immer die Karte ausgerichtet ist.

### Vorschau {#apercu}

Die Schaltfläche **Vorschau…** der Komponente öffnet ein Fenster, das den
Effekt animiert, mit Schiebereglern für Breite, Höhe, Rate, Geschwindigkeit,
Lebensdauer, Größen und Schwerkraft:

- Jede Änderung wird sofort auf die Szene angewendet (der Inspektor folgt)
  und mit Strg+Z rückgängig gemacht — ein Ziehen eines Schiebereglers wird in
  einem Zug rückgängig gemacht;
- **Pause** friert die Animation ein, **Neu abspielen** beginnt von vorn,
  **Stoß** gibt sofort einen Stoß aus;
- ein Effekt „Ganzer Bildschirm“ wird in einem Rahmen von der Größe der
  Spielansicht gezeigt (Projektfenster, Zoom der Hauptkamera).

Die Vorschau simuliert die Partikel genau wie die Engine: Was man dort
einstellt, sieht man auch im Spiel.

## Wetter {#meteo}

Schnee und Regen „Ganzer Bildschirm“ einer Szene sind ihr **Wetter**. Eine
Szene, die keines hat, zeigt keines: In der Demo hört der Schnee beim
Betreten des Hauses auf und setzt beim Verlassen wieder ein.

Während der Partie ändert sich das Wetter bis zum nächsten Szenenwechsel:

- durch einen **Bereich** der Karte, wenn der Spieler ihn betritt:

    | Eigenschaft | Wert |
    |---|---|
    | `meteo` | `neige` (Schnee), `pluie` (Regen) oder `aucune` (keines) |
    | `intensite` | 1: normal (Standard), 0,5: leicht, 2: Sturm (höchstens 3) |
    | `fondu` | Dauer des Übergangs in Sekunden (standardmäßig 1, 0: sofort) |

- durch ein **Skript**:

    ```python
    self.weather("pluie", intensity=2, fade=3)   # ein Gewitter kommt in 3 s
    self.weather(None)                           # es klart auf
    ```

Die Intensität multipliziert die Rate des Effekts. Von Schnee zu Regen zu
wechseln, lässt den einen verschwinden, während der andere kommt. Damit ein
Wetter von einer Szene zur nächsten anhält, kann ein Skript es in `self.game`
notieren und in seinem `start()` wieder setzen.

## Beleuchtung und Bildschirmeffekte {#eclairage-et-effets-decran}

Eine Szene kann ihre **Atmosphäre** haben: Eine Entität mit einer
Komponente **Atmosphäre** regelt Licht und Aussehen des ganzen Bildes.

| Einstellung | Wirkung |
|---|---|
| Umgebungslicht | wo keine Lampe leuchtet: Weiß für hellen Tag, Dunkelblau für die Nacht, Orange für die Dämmerung |
| Lampenschein | Schein, den die Lampen den beleuchteten Farben hinzufügen (0: keiner) |
| Vignette | sanft abgedunkelte Bildschirmränder, von 0 bis 1 |
| Sättigung | 0: Schwarzweiß, 1: normal, mehr: kräftigere Farben |
| Kontrast, Helligkeit | 1: normal |
| Tönung | mit dem ganzen Bild multiplizierte Farbe (Weiß: keine) |

Die **Lampen** erhellen die abgedunkelte Szene:

- eine Entität mit einer Komponente **Licht** (Farbe, Reichweite in Pixeln,
  Intensität, Flackern für eine Flamme, Versatz): Die Lampe folgt ihr, zum
  Beispiel eine vom Helden getragene Fackel;
- ein Kartenobjekt (Punkt oder Bereich) mit der Eigenschaft `lumiere`:

    | Eigenschaft | Wert |
    |---|---|
    | `lumiere` | eine Farbe (`#ffb860`) oder `oui` für ein warmes Licht |
    | `rayon` | Reichweite in Kartenpixeln (standardmäßig die Größe des Objekts, mindestens 64) |
    | `intensite` | standardmäßig 1, bis 3 |
    | `scintillement` | 0 (ruhig) bis 1 (sehr lebhafte Flamme) |

Die Oberfläche (Lebensbalken, Menüs, Dialoge) wird nicht abgedunkelt. Eine
Szene ohne Atmosphäre und ohne Lampe wird unverändert gezeichnet, ohne
Mehrkosten.

Ein **Skript** ändert die Atmosphäre, auf einmal oder nach und nach:

```python
self.ambience({"ambient": "#202848", "vignette": 0.5}, fade=5)   # die Nacht bricht in 5 s herein
self.ambience(None)                                              # zurück zu der der Szene
```

## Aktionen ohne Skript {#actions-sans-script}

Kartenbereiche und [Dialoge](#choix-conditions-et-actions) (und bald Menüs
und die KI) wirken ohne Skript auf das Spiel, mit in JSON geschriebenen
**Aktionen**. Eine Tür zum Beispiel, in der Eigenschaft `action` eines
Bereichs:

```json
{"action": "goto", "scene": "scenes/maison.scene", "spawn": "Entrée"}
```

Mehrere Aktionen werden als Liste geschrieben; sie werden der Reihe nach
ausgeführt.

| Aktion | Einstellungen | Wirkung |
|---|---|---|
| `set` | `var`, `value` (standardmäßig wahr), `entity` | ändert eine Variable |
| `add` | `var`, `value` (standardmäßig 1), `entity` | addiert eine Zahl zu einer Variable |
| `toggle` | `var`, `entity` | schaltet eine Variable von wahr auf falsch oder umgekehrt |
| `goto` | `scene`, `spawn`, `fade`, `fade_color` | wechselt in eine Szene, zum Kartenobjekt `spawn`, mit Überblendung (siehe [Szenenübergänge](#transitions-de-scene)) |
| `sound` | `path`, `volume` | spielt einen Ton des Projekts ab |
| `camera_shake` | `intensity`, `duration` | lässt die Ansicht wackeln (siehe [Kamera](#camera)) |
| `remove` | `entity` (standardmäßig die der Aktion) | entfernt sie endgültig aus dem Spiel: ein aufgesammelter Gegenstand (siehe [Speichern](#sauvegarde)) |
| `dialog` | `key`, `entity`, `speaker` | öffnet einen Dialog der Sprachdatei |
| `open_menu` | `menu` (`title`, `pause`, `options` oder ein Menü des Projekts) | öffnet ein [Menü](#menus-a-soi) |
| `close_menu` | `all` | schließt das oberste Menü (`all`: alle) |
| `move` | `entity`, `x`/`y`, `to` oder `dx`/`dy`, `keep` | versetzt eine Entität; mit `"keep": true` bleibt sie dort, wenn man in die Szene zurückkehrt oder die Partie lädt |
| `weather` | `effect`, `intensity`, `fade` | ändert das Wetter |
| `save` | `slot` | speichert die Partie |
| `quit` | | beendet das Spiel |
| `call` | `entity`, `method`, `args` | ruft eine Methode der Skripte der Entität auf |
| `emit` | `event`, `args` | veröffentlicht ein Ereignis der Engine |
| `damage` | `amount` (standardmäßig 1), `entity` (standardmäßig der Spieler) | zieht Leben ab (siehe [Leben und Schaden](#vie-et-degats)) |
| `heal` | `amount` (standardmäßig das ganze Leben), `entity` (standardmäßig der Spieler) | gibt Leben zurück |
| `new_game` | | startet ein neues Spiel |
| `load_game` | `slot` | lädt den Spielstand (Niederlagenmenü) |
| `give`, `take`, `use_item` | `item`, `count` | Gegenstände des Spielers (siehe [Inventar](#inventaire)) |
| `buy`, `sell`, `shop` | `item`, `price`, `count`; `items`, `sell`, `title` | Kauf, Verkauf, Laden (siehe [Geld und Laden](#monnaie-et-boutique)) |
| `quest_start`, `quest_step`, `quest_done` | `quest`, `step` | Quests des Spielers (siehe [Questbuch](#journal-de-quetes)) |
| `restart` | | startet die Szene neu, der Spieler geheilt |
| `continue` | | lädt den Spielstand |
| `wait` | `seconds` | wartet vor den folgenden Aktionen (die Zeit steht still, wenn das Spiel pausiert) |
| `graph` | `path`, `event` (standardmäßig `start`) | führt einen [Knotengraphen](#graphes-de-nuds) aus |
| `boost` | `factor` (standardmäßig 2), `duration` (standardmäßig 0,3 s), `entity` (standardmäßig der Spieler) | der Spieler sprintet: Seine Geschwindigkeit wird kurz multipliziert |
| `fire` | `entity` (standardmäßig `self`) | die Entität schießt sofort mit ihrer Komponente Schütze |
| `shooter` | `entity` (standardmäßig der Spieler), jede Einstellung des Schützen (`count`, `spread`, `cooldown`…) | ändert den Schuss der Entität: eine aufgesammelte Verbesserung |
| `scroll` | `x`, `y` (Pixel pro Sekunde) | ändert das automatische Scrollen der Ansicht (0: Sie hält an, für einen Boss) |
| `spawn` | `prefab`; `at` (Kartenobjekt oder Entität, standardmäßig `self`), `x`, `y` (Versatz), `name` | lässt eine Kopie einer [Entitätsvorlage](#modeles-dentites-et-generateurs) erscheinen |
| `spawner` | `entity` (standardmäßig `self`), `run` (`true`, `false` oder `"restart"`) | startet, stoppt oder startet einen Erzeuger neu |
| `wave` | — | startet sofort die nächste Welle der Erzeuger |
| `build` | `prefab`, `entity` (der Bauplatz, standardmäßig `self`), `free` | baut einen Turm auf einem Bauplatz und bezahlt ihn (außer mit `free`) |
| `upgrade_tower` | `entity` (standardmäßig `self`) | verbessert einen gebauten Turm und bezahlt die Verbesserung |
| `sell_tower` | `entity` (standardmäßig `self`) | verkauft einen gebauten Turm: Ein Teil seines Preises kommt zurück |
| `race` | `run` (standardmäßig `true`, oder `false`) | startet das [Rennen](#tours-de-piste) (Zeiten auf null) oder stoppt es |
| `effect` | `kind`, `duration` (standardmäßig 3), `strength`, `entity` (standardmäßig der Spieler) | gibt einen [Effekt](#effets): `slow`, `haste`, `poison`, `regen` oder `stun` |
| `cure` | `kind` (ohne: alle), `entity` (standardmäßig der Spieler) | entfernt einen Effekt |
| `score` | `points` | fügt dem [Punktestand](#score-et-meilleurs-scores) Punkte hinzu (negativ: zieht welche ab) |
| `record_score` | `board` (standardmäßig `main`) | trägt den Punktestand in die Bestenliste ein |
| `rumble` | `strength` (0 bis 1, standardmäßig 1), `duration` (Sekunden, standardmäßig 0,5) | lässt den [Controller](#manette) vibrieren, außer der Spieler hat die Vibration abgeschaltet |
| `difficulty` | `level` (`easy`, `normal`, `hard`) | Stufe des Computers für diese und die folgenden Partien (statt der der Lager); in einem Titelmenü vor `new_game`: `[{"action": "difficulty", "level": "hard"}, {"action": "new_game"}]`; die Variable `difficulty` gibt sie an |
| `send_units` | `to` (Kartenobjekt), `camp` (standardmäßig 2) | schickt die Kampfeinheiten eines Lagers zu diesem Punkt, unterwegs angreifend (siehe [Echtzeitstrategie](#strategie-en-temps-reel)) |

Die Variablen sind die der Skripte: der Speicher der Partie (`self.game`)
oder der einer Entität (`self.state`), wenn `entity` sie benennt. In
`entity` ist `"self"` die Entität, von der die Aktion ausgeht, `"player"`
der Spieler. Sie werden mit der Partie gespeichert.

**Bedingungen**: `"if"` an einer Aktion führt sie nur aus, wenn die
Bedingung wahr ist (sonst die von `"else"`):

```json
[{"action": "goto", "scene": "scenes/maison.scene", "if": "cle_trouvee",
  "else": {"action": "dialog", "key": "porte_fermee"}},
 {"if": {"if": "pieces", "ge": 10}, "then": [{"action": "add", "var": "pieces", "value": -10}]}]
```

Eine Bedingung ist ein Variablenname (`"cle_trouvee"` oder
`"!cle_trouvee"` für das Gegenteil), ein Vergleich
`{"if": "pieces", "ge": 10}` (`eq`, `ne`, `lt`, `le`, `gt`, `ge`, `in`),
`{"not": …}`, `{"all": [...]}`, `{"any": [...]}` oder ein Test der Engine:
`{"check": "scene", "scene": "scenes/maison.scene"}`,
`{"check": "in_zone", "zone": "Pré"}`, `{"check": "saved"}`,
`{"check": "has_item", "item": "cle"}`,
`{"check": "quest_active", "quest": "pont"}` (`quest_done`: beendet),
`{"check": "player_near", "distance": 40}` (der Spieler ist weniger als 40
Pixel von der Entität entfernt; `player_far`: mehr),
`{"check": "health_below", "percent": 30}`, `{"check": "waves_done"}` (die
letzte Welle ist vorbei), `{"check": "race_finished"}` (der Spieler hat das
Ziel erreicht), `{"check": "camp_defeated", "camp": 2}` (dieses Lager hat
keine Einheit und kein Gebäude mehr), `{"check": "controller"}` (ein
Controller ist angeschlossen), `{"check": "has_effect", "kind": "poison"}`
(der Spieler hat diesen [Effekt](#effets)), `{"check": "has_scores"}` (die
Bestenliste ist nicht leer) und `{"check": "new_record"}` (der letzte
Punktestand schlägt sie). Die Übergänge der KI haben zusätzlich
`sees_player`, `timer` (`seconds`) und `event` (`event`), siehe [Zustände und
Übergänge](#etats-et-transitions).

Eine unbekannte oder fehlschlagende Aktion wird in die Konsole geschrieben
(mit dem Bereich, aus dem sie kommt); die folgenden werden trotzdem
ausgeführt. Auch ein Skript kann sie nutzen: `self.run([...])`,
`self.check(bedingung)`.

### Knotengraphen {#graphes-de-nuds}

Dieselben Aktionen und Bedingungen als mit der Maus verbundene Knoten in
[LogicEd](editeur.md#logiced): Dateien `logic/*.graph` (JSON). Ein Graph
beginnt mit einem oder mehreren benannten **Ereignissen**; die Aktion
`graph` führt eines aus:

```json
{"action": "graph", "path": "logic/porte.graph", "event": "start"}
```

| Knoten | Anschlüsse | Übersetzung |
|---|---|---|
| Ereignis | ein Ausgang | benannter Startpunkt (`start`…) |
| Aktion | Eingang, Ausgang | die Aktion selbst (die ganze Tabelle oben) |
| Bedingung | Eingang, „wenn“, Ausgänge „wahr“ und „falsch“ | `{"if": …, "then": […], "else": […]}` |
| Sequenz | Eingang, Ausgänge 1, 2… | die Ausgänge nacheinander |
| Warten | Eingang, Ausgang | `{"action": "wait", "seconds": …}` |
| Test, Nicht, Alle, Mindestens eine | Werte | eine Bedingung, `not`, `all`, `any`, mit dem „wenn“ einer Bedingung verbunden |

Ein über zwei Wege erreichter Knoten wird zweimal übersetzt; eine Schleife
ist ein Fehler. Ein Warten in einer Sequenz verzögert auch die folgenden
Ausgänge. Die Übersetzung erfolgt beim Laden: Das Spiel führt gewöhnliche
Aktionslisten aus, und ein geänderter Graph wird beim nächsten Aufruf neu
gelesen.

**Einen Graphen an das Spiel anschließen**, ohne Aktion `graph`:

- an einer **Entität**, mit der Komponente „Logic“ (Einstellung `graph`):
  Die Entität ist das `self` seiner Aktionen. Ihre Ereignisse:

    | Ereignis | Wann |
    |---|---|
    | `start` | die Szene wurde gerade geladen |
    | `pressed:dash` | die Eingabeaktion `dash` wurde gerade gedrückt (siehe [Steuerung](#commandes)) |
    | `held:dash` | sie wird gehalten (bei jedem Bild) |
    | `released:dash` | sie wurde gerade losgelassen |
    | `enter:Pont`, `exit:Pont` | der Spieler betritt den Kartenbereich „Pont“, verlässt ihn |

    Während eines Dialogs oder eines Menüs lösen Eingabeaktionen nichts aus.

- an einem **Bereich** von TileMapEd, mit der Eigenschaft `graphe`: Seine
  Ereignisse `enter` und `exit` werden ausgeführt, wenn der Spieler ihn
  betritt und verlässt, wie `action` und `action_sortie` (die gültig
  bleiben, allein oder mit einem Graphen).

In der Demo sprintet der Held mit Umschalt (oder der Taste B) dank des
Graphen `logic/heros.graph`: `pressed:dash` → Bedingung („sprintet nicht
schon“) → `set fonce` → `boost` → Ton → Warten 0,6 s → `set fonce false`. Die
Tür des Hauses ist der Graph `logic/porte_maison.graph`: `enter` → `goto`.

Während das mit F5 gestartete Spiel läuft, **leuchten** die gerade
ausgeführten Knoten in LogicEd **auf**. Die
[Projektprüfung](editeur.md#verifier-le-projet) meldet eine unbekannte
Eingabeaktion (`pressed:foncer` ohne Aktion `foncer`), einen benannten
Bereich, der nicht in den Karten der Szene ist, und einen Bereichsgraphen,
der fehlt oder weder ein Ereignis `enter` noch `exit` hat.

## Skripte {#scripts}

Die Komponente „Script“ gibt eine `.py`-Datei des Projekts an. Sie definiert
eine von `Behaviour` abgeleitete Klasse; die Engine ruft ihre Methoden auf:

```python
from orvyx.runtime.script import Behaviour


class Coffre(Behaviour):
    def on_interact(self, player):          # Aktionstaste vor der Entität
        if self.state.get("ouvert"):
            self.say("Le coffre est vide.")
        else:
            self.state["ouvert"] = True     # bleibt, wenn man zurückkommt
            self.burst("étincelles")
            self.say("Tu trouves une épée !")
        return True                         # das Skript hat sich darum gekümmert
```

| Methode | Aufgerufen, wenn |
|---|---|
| `start()` | die Szene beginnt |
| `update(dt)` | bei jedem Bild (nicht während der Pause) |
| `on_interact(player)` | der Spieler vor der Entität Aktion drückt |
| `on_zone_enter(zone)`, `on_zone_exit(zone)` | die Entität einen Bereich betritt, ihn verlässt |
| `on_collision(other)` | die Entität eine Mauer oder eine andere Entität berührt |
| `on_dialog_end(key)` | ein Dialog der Entität sich schließt |
| `stop()` | die Szene endet |
| `on_reload()` | die Datei des Skripts gerade geändert und neu gelesen wurde (siehe unten) |

Abkürzungen: `self.say(...)`, `self.talk(schlüssel)`, `self.burst(effekt)`,
`self.emit(effekt)`, `self.weather(wetter)`, `self.play_sound(datei)`,
`self.move_to(x, y)`, `self.find(name)`, `self.player`,
`self.text(schlüssel)`, `self.run(aktionen)`, `self.check(bedingung)`,
`self.pressed(aktion)`, `self.held(aktion)`. `self.state` ist der Speicher
der Entität, `self.game` der der Partie (Quests); „Neues Spiel“ leert sie.
Der Spielstand behält sie, sofern man einfache Werte darin ablegt: Zahlen,
Texte, `True`/`False`, `None`, Listen und Wörterbücher. Der Rest (eine
Entität, ein Python-Objekt) wird nicht gespeichert, mit einer Warnung in der
Konsole. Ein Skript kann seine Nachbarn aus demselben Ordner importieren.

Ein Fehler in einem Skript wird in die Konsole geschrieben (Datei und Zeile)
und stoppt nur dieses Skript; das Spiel läuft weiter. Die Einzelheiten der
Klassen stehen in der [API der Engine](../api/runtime.md).

### Ein Skript ändern, während das Spiel läuft {#modifier-un-script-pendant-que-le-jeu-tourne}

Wird eine `.py`-Datei eines Skriptordners gespeichert, liest das mit F5
gestartete Spiel sie in weniger als einer Sekunde neu, ohne Neustart:

- Die Verhaltensweisen dieses Skripts werden durch die neue Version ersetzt;
- sie behalten ihre Attribute (`self.compteur`…) und ihr `self.state`;
- `start()` wird nicht erneut aufgerufen, `on_reload()` schon;
- ein geändertes Nachbarmodul (`outils.py`) lässt die Skripte des Ordners
  neu lesen;
- ein durch einen Fehler gestopptes Skript läuft wieder, sobald es
  korrigiert ist.

Enthält die neue Version einen Fehler, läuft die alte weiter und der Fehler
wird in der Konsole angezeigt. Die Dateien `lang/*.json` werden ebenso neu
gelesen: Eine korrigierte Replik erscheint beim nächsten Dialog.

Ein exportiertes Spiel überwacht seine Dateien nicht.

## Bildschirmfotos {#captures-decran}

`orvyx.runtime.capture` spielt das Spiel ein paar Sekunden lang, ohne ein
Fenster zu öffnen, und speichert das Bild als PNG (Bilder für die
Dokumentation, Tests):

```python
from orvyx.runtime import capture
from pyglet.window import key

capture.capture("mon_jeu", "village.png", seconds=2, actions={
    0.1: lambda engine: engine.input.on_key_press(key.ENTER, 0),   # „Neues Spiel“
})
```

Ohne Bildschirm (Server, kontinuierliche Integration) wird außerhalb des
Bildschirms über EGL gezeichnet; man muss nur `orvyx.runtime` vor
`pyglet.window` importieren. Isometrische Karten werden auf dieselbe Weise
aufgenommen.
