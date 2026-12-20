# Eine Kachelkarte

**TileMapEd** zeichnet Karten aus Kacheln im JSON-Format von
[Tiled](https://www.mapeditor.org/) (`.tmj`): Eine in Orvyx erstellte Karte
öffnet sich in Tiled und umgekehrt.

## 1. Die Karte erstellen {#1-creer-la-carte}

1. Öffnen Sie **TileMapEd**.
2. **Datei → Neue Karte…** (++ctrl+n++): Breite und Höhe in Kacheln, Größe
   einer Kachel in Pixeln (vorgeschlagen anhand der Einstellung
   „Kachelgröße“).

## 2. Ein Tileset hinzufügen {#2-ajouter-un-jeu-de-tuiles}

Ein Tileset ist ein in Felder zerlegtes Bild. Im Bereich **Tilesets**
importiert die Schaltfläche **+** ein PNG-Bild; seine Kacheln erscheinen im
Bereich.

Klicken Sie auf eine Kachel, um sie auszuwählen. Wenn Sie über mehrere
Kacheln ziehen, wählen Sie ein **Muster**, das Sie mit dem **Stempel** (++t++)
auf einmal setzen.

## 3. Zeichnen {#3-dessiner}

| Werkzeug | Kürzel | Wirkung |
|---|---|---|
| Stift | ++b++ | setzt die gewählte Kachel |
| Radierer | ++e++ | löscht |
| Füllen | ++f++ | füllt den zusammenhängenden Bereich |
| Auswahl | ++s++ | rechteckige Auswahl |
| Pipette | ++i++ | wählt die Kachel unter dem Cursor |
| Stempel | ++t++ | setzt das gewählte Muster |

Um sich in der Karte zu bewegen: mittlere Maustaste oder ++space++ +
Linksklick. Das Mausrad zoomt um den Cursor; ++g++ blendet das Raster ein
oder aus.

## 4. Die Ebenen {#4-les-calques}

Der Bereich **Ebenen** stapelt sie: Kachelebenen, Objektebenen (Bereiche,
Punkte) und Bildebenen. Jede Ebene hat ihre Sichtbarkeit, ihre Sperre und
ihre Deckkraft; ein Doppelklick benennt sie um, ein Rechtsklick dupliziert
oder löscht sie. Die Werkzeuge zeichnen auf der aktiven Ebene.

## 4 bis. Mauern, Türen und Bereiche: die Objekte {#4-bis-murs-portes-et-zones-les-objets}

Objektebenen werden im Spiel nicht gezeichnet: Sie sagen der Engine, wo die
Mauern sind (Ebene namens „Collisions“) und wo die Bereiche liegen (die
anderen Ebenen). Fügen Sie eine Objektebene hinzu (**+** im Bereich Ebenen),
dann:

| Werkzeug | Kürzel | Geste |
|---|---|---|
| Rechteck-, Ellipsenobjekt | ++r++, ++c++ | ziehen; ein Klick = eine Kachel |
| Punktobjekt | ++p++ | Klick (in der Mitte der Kachel) |
| Polygonobjekt | ++o++ | ein Klick pro Eckpunkt; Doppelklick oder ++enter++ zum Abschließen |
| Objektauswahl | ++v++ | Klick zum Auswählen, Ziehen zum Verschieben |

Mit der Auswahl: Die Eckquadrate ändern die Größe, der Kreis darüber dreht
das Objekt um seine Mitte (++shift++: in 15°-Schritten), ++delete++ löscht es,
die Pfeiltasten verschieben es um ein Pixel (++shift++: um eine Kachel).
Objekte rasten am Raster ein (Magnet-Schaltfläche; ++ctrl++ gedrückt: ohne).

Der Bereich **Objekt** zeigt Name, Position, Größe, Drehung und
**Eigenschaften** des gewählten Objekts. Das **+** in seiner Kopfzeile bietet
die an, die die Engine liest:

- `cible` und `arrivee`: eine **Tür** (Zielszene, Name des Objekts, an dem
  der Spieler erscheint);
- `dialogue`: ein Schild, das man mit der Aktionstaste liest;
- `particules` (und `debit`): ein Effekt, zum Beispiel `fumée` (Rauch) auf
  einem Schornstein;
- `meteo` (und `intensite`, `fondu`): ein Bereich, der das Wetter ändert,
  wenn der Spieler ihn betritt, zum Beispiel `pluie` (Regen) am Waldrand;
- `action` und `action_sortie`: Aktionen beim Betreten und Verlassen;
  `graphe`: dasselbe mit einem Knotengraphen aus LogicEd (Ereignisse `enter`
  und `exit`).

„Andere Eigenschaft…“ fügt eine freie hinzu, die Ihre Skripte lesen können.

!!! note
    Namen und Werte der Eigenschaften sind Schlüsselwörter der Engine: Sie
    werden unabhängig von der Sprache des Editors so geschrieben.

## 5. Speichern und exportieren {#5-enregistrer-et-exporter}

- **Datei → Speichern** (++ctrl+s++) / **Speichern unter…**
  (++ctrl+shift+s++): eine `.tmj`-Datei, zum Beispiel in `assets/tilemaps/`;
- **Datei → Exportieren**: ein PNG-Bild der Karte oder JSON.

**Karte → Größe ändern…** ändert die Größe der Karte (Kacheln außerhalb der
neuen Größe gehen verloren).

## 6. Die Karte in eine Szene setzen {#6-placer-la-carte-dans-une-scene}

Fügen Sie in ScenEd eine Entität hinzu, dann im Inspektor die Komponente
**Tilemap-Renderer**; wählen Sie die `.tmj`-Datei (oder ziehen Sie sie aus dem
Bereich Projekt auf das Feld). Die Karte erscheint in der Ansicht, **mit der
oberen linken Ecke auf der Position der Entität**, im Maßstab des Transforms,
hinter den anderen Entitäten. Sie aktualisiert sich, wenn Sie sie in
TileMapEd speichern.

Nur Kachel- und Bildebenen werden gezeichnet: Objektebenen (Kollisionen,
Ereignisse) sind im Spiel nicht sichtbar.

!!! tip
    Sperren Sie die Entität der Karte (Schloss in der Hierarchie): Ein Klick
    in die Ansicht wählt dann die darauf gesetzten Entitäten aus, nicht die
    Karte.
