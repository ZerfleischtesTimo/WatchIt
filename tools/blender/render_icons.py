"""HUD-Icons rendern: je Kennung ein freigestelltes Bild godot/assets/icons/<id>.png (so sucht es UI/HudIcons.cs).
Aufruf (ohne Fenster): bash tools/blender/run_blender.sh tools/blender/render_icons.py [--only=axe,wood] [--list]
Kennungen: Materialien und Nahrung (data/materials.json), Werkzeuge, Ausbauten, Technik und Bestellware
(data/equipment.json), Moebel (data/furniture.json), Bauteile (data/buildparts.json).
Was gezeigt wird, steht in tools/blender/icon_map.json: ausgeliefertes Modell, Alias oder Stellvertreter (icon_proxies.py).
Bild: orthografische Dreiviertel-Ansicht von schraeg oben, warmes Licht ohne Schlagschatten, durchsichtiger Grund,
dunkle Kontur (im Nachgang mit numpy, Blenders Python hat kein Pillow). Alle Werte in icon_map.json unter "render".
Danach: python tools/blender/icons_contact_sheet.py (Kontaktbogen), dann Godot headless --import (macht der Hauptablauf).
Ausgabe je Kennung: ICON <id> <art> <quelle>; am Ende ICONS <n> geschrieben, Liste in art/review/icons_manifest.json."""
import json, math, shutil, sys, tempfile
from pathlib import Path
import bpy
import numpy as np
from mathutils import Matrix, Vector, Euler, Quaternion

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
import stylekit, surfacekit, icon_proxies

args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
opt = lambda k, d=None: next((a.split("=", 1)[1] for a in args if a.startswith(f"--{k}=")), d)
MAP = json.loads((HERE / "icon_map.json").read_text(encoding="utf-8"))
R = MAP["render"]
MODELS = ROOT / "godot" / "assets" / "models"
OUT = ROOT / "godot" / "assets" / "icons"
MANIFEST = ROOT / "art" / "review" / "icons_manifest.json"
TMP = Path(tempfile.mkdtemp(prefix="icons_"))
data = lambda name: json.loads((ROOT / "data" / f"{name}.json").read_text(encoding="utf-8"))

# ---------------------------------------------------------------- Kennungen sammeln

def collect():
    """(id, gruppe) in fester Reihenfolge; doppelte Kennungen (z. B. weather_station) nur einmal."""
    mats, eq, furn, parts = data("materials"), data("equipment"), data("furniture"), data("buildparts")
    groups = [("material", [e["id"] for e in mats["materials"]]), ("food", [e["id"] for e in mats["food"]]),
              ("tool", [e["id"] for e in eq["tools"]]),
              ("upgrade", [e["id"] for e in eq["upgrades"]]), ("tech", [e["id"] for e in eq["tech"]]),
              ("catalog", [e["id"] for e in eq["consumables_catalog"]]),
              ("furniture", [e["id"] for e in furn["furniture"]]), ("part", [e["id"] for e in parts["parts"]]),
              ("extra", MAP.get("extra_ids", []))]
    seen, out = set(), []
    for group, ids in groups:
        for i in ids:
            if i not in seen: seen.add(i); out.append((i, group))
    tools = {e["id"] for e in eq["tools"]}
    return out, tools

IDS, TOOLS = collect()
GROUP = dict(IDS)
pascal = lambda s: "".join(p[:1].upper() + p[1:] for p in s.split("_"))

def as_model(v):
    v = {"model": v} if isinstance(v, str) else v
    return ("model", v["model"], v) if (MODELS / f"{v['model']}.glb").exists() else None

def resolve(i):
    """-> ("model", name, optionen) | ("alias", andere_kennung) | ("proxy", spec, optionen)."""
    if i in MAP["model"]:
        hit = as_model(MAP["model"][i])
        if hit: return hit
        print(f"ICON-WARNUNG {i}: Modell aus icon_map.json fehlt, nehme Rueckfall")
    view = MAP["view"].get(i) or next((v for k, v in MAP["view_prefix"].items() if i.startswith(k)), {})      # Blick je Kennung bzw. Gruppe
    for name in (("SM_Tool_" if i in TOOLS else "SM_Item_") + pascal(i), f"SM_Furn_{i}", f"SM_Build_{i}"):
        hit = as_model({**view, "model": name})
        if hit: return hit
    target = MAP["alias"].get(i)
    if target and target != i: return ("alias", target)
    if i in MAP["proxy"]:
        v = MAP["proxy"][i]
        return ("proxy", v["proxy"], v) if isinstance(v, dict) else ("proxy", v, {})
    for prefix, v in MAP["fallback_prefix"].items():
        if i.startswith(prefix):
            return (as_model(v) or ("proxy", ["core", "beam"], {})) if isinstance(v, dict) else ("proxy", v, {"fallback": True})
    hit = as_model(MAP["fallback"])
    return (hit[0], hit[1], {**hit[2], "fallback": True}) if hit else ("proxy", ["core", "beam"], {"fallback": True})

