# Ein Sprite in einer Szene

Wir zeichnen eine Münze in **SpritEd** und setzen sie dann mit **ScenEd** in
die Szene.

## 1. Das Sprite zeichnen {#1-dessiner-le-sprite}

1. Öffnen Sie **SpritEd** (linke Leiste).
2. **Datei → Neues Sprite…** (++ctrl+n++): Wählen Sie eine Größe (die
   Schaltflächen 8×8 bis 128×128 füllen sie mit einem Klick aus), die Anzahl
   der Animationsbilder und einen transparenten Hintergrund.
3. Zeichnen Sie mit dem **Stift** (++p++): Linksklick für die Hauptfarbe,
   Rechtsklick für die Zweitfarbe; ++x++ tauscht beide. **Füllen** (++f++),
   **Linie** (++l++), **Rechteck** (++r++) und **Kreis** (++c++) sind in der
   Werkzeugleiste.
4. Das Mausrad zoomt; **In Ansicht einpassen** (++ctrl+0++) richtet das
   Sprite neu aus.

Häufig verwendete Farben lassen sich im Bereich **Lieblingsfarben** ablegen
(Klick auf ein leeres Feld, um es zu füllen).

## 2. Im Projekt speichern {#2-lenregistrer-dans-le-projet}

**Datei → Speichern** (++ctrl+s++) und wählen Sie `assets/sprites/muenze.png`
im Projektordner. Danach überschreibt ++ctrl+s++ diese Datei ohne Nachfrage;
**Datei → Speichern unter…** (++ctrl+shift+s++) erstellt eine andere.

!!! warning "Was gespeichert wird"
    Beim Speichern entsteht ein **PNG mit allen Ebenen zusammengeführt**: Die
    Ebenen bleiben nicht erhalten. Ein Sprite mit einem Bild ergibt ein PNG
    dieses Bildes; ein animiertes Sprite ein **Spritesheet** (alle Bilder
    nebeneinander, im selben Raster wie das importierte Spritesheet, falls es
    aus einem stammt).

### Ein vorhandenes Spritesheet überarbeiten {#retoucher-une-planche-existante}

**Datei → Öffnen** öffnet ein Bild als Sprite mit einem Bild. Für ein
Spritesheet (zum Beispiel 3 Bilder × 4 Richtungen zu 16 px) fragt **Datei →
Spritesheet importieren…** nach der Größe eines Bildes — anhand der Größe des
Spritesheets erraten — und zerlegt es in Animationsbilder, von links nach
rechts und dann von oben nach unten. ++ctrl+s++ schreibt das Spritesheet
danach mit derselben Anordnung zurück, und SpritEd zerlegt es beim nächsten
Öffnen des Editors erneut.

## 3. In die Szene setzen {#3-le-placer-dans-la-scene}

Öffnen Sie **ScenEd**. Klappen Sie im Bereich **Projekt** (unter der
Hierarchie) `assets/sprites` auf:

- **ziehen** Sie `muenze.png` in die Ansicht: An der Ablagestelle entsteht
  eine Entität „muenze“ mit einer Komponente **Sprite**, die das Bild zeigt;
- oder **doppelklicken** Sie darauf: Die Entität entsteht in der Mitte der
  Szene.

Um das Bild einer vorhandenen Entität zu ändern, ziehen Sie eine Datei auf
das Feld **Ressource** ihrer Sprite-Komponente im **Inspektor** oder
verwenden Sie dessen Schaltfläche „…“. Der Pfad wird relativ zum Projekt
gespeichert (`assets/sprites/muenze.png`), das so verschiebbar bleibt.

## 4. Anpassen {#4-ajuster}

Im Inspektor:

- **Transform**: Position, Drehung, Skalierung (eine 16-px-Münze in Skalierung
  3 misst 48 px in der Szene);
- **Sprite**: Deckkraft und Tönung;
- **Komponente hinzufügen**: Collider, Starrkörper, Skript…

In der Ansicht verschiebt das Werkzeug **Auswählen** (++q++) die Entität; ihre
Griffe ändern ihre Größe (wenn sie einen Collider hat) oder drehen sie.
Aktivieren Sie den **Magneten**, um Positionen am Raster auszurichten.
++ctrl+z++ macht rückgängig.

Speichern Sie die Szene mit ++ctrl+s++.
