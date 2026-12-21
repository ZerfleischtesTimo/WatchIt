# 12 · Architektur

**Engine:** Godot **4.8** stable (.NET-Edition, seit 10.12.2026), Renderer Forward+. **C#** mit **.NET 10** (Pflicht ab Godot 4.8), C# 14, `<Nullable>enable</Nullable>`.

## Ordner

```
godot/
  project.godot  SmokeSpotters.csproj
  addons/godotsteam/  addons/godotsteam_csharpbindings/  addons/gdUnit4/
  autoload/                       (Autoload-Szenen)
  src/
    Core/        GameData.cs  Tuning.cs  Rng.cs  TimeService.cs  EventBus.cs
    Net/         INetworkTransport.cs  SteamTransport.cs  EnetTransport.cs  NetSession.cs  Snapshot.cs
    Steam/       SteamService.cs  LobbyService.cs  VoiceService.cs
    World/       WorldBuilder.cs  ResourceNode.cs  WeatherSystem.cs  PatrolSystem.cs
    Fire/        FireSystem.cs  Fire.cs  DetectionModel.cs  ReportService.cs
    Build/       BuildGrid.cs  BuildOp.cs  PartInstance.cs  PlacementRules.cs  PaintSystem.cs  FurnitureSystem.cs  TowerStageEvaluator.cs
    Economy/     Economy.cs  Catalog.cs  DeliverySystem.cs  RankSystem.cs  QuestSystem.cs
    Player/      PlayerController.cs  PlayerInventory.cs  Survival.cs  Interactor.cs  Tools/*.cs  Optics.cs
    Story/       TapeSystem.cs  EndingSystem.cs  RadioDirector.cs
    Lategame/    PowerGrid.cs  ForestCamera.cs  SmokeSensor.cs  Drone.cs
    UI/          (Screens, Theme-Helper, HUD)
    Save/        SaveService.cs  SaveSchema.cs  Migrations/*.cs
    Debug/       DevConsole.cs  Telemetry.cs
  scenes/  ui/theme_logbook.tres  assets/(glb, fonts, audio)
  tests/       (GdUnit4)
```

## Szenen & Assets (Stand v0.2, im Editor öffnenbar)

```
godot/
  project.godot                      Godot 4.8, Forward+, Main Scene = scenes/ui/MainMenu.tscn
  scenes/ui/MainMenu.tscn            Welt + ausgebauter Turm + Menü-UI
  scenes/world/KettleRidge.tscn      die fixe Welt (Quelle der Wahrheit)
  scenes/tower/Tower_Ruin.tscn       Turm heruntergekommen (Start)
  scenes/tower/Tower_Restored.tscn   Turm ausgebaut (Zielbild)
  scenes/fx/Smoke_Stage0..3_*.tscn   Rauch je Brandstufe;  SmokeTest.tscn = Prüfszene
  assets/models/*.glb                aus tools/blender/export_godot_assets.py
  assets/map/                        Quelldaten + gebackene Ressourcen (Terrain, Weg, Wald, Kollision)
  assets/shaders/                    terrain, terrain_far, road, smoke_plume
  assets/env/                        evening.tres (Licht/Dunst/Himmel), Materialien, theme_main.tres
  tools/bake_world.gd                Bake-Werkzeug (Dev, GDScript)
  tools/dev_capture.gd               Autoload: Screenshot-Aufnahme per Kommandozeile (Dev)
```
Dev-Werkzeuge sind bewusst GDScript (laufen auch mit der Standard-Edition und headless). Spielcode bleibt C#.

**Screenshots aus der Engine (auch ohne GPU):**
`xvfb-run -a godot --path godot res://scenes/world/KettleRidge.tscn -- --capture=res://scenes/world/KettleRidge.tscn --cams=Cam_Hero,Cam_Game_Road --out=/tmp/{cam}.png --frames=3 --size=1280x720`

## Autoloads

| Autoload | Aufgabe |
|---|---|
| `GameData` | Lädt alle `data/*.json` beim Start (aus `res://data`, im Export eingebettet), typisiert in Records, Hot-Reload `tuning.json` (F5). |
| `SteamService` | Init (AppId 480), Callbacks pumpen, Persona, Overlay. Fällt ohne Steam auf Offline/ENet zurück. |
| `NetSession` | Transport-Wahl, Host/Client-Rolle, RPC-Routing, Late-Join. |
| `TimeService` | Spielzeit (Host-autoritativ), Phasen-Events, Schlaf-Zeitraffer. |
| `EventBus` | Typisierte C#-Events (Brand gespawnt, gemeldet, Stufe erreicht …), UI hört hier. |
| `SaveService` | Laden/Speichern/Autosave/Steam Cloud. |
| `Settings` | `user://settings.cfg`, Input-Rebinding. |
| `Telemetry` | Zählt Spielwerte (Spotting-Zeiten, Waldbrände, Sammelraten) für Playtest-Abgleich mit der Sim. |

## Daten-Records (Auszug)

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

## Tests (GdUnit4, C#) & CI

- **Unit:** DetectionModel-Formel vs. Sim-Werte (gleiche Inputs → gleiche Rate), Patrol-Coverage, Brandwachstum Tag/Nacht, Report-Belohnung, Rang-Schwellen, PlacementRules (Stütze, Fits), Kostenabzug Inventar+Lager, Paint-Kosten, Save-Roundtrip + Migration.
- **Integration (headless):** 2 Instanzen via ENet (`--host`, `--join`), Skript platziert 20 Teile, spawnt Brand, meldet und vergleicht danach die Zustände.
- **Daten:** `tools/data/lint_data.py` in CI, `tools/balancing/sim.py --runs 100` in CI (bricht bei VERFEHLT-Zielen nicht ab, hängt aber den Report als Artefakt an).
- **GitHub Actions:** Godot 4.8 .NET headless Export (Windows + Linux), Tests, Lint, Sim. Tag `v*` → Release mit Builds.

## Build-Export

`tools/build/export_build.sh` nach jeder Änderung am Spiel: exportiert nach `builds/<JJJJ-MM-TT>_<HHMM>_v<version>_<hash>/`, kopiert `steam_appid.txt` (480) + `BUILD_INFO.txt` (Version, Commit, Datum, Godot-Version) und aktualisiert `builds/latest/`. Alte Builds bleiben. `builds/` ist in `.gitignore`.
