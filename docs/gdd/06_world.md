# 06 · Welt: Kettle Ridge

Werte: `data/world.json`.

## Grundentscheid: handgebaute Karte + Seed-Variation

Der Turm steht immer am gleichen Ort. Das Spiel lebt von „meinem Turm mit meinem Ausblick“. Eine prozedurale Landschaft würde Lesbarkeit (Peilungen, Landmarken) und Art-Qualität kosten. Deshalb gilt:
- **Fest (handgebaut):** Terrain 6×6 km (Heightmap), Flüsse, See, Steinbruch, POIs, Wege, Landmarken für Peilungen (Kahler Gipfel N, Sendemast O, Staudamm SO usw.).
- **Seed-variiert (deterministisch):** Positionen der Ressourcen-Nodes (aus Kandidatenpunkten), Brandherd-Kandidaten, Kassetten-Fundorte (aus `tapes.list[].where`), Wetterfolge, Tier-Spawns, Fehl-Rauch-Orte, Ereignisse.

## Struktur

```
                         N  (Alter Hain, versteckter See)
              NW (Kiefern)      NO (Kiefern, Abes Werkschuppen)
      W (Felsen, Steinbruch, Laster) ── TURM ── O (See, Bach)
              SW (Zeltplatz)    SO (Holzfällerlager, Staudamm)
                         S  (Wiese, Landeplatz)
Ringe: Nah 0–600 m (begehbar) · Mittel 600–1500 m (begehbar) · Fern 1500–3200 m (nur Sicht)
Spielbare Grenze: r = 1500 m (weiche Grenze: Dickicht, Felsen, Funkspruch „Zu weit, Wächter!“)
```

| Sektor | Biom | Brandgewicht | Besonderheit |
|---|---|---|---|
| N | Alter Wald | 1.0 | Alter Hain (1050 m), versteckter See (1400 m, erst nach Kassette 12) |
| NO | Kiefern | 1.2 | Abes Werkschuppen (260 m): Axt, Kassette 2 |
| O | See | 0.7 | Bach mit Angelstellen (380 m), Nebel am Morgen (Fehl-Rauch) |
| SO | Holzfäller | 1.3 | Lager (900 m): Bretter, Kisten; Holzlaster-Staub (Fehl-Rauch) |
| S | Wiese | 1.1 | Landeplatz (70 m), Grosse Wiese (420 m) |
| SW | Zeltplatz | 1.4 | Zeltplatz (1250 m): Lagerfeuer-Brände abends, Auftrag „Zeltplatz kontrollieren“ |
| W | Felsen | 0.8 | Lasterwrack (700 m, Schrott), Steinbruch (1100 m, Steine) |
| NW | Kiefern | 1.0 | – |

## Seeds

- `world_seed` (uint64) wird beim Erstellen einer Saison im Lobby-Raum gewürfelt oder eingegeben. Er steht im Savegame.
- Abgeleitete Streams (Xoshiro256**, eigener Stream pro System): `seed ^ hash("nodes")`, `^ hash("fires")`, `^ hash("weather")`, `^ hash("tapes")`, `^ hash("fauna")`. Dadurch verschiebt ein neuer Inhalt in einem System nicht die anderen Systeme.
- **Determinismus:** Nodes, Kassetten, Wetter werden beim Saisonstart komplett vorab gewürfelt und gespeichert. Brände werden live auf dem Host gewürfelt (Stream „fires“), auch deterministisch reproduzierbar mit `fire_log` im Save (für Bug-Reports).

## Validierung (Map-Lint, Editor-Tool `tools/data/lint_map.py`, M1)

- Jeder Kassetten-Kandidat ist zu Fuss erreichbar (NavMesh-Pfad existiert).
- Jeder Brandherd-Kandidat ist vom Turm aus (L3, 9 m) mit Sichtlinie zum Rauchpunkt in 45 m Höhe sichtbar (Raycast gegen Terrain). Mindestens 85 % pro Sektor.
- Pro Sektor×Ring mindestens 12 Brandherd-Kandidaten.
- Nodes: Dichte gemäss `density_near/mid` ± 20 %, Mindestabstand 6 m.

## Lobby-Raum

Die **Ranger-Station** ist eine kleine Blockhütte am Fuss des Berges (eigene Szene, kein Teil der Karte). Sie enthält:
- **Spind** für die Figuren-Anpassung: Körperform (4), Hautton, Jacke (Farben aus der Palette), Hut (aus Fundstücken freigeschaltet), Rucksackfarbe.
- **Pinnwand** mit Saison-Parametern: Seed (Würfel-Knopf), Schwierigkeit, Vorschau der Karte als gezeichnete Wanderkarte mit Turm-Symbol.
- **Funkgerät** für die Lobby-Einstellungen: Sichtbarkeit (Privat/Freunde/Öffentlich), Einladen über das Steam-Overlay.
- **Tür** = „Bereit“. Sind alle bereit, öffnet sich die Tür. Die Kamera fliegt hinaus und einen Waldweg hinauf und landet am Fuss des Turms, ohne Ladebildschirm-Bruch (Karte lädt im Hintergrund während der Fahrt, Fahrt wartet bei Bedarf in einer Schleife am Waldrand).

### Schwierigkeit (Lobby, beeinflusst `tuning` per Multiplikator)

| Stufe | Brandrate | Brandwachstum | Strafen | Patrouille |
|---|---|---|---|---|
| Gemütlich | ×0.7 | ×0.8 | ×0.5 | +1 h |
| **Normal** (Standard) | ×1.0 | ×1.0 | ×1.0 | – |
| Brandsaison | ×1.3 | ×1.2 | ×1.25 | −1 h |

## Feste Umgebungs-Sets

| Set | Zweck |
|---|---|
| Turm-Ruine (modular aus Kernteilen + Schutt) | Startzustand |
| Abes Werkschuppen | Tutorial-Fundort (Axt, Kassette 2, Werkbank-Blaupause) |
| Holzfällerlager | Bretter, Kisten, Kassette 3/7 |
| Lasterwrack | Schrott |
| Zeltplatz | Brandquelle, Auftrag |
| Alter Hain | Riesenbäume, leuchtende Pilze, Pfannkuchen-Stein (Ablageort) |
| Versteckter See | Abes Hütte (Ende 2) |
| Landeplatz | 6 Hindernisse (Baumstümpfe, Felsen) zum Räumen |
