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
| A | ~~Herstellen ohne Station im Baumenü~~. Seit 23.12.2026 gibt es kein Herstellen mehr (`docs/plan_basebuilding.md`): Man baut direkt mit Holz, Stein, Altmetall usw., Werkzeuge kommen aus Aufträgen und dem Bestellkatalog. Kochstelle am Lagerfeuer bleibt. | ersetzt |
| B | Dienst `BuildService` (host-autoritativ, im Spielstand): Katalog mit Sperren, Bauplanphase, Setzen, Abbauen, Aufheben. | umgesetzt für Möbel, Böden, Wände, Geländer, Türen/Fenster, gerade Treppe |
| C | Reiter «Bauen» im Inventar (`UI/BuildTab.cs`). | umgesetzt |
| D | Aufträge: `sawhorse` gestrichen, `workbench` → `build_chair` (neue Zielart `built`). | umgesetzt |
| – | Bestehende Turmruine abbauen und umbauen. | **nicht umgesetzt**, Plan unten |

## Aufbau im Code

| Datei | Inhalt |
|---|---|
| `godot/src/Build/BuildCatalog.cs` | Reine Regeln: Einträge (Möbel, Bauteil), Kategorien, Sperren (`LockOf`), fehlendes Material, Rückgabe. |
| `godot/src/Build/BuildGrid.cs` | Raster (`BuildGrid`), Regeln fürs Setzen und Abbauen (`BuildRules`, Gelände und Turm als Taststrahl), Gestalt der Teile als Quader (`BuildShapes`). |
| `godot/src/Build/BuiltPiece.cs` | Gesetztes Teil (StaticBody auf Layer 1 + Interact-Layer), Vorschau-Material. |
| `godot/src/Build/BuildService.cs` | Stand, RPCs, Nachzügler, Spielstand. Hängt per Code als `Craft/Build` in der Szene (Game.tscn unverändert). |
| `godot/src/Build/BuildService.Placement.cs` | Bauplanphase, Eingabe, Abbauen, Test-Bot. |
| `godot/src/UI/BuildTab.cs` | Reiter im Inventar, Schloss als Zeichnung. |
| `godot/src/Debug/SelfTest.Build.cs` | Selbsttest (Tuning, Katalog, Raster, Regeln, Gestalt, Spielstand). |

Daten: `tuning.json → build.place` und `build.menu`, `craft.stations_enabled`; `furniture.json` neu mit `model` und `height_m` (optional), `buildparts.json` mit `height_m` (optional); Spielstand `built: [{id, pos[3], yaw_deg}]`.

## Regeln

**Katalog.** Möbel mit Kosten (ohne Gefundenes und Reparierbares), Bauteile ohne Turmkern. Zustand je Kachel: frei, Material fehlt, gesperrt. Sperren aus `unlock`: `rank`, `tower_stage`, `catalog`, `tape`. «Kommt später» (sichtbar, nie setzbar) für: Wandmöbel, Möbel mit Strom, Bauteile mit Slot ausserhalb `build.place.slots` (Dach, Falltür, Deko, Balkon), Treppen ausserhalb `build.place.stair_parts`.

**Raster.** Zelle 1 m, Zellmitten auf ganzen Metern ab Turmmitte (passt auf die Turmplattformen), Höhenstufe 0.5 m. Boden = Zellmitte, Oberkante auf der Stufe. Wand, Geländer, Einsatz = Kantenmitte. Treppe = Antritt auf einer Kante, läuft in Blickrichtung, steigt eine Ebene (3 m), Kollision als Rampe.

**Setzen.**
- Boden: Zelle frei, und Auflage durch Boden daneben (gleiche Höhe), Wand unter einer Kante, festen Grund kurz darunter oder fremde Geometrie daneben (Turmplattform). Auf Gelände sitzt er auf der ersten Stufe klar über dem Grund.
- Wand, Geländer: Kante frei, Boden an der Kante oder fester Grund.
- Tür, Fenster: nur in eine Wand mit passender Öffnung (`fits` = `opening`), ein Einsatz je Wand.
- Treppe: Antritt an einem Boden oder auf festem Grund.
- Möbel: frei per Blickstrahl, braucht eine Fläche von oben und Platz (Shape-Abfrage), Drehung 15°.
- Material wird beim Setzen sofort abgezogen (Rucksack, dann Lager). Fehlt etwas, ist die Vorschau rot und die Meldung nennt es vorher.

