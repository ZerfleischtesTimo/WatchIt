# Testen und Release

## Reihenfolge nach jeder Änderung am Spiel

```
tools/test/run_tests.sh
git add <eigene Dateien>
git commit -m "Kurze deutsche Meldung"
git push
tools/build/export_build.sh
```

Vorher, je nach Änderung:

| Geändert | Zuerst |
|---|---|
| `data/*.json` | `python tools/data/lint_data.py` und `python tools/balancing/sim.py` (Exit-Code 1, wenn ein Ziel verfehlt ist), Report `docs/balancing/sim_report.md` committen |
| Modell (`.glb`) neu exportiert | `tools/blender/run_blender.sh tools/blender/validate_models.py` (prüft die `.glb` in `godot/assets/models/`, Exit-Code 1 bei harten Fehlern), Report `art/style_scene/validation/report.md` committen |
| `locale/strings_manual.csv` oder Labels in den Daten | `python tools/data/gen_strings.py`, dann Godot `--headless --import` |
| `.glb`, Texturen, Fonts, Shader neu | Godot `--headless --import` |

```
source tools/test/godot_env.sh
"$GODOT" --headless --path "$ROOT/godot" --import
```

Alles läuft in Git Bash aus dem Repo-Wurzelordner. `tools/test/godot_env.sh` setzt `ROOT`, `GODOT` (Godot 4.8 .NET Konsolen-Binary unter `~/Desktop/Godot App/Godot_v4.8-stable_mono_win64/`, sonst `GODOT=<pfad>` setzen) und `PYTHON` (meidet den Windows-Store-Platzhalter `python3`).

## Was `tools/test/run_tests.sh` prüft

Aufruf: `tools/test/run_tests.sh` oder `tools/test/run_tests.sh --skip-net` (lässt alle Schritte mit zwei Instanzen weg). Einzelne Schritte wiederholen: `--only=<schritt>[,<schritt>…]`, siehe unten. Alles headless und mit `--no-steam`. Das Skript bricht beim ersten Fehler ab (`set -euo pipefail`) und nennt die Log-Datei. Die Logs liegen in einem Temp-Ordner (`mktemp -d`), der bei Fehlern in der Meldung steht. Erfolg = letzte Zeile **«ALLE TESTS OK»**.

Gemeinsames Muster der Engine-Schritte: Godot mit Bot-Argumenten starten, nach `--quit-after=<s>` gibt `GameWorld.ReportAndQuit` eine `NETSTATE`-Zeile aus, das Skript sucht darin und in den `[Bereich]`-Zeilen des Hosts. Zusätzlich gilt jede Zeile mit `SCRIPT ERROR` oder am Zeilenanfang `ERROR:` als Fehlschlag.

Stand der Tabelle: 21.12.2026, Reihenfolge wie `tools/test/run_tests.sh --list` (die Reihenfolge im Lauf weicht leicht ab, z. B. läuft `danger` direkt nach `fire`). Schritte, deren Erwartungen im Skript mit «TODO Erwartung ungemessen» markiert sind, wurden aus den Daten gerechnet und noch nicht einzeln gegen die Engine bestätigt.

**Ohne Engine und Selbsttest**

| Schritt | Prüft | Deckt ab |
|---|---|---|
| `lint` | `tools/data/lint_data.py`: Pflichtfelder, eindeutige Ids, Referenzen, Palette, Tageslicht, Tagesphasen | alle `data/*.json`. Fehlschlag = Tippfehler oder fehlende Referenz |
| `build` | `dotnet build godot/SmokeSpotters.csproj`, zeigt die letzten 3 Zeilen | der ganze C#-Code |
| `selftest` | `-- --selftest` → `SelfTest.cs` und Teile `.Binoculars .Cook .Craft .Danger .Duty .Orders .Quests .Survival .Tools`. Abschnitte: Daten, Tuning, Rucksack, Brände, Streuung, Lager, Reparatur, Lager und Werkplatz, Ton, Speichern, Dienst, Hunger (mit den reinen Regeln der Ohnmacht), Gefahrenstufe, Aufträge, Werkzeuge, Fernglas, Bestellen, Werkbank, Kochen (mit den reinen Regeln der Kochzeit), Einstellungen, Konsole, Szenen. Erwartet `SELFTEST OK` und **keine** Zeile mit `ERROR:` im ganzen Log | Daten-Records (`Defs.cs`), alle gelesenen Tuning-Pfade, Texte, reine Regeln (`FireRules`, `Inventory`, `QuestRules`, `SurvivalService`-Formeln, `CraftService.CookRecipes`, `OrderService.Check` …). Häufige Ursachen: neuer Tuning-Pfad fehlt, Übersetzung fehlt (kein `--import`), Datenfeld ohne Record |

**Solo (eine Instanz mit Bot)**

