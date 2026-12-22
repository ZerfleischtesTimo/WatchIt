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

Bis 22.12.2026 war der Turm ein Modell (`Tower_Ruin.glb`/`Tower_Restored.glb`) mit Kollision aus `TowerCollision` und festen Reparaturstellen (`TowerRepair`, Turmstufen, Aufträge `repair_stair`, `tower_stage_1`). Einzelne Wände oder die Treppe liessen sich daraus nicht lösen. Umbau in Schritten (Stand je Schritt):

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
3. **Startteile als gebaute Teile. UMGESETZT im Code (22.12.2026), in der Engine noch zu prüfen.** Die Welt lädt den Kern (`scenes/tower/Tower_Ruin.tscn` → `Tower_Core_Ruin.glb`). `BuildService` setzt bei neuem Spiel jeden Eintrag aus `data/tower_parts.json → ruin` ausser `missing` als normales Teil (`BuildService.StartPieces`: gleiche Uid-Verwaltung, gleicher Spielstand, gleicher Weg zu Nachzüglern). Jedes Startteil trägt seinen Knotennamen (`Placed.Tag`) und einen Zustand. Abbauen und Neusetzen gelten ohne Sonderfall: Die Treppe kann woanders hin.
   - **Neben dem Raster:** Startteile behalten ihre Lage aus der Tabelle (Kabine y = 9.045, Läufe bei 3.045 / 6.045, Lauf 3 bei z = 0.65). Neue Bauteile docken an: im Kernfeld (`build.statics.core_floors`) übernehmen sie dessen Höhe, sonst die Höhe des nächsten Teils derselben Höhenstufe im Umkreis `build.place.dock_cells` (`BuildRules.Dock`). Die Vorschau rechnet gleich wie der Host.
   - **Modelle:** gesetzte Teile und Vorschau zeigen `SM_Build_<id>[_Broken|_Boarded]` bzw. `SM_Furn_<id>`, Quader nur als Rückfall. Startteile bekommen den Anstrich `build.place.start_paint`.
   - **Spielstand:** `built[].state`, `built[].node`, `tower.parts`. Alte Stände (ohne `tower.parts`): Hülle neu setzen, gespeicherte Teile dazu, gespeicherte Reparaturen auf die Startteile übertragen; Log-Zeile `[Speichern] Alter Stand ohne Turmteile: …`.
4. **Zustand «beschädigt». UMGESETZT im Code, in der Engine noch zu prüfen.** Feld `state` am Teil (`ok`, `broken`, `boarded`) in Netz (`ApplyPlace`, `ApplyAll`, `ApplyState`) und Spielstand. `E` halten am kaputten Teil repariert es gegen Kosten × `tower.ruin_start.repair_cost_share` (Hammer als Werkzeug, Haltezeit `repair.hold_time_s`), das Modell wechselt. Kaputte Treppe: Kollision = Dreiecksnetz des kaputten Modells, keine Rampe. Vernagelte Fenster (`boarded`) bleiben, wie sie sind (abbauen und neu setzen). Abbauen eines kaputten oder vernagelten Bauteils gibt nur zurück, was die Reparatur nicht gekostet hätte (`BuildCatalog.Refund` mit Zustand).
   - **Reparaturstellen bleiben** (`TowerRepair`, Kennungen `stair_2 … radio_station`, Aufträge, Turmstufen, `--repaired`, HUD «Turm x/11», NETSTATE `tower=`). Zwei Arten:
     - **Kern** (`brace_1`, `roof`, `radio_station`): wie bisher, Knotentausch zwischen `Tower_Core_Ruin.glb` und `Tower_Core_Restored.glb`, Liste beim Host.
     - **Hülle** (`stair_2/3` → `Flight2/3`, `wall_1..3` → `Wall3/6/19`, `floor_1..3` → `Deck_*`): Zuordnung über den Knotennamen in `tuning.repair.spots[].nodes[0]`. Der Stand wird auf jedem Peer aus den Teilen gelesen (`TowerRules.ShellDone`).
   - **Regel «erledigt» (einfach und fair):** Stelle mit `mode repair` = erledigt, sobald dort **kein kaputtes Startteil** mehr steht (geflickt, oder abgebaut bzw. ersetzt; Abbauen lohnt sich nicht mehr als Flicken, weil Kaputtes nur den Rest zurückgibt). Stelle mit `mode build` = erledigt, sobald in der Lücke **ein Boden liegt** (über die Stelle oder frei gebaut; beides kostet gleich). Baut man die Diele wieder ab, ist die Stelle wieder offen (die Turmstufe kann dadurch sinken; Aufträge zählen nur das Erreichen).
   - `E` am kaputten Startteil mit Stelle läuft über die Stelle (deren Kosten und Reihenfolge `requires`). Die Turmstufen selbst rechnen weiter aus den Stellen (`tower.json`); eine Regel «Kabine rundum geschlossen» aus den Teilen ist **nicht** umgesetzt.
