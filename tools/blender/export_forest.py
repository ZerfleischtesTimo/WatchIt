"""Exportiert NUR die Wald-Modelle aus assets_style.py (Tannen SM_Env_FirA/B/C, Felsen SM_Env_RockA/B, Strauch SM_Env_BushA)
als .glb nach godot/assets/models/ und schreibt je Modell Dreieckszahl, Bounding-Box und Materialien ins Log.
Gleiche Modelle wie in export_godot_assets.py (dort zusammen mit Turm, Kiste, Pickup); dieses Skript fasst die
Gebaeude- und Requisiten-Dateien nicht an.
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/export_forest.py [--dry] [--only=Fir]
--dry: nur bauen und pruefen, nichts schreiben. --only=<Text>: nur Modelle, deren Name den Text enthaelt.
Geprueft: Tri-Budget (BUDGET unten), Unterkante am Boden, geschlossen, nur PAL_*, Tannen hoechstens FIR_MATS Materialien."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import stylekit as sk
import assets_style as AS

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "godot/assets/models"; OUT.mkdir(parents=True, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRY = "--dry" in ARGS
ONLY = next((a.split("=", 1)[1] for a in ARGS if a.startswith("--only=")), "")

# Tri-Budgets (Obergrenzen) je Modellname; der Validator liest diese Tabelle als Text (validate_models.py, BUDGET_SOURCES).
# Die Tannen stehen rund 45'000-mal im Wald: Obergrenze 900, Ziel 500 bis 800.
BUDGET = {"SM_Env_FirA": 800, "SM_Env_FirB": 900, "SM_Env_FirC": 700, "SM_Env_RockA": 340, "SM_Env_RockB": 340, "SM_Env_BushA": 300}

FIR_MATS = 4          # Tannen: Rinde + drei Nadeltoene. Jedes Material mehr ist eine Flaeche (Zeichenaufruf) mehr je Wald-Kachel.

BUILD = {"SM_Env_FirA": lambda: AS.fir("SM_Env_FirA", "A"), "SM_Env_FirB": lambda: AS.fir("SM_Env_FirB", "B"),
         "SM_Env_FirC": lambda: AS.fir("SM_Env_FirC", "C"), "SM_Env_RockA": lambda: AS.rock("SM_Env_RockA"),
         "SM_Env_RockB": lambda: AS.rock("SM_Env_RockB", seed=8, size=2.4), "SM_Env_BushA": lambda: AS.bush()}

def export_one(ob, path):
    for o in bpy.context.scene.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=str(path), use_selection=True, export_format="GLB", export_yup=True, export_apply=True)

def stats(ob):
    me = ob.data; me.calc_loop_triangles()
    xs, ys, zs = zip(*[tuple(v.co) for v in me.vertices])
    edges = {}
    for p in me.polygons:
        for k in p.edge_keys: edges[k] = edges.get(k, 0) + 1
    nonman = sum(1 for c in edges.values() if c != 2)
    return len(me.loop_triangles), (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)), [m.name for m in me.materials], nonman

sk.clear_scene()
ok = True
print("FOREST-EXPORT ----------------------------------------------------------------")
for name, make in BUILD.items():
    if ONLY and ONLY not in name: continue
    ob = make(); tris, mn, mx, mats, nonman = stats(ob)
    if not DRY: export_one(ob, OUT / f"{name}.glb")
    lo = -AS.TRUNK_SINK - 0.01 if "Fir" in name else -0.07      # Tannen: Stammfuss im Boden (Validator: Pivot-Art «sunk»)
    good = tris <= BUDGET[name] and lo < mn[2] < 0.07 and nonman == 0 and all(m.startswith("PAL_") for m in mats)
    good = good and ("Fir" not in name or len(mats) <= FIR_MATS)
    ok = ok and good
    print(f"FOREST {name:14s} tris={tris:4d}/{BUDGET[name]:<4d} min=({mn[0]:.2f},{mn[1]:.2f},{mn[2]:.3f}) max=({mx[0]:.2f},{mx[1]:.2f},{mx[2]:.2f}) "
          f"nonmanifold={nonman} mats={','.join(mats)} {'OK' if good else 'FEHLER'}")
    ob.location.x += 5000
print("FOREST-EXPORT", "ALLES OK" if ok else "FEHLER", "(nichts geschrieben, --dry)" if DRY else f"-> {OUT}")
if not ok: sys.exit(1)
