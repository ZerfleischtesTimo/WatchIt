"""Exportiert NUR die Weiher-Modelle (assets_pond.py) als .glb nach godot/assets/models/ und schreibt je Modell
Dreieckszahl, Bounding-Box und Materialien ins Log.
Aufruf (ohne Fenster): tools/blender/run_blender.sh tools/blender/export_pond.py [--dry]
--dry: nur bauen und pruefen, nichts schreiben.
Pivot dieser Modelle ist der Wasserspiegel: die Unterkante darf bis WATER_DEPTH unter z = 0 liegen."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import stylekit as sk
from moved import MOVED
import assets_pond as AP

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "godot/assets/models"; OUT.mkdir(parents=True, exist_ok=True)
DRY = "--dry" in sys.argv

def export_one(ob, path):
    for o in bpy.context.scene.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    sk.surf.export_glb(path)

def stats(ob):
    me = ob.data; me.calc_loop_triangles()
    xs, ys, zs = zip(*[tuple(v.co) for v in me.vertices])
    leaf = [sk.surf.surface_of(m.name) in sk.surf.FOLIAGE for m in me.materials]; edges = {}      # Zweig-Karten sind offen
    for p in me.polygons:
        if leaf[p.material_index]: continue
        for k in p.edge_keys: edges[k] = edges.get(k, 0) + 1
    nonman = sum(1 for c in edges.values() if c != 2)
    return len(me.loop_triangles), (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)), [m.name for m in me.materials], nonman

sk.clear_scene()
assets = AP.make_all()
ok = True
print("POND-EXPORT ------------------------------------------------------------------")
for name, ob in assets.items():
    if name in MOVED: continue
    tris, mn, mx, mats, nonman = stats(ob)
    if not DRY: export_one(ob, OUT / f"{name}.glb")
    budget = AP.BUDGET[name]
    cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
    good = tris <= budget and -AP.WATER_DEPTH - 0.01 < mn[2] < 0.03 and nonman == 0 and all(m.startswith("PAL_") for m in mats)
    ok = ok and good
    print(f"POND {name:20s} tris={tris:4d}/{budget:<4d} min=({mn[0]:.2f},{mn[1]:.2f},{mn[2]:.3f}) max=({mx[0]:.2f},{mx[1]:.2f},{mx[2]:.2f}) "
          f"mitte=({cx:.2f},{cy:.2f}) nonmanifold={nonman} mats={','.join(mats)} {'OK' if good else 'FEHLER'}")
print("POND-EXPORT", "ALLES OK" if ok else "FEHLER", "(nichts geschrieben, --dry)" if DRY else f"-> {OUT}")
if not ok: sys.exit(1)