| Schritt | Prüft | Deckt ab |
|---|---|---|
| `tower` | Bot läuft fünf Strecken, `check_pos.py` prüft die Endhöhe: intakte Treppe hinauf (34.8–35.3), Einstieg von aussen an der Westseite (33.2–35.3), Treppe hinunter (31.9–32.3), kaputter Lauf sperrt (34.9–35.6), Kabinenboden trägt (40.9–41.2) | Turm-Modell, `TowerCollision.cs`, `PlayerController`, Startpunkte |
| `forest` | Bot läuft gegen die Tanne bei (−10.20 / −14.23), Halt bei z −14.1 bis −13.5; dazu gegen die gestreute Kiefer bei (4.2 / 54.9), Halt bei z 55.3 bis 55.9 | `ForestCollision.cs` (Raster und `AddTrunk`), `Scatter.cs` (Schicht `pine` mit `collide`), `world_collision.*`, `scatter.*`, der gebackene Wald |
| `gather` | `--bot-gather`: NETSTATE mit nicht leerem `inv=`, `hostinv=` und mindestens einer geleerten Stelle (`nodes=N/…`) | `ResourceNodes`, `InventoryService`, `Interactor`, `interact.*` |
| `sleep` | Start 05:36 am Feldbett, `--bot-sleep`: Log «[Schlaf] Alle wach, Tag 2», NETSTATE `sleep=0/1 … time=running/2/06:…/morning` | `SleepService`, `Bed`, `TimeService`, `time.sleep_*`, `sleep.*` |
| `fire` | 15:00, `--fire-at=45,400 --time-scale=60`: Log «entsteht: Peilung 45, 400 m», «(Tutorial-Brand)», «1 Stufe 3», «1 wird zum Waldbrand, Vertrauen -12»; NETSTATE `fires=2:s1 danger=… eco=0/…/candidate` (Tutorial-Brand bleibt auf Stufe 1) | `FireSystem`, `FireRules`, `fires.json`, `fire.*`, `penalties.wildfire.*` |
| `report` | `--bot-report --bot-hold-scale=0.2 --fire-at=120,900`: NETSTATE `fires=1:s0mr… danger=… eco=2/84/candidate` | Markieren, Melden (`FireSystem`, `Radio`), Belohnung (`report.*`), `economy.credits_start`, Lage des Feldfunkgeräts |
| `repair` | Bot auf Podest 1 mit 8 Brettern und 4 Kleinteilen: Log «[Reparatur] Peer … repariert stair_2», Rucksack leer oder Rest 4 Bretter + 2 Kleinteile, `tower=0:[12]/N`. Zweiter Lauf mit `--repaired=stair_2`: der reparierte Lauf trägt (Höhe 37.8–38.3) | `TowerRepair`, `RepairSpot`, `TowerRules`, `tuning.repair`, Kollision nach dem Tausch |
| `store` | Drei Läufe. (1) `--bot-store`: 10 Holz und 3 Bretter ins Lager, Beeren bleiben im Rucksack. (2) `--bot-saw`: Sägebock aufstellen (4 Holz aus dem Rucksack, 2 aus dem Lager), einmal sägen, `inv=plank=1 … store=wood=2`. (3) Strebe `brace_1` ganz aus dem Lager bezahlt | `Stockpile`, `StorageCrate`, `CraftService` (Sägebock), `Stockpile.TakeCombined`, `tuning.storage`, `tuning.craft`, `build.storage_pull_radius_m` |
| `save` | Lauf 1 setzt Stand (sammeln, Brand, `--repaired`, `--stock`, `--sawhorse --workbench`, `--order`, `--delivered`, `--tools=axe`, `--hunger=55`) und speichert nach `--save-dir`; Lauf 2 lädt mit `--load`. Vergleich der NETSTATE-Felder `inv`, `nodes`, `fires`, `eco`, `tool` (Besitz), `tower`, `quest`, `store`, `craft`, `orders`, `duty`, Tag; Sättigung höchstens 1 Punkt, Lage höchstens 0.6 m Abweichung. Ausgabe «SPEICHERTEST OK» | `SaveService`, `SaveData`, `QuestSave`, `OrdersSave` und die `Restore`-Methoden aller Dienste. **Hängt an der Reihenfolge aller NETSTATE-Felder** (eine Regex über die ganze Zeile) |
| `duty` | (1) Wie `sleep`: Log «[Dienst] Tag 1 ohne Waldbrand: +2 V, +10 CR», `eco=2/70/candidate … duty=0/0/0`. (2) 08:06 am Funkgerät, `--bot-checkin`: Log «[Dienst] Morgenmeldung von Peer …: +1 V», `eco=1/60/candidate … duty=1/0/0` | `DutyService`, `Radio` (Vorrang), `economy.daily_duty_*`, `economy.checkin_trust`, `time.radio_checkin_*`, `report.checkin_time_s` |
| `food` | (1) `--hunger=40 --give=berries:3 --bot-eat=berries`: Log «[Essen] Peer … isst berries: +6», `inv=- … food=5[0-8]`. (2) Nacht durchschlafen ab Sättigung 50: `food=4[5-9]` an Tag 2. (3) Einschlafen mit 3: `food=[1-3]` (Schlafdeckel, kein Aufwachen bei 0). Ausgabe «HUNGERTEST OK» | `SurvivalService` (Verbrauch, Essen, Deckel), `ToolService.Select` (Hotbar), `tuning.survival`, `materials.food` |
| `faint` | Bot steht still mit `--hunger=0 --give=wood:5,berries:2`. (1) `--faint-s=3`: genau eine Log-Zeile «[Hunger] Peer 1 ohnmaechtig», danach Spieler am Feldbett (6 / 9), `inv=berries=2,wood=3` (halbes Holz weg, Nahrung bleibt), `food=29` oder `30`. (2) Ohne `--faint-s`: keine Ohnmacht, weil `survival.faint_enabled` false ist. Ausgabe «OHNMACHTTEST OK» | `SurvivalService.Faint.cs` (Zähler, Strafe, Aufwachen am Feldbett), `penalties.faint`, `survival.faint_enabled`, `sleep.start_cot_height_m`. Der Zeitsprung und der Vertrauensverlust stehen nur im Log, das Muster prüft sie nicht |
| `orders` | (1) `--bot-order=camera_photo` am Anschlagbrett: Log «[Bestellung] Peer … bestellt camera_photo fuer 30 CR», `eco=0/30/candidate … orders=camera_photo/-`. (2) `--order=camera_photo`, schlafen: Log «[Lieferung] Tag 2: camera_photo», `orders=-/camera_photo`. (3) `--delivered=camera_photo --bot-open-drop`: Log «[Lieferung] Peer … oeffnet: camera_photo», Kamera in `tool=`, `orders=-/-`. Ausgabe «BESTELLTEST OK» | `OrderService`, `NoticeBoard`, `DropCrate`, `EconomyService`, `ToolService.Grant`, `tuning.orders`, Preise in `equipment.json` |
| `craft` | (1) Bot hat genau die Kosten der Werkbank (4 Bretter, 2 Kleinteile): Log «[Werkplatz] Peer … stellt workbench auf», `inv=- … craft=workbench`, keine Axt. (2) `--workbench` und Material der Axt: Log «stellt her: axe», Axt in `tool=`, Rucksack leer. (3) `--workbench` ohne Material: keine Axt. Ausgabe «WERKBANKTEST OK» | `CraftService` (Stationen mit Liste), `CraftStation`, `DebugHud.Craft`, `ToolService.Grant`, `furniture.json → workbench.cost`, `materials.crafting`, `craft.stations` |
| `cook` | (1) `--bot-craft=cook_mushroom_pan --give=mushrooms:3`: Log «[Kochen] Peer … kocht cook_mushroom_pan: mushrooms=3 -> mushroom_pan=1», danach «[Kochen] Peer … fertig: cook_mushroom_pan» (Kochzeit `cook.time_s` 3 s, darum `--quit-after=12`), `inv=mushroom_pan=1 … craft=-`. (2) Roher Fisch braten und essen (`--bot-eat=fish_cooked`): `food=6[6-8]`. (3) Ohne Kochauftrag, `--bot-eat=fish_raw`: kein `[Kochen]`, kein `[Essen]`, Fisch bleibt. Ausgabe «KOCHTEST OK» | `CraftService.CookRecipes` (Kochstelle), `CraftService.Cooking.cs` (Kochzeit), `SurvivalService` (Rohes gesperrt), `tuning.cook`, `camp.fire_position_xz`, `materials.food` |
| `tools` | Bot neben dem umgestürzten Baum: ohne Axt nichts (`hostinv=-`), mit `--tools=axe` Holz; neben dem Felsbrocken mit `--tools=pickaxe` Stein. Angelstelle am Weiher (`--bot-gather-type=fishing_spot`, Start bei −33.7 / 52.5): ohne Rute nichts, mit `--tools=rod` `hostinv=1:fish_raw=1`. Ausgabe «WERKZEUGTEST OK» | `ToolService` (Besitz, bestes Werkzeug), `ResourceNodes` (Stellen mit Werkzeug, feste Standorte), `IToolUser`, `equipment.tools`, `interact.node_fixed`, `pond.*` (Höhe der Stelle = Pegel) |
| `binoculars` | Bot hält Abes Fernglas ans Auge (`--bot-aim`): NETSTATE `aim=1:19` (Sichtfeld 75° / 4); ohne Fernglas `aim=0:<60–100>`. Glimmen auf 2000 m ist ohne Fernglas nicht markierbar, mit Fernglas schon (Log «markiert von Peer 1 (durch binoculars_old)»). Erwartungen im Skript als «ungemessen» markiert | Fernglas (`FireRules.Binoculars.cs`, `PlayerController.Binoculars.cs`), NETSTATE-Feld `aim=` nach `tool=` |
| `quests` | (1) Bot sammelt Holz am Baum: Log «[Auftrag] gather_wood erledigt: +0 V, +1 CR», `eco=0/61/candidate … quest=store_wood:0/6`. (2) `--quest=repair_stair` und reparieren: Log «Sprung zu repair_stair», «repair_stair erledigt: +1 V, +2 CR», `quest=first_report:0/1`. (3) `--quest=repair_stair --repaired=stair_2`: schon Erfülltes zählt sofort | `QuestService`, `QuestRules`, `data/quests.json`, Ereignisse von `ResourceNodes`, `TowerRepair` |
| `danger` | (1) Start an Tag 1: Log «[Gefahr] Tag 1: Stufe 1», `danger=1`. (2) `--danger=5 --hour=5.9 --time-scale=60`: Log «[Gefahr] Tag 2: Stufe 5», `danger=5 … time=running/2/`. Die Raten je Stufe prüft der Selbsttest, nicht dieser Schritt | `FireSystem.Danger.cs`, `FireRules.Danger.cs`, `world.json → weather`, `fire.danger_seed`, `fire.risk_mult` |

