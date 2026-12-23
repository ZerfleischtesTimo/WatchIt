# 12 · Architektur

**Engine:** Godot **4.8** stable (.NET-Edition, seit 10.12.2026), Renderer Forward+. **C#** mit **.NET 10** (Pflicht ab Godot 4.8), C# 14, `<Nullable>enable</Nullable>`.

## Ordner (Ist-Stand 21.12.2026, M0 und der Kern-Loop aus `docs/plan_kernloop.md`)

```
godot/
  project.godot  SmokeSpotters.csproj  SmokeSpotters.sln  export_presets.cfg
  addons/godotsteam/            GodotSteam GDExtension 4.24 (win64, linux64)
  locale/strings.csv            generiert aus data/ + locale/strings_manual.csv
  data/                         nur waehrend des Exports (Kopie von ../data + build_hash.txt), nicht im Git
  src/
    Core/     GameDb.cs (Lader, ohne Godot)  Defs.cs (Records)  Tuning.cs  GameData.cs (Autoload)
              Settings.cs (Autoload)  InputSetup.cs  BuildInfo.cs  CmdArgs.cs  TimeService.cs (Autoload)
              DutyService.cs (Tagesdienst, Morgenmeldung, Ansagen, Tagesbilanz)  QuestService.cs (Aufträge aus quests.json, Regeln in QuestRules)
    Net/      INetworkTransport.cs  EnetTransport.cs  NetSession.cs (Autoload)
    Net/Lobby/ ILobbyBackend.cs  LobbyService.cs (Autoload)  SteamLobbyBackend.cs  LanLobbyBackend.cs
    Steam/    SteamService.cs (Autoload)
    World/    GameWorld.cs  TowerCollision.cs  ForestCollision.cs (Stamm-Pool um den lokalen Spieler, Felsen fest)  ResourceNodes.cs + ResourceNode.cs (Sammelstellen, feste Lage, Zustand vom Host)  TerrainSampler.cs (Höhe aus der Höhenkarte)  SleepService.cs + Bed.cs (Schlafen, Zeitraffer wenn alle schlafen)  DayLight.cs (Sonne/Himmel/Dunst nach data/daylight.json, baut Kabinenlampe und Glühwürmchen)  Backdrop.cs (ferne Bergketten)  Scatter.cs (Fern-Tannen, Bodenbewuchs und Einzelbäume als MultiMesh; Schichten mit `collide` melden ihre Stämme bei ForestCollision an)  VegetationTint.cs (Farbfaktor je Instanz für die gebackenen Wald-MultiMeshes)  ModelLib.cs (Modell aus assets/models, sonst Platzhalter-Quader)  Camp.cs (Lagerplatz: Feuerstelle, Sitzstämme)  Pond.cs (Weiher: Wasserfläche, Uferbewuchs, freigeräumter Kreis)  Wind.cs (statisch: Wind-Material für Modelle aus `wind.models`)
    Player/   PlayerController.cs  Interactor.cs (Blickstrahl, Halten)  IInteractable.cs  IToolUser.cs (Stelle braucht ein Arbeitswerkzeug)
              SurvivalService.cs (Hunger je Spieler, Essen aus der Hand)  SurvivalService.Faint.cs (Ohnmacht, per Daten abgeschaltet)
              PlayerController.Binoculars.cs (Fernglas)
    Fires/    FireSystem.cs (Host simuliert, alle zeigen Rauch)  FireSystem.Danger.cs (Gefahrenstufe des Tages: festlegen, verteilen, ansagen)
              FireRules.cs (Formeln)  FireRules.Danger.cs (DangerTable, Wetterfolge, Stufe, Rate je Stufe)
              EconomyService.cs (Vertrauen, Gutschriften, Rang)  Radio.cs (Feldfunkgerät: Brand melden, sonst Morgenmeldung)
    Items/    Inventory.cs (reine Logik)  InventoryService.cs (Host-autoritativ, RPC an den Besitzer)
              ToolService.cs (Besitz der Werkzeuge beim Host, Hotbar, Modell in der Hand)
              Stockpile.cs + StorageCrate.cs (gemeinsames Lager am Turm)
              OrderService.cs + NoticeBoard.cs + DropCrate.cs (Bestellen am Anschlagbrett, Lieferung als Abwurfkiste)
    Build/    TowerRepair.cs + RepairSpot.cs + TowerRules.cs (feste Reparaturstellen, Turmstufe)
              CraftService.cs + CraftService.Cooking.cs + CookSpot.cs (nur noch Kochen: Rezepte, Kochzeit, Zustand der Kochstelle)  CozyService.cs (Gemütlichkeit der Station)  BuildService.Replace.cs (Aufwerten vor Ort)  BuildService.Yard.cs + BuiltPiece.Yard.cs (Platz und Wege, Zäune, Garten)
    Save/     SaveService.cs  SaveData.cs  QuestSave.cs  OrdersSave.cs
    Audio/    AudioService.cs
    UI/       MainMenu.cs  PauseMenu.cs  DebugHud.cs (vorläufiges HUD, Teile: .Binoculars .Craft .Danger .Duty .Faint .Orders .Quests .Survival)
    Debug/    DevConsole.cs (Autoload)  SelfTest.cs (Autoload, Teile: .Binoculars .Cook .Craft .Danger .Duty .Orders .Quests .Survival .Tools)
    geplant:  Story/  Lategame/  (Inhalt siehe Kap. 03-07)
  scenes/     ui/MainMenu.tscn  game/Game.tscn  player/Player.tscn  world/KettleRidge.tscn  tower/  fx/
  tools/      bake_world.gd  dev_capture.gd  (Dev, GDScript)
tools/        test/run_tests.sh  test/capture.sh  test/hidden_run.py (unsichtbarer Windows-Desktop)  test/godot_env.sh
              build/export_build.sh  ci/github_ci.yml (Vorlage)  data/  balancing/  blender/ (run_blender.sh startet Blender ohne Fenster)  ui/  world/
locale/       strings_manual.csv (UI-Texte von Hand)
docs/         gdd/  workflows/ (Abläufe)  plan_kernloop.md  marketing/shorts_plan.md
              balancing/sim_report.md (erzeugt)  balancing/sim_vs_spiel.md (Abweichungen Sim und Spiel)
```

