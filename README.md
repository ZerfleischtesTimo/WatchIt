# Watch It (temporärer Titel, vorher «Smoke Spotters»)

Gemütliches 3D-Coop-Spiel (1–4 Spieler, First-Person): Ihr repariert einen heruntergekommenen Feuerturm auf einer Kuppe im dichten Tannenwald, richtet ihn nach eurem Geschmack ein und haltet ab Nachmittag Ausschau nach Rauch.

- **Engine:** Godot 4.8 .NET (C#, .NET 10) · **Steam:** GodotSteam, AppID 480 (Spacewar) bis zur eigenen App
- **Design:** `docs/gdd/00_index.md` (Kapitel 00–14)
- **Daten (Single Source of Truth):** `data/*.json`
- **Stand & nächste Schritte:** `NEXT_TODO.md`

## Projekt öffnen
1. Godot **4.8 .NET** und das **.NET 10 SDK** installieren (für die Szenen allein reicht auch die Standard-Edition).
2. `godot/project.godot` öffnen → Hauptszene `scenes/ui/MainMenu.tscn`, Spiel `scenes/game/Game.tscn`, Welt `scenes/world/KettleRidge.tscn`.
3. Die Welt ist **fix und im Editor bearbeitbar**. Die gebackenen Ressourcen liegen in `godot/assets/map/`.

## Spielen und Testen
- Im Menü: **Spielen** → Solo starten, Lobby erstellen oder eine Lobby aus der Liste anklicken. Mit laufendem Steam sind es Steam-Lobbys (AppID 480), sonst LAN-Lobbys.
- Im Spiel: WASD, Maus, Leertaste, Shift (Sprint), **Esc** Pausenmenü, **F1** Dev-Konsole (`help`), **F5** Daten neu laden.
- Startargumente (nach `--`): `--solo`, `--host`, `--join=127.0.0.1`, `--lobby-host=Name`, `--lobby-join`, `--lan`, `--no-steam`, `--bot`, `--bot-gather`, `--bot-sleep`, `--bot-report`, `--fire-at=45,400`, `--time-scale=60`, `--hour=21`, `--tp=x,y,z,gier`, `--quit-after=10`, `--settings=user://x.cfg`.
- Zwei Instanzen auf einem Rechner: zweite Instanz mit `--lan --settings=user://zweite.cfg` starten.

## Werkzeuge

| Befehl | Zweck |
|---|---|
| `python3 tools/data/lint_data.py` | Daten prüfen (Pflichtfelder, Referenzen) |
| `python3 tools/data/gen_strings.py` | `godot/locale/strings.csv` aus Daten-Labels erzeugen |
| `python3 tools/balancing/sim.py --runs 300` | Balancing-Simulation → `docs/balancing/sim_report.md` |
| `python3 tools/blender/build_style_scene.py` | Stil-Assets bauen, exportieren (.blend/.glb), Stil-Szene rendern (braucht `pip install bpy`) |
| `python3 tools/blender/validate_models.py` | Modell-Validator T1–T7/S1–S2 + Turntables → `art/style_scene/validation/` |
| `python3 tools/ui/ui_style_sample.py` | UI-Stilprobe → `art/ui/ui_style_sample.png` |
| `python3 tools/world/gen_map_source.py` | Quelldaten der fixen Karte (nur bei Neuanlage!) |
| `godot --path godot --script res://tools/bake_world.gd` | Gelände/Weg/Wald-Ressourcen backen (Szene bleibt unberührt; `--scene` baut sie neu, `--env` schreibt Licht/Materialien neu) |
| `python3 tools/blender/export_godot_assets.py` | Modelle + Turm-Zustände als .glb nach `godot/assets/models/` |
| `tools/build/export_build.sh [--debug]` | Build exportieren nach `builds/<Datum>_<Zeit>_v<Version>_<Hash>/` und `builds/latest/` |
| `tools/test/run_tests.sh [--skip-net]` | Alle automatischen Prüfungen, headless: Lint, C#-Build, Selbsttest, Turm- und Wald-Kollision, Sammeln, Schlafen, Brände, Lobby- und Netztest mit 2 Instanzen |
| `tools/test/capture.sh <szene> <png> [args]` | Screenshot aus der Engine, **ohne sichtbares Fenster**: Godot läuft über `tools/test/hidden_run.py` auf einem eigenen, unsichtbaren Windows-Desktop. Beispiel: `tools/test/capture.sh res://scenes/game/Game.tscn out.png --frames=40 --solo --bot --hour=15` |

Die Shell-Skripte laufen unter Git Bash (Windows) und Linux. Godot wird über `tools/test/godot_env.sh` gefunden (oder `GODOT=<pfad>` setzen).
