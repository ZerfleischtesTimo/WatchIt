"""Oberflaechen fuer alle Modelle: legt beim Bau (stylekit.MeshBuilder.build_object) UVs, Vertexfarben und Normalen an, ohne dass die
Modellfunktionen etwas davon wissen muessen.
UV   je Insel (Brett, Stein, Stamm) mit eigenem Versatz: Holz laengs der laengsten Achse, Rinde und Seil rund um die Achse, Rest als
     Quaderprojektion. Einheit = Kacheln (Meter / tile_m aus godot/assets/textures/surf/surfaces.json).
Farbe (Attribut "Col", geht als COLOR_0 ins .glb): Grundwert BASE, mal Toenung je Insel, mal Verschattung (Strahlen gegen das eigene
     Modell, dazu Bodenschatten bei Sachen, die am Boden stehen), Fasen heller (abgestossene Kanten), Stirnholz dunkler.
     Das Godot-Material rechnet BASE wieder heraus (tools/textures/gen_materials.py).
Blattwerk: mb.card(...) haengt Karten mit eigener UV, Farbe und Normale an (Zweige, Laub, Farn, Gras aus tools/textures/gen_foliage.py)."""
import json, math, random, zlib
from pathlib import Path
import bmesh, bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

ROOT = Path(__file__).resolve().parents[2]
_f = ROOT / "godot/assets/textures/surf/surfaces.json"
SURF = json.loads(_f.read_text(encoding="utf-8")) if _f.exists() else {}
PALETTE = json.loads((ROOT / "data/palette.json").read_text(encoding="utf-8"))["world"]
BASE = 0.78                         # neutrale Vertexfarbe: laesst Luft fuer hellere Kanten und Spitzen (bis 1 / BASE)
FOLIAGE = ("fir", "pine", "leaf", "oak", "birch", "fern", "grass", "bloom", "trees")   # trees = ganze Baeume fuer die Ferne (render_treecards.py)
GRAIN = ("wood", "wood_old", "paint"); ROUND = ("bark", "bark_birch", "rope", "fur")
TINT = {"wood": .13, "wood_old": .15, "paint": .05, "rock": .08, "boulder": .08, "bark": .08, "shingle": .10, "metal": .05, "cloth": .04, "fur": .02}
FIGURE_PARTS = ("Hips", "Torso", "Head", "Hat", "ArmL", "ArmR", "LegL", "LegR", "Backpack")      # assets_character.py: Anmal-Slots sind Stoff
GROUNDED = ("SM_Env_", "SM_Res_", "SM_Prop_", "SM_Veh_", "SM_Furn_")
AO_RAYS = 28; AO_STRENGTH = 0.85
UP = Vector((0, 0, 1))

def surface_of(mat):
    """Oberflaeche eines Materials: palette.json -> surface; PAINT_* = gestrichenes Holz."""
    return "paint" if mat.startswith("PAINT_") else PALETTE.get(mat[4:], {}).get("surface", "")

def _dirs(n):
    g = math.pi * (3 - math.sqrt(5)); out = []
    for i in range(n):
        z = 1 - (i + .5) / n; r = math.sqrt(1 - z * z); out.append((math.cos(g * i) * r, math.sin(g * i) * r, z))
    return out
DIRS = _dirs(AO_RAYS)

def _islands(bm):
    seen = set(); out = []
    for f in bm.faces:
        if f.index in seen: continue
        seen.add(f.index); stack = [f]; isl = []
        while stack:
            g = stack.pop(); isl.append(g)
            for e in g.edges:
                for h in e.link_faces:
                    if h.index not in seen: seen.add(h.index); stack.append(h)
        out.append(isl)
    return out

def _axis(verts):
    """Laengste Richtung einer Punktwolke (Potenzmethode auf der Streuung) und Verhaeltnis zur zweitlaengsten Ausdehnung."""
    c = sum((v.co for v in verts), Vector()) / len(verts); m = [[0.0] * 3 for _ in range(3)]
    for v in verts:
        d = v.co - c
        for i in range(3):
            for j in range(3): m[i][j] += d[i] * d[j]
    x = Vector((.31, .52, .79))
    for _ in range(24):
        y = Vector([sum(m[i][j] * x[j] for j in range(3)) for i in range(3)])
        if y.length < 1e-12: return c, Vector((1, 0, 0)), 1.0
        x = y.normalized()
    span = lambda a: max((v.co - c).dot(a) for v in verts) - min((v.co - c).dot(a) for v in verts)
    s = x.orthogonal().normalized(); t = x.cross(s); return c, x, span(x) / max(span(s), span(t), 1e-6)