**Daten im Spiel:** Im Editor und im Dev-Lauf liest `GameData` direkt aus `<repo>/data` (Hot-Reload mit F5). Im Export aus `res://data`: `export_build.sh` kopiert die JSONs und den Commit-Hash vor dem Export dorthin. `Defs.cs` ist streng: Ein Feld in den Daten, das kein Record kennt, ist ein Ladefehler.

## Szenen & Assets (Stand v0.2, im Editor öffnenbar)

```
godot/
  project.godot                      Godot 4.8, Forward+, Main Scene = scenes/ui/MainMenu.tscn
  scenes/ui/MainMenu.tscn            Welt + ausgebauter Turm + Menü-UI (Kamerafahrten, Lobby-Liste)
  scenes/game/Game.tscn              Spielszene: World, VegetationTint, Pond, DayLight, ForestCollision, Inventory, Tools, ResourceNodes, Sleep,
                                     Camp, Economy, Fires, Repair, Storage, Craft, Audio, Duty, Survival, Orders, Quests, Save,
                                     Players, Spawner (MultiplayerSpawner), Hud, PauseMenu
  scenes/player/Player.tscn          CharacterBody3D, Kamera, MultiplayerSynchronizer
  scenes/world/KettleRidge.tscn      die fixe Welt (Quelle der Wahrheit), enthält auch die Knoten Backdrop und Scatter
  scenes/tower/Tower_Ruin.tscn       Turm heruntergekommen (Start), Kollision per TowerCollision.cs
  scenes/tower/Tower_Restored.tscn   Turm ausgebaut (Zielbild)
  scenes/fx/Smoke_Stage0..3_*.tscn   Rauch je Brandstufe;  SmokeTest.tscn = Prüfszene
  assets/models/*.glb                aus tools/blender/export_all.sh (export_godot_assets, export_build, export_cozy, export_tools,
                                     export_trees, export_pond, export_birds, export_character, export_vehicle)
  assets/map/                        Quelldaten + gebackene Ressourcen (Terrain, Weg, Wald, Kollision)
  assets/shaders/                    terrain, terrain_far, road, smoke_plume, sky_stylized, backdrop, fire_flame,
                                     pond_water, vegetation_wind
  assets/env/                        evening.tres (Licht/Dunst/Himmel), Materialien, theme_main.tres
  tools/bake_world.gd                Bake-Werkzeug (Dev, GDScript)
  tools/dev_capture.gd               Autoload: Screenshot-Aufnahme per Kommandozeile (Dev)
```
Dev-Werkzeuge sind bewusst GDScript (laufen auch mit der Standard-Edition und headless). Spielcode bleibt C#.

