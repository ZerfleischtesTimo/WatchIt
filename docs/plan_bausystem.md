# Plan und Stand: freies Bausystem mit Baumenü

Stand 21.12.2026. Ergänzt GDD Kap. 05 (`docs/gdd/05_building.md`).

## Vorgaben des Users (21.12.2026)

- «Ich möchte nicht ein Survival-Game haben, ich möchte ein Tower-Dings. Das Baumenü ist im Inventar. Man sieht da alles, was man bauen könnte. Wenn man etwas auswählt, kommt die Bauplanphase, dann kann man das hinsetzen, wenn man die Ressourcen hat – nicht über eine Station.»
- «Gesperrte Sachen sollen mit einem Schloss davor sein, damit man sieht, was noch kommt.»
- «Craften ist komisch: es hat einen Ladebalken und erst am Schluss kommt, dass man die Ressourcen nicht hat.»
- «Wände, Böden, Türen, Fenster selber wegmachen oder neu ergänzen. Wenn ich die Treppe woanders will, kann ich die woanders bauen.»
- Kochen: Kessel oder Ofen ist recht, muss aber abbaubar und ins Haus hochtragbar sein.

## Entscheide

| | Entscheid | Stand |
|---|---|---|
| A | Herstellen ohne Station: alle Rezepte aus `materials.json → crafting` im Baumenü unter «Herstellen», Klick = sofort, kein Balken. Sägebock und Werkbank entfallen (`craft.stations_enabled: false`). Kochstelle am Lagerfeuer bleibt. | umgesetzt |
| B | Dienst `BuildService` (host-autoritativ, im Spielstand): Katalog mit Sperren, Bauplanphase, Setzen, Abbauen, Aufheben. | umgesetzt für Möbel, Böden, Wände, Geländer, Türen/Fenster, gerade Treppe |
| C | Reiter «Bauen» im Inventar (`UI/BuildTab.cs`). | umgesetzt |
| D | Aufträge: `sawhorse` gestrichen, `workbench` → `build_chair` (neue Zielart `built`). | umgesetzt |
| – | Bestehende Turmruine abbauen und umbauen. | **nicht umgesetzt**, Plan unten |

## Aufbau im Code

| Datei | Inhalt |
|---|---|
| `godot/src/Build/BuildCatalog.cs` | Reine Regeln: Einträge (Rezept, Möbel, Bauteil), Kategorien, Sperren (`LockOf`), fehlendes Material, Rückgabe. |
| `godot/src/Build/BuildGrid.cs` | Raster (`BuildGrid`), Regeln fürs Setzen und Abbauen (`BuildRules`, Gelände und Turm als Taststrahl), Gestalt der Teile als Quader (`BuildShapes`). |
| `godot/src/Build/BuiltPiece.cs` | Gesetztes Teil (StaticBody auf Layer 1 + Interact-Layer), Vorschau-Material. |
| `godot/src/Build/BuildService.cs` | Stand, RPCs, Nachzügler, Spielstand. Hängt per Code als `Craft/Build` in der Szene (Game.tscn unverändert). |
| `godot/src/Build/BuildService.Make.cs` | Herstellen ohne Station. |
| `godot/src/Build/BuildService.Placement.cs` | Bauplanphase, Eingabe, Abbauen, Test-Bot. |
| `godot/src/UI/BuildTab.cs` | Reiter im Inventar, Schloss als Zeichnung. |
| `godot/src/Debug/SelfTest.Build.cs` | Selbsttest (Tuning, Katalog, Raster, Regeln, Gestalt, Spielstand). |

Daten: `tuning.json → build.place` und `build.menu`, `craft.stations_enabled`; `furniture.json` neu mit `model` und `height_m` (optional), `buildparts.json` mit `height_m` (optional); Spielstand `built: [{id, pos[3], yaw_deg}]`.

## Regeln