# ---------------------------------------------------------------- Szene

def hex_rgb(h, linear=True):
    return stylekit.hex_to_lin(h) if linear else [int(h.lstrip("#")[k:k + 2], 16) / 255 for k in (0, 2, 4)]

def direction(az, el):
    a, e = math.radians(az), math.radians(el)
    return Vector((math.cos(a) * math.cos(e), math.sin(a) * math.cos(e), math.sin(e)))

def setup_render():
    sc = bpy.context.scene
    for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "BLENDER_WORKBENCH"):
        try: sc.render.engine = eng; break
        except TypeError: continue
    sc.render.film_transparent = True
    sc.render.resolution_x = sc.render.resolution_y = R["size_px"] * R["supersample"]; sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    try: sc.view_settings.look = "None"
    except TypeError: pass
    w = sc.world or bpy.data.worlds.new("ICON_World"); sc.world = w; w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (*hex_rgb(R["ambient_hex"]), 1); bg.inputs[1].default_value = R["ambient"]

def add_lights():
    sc = bpy.context.scene
    for name in ("sun", "fill"):
        ld = bpy.data.lights.new(f"ICON_{name}", "SUN"); ld.energy = R[f"{name}_energy"]; ld.color = hex_rgb(R[f"{name}_hex"])
        ld.use_shadow = False
        ob = bpy.data.objects.new(f"ICON_{name}", ld); sc.collection.objects.link(ob)
        ob.rotation_euler = direction(R[f"{name}_az"], R[f"{name}_el"]).to_track_quat("Z", "Y").to_euler()

def load_model(name):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(MODELS / f"{name}.glb"))
    return [o for o in bpy.data.objects if o not in before]

def readable_glass(objs):
    """Durchsichtige Materialien fuers Icon deckender machen (nur in dieser Blender-Sitzung)."""
    for o in objs:
        if o.type != "MESH": continue
        for m in o.data.materials:
            b = m.node_tree.nodes.get("Principled BSDF") if m and m.use_nodes else None
            if b is None: continue
            a = b.inputs["Alpha"]
            if not a.is_linked and a.default_value < R["min_alpha"]: a.default_value = R["min_alpha"]
            if "Transmission Weight" in b.inputs: b.inputs["Transmission Weight"].default_value = 0.0