**Ambiente:** `DayLight` (Knoten in `Game.tscn`) führt aus `data/daylight.json` Sonne, Tiefen-Nebel, den Himmel-Shader (`assets/shaders/sky_stylized.gdshader`: Verlauf, Wolken, Gestirn, Sterne) und die fernen Bergketten (`World/Backdrop`, erzeugt die Ringe beim Start, Shader `backdrop.gdshader`) nach. Es baut ausserdem die Kabinenlampe (Petrollampe, `daylight.lamp`) und die Glühwürmchen (`daylight.fireflies`) und schaltet beide nach der Uhrzeit. Für unbeleuchtete Effekte (Rauch) setzt es die globalen Shader-Werte `day_tint`, `day_haze` und `day_sun_dir` (`project.godot → shader_globals`). `DayLight` arbeitet auf einer Kopie des Environments. Im Menü gelten die festen Werte aus `evening.tres` und die Stützstelle `backdrop.default_hour`.

**Streuung:** `World/Scatter` (Knoten in `KettleRidge.tscn`) baut beim Start MultiMesh-Felder aus den Schichten in `tuning.json → scatter.layers`. Heute 20 Schichten in dieser Reihenfolge: `fir_far`, `fern`, `flowers`, `mushrooms`, `stump`, `log`, `birch`, `snag`, `forest_grass`, `pebbles`, `meadow_grass`, `pine`, `oak`, dann der Unterwuchs `fir_young`, `fir_young_edge`, `wildflowers`, `forest_flowers`, `branch_pile`, `moss_rock`, `berry_bush` (Jungtannen, Blumen, Reisig, bemooste Findlinge, Beerensträucher als Dekor; alle ohne Kollision). Bodenart aus der Splat-Karte, fester Startwert (auf jedem Rechner gleich). Fehlt ein Modell, entfällt die Schicht. `scatter.clearings` hält Kreise um Lagerfeuer, Feldbett, Funkgerät, Lager, Anschlagbrett und Abwurfstelle frei; auf gebauten Wegen und tiefen Böden verschwinden Büschel und Blumen (`Scatter.Build.cs`, `BuildService.CoversGround`); im Kreis `pond.clear_radius_m` um den Weiher streut nichts (`Pond.InClear`).

- **Waldboden (23.12.2026):** `blueberry`, `moss_bed`, `litter` am Ende der Liste, `fern` dichter. `patch_m`/`patch_share` lassen eine Schicht in Flecken wachsen (Rauschen, auf jedem Rechner gleich).
- **Startwert je Schicht** = `scatter.seed + Index × 7919`. Eine neue Schicht gehört darum **ans Ende** der Liste: Jede Schicht davor behält ihren Index und damit ihre Lage; eine eingeschobene Schicht würde alle folgenden neu würfeln (auch die Test-Kiefer im Schritt `forest`).
- **Kollision:** Schichten mit `collide: [Radius, Höhe]` (`stump`, `birch`, `snag`, `pine`, `oak`) melden jeden Stamm über `ForestCollision.AddTrunk` an. Er wird wie die Tannen nur in der Nähe des lokalen Spielers fest (Zylinder aus dem Pool) und hält `scatter.node_clear_m` Abstand zu Sammelstellen. `log` (liegende Stämme) und der Kleinbewuchs haben keine Kollision.
- Dev-Schalter `--list-scatter=<schicht>` gibt die Lage jeder Instanz einer Streuschicht aus (so wurde die Test-Kiefer gefunden).

**Wald-Färbung:** `World/VegetationTint` (Knoten in `Game.tscn`) gibt den gebackenen Wald-MultiMeshes je Instanz einen Farbfaktor (`tuning.json → tint`): grosse kühle und warme Flecken aus Rauschen (`tint.patch_m`, `tint.seed`) plus Streuung je Baum (`tint.per_tree`). Rein aus der Lage gerechnet, auf allen Peers gleich. Über `tint.models` nimmt der Wald beim Start das aktuelle Mesh aus der `.glb`, ohne Neubacken.

**Weiher:** `World/Pond` (Knoten `Pond` in `Game.tscn`, Werte `tuning.json → pond`) legt eine flache Wasserfläche (`pond.size_m`, Shader `pond_water.gdshader`) auf festem Pegel in die Mulde der Strassenkehre bei `pond.center_xz`; Pegel = Geländehöhe bei `pond.deepest_xz` + `pond.depth_m`, das Gelände schneidet das Ufer. Im Kreis `pond.clear_radius_m` entfallen die Tannen (Bild in `VegetationTint`, Kollision in `ForestCollision`) und die Streuung. Schilf, Seerosen und Ufersteine stehen mit festen Standorten in `pond.props`. Reine Darstellung: keine Kollision, kein Schwimmen, nur im Spiel (nicht im Menü). Die Angelstelle am Ufer ist eine Sammelstelle mit festem Standort (`interact.node_fixed.fishing_spot`, gesetzt von `ResourceNodes` nach den gewürfelten Stellen, damit deren Nummern gleich bleiben).

