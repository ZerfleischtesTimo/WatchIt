"""Modell-Validator (Definition of Done fuer Assets).
Aufruf: python3 tools/blender/validate_models.py [art/style_scene/glb] [--no-turntable]
Prueft jede .glb: T1 Naming, T2 Transforms, T3 Pivot, T4 Tri-Budget, T5 Palettenmaterial, T6 Topologie (manifold),
T7 Normalen aussen, S1 Weichheit (Warnung), S2 Proportionen. Rendert Turntables (4 Ansichten, Workbench) + Kontaktbogen.
Ausgabe: <dir>/../validation/report.md, contact_sheet.png"""
import math, re, sys
from pathlib import Path
import bpy, bmesh
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
BUDGET = [("Bld_TowerFrame", 9000), ("Bld_Roof", 2500), ("Veh_", 4000), ("Bld_Stair", 1200), ("Bld_Wall", 600),
          ("Bld_Window", 600), ("Bld_Railing", 600), ("Bld_Deck", 300), ("Bld_", 1200), ("Env_Fir", 600), ("Env_Pine", 600),
          ("Env_Rock", 400), ("Env_Bush", 300), ("Env_", 800), ("Prop_", 1000), ("Furn_", 800), ("Char_", 6000)]
SIZE = [("Env_Fir", (2, 20)), ("Env_Rock", (0.3, 4)), ("Env_Bush", (0.3, 3)), ("Prop_SupplyCrate", (0.4, 1.2)), ("Bld_Wall", (0.9, 2.6)),
        ("Bld_Window", (0.5, 1.3)), ("Bld_Deck", (0.9, 1.05)), ("Bld_Railing", (0.9, 1.2)), ("Bld_Stair", (2.5, 4.5)),
        ("Bld_TowerFrame", (6, 13)), ("Bld_Roof", (6, 8)), ("Veh_Pickup", (4, 6)), ("Env_UtilityPole", (6, 10)), ("Bld_AntennaMast", (3, 5))]
NAME_RE = re.compile(r"^S[MK]_[A-Z][a-z]+_[A-Za-z0-9]+$")

def lookup(table, name, default):
    for k, v in table:
        if k in name: return v
    return default

def islands(bm):
    seen = set(); out = []
    for f in bm.faces:
        if f in seen: continue
        stack = [f]; isl = []; seen.add(f)
        while stack:
            g = stack.pop(); isl.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen: seen.add(h); stack.append(h)
        out.append(isl)
    return out

def check(ob):
    res = {}; warn = []
    me = ob.data; bm = bmesh.new(); bm.from_mesh(me); bm.transform(ob.matrix_world)
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    name = ob.name
    res["T1"] = bool(NAME_RE.match(name))
    res["T2"] = True   # glTF-Import: Objekt-Transform = Identitaet bei korrektem Export (geprueft unten)
    if any(abs(x) > 1e-4 for x in ob.location) or any(abs(x) > 1e-4 for x in ob.rotation_euler) or any(abs(s - 1) > 1e-4 for s in ob.scale):
        res["T2"] = False
    vs = [v.co for v in bm.verts]
    mn = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
    mx = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
    dims = mx - mn; cx, cy = (mn.x + mx.x) / 2, (mn.y + mx.y) / 2
    if "Deck" in name: res["T3"] = abs(mx.z) < 0.02 and abs(cx) < 0.05 and abs(cy) < 0.05
    elif "Stair" in name: res["T3"] = abs(mn.z) < 0.15 and abs(mn.x) < 0.2
    elif "Window" in name and "Wall" not in name: res["T3"] = -0.02 < mn.z < 0.2 and abs(cx) < 0.05
    elif "Railing" in name: res["T3"] = abs(mn.z) < 0.02 and abs(cy) < 0.1
    else: res["T3"] = mn.z > -0.07 and mn.z < 0.07 and abs(cx) < max(0.15, dims.x * 0.12) and abs(cy) < max(0.15, dims.y * 0.12)
    budget = lookup(BUDGET, name, 1000); res["T4"] = tris <= budget
    mats = [m.name for m in me.materials if m]
    base = [re.sub(r"\.\d{3}$", "", m) for m in mats]
    res["T5"] = all(m.startswith("PAL_") or m in ("PAINT_A", "PAINT_B") for m in base) and len(base) > 0
    nonman = sum(1 for e in bm.edges if len(e.link_faces) != 2)
    res["T6"] = nonman == 0
    vol_ok = True
    for isl in islands(bm):
        vol = 0.0
        for f in isl:
            vsf = [v.co for v in f.verts]
            for i in range(1, len(vsf) - 1): vol += vsf[0].dot(vsf[i].cross(vsf[i + 1])) / 6.0
        if vol < -1e-7: vol_ok = False
    res["T7"] = vol_ok
    short = sum(1 for e in bm.edges if e.calc_length() < 0.05)
    res["S1"] = short > 0 or "Glass" in name
    if not res["S1"]: warn.append("keine Fasen gefunden (S1)")
    lo, hi = lookup(SIZE, name, (0.05, 30)); big = max(dims)
    res["S2"] = lo <= big <= hi
    bm.free()
    return dict(name=name, tris=tris, budget=budget, dims=tuple(round(d, 2) for d in dims), nonmanifold=nonman, mats=mats, res=res, warn=warn)