5. **Statik. UMGESETZT als reine Funktionen (`BuildRules.Supported`, `SupportProblem`), im Selbsttest geprüft.** Abbauen wird verweigert, wenn danach ein anderes Teil die Auflage verliert (Meldung `BUILD_BAD_CARRIES`). Boden: liegt auf (Kernfeld, fester Grund knapp darunter, fremde Geometrie daneben, tragende Wand unter einer Kante) oder hängt höchstens `build.statics.cantilever_cells` (2) Zellen an einem aufliegenden Boden. Wand, Geländer: Boden an der Kante oder Kernfeld bzw. fester Grund. Einsatz: Wand. Möbel zählen nicht. Was schon vorher ohne Auflage war, hält den Abbau nicht auf.
   - **Kernfeld:** Die Träger des Kerns liegen bei y = 9.0 unter Kabine **und** Umgang (bis ±3.5 m, am Modell nachgemessen). Darum trägt der Kern das ganze Feld 7×7 (`core_floors: y_m 9.045, half_cells 3`, Rand eingeschlossen). Folge: Am Turm selbst lässt sich jede Diele und jedes Geländer abbauen, Wände erst nach ihrem Fenster. Die Statik greift bei allem, was man frei anbaut (Böden über das Feld hinaus, Decken auf Wänden, Bauten am Boden).
6. **Kollision. UMGESETZT, in der Engine noch zu prüfen.** `TowerCollision` baut im Spiel nur noch den Kern (Trimesh). Bauteile bringen ihre Kollision mit: Quader der Gestalt; heile Treppe = Rampe plus zwei Geländer wie früher in `TowerCollision` (`build.place.stair_*`: Vorlauf 0.3, Oberkante +0.03, Geländer ab 0.75 m); kaputte Treppe und hängendes Geländer = Dreiecksnetz des Zustandsmodells. Geländer und Wände liegen auf der Welt-Schicht (Vögel landen weiter auf dem Handlauf).
7. **Aufträge und Tests.** Auftrag `repair_stair` bleibt bei `repaired stair_2` (die Kennung gibt es weiter). Neue Bot-Argumente: `--bot-dismantle-node=<Knoten,…>`, `--bot-repair-node=<Knoten,…>`. Der Selbsttest hat den Abschnitt «Turm als Bauteile» (`SelfTest.Tower.cs`). `run_tests.sh` ist noch nicht nachgeführt (siehe unten).

**Stand 22.12.2026:** Code baut (`dotnet build`), Daten-Lint und Sim grün. **Nichts davon lief in der Engine** (Selbsttest, Turm-Kollision, Netz, Spielstand, Bilder stehen aus).

In der Engine zu prüfen:
- Selbsttest-Abschnitt «Turm als Bauteile» und «Reparatur».
- Testschritt `tower`: Kletterweg über die reparierten Läufe (Rampen der Bauteile statt des Turmmodells), kaputter Lauf (Netz des `_Broken`-Modells: Erwartung 34.9–37.4 kann sich verschieben), Kabinenboden.
- NETSTATE `built=` zählt jetzt die Startteile mit (91 am Start statt 0). Erwartungen in `run_tests.sh` mit festen Zahlen anpassen.
- Bild: Farbe der Startteile (`start_paint`) gegen den Kern, Fugen zwischen Kern und Hülle, Vorschau mit Modell.
- Blickstrahl: Reparatur-Quader der Stelle und kaputtes Teil führen zur selben Reparatur; Abbauen (`X`) am Startteil.

