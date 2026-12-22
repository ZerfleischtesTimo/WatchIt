"""Smoke Spotters Stylekit: gemeinsame prozedurale Bausteine fuer Blender (bpy 5.x).
Konventionen: Meter, Z-up, Front -Y, Materialien nur PAL_<Name> (data/palette.json) bzw. PAINT_A / PAINT_B.
Alle Bausteine erzeugen geschlossene (manifold) Inseln und haengen sie an ein bmesh an; build_object() erzeugt
daraus ein Objekt mit angewendeten Transforms."""
import json, math, random
from pathlib import Path
import bpy, bmesh
from mathutils import Vector, Matrix
import surfacekit as surf

ROOT = Path(__file__).resolve().parents[2]
PALETTE = json.loads((ROOT / "data" / "palette.json").read_text(encoding="utf-8"))

def hex_to_lin(h):
    h = h.lstrip("#"); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]

def material(name, hex_override=None):
    """PAL_<Name> aus palette.world oder PAINT_A/PAINT_B (Anmal-Slots, Default-Farbe)."""
    if name in bpy.data.materials and hex_override is None:
        return bpy.data.materials[name]
    if name.startswith("PAL_"):
        e = PALETTE["world"][name[4:]]; hx, rough = e["hex"], e["roughness"]
        alpha, emis = e.get("alpha", 1.0), e.get("emission", 0.0)
    else:  # PAINT_A / PAINT_B / Szenen-Varianten
        hx, rough, alpha, emis = hex_override or ("#C9915A" if name.startswith("PAINT_A") else "#EFE6CF"), 0.75, 1.0, 0.0
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    col = hex_to_lin(hex_override or hx)
    b.inputs["Base Color"].default_value = (*col, 1.0)
    b.inputs["Roughness"].default_value = rough
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        b.inputs["Transmission Weight"].default_value = 0.6
    if emis > 0:
        b.inputs["Emission Color"].default_value = (*col, 1.0)
        b.inputs["Emission Strength"].default_value = emis
    m.diffuse_color = (*col, 1.0)
    return m

