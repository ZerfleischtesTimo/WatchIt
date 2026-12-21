"""Exportiert NUR Werkzeuge, Trag-Gegenstaende, Rucksack und Werkzeugstaender (assets_tools.py) als .glb nach godot/assets/models/.
Aufruf (ohne Fenster): tools/blender/run_blender.sh tools/blender/export_tools.py [--preview=<ordner>] [--only=<text>] [--no-export] [--crop-z=a,b]
Schreibt je Modell Name, Daten-ID, Dreiecke, Materialien, Bounding-Box und Pruefungen ins Log (Budget, geschlossene Kanten,
Normalen, Materialien, Pivot). Ein Modell mit Befund ergibt am Ende Exit-Code 1.
--preview=<ordner>: zusaetzlich zwei Workbench-Bilder je Modell (nur zur Sichtkontrolle, nicht fuers Repo).
--only=<text>: nur Modelle, deren Name <text> enthaelt.   --no-export: nur pruefen (und Bilder), keine .glb schreiben.
--crop-z=a,b: Vorschau nur auf den Hoehenbereich a..b richten (Nahbild, z. B. Griff der Angelrute)."""
import math, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy, bmesh
from mathutils import Vector
import stylekit as sk
import assets_tools as AT

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "godot/assets/models"; OUT.mkdir(parents=True, exist_ok=True)
BUDGET = {"SM_Tool_": 450, "SM_Item_": 200, "SM_Prop_": 600}   # Dreiecke muessen UNTER dem Wert liegen
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
PREVIEW = next((Path(a.split("=", 1)[1]) for a in argv if a.startswith("--preview=")), None)
ONLY = next((a.split("=", 1)[1] for a in argv if a.startswith("--only=")), None)
NO_EXPORT = "--no-export" in argv
CROPZ = next((tuple(float(v) for v in a.split("=", 1)[1].split(",")) for a in argv if a.startswith("--crop-z=")), None)   # Nahbild: nur z-Bereich a,b
if PREVIEW: PREVIEW.mkdir(parents=True, exist_ok=True)

def report(ob, src):
    bm = bmesh.new(); bm.from_mesh(ob.data)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    vol = sum(f.verts[0].co.dot(f.verts[i].co.cross(f.verts[i + 1].co)) / 6 for f in bm.faces for i in range(1, len(f.verts) - 1))
    seen = set(); inverted = 0; islands = 0   # je Insel: Volumen muss positiv sein (Normalen aussen)
    for f0 in bm.faces:
        if f0 in seen: continue
        stack = [f0]; seen.add(f0); v_isl = 0.0; islands += 1
        while stack:
            g = stack.pop()
            v_isl += sum(g.verts[0].co.dot(g.verts[i].co.cross(g.verts[i + 1].co)) / 6 for i in range(1, len(g.verts) - 1))
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen: seen.add(h); stack.append(h)
        if v_isl < 1e-12: inverted += 1
    smooth = sum(1 for f in bm.faces if f.smooth)
    per_mat = {}
    for f in bm.faces:
        n = ob.data.materials[f.material_index].name
        per_mat[n] = per_mat.get(n, 0) + len(f.verts) - 2
    vs = [v.co for v in bm.verts]
    mn = [min(v[i] for v in vs) for i in range(3)]; mx = [max(v[i] for v in vs) for i in range(3)]
    bm.free()
    budget = next(v for k, v in BUDGET.items() if ob.name.startswith(k))
    grip = ob.name.startswith("SM_Tool_") and ob.name not in AT.GROUND_PIVOT_TOOLS
    flags = []
    if tris >= budget: flags.append(f"BUDGET>={budget}")
    if open_edges: flags.append(f"{open_edges} offene Kanten")
    if vol <= 0: flags.append("Volumen<=0")
    if inverted: flags.append(f"{inverted} Inseln mit Normalen nach innen oder ohne Volumen")
    if smooth: flags.append(f"{smooth} weich schattierte Flaechen")
    bad_mats = [m for m in per_mat if not m.startswith("PAL_")]
    if bad_mats: flags.append("Material ausserhalb der Palette: " + ", ".join(bad_mats))
    if grip:
        if not all(mn[i] - 1e-4 <= 0.0 <= mx[i] + 1e-4 for i in range(3)): flags.append("Griff-Pivot liegt ausserhalb des Modells")
        if abs(mn[0] + mx[0]) / 2 > 0.03: flags.append("Griff-Pivot nicht mittig in X")
        if mx[2] < -mn[2]: flags.append("Kopf zeigt nicht nach +Z")
    else:
        if abs(mn[2]) > 0.01: flags.append("Unterkante nicht bei 0")
        for i in (0, 1):
            if ob.name in AT.OFF_CENTRE_PIVOT: break
            if abs(mn[i] + mx[i]) / 2 > max(0.15, (mx[i] - mn[i]) * 0.12): flags.append("Pivot nicht mittig in " + "XY"[i])
    print(f"MODEL {ob.name} [{src}]: tris={tris}/<{budget} inseln={islands} pivot={'Griff' if grip else 'Boden'} mats={per_mat} "
          f"min=({mn[0]:.3f},{mn[1]:.3f},{mn[2]:.3f}) max=({mx[0]:.3f},{mx[1]:.3f},{mx[2]:.3f}) "
          f"dims=({mx[0]-mn[0]:.3f},{mx[1]-mn[1]:.3f},{mx[2]-mn[2]:.3f}) {'!! ' + ', '.join(flags) if flags else 'OK'}")
    return not flags

