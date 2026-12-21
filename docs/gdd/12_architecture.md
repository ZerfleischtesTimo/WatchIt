# 12 · Architektur

**Engine:** Godot **4.8** stable (.NET-Edition, seit 10.12.2026), Renderer Forward+. **C#** mit **.NET 10** (Pflicht ab Godot 4.8), C# 14, `<Nullable>enable</Nullable>`.

## Ordner (Ist-Stand 21.12.2026, M0 und erste Teile von M1)

```
godot/
  project.godot  SmokeSpotters.csproj  SmokeSpotters.sln  export_presets.cfg
  addons/godotsteam/            GodotSteam GDExtension 4.24 (win64, linux64)
  locale/strings.csv            generiert aus data/ + locale/strings_manual.csv
  data/                         nur waehrend des Exports (Kopie von ../data + build_hash.txt), nicht im Git
  src/
    Core/     GameDb.cs (Lader, ohne Godot)  Defs.cs (Records)  Tuning.cs  GameData.cs (Autoload)
              Settings.cs (Autoload)  InputSetup.cs  BuildInfo.cs  CmdArgs.cs  TimeService.cs (Autoload)
    Net/      INetworkTransport.cs  EnetTransport.cs  NetSession.cs (Autoload)
    Net/Lobby/ ILobbyBackend.cs  LobbyService.cs (Autoload)  SteamLobbyBackend.cs  LanLobbyBackend.cs
    Steam/    SteamService.cs (Autoload)
    World/    GameWorld.cs  TowerCollision.cs  ForestCollision.cs (Stamm-Pool um den lokalen Spieler, Felsen fest)  ResourceNodes.cs + ResourceNode.cs (Sammelstellen, feste Lage, Zustand vom Host)  TerrainSampler.cs (Höhe aus der Höhenkarte)  SleepService.cs + Bed.cs (Schlafen, Zeitraffer wenn alle schlafen)  DayLight.cs (Sonne/Himmel/Dunst nach data/daylight.json, baut Kabinenlampe und Glühwürmchen)  Backdrop.cs (ferne Bergketten)  Scatter.cs (Fern-Tannen und Bodenbewuchs als MultiMesh)  ModelLib.cs (Modell aus assets/models, sonst Platzhalter-Quader)  Camp.cs (Lagerplatz: Feuerstelle, Sitzstämme)
    Player/   PlayerController.cs  Interactor.cs (Blickstrahl, Halten)  IInteractable.cs
    Fires/    FireSystem.cs (Host simuliert, alle zeigen Rauch)  FireRules.cs (Formeln)  EconomyService.cs (Vertrauen, Gutschriften, Rang)  Radio.cs (Feldfunkgerät)
    Items/    Inventory.cs (reine Logik)  InventoryService.cs (Host-autoritativ, RPC an den Besitzer)
    UI/       MainMenu.cs  PauseMenu.cs  DebugHud.cs
    Debug/    DevConsole.cs (Autoload)  SelfTest.cs (Autoload)
    geplant:  Build/  Story/  Lategame/  Save/  (Inhalt siehe Kap. 03-07)
  scenes/     ui/MainMenu.tscn  game/Game.tscn  player/Player.tscn  world/KettleRidge.tscn  tower/  fx/
  tools/      bake_world.gd  dev_capture.gd  (Dev, GDScript)
tools/        test/run_tests.sh  test/capture.sh  test/hidden_run.py (unsichtbarer Windows-Desktop)  test/godot_env.sh
              build/export_build.sh  ci/github_ci.yml (Vorlage)  data/  balancing/  blender/ (run_blender.sh startet Blender ohne Fenster)  ui/  world/
locale/       strings_manual.csv (UI-Texte von Hand)
docs/         gdd/  workflows/ (Abläufe)  marketing/shorts_plan.md  balancing/sim_report.md
```

**Daten im Spiel:** Im Editor und im Dev-Lauf liest `GameData` direkt aus `<repo>/data` (Hot-Reload mit F5). Im Export aus `res://data`: `export_build.sh` kopiert die JSONs und den Commit-Hash vor dem Export dorthin. `Defs.cs` ist streng: Ein Feld in den Daten, das kein Record kennt, ist ein Ladefehler.

