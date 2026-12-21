"""Exportiert NUR die Vogel-Modelle (assets_birds.py) als .glb nach godot/assets/models/ und schreibt je Modell
Dreieckszahl, Bounding-Box und Materialien ins Log.
Aufruf (ohne Fenster): tools/blender/run_blender.sh tools/blender/export_birds.py [--dry] [--shots=<ordner>]
--dry: nur bauen und pruefen, nichts schreiben.
--shots=<ordner>: Pruefbilder (Workbench) je Modell aus vier Richtungen plus der zusammengesetzte Flugvogel
                  (Koerper + zwei Fluegel, rechts um 180 Grad um die Laengsachse gedreht wie im Spiel) in zwei Schlagstellungen.
Pivot: Sitzvogel an den Fuessen, Flugkoerper und Greifvogel in der Koerpermitte, Fluegel am Ansatz."""
import math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy
from mathutils import Vector, Matrix
import stylekit as sk
import assets_birds as AB

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "godot/assets/models"; OUT.mkdir(parents=True, exist_ok=True)
ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
DRY = "--dry" in ARGS
SHOTS = next((Path(a.split("=", 1)[1]) for a in ARGS if a.startswith("--shots=")), None)
WING_MOUNT = Vector((0.019, 0.0, 0.006))      # wie birds.small.wing_mount_m in data/tuning.json (dort Godot-Achsen: x, hoehe, vor)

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

def shot(obs, path, views, size=640):
    """Rendert die Objekte obs (alle anderen ausgeblendet) aus den Richtungen views = [(Azimut Grad, Hoehe Grad)]."""
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"
    sc.display.shading.show_cavity = True
    sc.render.resolution_x = sc.render.resolution_y = size
    sc.world = sc.world or bpy.data.worlds.new("W"); sc.world.color = (0.62, 0.72, 0.8)
    cam = bpy.data.objects.get("ShotCam") or bpy.data.objects.new("ShotCam", bpy.data.cameras.new("ShotCam"))
    if cam.name not in sc.collection.objects: sc.collection.objects.link(cam)
    sc.camera = cam
    for o in sc.objects:
        if o.type == "MESH": o.hide_render = o not in obs
    bpy.context.view_layer.update()
    bb = [o.matrix_world @ Vector(c) for o in obs for c in o.bound_box]
    mn = Vector((min(c.x for c in bb), min(c.y for c in bb), min(c.z for c in bb)))
    mx = Vector((max(c.x for c in bb), max(c.y for c in bb), max(c.z for c in bb)))
    ctr = (mn + mx) / 2; rad = max((c - ctr).length for c in bb)
    cam.data.lens = 50; dist = rad / math.tan(math.radians(18)) * 1.05
    cam.data.clip_start = dist * 0.05; cam.data.clip_end = dist * 4
    for i, (az, el) in enumerate(views):
        a, e = math.radians(az), math.radians(el)
        cam.location = ctr + Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e))) * dist
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(path).replace(".png", f"_{i}.png")
        bpy.ops.render.render(write_still=True)

sk.clear_scene()
assets = AB.make_all()
ok = True
print("BIRD-EXPORT ------------------------------------------------------------------")
for name, ob in assets.items():
    tris, mn, mx, mats, nonman = stats(ob)
    if not DRY: export_one(ob, OUT / f"{name}.glb")
    budget = AB.BUDGET[name]
    cx, cy = (mn[0] + mx[0]) / 2, (mn[1] + mx[1]) / 2
    good = tris <= budget and -0.07 < mn[2] < 0.07 and nonman == 0 and all(m.startswith("PAL_") for m in mats)
    ok = ok and good
    print(f"BIRD {name:20s} tris={tris:4d}/{budget:<4d} min=({mn[0]:.3f},{mn[1]:.3f},{mn[2]:.3f}) max=({mx[0]:.3f},{mx[1]:.3f},{mx[2]:.3f}) "
          f"mitte=({cx:.3f},{cy:.3f}) nonmanifold={nonman} mats={','.join(mats)} {'OK' if good else 'FEHLER'}")
print("BIRD-EXPORT", "ALLES OK" if ok else "FEHLER", "(nichts geschrieben, --dry)" if DRY else f"-> {OUT}")

if SHOTS is not None:
    SHOTS.mkdir(parents=True, exist_ok=True)
    around = [(-60, 20), (0, 5), (120, 25), (-90, 80)]          # vorn-links, Seite, hinten-rechts, von oben
    for name, ob in assets.items():
        shot([ob], SHOTS / f"{name}.png", around if "Hawk" not in name else [(-60, 25), (-90, -80), (0, 5), (-90, 80)])
    # Flugvogel zusammengesetzt: linker Fluegel wie gebaut, rechter um 180 Grad um die Laengsachse (Y) gedreht
    body = assets["SM_Fauna_BirdBody"]; wing = assets["SM_Fauna_BirdWing"]
    left = wing.copy(); right = wing.copy()
    for o in (left, right): bpy.context.scene.collection.objects.link(o)
    for k, flap in enumerate((35, -25)):
        f = math.radians(flap)
        # Heben der linken Spitze (+X nach +Z) = Drehung um Y mit negativem Winkel (in Godot: +Winkel um Z)
        left.matrix_world = Matrix.Translation(WING_MOUNT) @ Matrix.Rotation(-f, 4, "Y")
        right.matrix_world = Matrix.Translation(Vector((-WING_MOUNT.x, WING_MOUNT.y, WING_MOUNT.z))) @ Matrix.Rotation(math.pi + f, 4, "Y")
        shot([body, left, right], SHOTS / f"flight_{k}.png", [(-60, 20), (-90, 10), (-90, 80), (120, 25)])
    print("BIRD-SHOTS ->", SHOTS)
if not ok: sys.exit(1)