**Katalog.** Rezepte (Werkzeuge zuerst), Möbel mit Kosten (ohne Gefundenes, Reparierbares, `build.place.hidden`), Bauteile ohne Turmkern. Zustand je Kachel: frei, Material fehlt, gesperrt. Sperren aus `unlock`: `rank`, `tower_stage`, `catalog`, `tape`. «Kommt später» (sichtbar, nie setzbar) für: Wandmöbel, Möbel mit Strom, Bauteile mit Slot ausserhalb `build.place.slots` (Dach, Falltür, Deko, Balkon), Treppen ausserhalb `build.place.stair_parts`.

**Raster.** Zelle 1 m, Zellmitten auf ganzen Metern ab Turmmitte (passt auf die Turmplattformen), Höhenstufe 0.5 m. Boden = Zellmitte, Oberkante auf der Stufe. Wand, Geländer, Einsatz = Kantenmitte. Treppe = Antritt auf einer Kante, läuft in Blickrichtung, steigt eine Ebene (3 m), Kollision als Rampe.

**Setzen.**
- Boden: Zelle frei, und Auflage durch Boden daneben (gleiche Höhe), Wand unter einer Kante, festen Grund kurz darunter oder fremde Geometrie daneben (Turmplattform). Auf Gelände sitzt er auf der ersten Stufe klar über dem Grund.
- Wand, Geländer: Kante frei, Boden an der Kante oder fester Grund.
- Tür, Fenster: nur in eine Wand mit passender Öffnung (`fits` = `opening`), ein Einsatz je Wand.
- Treppe: Antritt an einem Boden oder auf festem Grund.
- Möbel: frei per Blickstrahl, braucht eine Fläche von oben und Platz (Shape-Abfrage), Drehung 15°.
- Material wird beim Setzen sofort abgezogen (Rucksack, dann Lager). Fehlt etwas, ist die Vorschau rot und die Meldung nennt es vorher.

**Abbauen.** `X` 0.6 s halten. 100 % zurück. Passt das Material weder in den Rucksack noch ins Lager in Reichweite, wird nichts abgebaut. Wand mit Einsatz: zuerst den Einsatz.

**Aufheben.** Nur Möbel, `E` halten. Vorschau ohne Kosten, Abbruch = alter Ort.

## Netz, Spielstand, Tests

- Client → `PlaceRequest` / `MoveRequest` / `DismantleRequest` / `MakeRequest` → Host prüft (Sperre, Reichweite, Regeln, Material) → `ApplyPlace` / `ApplyMove` / `ApplyRemove` an alle. Nachzügler bekommen `ApplyAll`.
- Spielstand: `SaveData.Built`. Alte Stände ohne das Feld laden leer. Unbekannte Ids fallen beim Laden weg.
- Log: `[Bau] Peer N stellt her <rezept>: <zutaten> -> <ergebnis>` · `[Bau] Peer N setzt <id> bei x,y,z (<kosten>)` · `[Bau] Peer N versetzt <id> nach x,y,z` · `[Bau] Peer N baut ab <id> bei x,y,z (<material> zurueck)` · `[Bau] Stand gesetzt: N Teile`.
- NETSTATE endet neu mit `built=<anzahl>`.
- Startargumente: `--bot-make=a,b` (je einmal herstellen), `--bot-build=a,b,c` (der Reihe nach vor sich setzen), `--bot-dismantle` (zuletzt gesetztes Teil abbauen), weiter `--give=plank:8,...`. `--bot-saw` und `--bot-craft=<rezept>` stellen jetzt ohne Station her. `--sawhorse` und `--workbench` haben keine Wirkung mehr.

## Umbauplan: bestehende Turmruine frei umbaubar

Heute ist der Turm ein Modell (`Tower_Ruin.glb`/`Tower_Restored.glb`) mit Kollision aus `TowerCollision` und festen Reparaturstellen (`TowerRepair`, Turmstufen, Aufträge `repair_stair`, `tower_stage_1`). Einzelne Wände oder die Treppe lassen sich daraus nicht lösen. Vorschlag in Schritten:

