"""Exportiert NUR die Natur-Kleinmodelle (assets_nature.py) als .glb nach godot/assets/models/ und schreibt je Modell
Dreieckszahl, Bounding-Box und Materialien ins Log.
Aufruf (ohne Fenster): blender --background --python tools/blender/export_nature.py   (ueber tools/test/hidden_run.py)
Aufruf: bash tools/blender/run_blender.sh tools/blender/export_nature.py [--only=Stump,Fern]
--only=<Text,Text>: nur Modelle schreiben, deren Name einen der Texte enthaelt (gebaut und geprueft werden alle).
Optional: Umgebungsvariable NATURE_PREVIEW=<Ordner> rendert Vorschaubilder (Workbench) dorthin."""
import math, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector
import stylekit as sk
import assets_nature as AN

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "godot/assets/models"; OUT.mkdir(parents=True, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ONLY = [t for t in next((a.split("=", 1)[1] for a in ARGS if a.startswith("--only=")), "").split(",") if t]

def export_one(ob, path):
    for o in bpy.context.scene.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=str(path), use_selection=True, export_format="GLB", export_yup=True, export_apply=True)

def stats(ob):
    me = ob.data; me.calc_loop_triangles()
    xs, ys, zs = zip(*[tuple(v.co) for v in me.vertices])
    bm_edges = {}
    for p in me.polygons:
        for k in p.edge_keys: bm_edges[k] = bm_edges.get(k, 0) + 1
    nonman = sum(1 for c in bm_edges.values() if c != 2)
    return len(me.loop_triangles), (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)), [m.name for m in me.materials], nonman

def preview(objs, path, res=(1500, 800), view=(-0.45, -1.0, 0.5)):
    """Stellt die Objekte nebeneinander und rendert sie mit Workbench (ohne Fenster) in eine PNG."""
    sc = bpy.context.scene; x = 0.0; placed = []
    for ob in objs:
        _, mn, mx, _, _ = stats(ob); w = max(mx[0] - mn[0], 0.3)
        ob.location = (x - mn[0], 0, 0); x += w * 1.15; placed.append(ob); ob.hide_render = False
    hmax = max(stats(o)[2][2] for o in objs); cx = x / 2
    cam_d = bpy.data.cameras.new("PrevCam"); cam = bpy.data.objects.new("PrevCam", cam_d); sc.collection.objects.link(cam)
    cam_d.type = "ORTHO"; cam_d.ortho_scale = max(x * 1.05, hmax * 1.25 * res[0] / res[1])
    tgt = Vector((cx, 0, hmax * 0.45)); d = Vector(view).normalized()
    cam.location = tgt + d * 60; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cam_d.clip_end = 200
    sc.camera = cam; sc.render.engine = "BLENDER_WORKBENCH"
    sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_shadows = True; sh.show_cavity = True
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.film_transparent = False; sc.render.filepath = str(path)
    for o in sc.objects:
        if o.type == "MESH": o.hide_render = o not in placed
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam, do_unlink=True)
    for ob in placed: ob.location = (5000, 0, 0); ob.hide_render = True

sk.clear_scene()
assets = AN.make_all()
ok = True
print("NATURE-EXPORT ----------------------------------------------------------------")
for name, ob in assets.items():
    tris, mn, mx, mats, nonman = stats(ob)
    wrote = not ONLY or any(t in name for t in ONLY)
    if wrote: export_one(ob, OUT / f"{name}.glb")
    budget = AN.BUDGET[name]
    cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
    good = tris <= budget and -0.07 < mn[2] < 0.07 and nonman == 0 and all(m.startswith("PAL_") for m in mats)
    ok = ok and good
    print(f"NATURE {name:22s} tris={tris:4d}/{budget:<4d} min=({mn[0]:.2f},{mn[1]:.2f},{mn[2]:.3f}) max=({mx[0]:.2f},{mx[1]:.2f},{mx[2]:.2f}) "
          f"mitte=({cx:.2f},{cy:.2f}) nonmanifold={nonman} mats={','.join(mats)} {'OK' if good else 'FEHLER'}{'' if wrote else ' (nicht geschrieben)'}")
    ob.location = (5000, 0, 0)
print("NATURE-EXPORT", "ALLES OK" if ok else "FEHLER", "->", OUT)

prev = os.environ.get("NATURE_PREVIEW")
if prev:
    try:
        g = lambda *n: [assets[k] for k in n]
        preview(g("SM_Env_FernA", "SM_Env_FernB", "SM_Env_FlowerPatchA", "SM_Env_FlowerPatchB", "SM_Env_FlowerPatchC", "SM_Env_MushroomsA"), Path(prev) / "nature_small.png")
        preview(g("SM_Env_FernA", "SM_Env_FernB"), Path(prev) / "nature_ferns.png", res=(1500, 700))
        preview(g("SM_Env_FernA", "SM_Env_FernB"), Path(prev) / "nature_ferns_eye.png", res=(1500, 900), view=(-0.2, -1.0, 1.1))
        preview(g("SM_Env_StumpA", "SM_Env_LogA"), Path(prev) / "nature_wood.png")
        preview(g("SM_Env_BirchA", "SM_Env_SnagA", "SM_Env_FirFar"), Path(prev) / "nature_trees.png", res=(1300, 1100))
        # Baumarten-Vergleich: die Tanne aus assets_style nur fuers Bild dazustellen (wird hier nicht exportiert)
        import assets_style as AS
        fir = AS.fir("SM_Env_FirA", "A")
        preview([fir] + g("SM_Env_PineA", "SM_Env_OakA", "SM_Env_BirchA"), Path(prev) / "nature_species.png", res=(1600, 1000))
        preview([fir] + g("SM_Env_PineA", "SM_Env_OakA", "SM_Env_BirchA"), Path(prev) / "nature_species_side.png", res=(1600, 900), view=(0.0, -1.0, 0.08))
        print("NATURE-PREVIEW OK")
    except Exception as e:
        print("NATURE-PREVIEW FEHLER:", repr(e))
if not ok: sys.exit(1)