**Wind:** `World/Wind` (statische Klasse, kein Knoten; Werte `tuning.json → wind`) ersetzt bei Modellen aus `wind.models` (Modellname → Auslenkung der Spitze in Metern) das Palettenmaterial durch den Shader `vegetation_wind.gdshader` mit gleicher Farbe. Aufrufer: `VegetationTint` (gebackener Wald), `Scatter` (Streu-Schichten), `Pond` (Schilf). Reine Darstellung, ohne Netz-Abgleich; headless und mit `wind.enabled` false bleibt das Mesh unverändert.

**Platzhalter und Modelle:** `ModelLib.Visual(model, …)` liefert das Modell aus `assets/models/<Name>.glb`, sonst einen farbigen Quader. So laufen Sammelstellen, Feldbett und Feldfunkgerät; die Modellnamen stehen in `tuning.json` (`interact.node_placeholder`, `sleep.start_cot_model`, `report.field_radio_model`).

**Screenshots aus der Engine:** `tools/test/capture.sh res://scenes/game/Game.tscn out.png --frames=40 [--solo --bot --hour=15 --tp=x,y,z,gier]`. Godot läuft dabei über `tools/test/hidden_run.py` auf einem eigenen Windows-Desktop (`CreateDesktop`): Fenster dieses Prozesses erscheinen weder auf dem Bildschirm noch in der Taskleiste und können keinen Fokus nehmen, der Vulkan-Renderer arbeitet normal.

## Autoloads (Reihenfolge wie in project.godot)