**Netz (zwei Instanzen, entfallen mit `--skip-net`)**

| Schritt | Prüft | Deckt ab |
|---|---|---|
| `lobby` | Instanz A `--lobby-host=Testturm`, Instanz B `--lobby-join`. `check_netstate.py`: Rollen, gleicher Build, Client sieht 2 Spieler, Positionen stimmen auf 0.5 m, Spawn-Versatz, Client-Uhr läuft (Tag 1, 06–07 Uhr, Morgen) | `LobbyService`, `LanLobbyBackend`, `NetSession`, Spieler-Sync, `TimeService` |
| `direct` | `--host` / `--join=127.0.0.1` (wieder `check_netstate.py`); dritter Lauf mit `--build-hash=fremd` muss «NETSTATE ended reason=Anderer Build» melden | `EnetTransport`, Build-Handshake in `NetSession` |
| `net-gather` | Beide `--bot-gather`. `check_gather.py`: Rucksack des Clients = Gutschriften im Host-Log («[Sammeln] Peer …»), Host hat gesammelt, gleiche Anzahl Stellen, Client sieht fremde geleerte Stellen | Host-Autorität und Verteilung beim Sammeln (`ResourceNodes`, `InventoryService`) |
| `net-sleep` | Host «schlaeft, 2/2» und «Alle wach, Tag 2»; Client `sleep=0/2 … time=running/2/06:…/morning` | `SleepService` (Zeitraffer erst bei allen), Zeit-Sync |
| `net-report` | Client markiert und funkt. Host-Log «[Brand] 1 gemeldet von Peer <id>: Stufe 0, +24 CR, +1 V»; Client `fires=1:s0mr… danger=… eco=1/84/candidate` | Anfrage Client → Host (`FireSystem`), Coop-Teiler beim Vertrauen, `EconomyService`-Sync |
| `net-repair` | Host startet mit `--repaired=brace_1` und `--give-all`. Client repariert Lauf 2: Host-Log «[Reparatur] Peer <id> repariert stair_2», beide `tower=0:[23]/N` | `TowerRepair` im Netz, Stand an Nachzügler |
| `net-store` | Host startet mit 6 Holz im Lager, Client lagert 5 Holz und 2 Bretter ein: Host-Log «[Lager] Peer <id> lagert ein: plank=2,wood=5», beide `store=plank=2,wood=11` | `Stockpile` im Netz, Stand an Nachzügler |
| `net-food` | Host `--hunger=40 --give-all=berries:3`, Client `--bot-eat=berries`: Host-Log «[Essen] Peer <id> isst berries», Client `inv=- … food=5[0-8]` | `SurvivalService.EatRequest`, Sättigung nur an den Besitzer, `InventoryService.Take` |
| `net-order` | Client `--bot-order=camera_photo`: Host-Log «[Bestellung] Peer <id> bestellt camera_photo fuer 30 CR», Host und Client `eco=0/30/candidate … orders=camera_photo/-` | `OrderService` im Netz (Anfrage, Abzug, Stand an alle) |
| `net-craft` | Host `--workbench --give-all=wood:4,stone:2,small_parts:1`, Client `--bot-craft=make_axe`: Host-Log «[Werkplatz] Peer <id> stellt her: axe», Client `inv=- … tool=…axe … craft=workbench` | `CraftService` im Netz, `ToolService.Grant` an den Hersteller |
| `net-cook` | Host `--give-all=mushrooms:3`, Client `--bot-craft=cook_mushroom_pan`: Host-Log «[Kochen] Peer <id> kocht cook_mushroom_pan», Client `inv=mushroom_pan=1` | Kochstelle im Netz |
| `net-state` | Host startet mit `--stock`, `--sawhorse --workbench`, `--delivered`, `--order`, `--repaired=stair_2`, `--quest=first_report`; der Client tritt 5 s später bei. Die Felder `tower`, `quest`, `store`, `craft`, `orders` müssen bei beiden gleich sein. Ausgabe «NACHZUEGLERTEST OK» | `OnPlayerJoined` von `TowerRepair`, `QuestService`, `Stockpile`, `CraftService`, `OrderService` |