1. **Modelle für die Bauteile. ERLEDIGT (22.12.2026, nur Modelle, noch kein Code).** Je setzbares Bauteil liegt `godot/assets/models/SM_Build_<id>.glb` (29 Stück, `<id>` = Id aus `buildparts.json`), dazu die Zustände `SM_Build_stair_straight_Broken`, `SM_Build_wall_window_large_Broken`, `SM_Build_window_cross_Broken`, `SM_Build_window_cross_Boarded`, `SM_Build_railing_wood_Broken` und acht Möbel `SM_Furn_<id>.glb` (`chair_wood`, `table_small`, `stove_wood`, `plant_pot`, `rug_round`, `hat_rack`, `map_table`, `firefinder_stand`).
   - Quellen: `tools/blender/assets_build.py`, `assets_furn.py`; Export `bash tools/blender/run_blender.sh tools/blender/export_build.py` (`--only=parts,furn,tower`). Der Export prüft jedes Modell gegen `tools/blender/build_shapes.py` (Abbild von `BuildShapes` aus `tuning.json`) und bricht bei einer Abweichung über 3 mm ab; der Validator prüft dasselbe als T3.
   - Pivot, Ausrichtung, Aussenmasse = Quader aus `BuildShapes`. `BuildVisual` braucht **kein** Feld `model`: der Name ergibt sich aus der Id (`SM_Build_<id>`, Zustand als Endung). Noch offen im Code: Modell statt Quader laden, Farben auf `PAINT_A` / `PAINT_B` setzen.
   - Begründete Abweichungen vom Quader (alle in `build_shapes.expect` hinterlegt):
     - **Grosses Fenster:** die Modelle nutzen die Öffnung des Turms **0.9 × 1.2 m, Brüstung 0.95 m**; `tuning.json → build.place.window_large_m` steht auf `[0.8, 1.2, 0.8]`. **Empfehlung: Tuning auf `[0.9, 1.2, 0.95]` stellen**, sonst sitzt der Platzhalter-Quader 5 cm schmaler und 15 cm tiefer als das Modell.
     - Wände: Bretter 5 cm stark, mittig im 10-cm-Quader (wie am Turm; 10 cm würden die Kabinenpfosten durchdringen). Fensterwände: Fensterbank ragt 7 cm nach aussen.
     - Geländer: Pfosten mittig auf dem Zellen-Eckpunkt am −X-Ende (ragt 4.5 cm über die Zelle, das +X-Ende schliesst am Pfosten des Nachbarn an). Höhe 1.0 m (Turm-Modul 1.05 m).
     - Treppe: Lauf 0.9 m breit, Handlauf steht über den Quader (bis 4.12 m). Das Turm-Modul war 1.08 m breit.
     - Bretter-Einsätze (`window_boards_*`, `_Boarded`): aussen auf die Wand genagelt, ragen seitlich 5 cm über die Öffnung.
     - Türen stehen im Modell **offen** (90° um die linke Kante, wie der Quader in `BuildShapes`). Für eine bewegliche Tür muss der Code das Blatt um die Angel (x = −0.4) drehen.
2. **Turm aufteilen. ERLEDIGT (22.12.2026, nur Modelle und Tabelle).** `Tower_Ruin.glb` / `Tower_Restored.glb` bleiben unverändert. Neu daneben:
   - **Kern** `godot/assets/models/Tower_Core_Ruin.glb`, `Tower_Core_Restored.glb`: Stützgerüst mit Fundamenten, Trägern, Kabinenpfosten, Kopfschwelle und den zwei Podestböden, Dach, Antenne (Ruine: gestürzt).
   - **Hülle** als Tabelle `data/tower_parts.json` (nicht `world.json → tower.start_parts`: die Liste hat 2 × 114 Einträge und wird vom Export erzeugt, nie von Hand geändert): `{"_doc": …, "ruin": [ {"part", "pos": [x, y, z], "yaw_deg", "state", "node"} … ], "restored": [ … ]}`. `part` = Id aus `buildparts.json`, `pos` in Godot-Koordinaten relativ zum Turmfuss, `state` = `ok | broken | boarded | missing`, `node` = Knotenname im ganzen Turm. Modell je Eintrag: `ok` → `SM_Build_<part>`, `broken` → `…_Broken`, `boarded` → `…_Boarded`, `missing` → keines. Umrechnung und Ausnahmen stehen in `_doc`.
   - Zuordnung: Kabinen- und Balkonboden → `floor_planks`, Kabinenwand → `wall_window_large`, Fenster → `window_cross`, Geländer → `railing_wood`, Treppenlauf → `stair_straight`. Es braucht **keine neuen Ids**.
   - Prüfbilder alt gegen neu: `art/review/2026-12-21/tp_vergleich_ruin.png`, `tp_vergleich_restored.png` (`tools/blender/render_tower_parts.py`).
   - **Neben dem Raster** (für Schritt 3 zu lösen): Kabinenboden bei y = 9.045 (Höhenstufe ist 0.5); Treppenläufe starten bei y = 0 / 3.045 / 6.045 und stehen in z bei 0.5 / −0.5 / 0.65. `BuildService` muss Startteile mit freier Lage annehmen oder der Turm wird auf das Raster gerückt. Die Podestböden sind Teil des Kerns und nicht abbaubar.