**Abbauen.** Bauteile: `X` 0.6 s halten. 100 % zurück. Passt das Material weder in den Rucksack noch ins Lager in Reichweite, wird nichts abgebaut. Wand mit Einsatz: zuerst den Einsatz. Möbel: `X` halten hebt auf, getragen zerlegt `X` (siehe «Möbel mit Funktion»). Ein Lagermöbel geht nur weg, wenn der Bestand danach noch Platz hat.

**Aufheben.** Nur Möbel: `X` halten (jedes Möbel) oder `E` halten (Möbel ohne Bedienung). Vorschau ohne Kosten, Abbruch = alter Ort.

## Netz, Spielstand, Tests

- Client → `PlaceRequest` / `MoveRequest` / `DismantleRequest` / `MakeRequest` → Host prüft (Sperre, Reichweite, Regeln, Material) → `ApplyPlace` / `ApplyMove` / `ApplyRemove` an alle. Nachzügler bekommen `ApplyAll`.
- Spielstand: `SaveData.Built`. Alte Stände ohne das Feld laden leer. Unbekannte Ids fallen beim Laden weg.
- Log: `[Bau] Peer N setzt <id> bei x,y,z (<kosten>)` · `[Bau] Peer N versetzt <id> nach x,y,z` · `[Bau] Peer N baut ab <id> bei x,y,z (<material> zurueck)` · `[Bau] Stand gesetzt: N Teile`.
- NETSTATE endet neu mit `built=<anzahl>`.
- Startargumente: `--bot-build=a,b,c` (der Reihe nach vor sich setzen), `--bot-dismantle` (zuletzt gesetztes Teil abbauen), weiter `--give=wood:8,...`.

## Basebuilding: Stand 23.12.2026 (docs/plan_basebuilding.md, Abschnitte 3 bis 5)

**Bauteile.** Alle Slots sind setzbar: Dächer (`roof`, `roof_cabin`, `roof_patch`), Leiter, Podest- und Wendeltreppe (jetzt 3 × 3 Zellen), Falltür, Balkonzelle, Anbauteile (`deco_ext`: `mount` = Kante oder oben), Zaun und Weg im Gelände. Türen, Gartentor und Falltür gehen mit `E` auf und zu und stehen geschlossen im Weg. «Kommt später» bleibt nur bei Möbeln für die Wand oder mit Strom.

**Bedienung.** Nach dem Setzen bleibt das Teil in der Hand. Gehaltene linke Maustaste baut eine Reihe (Wände auf ihrer Linie, Böden auf ihrer Höhe). Zielt man mit einem anderen Teil derselben Art auf ein gesetztes, wird es an Ort aufgewertet: Man zahlt den Unterschied, Überschuss kommt zurück, Fenster und Türen bleiben, wenn sie passen.

**Platz ums Lager.** 4 Bauteile (`fence_wood`, `fence_gate`, `path_stones`, `path_gravel`) und 13 Möbel mit `yard: true`. Masse, Licht-, Sitz- und Funktionspunkte stehen in den Daten (`boxes`, `hinge_m`, `light_m`, `seats`, `point_m`, `ground_slack_m`); die Quader sind Kollision und Rückfall, falls ein Modell fehlt. Hochbeet: `build.garden`, 2 Tage bis zur Ernte. Holzstapel: eigene Plätze nur für Holz. Lichterketten spannen sich von selbst zwischen Masten bis 8 m. Vogelhäuser sind beliebte Landeplätze. Unter Wegen und tiefen Böden wächst kein Gras.

**Baumenü.** Elf Gruppen aus `buildparts.json → menu` (`takes`: Kennung, Slot, `yard`, Tag, Kategorie).

**Gemütlichkeit** (`Build/CozyService.cs`, `tuning.json → cozy`). Selbstgebautes in Ordnung gibt Punkte, je Art gedeckelt. Fünf Stufen (12, 35, 70, 115, 170 Punkte): Eingerichtet, Wohnlich, Behaglich, Gemütlich, Ein Zuhause. Wirkung: weniger Hunger, nach einer Nacht im Bett schnellere Erholung der Ausdauer, ab Stufe 3 etwas Vertrauen zum Tagesdienst, mehr Vögel. Das Baumenü zeigt Stufe, Fehlendes und was am meisten bringt. Jeder Peer rechnet aus den gesetzten Teilen, kein eigener Spielstand. Die Turmstufen rechnen weiter mit ihrer eigenen Wohnlichkeit, Möbel für den Platz zählen dort nicht.

**Prüfen.** Konsole `base [x z]` oder `--base-demo` baut eine Beispiel-Station aus allen Teilen (jedes durch die echten Regeln), `base open` / `base close` bewegt alle Türen. Bot: `--bot-row=…`, `--bot-replace=alt:neu`. Testschritte `basebuild` und `net-basebuild`. NETSTATE hat neu `cozy=<Stufe>/<Punkte>`.

