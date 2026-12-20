# Erstes Projekt

Dieses Tutorial erstellt ein Projekt, zeigt seinen Aufbau und startet das
Spiel.

## 1. Das Projekt erstellen {#1-creer-le-projet}

Starten Sie den Editor (`orvyx open`). Der **Projektstarter** öffnet sich: Er
listet die zuletzt verwendeten Projekte auf und erlaubt es, ein neues zu
erstellen.

1. Klicken Sie auf **Neu**.
2. Geben Sie einen **Projektname** ein (zum Beispiel `abenteuer`) und wählen
   Sie seinen **Speicherort**: Das Projekt wird in einem Ordner mit seinem
   Namen erstellt.
3. Wählen Sie eine **Vorlage**:
    - **Leer**: eine leere Szene;
    - **Jump'n'Run**: ein erstes spielbares Level mit Schwerkraft: eine Karte
      (`maps/main.tmj`: Boden, Ziegel, ein durchlässiges Brett, Stacheln,
      eine Kontrollpunkt-Fahne, eine Tür), ein animierter Held, der rennt
      und springt, seine Kamera, Münzen, ein Schleim zum Draufspringen, ein
      Himmel und Hügel mit Parallaxe;
    - **Von oben**: ein Spieler und eine Kamera, ohne Schwerkraft;
    - **Shoot 'em up**: ein Level, das von selbst scrollt (`maps/main.tmj`:
      Fels, Wege der Jäger), ein Raumschiff, das im Bildschirm bleibt und mit
      der Angriffstaste schießt, Drohnen, Jäger im Zickzack, Geschütztürme,
      eine Waffenverbesserung, ein Herz, ein Boss am Ende, Sterne mit
      Parallaxe und der Punktestand im HUD;
    - **Tower Defense**: eine Straße (`maps/main.tmj`), sechs Turmplätze,
      Goblins und Orks, die in drei Wellen kommen, zwei Türme zum Bauen und
      Verbessern (Entitätsvorlagen in `prefabs/`), eine Fahne, um die
      nächste Welle zu rufen, sowie Leben, Geld und Welle im HUD;
    - **Rennen**: eine Strecke (`maps/main.tmj`: Straße, Gras, Sand,
      Schlamm, Eis, Reifen), das Auto des Spielers und drei Rivalen, Tore,
      die der Reihe nach zu durchfahren sind, drei Runden, ein Countdown und
      im HUD Zeit, beste Runde und Platzierung;
    - **Strategie**: zwei Lager, jedes mit einem Dorfzentrum, Dorfbewohnern
      und einem Milizionär, Bäume, Beeren, Gold und Stein; Sie sammeln,
      bauen und bilden eine Armee gegen einen computergesteuerten Gegner aus,
      mit Nebel des Krieges und Minikarte;
    - **RPG**: wie „Von oben“, mit einer Nicht-Spieler-Figur.
4. Wählen Sie die **Ansicht** (Leer, Von oben, RPG und Strategie; ein
   Jump'n'Run wird immer von der Seite gesehen):
    - **Orthogonal**: quadratische Kacheln, von der Seite oder von oben
      gesehen;
    - **Isometrisch**: rautenförmige Kacheln, schräg gesehen. Das Projekt
      erhält eine Startkarte (`maps/main.tmj`, 16 × 16 Zellen von 64 × 32),
      ihre Boden- und Dekorkacheln, zwei malbereite Gelände („Weg“ und
      „Wasser“, siehe [Automatische
      Kacheln](../guide/editeur.md#tuiles-automatiques)) und je nach Vorlage
      den Spieler, seine Kamera und eine Figur, spielbereit. Siehe
      [Isometrische Karten](../guide/moteur.md#cartes-isometriques).
      Die isometrische Vorlage **Strategie** spielt dieselbe Partie auf
      einer Rautenkarte von 40 × 26 Zellen: Gebäude, Einheiten, Bäume und
      Minen sind isometrisch gezeichnet, alles zählt doppelt (Größen,
      Geschwindigkeiten, Reichweiten), und das Rendering ist geglättet.
5. Stellen Sie bei Bedarf die **Auflösung** des Spielfensters, die Bilder pro
   Sekunde, die Schwerkraft und die Sprachen des Spiels ein.
6. Klicken Sie auf **Erstellen und öffnen**.

!!! tip
    Der Starter lässt sich jederzeit über **Spiel → Projektstarter…**
    (++ctrl+alt+o++) wieder öffnen. Man kann ihn beim Start auch
    abschalten: Der Editor öffnet dann direkt das letzte Projekt.

## 2. Ein Rundgang durch das Projekt {#2-le-tour-du-projet}

Das Projekt ist ein gewöhnlicher Ordner:

```text
abenteuer/
├── abenteuer.orvyx     ← das Manifest des Projekts (JSON)
├── main.py             ← Einstiegspunkt des Spiels
├── scenes/
│   └── main.scene      ← die Hauptszene
├── assets/
│   ├── sprites/
│   ├── tilemaps/
│   └── sounds/
└── scripts/
```

Im Editor führt die linke Leiste zu den sieben Editoren. **ScenEd** öffnet
sich mit der Hauptszene; sein Bereich **Projekt** zeigt diese Ordner, ebenso
der Explorer von **CodEd**. Die Einzelheiten stehen unter
[Projektformat](../guide/format-projet.md).

## 3. Das Spiel starten {#3-lancer-le-jeu}

Klicken Sie auf die Schaltfläche ▶ in der linken Leiste oder auf **Spiel →
Spiel starten** (++f5++). Das Spiel öffnet sich in einem eigenen Fenster;
dieselbe Schaltfläche (jetzt ■) beendet es. Meldungen und Fehler des Spiels
erscheinen in der Konsole von ScenEd.

## 4. Speichern {#4-enregistrer}

- ++ctrl+s++ speichert das Dokument des angezeigten Editors (die Szene, die
  Karte…);
- die Diskettenschaltfläche in der linken Leiste oder **Spiel → Alles
  speichern** (++ctrl+alt+s++) speichert alle Editoren und das Projekt.

Beim Schließen bietet der Editor an, Ungespeichertes zu speichern, und merkt
sich die Anordnung seiner Bereiche und die geöffneten Dateien für das nächste
Mal.

Weiter: [ein Sprite in einer Szene](sprite-dans-une-scene.md).
