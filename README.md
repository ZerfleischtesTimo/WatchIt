# Watch It (temporärer Titel, vorher «Smoke Spotters»)

Gemütliches 3D-Coop-Spiel (1–4 Spieler, First-Person): Ihr repariert einen heruntergekommenen Feuerturm auf einer Kuppe im dichten Tannenwald, richtet ihn nach eurem Geschmack ein und haltet ab Nachmittag Ausschau nach Rauch.

- **Engine:** Godot 4.8 .NET (C#, .NET 10) · **Steam:** GodotSteam, AppID 480 (Spacewar) bis zur eigenen App
- **Design:** `docs/gdd/00_index.md` (Kapitel 00–14)
- **Abläufe (wie gearbeitet wird):** `docs/workflows/README.md` (neues System, neues Modell, Ambiente und Bilder, Test und Release)
- **Social Media:** `docs/marketing/shorts_plan.md` (Ablauf und die ersten zwölf Shorts)
- **Daten (Single Source of Truth):** `data/*.json`
- **Regeln fürs Repo:** `CLAUDE.md`
- **Stand & nächste Schritte:** `NEXT_TODO.md`

## Projekt öffnen
1. Godot **4.8 .NET** und das **.NET 10 SDK** installieren (für die Szenen allein reicht auch die Standard-Edition).
2. `godot/project.godot` öffnen → Hauptszene `scenes/ui/MainMenu.tscn`, Spiel `scenes/game/Game.tscn`, Welt `scenes/world/KettleRidge.tscn`.
3. Die Welt ist **fix und im Editor bearbeitbar**. Die gebackenen Ressourcen liegen in `godot/assets/map/`.

## Spielen und Testen
- Im Menü: **Spielen** → Solo starten, Lobby erstellen oder eine Lobby aus der Liste anklicken. Mit laufendem Steam sind es Steam-Lobbys (AppID 480), sonst LAN-Lobbys.
- Im Spiel: WASD, Maus, Leertaste, Shift (Sprint), **E** halten (sammeln, schlafen ab 20:00 am Feldbett, Brand am Feldfunkgerät melden), **F** oder mittlere Maustaste (Rauch in Blickrichtung markieren), **Esc** Pausenmenü, **F1** Dev-Konsole (`help`, nur Debug-Builds), **F5** Daten neu laden.
- Startargumente (nach `--`), gelesen über `CmdArgs`:
  - Start und Netz: `--solo`, `--host`, `--join=127.0.0.1`, `--lobby-host=Name`, `--lobby-join`, `--lan`, `--no-steam`, `--settings=user://x.cfg`, `--menu-view=play`.
  - Spielstand: `--load` (Stand laden), `--no-save`, `--save-dir=<ordner>` (automatisierte Läufe schreiben nur dorthin).
  - Startzustand: `--hour=21`, `--time-scale=60`, `--tp=x,y,z,gier`, `--give=plank:8,small_parts:4`, `--give-all=…`, `--tools=axe,rod`, `--credits=200`, `--stock=wood:6,plank:4`, `--sawhorse`, `--workbench`, `--repaired=stair_2,stair_3`, `--quest=repair_stair`, `--order=axe,parts_box`, `--delivered=axe`, `--fire-at=45,400`, `--danger=5`, `--hunger=40`, `--cook-ready=mushroom_pan:1`, `--cook-busy=mushroom_pan:600`, `--faint-s=3` (schaltet die Ohnmacht ein und verkürzt die Frist), `--avatar-preview[=axe]` (stellt 3 m vor dem Spieler eine laufende Spielfigur auf, wahlweise mit Werkzeug in der Hand; zum Fotografieren, ohne Netz).
  - Test-Bot: `--bot`, `--bot-walk-s=0`, `--bot-turn=0`, `--bot-gather`, `--bot-gather-type=fishing_spot`, `--bot-hold-scale=0.2`, `--bot-hold=<kennung>`, `--bot-aim`, `--bot-sleep`, `--bot-report`, `--bot-repair`, `--bot-checkin`, `--bot-store`, `--bot-saw`, `--bot-craft=make_axe`, `--bot-order=camera_photo`, `--bot-open-drop`, `--bot-eat=berries`.
  - Ausgabe und Ende: `--selftest`, `--list-nodes`, `--list-scatter=<ebene>`, `--quit-after=10`.
- Zwei Instanzen auf einem Rechner: zweite Instanz mit `--lan --settings=user://zweite.cfg` starten.

## Werkzeuge

| Befehl | Zweck |
|---|---|
| `python3 tools/data/lint_data.py` | Daten prüfen (Pflichtfelder, Referenzen) |
| `python3 tools/data/gen_strings.py` | `godot/locale/strings.csv` aus Daten-Labels erzeugen |
| `python3 tools/balancing/sim.py --runs 300` | Balancing-Simulation → `docs/balancing/sim_report.md` |
| `tools/blender/run_blender.sh <skript.py> [args]` | Startet ein Blender-Skript im Hintergrund ohne Fenster (siehe «Blender (Windows)») |
| `tools/blender/build_style_scene.py` | Stil-Assets bauen, exportieren (.blend/.glb), Stil-Szene rendern. Aufruf über `run_blender.sh` |
| `tools/blender/validate_models.py` | Modell-Validator T1–T7/S1–S2 für die `.glb` in `godot/assets/models/` (+ Turntables) → `art/style_scene/validation/`. Aufruf über `run_blender.sh` |
| `python3 tools/ui/ui_style_sample.py` | UI-Stilprobe → `art/ui/ui_style_sample.png` |
| `python3 tools/world/gen_map_source.py` | Quelldaten der fixen Karte (nur bei Neuanlage!) |
| `godot --path godot --script res://tools/bake_world.gd` | Gelände/Weg/Wald-Ressourcen backen (Szene bleibt unberührt; `--scene` baut sie neu, `--env` schreibt Licht/Materialien neu) |
| `tools/blender/export_godot_assets.py` | Modelle + Turm-Zustände als .glb nach `godot/assets/models/`. Aufruf über `run_blender.sh` |
| `tools/blender/export_nature.py` | Natur-Kleinmodelle (Farn, Blumen, Pilze, Stumpf, Stamm, Birke, Fern-Tanne) als .glb, mit Prüfung im Log |
| `tools/blender/export_camp.py` | Lager-Requisiten und Sammelstellen (Lampe, Feldbett, Funkgerät, Lagerfeuer, …) als .glb, mit Prüfung im Log |
| `tools/build/export_build.sh [--debug]` | Build exportieren nach `builds/<Datum>_<Zeit>_v<Version>_<Hash>/` und `builds/latest/` |
| `tools/test/run_tests.sh [--skip-net]` | Alle automatischen Prüfungen, headless: Lint, C#-Build, Selbsttest, Turm- und Wald-Kollision, Sammeln, Schlafen, Brände, Lobby- und Netztest mit 2 Instanzen |
| `tools/test/capture.sh <szene> <png> [args]` | Screenshot aus der Engine, **ohne sichtbares Fenster**: Godot läuft über `tools/test/hidden_run.py` auf einem eigenen, unsichtbaren Windows-Desktop. Beispiel: `tools/test/capture.sh res://scenes/game/Game.tscn out.png --frames=40 --solo --bot --hour=15` |

Die Shell-Skripte laufen unter Git Bash (Windows) und Linux. Godot wird über `tools/test/godot_env.sh` gefunden (oder `GODOT=<pfad>` setzen).

## Blender (Windows)

Auf dem Windows-Rechner ist Blender 5.2 installiert (`C:\Program Files\Blender Foundation\Blender 5.2\blender.exe`); das Python-Modul `bpy` per pip ist dort nicht eingerichtet. Die Blender-Skripte laufen darum immer als `blender.exe --background --python <skript>` und über `tools/test/hidden_run.py`, damit nie ein Fenster erscheint. Das erledigt `tools/blender/run_blender.sh`: Es schreibt eine Batch-Datei in einen Temp-Ordner, startet sie auf dem unsichtbaren Desktop, gibt danach das Log aus und reicht den Exit-Code durch.

```
tools/blender/run_blender.sh tools/blender/export_godot_assets.py
tools/blender/run_blender.sh tools/blender/export_nature.py
tools/blender/run_blender.sh tools/blender/export_camp.py
tools/blender/run_blender.sh tools/blender/validate_models.py --no-turntable
```

Anderer Blender-Pfad: `BLENDER=<pfad>` setzen, längere Läufe: `BLENDER_TIMEOUT=<sekunden>`. Danach die neuen Modelle mit Godot headless importieren (`--import`). Der ganze Ablauf mit Prüfschritten steht in `docs/workflows/neues_modell.md`. Unter Linux liefen frühere Sessions mit `pip install bpy` und `python3 tools/blender/<skript>.py`.

**Nie Godot oder Blender mit sichtbarem Fenster starten** (Tests, Import, Export: `--headless`; Bilder: `capture.sh`).
