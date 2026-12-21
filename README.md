# Smoke Spotters (Arbeitstitel)

Gemütliches 3D-Coop-Spiel (1–4 Spieler, First-Person): Ihr repariert einen heruntergekommenen Feuerturm auf einer Kuppe im dichten Tannenwald, richtet ihn nach eurem Geschmack ein und haltet ab Nachmittag Ausschau nach Rauch.

- **Engine:** Godot 4.8 .NET (C#, .NET 10) · **Steam:** GodotSteam, AppID 480 (Spacewar) bis zur eigenen App
- **Design:** `docs/gdd/00_index.md` (Kapitel 00–14)
- **Daten (Single Source of Truth):** `data/*.json`
- **Stand & nächste Schritte:** `NEXT_TODO.md`

## Projekt öffnen
1. Godot **4.8 .NET** installieren (für die Szenen reicht auch die Standard-Edition).
2. `godot/project.godot` öffnen → Hauptszene `scenes/ui/MainMenu.tscn`, Welt `scenes/world/KettleRidge.tscn`.
3. Die Welt ist **fix und im Editor bearbeitbar**. Die gebackenen Ressourcen liegen in `godot/assets/map/`.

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
| `tools/build/export_build.sh` | Godot-Build exportieren nach `builds/` (ab M0) |