def export(ob):
    for o in bpy.context.scene.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.gltf(filepath=str(OUT / f"{ob.name}.glb"), use_selection=True, export_format="GLB",
                              export_yup=True, export_apply=True)

def preview(ob):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"; sh = sc.display.shading
    sh.light = "STUDIO"; sh.color_type = "MATERIAL"; sh.show_cavity = True; sh.show_shadows = True
    sc.render.resolution_x = sc.render.resolution_y = 560; sc.render.film_transparent = False
    sc.world = sc.world or bpy.data.worlds.new("W"); sc.world.color = (0.80, 0.78, 0.72)
    cam = bpy.data.objects.get("PrevCam") or bpy.data.objects.new("PrevCam", bpy.data.cameras.new("PrevCam"))
    if cam.name not in sc.collection.objects: sc.collection.objects.link(cam)
    sc.camera = cam; cam.data.lens = 50; cam.data.clip_start = 0.01
    bb = [Vector(c) for c in ob.bound_box]
    if CROPZ: bb = [Vector((c.x, c.y, min(max(c.z, CROPZ[0]), CROPZ[1]))) for c in bb]
    ctr = sum(bb, Vector()) / 8; rad = max((c - ctr).length for c in bb)
    dist = rad / math.tan(math.radians(17)) * 1.05
    for i, (ang, elev) in enumerate(((-62, 0.42), (118, 0.75))):   # vorn rechts (Augenhoehe), hinten links von oben
        a = math.radians(ang)
        cam.location = ctr + Vector((math.cos(a) * dist, math.sin(a) * dist, dist * elev))
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        sc.render.filepath = str(PREVIEW / f"{ob.name}_{i}.png")
        bpy.ops.render.render(write_still=True)

sk.clear_scene()
names = []; bad = []
for fn, src in AT.MODELS:
    ob = fn()
    if ONLY and ONLY not in ob.name:
        bpy.data.objects.remove(ob, do_unlink=True); continue
    if not report(ob, src): bad.append(ob.name)
    if not NO_EXPORT: export(ob)
    names.append(ob.name)
    if PREVIEW:
        try: preview(ob)
        except Exception as ex: print("PREVIEW fehlgeschlagen:", ob.name, ex)
    bpy.data.objects.remove(ob, do_unlink=True)
print(("exportiert:" if not NO_EXPORT else "geprueft (ohne Export):"), names)
if bad:
    print("TOOLS-EXPORT MIT BEFUND:", bad); sys.exit(1)
print(f"TOOLS-EXPORT ALLES OK ({len(names)} Modelle)")