def _uv_island(isl, uv, surf, rng, bark_axis=None):
    tile = SURF.get(surf, {}).get("tile_m", (1.0, 1.0)); verts = list({v for f in isl for v in f.verts}); c, ax, ratio = _axis(verts)
    ou, ov = rng.random(), rng.random()
    if surf == "ends":                                     # Stirnholz: Schnittflaeche fuellt das Bild von der Mitte aus
        for f in isl:
            n = f.normal; a = n.orthogonal().normalized(); b = n.cross(a); m = f.calc_center_median(); r = max((l.vert.co - m).length for l in f.loops) or 1.0
            for l in f.loops: d = l.vert.co - m; l[uv].uv = (.5 + d.dot(a) / r * .5, .5 + d.dot(b) / r * .5)
        return ax
    if surf in ROUND and surf not in ("rope", "fur") and ratio < 1.8 and max(v.co.z for v in verts) - min(v.co.z for v in verts) > .15 and abs(ax.z) < .8: ax = Vector((0, 0, 1)); ratio = 1.8   # Stumpf, Stammfuss: breiter als hoch
    if surf in ROUND and ratio > 1.15:
        a = ax.orthogonal().normalized(); b = ax.cross(a); rad = sum(((v.co - c) - ax * (v.co - c).dot(ax)).length for v in verts) / len(verts)
        around = max(1, round(2 * math.pi * rad / tile[1])) if surf != "rope" else max(1, round(2 * math.pi * rad / tile[1]))
        for f in isl:
            cap = abs(f.normal.dot(ax)) > .85; ref = None
            for l in f.loops:
                d = l.vert.co - c
                if cap: l[uv].uv = (d.dot(a) / tile[0] + ou, d.dot(b) / tile[1] + ov); continue
                t = math.atan2(d.dot(b), d.dot(a)) / (2 * math.pi)
                if ref is None: ref = t
                t -= round(t - ref); l[uv].uv = (d.dot(ax) / tile[0] + ou, t * around + ov)
        return ax
    for f in isl:
        n = f.normal
        if surf in GRAIN and ratio > 1.05:
            g = ax - n * ax.dot(n); g = (n.orthogonal() if g.length < .35 else g).normalized()
        elif surf == "shingle": g = n.cross(UP) if abs(n.z) < .999 else Vector((1, 0, 0)); g.normalize()
        else:
            k = max(range(3), key=lambda i: abs(n[i])); g = Vector(((0, 1, 0), (1, 0, 0), (1, 0, 0))[k]); g = (g - n * g.dot(n)).normalized()
        w = n.cross(g)
        for l in f.loops: d = l.vert.co - (c if surf in GRAIN else Vector()); l[uv].uv = (d.dot(g) / tile[0] + ou, d.dot(w) / tile[1] + ov)
    return ax

def _occlusion(tree, p, n, reach, floor):
    t = n.orthogonal().normalized(); b = n.cross(t); hit = 0.0; o = p + n * .004
    for x, y, z in DIRS:
        d = t * x + b * y + n * z; r = tree.ray_cast(o, d, reach); k = 0.0
        if r[0] is not None: k = 1 - (r[3] / reach) ** .7
        if floor is not None and d.z < -.02:
            q = (o.z - floor) / -d.z
            if q < reach * 2: k = max(k, .75 * (1 - max(0, q) / (reach * 2)))
        hit += k * z
    return hit / sum(d[2] for d in DIRS)

