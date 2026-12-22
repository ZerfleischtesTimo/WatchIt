"""Exportiert NUR Abes Pickup (assets_vehicle.py) als .glb nach godot/assets/models/ und prueft Masse, Pivot, Geschlossenheit und Dreiecke.
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/export_vehicle.py [--dry]
--dry: nur bauen und pruefen, nichts schreiben."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
import stylekit as sk
import assets_vehicle as AV

ROOT = Path(__file__).resolve().parents[2]; OUT = ROOT / "godot/assets/models"
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
BUDGET = {"SM_Veh_Pickup": 30000}
SIZE = {"SM_Veh_Pickup": ((-1.01, -2.56, 0.0), (1.01, 2.56, 1.76))}       # Platz, den der Wagen in der Karte hat

sk.wipe() if hasattr(sk, "wipe") else None
bad = []
for fn in (AV.pickup,):
    ob = fn(); me = ob.data; me.calc_loop_triangles(); tris = len(me.loop_triangles); edges = {}
    for p in me.polygons:
        for k in p.edge_keys: edges[k] = edges.get(k, 0) + 1
    xs, ys, zs = zip(*[tuple(v.co) for v in me.vertices]); lo, hi = SIZE[ob.name]; mn, mx = (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))
    mats = {m.name for m in me.materials}; flags = []
    if tris > BUDGET[ob.name]: flags.append("BUDGET")
    if any(c != 2 for c in edges.values()): flags.append(f"{sum(c != 2 for c in edges.values())} offene Kanten")
    if any(a < b - .005 for a, b in zip(mn, lo)) or any(a > b for a, b in zip(mx, hi)) or mn[2] > .01: flags.append("Masse")
    if not {"PAINT_A", "PAINT_B", "PAL_Glass"} <= mats: flags.append("Material fehlt")
    print(f"VEH {ob.name} tris={tris}/{BUDGET[ob.name]} min=({mn[0]:.3f},{mn[1]:.3f},{mn[2]:.3f}) max=({mx[0]:.3f},{mx[1]:.3f},{mx[2]:.3f}) mats={len(mats)} {'!! ' + ', '.join(flags) if flags else 'OK'}")
    bad += flags
    if "--dry" not in ARGS:
        for o in bpy.context.scene.objects: o.select_set(False)
        ob.select_set(True); bpy.context.view_layer.objects.active = ob; sk.surf.export_glb(OUT / f"{ob.name}.glb")
print("VEH-EXPORT " + ("MIT BEFUND" if bad else "ALLES OK"))
if bad: sys.exit(1)
