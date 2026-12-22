"""Pruefbilder einzelner Modelle: laedt die ausgelieferten .glb und rendert jedes aus 2 Blickwinkeln auf neutralem Grund.
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/render_review.py --out=art/review/<datum> [--tag=vorher]
                       [--models=SM_Env_FirA,SM_Env_Rock] [--src=godot/assets/models] [--res=640] [--group=Name:Modell+Modell]
                       [--floor=min]
--floor=min: Grund an die Unterkante des Modells legen statt auf z = 0 (Handwerkzeuge mit Pivot am Griff, haengende Lampe:
          sonst steckt der Teil unter dem Pivot im Grund und fehlt im Bild).
--models: Namen oder Namensanfaenge, durch Komma getrennt (Vorgabe: alle SM_Env_* und SM_Res_*).
--group:  zusaetzlich ein Gruppenbild (Modelle nebeneinander im gleichen Massstab), mehrfach moeglich.
Bilder: <out>/<Modell>_<tag>_a.png (Dreiviertel-Ansicht von schraeg oben) und _b.png (Augenhoehe 1.7 m, andere Seite);
bei Baeumen (hoeher als 4 m) zusaetzlich _c.png: Spieler steht nah am Stamm und schaut in die Krone, und _e.png / _f.png:
Stammfuss aus Augenhoehe (1.6 m, 3.5 m Abstand, zwei Seiten; das ist die Sicht im Spiel).
Am Ende eine Zeile je Modell: REVIEW <Name> tris=<n> size=(x, y, z). Blenders Python hat kein Pillow: Kachelbilder macht
danach tools/test/compare.py im System-Python."""
import json, math, sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0, str(Path(__file__).resolve().parent))
import surfacekit

ROOT = Path(__file__).resolve().parents[2]
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = lambda k, d=None: next((a.split("=", 1)[1] for a in args if a.startswith(f"--{k}=")), d)
SRC = ROOT / opt("src", "godot/assets/models"); OUT = ROOT / opt("out", "art/review/tmp"); TAG = opt("tag", "x")
FLOOR_MIN = opt("floor", "") == "min"
RES = int(opt("res", "640")); WANT = [w for w in (opt("models", "SM_Env_,SM_Res_")).split(",") if w]
GROUPS = [a.split("=", 1)[1] for a in args if a.startswith("--group=")]
OUT.mkdir(parents=True, exist_ok=True)

def reset():
    for ob in list(bpy.data.objects): bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights):
        for d in list(coll):
            if d.users == 0: coll.remove(d)