`<id>` im Host-Log ist bei Anfragen des Clients zweistellig oder länger (`Peer [0-9]{2,}`): So unterscheiden die Muster den Client vom Host (Peer 1).

Die Netz-Schritte ab `net-food` teilen sich die Funktion `net_pair <kennung> "<Host-Argumente>" "<Client-Argumente>"` in `run_tests.sh` (Host 24 s, Client 14 s, Start 4 s versetzt).

Seit 21.12.2026 nachts gibt es `net-tools` (Client angelt mit Rute am Weiher, Host loggt `+1 fish_raw Stelle 92`) und `net-duty` (Client hält die Morgenmeldung, `eco=1/60`, `duty=1/0/0`). Noch ohne Netz-Schritt: Tagesdienst, Aufträge (nur als Nachzügler-Stand), Gefahrenstufe, Lieferung und Abwurfkiste, Fernglas, Ohnmacht (RPC `FaintLocal` an einen Client), wartendes Gericht an der Kochstelle (Koch weg oder Rucksack voll).

**Einzelnen Schritt wiederholen:** `tools/test/run_tests.sh --only=sleep` oder mehrere mit Komma (`--only=build,selftest`); sie laufen in der gewohnten Reihenfolge. Die Namen stehen in der ersten Spalte der Tabellen (`--list` gibt sie aus). Ein Teillauf endet mit «NUR … OK», **nicht** mit «ALLE TESTS OK»: Vor einem Commit zählt nur der volle Lauf. `--only` baut nicht von selbst; nach einer C#-Änderung `build` mit angeben. Unbekannte Namen und ein Netz-Schritt zusammen mit `--skip-net` enden mit Exit-Code 64, bevor etwas startet. Ein Solo-Schritt dauert je nach Zahl der Läufe rund 10 bis 45 s, ein Netz-Schritt rund 30 s (aus den `--quit-after`-Zeiten gerechnet, nicht gemessen).