class MeshBuilder:
    """Sammelt Inseln: jedes Primitive entsteht in einem eigenen temporaeren bmesh (sauber manifold) und wird
    dann ans Haupt-bmesh angehaengt. Material pro Insel."""
    def __init__(self):
        self.bm = bmesh.new(); self.mats = []; self.cards = []
        self._tmp_me = bpy.data.meshes.new("_stylekit_tmp")
    def _mat_index(self, mat):
        if mat not in self.mats: self.mats.append(mat)
        return self.mats.index(mat)
    def _commit(self, tb, mat, matrix=None, flat=False):
        if matrix is not None:
            bmesh.ops.transform(tb, matrix=matrix, verts=tb.verts)
        idx = self._mat_index(mat)
        for f in tb.faces:
            f.material_index = idx; f.smooth = not flat
        tb.to_mesh(self._tmp_me); tb.free()
        self.bm.from_mesh(self._tmp_me)

    # Kanten: Holz, Kisten und Blech sind gesaegt bzw. gekantet, nicht gegossen. Darum flach schattiert und nur eine
    # schmale Fase (bricht das Licht an der Kante, ohne das Teil rund zu machen). Frueher: breite Rundung + weiche
    # Schattierung, das wirkte aufgeblasen (Feedback User 21.12.2026).
    CHAMFER_MAX = 0.008      # m, groesste Fase an Brettern, Balken, Kisten
    BODY_BEVEL_MIN = 0.1     # ab diesem Wert ist die Abschraegung Teil der Form (Karosserie) und bleibt, aber kantig

    def box(self, size, loc=(0, 0, 0), mat="PAL_WoodFresh", bevel=0.02, rot=None, flat=True, segments=1):
        """Kantige Box mit schmaler Fase; size=(x,y,z), loc = Zentrum, rot = 3x3-Matrix um das Zentrum.
        bevel >= BODY_BEVEL_MIN bleibt als sichtbare, einstufige Abschraegung erhalten (z. B. Motorhaube)."""
        tb = bmesh.new()
        bmesh.ops.create_cube(tb, size=1.0)
        bmesh.ops.scale(tb, vec=Vector(size), verts=tb.verts)
        if bevel > 0:
            offset = bevel if bevel >= self.BODY_BEVEL_MIN else min(bevel, self.CHAMFER_MAX)
            bmesh.ops.bevel(tb, geom=list(tb.edges), offset=min(offset, min(size) * 0.45), segments=1,
                            profile=0.5, affect="EDGES", clamp_overlap=True)
        m = Matrix.Translation(Vector(loc)) @ (rot.to_4x4() if rot is not None else Matrix())
        self._commit(tb, mat, m, flat)

    def cone(self, r1, r2, depth, loc=(0, 0, 0), mat="PAL_Bark", segs=8, flat=False, rot=None, jitter=0.0, rng=None):
        """Kegel(stumpf), Unterkante bei loc.z. r2=0 -> Spitze."""
        tb = bmesh.new()
        bmesh.ops.create_cone(tb, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth)
        bmesh.ops.translate(tb, vec=Vector((0, 0, depth / 2)), verts=tb.verts)
        if r2 == 0:
            bmesh.ops.remove_doubles(tb, verts=tb.verts, dist=1e-5)
        if jitter and rng:
            for v in tb.verts:
                if v.co.z < depth - 1e-4:
                    v.co.x += rng.uniform(-jitter, jitter); v.co.y += rng.uniform(-jitter, jitter)
        m = Matrix.Translation(Vector(loc)) @ (rot.to_4x4() if rot is not None else Matrix())
        self._commit(tb, mat, m, flat)

    def lump(self, radius, scale=(1, 1, 1), loc=(0, 0, 0), mat="PAL_Rock", subdiv=1, jitter=0.18, rng=None, flat=True):
        """Facettierter organischer Klumpen (Fels, Busch). Unterseite leicht abgeflacht."""
        tb = bmesh.new(); rng = rng or random.Random(1)
        bmesh.ops.create_icosphere(tb, subdivisions=subdiv, radius=radius)
        for v in tb.verts:
            d = v.co.normalized(); v.co += d * rng.uniform(-jitter, jitter) * radius
            v.co.x *= scale[0]; v.co.y *= scale[1]; v.co.z *= scale[2]
            if v.co.z < -radius * scale[2] * 0.55: v.co.z = -radius * scale[2] * 0.55
        self._commit(tb, mat, Matrix.Translation(Vector(loc)), flat)

    def beam(self, p0, p1, w, h, mat="PAL_WoodWeathered", bevel=0.015, up=(0, 0, 1)):
        """Balken zwischen zwei Punkten (Querschnitt w x h)."""
        p0, p1 = Vector(p0), Vector(p1); d = p1 - p0; L = d.length
        x = d.normalized(); upv = Vector(up)
        if abs(x.dot(upv)) > 0.99: upv = Vector((0, 1, 0))
        y = upv.cross(x).normalized(); z = x.cross(y)
        rot = Matrix((x, y, z)).transposed()
        self.box((L, w, h), loc=(p0 + p1) / 2, mat=mat, bevel=bevel, rot=rot)

    def card(self, pts, uvs, mat, color=(1, 1, 1), normal=None):
        """Blattwerk-Karte (Drei- oder Viereck, beidseitig sichtbar): Eckpunkte, UV je Ecke (surf.cell_uv), Material mit Zweig-Textur.
        color = ein Faktor oder einer je Ecke (innen dunkel, Spitzen hell, bis 1.28); normal = eine Richtung oder eine je Ecke:
        vom Stamm bzw. Kissenmittelpunkt nach aussen, dann ist die Krone weich beleuchtet statt gescheckt."""
        pts = [Vector(p) for p in pts]; k = len(pts)
        c = [color] * k if isinstance(color[0], (int, float)) else list(color)
        if normal is None: normal = (pts[1] - pts[0]).cross(pts[2] - pts[0]).normalized()
        n = [Vector(normal).normalized()] * k if isinstance(normal[0], (int, float)) else [Vector(v).normalized() for v in normal]
        self.cards.append({"p": pts, "uv": list(uvs), "c": c, "n": n, "m": self._mat_index(mat)})

    def strip(self, pts, side, width, cell, mat, color=(.6, 1.1), normal=None, fold=0.0, cols=((1, 1, 1),)):
        """Zweig als gebogener Streifen entlang der Punkte `pts` (Ansatz zuerst): `side` = Querrichtung, width = Breite in Metern,
        cell = Atlasfeld 0..3, color = Helligkeit am Ansatz und an der Spitze. fold > 0 knickt beide Haelften um fold * Breite nach
        unten (Dachform, 4 Dreiecke je Abschnitt statt 2). normal wie bei card, sonst quer zum Streifen."""
        pts = [Vector(p) for p in pts]; side = Vector(side).normalized(); n = len(pts) - 1; tint = cols[0]
        L = [0.0]
        for a, b in zip(pts[:-1], pts[1:]): L.append(L[-1] + (b - a).length)
        def at(i, v):
            d = (pts[min(i + 1, n)] - pts[max(i - 1, 0)]).normalized(); up = side.cross(d).normalized(); up = up if up.z >= 0 else -up
            f = color[0] + (color[1] - color[0]) * L[i] / L[-1]
            return pts[i] + side * (width * (v - .5)) - up * (fold * width * abs(v - .5) * 2), surf.cell_uv(cell, .015 + .97 * L[i] / L[-1], v), tuple(f * t for t in tint), (normal or up)
        for i in range(n):
            for v0, v1 in (((0.0, .5), (.5, 1.0)) if fold else ((0.0, 1.0),)):
                q = [at(i, v0), at(i + 1, v0), at(i + 1, v1), at(i, v1)]
                self.card([x[0] for x in q], [x[1] for x in q], mat, [x[2] for x in q], [x[3] for x in q])

    def build_object(self, name, collection=None):
        me = bpy.data.meshes.new(name)
        bmesh.ops.recalc_face_normals(self.bm, faces=self.bm.faces)
        self.bm.to_mesh(me); self.bm.free()
        bpy.data.meshes.remove(self._tmp_me)
        for m in self.mats: me.materials.append(material(m))
        surf.finish(me, name, self.mats, self.cards)
        ob = bpy.data.objects.new(name, me)
        (collection or bpy.context.scene.collection).objects.link(ob)
        return ob

def clear_scene():
    for ob in list(bpy.data.objects): bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.cameras, bpy.data.lights, bpy.data.images):
        for d in list(coll):
            if d.users == 0: coll.remove(d)

def export_asset(ob, out_dir):
    """Speichert <name>.glb und <name>.blend (nur dieses Objekt)."""
    out_dir = Path(out_dir); out_dir.mkdir(parents=True, exist_ok=True)
    for o in bpy.context.scene.objects: o.select_set(False)
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    surf.export_glb(out_dir / f"{ob.name}.glb")
    bpy.data.libraries.write(str(out_dir / f"{ob.name}.blend"), {ob}, fake_user=True)