| Autoload | Stand | Aufgabe |
|---|---|---|
| `GameData` | fertig | Lädt alle `data/*.json`, typisiert in Records (`GameData.Db`), `GameData.Tuning` mit Punkt-Pfaden, Hot-Reload (F5, Event `Reloaded`). |
| `Settings` | fertig | `user://settings.cfg`, Standard-Tastenbelegung (`InputSetup`). Rebinding-Menü offen. |
| `SteamService` | fertig | Init (AppId 480), Callbacks pumpen, Persona. Ohne Steam: `IsReady = false`, LAN-Lobbys. |
| `NetSession` | fertig | Solo/Host/Client, Build-Handshake, Spielerliste, Sitzungsende zurück ins Menü. Nachzügler: Beim Signal `PlayerJoined` schickt jeder Dienst seinen Stand selbst (Zeit, Brände und Gefahrenstufe, Vertrauen/Gutschriften, geleerte Sammelstellen, Schlafende, Werkzeuge, Turm, Lager, Stationen, Bestellungen, Auftrag, Tageszähler, Sättigung). Der Snapshot nach Savegame-Schema (Kap. 09) ist noch nicht umgesetzt. |
| `LobbyService` | fertig | Lobby-Liste, Erstellen, Beitreten über `ILobbyBackend` (Steam oder LAN). |
| `TimeService` | fertig | Spielzeit (Host zählt, Sync alle `net.time_sync_interval_s`), Phasen aus `time.phases`, Events `PhaseChanged`/`DayChanged`, Zeitraffer. Schlafen setzt den Zeitraffer über `World/SleepService` (Szenenknoten, kein Autoload). |
| `DevConsole` | fertig | F1, Befehle (`help`), andere Systeme melden Befehle per `Register` an (z. B. `give`, `inv`). Nur Debug-Builds. |
| `SelfTest` | fertig | `-- --selftest`: Prüfungen headless, Exit-Code. Platzhalter bis GdUnit4. |
| `DevCapture` | fertig | Screenshots per Kommandozeile (GDScript). |
| `EventBus` | geplant | Typisierte C#-Events (Brand gespawnt, gemeldet, Stufe erreicht …), UI hört hier. |
| *Ab hier Szenenknoten in `Game.tscn`, keine Autoloads* | | |
| `SaveService` | erste Fassung | Knoten `Save` in `Game.tscn`. Ein Platz, Host schreibt atomar (Aufwachen, alle 300 s, Verlassen, Fenster zu). Laden über `SaveService.LoadRequested` (Menü) oder `--load`. Offen: mehrere Plätze, Steam Cloud, Migrationen. |
| `TowerRepair` | erste Fassung | Knoten `Repair`. Reparaturstellen aus `tuning.repair.spots`, bezahlt über `Stockpile.TakeCombined` (Rucksack, dann Lager im Umkreis), tauscht Bauteile am Turm und baut die Kollision neu. |
| `ToolService` | erste Fassung | Knoten `Tools`. Host führt den Besitz je Spieler (`Grant`, Startwerkzeuge `start: true`). Arbeitswerkzeuge belegen keinen Platz, der Host rechnet mit dem besten im Besitz (`BestFor`). Hotbar (5 Plätze) aus Handgeräten und Rucksack; was jemand in der Hand hat, veröffentlicht der Spieler selbst (`PlayerController.NetTool`). |
| `Stockpile` | erste Fassung | Knoten `Storage`. Gemeinsamer Lagerbestand (Plätze × Stapel aus `furniture.json`), `TakeCombined` = erst Rucksack, dann Lager. |
| `CraftService` | erste Fassung | Knoten `Craft`. Feste Stationen: Sägebock (`tuning.craft`), Werkbank (`craft.stations`), Kochstelle am Lagerfeuer (`tuning.cook`, steht immer). Rezepte aus `materials.crafting`, Kochrezepte abgeleitet aus `materials.food` (`CookRecipes`). Stationen mit mehreren Rezepten öffnen eine Liste (`DebugHud.Craft.cs`). Event `Crafted` für Aufträge. Kochzeit in `CraftService.Cooking.cs`: Zutaten gehen beim Start weg, das Ergebnis kommt nach `cook.time_s` (Echtsekunden) zum Koch; solange nimmt die Kochstelle nichts Zweites an. Passt es nicht in den Rucksack oder ist der Koch weg, wartet es an der Kochstelle (RPC `ApplyCooking` an alle und an Nachzügler). Die Zeiten der Werkbank-Rezepte wirken nicht. |
| `DutyService` | erste Fassung | Knoten `Duty`. Tageszähler, Tagesdienst beim Tageswechsel, Morgenmeldung, Ansagen, Tagesbilanz per RPC. |
| `SurvivalService` | erste Fassung | Knoten `Survival`. Sättigung je Spieler beim Host, Verbrauch in Spielstunden (wach, Schlaf mit Deckel), Stufen mit Faktoren auf Ausdauer und Tempo, Essen als Anfrage (`EatRequest`). Jeder Spieler bekommt nur den eigenen Stand. Ohnmacht in `SurvivalService.Faint.cs` gebaut (Zähler je Spieler beim Host, Strafe aus `penalties.faint`, Aufwachen am Feldbett per RPC `FaintLocal`), aber mit `survival.faint_enabled` false abgeschaltet; im Debug-Build schaltet `--faint-s=<sekunden>` sie ein und setzt die Frist. |
| `OrderService` | erste Fassung | Knoten `Orders`. Katalog aus `equipment.json`, Bestellung gegen Gutschriften, Lieferung beim Tageswechsel in die Abwurfkiste, vollständiger Stand an alle und an Nachzügler. |
| `QuestService` | erste Fassung | Knoten `Quests`. Feste Reihe aus `quests.json`, ein aktiver Auftrag für die Gruppe. Hört auf die Ereignisse der anderen Dienste (gesammelt, eingelagert, Station, Rezept, Reparatur, Meldung, Morgenmeldung, Schlaf, Werkzeug, Turmstufe), Belohnung über `EconomyService`. |
| `FireSystem` (Teil `Danger`) | erste Fassung | Knoten `Fires`. Gefahrenstufe des Tages beim Tageswechsel aus Tag und `fire.danger_seed`, RPC `DangerState` an alle und an Nachzügler. Nicht im Spielstand. |
| `AudioService` | erste Fassung | Knoten `Audio`. Busse und Quellen per Code, Klänge aus `tools/audio/gen_audio.py`. Unter dem Dummy-Treiber (Tests, Aufnahmen) spielt nichts. |
| `Telemetry` | geplant | Zählt Spielwerte für den Playtest-Abgleich mit der Sim. |

**Dienste als Szenenknoten** (in `Game.tscn`, leben nur während einer Sitzung), in der Reihenfolge der Szene: `VegetationTint`, `Pond`, `DayLight`, `ForestCollision`, `Inventory` (`InventoryService`), `Tools` (`ToolService`), `ResourceNodes`, `Sleep` (`SleepService`), `Camp`, `Economy` (`EconomyService`), `Fires` (`FireSystem`), `Repair` (`TowerRepair`), `Storage` (`Stockpile`), `Craft` (`CraftService`), `Audio` (`AudioService`), `Duty` (`DutyService`), `Survival` (`SurvivalService`), `Orders` (`OrderService`), `Quests` (`QuestService`), `Save` (`SaveService`). Die Knotennamen sind Teil der RPC-Pfade. Zugriff über Knotenpfade bzw. `Current`.