## Szenen & Assets (Stand v0.2, im Editor öffnenbar)

```
godot/
  project.godot                      Godot 4.8, Forward+, Main Scene = scenes/ui/MainMenu.tscn
  scenes/ui/MainMenu.tscn            Welt + ausgebauter Turm + Menü-UI (Kamerafahrten, Lobby-Liste)
  scenes/game/Game.tscn              Spielszene: World, DayLight, ForestCollision, Inventory, ResourceNodes, Sleep, Economy, Fires,
                                     Camp, Players, Spawner (MultiplayerSpawner), Hud, PauseMenu
  scenes/player/Player.tscn          CharacterBody3D, Kamera, MultiplayerSynchronizer
  scenes/world/KettleRidge.tscn      die fixe Welt (Quelle der Wahrheit), enthält auch die Knoten Backdrop und Scatter
  scenes/tower/Tower_Ruin.tscn       Turm heruntergekommen (Start), Kollision per TowerCollision.cs
  scenes/tower/Tower_Restored.tscn   Turm ausgebaut (Zielbild)
  scenes/fx/Smoke_Stage0..3_*.tscn   Rauch je Brandstufe;  SmokeTest.tscn = Prüfszene
  assets/models/*.glb                aus tools/blender/export_godot_assets.py, export_nature.py, export_camp.py
  assets/map/                        Quelldaten + gebackene Ressourcen (Terrain, Weg, Wald, Kollision)
  assets/shaders/                    terrain, terrain_far, road, smoke_plume, sky_stylized, backdrop
  assets/env/                        evening.tres (Licht/Dunst/Himmel), Materialien, theme_main.tres
  tools/bake_world.gd                Bake-Werkzeug (Dev, GDScript)
  tools/dev_capture.gd               Autoload: Screenshot-Aufnahme per Kommandozeile (Dev)
```
Dev-Werkzeuge sind bewusst GDScript (laufen auch mit der Standard-Edition und headless). Spielcode bleibt C#.

**Ambiente:** `DayLight` (Knoten in `Game.tscn`) führt aus `data/daylight.json` Sonne, Tiefen-Nebel, den Himmel-Shader (`assets/shaders/sky_stylized.gdshader`: Verlauf, Wolken, Gestirn, Sterne) und die fernen Bergketten (`World/Backdrop`, erzeugt die Ringe beim Start, Shader `backdrop.gdshader`) nach. Es baut ausserdem die Kabinenlampe (Petrollampe, `daylight.lamp`) und die Glühwürmchen (`daylight.fireflies`) und schaltet beide nach der Uhrzeit. Für unbeleuchtete Effekte (Rauch) setzt es die globalen Shader-Werte `day_tint`, `day_haze` und `day_sun_dir` (`project.godot → shader_globals`). `DayLight` arbeitet auf einer Kopie des Environments. Im Menü gelten die festen Werte aus `evening.tres` und die Stützstelle `backdrop.default_hour`.

**Streuung:** `World/Scatter` (Knoten in `KettleRidge.tscn`) baut beim Start MultiMesh-Felder aus den Schichten in `tuning.json → scatter`: Fern-Tannen ausserhalb der Kernkarte, im Kern Farne, Blumen, Pilze, Stümpfe, liegende Stämme, Birken, tote Stämme. Bodenart aus der Splat-Karte, fester Startwert (auf jedem Rechner gleich), keine Kollision. Fehlt ein Modell, entfällt die Schicht.

**Platzhalter und Modelle:** `ModelLib.Visual(model, …)` liefert das Modell aus `assets/models/<Name>.glb`, sonst einen farbigen Quader. So laufen Sammelstellen, Feldbett und Feldfunkgerät; die Modellnamen stehen in `tuning.json` (`interact.node_placeholder`, `sleep.start_cot_model`, `report.field_radio_model`).

**Screenshots aus der Engine:** `tools/test/capture.sh res://scenes/game/Game.tscn out.png --frames=40 [--solo --bot --hour=15 --tp=x,y,z,gier]`. Godot läuft dabei über `tools/test/hidden_run.py` auf einem eigenen Windows-Desktop (`CreateDesktop`): Fenster dieses Prozesses erscheinen weder auf dem Bildschirm noch in der Taskleiste und können keinen Fokus nehmen, der Vulkan-Renderer arbeitet normal.

