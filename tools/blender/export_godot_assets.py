"""Exportiert die Stil-Assets + zusammengesetzte Turm-Zustaende (Ruine/Ausgebaut) als .glb nach godot/assets/models/.
Aufruf: python3 tools/blender/export_godot_assets.py
Umgebungsvariable EXPORT_ONLY: nur das Genannte schreiben, mit Komma getrennt («towers» = beide Turm-Zustaende, sonst Modellnamen,
z. B. EXPORT_ONLY=towers,SM_Env_UtilityPole)."""
import os
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import build_style_scene as B
import stylekit as sk

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "godot/assets/models"; OUT.mkdir(parents=True, exist_ok=True)

def export_sel(objs, path):
    for o in bpy.context.scene.objects: o.select_set(False)
    for o in objs: o.hide_render = False; o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    sk.surf.export_glb(path)

a = B.make_assets(export=False)
import assets_style as AS
g = AS.grass_tuft(); g.location.x += 5000; a[g.name] = g
singles = ["SM_Prop_SupplyCrate", "SM_Env_UtilityPole", "SM_Veh_Pickup"]   # Baeume, Felsen, Buesche, Gras: export_trees.py / export_forest.py
only = [s for s in os.environ.get("EXPORT_ONLY", "").split(",") if s]
for n in [s for s in singles if not only or s in only]:
    ob = a[n]; ob.location.x -= 5000
    export_sel([ob], OUT / f"{n}.glb"); ob.location.x += 5000
for state in (("ruin", "restored") if not only or "towers" in only else ()):
    before = set(bpy.data.objects)
    B.tower(a, state, z0=0.0, with_pole=False)
    objs = [o for o in bpy.data.objects if o not in before]
    export_sel(objs, OUT / f"Tower_{state.capitalize()}.glb")
    for o in objs: bpy.data.objects.remove(o, do_unlink=True)
print("exportiert:", sorted(p.name for p in OUT.glob("*.glb")))