def dress():
    """Oberflaechen wie im Spiel an die importierten Materialien haengen (die .glb tragen nur Namen, UVs und Vertexfarben)."""
    tex = ROOT / "godot/assets/textures/surf"; means = {**json.loads((tex / "surfaces.json").read_text()), **json.loads((tex / "foliage.json").read_text())}
    for m in bpy.data.materials:
        base = m.name.split(".")[0]
        if m.get("dressed") or not base.startswith(("PAL_", "PAINT_")): continue
        surf = {"boulder": "rock"}.get(surfacekit.surface_of(base), surfacekit.surface_of(base)); m["dressed"] = 1; m.use_nodes = True; nt = m.node_tree; b = nt.nodes.get("Principled BSDF")
        if not surf or b is None: continue
        for l in list(b.inputs["Base Color"].links): nt.links.remove(l)
        entry = surfacekit.PALETTE.get(base[4:]); col = sk_lin(entry["hex"]) if entry else list(b.inputs["Base Color"].default_value)[:3]
        if m.name.startswith("PAINT_") and tuple(round(c, 2) for c in col) == (1, 1, 1): col = sk_lin("#C9915A")
        img = nt.nodes.new("ShaderNodeTexImage"); img.image = bpy.data.images.load(str(tex / f"{surf}_albedo.png"), check_existing=True)
        mul = nt.nodes.new("ShaderNodeVectorMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = [c / max(k * surfacekit.BASE, .05) for c, k in zip(col, means[surf]["mean"])]
        vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Color"; mu2 = nt.nodes.new("ShaderNodeVectorMath"); mu2.operation = "MULTIPLY"
        at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = next((a.name for me in bpy.data.meshes for a in me.color_attributes), "Color"); nt.nodes.remove(vc)
        nt.links.new(img.outputs["Color"], mul.inputs[0]); nt.links.new(mul.outputs[0], mu2.inputs[0]); nt.links.new(at.outputs["Color"], mu2.inputs[1]); nt.links.new(mu2.outputs[0], b.inputs["Base Color"])
        nm = nt.nodes.new("ShaderNodeTexImage"); nm.image = bpy.data.images.load(str(tex / f"{surf}_normal.png"), check_existing=True); nm.image.colorspace_settings.name = "Non-Color"
        nn = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(nm.outputs["Color"], nn.inputs["Color"]); nt.links.new(nn.outputs["Normal"], b.inputs["Normal"])
        if surf in surfacekit.FOLIAGE:
            gt = nt.nodes.new("ShaderNodeMath"); gt.operation = "GREATER_THAN"; gt.inputs[1].default_value = .4; nt.links.new(img.outputs["Alpha"], gt.inputs[0]); nt.links.new(gt.outputs[0], b.inputs["Alpha"])

def sk_lin(h): return [(lambda x: x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4)(int(h[i:i + 2], 16) / 255) for i in (1, 3, 5)]

def load(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(SRC / f"{name}.glb")); dress()
    return [o for o in bpy.data.objects if o not in before and o.type == "MESH"]

def bounds(objs):
    pts = [o.matrix_world @ v.co for o in objs for v in o.data.vertices]
    mn = Vector([min(p[k] for p in pts) for k in range(3)]); mx = Vector([max(p[k] for p in pts) for k in range(3)])
    return mn, mx

def stage(mn, mx):
    """Grund, Sonne, Himmel; Renderer EEVEE (Rueckfall Workbench)."""
    sc = bpy.context.scene; size = max((mx - mn).length * 8, 6)
    bpy.ops.mesh.primitive_plane_add(size=size, location=((mn.x + mx.x) / 2, (mn.y + mx.y) / 2, mn.z if FLOOR_MIN else 0))
    g = bpy.context.active_object; m = bpy.data.materials.new("REVIEW_Ground"); m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF"); b.inputs["Base Color"].default_value = (0.36, 0.36, 0.35, 1); b.inputs["Roughness"].default_value = 1.0
    m.diffuse_color = (0.36, 0.36, 0.35, 1); g.data.materials.append(m)
    sun = bpy.data.objects.new("Sun", bpy.data.lights.new("Sun", "SUN")); sc.collection.objects.link(sun)
    sun.data.energy = 2.3; sun.data.angle = math.radians(3); sun.rotation_euler = (math.radians(52), 0, math.radians(35))
    w = sc.world or bpy.data.worlds.new("W"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes.get("Background"); bg.inputs[0].default_value = (0.62, 0.70, 0.80, 1); bg.inputs[1].default_value = 0.55
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "BLENDER_WORKBENCH"):
        try: sc.render.engine = eng; break
        except TypeError: continue
    if sc.render.engine == "BLENDER_WORKBENCH":
        sh = sc.display.shading; sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_shadows = True; sh.show_cavity = True
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_percentage = 100; sc.render.film_transparent = False

def shoot(mn, mx, path, view, res):
    """view 'a': Dreiviertel von schraeg oben; 'b': Augenhoehe von der anderen Seite."""
    sc = bpy.context.scene; c = (mn + mx) / 2; ext = mx - mn; rad = max(ext.length / 2, 0.15)
    cd = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(cam)
    cd.lens = 50; fov = 2 * math.atan(18 / 50 * min(1.0, res[0] / res[1])); dist = rad / math.sin(fov / 2) * 1.02
    if view == "a":
        az, el = math.radians(-62), math.radians(20)
        d = Vector((math.cos(az) * math.cos(el), math.sin(az) * math.cos(el), math.sin(el)))
        cam.location = c + d * dist; tgt = c
    elif view == "c":                                                          # Spieler steht nah am Baum und schaut in die Krone
        az = math.radians(200); cd.lens = 24; r = max(ext.x, ext.y) * 0.5 + 2.5
        cam.location = Vector((c.x + math.cos(az) * r, c.y + math.sin(az) * r, 1.7)); tgt = Vector((c.x, c.y, mx.z * 0.62))
    elif view in ("e", "f"):                                                   # Spieler steht 3.5 m vor dem Stamm (Augenhoehe 1.6 m): Wurzelanlauf,
        az = math.radians(-70 if view == "e" else 165); cd.lens = 22           # Rinde, Aststummel; 'f' = dasselbe von der anderen Seite
        cam.location = Vector((math.cos(az) * 3.5, math.sin(az) * 3.5, 1.6)); tgt = Vector((0.0, 0.0, 1.25))
    else:
        az = math.radians(128); eye = min(1.7, max(mx.z * 1.6, 0.25)) + (mn.z if FLOOR_MIN else 0.0)
        cam.location = Vector((c.x + math.cos(az) * dist, c.y + math.sin(az) * dist, eye)); tgt = c
    cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
    cd.clip_start = 0.02; cd.clip_end = dist * 6 + 50
    sc.camera = cam; sc.render.resolution_x, sc.render.resolution_y = res; sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True); bpy.data.objects.remove(cam, do_unlink=True)