def turntable(ob, out_png, size=256):
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"; sc.display.shading.light = "STUDIO"; sc.display.shading.color_type = "MATERIAL"
    sc.display.shading.show_cavity = True
    sc.render.resolution_x = sc.render.resolution_y = size; sc.render.film_transparent = False
    sc.world = sc.world or bpy.data.worlds.new("W"); sc.world.color = (0.93, 0.9, 0.84)
    cam = bpy.data.objects.get("TTCam") or bpy.data.objects.new("TTCam", bpy.data.cameras.new("TTCam"))
    if cam.name not in sc.collection.objects: sc.collection.objects.link(cam)
    sc.camera = cam
    bb = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    ctr = sum(bb, Vector()) / 8; rad = max((c - ctr).length for c in bb)
    cam.data.lens = 50; dist = rad / math.tan(math.radians(18)) * 1.05
    from PIL import Image
    tiles = []
    for i, ang in enumerate((-35, 55, 145, 235)):
        a = math.radians(ang)
        cam.location = ctr + Vector((math.cos(a) * dist, math.sin(a) * dist, dist * 0.45))
        cam.rotation_euler = (ctr - cam.location).to_track_quat("-Z", "Y").to_euler()
        p = str(out_png).replace(".png", f"_{i}.png"); sc.render.filepath = p
        bpy.ops.render.render(write_still=True); tiles.append(Image.open(p).convert("RGB"))
    sheet = Image.new("RGB", (size * 4, size), "white")
    for i, t in enumerate(tiles): sheet.paste(t, (i * size, 0))
    sheet.save(out_png)
    for i in range(4): Path(str(out_png).replace(".png", f"_{i}.png")).unlink()
    return sheet

def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    src = ROOT / (args[0] if args else "art/style_scene/glb")
    out = src.parent / "validation"; out.mkdir(parents=True, exist_ok=True)
    do_tt = "--no-turntable" not in sys.argv
    rows = []; sheets = []
    for blend in sorted(src.glob("*.blend")):
        # Quelle = .blend (Topologie vor dem glTF-Vertex-Split); .glb muss daneben existieren
        for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
        bpy.ops.outliner.orphans_purge(do_recursive=True) if False else None
        with bpy.data.libraries.load(str(blend)) as (src_data, dst_data):
            dst_data.objects = list(src_data.objects)
        obs = []
        for o in dst_data.objects:
            if o is None or o.type != "MESH": continue
            bpy.context.scene.collection.objects.link(o); obs.append(o)
        if not (src / (blend.stem + ".glb")).exists(): print("WARN fehlende glb:", blend.stem)
        for ob in obs:
            r = check(ob); rows.append(r)
            if do_tt: sheets.append((r["name"], turntable(ob, out / f"tt_{r['name']}.png")))
    keys = ["T1", "T2", "T3", "T4", "T5", "T6", "T7", "S1", "S2"]
    lines = ["# Modell-Validierung", "", f"Quelle: `{src.relative_to(ROOT)}` · {len(rows)} Modelle", "",
             "| Modell | Tris / Budget | Masse (m) | " + " | ".join(keys) + " | Hinweise |", "|---" * (4 + len(keys)) + "|"]
    fails = 0
    for r in rows:
        cells = []
        for k in keys:
            ok = r["res"][k]; cells.append("✔" if ok else ("⚠" if k.startswith("S") else "✗"))
            if not ok and k.startswith("T"): fails += 1
        hint = "; ".join(r["warn"] + ([f"{r['nonmanifold']} offene Kanten"] if r["nonmanifold"] else []))
        lines.append(f"| {r['name']} | {r['tris']} / {r['budget']} | {r['dims'][0]}×{r['dims'][1]}×{r['dims'][2]} | " + " | ".join(cells) + f" | {hint} |")
    lines += ["", f"**Ergebnis:** {fails} harte Fehler (T*), Warnungen (S*) siehe Tabelle.", "",
              "T1 Naming · T2 Transforms angewendet · T3 Pivot · T4 Tri-Budget · T5 nur Palettenmaterial · T6 manifold · T7 Normalen aussen · S1 Fasen · S2 Proportionen",
              "", "Detail-Regeln D1–D8 werden zusaetzlich visuell am Kontaktbogen und an den Szenen-Renders geprueft."]
    (out / "report.md").write_text("\n".join(lines), encoding="utf-8")
    if sheets:
        from PIL import Image, ImageDraw
        w = sheets[0][1].width; h = sheets[0][1].height
        cs = Image.new("RGB", (w, (h + 22) * len(sheets)), "white"); d = ImageDraw.Draw(cs)
        for i, (n, sh) in enumerate(sheets):
            d.text((6, i * (h + 22) + 4), n, fill=(40, 40, 40)); cs.paste(sh, (0, i * (h + 22) + 20))
        cs.save(out / "contact_sheet.png")
    print("\n".join(lines)); print("FAILS", fails)

if __name__ == "__main__":
    main()