## NETSTATE (Testausgabe)

`GameWorld.ReportAndQuit` gibt nach `--quit-after=<s>` eine Zeile aus; die Tests lesen sie mit regulären Ausdrücken. Felder in dieser Reihenfolge:

| Feld | Quelle | Inhalt |
|---|---|---|
| `role`, `me`, `build`, `players`, `<id>:<x>,<y>,<z>:<name>` | `NetSession`, Spieler | Rolle, eigene Peer-Id, Build, Anzahl und Lage der Spieler |
| `trunks=` | `ForestCollision.ActiveTrunks` | aktive Stamm-Zylinder |
| `inv=` / `hostinv=` | `InventoryService` | eigener Rucksack / alle Rucksäcke beim Host (`?` beim Client) |
| `nodes=` | `ResourceNodes` | geleert/alle |
| `sleep=` | `SleepService` | schlafend/alle |
| `fires=` | `FireSystem.Describe` | `<id>:s<stufe>[m][r]`, Komma-getrennt |
| **`danger=`** | `FireSystem.Danger` | Gefahrenstufe heute, 1–5 (0 = Client hat noch keinen Stand) |
| `eco=` | `EconomyService` | Vertrauen/Gutschriften/Rang |
| `tool=` | `ToolService` | in der Hand `:` Besitz (Komma-getrennt) |
| **`aim=`** | `PlayerController.DescribeAim` | Fernglas: `1` wenn der Spieler durchschaut, dann `:` Sichtfeld in Grad (z. B. `1:19`, `0:75`) |
| `tower=` | `TowerRepair` | Stufe`:`erledigt/alle |
| `quest=` | `QuestService` | `id:fortschritt/ziel`, `done` wenn alle erledigt |
| `store=` | `Stockpile` | Lagerbestand, `-` = leer |
| `craft=` | `CraftService` | aufgestellte Stationen (`sawhorse,workbench`), `-` = keine; die Kochstelle zählt nicht |
| `orders=` | `OrderService` | wartend/geliefert, je Liste oder `-` |
| `duty=` | `DutyService` | Morgenmeldung heute (0/1)/Meldungen heute/Waldbrände heute |
| **`food=`** | `SurvivalService.Describe` | eigene Sättigung, gerundet |
| `time=` | `TimeService` | `running`/Tag/`hh:mm`/Phase |

Neue Felder kommen zwischen `eco=` und `time=`. Welche Muster in `run_tests.sh` an der Reihenfolge hängen, steht in `docs/workflows/neues_gameplay_system.md`, Schritt 9.

## Daten-Records (Auszug)

Stand: Der Auszug zeigt das Zielbild in Kurzform. Im Code (`Core/Defs.cs`) sind die Records mit `required`-Eigenschaften statt Positionsparametern geschrieben. `BuildOp`, `BuildOpKind` und `FireState` gibt es noch nicht; der Zustand eines Brands liegt vorläufig in `FireSystem.Fire` (Id, Position, Stufe, markiert, gemeldet, auf dem Host zusätzlich Alter und Rest-Löschzeit).

```
public sealed record FireStageDef(int Stage, string Id, float DurationS, float SmokeHeightM, Dictionary<string, float> Vis);
public sealed record BuildPartDef(string Id, string Category, string Slot, bool Core,
    Dictionary<string, int> Cost, float PaintM2, UnlockDef? Unlock, string? Fits, string? Opening,
    Dictionary<string, JsonElement>? Effects);
public sealed record UnlockDef(int? TowerStage, int? Rank, string? Catalog, string? Tape);
public sealed record FurnitureDef(string Id, string[] Tags, Vector2 Footprint, Dictionary<string, int> Cost,
    int Comfort, int StorageSlots, string? Function, bool Unique);
public sealed record BuildOp(BuildOpKind Kind, uint PartUid, string PartId, int Level, Vector3I Cell,
    byte Edge, byte Rotation, ushort PaintA, ushort PaintB, ulong RequestedBy);
public enum BuildOpKind : byte { Place, Remove, Repair, Paint, Replace }
public sealed class FireState { public uint Id; public string Ring; public string Sector; public Vector3 Pos;
    public float AgeGmin; public int Stage; public bool Spotted; public ulong? MarkedBy; }
```

## Systeme & Ablauf pro Tick (Host)