## Autoloads (Reihenfolge wie in project.godot)

| Autoload | Stand | Aufgabe |
|---|---|---|
| `GameData` | fertig | Lädt alle `data/*.json`, typisiert in Records (`GameData.Db`), `GameData.Tuning` mit Punkt-Pfaden, Hot-Reload (F5, Event `Reloaded`). |
| `Settings` | fertig | `user://settings.cfg`, Standard-Tastenbelegung (`InputSetup`). Rebinding-Menü offen. |
| `SteamService` | fertig | Init (AppId 480), Callbacks pumpen, Persona. Ohne Steam: `IsReady = false`, LAN-Lobbys. |
| `NetSession` | fertig | Solo/Host/Client, Build-Handshake, Spielerliste, Sitzungsende zurück ins Menü. Nachzügler: Beim Signal `PlayerJoined` schickt jeder Dienst seinen Stand selbst (Zeit, Brände, Vertrauen/Gutschriften, geleerte Sammelstellen, Schlafende). Der Snapshot nach Savegame-Schema (Kap. 09) ist noch nicht umgesetzt. |
| `LobbyService` | fertig | Lobby-Liste, Erstellen, Beitreten über `ILobbyBackend` (Steam oder LAN). |
| `TimeService` | fertig | Spielzeit (Host zählt, Sync alle `net.time_sync_interval_s`), Phasen aus `time.phases`, Events `PhaseChanged`/`DayChanged`, Zeitraffer. Schlafen setzt den Zeitraffer über `World/SleepService` (Szenenknoten, kein Autoload). |
| `DevConsole` | fertig | F1, Befehle (`help`), andere Systeme melden Befehle per `Register` an (z. B. `give`, `inv`). Nur Debug-Builds. |
| `SelfTest` | fertig | `-- --selftest`: Prüfungen headless, Exit-Code. Platzhalter bis GdUnit4. |
| `DevCapture` | fertig | Screenshots per Kommandozeile (GDScript). |
| `EventBus` | geplant | Typisierte C#-Events (Brand gespawnt, gemeldet, Stufe erreicht …), UI hört hier. |
| `SaveService` | erste Fassung | Knoten `Save` in `Game.tscn`. Ein Platz, Host schreibt atomar (Aufwachen, alle 300 s, Verlassen, Fenster zu). Laden über `SaveService.LoadRequested` (Menü) oder `--load`. Offen: mehrere Plätze, Steam Cloud, Migrationen. |
| `TowerRepair` | erste Fassung | Knoten `Repair`. Reparaturstellen aus `tuning.repair.spots`, bezahlt über `Stockpile.TakeCombined` (Rucksack, dann Lager im Umkreis), tauscht Bauteile am Turm und baut die Kollision neu. |
| `ToolService` | erste Fassung | Knoten `Tools`. Host führt den Besitz je Spieler; was jemand in der Hand hat, veröffentlicht der Spieler selbst (`PlayerController.NetTool`). Sammelstellen mit Werkzeug prüfen beides auf dem Host. |
| `Stockpile` / `CraftService` | erste Fassung | Knoten `Storage` und `Craft`. Gemeinsamer Lagerbestand (Plätze × Stapel aus `furniture.json`), Sägebock aufstellen und Rezepte aus `materials.crafting`. |
| `DutyService` | erste Fassung | Knoten `Duty`. Tageszähler, Tagesdienst beim Tageswechsel, Morgenmeldung, Ansagen, Tagesbilanz per RPC. |
| `AudioService` | erste Fassung | Knoten `Audio`. Busse und Quellen per Code, Klänge aus `tools/audio/gen_audio.py`. Unter dem Dummy-Treiber (Tests, Aufnahmen) spielt nichts. |
| `Telemetry` | geplant | Zählt Spielwerte für den Playtest-Abgleich mit der Sim. |