**Feste Erwartungen hängen an den Daten.** Wer diese Werte ändert, passt die Muster in `run_tests.sh` im selben Commit an: Belohnung und Startguthaben (`eco=2/84`, `+24 CR, +1 V`), Waldbrand-Strafe (`Vertrauen -12`), Brandstufen-Dauern (Schritt 8 rechnet mit 420 Spielminuten in 12 s), Schlaf- und Weckzeiten, Lage von Feldbett (`--tp=6,32.3,5,0`) und Feldfunkgerät (`--tp=3,32.3,6,0`), Turmhöhen, die Test-Tanne, Wortlaut der `GD.Print`-Zeilen, Reihenfolge der Felder in der NETSTATE-Zeile. Seit 21.12.2026 dazu: Tagesdienst und Morgenmeldung (`eco=2/70`, `eco=1/60`), Belohnungen der Aufträge (`eco=0/61`, `eco=1/62`), Preis der Fotokamera (`eco=0/30`), Kosten von Werkbank, Axt und Sägebock (`--give=`-Listen in `craft`, `store`, `net-craft`), Nährwerte von Beeren und Fisch (`food=5[0-8]`, `food=6[6-8]`), Verbrauch und Schlafdeckel (`food=4[5-9]`, `food=[1-3]`), Band-Grundwert von Tag 1 (`danger=1`), Lage von Lager, Sägebock, Werkbank, Lagerfeuer, Anschlagbrett und Abwurfstelle (`--tp=` der Schritte), `scatter.seed` und die Reihenfolge der Streu-Schichten (Test-Kiefer in `forest`), `interact.node_seed` (Baum und Fels in `tools`, `quests`). Seit dem Abend des 21.12.2026 dazu: `penalties.faint.carried_material_loss` und `satiety_after` (`inv=berries=2,wood=3`, `food=(29|30)` in `faint`), Lage des Feldbetts im selben Schritt (`1:6.0,…,9.0`), `cook.time_s` (Laufzeit 12 s in `cook`), Lage der Angelstelle und des Weihers (`interact.node_fixed.fishing_spot`, `pond.*`, `--tp=-33.7,23.0,52.5,50` in `tools`).

Nicht Teil von `run_tests.sh`: die Balancing-Sim, der Modell-Validator, Bilder (`capture.sh`), der Export, Steam. Sim und Validator setzen aber einen Exit-Code und lassen sich davor oder danach verketten:

```
python tools/balancing/sim.py && tools/blender/run_blender.sh tools/blender/validate_models.py --no-turntable && tools/test/run_tests.sh
```

Vorher/Nachher-Bilder setzt `python tools/test/compare.py <ausgabe.png> <bild.png=Beschriftung> …` zusammen (siehe `neues_modell.md`, Schritt 7).

## Einzelnen Schritt von Hand wiederholen

```
source tools/test/godot_env.sh
LOG="$(mktemp -d)"
```

Lint, Build:

```
"$PYTHON" tools/data/lint_data.py
dotnet build godot/SmokeSpotters.csproj -v q -nologo 2>&1 | tail -15
```

Selbsttest (zeigt die fehlgeschlagenen Prüfungen):

```
"$GODOT" --headless --path "$ROOT/godot" -- --selftest --no-steam --settings=user://selftest.cfg >"$LOG/selftest.log" 2>&1
grep -E "SELFTEST|SCRIPT ERROR|ERROR:" "$LOG/selftest.log"
```

Ein Solo-Schritt, hier Schlafen (die Zeile aus `run_tests.sh` kopieren, `$ROOT` und `$LOG` sind gesetzt):

```
"$GODOT" --headless --path "$ROOT/godot" -- --no-steam --solo --bot --bot-sleep --hour=5.6 --tp=6,32.3,5,0 --quit-after=14 \
  --settings=user://nettest_host.cfg >"$LOG/sleep.log" 2>&1
grep -E "NETSTATE|\[Schlaf\]|ERROR" "$LOG/sleep.log"
```

Ein Netz-Schritt, hier Sammeln (Host im Hintergrund, 4 s warten, dann der Client):

```
COMMON=(--headless --path "$ROOT/godot" -- --no-steam --bot)
"$GODOT" "${COMMON[@]}" --bot-gather --host --quit-after=24 --settings=user://nettest_host.cfg >"$LOG/host.log" 2>&1 &
HOST_PID=$!
sleep 4
"$GODOT" "${COMMON[@]}" --bot-gather --join=127.0.0.1 --quit-after=14 --settings=user://nettest_client.cfg >"$LOG/client.log" 2>&1
wait $HOST_PID
"$PYTHON" tools/test/check_gather.py "$LOG/host.log" "$LOG/client.log"
```

Lesehilfe NETSTATE:

```
NETSTATE role=Host me=1 build=0.1.0+abc123 players=1 1:6.0,32.1,5.2:Name trunks=… inv=wood=3 hostinv=1:wood=3 nodes=1/78 sleep=0/1 fires=1:s0mr danger=1 eco=2/84/candidate tool=hands:hammer,paint_brush,flashlight tower=0:1/11 quest=store_wood:0/6 store=plank=3,wood=10 craft=sawhorse orders=camera_photo/- duty=1/0/0 food=76 time=running/1/06:14/morning
```

`fires`: `<id>:s<stufe>`, `m` = markiert, `r` = gemeldet. `danger`: Gefahrenstufe heute, 1–5. `eco`: Vertrauen/Gutschriften/Rang. `nodes`: geleert/alle. `sleep`: schlafend/alle. `tool`: in der Hand`:`Besitz. `tower`: Stufe`:`erledigte Stellen/alle. `quest`: aktiver Auftrag`:`Fortschritt/Ziel (`done` = alle erledigt). `store`: Lagerbestand. `craft`: aufgestellte Stationen (ohne Kochstelle). `orders`: wartend/geliefert. `duty`: Morgenmeldung/Meldungen/Waldbrände heute. `food`: eigene Sättigung. Leere Listen sind `-`, beim Client unbekannte Werte `?`. Mit dem Fernglas (in Arbeit) kommt `aim=<0|1>:<Sichtfeld>` nach `tool=` dazu. Vollständige Tabelle der Felder: `docs/gdd/12_architecture.md`, Abschnitt «NETSTATE». Endet eine Sitzung vorzeitig, steht `NETSTATE ended reason=…` oder `NETSTATE failed reason=…` im Log.

## Startargumente für Tests und Entwicklung