def finish(me, name, mats, cards):
    """UV, Farbe und Normalen auf das fertige Mesh legen; mats = Materialnamen in Slot-Reihenfolge, cards aus MeshBuilder.card."""
    rng = random.Random(zlib.crc32(name.encode())); bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bm.normal_update()
    uv = bm.loops.layers.uv.new("UVMap"); col = bm.loops.layers.float_color.new("Col"); surfs = ["cloth" if name in FIGURE_PARTS and m.startswith("PAINT_") else surface_of(m) for m in mats]
    if bm.faces:
        zs = [v.co for v in bm.verts]; size = (Vector((max(c.x for c in zs), max(c.y for c in zs), max(c.z for c in zs))) - Vector((min(c.x for c in zs), min(c.y for c in zs), min(c.z for c in zs)))).length
        reach = min(max(size * .16, .03), .55); tree = BVHTree.FromBMesh(bm); floor = 0.0 if name.startswith(GROUNDED) else None; cache = {}
        for isl in _islands(bm):
            by = {}
            for f in isl: by.setdefault(f.material_index, []).append(f)
            tint = rng.uniform(-1, 1); warm = rng.uniform(-1, 1)
            for mi, faces in by.items():
                s = surfs[mi]; ax = _uv_island(faces, uv, s, rng); amp = TINT.get(s, .03); k = 1 + tint * amp
                rgb = (k * (1 + warm * amp * .22), k, k * (1 - warm * amp * .30))
                for f in faces:
                    es = sorted(e.calc_length() for e in f.edges); edge = 1.0
                    if es[0] < .0125 and (es[-1] > es[0] * 5 or es[-1] < .02) and size > .25: edge = 1.22 if s in GRAIN + ("metal", "plain") else 1.1
                    elif s in GRAIN and abs(f.normal.dot(ax)) > .85: edge = .80
                    for l in f.loops:
                        n = l.vert.normal if f.smooth else f.normal; key = (l.vert.index, round(n.x, 2), round(n.y, 2), round(n.z, 2)); ao = cache.get(key)
                        if ao is None: ao = cache[key] = 1 - AO_STRENGTH * _occlusion(tree, l.vert.co, n, reach, floor)
                        v = BASE * ao * edge; l[col] = (min(1, v * rgb[0]), min(1, v * rgb[1]), min(1, v * rgb[2]), 1)
    normals = {}
    for quad in cards:
        vs = [bm.verts.new(p) for p in quad["p"]]; f = bm.faces.new(vs); f.material_index = quad["m"]; f.smooth = True
        for l, t, c, n in zip(f.loops, quad["uv"], quad["c"], quad["n"]): l[uv].uv = t; l[col] = (*[min(1, BASE * x) for x in c], 1); normals[l.vert] = n
    bm.verts.index_update(); byidx = {v.index: n for v, n in normals.items()}; bm.to_mesh(me); bm.free()
    if byidx:
        me.update(); cn = [Vector(n.vector) for n in me.corner_normals]
        for li, loop in enumerate(me.loops):
            if loop.vertex_index in byidx: cn[li] = byidx[loop.vertex_index]
        me.normals_split_custom_set([tuple(n) for n in cn])
    me.color_attributes.active_color = me.color_attributes["Col"]

def cell_uv(cell, u, v):
    """Atlas 2 x 2 (Feld 0 oben links): u, v 0..1 im Feld."""
    return ((cell % 2 + u) * .5, (1 - cell // 2 + v) * .5)

def _fix_vertex_colors():
    """Blender 5.2: bei export_vertex_color="NAME" bekommt nur das erste Material COLOR_0, alle weiteren waeren reinweiss (io_scene_gltf2,
    primitive_extract.py, Zweig «Using the same Vertex Color»). Schluessel vor dem Schreiben berichtigen; mehrfach aufrufen schadet nicht."""
    from io_scene_gltf2.blender.exp import primitive_extract
    cls = primitive_extract.PrimitiveCreator; key = "_PrimitiveCreator__manage_color_attributes"
    if hasattr(cls, "_vc_fixed"): return
    old = getattr(cls, key)
    def fixed(self):
        for k, v in self.material_idxs_using_vc.items():
            if v is not None and not str(v).startswith("COLOR_"): self.material_idxs_using_vc[k] = "COLOR_0"
        return old(self)
    setattr(cls, key, fixed); cls._vc_fixed = True

def export_glb(path):
    """Auswahl als .glb schreiben (Vertexfarben mit, keine Bilder: die Materialien setzt Godot beim Import, SurfaceImport.gd)."""
    _fix_vertex_colors()
    bpy.ops.export_scene.gltf(filepath=str(path), use_selection=True, export_format="GLB", export_yup=True, export_apply=True,
                              export_vertex_color="NAME", export_vertex_color_name="Col", export_image_format="NONE", export_all_vertex_colors=False)