**Dienste als Szenenknoten** (in `Game.tscn`, leben nur während einer Sitzung): `Inventory` (`InventoryService`), `ResourceNodes`, `Sleep` (`SleepService`), `Economy` (`EconomyService`), `Fires` (`FireSystem`), `ForestCollision`, `DayLight`, `Camp`. Zugriff über Knotenpfade bzw. `Current` (Inventar, Schlafen, Brände).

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

Stand: Umgesetzt sind `TimeService` und `FireSystem` (Entstehen, Wachsen, Patrouillenfund, Waldbrand; die Abdeckung rechnet `FireRules.PatrolCoverage`, die Folge des Waldbrands ist vorerst nur der Vertrauensverlust über `EconomyService`). Alle anderen Zeilen sind geplant.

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

Stand: Erste Fassung umgesetzt (`src/Save/SaveService.cs`, `SaveData.cs`). Gespeichert werden heute `world` (Tag, Uhrzeit), `progress` (Vertrauen, Gutschriften, bester Rang), `nodes` (geleerte Stellen mit Tag), `fires` (aktive Brände und Zähler), `tower.repaired` und `players` je Spielername (Lage, Rucksack). Der Rest des Schemas unten ist weiter Plan.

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
  "photos": ["photo_0003.jpg"]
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

**Ist-Stand:** `tools/test/run_tests.sh [--skip-net]` (alles headless, in Tests immer `--no-steam`; muss mit «ALLE TESTS OK» enden):
1. Daten-Lint (`lint_data.py`)
2. C#-Build (`dotnet build`)
3. Selbsttest in der Engine (`SelfTest.cs`): Daten-Records und Referenzen, alle vom Code gelesenen Tuning-Pfade, Einstellungen, Konsole, Szenen ladbar
4. Solo-Läufe mit Bot: Turm-Kollision (intakte Treppe hoch und runter, kaputter Lauf sperrt, Kabinenboden trägt); Wald-Kollision (Bot bleibt am Stamm einer Tanne stehen); Sammeln (Bot geht zur nächsten Sammelstelle, schaut hin und sammelt); Schlafen (Bot legt sich ins Feldbett, Tag 2 beginnt); Brand im Zeitraffer bis zum Waldbrand, Tutorial-Brand bleibt auf Stufe 1; Bot markiert und meldet
5. Lobbytest: Instanz A öffnet eine LAN-Lobby, Instanz B findet sie und tritt bei; beide melden Spieler und Positionen (`check_netstate.py`)
6. Direktverbindung `--host` / `--join` und Ablehnung eines fremden Builds
7. Zu zweit über ENet: Sammeln (Client-Rucksack gegen den Stand des Hosts, `check_gather.py`), Schlafen (Zeitraffer erst bei 2/2), Melden (Client markiert und funkt, Belohnung gegen die Formel)

Schritte 5 bis 7 entfallen mit `--skip-net`.

**CI:** Vorlage `tools/ci/github_ci.yml` (Lint, Strings aktuell, Sim, C#-Build bei jedem Push). Noch **nicht aktiv**: Sie muss nach `.github/workflows/ci.yml`, was das Git-Token dieser Maschine nicht darf (Scope `workflow` fehlt). Engine-Tests und Export in CI folgen.

**Geplant (GdUnit4, C#):** DetectionModel-Formel vs. Sim-Werte, Patrol-Coverage, Brandwachstum Tag/Nacht, Report-Belohnung, Rang-Schwellen, PlacementRules, Kostenabzug, Paint-Kosten, Save-Roundtrip + Migration. Integration: Skript platziert 20 Teile, spawnt Brand, meldet und vergleicht die Zustände beider Instanzen.

## Build-Export

`tools/build/export_build.sh [--debug]` nach jeder Änderung am Spiel: kopiert `data/*.json` und den Commit-Hash nach `godot/data` (temporär), exportiert nach `builds/<JJJJ-MM-TT>_<HHMM>_v<version>_<hash>/`, legt `steam_appid.txt` (480) + `BUILD_INFO.txt` dazu und aktualisiert `builds/latest/`. Bei Exportfehlern bricht es ab und benennt den Ordner in `….FEHLGESCHLAGEN` um. Uncommittete Änderungen hängen `-dirty` an den Hash (solche Builds finden nur einander). Alte Builds bleiben. `builds/` ist in `.gitignore`.