Alle nach `--`. Gelesen über `CmdArgs` (`godot/src/Core/CmdArgs.cs`). «Debug» = wirkt nur in Debug-Builds (`OS.IsDebugBuild()`), also nicht im Release-Export. Startzustände setzt nur der Host.

**Sitzung und Ablauf**

| Schalter | Wirkung |
|---|---|
| `--solo`, `--host`, `--join=<adresse>` | Direkt ins Spiel: allein, als ENet-Host, als ENet-Client |
| `--lobby-host=<name>`, `--lobby-join`, `--lan` | LAN-Lobby öffnen, erste gefundene Lobby betreten, LAN-Backend erzwingen |
| `--no-steam` | Steam nicht initialisieren (in Tests immer) |
| `--settings=user://x.cfg` | Eigene Einstellungsdatei |
| `--quit-after=<s>` | Nach so vielen Sekunden NETSTATE ausgeben und beenden. Schreibt keinen Spielstand, ausser mit `--save-dir` |
| `--selftest` | Selbsttest statt Spiel |
| `--build-hash=<text>` (Debug) | Fremden Build vortäuschen |
| `--menu-view=<ansicht>` | Hauptmenü in einer bestimmten Ansicht öffnen (für Bilder) |
| `--save-dir=<ordner>`, `--load`, `--no-save` | Spielstand in eigenen Ordner schreiben, beim Start laden, nie schreiben |

**Startzustand (Host)**

| Schalter | Wirkung |
|---|---|
| `--hour=<stunde>` | Startuhrzeit (z. B. `5.6` = 05:36). Wirkt auch im Release |
| `--time-scale=<faktor>` (Debug) | Zeitraffer |
| `--tp=x,y,z,gier` (Debug) | Startpunkt und Blickrichtung des lokalen Spielers |
| `--fire-at=<peilung>,<distanz>` (Debug) | Ein Brand an dieser Stelle |
| `--danger=<1-5>` (Debug) | Gefahrenstufe für alle Tage festsetzen (`FireSystem.UpdateDanger`) |
| `--hunger=<wert>` (Debug) | Startwert der Sättigung jedes Spielers (`SurvivalService.OnPlayerJoined`) |
| `--faint-s=<sekunden>` (Debug) | Schaltet die Ohnmacht ein, auch wenn `survival.faint_enabled` false ist, und setzt die Frist bei Sättigung 0 (statt `survival.zero_to_faint_s`) |
| `--give=<mat>:<n>,…` (Debug) | Material in den Rucksack des Hosts |
| `--give-all=<mat>:<n>,…` (Debug) | Material in den Rucksack jedes Spielers, auch von Nachzüglern |
| `--tools=<id>,…` (Debug) | Zusätzliche Werkzeuge im Besitz (`ToolService`) |
| `--stock=<mat>:<n>,…` (Debug) | Lagerbestand (`Stockpile`) |
| `--sawhorse`, `--workbench` (Debug) | Station steht schon (Schalter = Möbel-Id der Station) |
| `--repaired=<id>,…` (Debug) | Reparaturstellen sind erledigt (Ids aus `tuning.repair.spots`) |
| `--quest=<id>` (Debug) | Sprung zu diesem Auftrag aus `data/quests.json` |
| `--order=<id>,…` (Debug) | Wartende Bestellungen als Startzustand |
| `--delivered=<id>,…` (Debug) | Inhalt der Abwurfkiste |
| `--credits=<n>` (Debug) | Start-Gutschriften |

**Bot** (alle zusätzlich zu `--bot`)

| Schalter | Wirkung |
|---|---|
| `--bot` | Bot steuert den lokalen Spieler: läuft `--bot-walk-s` Sekunden geradeaus und dreht mit `--bot-turn` Grad pro Sekunde (Vorgabe 4 s, 20°/s) |
| `--bot-walk-s=<s>`, `--bot-turn=<grad>` | Laufzeit und Drehung; `0` und `0` = stehen bleiben |
| `--bot-hold-scale=<faktor>` | Haltezeiten kürzen (z. B. `0.2`) |
| `--bot-gather` | Nächste verfügbare Sammelstelle anlaufen und sammeln |
| `--bot-gather-type=<typ>` | Nur Stellen dieses Typs (`fallen_tree`, `boulder`, `fishing_spot` …), auch ohne passendes Werkzeug |
| `--bot-sleep` | Zum Feldbett und hinlegen |
| `--bot-report` | Rauch markieren, zum Feldfunkgerät, melden |
| `--bot-checkin` | Morgenmeldung am Feldfunkgerät |
| `--bot-repair` | Nächste Reparaturstelle bedienen |
| `--bot-store` | Zur Lagerkiste und einlagern (versucht es alle 2 s erneut) |
| `--bot-saw` | Zum Sägebock: aufstellen, dann sägen |
| `--bot-craft=<rezept>` | Zur Station des Rezepts, aufstellen falls nötig, Liste öffnen, Rezept herstellen. Gilt auch für Kochrezepte (`cook_mushroom_pan`, `cook_fish_raw`). Fragt alle 2 s erneut |
| `--bot-order=<id>` | Am Anschlagbrett die Liste öffnen und bestellen. Fragt alle 2 s erneut |
| `--bot-open-drop` | Zur Abwurfkiste und öffnen |
| `--bot-eat=<nahrung>` | Nahrung in der Hotbar wählen und alle `--bot-eat-s` Sekunden (Vorgabe 2) ein Stück essen |
| `--bot-hold=<id>` | Diesen Hotbar-Eintrag in der Hand halten |
| `--bot-aim` | Das Fernglas ans Auge halten (wirkt nur mit einem Fernglas im Besitz) |

**Auskunft**