names = sorted(p.stem for p in SRC.glob("*.glb") if any(p.stem == w or p.stem.startswith(w) for w in WANT))
lines = []
for name in names:
    reset(); objs = load(name); mn, mx = bounds(objs)
    tris = sum(len(p.vertices) - 2 for o in objs for p in o.data.polygons)
    mats = sorted({m.name.split(".")[0] for o in objs for m in o.data.materials if m})
    lines.append(f"REVIEW {name:22s} tris={tris:4d} size=({mx.x - mn.x:.2f}, {mx.y - mn.y:.2f}, {mx.z - mn.z:.2f}) zmin={mn.z:.3f} mats={','.join(mats)}")
    stage(mn, mx)
    for v in ("a", "b") + (("c", "e", "f") if mx.z > 4.0 else ()): shoot(mn, mx, OUT / f"{name}_{TAG}_{v}.png", v, (RES, RES))
for g in GROUPS:
    gname, members = g.split(":"); reset(); x = 0.0; allobjs = []
    for name in members.split("+"):
        objs = load(name); mn, mx = bounds(objs); dx = x - mn.x
        for o in objs: o.location.x += dx
        bpy.context.view_layer.update(); x += (mx.x - mn.x) * 1.12 + 0.2; allobjs += objs
    mn, mx = bounds(allobjs); stage(mn, mx)
    w = int(RES * max(1.0, min(2.6, (mx.x - mn.x) / max(mx.z - mn.z, 0.3))))
    sc = bpy.context.scene; c = (mn + mx) / 2
    cd = bpy.data.cameras.new("Cam"); cam = bpy.data.objects.new("Cam", cd); sc.collection.objects.link(cam)
    cd.type = "ORTHO"; cd.ortho_scale = max((mx.x - mn.x) * 1.06, (mx.z - mn.z) * 1.15 * w / RES)
    d = Vector((-0.25, -1.0, 0.22)).normalized(); cam.location = c + d * 80; cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
    cd.clip_end = 300; sc.camera = cam; sc.render.resolution_x, sc.render.resolution_y = w, RES
    sc.render.filepath = str(OUT / f"Gruppe_{gname}_{TAG}.png"); bpy.ops.render.render(write_still=True)
print("REVIEW-ENGINE", bpy.context.scene.render.engine)
for l in lines: print(l)
print("REVIEW OK ->", OUT)