Stand: Umgesetzt sind `TimeService`, `FireSystem` (Entstehen, Wachsen, Patrouillenfund, Waldbrand; die Abdeckung rechnet `FireRules.PatrolCoverage` ohne Bonus, die Folge des Waldbrands ist vorerst nur der Vertrauensverlust über `EconomyService`), die Gefahrenstufe (`FireSystem.UpdateDanger` beim Tageswechsel; ein eigenes `WeatherSystem` gibt es nicht, das Tageswetter ist nur ein Zwischenwert in `FireRules.WeatherOf`), `SurvivalService._Process` (Verbrauch in Spielstunden, danach `TickFaint`, das ohne `survival.faint_enabled` nichts tut), `CraftService._Process` (`TickCooking`, Kochzeit in Echtsekunden), die Lieferung beim Tageswechsel (`OrderService`, ohne Helikopter) und die Aufträge (`QuestService`, Event-getrieben). `DutyService` schreibt beim Tageswechsel den Tagesdienst gut. `PatrolSystem` als eigenes System, `DetectionModel`, Rang-Freischaltungen und `EndingSystem` sind geplant.

```
TimeService.Tick(dt) → PhaseChanged?
WeatherSystem (Tageswechsel) → Risk
PatrolSystem.Coverage(h)
FireSystem.Spawn(λ) / Grow(dt × nightMult) / Patrol-Find / Wildfire → Penalties
DetectionModel.UpdateHints(players)   (nur Hinweis-Logik, Entdeckung macht der Spieler)
Survival.Tick(players)
DeliverySystem / Helicopter
QuestSystem / RankSystem / EndingSystem (Event-getrieben)
```

## Savegame-Schema (`user://saves/<slot>/save.json`, `save_version` = 1)

Stand: Erste Fassung umgesetzt (`src/Save/SaveService.cs`, `SaveData.cs`, `QuestSave.cs`, `OrdersSave.cs`). Gespeichert werden heute `world` (Tag, Uhrzeit), `progress` (Vertrauen, Gutschriften, bester Rang), `nodes` (geleerte Stellen mit Tag), `fires` (aktive Brände und Zähler), `tower.repaired`, `storage` (Lagerbestand, aufgestellte Stationen), `quests` (aktiver Auftrag, Fortschritt, erledigte, Zähler), `duty` (Zähler des laufenden Tages, Morgenmeldung), `orders` (Warteliste, ungeöffnete Kiste) und `players` je Spielername (Lage, Blickrichtung, Rucksack, Werkzeuge, Gewähltes, `satiety`). Ältere Stände ohne diese Felder laden mit Vorgaben. Nicht gespeichert: Gefahrenstufe und Wetter (folgen aus Tag und `fire.danger_seed`), die Kochstelle (steht immer; auch ein laufendes oder wartendes Gericht geht beim Beenden verloren), der Zähler der Ohnmacht, Schlafende und Zeitraffer. Der Rest des Schemas unten ist weiter Plan; die Feldnamen im Code weichen stellenweise ab (z. B. `orders` als Objekt mit `pending`, `drop_tools`, `drop_goods`).

```
{
  "save_version": 1, "build": "0.1.0+abc123", "created_utc": "...", "game_code": "smsp",
  "world": { "seed": 1234567890, "difficulty": "normal", "day": 7, "time_gmin": 932.0,
             "weather": "clear", "risk": 3, "weather_plan": ["clear","haze",...], "zone_penalties": [{"sector":"SW","ring":"mid","until_day":9}] },
  "progress": { "trust": 58, "rank": 1, "credits": 214, "tower_stage": 2, "quests": {...},
                "tapes_found": ["tape_01","tape_02"], "endings": [], "stats": {...}, "prestige": 0 },
  "tower": { "parts": [ { "uid": 101, "id": "wall_planks", "level": 3, "cell": [1,0,2], "edge": 1, "rot": 0,
                          "paint": ["PAINT_RANGER_GREEN","PAINT_CREAM"], "stencil": null, "state": "ok|charred", "weathering": 0.4 } ],
             "furniture": [ { "uid": 500, "id": "map_table", "pos": [0.25,9.0,1.5], "rot_deg": 90, "paint": [...] } ],
             "storage": { "500": {"plank": 12} }, "core": {"core_stair_flight": 3} },
  "nodes": { "remaining": {"n_0012": 0, ...}, "respawn": {"n_0007": 9} },
  "fires": [ ...FireState... ], "fire_log": [...],
  "players": { "<steam_id>": { "name": "...", "pos": [...], "inventory": {...}, "tools": [...], "hotbar": [...],
                               "satiety": 62.0, "cosmetics": {...} } },
  "orders": [ {"id":"glass_crate","qty":1,"due_day":9} ],
  "photos": [ {"id": 3, "file": "20261223_101844_3.jpg"} ]   // Bilder in photos/ neben save.json
}
```
- Speichern atomar: in `save.tmp` schreiben, dann `save.json` → `save.bak` umbenennen, `save.tmp` → `save.json`.
- Migrationen: `Migrations/V1_to_V2.cs` usw., verkettet beim Laden.
- Steam Cloud: Ordner `saves/` per Auto-Cloud (Steamworks-Config, erst mit eigener AppID). Bei 480 nur lokal.
- **Snapshot** für Late-Join = gleiches Schema ohne `players[*]` anderer Clients und ohne `fire_log`.

