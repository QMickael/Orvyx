# Beispiele

Orvyx wird mit acht kleinen, vollständigen Spielen geliefert, die ohne
Spielskript gemacht sind: Alles läuft über die Komponenten, Karten, Dialoge,
Quests und Menüs des Projekts. Sie sind zum Spielen da und vor allem, um zu
sehen, wie ein Spiel jedes Genres aufgebaut ist.

## Sie öffnen {#les-ouvrir}

- **Im Editor**: Projektstarter → **Beispiele**; ein Spiel wählen, dann
  **Kopieren und öffnen…** und einen Ordner. Das Beispiel wird dorthin kopiert
  (`village`, dann `village 2`…, falls es schon da ist) und geöffnet; **F5**
  startet es.
- **In der Befehlszeile**: `orvyx example` listet die Beispiele auf;
  `orvyx example village ~/spiele` kopiert „Le Village“ nach
  `~/spiele/village`, dann startet `orvyx run ~/spiele/village` es.

Die mit dem Paket installierten Beispiele (`orvyx/examples/`) werden nie
verändert: Man arbeitet immer an einer Kopie. Kein Netzwerk nötig.

## Die Spiele {#les-jeux}

| Ordner | Spiel | Genre | Was es zeigt |
|---|---|---|---|
| `platformer` | Hop Hop | Jump'n'Run | drei Level, bewegliche Plattformen, Stacheln, Schleime zum Draufspringen, Münzen, Kontrollpunkt-Fahnen — [Details](guide/moteur.md#la-demo-hop-hop) |
| `brawler` | Baston ! | Beat 'em up | seitliches Scrollen, Kombos, Deckung, Gegnerwellen in Arenen, ein Boss mit Zuständen — [Details](guide/moteur.md#la-demo-baston) |
| `shmup` | Escadrille | Shoot 'em up | automatisches Scrollen, Fächer- und gezielte Schüsse, Gegner, die auf den Bildschirm warten, eine Waffenverbesserung, ein Boss mit Spiralen — [Details](guide/moteur.md#la-demo-escadrille) |
| `tower_defense` | Les Remparts | Tower Defense | zwei Karten, Türme zum Bauen, Verbessern und Verkaufen, Wellen von Goblins und Orks, eine Fahne, um die nächste Welle zu rufen — [Details](guide/moteur.md#la-demo-les-remparts) |
| `racing` | Grand Prix | Rennspiel von oben | zwei Strecken, Gegner, Runden, Rundenzeiten und beste Runde, Gras, Schlamm und Eis, ein Countdown — [Details](guide/moteur.md#la-demo-grand-prix) |
| `strategy` | Deux Rives | Echtzeitstrategie | zwei Karten, Sammeln, Bauen, Ausbilden, computergesteuerte Gegner, Nebel des Krieges, Minikarte — [Details](guide/moteur.md#la-demo-deux-rives) |
| `dungeon` | Le Donjon | von oben | Schlüssel und Türen, Hebel und Druckplatten, Truhen, ein Schiebeblock, ein Boss — [Details](guide/moteur.md#la-demo-le-donjon) |
| `village` | Le Village | isometrisch | eine Quest, ein Hügel mit Treppe, sortierte und ausgeblendete Kachelobjekte, ein Innenraum auf einer versetzten Karte, Maussteuerung — [Details](guide/moteur.md#la-demo-le-village) |

Jedes Beispiel wird von den Tests des Repositorys geprüft
(`tests/test_exemples.py`): `orvyx check` ohne Probleme, einige Sekunden
Spiel ohne Fenster und ein Bildschirmfoto, das mit einem Referenzbild
verglichen wird; zusätzlich spielt ein automatischer Spieler jedes Spiel
vollständig durch (`tests/test_demo_*.py`). Die Beispiele werden von den
Werkzeugen `tools/examples/*.py` des Repositorys geschrieben.
