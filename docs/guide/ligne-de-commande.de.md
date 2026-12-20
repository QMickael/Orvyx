# Befehlszeile

Der Befehl `orvyx` wird mit dem Paket installiert.

| Befehl | Wirkung |
|---|---|
| `orvyx open` | startet den Editor |
| `orvyx init NAME [--template VORLAGE]` | erstellt ein Projekt im aktuellen Ordner (Vorlagen: `empty`, `platformer`, `top-down`, `shmup`, `tower-defense`, `racing`, `strategy`, `rpg`) — dasselbe Format wie im Editor |
| `orvyx run PROJEKT [--scene SZENE] [--scale N]` | startet das Spiel eines Projekts; mit `--scene scenes/haus.scene` direkt in dieser Szene, ohne Titelmenü; mit `--scale 2` in einem doppelt so großen Fenster (1 bis 4, scharfe Pixel) |
| `orvyx check PROJEKT` | prüft die Verweise des Projekts (Szenen, Bilder, Töne, Dialoge, Menüs, Kartenobjekte, Aktionen, Skripte) und gibt die Probleme aus; Code 1 bei einem Fehler |
| `orvyx build PROJEKT` | erstellt eine eigenständige ausführbare Datei in `PROJEKT/dist/` (PyInstaller: `pip install "orvyx[build]"`) |
| `orvyx clean PROJEKT` | löscht die Ordner `build/` und `dist/` |
| `orvyx example [NAME [ORDNER]]` | ohne Namen werden die [Beispiele](../exemples.md) aufgelistet; mit Namen wird das Beispiel nach `ORDNER/NAME` kopiert (standardmäßig aktueller Ordner) |
| `orvyx doctor` | prüft die Installation |
| `orvyx version`, `orvyx --version` | zeigt die Version an |
| `orvyx export PROJEKT` | noch nicht verfügbar (`build` verwenden) |

`orvyx build` packt das Manifest und die Ordner `assets/`, `scenes/`,
`scripts/`, `maps/`, `lang/`, `menus/`, `items/` und `quests/` ein, dazu
die von den Skripten des Projekts importierten Module; Editor und Qt sind nie
enthalten. Unter Linux schreibt er außerdem eine `.desktop`-Datei. Bei einem
Fehler endet er mit Code 1 (`main.py` fehlt, PyInstaller fehlt, Build
fehlgeschlagen). Im Editor speichert **Spiel → Spiel erstellen** alles und
startet dann denselben Build im Hintergrund, mit Live-Ausgabe.

Um eine ausführbare Datei zu prüfen, ohne ein Fenster zu öffnen, starten Sie
sie mit der Variable `ORVYX_SELF_TEST=1`: Das Spiel zeichnet ein Bild, gibt
`[Orvyx] Test de démarrage réussi` aus und beendet sich mit Code 0 (bei einem
Fehler mit einem anderen Code). Den Export für den Browser gibt es noch nicht:
siehe [die Studie](../dev/export-web.md).

`orvyx check` führt dieselbe Prüfung aus wie **Spiel → Projekt prüfen** im
Editor. Jede Zeile nennt Datei, Stelle und Problem:

```text
✖ maps/village.tmj (objet « Sortie ouest » (calque Événements)) : erreur : la porte mène à une scène absente : scenes/foret.scene

1 erreur(s), 0 avertissement(s)
```

(Die Meldungen des Befehls sind vorerst auf Französisch.) Warnungen allein
(fehlende Übersetzung, nie erreichter KI-Zustand…) lassen den Befehl nicht
fehlschlagen: Man kann ihn vor `orvyx build` oder in einer kontinuierlichen
Integration verwenden.