## Performance-Budget (Ziel: GTX 1060 / Steam Deck 1280×800, 60 fps)

| Bereich | Budget |
|---|---|
| Frame CPU | ≤ 10 ms Host (4 Spieler), ≤ 8 ms Client |
| Draw Calls | ≤ 1 500 |
| Bäume | MultiMeshInstance3D pro Chunk (256 m), LOD0 bis 60 m, LOD1 bis 400 m, Impostor bis 3 200 m |
| Bauteile | Gleiche Teile → MultiMesh pro Ebene (bei > 8 Instanzen), Farbe per Instanz-Custom-Data |
| Rauch | max. 3 Brände × 2 000 Partikel (LOD: > 1 500 m → animiertes Billboard) |
| Kameras (Render-to-Texture) | 1 aktiv, 320×180, 10 fps |
| Speicher | ≤ 3 GB RAM, ≤ 2 GB VRAM (Texture-Streaming 4.8 aktiv für UI/Fotos) |
| Savegame | ≤ 1 MB |

## Tests & CI

**Ist-Stand:** `tools/test/run_tests.sh [--skip-net] [--only=<schritt>,…] [--list]` (alles headless, in Tests immer `--no-steam`; muss mit «ALLE TESTS OK» enden). 36 Schritte, je Schritt beschrieben in `docs/workflows/test_und_release.md`:

- Ohne Engine: `lint`, `build`.
- `selftest` (`SelfTest.cs` und Teile): Abschnitte Daten, Tuning, Rucksack, Brände, Streuung, Lager, Reparatur, Lager und Werkplatz, Ton, Speichern, Dienst, Hunger (mit Ohnmacht), Gefahrenstufe, Aufträge, Werkzeuge, Fernglas, Bestellen, Werkbank, Kochen, Einstellungen, Konsole, Szenen.
- Solo mit Bot: `tower`, `forest`, `gather`, `sleep`, `fire`, `report`, `repair`, `store`, `save`, `duty`, `food`, `faint`, `orders`, `craft`, `cook`, `tools`, `binoculars`, `quests`, `danger`. `faint` schaltet die Ohnmacht mit `--faint-s=3` ein und prüft im zweiten Lauf, dass sie ohne den Schalter ausbleibt; `tools` prüft auch die Angelstelle (ohne Rute nichts, mit Rute 1 Fisch).
- Zwei Instanzen (entfallen mit `--skip-net`): `lobby`, `direct`, `net-gather`, `net-sleep`, `net-report`, `net-repair`, `net-store`, `net-food`, `net-order`, `net-craft`, `net-cook`, `net-state`.

**CI:** Vorlage `tools/ci/github_ci.yml` (Lint, Strings aktuell, Sim, C#-Build bei jedem Push). Noch **nicht aktiv**: Sie muss nach `.github/workflows/ci.yml`, was das Git-Token dieser Maschine nicht darf (Scope `workflow` fehlt). Engine-Tests und Export in CI folgen.

**Geplant (GdUnit4, C#):** DetectionModel-Formel vs. Sim-Werte, Patrol-Coverage, Brandwachstum Tag/Nacht, Report-Belohnung, Rang-Schwellen, PlacementRules, Kostenabzug, Paint-Kosten, Save-Roundtrip + Migration. Integration: Skript platziert 20 Teile, spawnt Brand, meldet und vergleicht die Zustände beider Instanzen.

## Build-Export

`tools/build/export_build.sh [--debug]` nach jeder Änderung am Spiel: kopiert `data/*.json` und den Commit-Hash nach `godot/data` (temporär), exportiert nach `builds/<JJJJ-MM-TT>_<HHMM>_v<version>_<hash>/`, legt `steam_appid.txt` (480) + `BUILD_INFO.txt` dazu und aktualisiert `builds/latest/`. Bei Exportfehlern bricht es ab und benennt den Ordner in `….FEHLGESCHLAGEN` um. Uncommittete Änderungen hängen `-dirty` an den Hash (solche Builds finden nur einander). Alte Builds bleiben. `builds/` ist in `.gitignore`.