| Schalter | Wirkung |
|---|---|
| `--list-nodes` | Lage aller Sammelstellen mit Werkzeug ins Log («[Welt] Stelle <index> <typ> x,y,z») |
| `--list-scatter=<schicht>` | Lage und Skala jeder Instanz einer Streu-Schicht mit `collide` ins Log («[Welt] Streuung <schicht> bei x,y,z Skala s»). So findet man einen Testbaum für `forest` |

`README.md` (Abschnitt «Spielen und Testen») führt eine kürzere Liste; sie ist nicht auf diesem Stand.

## Export: `tools/build/export_build.sh`

```
tools/build/export_build.sh
tools/build/export_build.sh --debug
```

Ablauf:

1. Version aus `data/tuning.json` → `meta.version`, Hash = `git rev-parse --short HEAD`. Bei uncommitteten Änderungen wird `-dirty` angehängt.
2. `data/*.json` und `build_hash.txt` nach `godot/data/` kopieren (nur für die Dauer des Exports, steht in `.gitignore`, wird am Ende gelöscht). Im Export liest `GameData` aus `res://data`, im Dev-Lauf direkt aus `<repo>/data`.
3. Godot `--headless --export-release "Windows Desktop"` (bzw. `--export-debug`) nach `builds/<JJJJ-MM-TT>_<HHMM>_v<version>_<hash>/SmokeSpotters.exe`.
4. Enthält das Export-Log `ERROR:`, «completed with warnings» oder `SCRIPT ERROR`, oder fehlt die `.exe`: Ordner wird in `….FEHLGESCHLAGEN` umbenannt, das Log bleibt darin, Exit-Code 1.
5. Sonst: `steam_appid.txt` (480) und `BUILD_INFO.txt` dazu, `builds/latest/` wird durch eine Kopie ersetzt. Letzte Zeile `Build: <ordner>`.

Regeln:

- Alte Builds bleiben liegen. `builds/` steht in `.gitignore`.
- Erst committen, dann exportieren. Ein `-dirty`-Build findet nur Builds mit genau demselben Hash; der Host lehnt andere beim Beitritt ab.
- Nur exakt gleicher Build ist in der Lobby sichtbar und joinbar (Tags `game=smsp`, `build=<version>+<hash>`).
- `--debug` für einen Build mit Dev-Konsole (F1), Debug-HUD und den Test-Argumenten.
- Einziges Preset in `godot/export_presets.cfg` ist «Windows Desktop». Das Skript kennt die Endung für ein Linux-Preset schon, das Preset selbst fehlt noch.
- Den Build prüft kein automatischer Test. Nach grösseren Änderungen `builds/latest/` von Hand bzw. vom User starten lassen (nie ein Fenster ohne Absprache öffnen).

## Stolpersteine

**Tests**

- **Übersetzungen fehlen** (Selbsttest «Text … vorhanden», «… hat einen uebersetzten Namen»): `python tools/data/gen_strings.py`, dann Godot `--headless --import`. Die `.translation`-Dateien sind nicht im Git; nach einem frischen Klon ist der Import immer nötig.
- **Unbekanntes Datenfeld = Ladefehler.** Neue Felder ausserhalb von `tuning.json` brauchen einen Record in `godot/src/Core/Defs.cs`. Fehlermeldung: `data/<datei>.json: …`.
- **Neuer Tuning-Pfad** fällt erst zur Laufzeit auf (`KeyNotFoundException`), darum in `SelfTest.cs` eintragen.
- Der Selbsttest scheitert an **jeder** `ERROR:`-Zeile im Log, auch wenn `SELFTEST OK` dasteht. Die übrigen Schritte werten nur `ERROR:` am Zeilenanfang.
- `tools/balancing/sim.py` endet mit **Exit-Code 1**, wenn ein Ziel verfehlt ist (Zeilen `FAIL …`, im Report «VERFEHLT», am Ende «N Ziel(e) verfehlt»), sonst 0. Der Report wird in beiden Fällen geschrieben.
- `tools/data/lint_data.py` gibt Fehlertexte aus dem Tageslicht- und Phasen-Teil nicht aus (sie zählen aber in «Lint: N Fehler» und im Exit-Code).
- **Nicht zwei Testläufe gleichzeitig** und keine zweite Spielinstanz daneben: fester ENet-Port (`net.enet_port`), eine LAN-Suche pro Rechner. Zwei suchende Instanzen auf demselben Rechner teilen sich den Discovery-Port nicht (die zweite sieht keine Liste).
- Beim ersten Start kann die **Windows-Firewall** nachfragen (LAN-Lobby). Das ist ein Dialog beim User.
- Die meisten Test-Argumente wirken nur in Debug-Builds (`OS.IsDebugBuild()`); im Release-Export sind sie wirkungslos. `--hour` wirkt immer. Liste: Abschnitt «Startargumente für Tests und Entwicklung».
- **Client-Bots fragen wiederholt an.** Ein frisch beigetretener Client kann seine erste Anfrage stellen, bevor der Host seine Lage kennt; der Host lehnt sie dann ab. Die Bots an Werkbank, Kochstelle, Anschlagbrett und Lager fragen darum alle 2 s erneut (Muster in `neues_gameplay_system.md`, Schritt 9).
- **`--quit-after` schreibt keinen Spielstand**, ausser mit `--save-dir`. Schritte, die den Stand des Users nicht berühren dürfen, laufen zusätzlich mit `--no-save`.
- Tests und Bilder benutzen eigene Einstellungsdateien (`user://selftest.cfg`, `nettest_host.cfg`, `nettest_client.cfg`, `capture.cfg`), damit die Einstellungen des Users unberührt bleiben. Zwei Instanzen von Hand: die zweite mit `--lan --settings=user://zweite.cfg`.
- Laufzeit: Allein die `--quit-after`-Zeiten der über 60 Godot-Starts summieren sich auf mehr als 10 Minuten (nicht gemessen). Während der Arbeit an einem System darum `--only=build,<schritt>` benutzen, vor dem Commit den vollen Lauf.
- Die Prüfungen laufen über den eigenen Selbsttest statt GdUnit4 (geplant).