### Möbel mit Funktion (nur Plan, nicht umgesetzt)

Die Dienste dahinter liegen ausserhalb des Bausystems (`Items/Stockpile.cs`, `World/SleepService.cs`, `Build/CraftService.Cooking.cs`) und rechnen heute mit je einem festen Ort:

- **`crate_storage` = Lagerplätze.** `Stockpile` zählt `storage.crates` × `storage_slots`. Neu: Plätze = feste Kiste + gesetzte `crate_storage` (`BuildService.Pieces`, Ereignis `Changed`). Reichweite (`Deposit`, `TakeCombined`, HUD) gegen die **nächste** Kiste statt gegen `storage.position_xz`. Abbauen einer Kiste nur, wenn der Bestand danach noch Platz hat (sonst Meldung). `BuiltPiece` der Kiste bekommt die Interaktion «Einlagern» wie `StorageCrate`.
- **`bed_cot` / `bed_wood` = Schlafplatz.** `SleepService.RequestToggle()` prüft heute keine Nähe; `BuiltPiece` eines Betts ruft es mit kurzem `E` auf (Aufheben bleibt auf `E` halten, dafür braucht `IInteractable` eine zweite Aktion oder das Bett eine eigene Taste). Schlafplätze zählen: höchstens so viele Schläfer wie Betten.
- **`stove_wood` = Kochstelle.** `CraftService.Cooking` hat eine Kochstelle am Lagerfeuer (`cook.station`). Neu: Liste der Kochstellen = Lagerfeuer + gesetzte Öfen; Rezepte mit `station: stove` nur am Ofen. Zustand (kocht, fertig) je Kochstelle mit der Uid des Teils in Netz und Spielstand.
- Reihenfolge: Lager (kleinster Eingriff, grösster Nutzen) → Bett → Ofen. Je ein Testschritt mit Bot.

## Offen

- Türen stehen offen (keine Kollision, nicht bedienbar). Fenster ohne Wirkung auf Wetter oder Sicht.
- Statik nur beim Abbauen und nur als Auflage-Regel: keine Lasten, kein Einsturz. Treppen brauchen keine Auflage und tragen nichts.
- Turmstufen rechnen aus den Reparaturstellen, nicht aus dem Zustand aller Teile (z. B. «Kabine rundum geschlossen»).
- Kernteile (Stützen, Podeste, Dachstuhl, Dach) sind nicht abbaubar; Dach und Strebe bleiben feste Reparaturstellen.
- Vernagelte Fenster lassen sich nicht «entnageln» (nur abbauen und neu setzen). Kaputte Geländer und Fenster ohne Stelle repariert man einzeln am Teil.
- `tower_parts.json → restored` wird im Spiel nicht gelesen (Zielbild für Bilder und Prüfungen).
- Das Hauptmenü zeigt weiter das ganze Modell `Tower_Restored.tscn`.
- Sperren `catalog` und `tape` sind immer zu (es gibt noch kein System, das sie öffnet).
- Gesetzte Möbel sind Deko: Lagerkiste gibt keine Lagerplätze, Holzofen kocht nicht, Bett ist kein Schlafplatz, Komfort wird nicht gezählt.
- Anmalen der gesetzten Teile fehlt.
- Bauteile prüfen nicht, ob ein Spieler im Volumen steht.
- HUD: Die Bauplanphase zeigt den Grund nur als Meldung. Für eine feste Anzeige stehen `BuildService.PlacingProblem`, `DismantleProgress` und `DismantleTarget` bereit.
- Linke und rechte Maustaste in der Bauplanphase: Systeme, die die Tasten direkt abfragen (Fernglas, Schlagen), sollten `BuildService.Current?.Placing` beachten.
