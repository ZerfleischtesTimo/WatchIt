"""Exportiert NUR die Unterwuchs-Modelle (assets_under.py: Jungtannen, Wiesenblumen, Reisig, bemooster Findling,
Beerenstrauch) als .glb nach godot/assets/models/ und schreibt je Modell Dreieckszahl, Bounding-Box und Materialien ins Log.
Aufruf (ohne Fenster): tools/blender/run_blender.sh tools/blender/export_under.py [--dry]
--dry: nur bauen und pruefen, nichts schreiben.
Geprueft: Tri-Budget, Unterkante (Boden bzw. AU.GROUND), geschlossen, nur PAL_*, hoechstens AU.MAX_MATERIALS Materialien."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import stylekit as sk
import assets_under as AU

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "godot/assets/models"; OUT.mkdir(parents=True, exist_ok=True)
DRY = "--dry" in sys.argv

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
assets = AU.make_all()
ok = True
print("UNDER-EXPORT -----------------------------------------------------------------")
for name, ob in assets.items():
    tris, mn, mx, mats, nonman = stats(ob)
    if not DRY: export_one(ob, OUT / f"{name}.glb")
    budget = AU.BUDGET[name]; lo, hi = AU.GROUND.get(name, (-0.07, 0.03))
    cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
    good = (tris <= budget and lo < mn[2] < hi and nonman == 0 and all(m.startswith("PAL_") for m in mats)
            and len(mats) <= AU.MAX_MATERIALS)
    ok = ok and good
    print(f"UNDER {name:20s} tris={tris:4d}/{budget:<4d} min=({mn[0]:.2f},{mn[1]:.2f},{mn[2]:.3f}) max=({mx[0]:.2f},{mx[1]:.2f},{mx[2]:.2f}) "
          f"mitte=({cx:.2f},{cy:.2f}) nonmanifold={nonman} mats={','.join(mats)} {'OK' if good else 'FEHLER'}")
print("UNDER-EXPORT", "ALLES OK" if ok else "FEHLER", "(nichts geschrieben, --dry)" if DRY else f"-> {OUT}")
if not ok: sys.exit(1)
