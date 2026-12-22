"""Exportiert NUR die Modelle aus assets_deco.py (Sammelstellen Felsbrocken und liegender Stamm, Schilfinsel, Kiesel,
Hexenring) als .glb nach godot/assets/models/ und schreibt je Modell Dreieckszahl, Masse und Materialien ins Log.
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/export_deco.py [--dry] [--only=Boulder,Reed]
--dry: nur bauen und pruefen, nichts schreiben. --only=<Text,Text>: nur Modelle, deren Name einen der Texte enthaelt.
Geprueft je Modell: Tri-Budget (AD.BUDGET), Unterkante (Boden bzw. AD.GROUND), Pivot in der Mitte, geschlossen, Normalen
aussen (Volumen je Insel positiv), nur PAL_*. Ende: «DECO-EXPORT ALLES OK» oder Exit-Code 1."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy, bmesh
import stylekit as sk
import assets_deco as AD

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "godot/assets/models"; OUT.mkdir(parents=True, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRY = "--dry" in ARGS
ONLY = [t for t in next((a.split("=", 1)[1] for a in ARGS if a.startswith("--only=")), "").split(",") if t]

def export_one(ob, path):
    for o in bpy.context.scene.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=str(path), use_selection=True, export_format="GLB", export_yup=True, export_apply=True)

def stats(ob):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    seen = set(); inverted = 0
    for f0 in bm.faces:                                                        # je Insel: Volumen muss positiv sein
        if f0 in seen: continue
        stack = [f0]; seen.add(f0); vol = 0.0
        while stack:
            g = stack.pop()
            vol += sum(g.verts[0].co.dot(g.verts[i].co.cross(g.verts[i + 1].co)) / 6 for i in range(1, len(g.verts) - 1))
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen: seen.add(h); stack.append(h)
        if vol < 1e-12: inverted += 1
    vs = [v.co for v in bm.verts]
    mn = [min(v[i] for v in vs) for i in range(3)]; mx = [max(v[i] for v in vs) for i in range(3)]
    bm.free()
    return tris, mn, mx, [m.name for m in ob.data.materials], open_edges, inverted

sk.clear_scene()
ok = True; done = []
print("DECO-EXPORT ------------------------------------------------------------------")
for name, make in AD.BUILD.items():
    if ONLY and not any(t in name for t in ONLY): continue
    ob = make(); assert ob.name == name, (ob.name, name)
    tris, mn, mx, mats, open_edges, inverted = stats(ob); budget = AD.BUDGET[name]; lo, hi = AD.GROUND.get(name, (-0.07, 0.03))
    if not DRY: export_one(ob, OUT / f"{name}.glb")
    cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
    good = (tris <= budget and lo < mn[2] < hi and abs(cx) < 0.05 and abs(cy) < 0.05 and open_edges == 0 and inverted == 0
            and all(m.startswith("PAL_") for m in mats))
    ok = ok and good; done.append(name)
    print(f"DECO {name:22s} tris={tris:4d}/{budget:<4d} size=({mx[0] - mn[0]:.2f}, {mx[1] - mn[1]:.2f}, {mx[2] - mn[2]:.2f}) zmin={mn[2]:.3f} "
          f"mitte=({cx:.2f},{cy:.2f}) offen={open_edges} innen={inverted} mats={','.join(mats)} {'OK' if good else 'FEHLER'}")
    bpy.data.objects.remove(ob, do_unlink=True)
print("DECO-EXPORT", "ALLES OK" if ok else "FEHLER", f"({len(done)} Modelle)", "(nichts geschrieben, --dry)" if DRY else f"-> {OUT}")
if not ok or not done: sys.exit(1)