**Fenster**

- Nie Godot oder Blender direkt starten. Blender nur über `tools/blender/run_blender.sh` (`--background` auf dem unsichtbaren Desktop). `capture.sh` weigert sich ausserhalb von Windows ohne `CAPTURE_ALLOW=1`. `hidden_run.py` startet nichts, wenn der unsichtbare Desktop nicht angelegt werden kann (Exit-Code 3).
- Sporadisch: Godot endet bei Nacht-Aufnahmen nach dem Speichern mit «Illegal instruction» (beobachten).

**Welt und Bake**

- `godot/tools/bake_world.gd` ohne Schalter backt nur Ressourcen (`godot/assets/map/*.res`). `--env` (Environment, Materialien) und `--scene` (dazu `KettleRidge.tscn`) sind ohne `--force` ein Vergleichslauf nach `user://bake_preview/` und fassen `res://` nicht an; erst `--force` überschreibt. Das Skript bildet den Handstand vom 21.12.2026 nach (Himmel-Shader, Tiefen-Nebel, `Backdrop`, `Scatter`); spätere Handänderungen müssen dort nachgetragen werden. Ablauf in `ambiente_und_bilder.md` («`evening.tres`»). Noch nie ausgeführt.
- Bildfolgen und Videos: `tools/test/capture_series.sh` (viele Godot-Starts hintereinander, nie parallel zu `run_tests.sh` oder dem Export).
- `tools/world/gen_map_source.py` erzeugt die Quelldaten der fixen Karte neu. **Nur bei Neuanlage**, die Karte ist ein User-Entscheid («komplett fix»).
- Widerspruch zum Bake-Aufruf (mit oder ohne `--headless`): siehe `neues_modell.md`, Schritt 5b.

**Git und CI**

- Git-Autor ist der User (lokale git config). Keine `Co-Authored-By`- oder `Claude-Session`-Zeilen. Commit-Meldungen Deutsch, kurz.
- CI ist **nicht aktiv**: `tools/ci/github_ci.yml` ist eine Vorlage (Lint, Strings aktuell, Sim, C#-Build mit `-warnaserror`). Sie müsste nach `.github/workflows/ci.yml`; dem Git-Token dieser Maschine fehlt der Scope `workflow` (offener User-Entscheid 8 in `NEXT_TODO.md`). Sobald sie läuft, gilt zusätzlich: `godot/locale/strings.csv` muss zum Stand von `gen_strings.py` passen, und Compiler-Warnungen sind Fehler (lokal baut `run_tests.sh` ohne `-warnaserror`).
- Arbeiten mehrere Agenten im selben Ordner: vor `git add` den Status lesen und nur die eigenen Dateien aufnehmen.

**Steam**

- Tests immer `--no-steam`. Steam-Lobbys sind live ungetestet (braucht zwei Accounts, offener User-Entscheid 1).
- AppID 480 nur in `SteamService.AppId` ändern; `steam_appid.txt` legt der Export neben die `.exe`.

## Checkliste vor dem Push

- [ ] Datenänderung: Lint grün, Sim mit Exit-Code 0 (kein `FAIL`), Report dabei
- [ ] Modelländerung: Validator `FAILS 0`, Report dabei
- [ ] Neue Texte: `gen_strings.py` und `--import` gelaufen, `godot/locale/strings.csv` dabei
- [ ] `tools/test/run_tests.sh` endet mit «ALLE TESTS OK» (ganzer Lauf, nicht `--skip-net`)
- [ ] `NEXT_TODO.md` und betroffene GDD-Kapitel nachgeführt
- [ ] Nur eigene Dateien im Commit, Meldung Deutsch, keine Zusatzzeilen
- [ ] Push
- [ ] `tools/build/export_build.sh` meldet `Build: …` (kein `.FEHLGESCHLAGEN`)

## Von Hand spielen, ohne Fenster (`play.sh`)

`tools/test/play.sh <eingabe.txt> <bildordner> [Spielargumente]` startet das Spiel wie `capture.sh` unsichtbar und ohne Ton und spielt eine Eingabefolge ab (`godot/tools/dev_play.gd`): echte Tasten- und Mausereignisse, dazwischen Bilder. Damit prüft man Abläufe so, wie ein Spieler sie erlebt (Zielen, Aufheben, Menü per Maus), nicht nur über Bot-Logs.

Zeilen der Eingabedatei: `wait 1.5`, `down W` / `up W`, `tap E`, `hold X 1.2`, `look 200 -40` (Maus relativ), `move 571 208` + `click left` (Menü), `mdown left` / `mup left`, `wheel up`, `shot name`, `state` (Eingabezustand ins Log). Tasten kurz antippen reicht nicht immer: `tap` hält 0.25 s.

Beispiel (Ast aufheben, Inventar öffnen):

```
wait 4
look 0 120
tap E
shot aufgehoben
tap Tab
wait 0.8
shot inventar
```

`bash tools/test/play.sh eingabe.txt bilder --hour=11 --tp=10.6,32.3,3.2,-90`. Stellen in der Welt: `--list-nodes=all` listet alle Sammelstellen mit Koordinaten. Das Skript gibt die Zeilen `[Sammeln]`, `[Bau]`, `[Reparatur]`, `[Auftrag]`, `[Funk]` aus dem Log aus.
