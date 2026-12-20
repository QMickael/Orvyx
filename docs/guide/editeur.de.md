# Der Editor

## Das Fenster {#la-fenetre}

- **Projektstarter** (beim Start oder über **Spiel → Projektstarter…**,
  Strg+Alt+O): zuletzt verwendete Projekte, neues Projekt, Ordner öffnen und
  die mitgelieferten [Beispiele](../exemples.md) zum Kopieren und Öffnen.
- **Menü Spiel**: Projekte (Starter, neu, importieren, schließen), alles
  speichern, starten, prüfen, Gegenstände des Spiels, Quests des Spiels,
  Spiel erstellen und exportieren, beenden.
- **Menü Einstellungen → Einstellungen**: siehe
  [Einstellungen](#preferences).
- **Linke Leiste**: die sieben Editoren; darunter **Alles speichern**,
  **Spiel starten** / **Spiel beenden** und **Spiel erstellen** (der Hammer:
  eine ausführbare Datei, siehe [die Befehlszeile](ligne-de-commande.md)).

Jeder Editor hat eigene Menüs, eine Werkzeugleiste und eine Statusleiste.
Seine **Bereiche** (Hierarchie, Ebenen, Explorer…) lassen sich verschieben,
als Fenster abdocken oder schließen; das Menü **Ansicht** des Editors öffnet
sie wieder. Die Anordnung wird von Sitzung zu Sitzung gespeichert, ebenso die
geöffneten Dateien, der angezeigte Tab und die Fenstergröße.

### Auswahllisten {#listes-de-choix}

Felder, die etwas aus dem Projekt benennen, bieten eine Liste an, statt einen
Namen eintippen zu lassen: Szenen, Menüs, Töne, Dialog- und Textschlüssel,
bereits verwendete Variablen, Entitäten der Szene, Kartenobjekte
(Streifbereich, Patrouillenweg, Ankunftspunkt). Man kann immer einen Namen
tippen; die Liste filtert sich dabei.

| Wo | Felder |
|---|---|
| Inspektor von ScenEd | Gehirn: Streifbereich, Patrouillenweg; Dialogue: Schlüssel |
| KI-Zustände | Bereich, Patrouille, Eintritts- und Austrittsaktionen, Bedingungen der Übergänge |
| Aktionen (überall) | `var`, `entity`, `scene`, `spawn` (Objekte der gewählten Szene), `path` (Töne), `key` (Dialoge), `menu`, `to`, `effect`, `item`, `quest` |
| Bedingungen (überall) | Variable, Szene, Bereich, Gegenstand, Quest |
| TileMapEd, Eigenschaften | `cible`, `arrivee` (Objekte der Zielszene), `dialogue`, `particules`, `meteo`, `graphe` |
| LogicEd, Ereignisse | Eingabeaktionen (`pressed:dash`…), Bereiche (`enter:Pont`) |
| ScreenEd | Text eines Elements (Textschlüssel), Aktionen, Bedingung „Angezeigt, wenn“ |

Ein **unbekannter** Wert wird rot geschrieben, mit einem Tooltip: eine
Szene, ein Dialog oder ein Objekt, das nicht existiert, oder eine Variable,
die eine Bedingung liest, obwohl keine Aktion und kein Skript ihr einen Wert
gibt (die Bedingung wäre immer falsch). Das Schreiben einer neuen Variable
(`set`) wird nicht gemeldet, und ein Menütext nur, wenn er wie ein Schlüssel
aussieht (`menu.credits`). Die Listen werden neu gelesen, wenn sich eine
Projektdatei ändert; LangEd und ScenEd ergänzen, was noch nicht gespeichert
ist (Dialoge, Entitäten, Karten der geöffneten Szene).

### Gegenstände des Spiels {#objets-du-jeu}

**Spiel → Gegenstände des Spiels…** öffnet die Liste der Gegenstände
(`items/*.json`): ＋ erstellt einen (seine Kennung wird zum Dateinamen), －
löscht ihn. Für den gewählten Gegenstand: Name und Beschreibung (ein Text
oder ein Schlüssel der Sprachdateien, mit seiner Übersetzung darunter),
Symbol (ein Bild des Projekts, mit Vorschau), stapelbar, Preis, wird beim
Benutzen verbraucht, und die Aktionen beim Benutzen (derselbe Editor wie in
LangEd). Jede Änderung wird sofort gespeichert. Siehe
[Inventar](moteur.md#inventaire).

### Spieleinstellungen {#parametres-du-jeu}

**Spiel → Spieleinstellungen** öffnet die Einstellungen des Manifests. Der
Tab **Steuerung** zeigt eine Zeile pro Aktion: die der Engine (`move_up`,
`attack`, `pause`…), dann die des Projekts, mit ihren Tasten und dem
Controller. ＋ fügt eine Projektaktion hinzu (`dash`, `interact`…), －
entfernt sie; **Standardbelegung** gibt einer Engine-Aktion ihre
ursprünglichen Tasten zurück. Für die gewählte Aktion:

- **Dem Spieler angezeigter Name**: der auf der Seite „Steuerung“ der
  Optionen (ein Text oder ein Schlüssel der Sprachdateien);
- **Tasten**: **Taste hinzufügen…** wartet, bis man die gewünschte Taste
  drückt (Esc bricht ab); **Taste entfernen** entfernt die gewählte;
- **Controller**: die Tasten und Achsen (Richtungen der Sticks und des
  Steuerkreuzes, Trigger) zum Ankreuzen.

Eine Taste, die mehreren Spielaktionen zugewiesen ist, wird rot geschrieben,
mit der Liste der Konflikte unter der Tabelle. „Abbrechen“ (`cancel`) dient
nur in Menüs: Es darf eine Taste mit einer Spielaktion teilen. Jede Änderung
wird sofort im Manifest gespeichert (Abschnitt `input`).

### Quests des Spiels {#quetes-du-jeu}

**Spiel → Quests des Spiels…** öffnet die Liste der Quests
(`quests/*.json`): ＋ erstellt eine (ihre Kennung wird zum Dateinamen), －
löscht sie. Für die gewählte Quest: Titel und Beschreibung (ein Text oder ein
Schlüssel der Sprachdateien, mit seiner Übersetzung darunter), dann die Liste
der Schritte: ＋ fügt einen Schritt nach dem gewählten hinzu, － entfernt ihn,
↑ und ↓ verschieben ihn; ein Doppelklick ändert seinen Text. Jede Änderung
wird sofort gespeichert. Die Aktionen `quest_start`, `quest_step`,
`quest_done` und die Bedingungen `quest_active`, `quest_done` wählt man im
Aktionseditor (LangEd, ScreenEd, KI-Zustände), mit der Liste der Quests des
Projekts. Siehe [Questlog](moteur.md#journal-de-quetes).

### Projekt prüfen {#verifier-le-projet}

**Spiel → Projekt prüfen** speichert alles und sucht dann nach defekten
Verweisen, die man sonst erst im Spiel bemerken würde:

- eine Tür (`cible`, Aktion `goto`) zu einer fehlenden Szene oder ein
  Ankunftspunkt, der in der Karte dieser Szene nicht existiert;
- ein Bild, ein Ton, eine Schrift, eine Karte oder ein Skript, das nicht
  gefunden wird (Manifest, Komponenten, Tilesets, Menüs);
- ein unbekannter Dialog (Komponente Dialogue, Eigenschaft `dialogue`,
  Aktion `dialog`, `goto` eines Dialogs), ein unbekanntes Menü
  (`open_menu`), ein unbekannter Partikel- oder Wettereffekt;
- ein Streifbereich oder Patrouillenweg der KI, der in den Karten der Szene
  nicht gefunden wird, ein ungültiger KI-Zustand;
- eine falsch geschriebene Aktion oder Bedingung (ungültiges JSON, fehlende
  Einstellung) oder eine Entität, ein Kartenobjekt, ein Gegenstand oder eine
  Quest, die sie nennt und die nicht existiert;
- ein unlesbarer oder fehlerhafter Gegenstand oder eine solche Quest (eine
  Quest ohne Titel, Schritte, die keine Texte sind);
- ein unlesbarer Knotengraph, ein ungültiger Knoten, eine unmögliche
  Verbindung, eine Schleife oder ein gestarteter Graph (Aktion `graph`), der
  fehlt oder dem das gewünschte Ereignis fehlt;
- ein Syntaxfehler in einem Skript.

Das sind **Fehler**. **Warnungen** weisen eher auf Vergessenes hin: fehlende
Übersetzung, nie erreichter KI-Zustand, unmöglicher Dialogzweig, Knoten, den
kein Ereignis ausführt, Menütext, der wie ein unbekannter Schlüssel aussieht.

Ein Doppelklick auf ein Problem öffnet seine Datei an der richtigen Stelle:
die Entität in ScenEd (und den fehlerhaften Zustand im Bereich der
KI-Zustände), das Objekt in TileMapEd, den Dialog oder Text in LangEd, das
Element in ScreenEd, den Knoten in LogicEd, die Zeile in CodEd. **Erneut
prüfen** startet die Prüfung nach der Korrektur neu. Dieselbe Prüfung gibt es
in der Befehlszeile: `orvyx check`.

## ScenEd {#scened}

Baut die Szenen des Spiels.

- **Hierarchie**: der Baum der Entitäten. Standardmäßig **gruppiert er sie
  nach Art**: Welt (Kamera, Karte, Lager, Stimmung), Gebäude, Einheiten,
  Ressourcen, Figuren, Objekte, Sonstiges; Gebäude und Einheiten nach Lager,
  wenn die Szene mehrere hat; drei oder mehr Entitäten mit demselben Namen
  und einer Nummer („Baum 1“, „Baum 2“…) werden zusammengefasst und
  eingeklappt („Baum ×120“). Das Auge einer Gruppe zeigt oder verbirgt die
  ganze Gruppe; Rechtsklick auf eine Gruppe: **Ganze Gruppe auswählen**. Die
  Ebenen-Schaltfläche der Kopfzeile wechselt zurück zur **Szenenreihenfolge**,
  in der man per Ziehen und Ablegen Elternteil oder Reihenfolge ändert. Ein
  Klick auf Auge oder Schloss verbirgt oder sperrt eine Entität; Doppelklick
  oder ++f2++ zum Umbenennen; Rechtsklick, um ein Kind hinzuzufügen, zu
  duplizieren, zu löschen.
- **Ansicht**: die Szene und ihre Entitäten (Karten, Sprites, Collider,
  Kameras). Werkzeuge Auswählen, Verschieben, Ansicht verschieben, Zoom;
  Raster, Magnet, Anzeige der Collider, Kameras und Namen. Eine animierte
  Entität (Komponente Animation) wird mit ihrem ersten Ruhebild gezeichnet,
  wie das Spiel sie zeigt, nicht mit ihrem ganzen Spritesheet. Eine Entität
  ohne Bild (Musik, Wetter, Partikel, Gruppe…) ist ein rundes **Abzeichen**
  mit dem Symbol ihres Typs; Abzeichen an derselben Stelle reihen sich
  nebeneinander. Eine Kamera zeigt den Rahmen ihrer Sicht, mit ihrem
  Abzeichen in der Ecke: Sie verdeckt den Spieler, dem sie folgt, nicht mehr
  und wird über ihr Abzeichen ausgewählt. Jeder Name wird dort platziert, wo
  er weder einen anderen Namen noch ein Abzeichen überdeckt; **Ansicht → Alle
  Namen anzeigen**, abgewählt, zeigt nur den Namen der überfahrenen Entität
  und der Auswahl.

    ![Die Dorfszene der Demo in ScenEd](images/scened-village.png)
- **Inspektor**: die Komponenten der ausgewählten Entität — Transform,
  Sprite, Starrkörper, Box- oder Kreis-Collider, Kamera, Skript, Logic (ein
  [Knotengraph](#logiced), der an die Entität angeschlossen ist),
  Audioquelle, Tilemap-Renderer, Partikel (Schaltfläche **Vorschau…**: der
  animierte Effekt, mit Schiebereglern einstellbar, siehe
  [Partikel](moteur.md#apercu)).
- **Projekt**: die Dateien des Projekts. Doppelklick auf eine Szene öffnet
  sie; ein Bild in die Ansicht ziehen erstellt eine Sprite-Entität.
- **KI-Zustände** (unter der Ansicht): die Zustandsmaschine der
  Komponente Gehirn der ausgewählten Entität, als Knoten (Zustände, Eintritts-
  und Austrittsaktionen) und Verbindungen (Übergänge), im selben
  Grapheneditor wie [LogicEd](#logiced) (siehe [Zustände und
  Übergänge](moteur.md#etats-et-transitions)).

Alle Änderungen lassen sich rückgängig machen (++ctrl+z++) und
wiederherstellen (++ctrl+y++ oder ++ctrl+shift+z++), in einer einzigen Liste
für die ganze Szene: Ansicht, Hierarchie, Inspektor und KI-Zustände. Drei
Änderungen in drei Bereichen werden in umgekehrter Reihenfolge rückgängig
gemacht, egal in welchem Bereich der Cursor steht, sogar in einem
Eingabefeld. Eine fortlaufende Änderung (eine Entität oder einen Zustand
ziehen, einen Wert tippen, einen Schieberegler bewegen) wird in einem Schritt
rückgängig gemacht. Das Menü **Bearbeiten** und der Tooltip sagen, was
rückgängig gemacht wird („Rückgängig: Zustand Patrouille verschieben“); die
Statusleiste bestätigt, was rückgängig gemacht wurde.

### Die KI sehen {#voir-lia}

Wenn die ausgewählte Entität ein Gehirn hat, zeichnet die Ansicht, was sie
tut:

| Zeichnung | Farbe | Was |
|---|---|---|
| gestrichelter Kreis | gelb | Sichtweite (Verfolgung, Flucht, Test „sieht den Spieler“) |
| gepunkteter Kreis | rot | Abstand, ab dem eine Verfolgung aufgegeben wird |
| durchscheinender Bereich | grün | Streifbereich (Kartenobjekt); ohne Bereich ein Kreis mit dem Streifradius |
| nummerierte, verbundene Punkte | Akzent | Patrouillenweg, in Reihenfolge (die Patrouille kehrt zum ersten zurück) |
| Strichpunkt-Kreis | orange | Abstand eines Übergangs: „→ Halt: Spieler näher als 40 px“ |

Ist im Bereich „KI-Zustände“ ein Zustand gewählt, nur was dieser Zustand
tut; sonst alles, was seine Zustände tun.

**Im Spiel**: Während das aus dem Editor gestartete Spiel (++f5++,
++shift+f5++) in der geöffneten Szene läuft, ist der Zustand, in dem sich
jede KI befindet, im Bereich grün umrandet, mit „● im Spiel“: Man sieht die
Wache von „Patrouille“ zu „Halt“ wechseln, wenn sich der Held nähert. Das
Spiel schreibt diesen Zustand in eine temporäre Datei (Variable
`ORVYX_STATUS_FILE`), die der Editor wieder liest; ein exportiertes Spiel
schreibt sie nicht.

### Die Schüsse sehen {#voir-les-tirs}

Wenn die ausgewählte Entität einen Schützen hat (siehe [Schüsse und
Scrollen](moteur.md#tirs-et-defilement)), zeichnet die Ansicht einen Pfeil
pro Projektil, ausgehend von der Mündung (Schussursprung X und Y): Eine
Fächersalve ist so zu sehen, wie sie ist. Eine gepunktete Linie verlängert
den mittleren Pfeil bis zur Reichweite (Geschwindigkeit × Lebensdauer). Dreht
sich die Richtung mit jedem Schuss, werden die nächsten drei Schüsse immer
blasser gezeichnet: Die Spirale lässt sich erahnen, bevor man das Spiel
startet.

Die Farbe sagt, wen die Projektile verletzen: rot den Spieler, grün die
Gegner, orange alle. Die Beschriftung fasst den Rest zusammen: wann die
Entität schießt, die Reichweite, „zielt auf ihr Ziel“ (der Pfeil zeigt dann
die Richtung ohne Ziel), die Drehung.

**Szene → Ab dieser Szene starten** (++shift+f5++) startet das Spiel direkt
in der angezeigten Szene, ohne Titelmenü: praktisch, um einen Raum
auszuprobieren, ohne das ganze Spiel zu durchqueren. Die Szene wird zuerst
gespeichert, wenn sie geändert wurde. ++f5++ startet das Spiel immer von
Anfang an.

### Konsole {#console}

Der Bereich **Konsole**, als Tab neben den KI-Zuständen, zeigt, was das mit ▶
gestartete Spiel sagt: seine `print`-Ausgaben, seine Fehler und sein
Protokoll (Stufe, Modul, Meldung). Fehler sind rot, Warnungen orange; ihre
Anzahl erscheint auf dem Tab („Konsole (2)“). Das Protokoll bleibt lesbar,
wenn das Spiel geschlossen ist.

- Die Liste oben links wählt die angezeigten Stufen (alle, Warnungen und
  Fehler, nur Fehler); das Feld daneben durchsucht die Meldungen.
- **Beim Start leeren** (standardmäßig angehakt) leert die Konsole bei jedem
  Start; abgewählt, werden die Durchläufe angehängt. Der Besen in der
  Kopfzeile leert sie sofort.
- **Doppelklick** auf eine Meldung, die eine Datei nennt: ein Skriptfehler
  (sein Python-Traceback), `scripts/coffre.py:12`… Die Datei öffnet sich an
  der richtigen Zeile: ein Skript in CodEd, eine Karte in TileMapEd. In einem
  Traceback zählt die Zeile des Projekts (das fehlerhafte Skript), nicht die
  der Engine.
- Man liest dort auch die Fehler eines Skripts, das während des Spiels
  geändert wurde (die alte Version läuft weiter), und die Warnungen der
  Aktionen mit ihrem Auslöser: „Action (zone Puits): unbekannte Aktion…“,
  „Szenenwechsel unmöglich (Tür Sortie)…“.

Die Konsole liest nur: Sie sendet nichts an das Spiel.

Enthält die Szene eine **isometrische Karte**, zeigt die Ansicht sie als
Rauten, und die Entitäten werden **in Kartenkoordinaten** platziert: Eine
Entität steht mit den Füßen auf ihrer Position, ihre Collider sind Rauten,
das Raster folgt den Zellen der Karte, und der Magnet setzt die Entitäten in
die Mitte einer Zelle. Die Entitäten werden von hinten nach vorne gezeichnet,
wie im Spiel, und der Rahmen einer Kamera bleibt innerhalb der Karte, wie im
Spiel.

## TileMapEd {#tilemaped}

Zeichnet Kachelkarten im Tiled-Format (`.tmj`): Bereich **Ebenen**
(Kacheln, Objekte, Bilder), Bereich **Tilesets** (in Kacheln zerlegte
Bilder), Werkzeuge Stift, Radierer, Füllen, Auswahl, Pipette, Stempel;
Objektwerkzeuge (Mauern, Türen, Bereiche, Punkte, Kachelobjekte) und Bereich
**Objekt** für ihre Eigenschaften. Siehe das
[Tutorial](../tutoriels/carte-de-tuiles.md).

### Isometrische Karten {#cartes-isometriques}

**Neue Karte** bietet die Ausrichtung an: **Orthogonal** (quadratische
Kacheln), **Isometrisch** (rautenförmige Kacheln, doppelt so breit wie hoch;
die Ansicht des Projekts wird vorgeschlagen) oder **Isometrisch versetzt**
(siehe unten). Auf einer isometrischen Karte geschieht alles in Rauten, wie
in Tiled: Raster, überfahrene Zelle, Auswahlrechteck, Stempel, Radierer und
Füllen. Die Kacheln behalten ihre Größe und sind am unteren Rand ihrer Raute
ausgerichtet: Ein Baum von 64 × 96 ragt nach oben hinaus.

Die Objekte (Mauern, Türen, Bereiche, Punkte) bleiben im **Kartenraum**, dem
des Spiels: Eine Zelle ist dort ein Quadrat mit der Seitenlänge „Kachelhöhe“.
Ein Rechteck wird also als Raute gezeichnet, und der Magnet richtet die
Objekte an den Zellen aus. Automatische Kacheln werden genauso gemalt. Die
gespeicherte Karte bleibt eine gewöhnliche Tiled-Karte, die sich unverändert
in Tiled öffnen lässt. **Als PNG exportieren** liefert die ganze Karte,
einschließlich der hohen Kacheln der ersten Reihe.

**Isometrisch versetzt** (*staggered* in Tiled): versetzt angeordnete Rauten,
eine rechteckige Karte. Auch hier geschieht alles in Rauten, aber die Objekte
sind in Bildschirmpixeln, wie in Tiled: Der Magnet richtet sie in
halben Zellen aus. Eine in Tiled erstellte versetzte Karte (versetzte Reihen
oder Spalten, gerade oder ungerade) öffnet und speichert sich unverändert.

### Feste Kacheln {#tuiles-solides}

Unter dem Bereich **Tilesets** macht **Fest** die gewählte Kachel
unpassierbar: Man malt sie einfach, ohne darunter eine Mauer in der Ebene
„Collisions“ zu zeichnen. Der Prozentsatz regelt ihre **Grundfläche**: 100 %
blockiert die ganze Zelle (Wasser, ein Steinblock), weniger ein zentriertes
Quadrat (ein Baumstamm, 40 %). Feste Kacheln sind im Tileset mit einer
farbigen Ecke markiert; auf der Karte werden ihre Mauern gepunktet gezeichnet
(Rauten in isometrischer Ansicht). Rückgängig zu machen; es ist die
Kacheleigenschaft `solide` von Tiled, die sich auch in Tiled einstellen
lässt.

**Oberseite** regelt **Klippen und hohe Mauern**: um wie viele Pixel die
Oberseite der Kachel über ihrer Zelle gezeichnet wird (ein Klippenblock von
44 px: 44). Auf dem Bildschirm verdeckt diese Oberseite den Boden dahinter;
die Engine verlängert dort die Mauer, damit keine Einheit dort steht und
aussieht, als liefe sie auf dem Plateau. Die Verlängerung geht zum oberen
Bildschirmrand (Norden und Westen in isometrischer Ansicht) und endet an
einer benachbarten, ebenso hohen Zelle: Ein Plateau aus diesen Kacheln wird
nur an seinen hinteren Rändern verlängert. Die Kachel wird außerdem fest. Es
ist die Kacheleigenschaft `falaise` von Tiled.

### Oberflächen {#surfaces}

Daneben sagt die Liste **Oberfläche**, was die gewählte Kachel mit den
Fahrzeugen eines Rennens macht: **Straße** (nichts), **Gras** (langsamer),
**Sand** (langsamer, rutscht etwas), **Schlamm** (viel langsamer), **Eis**
(rutscht). Kacheln mit einer Oberfläche sind unten links mit einer farbigen
Ecke markiert. Rückgängig zu machen; es sind die Kacheleigenschaften
`vitesse` (multipliziert die Höchstgeschwindigkeit) und `glisse` (0 bis 1)
von Tiled: Von Hand in Tiled eingestellt, zeigt die Liste **Benutzerdefiniert**
an und behält sie. Was das im Spiel ändert: siehe [Rennen von
oben](moteur.md#course-vue-de-dessus).

### Podeste und Treppen {#estrades-et-escaliers}

Rechtsklick auf eine Kachelebene, **Stufe…**: 0 für den Boden, 1 und mehr
für ein **Podest** (jede bemalte Zelle der Ebene ist Boden in dieser Höhe);
die Stufe wird neben dem Namen der Ebene angezeigt. Unter **Tilesets** macht
**Treppe** aus der gewählten Kachel eine Treppe, die die Stufe ihrer Ebene
mit der darüber verbindet. Beides ist rückgängig zu machen, und es sind die
Eigenschaften `niveau` (Ebene) und `escalier` (Kachel) von Tiled. Was das im
Spiel ändert: siehe [Podeste und Treppen](moteur.md#cartes-isometriques).

### Relief {#relief}

Auf einer isometrischen Karte formt das Werkzeug **Relief** (`H`, ein Berg)
Hügel: Es wirkt auf die **Ecken** der Zellen, und der Punkt zeigt die Stufe
der anvisierten Ecke.

- Klick: hebt die Ecken unter dem Pinsel um eine Stufe; Rechtsklick: senkt
  sie;
- Umschalt + Klick: ebnet auf die Stufe der ersten berührten Ecke ein (ein
  Plateau);
- Strg + Klick: glättet (jede Ecke nimmt den Durchschnitt ihrer Nachbarn).

Beim Ziehen wird jede Ecke nur einmal pro Pinselstrich berührt; die Nachbarn
folgen, damit der Hang sanft bleibt (höchstens eine Stufe zwischen zwei
benachbarten Ecken). Ein Pinselstrich wird in einem Schritt rückgängig
gemacht. TileMapEd und ScenEd zeigen das Relief wie das Spiel (verformte und
beleuchtete Bodenkacheln, auf den Boden gelegtes Raster). Was das im Spiel
ändert: siehe [Relief](moteur.md#cartes-isometriques).

### Kachelobjekte {#objets-tuiles}

Das Werkzeug **Kachelobjekt** (`J`) setzt die in **Tilesets** gewählte
Kachel frei auf die aktive Objektebene, außerhalb des Rasters der
Kachelebenen: ein Haus, ein Felsen, ein mehrere Kacheln hoher Baum. Mit dem
Magneten richtet sich der untere Rand des Bildes an der angeklickten Zelle
aus (ihrer vorderen Ecke in isometrischer Ansicht); ohne ihn (Strg) wird es
pixelgenau gesetzt. Man wählt es durch Klick auf sein Bild aus und
verschiebt es durch Ziehen oder mit den Pfeiltasten.

Seine **Grundfläche** wird gepunktet gezeichnet, wenn es ausgewählt ist: Sie
sortiert es im Spiel mit den Figuren und bildet seine Mauer, wenn seine
Kachel fest ist. In isometrischer Ansicht ist sie standardmäßig so viele
Zellen breit, wie das Bild Kacheln breit ist (ein Haus von 128 px: 2 × 2
Zellen); die Objekteigenschaft `emprise` legt sie von Hand fest (`3x1`). Es
sind die Kachelobjekte von Tiled, die sich unverändert in Tiled öffnen
lassen; ScenEd zeigt sie ebenfalls.

### Automatische Kacheln {#tuiles-automatiques}

Der Bereich **Gelände** (Tab neben „Objekt“) setzt Rand- und Eckkacheln von
selbst: Man malt einen Weg, einen Fluss, und die Übergänge zum Gras folgen.

1. Zeichnen Sie im Tileset einen Block von 4 × 4 Kacheln nach der
   **16-Kachel-Vorlage**: Die Kachel in Zeile *r*, Spalte *c* des Blocks hat
   das Gelände an den Ecken der Maske 4*r* + *c* (1 oben links, 2 oben
   rechts, 4 unten rechts, 8 unten links). Die erste Kachel ist ganz
   Hintergrund, die letzte ganz Gelände. In isometrischer Ansicht sind die
   Ecken die Spitzen der Raute: oben links ist die obere, oben rechts die
   rechte, unten rechts die untere und unten links die linke. Ein
   isometrisches Projekt hat bereits zwei Gelände in seinem Boden, „Weg“ und
   „Wasser“ (mit einem Sandufer): Gehen Sie direkt zu Schritt 4.
   Wenn Sie das Bild des Tilesets vergrößern, erkennt TileMapEd die neuen
   Kacheln beim erneuten Öffnen.
2. Wählen Sie die erste Kachel des Blocks in **Tilesets**, dann `+` in
   **Gelände**: Benennen Sie den Satz („Weg“), den Hintergrund („Gras“) und
   das Gelände („Erde“).
3. Damit der Pinsel bereits gesetzte Kacheln erkennt, wählen Sie ein
   Gelände, dann eine Kachel des Tilesets (das Gras der Karte) und
   **Gewählte Kachel: volle Kachel dieses Geländes**.
4. Klicken Sie auf ein Gelände: Das Werkzeug **Gelände** (`A`) malt es. Jede
   bemalte Zelle und ihre Nachbarn erhalten die passende Kachel; Kacheln
   außerhalb des Satzes (eine Brücke, eine andere Kachel) bleiben unberührt.
   Den Hintergrund zu malen löscht.

Ein Projekt **Von oben** hat bereits zwei Gelände der **Vorlage „Ränder“**,
„Mauern“ und „Wasser“: Eine Mauer- (oder Wasser-)Zelle hat ihre vier Ränder
aus dem Gelände, ihre Nachbarn einen Rand auf der Seite der Mauer (ein Ufer
auf der Seite des Wassers). „Mauern“ auf den Boden zu malen ergibt eine
Mauer oder einen Pfeiler von einer Zelle; ein Gang von einer Zelle bleibt ein
Gang. Volle Mauer und volles Wasser sind feste Kacheln. Der Block dieser
Vorlage hat die Kachel der Maske 4*r* + *c* (1 oben, 2 rechts, 4 unten,
8 links); die Funktion `orvyx.core.autotile.edge_template` erstellt den
Satz.

Die Sätze werden in der Karte im Tiled-Format gespeichert (*Wang-Sets*): In
Tiled erstellte (Ecken, Ränder, Ränder und Ecken) lassen sich auch in Orvyx
malen, und die in Tiled wieder geöffnete Karte behält ihre Kacheln und
Gelände.

## SpritEd {#sprited}

Zeichnet Pixel-Art: **Ebenen** (Sichtbarkeit, Deckkraft, Reihenfolge),
**Bilder** der Animation (Geschwindigkeit in Bildern pro Sekunde,
Zwiebelschicht), **Lieblingsfarben**, Symmetrien, Dithering, Kachelraster für
Spritesheets, animierte Vorschau. Importiert ein PNG-Spritesheet, zerlegt in
Animationsbilder: in einem regelmäßigen Raster (Größe eines Bildes) oder als
**einzelne Figuren**, wenn die Bilder nicht ausgerichtet sind (jede
Pixelgruppe auf dem Hintergrund, transparent oder strukturiert wie Gras, wird
ein Bild; sie werden zeilenweise, mit ausgerichteten Füßen, in einem neuen zu
speichernden Sprite angeordnet); exportiert als GIF oder PNG-Spritesheet.
Bild → **Ruinen erzeugen…** erzeugt die Ruine des gezeichneten Gebäudes (der
untere Teil seiner Mauern, verkohlt, auf verbranntem Boden, mit Trümmern),
in gleicher Größe, für die Einstellung „Bild der Überreste“ der Komponente
Gesundheit. Siehe das [Tutorial](../tutoriels/sprite-dans-une-scene.md).

### Animationen {#animations}

Der Bereich **Animationen** (Tab neben „Bilder“) erstellt die Animationen
eines Spritesheets und speichert sie in einer `.oanim`-Datei, die die
Komponente **Animation** einer Entität liest (Feld „Spritesheet“).

- **Spritesheet**: das PNG-Bild, in Felder zerlegt; stellen Sie die Größe
  eines **Felds**, den **Rand** um das Raster und den **Abstand** zwischen
  den Feldern ein. Das Raster wird auf das Spritesheet gezeichnet.
- **Animationen**: `+` fügt `idle`, dann `walk`, dann `attack` hinzu (die
  Namen, die das Spiel abspielt: stehend, gehend, angreifend); benennen Sie
  sie um, haken Sie **Schleife** an oder nicht (ein Angriff wird einmal
  abgespielt).
- **Richtungen**: Wählen Sie **Unten**, **Links**, **Rechts** oder **Oben**
  und klicken Sie dann die Felder des Spritesheets der Reihe nach an: Jedes
  wird ein Bild der Animation für diese Richtung. Die Bilder von **Alle**
  dienen den Richtungen, die keine eigenen haben. Fett gedruckte Richtungen
  haben ihre Bilder.
- **Bilder**: Jedes hat seine **Dauer** (in Millisekunden); **Für alle
  Bilder** gibt der ganzen Animation dieselbe Dauer. Die Pfeile ändern die
  Reihenfolge, `−` entfernt das gewählte Bild.
- **Vorschau**: Die gewählte Animation läuft in der gewählten Richtung.

Rückgängig / Wiederholen (Strg+Z, Strg+Y) gilt für den Bereich, wenn er den
Fokus hat. Die Schaltflächen im Titel erstellen, öffnen und speichern die
`.oanim`; das Spritesheet wird darin relativ zur Datei vermerkt: Halten Sie
beide zusammen.

## CodEd {#coded}

Code-Editor mit Projekt-Explorer, Dateistruktur, Vervollständigung, Fehlern
und Definitionen (pyright), Formatierung (ruff), Suchen und Ersetzen. Siehe
das [Tutorial](../tutoriels/coder-avec-coded.md).

Hervorhebung und Einrückung je nach Datei:

| Datei | Hervorhebung | Eingabetaste |
|---|---|---|
| Python (`.py`) | Schlüsselwörter, Zeichenketten, Funktionen, Klassen, Kommentare… | behält die Einrückung, eine Stufe mehr nach `:` oder einer öffnenden Klammer |
| JSON (`.json`) | Schlüssel, Zeichenketten, Zahlen, `true` / `false` / `null` | eine Stufe mehr nach `{` oder `[`; zwischen `{}` kommt die schließende Klammer in eine eigene Zeile; `}` oder `]` am Zeilenanfang entfernt eine Stufe |
| YAML (`.yml`, `.yaml`) | Schlüssel, Werte, Listen, Kommentare, Anker und Tags | eine Stufe mehr nach einem Schlüssel ohne Wert (`nav:`), `|` oder `>` |
| Markdown (`.md`) | Überschriften, fett, kursiv, Code, Links, Listen, Zitate | eine Liste wird fortgesetzt (`- `, `1. ` → `2. `); Eingabe auf einem leeren Eintrag beendet die Liste |

In JSON und YAML entspricht eine Stufe der der Datei (standardmäßig 2
Leerzeichen); sonst der Einstellung **Tabulatorgröße**. Eine nicht lesbare
JSON-Datei wird an der Fehlerstelle rot unterstrichen (ein vergessenes Komma:
am Ende des vorherigen Elements), mit der Meldung in der Statusleiste.

### Bilder {#images}

Ein Bild (`.png`, `.jpg`, `.gif`, `.bmp`, `.webp`…), das aus dem Explorer
geöffnet wird, erscheint schreibgeschützt in einem Tab, auf einem
Schachbrettmuster, das die Transparenz zeigt. Es füllt zunächst die Ansicht
(ein kleines Bild wird mit scharfen Pixeln vergrößert: × 2, × 3…). Das
**Mausrad** zoomt um den Zeiger, **Ziehen** verschiebt das Bild, ein
**Doppelklick** kehrt zu „Ansicht füllen“ zurück. Die Statusleiste nennt
Größe und Zoom. Wird es anderswo geändert (zum Beispiel in SpritEd),
aktualisiert es sich selbst. Zum Überarbeiten öffnen Sie es in SpritEd.

### Terminal {#terminal}

**Ansicht › Terminal** (``Strg+` `` oder die Schaltfläche rechts in der
Werkzeugleiste) öffnet unten in CodEd ein echtes Terminal: Ihre Shell, im
Projektordner, mit aktivierter virtueller Umgebung des Projekts, falls es
eine hat (`.venv`, `venv` oder `env`). Interaktive Programme funktionieren
dort wie überall: `python`, `git log` und sein Pager, `pytest` und seine
Farben, `vim`…

- Das **+** in der Kopfzeile öffnet ein weiteres Terminal in einem neuen
  Tab; `exit` oder das Kreuz des Tabs schließt es.
- **Strg+Umschalt+C** kopiert die Auswahl (mit der Maus; Doppelklick: ein
  Wort), **Strg+Umschalt+V** fügt ein. Andere Tasten gehen an das Programm:
  Strg+C unterbricht es, Strg+Z hält es an, Tab vervollständigt.
- Mausrad, Bildlaufleiste und **Umschalt+Bild auf / ab** blättern im Verlauf
  zurück (5 000 Zeilen); Tippen bringt einen wieder nach unten.
- Vergrößern oder Verkleinern des Bereichs ändert die Größe des Terminals:
  Das Programm zeichnet sich in der neuen Breite neu.

Die Schrift ist die des Codes (ihre Größe kann abweichen: Einstellung
**Textgröße des Terminals**), die Farben sind die des Designs. Die
Einstellung **Shell des Terminals** startet ein anderes Programm als Ihre
übliche Shell. Das Terminal braucht das Paket `pyte` (installiert mit dem
Extra `orvyx[terminal]`) und ein POSIX-System (Linux, macOS); sonst sagt der
Bereich, was fehlt. Die Terminals enden mit dem Editor.

## LangEd {#langed}

Die Texte und Dialoge des Spiels (`lang/*.json`), alle Sprachen
nebeneinander. Eine Spalte pro Sprache; die Standardsprache steht vorn.

- **Texte**: eine Zeile pro Schlüssel (Name einer Figur, Text eines
  Skripts). Doppelklick auf ein Feld füllt es, auf den Schlüssel benennt ihn
  um.
- **Dialoge**: links die Dialoge (`garde`, `ancien`…). Rechts oben der
  **Schrittbaum** des Dialogs; unten seine Texte in jeder Sprache, eine Zeile
  pro Text, zum Übersetzen. Für einen Dialog ohne Auswahl fügt
  **Dialogzeile hinzufügen** (++ctrl+enter++) eine Zeile nach der gewählten
  ein, in allen Sprachen.

### Dialoge mit Auswahl {#dialogues-a-choix}

Die Leiste des Baums fügt nach dem gewählten Schritt (oder im gewählten
Zweig oder der gewählten Antwort) hinzu:

| Schaltfläche | Fügt hinzu |
|---|---|
| Dialogzeile | eine Dialogzeile |
| Auswahl | eine Frage und zwei Antworten; ▸ **Auswahl hinzufügen** fügt eine weitere hinzu |
| Bedingung (wenn / sonst) | eine Verzweigung mit den Zweigen **Dann** und **Sonst** |
| Aktionen | Aktionen ohne Dialogzeile |

Nach oben, Nach unten und Entfernen wirken auf den gewählten Schritt. Rechts
seine Einstellungen:

- **Text** (in der Standardsprache) und **Angezeigter Name**;
- **Bedingung**, aus einer Liste gewählt: immer, Variable wahr oder falsch
  (des Spielstands oder dieser Figur), Vergleich (`pieces ≥ 10`), Szene,
  Bereich, Spielstand oder eine andere, in JSON geschriebene Bedingung;
- **Aktionen**, aus der Liste der Engine-Aktionen gewählt (`set`, `add`,
  `goto`, `move`…), mit einem Feld pro Einstellung;
- **Ende des Dialogs** und **Dann der Dialog** (mit einem anderen
  fortfahren).

Ein Schritt, der nie erreicht werden kann (nach einem Ende oder mit einer
Bedingung, die an dieser Stelle immer falsch ist, wie „nicht gesehen“ im
Zweig „gesehen“), ist mit einer Warnung markiert, mit dem Grund im Tooltip.

**Dialog abspielen** (▶) liest ihn wie das Spiel: Man klickt die Antworten
an, das Protokoll hält Dialogzeilen, Antworten und Aktionen fest. Die
Variablen des Spiels werden in der Tabelle eingestellt; `set`, `add` und
`toggle` ändern sie, die anderen Aktionen werden nur festgehalten. **Erneut
abspielen** beginnt von vorn und behält die Variablen: Nach einem Kauf zeigt
ein Händler, der „nicht mehr spricht“, nichts mehr an. Die Liste oben wählt
die Sprache.

Die Struktur ist in allen Sprachen dieselbe; ein neuer Text ist in den
anderen Sprachen leer und wird als fehlende Übersetzung gemeldet.

**Als Knotengraph anzeigen** (Schaltfläche der Leiste) zeigt denselben Dialog
als Knoten, im Grapheneditor von [LogicEd](#logiced): ein Knoten **Start**,
dann die Dialogzeilen, die **Auswahlen** (ein Ausgang pro Antwort, zu einem
Knoten pro Antwort, dessen Ausgang zum Folgenden führt), die **Bedingungen**
(Ausgänge „wahr“ und „falsch“) und die **Aktionen**; der Ausgang „dann“
jedes Schritts führt zum nächsten. Die Knoten ordnen sich selbst an. Ein
Klick wählt den Schritt, der im selben Formular eingestellt wird; einen
Ausgang zum Eingang eines Schritts zu ziehen **verschiebt** diesen Schritt an
diese Stelle (nach einer Dialogzeile, an den Anfang eines Zweigs oder der
Fortsetzung einer Antwort), in allen Sprachen. Die Sprachdatei ändert sich
nicht: Baum- und Graphansicht sind zwei Arten, denselben Dialog zu sehen,
und der Wechsel zwischen ihnen ändert nichts.
- **Fehlende Übersetzungen**: Ein leeres Feld, während eine andere Sprache
  den Text hat, ist hervorgehoben; ein unvollständiger Dialog hat ein
  Warnsymbol. Die Statusleiste zählt sie, und die Warnschaltfläche zeigt nur
  sie an. In der Standardsprache ist ein leeres Feld kein Fehlen: Das Spiel
  zeigt den Schlüssel („Ancien“).
- **Sprache hinzufügen** (++ctrl+n++): ihr Code (`es`, `pt-BR`…). Die Datei
  `lang/<code>.json` wird erstellt und das Manifest beim Speichern
  aktualisiert.

Jede Änderung lässt sich rückgängig machen (++ctrl+z++). **Speichern**
schreibt alle Dateien; **Dateien neu laden** übernimmt die auf der Festplatte
(von Hand oder von einem anderen Werkzeug geändert). Das laufende Spiel liest
sie selbst neu (siehe die [Engine](moteur.md)).

## ScreenEd {#screened}

Die Menüs des Spiels (`menus/*.json`, siehe [eigene
Menüs](moteur.md#menus-a-soi)), mit der Maus gebaut.

- **Menüs** (links): die des Projekts und die der Engine (Titel, Pause,
  Optionen, mit „Engine“ markiert); Doppelklick öffnet eines. Ein
  Engine-Menü zu speichern erstellt die Projektdatei, die es ersetzt. **Neues
  Menü** (++ctrl+n++) erstellt eines, zum Beispiel `credits`.
- **Elemente**: die Palette (Text, Bild, Schaltfläche, Schieberegler,
  Kontrollkästchen, Auswahl); Doppelklick fügt ein Element nach dem gewählten
  hinzu.
- **Platzierungsbereich**: das Menü in der Auflösung des Spiels (Fenster des
  Projekts), Texte in der Standardsprache. Ein Klick wählt ein Element (auf
  den Hintergrund: das Menü), Ziehen verschiebt es; ++ctrl+1++
  Originalgröße, ++ctrl+0++ einpassen.
- **Inspektor** (rechts): Text, Größe, Farben, Schrift; die **Aktion** einer
  Schaltfläche und die Anzeigebedingung, aus Listen gewählt (wie in den
  Dialogen von LangEd); Verankerung und Position. Ohne gewähltes Element:
  Hintergrund, Spalte und Stil des ganzen Menüs.
- **Navigationsreihenfolge**: die Reihenfolge, in der Hoch und Runter im
  Spiel die Elemente durchlaufen; die Pfeile ändern sie.
- Die Statusleiste zählt die **Probleme**, die das Spiel melden würde
  (unbekannte Aktion, Bild ohne Datei…); der Tooltip nennt sie im Einzelnen.

Alle Änderungen lassen sich rückgängig machen (++ctrl+z++). **Vorschau im
Spiel** (▶ oder ++shift+f5++, wenn ScreenEd angezeigt wird) speichert das
Menü und startet das Spiel direkt darauf.

## LogicEd {#logiced}

Die Logik des Spiels **in Knoten**, ohne Skript: Graphen `logic/*.graph`,
mit der Maus gebaut. Ein Graph wird in [Aktionen](moteur.md#actions-sans-script)
übersetzt: Er tut genau das, was dieselbe von Hand geschriebene Liste täte,
und beide können nebeneinander dienen. Die Aktion `graph` startet einen
Graphen aus einem Bereich, einem Menü, einem Dialog oder einem Skript (siehe
[Knotengraphen](moteur.md#graphes-de-nuds)).

- **Graphen** (links): die des Projekts; Doppelklick öffnet einen. **Neuer
  Graph** (++ctrl+n++) erstellt einen, mit einem Ereignis `start`.
- **Knoten**: die Palette, nach Kategorie (Ereignisse, Ablauf, Aktionen,
  Bedingungen), mit einer **Suche** (++ctrl+f++); ++enter++ fügt den ersten
  gefundenen Knoten hinzu, ein Doppelklick den gewählten. Ist ein einziger
  Knoten gewählt, wird der neue rechts davon platziert und mit seinem ersten
  freien Ausgang verbunden: So reiht man eine Folge von Aktionen per Tastatur
  aneinander. Ein Rechtsklick auf den Hintergrund fügt dort einen Knoten
  hinzu.
- **Der Graph**: Einen Knoten zu ziehen verschiebt ihn; von einem Anschluss
  zu einem anderen zu ziehen erstellt eine Verbindung. **Dreieckige**
  Anschlüsse sind die Ausführungsreihenfolge (ein Ausgang führt zu einem
  einzigen Knoten), **runde** sind Bedingungen (wahr oder falsch), die man mit
  dem „wenn“ eines Bedingungsknotens verbindet. Eine Verbindung zwischen zwei
  verschiedenen Anschlussarten wird abgelehnt. Rechteck auf dem Hintergrund
  oder ++ctrl++ + Klick: Mehrfachauswahl; Mausrad: Zoom; mittlere
  Maustaste oder ++space++ + Ziehen: Ansicht verschieben; ++ctrl+0++ zeigt
  den ganzen Graphen.
- **Kommentarrahmen** (++c++): um die gewählten Knoten; einen Rahmen zu
  verschieben nimmt die enthaltenen Knoten mit, seine Ecke ändert seine
  Größe.
- **Inspektor** (rechts): die Einstellungen des gewählten Knotens (Ereignis;
  Aktion und Einstellungen, mit den Listen des Projekts wie in LangEd;
  Bedingung; Dauer; Anzahl der Ausgänge). Ohne gewählten Knoten: die
  **Probleme** des Graphen (Doppelklick: zum Knoten springen) und seine
  **Übersetzung** in Aktionen, Ereignis für Ereignis.
- Ein **ungültiger** Knoten (unbekannte Aktion, fehlende Einstellung,
  Schleife…) hat einen roten Rand und ein ⚠; sein Tooltip sagt, warum. Ein
  Knoten, den nichts ausführt, hat einen gelben Rand. Die [Projektprüfung](#verifier-le-projet)
  liest auch die Graphen und öffnet den richtigen Knoten.

++ctrl+c++, ++ctrl+x++, ++ctrl+v++ (in der Mitte der Ansicht), ++ctrl+d++
(duplizieren), ++delete++; alle Änderungen lassen sich rückgängig machen
(++ctrl+z++). Die Zwischenablage enthält JSON: Man kann Knoten von einem
Graphen in einen anderen einfügen.

**Eingaben und Bereiche.** Ein Ereignis ist von einer dieser Arten
(Inspektor oder direkt in der Palette):

| Art | Name in der Datei | Löst aus |
|---|---|---|
| Benanntes Ereignis | `start`, `ouvrir`… | `start`: beim Laden der Szene; sonst über die Aktion `graph` |
| Aktion gedrückt / gehalten / losgelassen | `pressed:dash`, `held:dash`, `released:dash` | wenn der Spieler die Eingabeaktion drückt (Liste der Steuerung des Spiels) |
| Der Spieler betritt / verlässt einen Bereich | `enter`, `exit`, `enter:Pont` | ohne Namen: der Bereich, der den Graphen trägt; mit Namen: dieser Bereich der Szene |

Ein Graph wird an eine Entität angeschlossen mit der Komponente **Logic** im
Inspektor von ScenEd (ihre Eingabeereignisse, Ereignisse benannter Bereiche
und `start`) oder an einen Bereich in TileMapEd mit der Eigenschaft
**`graphe`** (ihre Ereignisse `enter` und `exit`), siehe
[Knotengraphen](moteur.md#graphes-de-nuds).

**Das Spiel live.** Während das mit ++f5++ gestartete Spiel läuft,
**leuchtet** jeder ausgeführte Knoten mit einem Schein auf, der in einer
Sekunde verblasst: Man sieht den genommenen Weg (den Zweig „wahr“ oder
„falsch“, das Warten…). Im exportierten Spiel wird nichts davon geschrieben.

## Einstellungen {#preferences}

**Einstellungen → Einstellungen**, nach Abschnitten; **Speichern** wendet
alles an, **Standardwerte** stellt die des angezeigten Abschnitts wieder her.
Ein Tooltip erklärt die Einstellungen, die es brauchen.

- **Allgemein**: Projektordner, Starter beim Start; **automatisches
  Speichern** (standardmäßig aus) alle *N* Minuten: geänderte Dokumente, die
  schon eine Datei haben, werden ohne Dialog gespeichert (eine Datei „Ohne
  Titel“ wartet darauf, gespeichert zu werden); **vor dem Löschen fragen**
  bei Entitäten und Ebenen (sonst lassen sich diese Löschungen mit Strg+Z
  rückgängig machen); **nach Updates suchen** (standardmäßig aus):
  höchstens einmal am Tag fragt Orvyx PyPI nach seiner neuesten Version und
  kündigt eine neuere Version ein einziges Mal an, mit dem Befehl zur
  Installation. Sonst wird nichts gesendet.
- **Oberfläche**: Sprache, Design, Textgröße, **Skalierung der Oberfläche**
  (automatisch oder von 100 % bis 200 % für einen Bildschirm mit hoher
  Pixeldichte; beim nächsten Start angewendet — die Umgebungsvariable
  `QT_SCALE_FACTOR` hat, falls gesetzt, Vorrang).
- **Spiel starten**: **vor dem Start** alles speichern (Standard), fragen
  oder nichts speichern — das Spiel liest die Dateien; zuerst **das Projekt
  prüfen** (bei einem Fehler werden die Probleme statt des Spiels angezeigt);
  **die Konsole beim Start zeigen**; **Größe des Spielfensters** (× 1 bis
  × 4): Das Fenster wird vergrößert, die Pixel bleiben scharf, das Spiel
  behält seine Größe.
- **ScenEd**: Raster (Anzeige, Schrittweite, Farbe), Magnet, Collider,
  Kameras, alle Namen — dieselben wie die Schaltflächen seiner
  Werkzeugleiste, von Sitzung zu Sitzung gespeichert —, Hintergrund um die
  Szene.
- **TileMapEd**: Kachelgröße einer neuen Karte, Raster und seine Farbe, am
  Raster ausgerichtete Objekte, Werkzeug beim Start, **Deckkraft der anderen
  Ebenen** (die bearbeitete Ebene hebt sich ab).
- **SpritEd**: Größe eines neuen Sprites, Zoom beim Öffnen (Ansicht füllen
  oder × 1 bis × 16), Pixelraster und seine Farbe, Transparenz-Schachbrett
  (Größe, Farben), Anzahl der Lieblingsfarben (10 bis 40).
- **CodEd**: Schrift und Größe, Tabulatoren, Zeilennummern, Hervorhebung,
  Zeilenumbruch, sichtbare Leerzeichen und Tabulatoren, **Linealspalte** (0:
  keine), **Python beim Speichern formatieren** (ruff), **Python-Analyse**
  (pyright: Vervollständigung, Fehler, Definitionen; auf einem kleinen
  Rechner abschaltbar), Shell und Textgröße des Terminals.

- **Tastenkürzel**: siehe [Tastenkürzel](raccourcis.md).

Der **Zoom per Mausrad** (Allgemein) regelt die Zoomgeschwindigkeit von
ScenEd und TileMapEd. Eine Farbe „Auto“ folgt dem Design.

## Designs und Sprache {#themes-et-langue}

Vierzehn Designs (Dracula, Nord, Monokai, One Dark, GitHub, Catppuccin…): Der
ganze Editor folgt ihnen, Zeichenansichten eingeschlossen. Die Oberfläche
gibt es auf Englisch, Französisch, Deutsch, Spanisch und Italienisch
(Einstellungen → Sprache); die Änderung gilt ohne Neustart. Beim ersten Start
übernimmt der Editor die Systemsprache, wenn sie eine davon ist, sonst
Englisch.