**Offen.** Blitzableiter und Solarhalter ohne Wirkung. Die Glocke meldet sich nur als Text, ohne Klang. Treppen und Leiter steigen 3.0 m, eine selbst gebaute Decke liegt bei 2.5 m (oben 0.5 m Absatz). Streu-Büschel (`scatter`) wachsen noch durch Wege.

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
   - `E` am kaputten Startteil mit Stelle läuft über die Stelle (deren Kosten und Reihenfolge `requires`). Stufe 1 rechnet weiter aus den Stellen (`tower.json`); ab Stufe 2 rechnen die Turmstufen aus den gesetzten Teilen (Kabine rundum geschlossen und dicht, Verglasung, Möbel im Turm, Boden und Geländer des Umgangs) und dem Rang, siehe GDD Kap. 05 «Turmstufen» und `Build/TowerRules.cs`.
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

### Möbel mit Funktion (umgesetzt im Code 22.12.2026, in der Engine noch zu prüfen)

Vorgabe des Users: «Kochen über Kessel/Herd ist ok, muss aber abbaubar sein und in den Turm hochgetragen werden können.» Richtung: Tower-Spiel, wenig Reibung.

Was ein gesetztes Möbel kann, folgt allein aus `furniture.json` (`FurnitureRules.UseOf`, `Build/BuildService.Furniture.cs`). Es gibt dafür **keinen eigenen Zustand** in Netz oder Spielstand: Die Funktion ergibt sich auf jedem Peer aus den gesetzten Teilen. Die festen Start-Objekte (Lagerkiste, Feldbett, Lagerfeuer, Feldfunkgerät) bleiben.

| Möbel | Erkennung | Funktion |
|---|---|---|
| `crate_storage`, `fireproof_chest` (`shelf_wall`, sobald Wandmöbel setzbar sind) | `storage_slots` > 0 | Jedes gesetzte Stück erhöht die Plätze des **gemeinsamen** Lagers um `storage_slots` und ist ein Punkt zum Einlagern (`E`, wie an der Start-Lagerkiste) und für die Anzeige (HUD `storage.hud_radius_m`). Entnommen wird beim Bauen und Reparieren, überall auf dem Stationsgelände (`build.station_radius_m`). |
| `bed_cot`, `bed_wood`, `hammock` | `function: sleep` | Schlafplatz: `E` = hinlegen bzw. aufstehen wie am Start-Feldbett. Der Host prüft, dass das Bett steht und in Reichweite ist. Betten werden nicht gezählt (mehrere Spieler dürfen dasselbe nehmen). |
| `stove_wood` | `function: cook` | Zugang zur Kochstelle: `E` öffnet die Kochliste (Titel «Holzofen») bzw. nimmt Fertiges, wie am Lagerfeuer. Funktioniert überall, auch oben im Turm. |
| `lamp_oil` | Tag `light`, ohne `requires_power` | Warmes Punktlicht (`tuning.build.function.light`), blendet nach der Uhrzeit ein und aus wie die Kabinenlampe (`daylight.json → lamp.fade_*`, `DayLight.LampFactor`). Rein lokal, nichts im Netz. |
| `chair_wood`, `armchair` | – | **Nicht umgesetzt** (Hinsetzen braucht Haltung und Kamera in `PlayerController`, das ist nicht «wenig Code»). Bleiben Deko. |

**Entscheide.**
- **Ein Kochvorgang für die Gruppe.** Der Ofen ist ein weiterer Zugang zur selben Kochstelle wie das Lagerfeuer: gleiche Rezepte, gleiche Kochzeit, **ein** Zustand (`CraftService.CookState`). Was fertig wartet, lässt sich an jedem Zugang nehmen. Vorteil: kein Zustand je Ofen, der Spielstand bleibt wie er ist, und beim Abbauen oder Tragen des Ofens geht nichts verloren. Nachteil: Es kocht immer nur ein Gericht zugleich (Kochzeit `cook.time_s` = 3 s, das Ergebnis geht direkt in den Rucksack des Kochs). Zustand je Ofen wäre der nächste Schritt und bräuchte ein Feld im Spielstand (`Save/SaveData.cs`).
- **Kiste abbauen nur mit Platz.** Der Host verweigert das Abbauen eines Lagermöbels, wenn der Bestand danach nicht mehr in die übrigen Plätze passt (`Stockpile.FitsWithout`), Meldung `HUD_BUILD_STORAGE_NEEDED`. Die Rückgabe des Materials rechnet schon mit den Plätzen ohne die Kiste.
- **Bedienung.** `E` an einem Möbel mit Funktion (Lager, Bett, Ofen) = benutzen, sofort, ohne Halten. `E` halten hebt nur noch Möbel **ohne** Bedienung auf. `X` halten hebt **jedes** Möbel auf (tragen ohne Kosten und ohne Platz im Rucksack: so kommt der Ofen in den Turm); getragen: Linksklick stellt hin, Rechtsklick stellt zurück, `X` zerlegt (Material zurück; der Host prüft die Reichweite am **alten** Standort). Bauteile baut `X` halten wie bisher direkt ab.
- **Spielstand laden.** `SaveService` setzt den Lagerbestand, bevor die gesetzten Kisten stehen. Darum begrenzt `Stockpile.Restore` nicht mehr auf die Plätze (Unbekanntes fällt weiter weg).