3. **Startteile als gebaute Teile.** `BuildService` setzt bei neuem Spiel `start_parts` als normale Teile (gleiche Uid-Verwaltung, gleicher Spielstand). Dann gelten Abbauen und Neusetzen ohne Sonderfall, und die Treppe kann woanders hin.
4. **Zustand «beschädigt».** Feld `state` am gesetzten Teil (`ok`, `broken`, `boarded`). Die Reparaturstellen werden zu beschädigten Teilen: Reparieren = Zustand auf `ok` gegen `repair_cost`. `TowerRepair` rechnet die Turmstufe aus dem Zustand der Teile statt aus festen Stellen (z. B. Stufe 2 = Kabine rundum geschlossen: jede Aussenkante der Kabinenzellen hat eine Wand, jede Öffnung einen Einsatz oder Bretter).
5. **Statik.** Abbauen prüft, ob danach jedes Teil noch Auflage hat (Flutfüllung ab Grund und Kern, Auskragung höchstens 2 Zellen laut GDD). Sonst: verweigern mit Meldung.
6. **Kollision.** `TowerCollision` bleibt nur für den Kern. Tests «Turm-Kollision» in `run_tests.sh` laufen dann über Kern plus gesetzte Startteile.
7. **Aufträge und Tests.** `repair_stair` → Reparatur des Treppenteils (Zielart `repaired` mit Teil-Kennung), Bot-Wege im Turm neu vermessen.

Aufwand: gross (Blender-Export, Daten, TowerRepair, Kollision, Tests). Reihenfolge 1 → 2+3 → 4 → 5.

## Offen

- Bestehender Turm (oben). Heute kann man **am und um den Turm** frei bauen, aber nichts vom Turm selbst abbauen.
- Bauteile sind Platzhalter-Quader in der Farbe des Hauptmaterials. Möbel nutzen ein Modell, wo eines da ist (Feldbett, Kiste, Laterne), sonst Quader.
- Türen stehen offen (keine Kollision, nicht bedienbar). Fenster ohne Wirkung auf Wetter oder Sicht.
- Keine Statik: Baut man den tragenden Boden ab, bleibt der Rest stehen.
- Sperren `catalog` und `tape` sind immer zu (es gibt noch kein System, das sie öffnet).
- Gesetzte Möbel sind Deko: Lagerkiste gibt keine Lagerplätze, Holzofen kocht nicht, Bett ist kein Schlafplatz, Komfort wird nicht gezählt.
- Anmalen der gesetzten Teile fehlt.
- Bauteile prüfen nicht, ob ein Spieler im Volumen steht.
- HUD: Die Bauplanphase zeigt den Grund nur als Meldung. Für eine feste Anzeige stehen `BuildService.PlacingProblem`, `DismantleProgress` und `DismantleTarget` bereit.
- Linke und rechte Maustaste in der Bauplanphase: Systeme, die die Tasten direkt abfragen (Fernglas, Schlagen), sollten `BuildService.Current?.Placing` beachten.