def leafy(objs):
    """Blueten, Farn und Gras sind Karten: Bild mit Ausschnitt anhaengen wie im Spiel, sonst zeigt das Icon eckige Flaechen."""
    tex = ROOT / "godot/assets/textures/surf"; means = json.loads((tex / "foliage.json").read_text())
    for m in {m for o in objs if o.type == "MESH" for m in o.data.materials if m and m.use_nodes}:
        base = m.name.split(".")[0]; surf = surfacekit.surface_of(base); b = m.node_tree.nodes.get("Principled BSDF"); entry = surfacekit.PALETTE.get(base[4:])
        if surf not in surfacekit.FOLIAGE or surf not in means or b is None or entry is None or m.get("leafy"): continue
        m["leafy"] = 1; nt = m.node_tree; img = nt.nodes.new("ShaderNodeTexImage"); img.image = bpy.data.images.load(str(tex / f"{surf}_albedo.png"), check_existing=True)
        mul = nt.nodes.new("ShaderNodeVectorMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = [c / max(k, .05) for c, k in zip(hex_rgb(entry["hex"]), means[surf]["mean"])]
        cut = nt.nodes.new("ShaderNodeMath"); cut.operation = "GREATER_THAN"; cut.inputs[1].default_value = .4
        for link in list(b.inputs["Base Color"].links): nt.links.remove(link)
        nt.links.new(img.outputs["Color"], mul.inputs[0]); nt.links.new(mul.outputs[0], b.inputs["Base Color"]); nt.links.new(img.outputs["Alpha"], cut.inputs[0]); nt.links.new(cut.outputs[0], b.inputs["Alpha"])

def frame_camera(meshes, o, group):
    """Orthografische Kamera aus fester Richtung; Bildausschnitt so, dass das Objekt 'fill' der Kante belegt.
    Lange, schmale Dinge der Gruppen render.roll_groups (Werkzeuge) werden schraeg ins Bild gelegt (Kamera rollt),
    sonst bleibt bei 48 px nur ein Strich. Eintrag "roll" in icon_map.json erzwingt einen Winkel (0 = aus)."""
    sc = bpy.context.scene
    cd = bpy.data.cameras.new("ICON_Cam"); cd.type = "ORTHO"; cam = bpy.data.objects.new("ICON_Cam", cd); sc.collection.objects.link(cam)
    d = direction(o.get("az", R["az"]), o.get("el", R["el"]))
    base = d.to_track_quat("Z", "Y"); cam.rotation_mode = "QUATERNION"; cam.rotation_quaternion = base; cam.location = (0, 0, 0)
    dg = bpy.context.evaluated_depsgraph_get()
    world = []
    for ob in meshes:
        ev = ob.evaluated_get(dg); world += [ev.matrix_world @ v.co for v in ev.data.vertices]
    def project():
        bpy.context.view_layer.update(); inv = cam.matrix_world.inverted(); pts = [inv @ p for p in world]
        return [p.x for p in pts], [p.y for p in pts], [p.z for p in pts]
    xs, ys, zs = project()
    w, h = max(xs) - min(xs), max(ys) - min(ys)
    roll = o.get("roll", R["roll_deg"] if group in R["roll_groups"] and h > w * R["roll_aspect"] else 0)
    if roll:
        cam.rotation_quaternion = base @ Quaternion((0, 0, 1), math.radians(roll)); xs, ys, zs = project()
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    span = max(max(xs) - min(xs), max(ys) - min(ys), 1e-3)
    depth = max(zs) - min(zs)
    cam.location = cam.matrix_world @ Vector((cx, cy, max(zs) + depth + 1.0))
    cd.ortho_scale = span / o.get("fill", R["fill"]); cd.clip_start = 0.01; cd.clip_end = depth * 3 + 10
    sc.camera = cam

# ---------------------------------------------------------------- Nachbearbeitung (numpy)

def read_png(path):
    img = bpy.data.images.load(str(path)); w, h = img.size
    px = np.empty(w * h * 4, dtype=np.float32); img.pixels.foreach_get(px); bpy.data.images.remove(img)
    return px.reshape(h, w, 4)

def write_png(arr, path):
    h, w, _ = arr.shape
    img = bpy.data.images.new("ICON_out", w, h, alpha=True); img.alpha_mode = "STRAIGHT"
    img.pixels.foreach_set(np.clip(arr, 0, 1).astype(np.float32).ravel())
    img.filepath_raw = str(path); img.file_format = "PNG"; img.save(); bpy.data.images.remove(img)

def dilate(a, radius):
    """Groesster Wert in einer Scheibe (weiche Kante durch die spaetere Verkleinerung)."""
    out = a.copy(); r = int(math.ceil(radius))
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            if (dx or dy) and dx * dx + dy * dy <= radius * radius:
                out = np.maximum(out, np.roll(np.roll(a, dy, axis=0), dx, axis=1))
    return out

def finish(src, dst):
    """Saettigung, dunkle Kontur unter das Objekt, dann auf Zielgroesse mitteln (vormultipliziert)."""
    px = read_png(src); ss = R["supersample"]; rgb, a = px[..., :3], px[..., 3]
    grey = rgb.mean(axis=2, keepdims=True)
    rgb = np.clip((grey + (rgb - grey) * R["saturation"]) * R["gain"], 0, 1)
    oa = dilate(a, R["outline_px"] * ss) * R["outline_alpha"]
    oc = np.array(hex_rgb(R["outline_hex"], linear=False), dtype=np.float32)
    out_a = a + oa * (1 - a)
    pre = rgb * a[..., None] + oc * (oa * (1 - a))[..., None]
    h, w = a.shape; n = h // ss
    pre = pre.reshape(n, ss, n, ss, 3).mean(axis=(1, 3)); out_a = out_a.reshape(n, ss, n, ss).mean(axis=(1, 3))
    rgb = np.where(out_a[..., None] > 1e-4, pre / np.maximum(out_a[..., None], 1e-4), 0)
    write_png(np.dstack([rgb, out_a]), dst)
    ys, xs = np.nonzero(out_a > 0.02)
    return (int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())) if len(xs) else None

# ---------------------------------------------------------------- Ablauf