**Code.** `BuildService.Furniture.cs` (`FurnitureUse`, `FurnitureRules`, `NodeOf`, `PiecesWith`, `CanUse` = Reichweite beim Host: `interact.range_m` + `interact.host_range_slack_m` + halbe Diagonale des Möbels; Test-Bot), `BuiltPiece.cs` (Hinweis, Interaktion, Lampe), `Items/Stockpile.cs` (Plätze = feste Kisten + gesetzte Lagermöbel, bei `BuildService.Changed` neu gerechnet; `RequestDeposit(uid)`), `World/SleepService.cs` (`RequestToggle(uid)`), `Build/CraftService*.cs` (`OpenCookMenu(uid)`, `RequestCook(rezept, uid)`, `InteractCooking(uid)`), Selbsttest `SelfTest.Furniture.cs` (Abschnitt «Moebel mit Funktion»).

**Netz.** Geänderte Anfragen (Client → Host), jeweils mit der Kennung des gesetzten Möbels (0 = festes Start-Objekt): `Stockpile.DepositRequest(uid)`, `SleepService.SleepRequest(sleep, uid)`, `CraftService.CookRequest(rezept, uid)`, `CraftService.TakeCookedRequest(uid)`. Nachzügler brauchen nichts Neues (`BuildService.ApplyAll` bringt die Teile, daraus folgen Plätze und Funktionen). NETSTATE unverändert.

**Log (Host).**
- `[Lager] Plaetze 8 -> 12 (1 gesetzte Lagermoebel)` (jeder Peer, sobald sich die Plätze ändern)
- `[Lager] Peer N steht am gesetzten Lagermoebel crate_storage (Teil U), u/s Plaetze` und direkt danach wie bisher `[Lager] Peer N lagert ein: …`
- `[Bau] Peer N baut crate_storage nicht ab: Lager braucht die Plaetze (u/s belegt, k fielen weg)`
- `[Schlaf] Peer N liegt im gesetzten Bett bed_cot (Teil U)` und direkt danach wie bisher `[Schlaf] Peer N schlaeft, a/b`
- `[Kochen] Peer N steht am Ofen stove_wood (Teil U)` und direkt danach wie bisher `[Kochen] Peer N kocht <rezept>: …`, später `[Kochen] Peer N fertig: <rezept>`; Nehmen am Ofen: `[Kochen] Peer N nimmt <nahrung>=k von der Kochstelle (Ofen, Teil U)`

**Startargumente (Test-Bot).** `--bot-use=<möbel-id>` benutzt das zuletzt gesetzte Möbel dieser Id wie `E` (Lagermöbel: einlagern, solange Material im Rucksack liegt; Bett: hinlegen, bis er schläft; höchstens 3 Versuche im 2-s-Takt, erst nach `--bot-build`). `--bot-cook=<rezept>` kocht am zuletzt gesetzten Ofen (höchstens 3 Versuche, bis die Kochstelle belegt war). Mit `--bot-dismantle` zusammen baut der Bot erst einen Takt nach dem ersten Benutzen ab. Nicht mit `--bot-store`, `--bot-sleep`, `--bot-campfire` mischen: Die schicken den Bot zu den festen Start-Objekten.

