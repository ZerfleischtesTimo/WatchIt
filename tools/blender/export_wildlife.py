"""Exportiert die Wildtiere (assets_wildlife.py) als .glb mit starren Teilen nach godot/assets/models/ und prueft Budget, geschlossene Inseln und Unterkante.
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/export_wildlife.py [--dry] [--only=Cat]"""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import stylekit as sk
import assets_wildlife as AW

OUT = Path(__file__).resolve().parents[2] / "godot/assets/models"
DRY = "--dry" in sys.argv; ok = True; ONLY = next((a.split("=", 1)[1] for a in sys.argv if a.startswith("--only=")), "")
for name in AW.MODELS:
    if ONLY not in name: continue
    sk.clear_scene(); root, nodes = AW.build(name); total = 0; lo = 9.0; bad = []
    for part, ob in nodes.items():
        me = ob.data; me.calc_loop_triangles(); total += len(me.loop_triangles); lo = min(lo, min((ob.matrix_world @ v.co).z for v in me.vertices)); edges = {}
        for p in me.polygons:
            for k in p.edge_keys: edges[k] = edges.get(k, 0) + 1
        if any(c != 2 for c in edges.values()) or any(not m.name.startswith("PAL_") for m in me.materials): bad.append(part)
    good = not bad and total <= AW.BUDGET[name] and abs(lo) < .006; ok = ok and good
    print(f"WILD {name} tris={total}/{AW.BUDGET[name]} unterkante={lo:.3f} offen={bad} {'OK' if good else 'FEHLER'}")
    if DRY: continue
    for o in bpy.context.scene.objects: o.select_set(o == root or o in nodes.values())
    bpy.context.view_layer.objects.active = root; sk.surf.export_glb(OUT / f"{name}.glb")
print("WILD-EXPORT", "ALLES OK" if ok else "FEHLER")
if not ok: sys.exit(1)