def repaint(objs, colors):
    """Anstrich fuers Icon: {"PAINT_A": "#..."}; Blech, Rundholz und Bretter unterscheiden sich im Slot sonst kaum."""
    for m in {m for o in objs for m in o.data.materials if m and m.name.split(".")[0] in colors}:
        b = m.node_tree.nodes.get("Principled BSDF"); s = b.inputs["Base Color"]; c = (*hex_rgb(colors[m.name.split(".")[0]]), 1)
        if s.is_linked:                                                        # Vertexfarbe mal Grundfarbe
            for k in s.links[0].from_node.inputs:
                if k.type == "RGBA" and not k.is_linked: k.default_value = c
        else: s.default_value = c

def render_one(i, res, group):
    stylekit.clear_scene(); add_lights()
    kind, source, o = res
    objs = load_model(source) if kind == "model" else [icon_proxies.build(source)]
    for part in o.get("with", []):                                             # bewegte Teile (Torfluegel, Klappe, Tuch): eigenes Modell, Lage in Spiel-Achsen
        x, y, z = part["at"]; m = Matrix.Translation((x, -z, y)) @ Euler([math.radians(v) for v in part.get("rot", (0, 0, 0))], "XYZ").to_matrix().to_4x4()
        for ob in load_model(part["model"]):
            if ob.parent is None: ob.matrix_world = m @ ob.matrix_world
            objs.append(ob)
    if "rot" in o:
        e = Euler([math.radians(v) for v in o["rot"]], "XYZ").to_matrix().to_4x4()
        for ob in objs:
            if ob.parent is None: ob.matrix_world = e @ ob.matrix_world
    meshes = [ob for ob in objs if ob.type == "MESH"]
    if "paint" in o: repaint(meshes, o["paint"])
    readable_glass(meshes); leafy(meshes); frame_camera(meshes, o, group)
    tmp = TMP / f"{i}.png"; bpy.context.scene.render.filepath = str(tmp)
    bpy.ops.render.render(write_still=True)
    return finish(tmp, OUT / f"{i}.png")

def main():
    if "--list" in args:
        for i, g in IDS: print("ICON-PLAN", i, g, *[str(x) for x in resolve(i)[:2]])
        return
    only = set(filter(None, (opt("only", "") or "").split(",")))
    OUT.mkdir(parents=True, exist_ok=True); MANIFEST.parent.mkdir(parents=True, exist_ok=True)
    setup_render()
    plan = {i: resolve(i) for i, _ in IDS}
    manifest, edge = [], []
    direct = [i for i, _ in IDS if plan[i][0] != "alias"]
    for i in direct:
        if only and i not in only: continue
        box = render_one(i, plan[i], GROUP[i]); n = R["size_px"]
        if box is None: print(f"ICON-FEHLER {i}: Bild ist leer"); edge.append(i)
        elif box[0] <= 0 or box[2] <= 0 or box[1] >= n - 1 or box[3] >= n - 1: edge.append(i)
    for i, group in IDS:
        res = plan[i]; kind, source = res[0], res[1]; root = i; hops = 0
        while plan.get(root, ("x",))[0] == "alias" and hops < 8: root = plan[root][1]; hops += 1
        if kind == "alias":
            if root not in plan or not (OUT / f"{root}.png").exists():
                print(f"ICON-FEHLER {i}: Alias-Ziel {source} hat kein Bild"); continue
            if not only or i in only or root in only: shutil.copyfile(OUT / f"{root}.png", OUT / f"{i}.png")
        final = plan[root]
        entry = {"id": i, "group": group, "kind": final[0], "source": final[1] if final[0] == "model" else json.dumps(final[1]),
                 "alias_of": root if kind == "alias" else None, "fallback": bool(final[2].get("fallback")) if len(final) > 2 else False}
        manifest.append(entry)
        print("ICON", i, entry["kind"] + ("*" if entry["fallback"] else ""), entry["source"], f"(Alias von {root})" if kind == "alias" else "")
    MANIFEST.write_text(json.dumps(manifest, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    known = {i for i, _ in IDS}
    stale = sorted(p.stem for p in OUT.glob("*.png") if p.stem not in known)
    if stale: print("ICON-HINWEIS Dateien ohne Kennung in den Daten (nicht geloescht):", ", ".join(stale))
    if edge: print("ICON-WARNUNG Rand beruehrt oder leer:", ", ".join(edge))
    missing = [i for i, _ in IDS if not (OUT / f"{i}.png").exists()]
    if missing: print("ICON-FEHLER ohne Bild:", ", ".join(missing))
    shutil.rmtree(TMP, ignore_errors=True)
    print(f"ICONS {len(manifest) - len(missing)} geschrieben nach {OUT.relative_to(ROOT).as_posix()}, {len(missing)} fehlen")
    if missing: sys.exit(1)

main()