**In der Engine zu prüfen (nichts davon lief):**
- Selbsttest-Abschnitt «Moebel mit Funktion» (vorher `gen_strings.py` und Godot `--import`, sonst fehlen `BUILD_PROMPT_USE`, `HUD_BUILD_STORAGE_NEEDED`).
- Kiste: `--solo --bot --bot-build=crate_storage --bot-use=crate_storage --give=wood:14` → `[Bau] Peer 1 setzt crate_storage`, `[Lager] Plaetze 8 -> 12`, `[Lager] Peer 1 steht am gesetzten Lagermoebel crate_storage`, `[Lager] Peer 1 lagert ein: wood=10`, NETSTATE `store=wood=10`.
- Kiste abbauen bei vollem Lager: wie oben plus `--bot-dismantle` und ein `--stock`, das alle 8 festen Plätze füllt → `[Bau] Peer 1 baut crate_storage nicht ab: Lager braucht die Plaetze`, `built=` bleibt.
- Bett: `--solo --bot --bot-build=bed_cot --bot-use=bed_cot --give=wood:6,cloth:2 --hour=21` → `[Schlaf] Peer 1 liegt im gesetzten Bett bed_cot`, `[Schlaf] Peer 1 schlaeft, 1/1`, NETSTATE `sleep=1/1`.
- Ofen: `--solo --bot --bot-build=stove_wood --bot-cook=cook_fish_raw --give=scrap:8,stone:4,fish_raw:1` → `[Kochen] Peer 1 steht am Ofen stove_wood`, `[Kochen] Peer 1 kocht cook_fish_raw`, `[Kochen] Peer 1 fertig: cook_fish_raw`, `inv=` enthält `fish_cooked=1`. Dasselbe oben in der Kabine (`--tp` auf den Kabinenboden).
- Netz: Client setzt und benutzt (Reichweite beim Host), Nachzügler sieht dieselben Plätze (`[Lager] Plaetze …` auch im Client-Log).
- Spielstand: Kiste setzen, mehr als 8 Plätze füllen, speichern, laden → Bestand vollständig, Plätze wieder 12.
- Von Hand: Hinweise an Kiste, Bett, Ofen (`… · [X] halten: aufheben`), `X` halten hebt auf, getragen `X` zerlegt; Kochliste am Ofen schliesst beim Weggehen und wenn der Ofen weg ist; Lampe leuchtet ab der Dämmerung (Bild bei `--hour=22`).

**Offen.**
- Kochzustand je Ofen (siehe Entscheid oben), Rezepte nur am Ofen (`station: stove`).
- Direktes Entnehmen aus dem Lager von Hand gibt es weiter nicht (nur über Bauen und Reparieren auf dem Stationsgelände).
- Zerlegen eines getragenen Möbels prüft die Reichweite am alten Standort: Wer es weit weggetragen hat, muss es zuerst hinstellen.
- Der Ring im HUD beim Halten von `X` zeigt bei Möbeln das Aufheben (kein eigener Text; `UI/*` nicht angefasst).
- Komfort wird weiter nicht gezählt. Der feuerfeste Schutz der Truhe (`fireproof`) hat noch keine Wirkung.

## Offen

- Fenster ohne Wirkung auf Wetter oder Sicht.
- Statik nur beim Abbauen und nur als Auflage-Regel: keine Lasten, kein Einsturz. Treppen brauchen keine Auflage und tragen nichts.
- Turmstufen: Stufe 1 aus den Reparaturstellen, Stufe 2 bis 5 aus den gesetzten Teilen und dem Rang (erledigt 22.12.2026, GDD Kap. 05). Die Wirkungen der Stufen (Innenlager, Patrouille) fehlen noch. Die höchste erreichte Stufe (`TowerRepair.BestStage`) steht noch nicht im Spielstand: Nach dem Laden gilt die Stufe von dann.
- Kernteile (Stützen, Podeste, Dachstuhl, Dach) sind nicht abbaubar; Dach und Strebe bleiben feste Reparaturstellen.
- Vernagelte Fenster lassen sich nicht «entnageln» (nur abbauen und neu setzen). Kaputte Geländer und Fenster ohne Stelle repariert man einzeln am Teil.
- `tower_parts.json → restored` wird im Spiel nicht gelesen (Zielbild für Bilder und Prüfungen).
- Das Hauptmenü zeigt weiter das ganze Modell `Tower_Restored.tscn`.
- Sperren `catalog` und `tape` sind immer zu (es gibt noch kein System, das sie öffnet).
- Möbel mit Funktion: Lagerkiste, Bett, Ofen und Lampe sind umgesetzt (Abschnitt oben, dort auch was offen ist). Alle anderen Möbel sind Deko, Komfort wird nicht gezählt.
- Anmalen der gesetzten Teile fehlt.
- Bauteile prüfen nicht, ob ein Spieler im Volumen steht.
- HUD: Die Bauplanphase zeigt den Grund nur als Meldung. Für eine feste Anzeige stehen `BuildService.PlacingProblem`, `DismantleProgress` und `DismantleTarget` bereit.
- Linke und rechte Maustaste in der Bauplanphase: Systeme, die die Tasten direkt abfragen (Fernglas, Schlagen), sollten `BuildService.Current?.Placing` beachten.
