"""Werkzeuge (data/equipment.json -> tools), Trag-Gegenstaende (data/materials.json -> materials, food), Rucksack und
Werkzeugstaender, Kochstelle (Dreibein, Grillrost). Jede Funktion gibt ein Objekt zurueck. Meter, Z-up, Front -Y, nur Palettenmaterial PAL_*.

Pivot:
- SM_Tool_*: Griffpunkt (dort packt die Hand zu) im Ursprung, Kopf nach +Z, Schneide bzw. Front nach -Y.
  Ausnahme SM_Tool_SpottingScope (stationaer, steht auf einem Dreibein): Pivot Boden-Mitte.
- SM_Item_*, SM_Prop_*: Boden-Mitte.

Stil ab 22.12.2026 (docs/art/stil_reich.md): Werkzeuge haelt man gross vor der Kamera. Gedrehtes und Geschmiedetes ist rund und glatt
schattiert (16 bis 24 Segmente), harte Kanten bleiben hart: jede Insel bekommt scharfe Kanten nach Winkel (Formen-Baukasten unten).
Der Baukasten wird auch von assets_character.py, assets_vehicle.py und assets_birds.py benutzt. Aufruf ueber tools/blender/export_tools.py."""
import math, random
import bpy, bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree
from stylekit import MeshBuilder, material, surf
from assets_camp import _rot, _mat4, _finish, lathe, rod, prism, gbox, lump, octa, YZ_ALONG_X
from assets_stone import chip_stone, moss_pad

TAU = math.tau
ALONG_NEG_Y = _rot("X", 90)    # lokale Z-Achse eines Drehkoerpers -> Welt -Y (nach vorn)
ALONG_POS_Y = _rot("X", -90)   # -> Welt +Y (zum Auge)
ALONG_X = _rot("Y", 90)        # -> Welt +X
ALONG_NEG_X = _rot("Y", -90)   # -> Welt -X
FACE_FRONT = _rot("X", 90)     # Flaeche in XY -> steht aufrecht und schaut nach -Y (x bleibt rechts, y wird hoch)
FACE_BACK = _rot("Z", 180) @ _rot("X", 90)      # wie oben, schaut nach +Y
FACE_LEFT = _rot("Z", 90) @ _rot("X", 90)       # schaut nach +X
FACE_RIGHT = _rot("Z", -90) @ _rot("X", 90)     # schaut nach -X

# --- Formen-Baukasten -------------------------------------------------------------------------------------------------
def spline(pts, sub=4, closed=False):
    """Weiche Kurve (Catmull-Rom) durch alle Punkte. Punkte sind Tupel beliebiger Laenge, z. B. (x, y, z) oder (x, y, z, Radius)."""
    P = [tuple(p) for p in pts]; n = len(P); out = []
    if n < 3 or sub < 2: return P
    for i in range(n if closed else n - 1):
        b, c = P[i], P[(i + 1) % n]
        a = P[i - 1] if closed or i > 0 else tuple(2 * x - y for x, y in zip(b, c))
        d = P[(i + 2) % n] if closed or i < n - 2 else tuple(2 * y - x for x, y in zip(b, c))
        for k in range(sub):
            t = k / sub
            out.append(tuple(.5 * (2 * q + (r - p) * t + (2 * p - 5 * q + 4 * r - s) * t * t + (-p + 3 * q - 3 * r + s) * t ** 3) for p, q, r, s in zip(a, b, c, d)))
    if not closed: out.append(P[-1])
    return out

def _commit(mb, tb, M=None, sharp=38.0):
    """Insel mit Material je Flaeche anhaengen. sharp = Winkel in Grad, ab dem eine Kante hart bleibt (0 = alles flach)."""
    if M is not None: bmesh.ops.transform(tb, matrix=M, verts=tb.verts)
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces); tb.normal_update(); lim = math.radians(sharp)
    for f in tb.faces: f.smooth = sharp > 0
    for e in tb.edges:
        if len(e.link_faces) == 2: e.smooth = e.link_faces[0].normal.angle(e.link_faces[1].normal, 0.0) <= lim
    tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)

def skin(mb, rings, mat, sharp=38.0, cap0=None, cap1=None, closed=False, M=None):
    """Haut ueber Ringe gleicher Punktzahl (ein Ring aus einem Punkt = Pol). mat = Name oder mat(j, k) je Feld zwischen Ring j und j+1.
    cap0 / cap1 = Material der Endflaechen (Vorgabe: Material des Nachbarfelds). closed: letzter Ring haengt am ersten."""
    tb = bmesh.new(); fm = mat if callable(mat) else (lambda j, k: mat); V = [[tb.verts.new(Vector(p)) for p in r] for r in rings]
    n = max(len(r) for r in rings); m = len(V)
    def face(vs, name): tb.faces.new(vs).material_index = mb._mat_index(name)
    for j in range(m if closed else m - 1):
        a, b = V[j], V[(j + 1) % m]
        for k in range(n):
            l = (k + 1) % n
            if len(a) == 1: face((a[0], b[l], b[k]), fm(j, k))
            elif len(b) == 1: face((a[k], a[l], b[0]), fm(j, k))
            else: face((a[k], a[l], b[l], b[k]), fm(j, k))
    if not closed:
        if len(V[0]) > 1: face(V[0][::-1], cap0 or fm(0, 0))
        if len(V[-1]) > 1: face(V[-1], cap1 or fm(m - 2, 0))
    _commit(mb, tb, M, sharp)

def oval(c, u, w, ru, rw, n=16, e=2.0, ph=0.0):
    """Ring um c in der Ebene u/w: Ellipse (e = 2) bis gerundetes Rechteck (e = 4 bis 8)."""
    c, u, w = Vector(c), Vector(u), Vector(w); out = []
    for i in range(n):
        a = ph + TAU * i / n; x, y = math.cos(a), math.sin(a)
        if e != 2.0: x = math.copysign(abs(x) ** (2 / e), x); y = math.copysign(abs(y) ** (2 / e), y)
        out.append(c + u * (ru * x) + w * (rw * y))
    return out

def turn(mb, prof, mat, segs=20, M=None, ph=0.0, sharp=38.0, sx=1.0, sy=1.0, wob=0.0, rng=None):
    """Drehkoerper um lokal Z, prof = [(Radius, z), ...]; Radius 0 am Ende = Pol. mat auch als mat(j, k). wob = Unregelmaessigkeit."""
    rings = []
    for r, z in prof:
        if r < 1e-6: rings.append([(0, 0, z)]); continue
        rings.append([(sx * r * f * math.cos(ph + TAU * i / segs), sy * r * f * math.sin(ph + TAU * i / segs), z + (rng.uniform(-wob, wob) * r if wob else 0))
                      for i in range(segs) for f in ((1 + rng.uniform(-wob, wob)) if wob else 1.0,)])
    skin(mb, rings, mat, sharp, M=M)

def bead(r, z0, z1, c=0.001):
    """Profil einer Scheibe mit gebrochenen Kanten."""
    return [(r - c, z0), (r, z0 + c), (r, z1 - c), (r - c, z1)]

def ribbed(mb, r0, r1, n, z0, z1, mat, M=None):
    """Raendelrad: Scheibe mit n spitzen Rippen (Radius wechselt zwischen r0 und r1), flach schattiert."""
    ring = lambda z: [((r1 if i % 2 else r0) * math.cos(math.pi * i / n), (r1 if i % 2 else r0) * math.sin(math.pi * i / n), z) for i in range(2 * n)]
    skin(mb, [ring(z0), ring(z1)], mat, 0, M=M)

def ball(mb, r, loc, mat, segs=12, rings=7, scale=(1, 1, 1), rot=None, wob=0.0, rng=None, sharp=60.0):
    """Kugel bzw. Ellipsoid aus Laengs- und Querringen, mat auch als mat(j, k) (j = Reihe von unten)."""
    prof = [(r * math.sin(math.pi * i / rings) if 0 < i < rings else 0.0, -r * math.cos(math.pi * i / rings)) for i in range(rings + 1)]
    turn(mb, prof, mat, segs, _mat4(loc, rot) @ Matrix.Diagonal((*scale, 1.0)), sharp=sharp, wob=wob, rng=rng)

def sweep(mb, pts, r, mat, segs=10, sub=4, ry=None, side=None, closed=False, e=2.0, sharp=38.0, ph=0.0, cap=None):
    """Rohr, Kabel, Griff, Riemen entlang einer weichen Kurve. pts = (x, y, z) oder (x, y, z, ru, rw) mit eigenem Halbmass je Punkt;
    r / ry = Halbmass in Richtung side bzw. quer dazu. segs = 4: Rechteckprofil (Riemen). side fest vorgeben haelt Riemen flach."""
    ry = r if ry is None else ry; P = [tuple(p) if len(p) == 5 else (*p, r, ry) for p in pts]; P = spline(P, sub, closed); n = len(P)
    C = [Vector(p[:3]) for p in P]; rings = []; u = None
    T = [((C[(i + 1) % n] - C[i - 1]) if closed or 0 < i < n - 1 else (C[1] - C[0] if i == 0 else C[-1] - C[-2])).normalized() for i in range(n)]
    for i in range(n):
        ref = Vector(side) if side is not None else (u if u is not None else (Vector((1, 0, 0)) if abs(T[0].x) < .8 else Vector((0, 1, 0))))
        v = ref - T[i] * ref.dot(T[i]); u = v.normalized() if v.length > 1e-4 else (u or T[i].orthogonal().normalized())
        w = T[i].cross(u); ru, rw = P[i][3], P[i][4]
        if segs == 4: rings.append([C[i] + u * (a * ru) + w * (b * rw) for a, b in ((1, 1), (-1, 1), (-1, -1), (1, -1))])
        else: rings.append(oval(C[i], u, w, ru, rw, segs, e, ph))
    if closed and side is None:                                   # Restverdrehung des mitlaufenden Rahmens: Ring so weit weiterzaehlen, dass er passt
        off = min(range(segs), key=lambda s: sum((rings[-1][(k + s) % segs] - rings[0][k]).length for k in range(0, segs, 2)))
        if off:
            for i in range(n):
                s = off * i / n; k0 = math.floor(s); f = s - k0; q = rings[i]
                rings[i] = [q[(k + k0) % segs].lerp(q[(k + k0 + 1) % segs], f) for k in range(segs)]
    skin(mb, rings, mat, sharp, cap, cap, closed)

def rbox(mb, size, loc, mat, r=0.004, segs=2, rot=None, shape=None, sharp=30.0):
    """Gegossenes, gepresstes oder vernaehtes Gehaeuse: Quader mit runden Kanten (r). shape(v) verformt vorher die Ecken (Koordinaten -0.5..0.5 mal Groesse).
    Fuer Holz und Blech weiter mb.box (schmale Fase)."""
    tb = bmesh.new(); bmesh.ops.create_cube(tb, size=1.0); bmesh.ops.scale(tb, vec=Vector(size), verts=tb.verts)
    if shape:
        for v in tb.verts: v.co = Vector(shape(v.co))
    if r > 0: bmesh.ops.bevel(tb, geom=list(tb.edges), offset=min(r, min(size) * .49), segments=segs, profile=.5, affect="EDGES", clamp_overlap=True)
    for f in tb.faces: f.material_index = mb._mat_index(mat)
    _commit(mb, tb, _mat4(loc, rot), sharp if segs > 1 else 0)

def plate(mb, outline, t, mat, M=None, holes=(), ch=0.0, sharp=0.0, z0=0.0):
    """Blech, Leder, Brett: Umriss (XY) mit Dicke t entlang +Z ab z0, holes = Umrisse echter Ausschnitte, ch = Fase an den Aussenkanten."""
    tb = bmesh.new(); loops = [[tb.verts.new((x, y, z0)) for x, y in lp] for lp in (outline, *holes)]
    if holes:
        es = [tb.edges.new((lp[i - 1], lp[i])) for lp in loops for i in range(len(lp))]
        bmesh.ops.triangle_fill(tb, use_beauty=True, use_dissolve=False, edges=es, normal=(0, 0, 1)); base = list(tb.faces)
    else: base = [tb.faces.new(loops[0])]
    top = {v: tb.verts.new((v.co.x, v.co.y, z0 + t)) for lp in loops for v in lp}
    for f in base: tb.faces.new([top[v] for v in f.verts])
    rim = []
    for lp in loops:
        for i in range(len(lp)):
            a, b = lp[i - 1], lp[i]; f = tb.faces.new((a, b, top[b], top[a])); rim += [f.edges[0], f.edges[2]]
    if ch > 0:
        bmesh.ops.recalc_face_normals(tb, faces=tb.faces)
        bmesh.ops.bevel(tb, geom=rim, offset=ch, segments=1, profile=.5, affect="EDGES", clamp_overlap=True)
    for f in tb.faces: f.material_index = mb._mat_index(mat)
    _commit(mb, tb, M, sharp)

def arc(cx, cy, r, a0, a1, n, ry=None):
    """n + 1 Punkte auf einem Bogen (Grad)."""
    return [(cx + r * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + (ry or r) * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]

def circle(cx, cy, r, n=16, ph=0.0): return [(cx + r * math.cos(ph + TAU * i / n), cy + r * math.sin(ph + TAU * i / n)) for i in range(n)]

def rrect(w, h, r, n=3, cx=0.0, cy=0.0):
    """Rechteck mit runden Ecken als Umriss."""
    x, y = w / 2 - r, h / 2 - r
    return arc(cx + x, cy + y, r, 0, 90, n) + arc(cx - x, cy + y, r, 90, 180, n) + arc(cx - x, cy - y, r, 180, 270, n) + arc(cx + x, cy - y, r, 270, 360, n)

def at(loc, rot=None): return _mat4(loc, rot)

def facing(p, n, up=(0, 0, 1)):
    """Matrix einer kleinen Flaeche bei p, die nach n schaut (lokal Z = n, lokal Y moeglichst up)."""
    z = Vector(n).normalized(); u = Vector(up); u = Vector((0, 1, 0)) if abs(z.dot(u)) > .98 else u; x = u.cross(z).normalized(); y = z.cross(x)
    return Matrix.Translation(Vector(p)) @ Matrix((x, y, z)).transposed().to_4x4()

def screw(mb, M, r, mat="PAL_Brass", turn_deg=30.0, h=None, segs=10):
    """Schlitzschraube: zwei halbe Koepfe mit echtem Spalt ueber einer dunklen Scheibe. M: lokal Z = nach aussen, Ursprung auf der Oberflaeche."""
    h = h or r * .45; R = M @ _rot("Z", turn_deg).to_4x4(); g = r * .13
    turn(mb, [(r * .9, -h * .3), (r * .9, h * .25)], "PAL_MetalDark", segs, R)
    for s in (0, 180):
        a0 = math.degrees(math.asin(g / r)); pts = arc(0, 0, r, a0, 180 - a0, segs // 2)
        plate(mb, pts, h * .75, mat, R @ _rot("Z", s).to_4x4(), z0=h * .25)

def rivet(mb, M, r, mat="PAL_Brass", segs=8):
    """Niet oder Nagelkopf: flache Kuppe."""
    turn(mb, [(r, -r * .3), (r * .9, r * .22), (0, r * .52)], mat, segs, M, sharp=60)

def hexnut(mb, M, r, h, mat="PAL_Steel", bolt="PAL_MetalDark"):
    turn(mb, [(r * .92, -.0005), (r, h * .12), (r, h * .88), (r * .9, h)], mat, 6, M, sharp=20)
    if bolt: turn(mb, [(r * .5, h * .5), (r * .5, h * 1.35), (r * .4, h * 1.5)], bolt, 8, M)

STROKES = {"A": "00 03 14 23 20|02 22", "B": "00 04 14 23 12 02|12 21 10 00", "C": "23 14 03 01 10 21", "D": "00 04 14 23 21 10 00", "E": "20 00 04 24|02 12", "F": "00 04 24|02 12",
           "G": "23 14 03 01 10 21 22 12", "H": "00 04|20 24|02 22", "I": "10 14", "K": "00 04|24 02 20", "L": "04 00 20", "M": "00 04 12 24 20", "N": "00 04 20 24", "O": "01 03 14 23 21 10 01",
           "P": "00 04 14 23 12 02", "R": "00 04 14 23 12 02|12 20", "S": "23 14 03 21 10 01", "T": "04 24|14 10", "U": "04 01 10 21 24", "V": "04 10 24", "W": "04 00 12 20 24", "X": "00 24|04 20",
           "Z": "04 24 00 20", "0": "01 03 14 23 21 10 01", "1": "03 14 10", "2": "03 14 23 00 20", "3": "04 24 12 21 10 01", "4": "14 01 21|23 20", "5": "24 04 02 12 21 10 00", "6": "24 03 01 10 21 12 02",
           "7": "04 24 10", "8": "02 13 24 04 13 22 20 00 02", "9": "20 23 14 03 12 23", "-": "02 22", ".": "10 11", "+": "02 22|11 13"}
def text(mb, s, size, M, mat, w=0.16, t=0.0006, tree=None):
    """Aufdruck oder Gravur aus duennen Strichen (Strichschrift), mittig auf M, liegt t auf. tree: Striche folgen der Oberflaeche."""
    u = size / 4; x0 = -(len(s) * 3 - 1) * u / 2; hw = size * w / 2
    for i, ch in enumerate(s.upper()):
        for line in STROKES.get(ch, "").split("|"):
            q = [Vector((x0 + (i * 3 + int(p[0])) * u, (int(p[1]) - 2) * u)) for p in line.split()]
            for a, b in zip(q, q[1:]):
                d = (b - a).normalized(); n = Vector((-d.y, d.x)) * hw; a, b = a - d * hw * .8, b + d * hw * .8
                pts = [a - n, b - n, b + n, a + n]
                if tree is None: plate(mb, [tuple(p) for p in pts], t * 1.6, mat, M, z0=-t * .6)
                else: patch(mb, M, 1, 1, mat, lift=t, nx=1, ny=1, tree=tree, sink=t * .8, shape=lambda x, y, p=pts: tuple(p[0].lerp(p[1], x).lerp(p[3].lerp(p[2], x), y)))

def tree_of(mb):
    """Trefferbaum ueber alles bisher Gebaute (fuer patch, strap, text)."""
    return BVHTree.FromBMesh(mb.bm)

def patch(mb, M, w, h, mat, lift=0.002, nx=4, ny=3, shape=None, tree=None, sink=0.002, puff=0.0, dist=0.5, sharp=50.0, blend=0.5):
    """Aufgesetztes Stueck (Tasche, Etikett, Kragen, Lackabplatzer), das der Oberflaeche folgt: Raster w x h in der XY-Ebene von M,
    entlang -Z von M auf das Gebaute gelegt. lift = Dicke, puff = Woelbung in der Mitte, shape(s, t) -> (x, y) fuer andere Umrisse (s, t = 0..1)."""
    tree = tree or tree_of(mb); D = -(M.to_3x3() @ Vector((0, 0, 1))).normalized(); O, I = [], []
    for j in range(ny + 1):
        for i in range(nx + 1):
            s, t = i / nx, j / ny; x, y = shape(s, t) if shape else ((s - .5) * w, (t - .5) * h)
            o = M @ Vector((x, y, 0)); p, n, _, _ = tree.ray_cast(o, D, dist)
            if p is None: p, n, _, _ = tree.find_nearest(o)
            if n.dot(D) > 0: n = -n
            N = (n * blend - D * (1 - blend)).normalized(); b = (1 - (2 * s - 1) ** 2) * (1 - (2 * t - 1) ** 2)
            O.append(p + N * (lift + puff * b ** .5)); I.append(p - N * sink)
    tb = bmesh.new(); vo = [tb.verts.new(v) for v in O]; vi = [tb.verts.new(v) for v in I]; c = nx + 1
    for j in range(ny):
        for i in range(nx):
            a, b, d, e = j * c + i, j * c + i + 1, (j + 1) * c + i + 1, (j + 1) * c + i
            tb.faces.new((vo[a], vo[b], vo[d], vo[e])); tb.faces.new((vi[e], vi[d], vi[b], vi[a]))
    rim = [i for i in range(c)] + [j * c + nx for j in range(1, ny + 1)] + [ny * c + i for i in range(nx - 1, -1, -1)] + [j * c for j in range(ny - 1, 0, -1)]
    for a, b in zip(rim, rim[1:] + rim[:1]): tb.faces.new((vi[a], vi[b], vo[b], vo[a]))
    for f in tb.faces: f.material_index = mb._mat_index(mat)
    _commit(mb, tb, None, sharp)

def strap(mb, rays, w, t, mat, side=(1, 0, 0), tree=None, sink=0.002, closed=False, sharp=50.0):
    """Riemen, der auf der Oberflaeche liegt. rays = [(Startpunkt, Richtung)]: Mittellinie, je Punkt auf das Gebaute geworfen; w = Breite entlang side."""
    tree = tree or tree_of(mb); S = Vector(side).normalized(); rings = []
    for o, d in rays:
        d = Vector(d).normalized(); r = []
        for k in (-1, 0, 1):
            q = Vector(o) + S * (k * w / 2); p, n, _, _ = tree.ray_cast(q, d, 1.0)
            if p is None: p, n, _, _ = tree.find_nearest(q)
            r.append(p)
        rings.append([r[0] + d * sink, r[0] - d * t, r[1] - d * (t * 1.15), r[2] - d * t, r[2] + d * sink])
    skin(mb, rings, mat, sharp, closed=closed)

def outward(bm):
    """Jede Insel mit negativem Volumen umdrehen (Blenders Normalen-Automatik irrt sich bei duennen, gewoelbten Plaettchen)."""
    seen = set()
    for f0 in bm.faces:
        if f0 in seen: continue
        stack = [f0]; seen.add(f0); isl = []; vol = 0.0; o = f0.verts[0].co
        while stack:
            g = stack.pop(); isl.append(g); c = [v.co - o for v in g.verts]; vol += sum(c[0].dot(c[i].cross(c[i + 1])) for i in range(1, len(c) - 1))
            for e in g.edges:
                for h in e.link_faces:
                    if h not in seen: seen.add(h); stack.append(h)
        if vol < 0: bmesh.ops.reverse_faces(bm, faces=isl)

def done(mb, name):
    """Objekt bauen wie MeshBuilder.build_object, aber mit sicheren Normalen; danach Vertexfarben an glatten Uebergaengen mitteln
    (surfacekit faerbt je Flaeche, auf Rundem gaebe das Flecken)."""
    me = bpy.data.meshes.new(name); bmesh.ops.recalc_face_normals(mb.bm, faces=mb.bm.faces); outward(mb.bm)
    mb.bm.to_mesh(me); mb.bm.free(); bpy.data.meshes.remove(mb._tmp_me)
    for m in mb.mats: me.materials.append(material(m))
    surf.finish(me, name, mb.mats, mb.cards); ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    col = me.color_attributes["Col"].data; acc = {}
    nor = [tuple(round(x, 2) for x in c.vector) for c in me.corner_normals]
    for p in me.polygons:
        if p.use_smooth:
            for li in p.loop_indices: acc.setdefault((me.loops[li].vertex_index, p.material_index, nor[li]), []).append(li)
    for ls in acc.values():
        if len(ls) > 1:
            c = [sum(col[l].color[k] for l in ls) / len(ls) for k in range(4)]
            for l in ls: col[l].color = c
    return ob

def dome(mb, r, h, z, mat, M=None, segs=18, back=0.0015):
    """Linse: gewoelbte Scheibe mit Rueckseite."""
    turn(mb, [(r, z - back), (r, z), (r * .72, z + h * .55), (r * .38, z + h * .88), (0, z + h)], mat, segs, M, sharp=60)

def ring_band(mb, r, w, t, z, mat, M=None, segs=16, sx=1.0, sy=1.0):
    """Offener Ring (Band, Fassung) mit Wandstaerke: innen r, aussen r + t, Hoehe w ab z."""
    q = [(r, z), (r + t, z), (r + t, z + w), (r, z + w)]
    skin(mb, [[(sx * a * math.cos(TAU * i / segs), sy * a * math.sin(TAU * i / segs), b) for a, b in q] for i in range(segs)], mat, 38, closed=True, M=M)

def torus(mb, R, r, mat, M=None, segs=16, sides=6, sx=1.0):
    skin(mb, [[((R + r * math.cos(TAU * k / sides)) * math.cos(TAU * i / segs) * sx, (R + r * math.cos(TAU * k / sides)) * math.sin(TAU * i / segs), r * math.sin(TAU * k / sides))
               for k in range(sides)] for i in range(segs)], mat, 80, closed=True, M=M)

# --- Aeltere kantige Bausteine (Staender, Dreibein) --------------------------------------------------------------------
def hull(mb, pts, mat, M=None, ground=None):
    """Konvexe Huelle der Punkte als geschlossene, flach schattierte Insel (Keile, Klingen, Koepfe)."""
    tb = bmesh.new()
    bmesh.ops.convex_hull(tb, input=[tb.verts.new(p) for p in pts])
    loose = [v for v in tb.verts if not v.link_faces]
    if loose: bmesh.ops.delete(tb, geom=loose, context="VERTS")
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces)
    return _finish(mb, tb, mat, M, True, ground)

# --- Werkzeuge: gemeinsame Teile --------------------------------------------------------------------------------------
class Shaft:
    """Geschwungener Stiel entlang Z mit ovalem Querschnitt: secs = [(z, Mitte y, Halbmass x, Halbmass y), ...] von unten nach oben."""
    def __init__(self, secs, sub=3): self.P = spline(secs, sub)
    def __call__(self, z):
        for a, b in zip(self.P, self.P[1:]):
            if z <= b[0]:
                k = max(0.0, (z - a[0]) / max(b[0] - a[0], 1e-9)); return tuple(p + (q - p) * k for p, q in zip(a, b))
        return self.P[-1]
    def ring(self, z, d=0.0, n=16, e=2.3, tilt=0.0):
        """Querschnitt in Hoehe z, um d nach aussen versetzt; tilt = Schraeglage in Metern (Wicklung)."""
        _, y, rx, ry = self(z); q = oval((0, y, z), (1, 0, 0), (0, 1, 0), rx + d, ry + d, n, e)
        if tilt:
            for i, p in enumerate(q): p.z += tilt * math.cos(TAU * i / n); p.y += self(p.z)[1] - y
        return q
    def build(self, mb, mat, n=16, e=2.3, end="PAL_WoodEnd", cuts=()):
        """cuts = Hoehen, an denen eine Wicklung endet: eigene Ringe dort halten die Verschattung unter der Wicklung aus dem sichtbaren Holz."""
        zs = sorted([p[0] for p in self.P if all(abs(p[0] - c) > .004 for c in cuts)] + [c + d for c in cuts for d in (-.0025, .0025)]); r = [self.ring(z, 0, n, e) for z in zs]
        lo, hi = self.ring(zs[0], -.003, n, e), self.ring(zs[-1], -.002, n, e)
        for p in lo: p.z -= .003
        for p in hi: p.z += .002
        skin(mb, [lo, *r, hi], mat, 42, end, end)
    def wrap(self, mb, z0, z1, turns, mat="PAL_Leather", n=16, t=0.0022, e=2.3):
        """Lederband, schraeg ueberlappend gewickelt: jede Windung steigt an und faellt mit kleiner Kante auf die naechste."""
        h = (z1 - z0) / turns; rings = [self.ring(z0, -.001, n, e)]
        for k in range(turns):
            za = z0 + k * h; rings += [self.ring(za + h * .04, t * .45, n, e, h * .3 if 0 < k else 0), self.ring(za + h * .55, t * .95, n, e, h * .3), self.ring(za + h * .93, t, n, e, h * .3 if k < turns - 1 else 0)]
        rings.append(self.ring(z1, -.001, n, e)); skin(mb, rings, mat, 32)

def forged(mb, secs, mats, m=6, M=None, sharp=34.0, edge=0.74):
    """Geschmiedeter Kopf entlang Y: secs = [(y, halbe Dicke, z unten, z oben, Bogen in y)], m Felder in der Hoehe. mats[j] = Material zwischen
    Schnitt j und j+1. Bogen: Mitte bleibt, oberes und unteres Ende wandern um den Wert (runde Schneide, wellige Schliffgrenze)."""
    rings = []
    for y, hx, z0, z1, bow in secs:
        side = [(hx * (edge if i in (0, m) else 1.0), y + bow * (2 * i / m - 1) ** 2, z0 + (z1 - z0) * i / m) for i in range(m + 1)]
        rings.append(side + [(-x, yy, z) for x, yy, z in reversed(side)])
    skin(mb, rings, lambda j, k: mats[min(j, len(mats) - 1)], sharp, M=M)

def lens_tube(mb, M, r, length, mat, glass="PAL_LensBlue", inset=0.010, wall=0.004, r_back=None, segs=20, knurl=None, trim=None, trim_z=0.82):
    """Optikrohr entlang lokal Z: konischer Ansatz, Zierring, tiefer dunkler Trichter, gewoelbte Linse. knurl = (z0, z1) Raendelring."""
    b = r_back or r; L = length
    turn(mb, [(b, 0), (b, L * .08), (r * .97, L * .34), (r * .97, L * .86), (r, L * .88), (r, L - .0015), (r - .0015, L), (r - wall, L), (r - wall, L - inset)], mat, segs, M)
    turn(mb, [(r - wall - .0004, L - inset - .002), (r - wall - .0004, L - .0035), (r - wall - .0028, L - .0035), (r - wall - .0050, L - inset + .0015)], "PAL_Rubber", segs, M)
    dome(mb, r - wall - .0052, r * .16, L - inset + .0012, glass, M, segs)
    if knurl: ribbed(mb, r * 1.02, r * 1.02 + .0014, max(12, segs), knurl[0], knurl[1], "PAL_Rubber", M)
    if trim: turn(mb, bead(r * 1.012, L * trim_z, L * trim_z + .003, .0005), trim, segs, M)

# --- Werkzeuge (Pivot = Griffpunkt) -----------------------------------------------------------------------------------
def axe(name="SM_Tool_Axe"):
    """Faellaxt, 0.74 m: geschwungener Eschenstiel mit Knauf, Lederwicklung mit Messingnaegeln, geschmiedeter Kopf mit Wange, Bart und
    bogenfoermiger, hell geschliffener Schneide, Holz- und Stahlkeil im Auge, Schmiedezeichen, Scharten im Blatt."""
    mb = MeshBuilder(); rng = random.Random(3)
    s = Shaft([(-.200, .014, .0135, .021), (-.186, .011, .0165, .0285), (-.165, .006, .0152, .0262), (-.125, .001, .0135, .0195), (-.05, -.001, .0135, .0185), (.06, .002, .0138, .0195),
               (.20, .005, .0140, .0208), (.33, .003, .0142, .0215), (.43, .000, .0148, .0225), (.515, .000, .0132, .0215)])
    s.build(mb, "PAL_WoodFresh", cuts=(-.098, .062)); s.wrap(mb, -.098, .062, 8)
    for z in (-.0955, .0595):
        for a in (0, 90, 180, 270):
            _, y, rx, ry = s(z); c, d = math.cos(math.radians(a)), math.sin(math.radians(a))
            rivet(mb, facing((c * (rx + .0016), y + d * (ry + .0016), z), (c, d, 0)), .0028)
    # Kopf: Nacken, Auge, Wange, Schliff
    dk, st = "PAL_MetalDark", "PAL_Steel"
    forged(mb, [(.0415, .0165, .425, .497, 0), (.0385, .0195, .421, .501, 0), (.029, .0205, .418, .504, 0), (.012, .0225, .417, .505, 0), (-.010, .0222, .416, .505, 0), (-.026, .0178, .414, .506, 0),
                (-.045, .0118, .409, .509, 0), (-.070, .0082, .399, .515, .002), (-.092, .0060, .388, .523, .006), (-.099, .0056, .384, .527, .010), (-.118, .0020, .379, .533, .014), (-.128, .0003, .377, .535, .016)],
           [st, dk, dk, dk, dk, dk, dk, dk, st, st, st], m=8)
    # Stahlband am Nacken blank geschlagen, Keile im Auge
    plate(mb, [(-.0035, -.017), (.0035, -.017), (.0035, .017), (-.0035, .017)], .0035, "PAL_WoodDark", at((0, 0, .5165), _rot("Z", 0)))
    plate(mb, [(-.010, -.0018), (.010, -.0018), (.010, .0018), (-.010, .0018)], .0042, st, at((0, .002, .5165), _rot("Z", 8)))
    tr = tree_of(mb)
    for sx, F in ((1, FACE_LEFT), (-1, FACE_RIGHT)):                                            # Schmiedezeichen: Tanne im Schild
        M = at((sx * .06, -.049, .462), F)
        patch(mb, M, .030, .034, "PAL_MetalGrey", .0005, 4, 4, tree=tr, sink=.0006, shape=lambda a, b: ((a - .5) * .028 * (1 if b > .4 else .35 + 1.6 * b), (b - .5) * .034))
        t2 = tree_of(mb)
        for k in range(3): patch(mb, M, 1, 1, "PAL_WoodCharred", .0005, 2, 1, tree=t2, sink=.0003, shape=lambda a, b, k=k: ((a - .5) * (.016 - .004 * k) * (1 - b), -.009 + k * .006 + b * .008))
        for k in range(5):                                                                      # Scharten und Kratzer
            z = rng.uniform(.40, .51); y = rng.uniform(-.092, -.066); a = rng.uniform(-.5, .5); L = rng.uniform(.006, .014)
            patch(mb, at((sx * .06, y, z), F @ _rot("Z", math.degrees(a))), L, .0011, "PAL_MetalGrey", .0003, 1, 1, tree=tr, sink=.0004)
    # Lederschlaufe am Knauf
    sweep(mb, [(.0155, .012, -.176), (.024, .016, -.190), (.022, .026, -.222), (.004, .034, -.238), (-.014, .028, -.224), (-.021, .016, -.192), (-.0155, .012, -.176)], .0022, "PAL_Leather", 6, 3)
    return done(mb, name)

def pickaxe(name="SM_Tool_Pickaxe"):
    """Spitzhacke (Kreuzpickel), 0.91 m, Kopf 0.53 m: geschmiedete Spitze nach vorn, Querschneide nach hinten, beide im Bogen nach unten
    gezogen, Auge mit Bund und Lappen, Stiel wird zum Kopf dicker; Lederwicklung, Eisenring gegen Risse, Kerben im Holz."""
    mb = MeshBuilder(); rng = random.Random(5); dk, st = "PAL_MetalDark", "PAL_Steel"
    s = Shaft([(-.268, .002, .0150, .0205), (-.250, .002, .0178, .0240), (-.225, .001, .0165, .0222), (-.17, 0, .0150, .0195), (0, 0, .0148, .0190), (.2, .001, .0152, .0200), (.42, .001, .0165, .0220), (.55, 0, .0185, .0250), (.640, 0, .0195, .0258)])
    s.build(mb, "PAL_WoodFresh", cuts=(-.120, .050, .3125)); s.wrap(mb, -.120, .050, 8, "PAL_LeatherDark")
    skin(mb, [s.ring(.300, -.001), s.ring(.301, .0016), s.ring(.324, .0016), s.ring(.325, -.001)], "PAL_MetalRust", 38)
    rivet(mb, facing((.0170, .001, .3125), (1, 0, 0)), .0035, "PAL_MetalGrey")
    # Auge mit Bund und seitlichen Lappen
    e = lambda y, hx, z0, z1: oval((0, y, (z0 + z1) / 2), (1, 0, 0), (0, 0, 1), hx, (z1 - z0) / 2, 16, 3.6)
    skin(mb, [oval((0, 0, z), (1, 0, 0), (0, 1, 0), a, b, 20, 3.0) for z, a, b in ((.556, .0245, .032), (.559, .0275, .036), (.571, .0275, .036), (.577, .0245, .033))], dk, 34)
    arcz = lambda y: .604 - .62 * y * y - (.10 * abs(y) if y < 0 else 0)
    front = [(.034, .0265, .026), (0, .0290, .029), (-.034, .0262, .026), (-.060, .0190, .0205), (-.110, .0155, .0175), (-.160, .0132, .0150), (-.205, .0108, .0120), (-.225, .0100, .0108), (-.262, .0050, .0052), (-.283, .0010, .0011)]
    skin(mb, [oval((0, y, arcz(y)), (1, 0, 0), (0, .55 * -y * 1.3, 1), hx, hz, 16, 3.0) for y, hx, hz in front], lambda j, k: st if j >= 7 else dk, 32)
    back = [(.030, .0235, .0225), (.060, .0195, .0175), (.110, .0185, .0130), (.160, .0205, .0095), (.200, .0245, .0068), (.216, .0262, .0056), (.250, .0285, .0006)]
    skin(mb, [oval((0, y, arcz(y)), (1, 0, 0), (0, -.55 * y * 1.3, 1), hx, hz, 16, 4.5) for y, hx, hz in back], lambda j, k: st if j >= 5 else dk, 32)
    plate(mb, [(-.004, -.021), (.004, -.021), (.004, .021), (-.004, .021)], .004, "PAL_WoodDark", at((0, 0, .6405)))
    for y in (-.009, .010): plate(mb, [(-.012, -.0016), (.012, -.0016), (.012, .0016), (-.012, .0016)], .0046, st, at((0, y, .6405), _rot("Z", 6)))
    tr = tree_of(mb)
    for sx, F in ((1, FACE_LEFT), (-1, FACE_RIGHT)):
        text(mb, "6", .018, at((sx * .06, 0, .604), F), "PAL_MetalGrey", .16, .0005, tr)
        for k in range(6):
            y = rng.choice((rng.uniform(-.20, -.07), rng.uniform(.07, .18)))
            patch(mb, at((sx * .06, y, arcz(y)), F @ _rot("Z", rng.uniform(-50, 50))), rng.uniform(.006, .016), .0013, "PAL_MetalGrey", .0003, 1, 1, tree=tr, sink=.0004)
    return done(mb, name)

def hammer(name="SM_Tool_Hammer"):
    """Klauenhammer, 0.34 m: geschwungener Hickorystiel mit rotem Tauchlack am Griff, Kopf mit achtkantigem Hals, gefaster Bahn mit
    Waffelmuster, gebogene gespaltene Klaue, Keile im Auge, Schmiedenummer."""
    mb = MeshBuilder(); zc = .200; dk, st = "PAL_MetalDark", "PAL_Steel"
    s = Shaft([(-.112, .003, .0105, .0145), (-.102, .003, .0128, .0182), (-.085, .001, .0126, .0175), (-.045, -.001, .0115, .0152), (.0, 0, .0118, .0160), (.045, .001, .0108, .0140), (.10, .001, .0090, .0112), (.155, 0, .0092, .0120), (.222, 0, .0088, .0125)])
    s.build(mb, "PAL_WoodFresh", cuts=(-.104, .034, .180))
    skin(mb, [s.ring(z, .0007) for z in (-.104, -.095, -.085, -.065, -.045, -.022, 0, .022, .034)], "PAL_SignalRed", 40)       # Tauchlack
    for z in (-.070, -.058, -.046, -.034, -.022):                                               # Griffrillen als dunkle Ringe
        skin(mb, [s.ring(z, .0004), s.ring(z + .0008, .0016), s.ring(z + .0032, .0016), s.ring(z + .004, .0004)], "PAL_LeatherDark", 45)
    Z, X = (0, 0, 1), (1, 0, 0)
    secs = [(.019, .0100, .0150, 5), (.012, .0132, .0188, 5), (0, .0145, .0198, 5), (-.012, .0132, .0188, 5), (-.0195, .0108, .0140, 4), (-.024, .0095, .0108, 3), (-.032, .0095, .0100, 2.4), (-.0365, .0112, .0118, 2.2),
            (-.0405, .0158, .0160, 2), (-.0430, .0172, .0172, 2), (-.0525, .0172, .0172, 2), (-.0555, .0152, .0152, 2)]
    skin(mb, [oval((0, y, zc), X, Z, a, b, 24, e) for y, a, b, e in secs], lambda j, k: st if j >= 8 else dk, 33)
    for i in range(-2, 3):                                                                      # Waffelmuster auf der Bahn
        L = math.sqrt(.0142 ** 2 - (i * .0052) ** 2)
        gbox(mb, (.0016, .0010, 2 * L), (i * .0052, -.0557, zc), dk); gbox(mb, (2 * L, .0010, .0016), (0, -.0558, zc + i * .0052), dk)
    for sx in (-1, 1):                                                                          # Klaue: zwei gebogene Zinken, V-Spalt
        P = spline([(sx * .0076, .008, zc + .001, .0070, .0155), (sx * .0080, .024, zc + .002, .0066, .0128), (sx * .0092, .044, zc - .003, .0060, .0088), (sx * .0104, .064, zc - .014, .0056, .0056), (sx * .0112, .080, zc - .030, .0052, .0026), (sx * .0116, .090, zc - .047, .0048, .0006)], 3)
        rings = []
        for i, p in enumerate(P):
            a = P[max(i - 1, 0)]; b = P[min(i + 1, len(P) - 1)]; d = Vector((b[0] - a[0], b[1] - a[1], b[2] - a[2])).normalized()
            rings.append(oval(p[:3], X, d.cross(Vector(X)), p[3], p[4], 12, 4))
        skin(mb, rings, lambda j, k: st if j >= 11 else dk, 34)
    gbox(mb, (.0022, .020, .003), (0, 0, .2245), "PAL_WoodDark"); gbox(mb, (.012, .0022, .0036), (0, .001, .2246), st, rot=_rot("Z", 10))
    tr = tree_of(mb)
    for sx, F in ((1, FACE_LEFT), (-1, FACE_RIGHT)): text(mb, "16", .012, at((sx * .05, 0, zc), F), "PAL_MetalGrey", .16, .0004, tr)
    turn(mb, [(.0030, -.0135), (.0030, .0135)], "PAL_LeatherDark", 10, at((0, .003, -.093), ALONG_X))                              # Aufhaengeloch (dunkel ausgeriebene Buchse)
    return done(mb, name)

def saw_bow(name="SM_Tool_SawBow"):
    """Buegelsaege, 0.78 m: roter Rohrbuegel im Bogen, Blatt mit gefraesten Zaehnen (je vier Schneidzaehne, ein Raeumer), Blattkloben mit
    Bolzen und Fluegelmutter, Spannhebel unten, Lederwicklung am Griff, abgeplatzter Lack. Die Hand fasst das gerade Buegelstueck."""
    mb = MeshBuilder(); rng = random.Random(9); z0, z1 = -.080, .695; yb, yv, yt = -.084, -.107, -.1165
    F = [(-.086, -.062), (-.045, -.078), (-.012, -.062), (0, -.020), (.0, .06), (.004, .13), (.050, .235), (.110, .345), (.142, .47), (.135, .575), (.085, .650), (.0, .678), (-.086, .681)]
    C = spline([(0, y, z) for y, z in F], 3); sweep(mb, C, .0112, "PAL_SignalRed", 12, 1, ry=.0132, side=(1, 0, 0))
    path = lambda z: next((a[1] + (b[1] - a[1]) * (z - a[2]) / (b[2] - a[2]) for a, b in zip(C, C[1:]) if a[2] <= z <= b[2]), 0.0)
    s = Shaft([(z, path(z), .0112, .0132) for z in (-.045, -.03, -.01, .02, .05, .08, .11, .125)], 1); s.wrap(mb, -.034, .112, 9, "PAL_LeatherDark")
    # Blatt: Zaehne in Fuenfergruppen
    pts = [(yb, z1), (yb, z0)]; n = 45; pit = (z1 - z0 - .03) / n; z = z0 + .015; pts.append((yv, z0)); pts.append((yv, z))
    for k in range(n):
        if k % 5 == 4: pts += [(yv + .004, z + pit * .12), (yt + .002, z + pit * .30), (yt + .002, z + pit * .42), (yv + .003, z + pit * .50), (yt + .002, z + pit * .58), (yt + .002, z + pit * .70), (yv + .004, z + pit * .88)]
        else: pts += [(yt, z + pit * .5), (yv, z + pit)]
        z += pit
    pts += [(yv, z1)]
    plate(mb, pts, .0018, "PAL_Steel", at((-.0009, 0, 0), YZ_ALONG_X))
    for zz, ln in ((z0 + .018, 1), (z1 - .016, -1)):                                            # Kloben: Lasche beidseits, Bolzen, Fluegelmutter
        for sx in (-1, 1): plate(mb, rrect(.040, .030, .006, 2), .004, "PAL_MetalDark", at((sx * .0034 - .002, -.088, zz), YZ_ALONG_X))
        turn(mb, bead(.0062, 0, .004, .0008), "PAL_MetalGrey", 12, at((-.0054, -.092, zz), ALONG_NEG_X))
        hexnut(mb, at((.0054, -.092, zz), ALONG_X), .0068, .005)
    for a in (35, 215):                                                                          # Fluegelmutter oben
        plate(mb, [(.003, -.0035), (.017, -.0050), (.019, .000), (.016, .0045), (.003, .0035)], .0025, "PAL_Brass", at((.0112, -.092, z1 - .016), ALONG_X @ _rot("Z", a)), ch=.0005)
    # Spannhebel: Blechbuegel am unteren Rohrende
    sweep(mb, [(0, -.080, -.0635, .006, .0025), (0, -.050, -.093, .0065, .0024), (0, -.015, -.092, .0065, .0022), (0, .012, -.072, .0075, .0020)], .006, "PAL_MetalGrey", 8, 4, side=(1, 0, 0), e=4)
    turn(mb, bead(.0055, -.0165, .0165, .0008), "PAL_MetalDark", 12, at((0, -.079, -.064), ALONG_X))
    tr = tree_of(mb)
    for sx, G in ((1, FACE_LEFT), (-1, FACE_RIGHT)):
        text(mb, "F24", .013, at((sx * .0009, -.0945, .31), G @ _rot("Z", 90)), "PAL_MetalDark", .15, .0003)
        for k in range(8):                                                                       # abgeplatzter Lack
            zz = rng.uniform(.15, .64); yy = path(zz) if zz < .60 else rng.uniform(-.06, .06); q = [rng.uniform(.7, 1.3) for _ in range(9)]
            if zz >= .60: zz = .680
            w, h = rng.uniform(.004, .008), rng.uniform(.006, .016)
            patch(mb, at((sx * .03, yy + rng.uniform(-.004, .004), zz), G @ _rot("Z", rng.uniform(-30, 30))), w, h, "PAL_MetalDark", .0004, 2, 2, tree=tr, sink=.0005,
                  shape=lambda a, b, q=q, w=w, h=h: ((a - .5) * w * q[int(b * 2)], (b - .5) * h * q[3 + int(a * 2)]))
    return done(mb, name)

def binoculars(name, big=False, tube_mat="PAL_Brass", body_mat="PAL_LeatherDark", mark="4X"):
    """Porro-Fernglas: Objektive weiter auseinander als die Okulare, belederte Prismengehaeuse mit verschraubten Deckeln, Gelenkachse mit
    zwei Brueckenarmen, geraendeltes Triebrad, Okularbruecke, Augenmuscheln, Riemenoesen mit Lederlaschen.
    Pivot = Mitte der Gehaeuse (dort greifen beide Haende), Objektive nach -Y."""
    mb = MeshBuilder(); R, L = (.031, .086) if big else (.026, .066); hx, hz = (.066, .054) if big else (.062, .050); dk = "PAL_MetalDark"
    trim = "PAL_Brass" if big else "PAL_Brass"; cover = tube_mat if big else "PAL_Brass"
    for sx in (-1, 1):
        cx = sx * (.013 + hx / 2)
        out = rrect(hx, hz, hz * .32, 3)
        plate(mb, out, .044, body_mat, at((cx, .036, 0), FACE_FRONT), ch=.0008, sharp=38)      # belederter Koerper
        for y, d in ((-.0082, 1), (.0402, -1)):                                                  # Deckel vorn und hinten
            plate(mb, rrect(hx + .003, hz + .003, hz * .33, 3), .0052, cover, at((cx, y + .0026, 0), FACE_FRONT), ch=.0014, sharp=38)
            for px, pz in ((-.40, -.36), (.40, -.36), (.40, .36), (-.40, .36)):
                if px * sx * pz * d > 0: continue
                screw(mb, facing((cx + px * hx * .92, y - d * .0026, pz * hz), (0, -d, 0)), .0024, "PAL_Steel" if cover == "PAL_Brass" else "PAL_Brass", 40 * px * 100 + 25, segs=8)
        lens_tube(mb, _mat4((sx * .052, -.0095, 0), ALONG_NEG_Y), R, L, tube_mat if big else "PAL_Brass", r_back=R * .80, segs=20, knurl=(L * .60, L * .78), trim=None if not big else "PAL_Brass")
        M = _mat4((sx * .034, .0425, 0), ALONG_POS_Y)                                            # Okular: Hals, Stellring, Augenmuschel mit Trichter
        turn(mb, [(.0145, 0), (.0145, .012), (.0125, .013), (.0125, .017)], tube_mat if big else "PAL_Brass", 20, M)
        ribbed(mb, .0150, .0162, 18, .0150, .0225, dk, M)
        turn(mb, [(.0165, .022), (.0190, .030), (.0205, .038), (.0195, .0402), (.0165, .0400), (.0105, .0320)], "PAL_Rubber", 20, M)
        dome(mb, .0102, .0018, .0318, "PAL_LensBlue", M, 16)
        # Riemenoese mit Lederlasche aussen
        xo = sx * (.013 + hx + .0015)
        torus(mb, .0052, .0013, "PAL_Steel", at((xo + sx * .003, .014, hz * .22), _rot("X", 90)), 10, 4)
        sweep(mb, [(xo + sx * .0068, .014, hz * .26), (xo + sx * .0105, .014, hz * .10), (xo + sx * .0098, .015, -hz * .22), (xo + sx * .0085, .017, -hz * .46)], .0055, "PAL_Leather", 4, 3, ry=.0012, side=(0, 1, 0))
        rivet(mb, facing((xo + sx * .0113, .014, hz * .02), (sx, 0, 0)), .0019, "PAL_Brass", 8)
    turn(mb, bead(.0072, 0, .066, .001), dk, 16, _mat4((0, -.022, .006), ALONG_POS_Y))         # Gelenkachse
    for y in (-.012, .032):                                                                      # Brueckenarme
        plate(mb, [(-.026, -.0055), (-.009, -.0105), (.009, -.0105), (.026, -.0055), (.026, .0055), (.009, .0105), (-.009, .0105), (-.026, .0055)], .0065, cover, at((0, y, .006), FACE_FRONT), ch=.001, sharp=0)
    ribbed(mb, .0118, .0132, 20, .0045, .0170, "PAL_Rubber" if big else "PAL_Brass", _mat4((0, .038, .006), ALONG_POS_Y))
    turn(mb, bead(.0090, .0170, .0190, .0008), "PAL_Steel", 16, _mat4((0, .038, .006), ALONG_POS_Y))
    turn(mb, bead(.0098, 0, .003, .001), "PAL_Steel", 14, _mat4((0, -.0215, .006), ALONG_NEG_Y))
    text(mb, mark, .010, at((.045, .0429, .0165 if not big else .018), FACE_BACK), dk if cover == "PAL_Brass" else "PAL_CrateStencil", .16, .0004)
    return done(mb, name)

def binoculars_old(name="SM_Tool_BinocularsOld"):
    """Abes altes Fernglas (4x): Messing mit dunklem Leder."""
    return binoculars(name, False, "PAL_Brass", "PAL_LeatherDark", "4X")

def binoculars_8x(name="SM_Tool_Binoculars8x"):
    """Dienstfernglas 8x: groessere Objektive, gruen lackiertes Gehaeuse, dunkle Rohre, Messingringe."""
    return binoculars(name, True, "PAL_MetalDark", "PAL_RadioBody", "8X")

def spotting_scope(name="SM_Tool_SpottingScope"):
    """Spektiv 20x auf Holz-Dreibein (stationaer, wird hingestellt). Pivot Boden-Mitte, Okular hinten auf 1.42 m. Beine aus je zwei
    Leisten mit ausziehbarem Mittelholz, Messingschellen, Eisenspitzen, Spreizkette, Neigekopf mit Schwenkgriff, Schutzkappe am Riemen."""
    mb = MeshBuilder(); zt = 1.30; dk, br = "PAL_MetalDark", "PAL_Brass"
    for ang in (90, 210, 330):
        a = math.radians(ang); d = Vector((math.cos(a), math.sin(a), 0)); q = Vector((-d.y, d.x, 0)); P = lambda k, o=0.0: d * (.045 + .400 * k) + q * o + Vector((0, 0, zt - .012 - (zt - .06) * k))
        for s in (-1, 1): mb.beam(P(.0, s * .021), P(.60, s * .017), .016, .026, mat="PAL_WoodFresh", bevel=.003, up=d)
        mb.beam(P(.40), P(.965), .017, .022, mat="PAL_WoodWeathered", bevel=.003, up=d)
        for k, w in ((.40, .056), (.585, .052)):                                                 # Schellen
            c = P(k); ax = (P(1) - P(0)).normalized(); up = ax.cross(q).normalized(); Rm = Matrix((q, up, ax)).transposed()
            mb.box((w, .034, .020), loc=c, mat=br, bevel=.002, rot=Rm)
        screw(mb, facing(P(.585) + d * .018 + Vector((0, 0, .006)), d + Vector((0, 0, .3))), .008, dk, 20)
        turn(mb, [(.015, 0), (.0155, .02), (.0145, .055), (.010, .058)], dk, 12, _mat4(P(.955), (P(1) - P(0)).to_track_quat("Z", "Y").to_matrix()))      # Eisenschuh
        ex = P(.955) + (P(1) - P(0)).normalized() * .055; turn(mb, [(.008, 0), (.0045, .022), (.001, ex.z)], "PAL_Steel", 8, _mat4(ex, Vector((d.x * .25, d.y * .25, -1)).to_track_quat("Z", "Y").to_matrix()))
        sweep(mb, [P(.50) - d * .006, d * .12 + Vector((0, 0, .60)), Vector((0, 0, .575)) + d * .012], .0022, "PAL_MetalGrey", 5, 4)                       # Spreizkette
        hexnut(mb, at(P(.012, .033), Matrix((d, Vector((0, 0, 1)), q)).transposed()), .010, .008, br)
        turn(mb, bead(.0085, 0, .006, .001), br, 12, at(P(.012, -.030), Matrix((d, Vector((0, 0, 1)), -q)).transposed()))
    torus(mb, .013, .0026, br, at((0, 0, .575)), 14, 6)
    turn(mb, [(.034, zt - .040), (.050, zt - .030), (.056, zt - .012), (.056, zt + .014), (.050, zt + .022), (.030, zt + .026), (.024, zt + .034), (.024, zt + .050)], dk, 24)   # Stativkopf
    ribbed(mb, .030, .032, 22, zt + .026, zt + .036, br)
    rbox(mb, (.044, .110, .016), (0, -.005, zt + .057), dk, .004, 3)                              # Neigeplatte
    sweep(mb, [(.022, .040, zt + .040), (.036, .120, zt + .010), (.043, .215, zt - .050), (.044, .300, zt - .110)], .0062, "PAL_Steel", 10, 4)            # Schwenkgriff
    s = [(.044, .295, zt - .106, .008, .008), (.0442, .330, zt - .131, .0115, .0115), (.0445, .372, zt - .161, .0125, .0125), (.0448, .400, zt - .181, .0095, .0095)]
    sweep(mb, s, .01, "PAL_WoodDark", 12, 3)
    za = zt + .080 + .036 * math.cos(math.pi / 8); F = lambda y: _mat4((0, y, za), ALONG_NEG_Y)
    # Rohr: hinten schlank, Prismenkasten, Stellring, konischer Tubus, ausziehbare Sonnenblende mit Messingring
    turn(mb, [(.026, -.010), (.031, 0), (.036, .012), (.036, .070), (.034, .074), (.034, .120), (.036, .124), (.050, .270), (.050, .300)], "PAL_RadioBody", 24, F(.17))
    ribbed(mb, .0385, .0405, 28, .080, .112, "PAL_Rubber", F(.17))
    turn(mb, bead(.0512, .262, .270, .001), br, 24, F(.17))
    lens_tube(mb, F(-.125), .054, .125, "PAL_RadioBody", r_back=.052, inset=.030, segs=24, trim=br, trim_z=.62)
    turn(mb, [(.0205, 0), (.0205, .030), (.0235, .034), (.0235, .054), (.0265, .062), (.0275, .074), (.0250, .076), (.0150, .066)], dk, 20, _mat4((0, .178, za), ALONG_POS_Y))
    ribbed(mb, .0238, .0252, 20, .036, .052, "PAL_Rubber", _mat4((0, .178, za), ALONG_POS_Y))
    dome(mb, .0148, .002, .066, "PAL_LensBlue", _mat4((0, .178, za), ALONG_POS_Y), 16)
    for y in (-.035, .030):                                                                       # Rohrschellen auf der Platte
        ring_band(mb, .0425 if y < 0 else .0375, .012, .003, 0, br, F(y + .006) , 20)
        rbox(mb, (.030, .012, .022), (0, y, zt + .072), dk, .002, 1)
        screw(mb, facing((.0165 if y > 0 else .0165, y, zt + .074), (1, 0, 0)), .004, br, 50)
    text(mb, "20X", .016, at((0, .10, za + .0362), _rot("Z", 90)), "PAL_CrateStencil", .15, .0005, None)
    # Lederkappe haengt am Riemen unter der Blende
    sweep(mb, [(.030, -.215, za - .046), (.036, -.222, za - .075), (.030, -.228, za - .100)], .0050, "PAL_Leather", 4, 3, ry=.0012, side=(0, 1, 0))
    turn(mb, [(.050, 0), (.056, .002), (.057, .018), (.0545, .018), (.053, .005)], "PAL_Leather", 20, _mat4((.024, -.232, za - .152), _rot("Z", 8) @ ALONG_NEG_Y))
    return done(mb, name)

def paint_brush(name="SM_Tool_PaintBrush"):
    """Flachpinsel, 0.30 m: Biberschwanzgriff mit Loch und Schnur, genagelte Blechzwinge mit Praegerillen, einzelne Borstenbuendel, Spitzen
    in roter Farbe, Farbnasen auf Zwinge und Griff. Breite Seite nach -Y."""
    mb = MeshBuilder(); rng = random.Random(21)
    P = spline([(-.092, .0065, .0050), (-.086, .0110, .0068), (-.066, .0140, .0078), (-.036, .0120, .0088), (.004, .0098, .0090), (.036, .0118, .0090), (.062, .0185, .0088), (.084, .0238, .0082), (.098, .0248, .0080)], 3)
    skin(mb, [oval((0, 0, z), (1, 0, 0), (0, 1, 0), a, b, 16, 2.5) for z, a, b in P], "PAL_WoodFresh", 45)
    skin(mb, [oval((0, 0, z), (1, 0, 0), (0, 1, 0), a + .0006, b + .0006, 16, 2.5) for z, a, b in P if z < -.050], "PAL_SignalRed", 45)      # getauchtes Ende
    turn(mb, [(.0036, -.0086), (.0036, .0086)], "PAL_Steel", 12, at((0, 0, -.074), ALONG_NEG_Y)); turn(mb, [(.0024, -.0090), (.0024, .0090)], "PAL_WoodCharred", 10, at((0, 0, -.074), ALONG_NEG_Y))
    sweep(mb, [(0, -.0085, -.074), (.004, -.014, -.088), (.007, -.008, -.112), (.002, .003, -.122), (-.005, .009, -.108), (-.003, .012, -.088), (0, .0085, -.074)], .0014, "PAL_Rope", 6, 3)
    # Zwinge mit zwei umlaufenden Rillen
    Z = [(.092, .0262, .0094), (.0935, .0272, .0104), (.101, .0272, .0104), (.1025, .0264, .0096), (.1045, .0264, .0096), (.106, .0272, .0104), (.121, .0272, .0104), (.1225, .0264, .0096), (.1245, .0264, .0096), (.126, .0272, .0104), (.1325, .0275, .0106), (.134, .0268, .0099)]
    skin(mb, [oval((0, 0, z), (1, 0, 0), (0, 1, 0), a, b, 24, 6) for z, a, b in Z], "PAL_Steel", 25)
    for sy in (-1, 1):
        for x in (-.016, 0, .016): rivet(mb, facing((x, sy * .0103, .1135), (0, sy, 0)), .0018, "PAL_Brass", 8)
    # Borsten: Kern und vier Reihen Buendel
    hull(mb, [(x, y, .131) for x in (-.0245, .0245) for y in (-.0078, .0078)] + [(x, y, .180) for x in (-.0255, .0255) for y in (-.0050, .0050)], "PAL_LeatherDark")
    for row, y0 in enumerate((-.0074, -.0026, .0026, .0074)):
        n = 15
        for i in range(n):
            x0 = -.0238 + .0476 * i / (n - 1); spread = 1.13; x1 = x0 * spread + rng.uniform(-.0012, .0012); y1 = y0 * .55 + rng.uniform(-.001, .001); zt = .197 + rng.uniform(-.006, .004) - abs(x0) * .12
            w = .0021; r = lambda x, y, z, k: [(x - w * k, y - .0018 * k, z), (x + w * k, y - .0018 * k, z), (x + w * k, y + .0018 * k, z), (x - w * k, y + .0018 * k, z)]
            zp = .168 + rng.uniform(-.006, .006); f = (zp - .131) / (zt - .131)
            skin(mb, [r(x0, y0, .131, 1), r(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, zp, 1.02), r(x1, y1, zt, .30)], lambda j, k: "PAL_SignalRed" if j == 1 else "PAL_Cork", 30)
    tr = tree_of(mb)                                                                              # Farbnasen
    for x, z, w, h, sy in ((-.012, .124, .009, .026, -1), (.006, .127, .006, .016, -1), (.017, .122, .007, .024, -1), (-.004, .122, .010, .028, 1), (.015, .126, .006, .014, 1), (.004, .060, .005, .012, -1), (-.006, .036, .004, .007, 1)):
        patch(mb, at((x, sy * .04, z), FACE_FRONT if sy < 0 else FACE_BACK), w, h, "PAL_SignalRed", .0007, 4, 5, tree=tr, sink=.0004, puff=.0008, shape=lambda a, b, w=w, h=h: ((a - .5) * w * (.35 + .65 * b if b > .25 else .55 + .4 * b), (b - .5) * h))
    return done(mb, name)

def paint_roller(name="SM_Tool_PaintRoller"):
    """Farbroller, 0.31 m hoch, Walze 0.18 m quer: gedrechselter Griff mit Rillen und Schraubzwinge, gebogener Stahlbuegel, flauschige
    Lammfellwalze, halb in Tuerkis getraenkt, Endkappen, Farbspritzer am Griff."""
    mb = MeshBuilder(); zr = .215; rng = random.Random(4); paint = "PAL_PinNeedleLite"
    turn(mb, [(.0105, -.074), (.0160, -.071), (.0185, -.062), (.0180, -.048), (.0158, -.030), (.0150, -.008), (.0162, .012), (.0166, .026), (.0142, .040), (.0128, .046), (.0128, .050)], "PAL_WoodFresh", 20)
    for z in (-.020, -.008, .004, .016): turn(mb, bead(.0172, z, z + .004, .001), "PAL_LeatherDark", 20)
    turn(mb, [(.0140, .046), (.0140, .060), (.0125, .063), (.0078, .066), (.0078, .072), (.0055, .074)], "PAL_Steel", 20)
    turn(mb, [(.0052, -.0165), (.0052, .0165)], "PAL_WoodCharred", 12, at((0, 0, -.060), ALONG_NEG_Y))
    sweep(mb, [(0, 0, .068), (0, 0, .100), (.004, 0, .116), (.018, 0, .124), (.060, 0, .131), (.102, 0, .138), (.115, 0, .146), (.1185, 0, .160), (.1185, 0, .195), (.1165, 0, .208), (.106, 0, zr), (.080, 0, zr)], .0038, "PAL_Steel", 10, 3)
    M = _mat4((-.09, 0, zr), ALONG_X); n = 20; prof = []; m = 16
    for i in range(m + 1):                                                                        # Flor: jede zweite Reihe steht etwas vor
        z = .180 * i / m; prof.append((.0215 if i in (0, m) else (.0270 if i % 2 else .0250), z))
    wet = lambda j, k: paint if 2 + (k * 5) % 3 // 2 <= j <= m - 3 + (k * 7) % 4 // 2 else "PAL_CrateStencil"
    turn(mb, prof, wet, n, M, wob=.06, rng=rng, sharp=60)
    for z0, z1, s in ((-.0025, .004, 1), (.176, .1825, 1)): turn(mb, [(.0170, z0), (.0195, z0 + .0015), (.0195, z1 - .0015), (.0170, z1)], "PAL_MetalDark", 18, M)
    turn(mb, bead(.0075, .1815, .1900, .001), "PAL_Brass", 14, M); hexnut(mb, _mat4((-.0925, 0, zr), ALONG_NEG_X), .006, .004, "PAL_Brass")
    tr = tree_of(mb)
    for x, z, w, h, sy in ((.004, -.036, .008, .012, -1), (-.006, .030, .007, .010, -1), (.003, .055, .010, .014, 1), (-.004, -.052, .006, .007, 1)):
        patch(mb, at((x, sy * .04, z), FACE_FRONT if sy < 0 else FACE_BACK), w, h, paint, .0006, 4, 4, tree=tr, sink=.0004, puff=.0006, shape=lambda a, b, w=w, h=h: ((a - .5) * w * math.sqrt(max(.10, 1 - (2 * b - 1) ** 2)), (b - .5) * h * (1 if .2 < a < .8 else .8)))
    for k in range(5): ball(mb, .0024 + .0006 * (k % 2), (.03 + .017 * k, -.0038, .1265 + .003 * k), paint, 6, 4)
    return done(mb, name)

def _fir2d(cx, cy, h):
    """Tannen-Umriss (Ausschnitt), Fuss bei cy."""
    R = [(.045, 0), (.045, .10), (.235, .10), (.12, .36), (.19, .36), (.09, .60), (.14, .60), (0, 1.0)]
    return [(cx + x * h, cy + y * h) for x, y in R] + [(cx - x * h, cy + y * h) for x, y in R[-2::-1]]

def _star2d(cx, cy, r, n=5, k=.45): return [(cx + r * (1 if i % 2 == 0 else k) * math.sin(math.pi * i / n), cy + r * (1 if i % 2 == 0 else k) * math.cos(math.pi * i / n)) for i in range(2 * n)]

def stencil_set(name="SM_Tool_StencilSet"):
    """Schablonenset: drei Blaetter 0.20 x 0.26 m an einer Klammer mit Fluegelschraube, das vordere mit echten Ausschnitten (Tannen, Stern,
    Berge, Streifen) und Farbraendern vom Tupfen, dahinter Karton und Oelpapier, aufgerollte Ecke, Schnur."""
    mb = MeshBuilder(); zc = .085; t = .0022
    holes = [_fir2d(-.062, .022, .078), _fir2d(-.016, .022, .098), _fir2d(.029, .022, .072), _star2d(.069, .066, .016), [(-.082, -.052), (-.052, -.010), (-.040, -.024), (-.020, .004), (.012, -.052)],
             [(.020, -.052), (.042, -.018), (.054, -.032), (.066, -.014), (.084, -.052)]] + [[(x, -.074), (x + .030, -.074), (x + .037, -.063), (x + .007, -.063)] for x in (-.083, -.040, .003, .046)]
    plate(mb, rrect(.200, .260, .012, 3), t, "PAL_CrateStencil", at((0, -.0035, zc), FACE_FRONT), holes=[[(x, y - .004) for x, y in h] for h in holes])
    def smear(h, k, mat):                                                                          # Farbrand: etwas groesserer Ring um den Ausschnitt
        c = Vector((sum(p[0] for p in h) / len(h), sum(p[1] for p in h) / len(h))); return [tuple(c + (Vector(p) - c) * k) for p in h]
    for h, k, m in ((holes[1], 1.14, "PAL_PinNeedle"), (holes[0], 1.13, "PAL_PinNeedle"), (holes[3], 1.30, "PAL_FlowerYellow"), (holes[5], 1.12, "PAL_WoolBlue"), (holes[7], 1.14, "PAL_SignalRed"), (holes[8], 1.14, "PAL_SignalRed")):
        plate(mb, [(x, y - .004) for x, y in smear(h, k, m)], .0003, m, at((0, -.0035 - t - .0001, zc), FACE_FRONT), holes=[[(x, y - .004) for x, y in smear(h, 1.004, m)]])
    M2 = at((.010, .0010, zc + .010), _rot("Y", -3.5) @ FACE_FRONT); M3 = at((-.012, .0052, zc + .016), _rot("Y", 4) @ FACE_FRONT)
    plate(mb, rrect(.198, .256, .010, 3), t, "PAL_Batter", M2)
    plate(mb, rrect(.200, .262, .010, 3), t, "PAL_CanvasGreen", M3, holes=[_star2d(0, .02, .052, 8, .62), circle(-.07, .10, .012, 10), circle(.07, .10, .012, 10), [(-.07, -.075), (.07, -.075), (.07, -.055), (-.07, -.055)]])
    for sy, y in ((-1, -.0085), (1, .0062)):                                                       # Klammer: zwei Leisten, Schrauben
        mb.box((.110, .0052, .026), loc=(0, y, zc - .121), mat="PAL_WoodDark", bevel=.0015)
    for x in (-.040, .040):
        turn(mb, bead(.0062, 0, .0022, .0006), "PAL_Brass", 14, at((x, -.0111, zc - .121), ALONG_NEG_Y)); hexnut(mb, at((x, -.0130, zc - .121), ALONG_NEG_Y), .0048, .0036, "PAL_Brass")
        for a in (20, 200): plate(mb, [(.002, -.0026), (.0115, -.0040), (.0130, 0), (.0110, .0036), (.002, .0026)], .0018, "PAL_Brass", at((x, -.0142, zc - .121), FACE_FRONT @ _rot("Z", a)))
        rivet(mb, facing((x, .0088, zc - .121), (0, 1, 0)), .0050, "PAL_Brass", 12)
    sweep(mb, [(-.052, -.002, zc - .130), (-.066, -.006, zc - .150), (-.040, -.008, zc - .168), (0, -.006, zc - .172), (.040, -.004, zc - .166), (.064, 0, zc - .150), (.052, .001, zc - .130)], .0016, "PAL_Rope", 6, 4)
    text(mb, "N4", .012, at((.074, -.0057, zc + .110), FACE_FRONT), "PAL_MetalDark", .16, .0003)
    return done(mb, name)

def fishing_rod(name="SM_Tool_Rod"):
    """Angelrute, 1.88 m: Griff aus Korkringen, Rollenhalter mit Messinghuelsen, Rolle mit Kurbel, Fuss und Schnurfuellung, verjuengte Rute mit
    roten Garnwicklungen, runden Ringen an der Unterseite, gespannter Schnur und eingehaengtem Haken mit Schwimmer."""
    mb = MeshBuilder(); br = "PAL_Brass"
    cork = []                                                                                      # Griff aus Korkringen (Fuge zwischen je zwei Ringen)
    for i in range(13):
        z = -.128 + i * .0185; r = .0145 + .0022 * math.cos((i - 1) * .55) * (1 if i < 7 else .7) + (.0006 if i % 2 else 0)
        if -.085 < z < -.028: r = .0118
        cork += [(r - .0012, z), (r, z + .0016), (r if i < 12 else .0128, z + .0170)]
    turn(mb, cork, "PAL_Cork", 14, sharp=30)
    turn(mb, [(.0100, -.136), (.0165, -.134), (.0172, -.127), (.0150, -.124)], "PAL_Rubber", 16)
    turn(mb, bead(.0142, -.088, -.076, .001), br, 16); turn(mb, bead(.0142, -.036, -.025, .001), br, 16); ribbed(mb, .0140, .0150, 16, -.024, -.017, br)   # Rollenhalter
    turn(mb, [(.0128, .110), (.0110, .118), (.0110, .126), (.0095, .130)], br, 16)
    zs = [(.0088, .125), (.0078, .30), (.0066, .62), (.0052, .98), (.0040, 1.35), (.0027, 1.74), (.0024, 1.750)]
    turn(mb, zs, "PAL_WoodDark", 10)
    def rad(z):
        for (r0, z0), (r1, z1) in zip(zs, zs[1:]):
            if z <= z1: return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
        return zs[-1][0]
    eyes = []; dk = "PAL_MetalDark"
    for z, R in ((.42, .0100), (.80, .0080), (1.15, .0064), (1.45, .0052), (1.742, .0042)):
        r = rad(z); c = -(r + R + .0035); eyes.append((0, c - R * .55, z)); torus(mb, R, .0011, "PAL_Steel", at((0, c, z)), 12, 4)
        if z < 1.7:
            for s in (-1, 1): sweep(mb, [(0, c + R * .9, z), (0, -(r + .0012), z + s * .014), (0, -(r + .0008), z + s * .024)], .0010, "PAL_Steel", 5, 2)
            for s in (-1, 1): turn(mb, bead(r + .0014, z + s * .020 - .006, z + s * .020 + .006, .0006), "PAL_SignalRed", 8)
        turn(mb, bead(r + .0011, z - .034 if z < 1.7 else z - .012, z - .0295 if z < 1.7 else z - .002, .0004), br, 10)
    turn(mb, bead(rad(.62) + .0018, .600, .640, .0008), br, 12); turn(mb, bead(rad(.62) + .0026, .634, .640, .0005), br, 12)                              # Steckhuelse
    # Rolle: Fuss im Halter, Rahmen, Spule mit Schnur, Kurbel
    yc = -.062; zc = -.056
    plate(mb, [(-.0055, -.030), (.0055, -.030), (.0055, .030), (-.0055, .030)], .0030, dk, at((0, -.0118, zc), FACE_FRONT), ch=.0006)
    sweep(mb, [(0, -.0125, zc, .0050, .0110), (0, -.024, zc, .0042, .0060), (0, -.036, zc, .0060, .0100)], .005, dk, 10, 3, side=(1, 0, 0))
    M = _mat4((0, yc, zc), ALONG_X)
    turn(mb, [(.0265, -.0150), (.0295, -.0135), (.0295, -.0105), (.0265, -.0095)], "PAL_MetalGrey", 24, M); turn(mb, [(.0265, .0095), (.0295, .0105), (.0295, .0135), (.0265, .0150)], "PAL_MetalGrey", 24, M)
    turn(mb, [(.0225, -.0095), (.0215, -.004), (.0225, .001), (.0218, .006), (.0225, .0095)], "PAL_WoolCream", 20, M)
    for a in range(0, 360, 90): turn(mb, [(.0018, -.012), (.0018, .012)], br, 8, M @ at((.0272 * math.cos(math.radians(a + 20)), .0272 * math.sin(math.radians(a + 20)), 0)))
    turn(mb, bead(.0095, .0150, .0190, .001), br, 16, M); turn(mb, bead(.0110, -.0180, -.0150, .001), br, 16, M)
    for a in range(0, 360, 60): turn(mb, [(.0026, .0145), (.0026, .0156)], dk, 8, M @ at((.0180 * math.cos(math.radians(a)), .0180 * math.sin(math.radians(a)), 0)))
    plate(mb, [(-.0035, -.004), (.0035, -.004), (.0028, .030), (-.0028, .030)], .0026, "PAL_Steel", at((.0195, yc, zc), ALONG_X @ _rot("Z", 145)), ch=.0005)
    h = Vector((0, yc, zc)) + (ALONG_X @ _rot("Z", 145)) @ Vector((0, .027, 0)); turn(mb, [(.0026, .0215), (.0042, .0235), (.0052, .030), (.0046, .036), (.0030, .038)], "PAL_WoodDark", 12, _mat4(h, ALONG_X))
    # Schnur durch die Ringe, zurueck zum Hakenhalter am Griff
    sweep(mb, [(.0, yc - .0215, zc + .006), *eyes], .00055, "PAL_WoolCream", 4, 1)
    tip = Vector(eyes[-1]); sweep(mb, [tip, (.004, tip.y - .010, 1.60), (.006, -.040, 1.10), (.005, -.034, .60), (.002, -.024, .245)], .00055, "PAL_WoolCream", 4, 2)
    turn(mb, [(0, 0), (.0040, .006), (.0085, .020), (.0082, .026), (.0050, .038), (0, .044)], lambda j, k: "PAL_SignalRed" if j < 2 else "PAL_FlowerWhite", 14, at((.0054, -.0365, .690)), sharp=60)
    sweep(mb, [(.002, -.024, .245), (.001, -.0225, .222), (.001, -.018, .205), (.0005, -.0115, .206), (.0005, -.0098, .216)], .0009, "PAL_Steel", 5, 3); torus(mb, .0040, .0008, br, at((0, -.0125, .2125), _rot("X", 90)), 10, 4)
    return done(mb, name)

def flashlight(name="SM_Tool_Flashlight"):
    """Winkel-Taschenlampe (Dienstlampe): geriffelter Koerper senkrecht in der Faust, Lampenkopf oben, Glas nach vorn (-Y), dahinter echter
    Reflektor mit Birne, Schraubring, Schiebeschalter mit Schutzbuegel, Guertelclip, Bodenkappe mit Kette und Reservebirne-Fach."""
    mb = MeshBuilder(); ol, dk, st = "PAL_CrateOlive", "PAL_MetalDark", "PAL_Steel"; zc = .099
    body = [(.0195, -.079)] + [(r, z) for k in range(5) for r, z in ((.0205, -.070 + k * .012), (.0205, -.066 + k * .012), (.0193, -.0645 + k * .012), (.0193, -.0600 + k * .012))] + [(.0198, -.008), (.0198, .060), (.0215, .064), (.0215, .070), (.020, .074)]
    turn(mb, body, ol, 24, sharp=30)
    turn(mb, [(.0165, -.1015), (.0215, -.100), (.0230, -.097), (.0230, -.082), (.0215, -.079)], ol, 24); ribbed(mb, .0232, .0243, 24, -.095, -.085, ol)
    torus(mb, .0070, .0013, st, at((0, 0, -.1085), _rot("X", 90)), 14, 6); turn(mb, [(.004, -.1035), (.004, -.1005)], st, 10)
    # Kopf: Winkelstueck aus einem Guss, Schraubring
    rings = [oval((0, 0, z), (1, 0, 0), (0, 1, 0), a, b, 24, e) for z, a, b, e in ((.070, .0205, .0205, 2), (.078, .0225, .0225, 2.3), (.090, .0245, .0245, 2.8), (.108, .0245, .0245, 2.8), (.120, .0215, .0215, 2.5), (.1265, .0140, .0140, 2.2))]
    skin(mb, rings + [[(0, 0, .1282)]], ol, 50)
    M = _mat4((0, -.016, zc), ALONG_NEG_Y)
    turn(mb, [(.0215, 0), (.0225, .008), (.0285, .018), (.0300, .021)], ol, 24, M)
    turn(mb, [(.0305, .020), (.0318, .0215), (.0318, .0395), (.0300, .0410), (.0262, .0410), (.0262, .0375), (.0262, .034)], dk, 28, M); ribbed(mb, .0320, .0332, 28, .024, .036, dk, M)
    skin(mb, [[(r * math.cos(TAU * i / 24), r * math.sin(TAU * i / 24), z) for i in range(24)] for r, z in ((.0261, .0215), (.0261, .0360), (.0235, .0335), (.0170, .0275), (.0090, .0235), (.0048, .0226))], "PAL_Chrome", 60, M=M)
    ball(mb, .0044, (0, -.016 - .0268, zc), "PAL_LampWarm", 10, 6); turn(mb, bead(.0036, .0222, .0245, .0004), "PAL_Brass", 10, M)
    turn(mb, [(.0258, .0362), (.0258, .0372), (.016, .0384), (0, .0390)], "PAL_Glass", 24, M, sharp=60)
    # Schalter links, Schutzbuegel, Morsetaste
    rbox(mb, (.006, .016, .040), (.0205, 0, .034), dk, .002, 2); rbox(mb, (.006, .009, .013), (.0245, 0, .038), "PAL_SignalRed", .0015, 2)
    for dz in (-.003, 0, .003): gbox(mb, (.0008, .0085, .0010), (.0276, 0, .038 + dz), "PAL_LeatherDark")
    for z in (.017, .051): screw(mb, facing((.0232, 0, z), (1, 0, 0)), .0021, "PAL_Brass", 30, segs=8)
    text(mb, "TL-3", .0085, at((0, -.0199, .020), FACE_FRONT), "PAL_CrateStencil", .16, .0004, tree_of(mb))
    # Guertelclip hinten
    sweep(mb, [(0, .0190, .062, .0072, .0011), (0, .0255, .064, .0072, .0011), (0, .0285, .052, .0072, .0010), (0, .0262, .015, .0066, .0010), (0, .0232, -.018, .0058, .0010), (0, .0262, -.030, .0050, .0010)], .007, st, 4, 4, side=(1, 0, 0))
    for z in (.0605,): rivet(mb, facing((0, .0268, z), (0, 1, .1)), .0024, "PAL_Brass", 10)
    tr = tree_of(mb); rng = random.Random(2)
    for k in range(9):                                                                             # blanke Stellen
        a = rng.uniform(0, TAU); z = rng.choice((-.090, -.083, .067, .088, .115, .050)); d = Vector((math.cos(a), math.sin(a), 0))
        patch(mb, facing(d * .05 + Vector((0, 0, z)), d), rng.uniform(.003, .007), rng.uniform(.0015, .003), "PAL_MetalGrey", .0003, 2, 1, tree=tr, sink=.0004)
    return done(mb, name)

def handheld_radio(name="SM_Tool_HandheldRadio"):
    """Handfunkgeraet, 0.19 m + Antenne: Gussgehaeuse mit Gummiecken, Lautsprecher mit echtem Schlitzgitter, beleuchtete Skala mit Zeiger,
    Tastenfeld, Sprechtaste links, zwei Raendelknoepfe, Teleskopantenne mit Feder, Akkudeckel mit Schrauben und Guertelclip, Handschlaufe."""
    mb = MeshBuilder(); g, dk, ru = "PAL_RadioBody", "PAL_MetalDark", "PAL_Rubber"; cz = .025
    rbox(mb, (.072, .038, .190), (0, 0, cz), g, .0075, 3)
    for z in (cz - .088, cz + .086): rbox(mb, (.0755, .0415, .013), (0, 0, z), ru, .0055, 2)
    # Front: vertiefte Schallwand mit Schlitzen
    slots = [rrect(.046 - .010 * abs(i - 3) / 3 * (abs(i - 3) > 2), .0035, .0016, 2, 0, -.021 + i * .007) for i in range(7)]
    gbox(mb, (.052, .001, .050), (0, -.0192, .074), "PAL_WoodCharred"); plate(mb, rrect(.060, .058, .007, 3), .0034, dk, at((0, -.0192, .074), FACE_FRONT), holes=slots)
    for sx in (-1, 1):
        for sz in (-1, 1): screw(mb, facing((sx * .0258, -.0226, .074 + sz * .0248), (0, -1, 0)), .0019, "PAL_Steel", 20 + 50 * sx * sz, segs=8)
    # Skala
    plate(mb, rrect(.056, .026, .004, 3), .0030, dk, at((0, -.0188, .027), FACE_FRONT), holes=[rrect(.049, .019, .002, 2)]); gbox(mb, (.050, .001, .020), (0, -.0194, .027), "PAL_LampWarm")
    for i in range(11): gbox(mb, (.0007, .0006, .0065 if i % 5 == 0 else .0035), (-.021 + i * .0042, -.0201, .0315), dk)
    gbox(mb, (.0011, .0008, .0165), (.0065, -.0204, .027), "PAL_SignalRed")
    for i in range(3):                                                                              # Tastenfeld 3 x 3
        for j in range(3): rbox(mb, (.0125, .0040, .0090), (-.0165 + i * .0165, -.0198, .0010 - j * .0130), "PAL_SignalRed" if (i, j) == (2, 2) else "PAL_CrateStencil" if j < 2 else ru, .0016, 1)
    for i in range(3): text(mb, "123"[i], .0055, at((-.0165 + i * .0165, -.0218, .0010), FACE_FRONT), dk, .16, .0003)
    rbox(mb, (.0060, .021, .054), (-.0375, .001, .047), ru, .0025, 2)                              # Sprechtaste
    for k in range(5): gbox(mb, (.0012, .016, .0020), (-.0407, .001, .033 + k * .007), dk)
    rbox(mb, (.0045, .012, .016), (.0372, 0, .060), "PAL_SignalRed", .0015, 2); rbox(mb, (.004, .014, .022), (.0368, 0, .022), ru, .0015, 2)
    # Oben: Knoepfe, Antenne
    zt = .1175
    for x, r, h in ((-.0235, .0092, .0150), (-.0010, .0072, .0120)):
        M = at((x, 0, zt)); turn(mb, bead(r + .0014, 0, .0024, .0006), "PAL_Steel", 18, M); ribbed(mb, r - .0010, r, 16, .0024, h, ru, M); turn(mb, bead(r - .0012, h - .0002, h + .0012, .0006), "PAL_Steel", 16, M)
        gbox(mb, (.0014, r * .9, .0008), (x, -r * .42, zt + h + .0014), "PAL_SignalRed")
    A = at((.0235, .002, zt)); turn(mb, [(.0095, 0), (.0095, .006), (.0070, .010), (.0055, .012)], dk, 16, A)
    for k in range(5): turn(mb, [(.0050, .0115 + k * .0040), (.0063 - k * .0003, .0131 + k * .0040), (.0050, .0148 + k * .0040)], "PAL_Steel", 10, A)
    turn(mb, [(.0034, .030), (.0034, .100), (.0028, .101), (.0028, .160), (.0022, .161), (.0022, .215), (.0017, .216), (.0017, .2390)], "PAL_Chrome", 12, A); ball(mb, .0044, (.0235, .002, .3608), ru, 10, 6)
    # Rueckseite: Akkudeckel, Clip, Typenschild
    plate(mb, rrect(.058, .100, .006, 3), .0024, dk, at((0, .0182, -.004), FACE_BACK), ch=.0008)
    for sx in (-1, 1):
        for z in (-.046, .038): screw(mb, facing((sx * .0235, .0206, z), (0, 1, 0)), .0026, "PAL_Steel", 35 * sx, segs=8)
    for k in range(6): gbox(mb, (.030, .0008, .0016), (0, .0209, -.044 + k * .004), ru)
    plate(mb, rrect(.046, .022, .002, 2), .0014, "PAL_Brass", at((0, .0185, .074), FACE_BACK)); text(mb, "FS-7", .0100, at((0, .0199, .0755), FACE_BACK), dk, .15, .0003)
    sweep(mb, [(0, .0200, .036, .0100, .0012), (0, .0290, .037, .0100, .0012), (0, .0315, .022, .0100, .0011), (0, .0270, -.018, .0090, .0011), (0, .0300, -.031, .0075, .0011)], .01, "PAL_Steel", 4, 4, side=(1, 0, 0))
    # Handschlaufe aus Leder rechts unten
    torus(mb, .0048, .0011, "PAL_Steel", at((.0395, 0, -.045), _rot("X", 90)), 12, 5)
    sweep(mb, [(.0425, 0, -.046), (.050, .004, -.065), (.046, .010, -.100), (.030, .012, -.118), (.020, .008, -.108), (.030, .002, -.078), (.0425, -.001, -.048)], .0042, "PAL_Leather", 4, 4, ry=.0009, side=(0, 1, 0))
    return done(mb, name)

def camera_photo(name="SM_Tool_CameraPhoto"):
    """Kleinbildkamera: belederter Koerper mit runden Enden, Deck- und Bodenkappe aus Metall, Sucherprisma mit Blitzschuh, Objektiv mit
    Blenden- und Fokusring, Zeitenrad, Aufzugshebel, Rueckspulkurbel, Rueckwand mit Okular und Filmfenster, Lederriemen."""
    mb = MeshBuilder(); st, dk, lea = "PAL_Steel", "PAL_MetalDark", "PAL_LeatherDark"
    F = lambda w, d, r=.018: rrect(w, d, r, 4)
    plate(mb, F(.1385, .0400), .076, lea, at((0, 0, -.038)), sharp=38)                            # Leder
    plate(mb, F(.1420, .0435, .0195), .0180, st, at((0, 0, .0365)), ch=.0016, sharp=38); plate(mb, F(.1420, .0435, .0195), .0075, st, at((0, 0, -.0455)), ch=.0014, sharp=38)
    # Sucherprisma: abgeschraegtes Dach
    q = lambda z, w, y0, y1: [(-w, y0, z), (w, y0, z), (w, y1, z), (-w, y1, z)]
    skin(mb, [q(.0540, .0270, -.0235, .0215), q(.0600, .0250, -.0230, .0210), q(.0710, .0150, -.0190, .0150), q(.0740, .0125, -.0160, .0120)], st, 12)
    plate(mb, rrect(.040, .0105, .002, 2), .0010, dk, at((0, -.0231, .0570), FACE_FRONT)); text(mb, "RIDGE", .0060, at((0, -.0241, .0570), FACE_FRONT), "PAL_CrateStencil", .16, .0003)
    for sx in (-1, 1): gbox(mb, (.0022, .0170, .0030), (sx * .0088, .001, .0752), dk)               # Blitzschuh
    gbox(mb, (.0165, .0170, .0014), (0, .001, .0744), dk)
    # Objektiv nach -Y
    lx = -.008; M = _mat4((lx, -.0185, -.004), ALONG_NEG_Y)
    turn(mb, [(.0330, 0), (.0330, .0035), (.0315, .0050), (.0285, .0050), (.0285, .0110)], st, 28, M); ribbed(mb, .0292, .0304, 28, .0075, .0135, dk, M)
    turn(mb, [(.0280, .0130), (.0280, .0200)], st, 28, M); ribbed(mb, .0296, .0308, 32, .0195, .0315, "PAL_Rubber", M)
    turn(mb, [(.0275, .0300), (.0285, .0325), (.0285, .0445), (.0275, .0455), (.0250, .0455), (.0250, .0400), (.0205, .0345), (.0205, .0330)], dk, 28, M); dome(mb, .0203, .0050, .0335, "PAL_LensBlue", M, 24)
    turn(mb, bead(.0290, .0165, .0178, .0004), "PAL_SignalRed", 28, M)
    for i in range(8):
        a = math.radians(-60 + i * 17); gbox(mb, (.0008, .0036, .0006), M @ Vector((.0281 * math.sin(a) * 0 + .02805 * math.cos(math.pi / 2 + a), .02805 * math.sin(math.pi / 2 + a), .0150)), dk, rot=(M.to_3x3() @ _rot("Z", math.degrees(a)) @ _rot("X", 90)))
    # Deckkappe: Zeitenrad, Ausloeser, Aufzug, Rueckspulkurbel
    zt = .0545
    ribbed(mb, .0092, .0102, 20, zt, zt + .0070, dk, at((.0360, .002, 0))); turn(mb, bead(.0088, zt + .0068, zt + .0080, .0006), st, 18, at((.0360, .002, 0)))
    turn(mb, bead(.0068, zt - .0005, zt + .0026, .0006), st, 16, at((.0545, -.0075, 0))); turn(mb, [(.0046, zt + .002), (.0046, zt + .0050), (.0030, zt + .0060), (0, zt + .0056)], "PAL_Brass", 14, at((.0545, -.0075, 0)))
    turn(mb, bead(.0088, zt - .0005, zt + .0048, .0008), st, 18, at((.0550, .0075, 0)))
    plate(mb, [(.049, .004), (.060, .002), (.0705, .014), (.0725, .026), (.0660, .0325), (.0640, .0250), (.0560, .0160)], .0024, st, at((0, 0, zt + .0022)), ch=.0005)
    ribbed(mb, .0098, .0108, 20, zt, zt + .0060, st, at((-.0500, 0, 0))); gbox(mb, (.0165, .0034, .0024), (-.0500, 0, zt + .0072), dk, rot=_rot("Z", 25)); turn(mb, bead(.0026, zt + .007, zt + .0120, .0006), st, 10, at((-.0435, .0030, 0)))
    # Vorderseite: Selbstausloeser, Leuchtfenster
    rbox(mb, (.0062, .0040, .0200), (.0440, -.0215, .012), st, .0018, 2); screw(mb, facing((.0440, -.0236, .018), (0, -1, 0)), .0022, dk, 10, segs=8)
    rivet(mb, facing((-.0540, -.0200, .024), (0, -1, 0)), .0035, "PAL_SignalRed", 12)
    # Rueckseite: Klappe, Okular, Filmfenster
    plate(mb, rrect(.112, .062, .005, 3), .0022, lea, at((.006, .0195, -.0015), FACE_BACK), ch=.0007); gbox(mb, (.0040, .0040, .066), (-.0550, .0200, -.0010), st)
    plate(mb, rrect(.026, .017, .0035, 3), .0062, "PAL_Rubber", at((0, .0205, .0590), FACE_BACK), holes=[rrect(.015, .009, .002, 2)]); gbox(mb, (.016, .001, .010), (0, .0218, .0590), "PAL_LensBlue")
    plate(mb, rrect(.034, .024, .002, 2), .0016, st, at((-.012, .0215, -.002), FACE_BACK), holes=[rrect(.029, .019, .001, 1)]); gbox(mb, (.029, .0012, .019), (-.012, .0219, -.002), "PAL_Paper")
    text(mb, "24", .0090, at((-.012, .0226, -.002), FACE_BACK), dk, .15, .0003)
    turn(mb, bead(.0085, 0, .0016, .0005), dk, 16, at((0, 0, -.0455), _rot("X", 180)))
    # Riemenoesen und Lederriemen, der hinter der Kamera durchhaengt
    for sx in (-1, 1): torus(mb, .0044, .0011, st, at((sx * .0735, 0, .036), _rot("X", 90)), 12, 5); turn(mb, [(.0034, 0), (.0024, .004)], st, 10, at((sx * .0705, 0, .0400), ALONG_X if sx > 0 else ALONG_NEG_X))
    sweep(mb, [(.0770, 0, .034), (.0880, .006, .012), (.0860, .026, -.022), (.060, .048, -.048), (.020, .058, -.058), (-.020, .058, -.056), (-.060, .048, -.044), (-.0860, .026, -.018), (-.0880, .006, .014), (-.0770, 0, .034)], .0060, "PAL_Leather", 4, 4, ry=.0011, side=(0, 0, 1))
    for sx in (-1, 1): rbox(mb, (.0055, .0090, .0135), (sx * .0878, .0085, .006), "PAL_Brass", .0012, 1)
    return done(mb, name)

def section(xs, y, zs):
    """Rechteck-Querschnitt in einer Ebene y = const: 4 Punkte."""
    return [(x, y, z) for x in xs for z in zs]

def handle(mb, profile, flat_x=1.0, mat="PAL_WoodFresh", segs=8, loc=(0, 0, 0)):
    """Stiel als Mehrkant-Prisma entlang Z. profile = [(Radius in Y, z), ...]; flat_x staucht den Querschnitt in X
    (ovaler Axtstiel). Flaechen liegen in den Achsrichtungen (8 Kanten) bzw. vorn/hinten (6 Kanten)."""
    M = Matrix.Translation(Vector(loc)) @ Matrix.Diagonal((flat_x, 1.0, 1.0, 1.0))
    return lathe(mb, profile, segs, mat, M, phase=(math.pi / segs if segs % 4 == 0 else 0.0))

def wrap(mb, z0, z1, r, flat_x=1.0, n=3, mat="PAL_WoodDark", segs=8):
    """Griffwicklung (Lederband): n kantige Baender um den Stiel zwischen z0 und z1, dazwischen schmale Fugen, in denen das
    Holz sichtbar bleibt. r = Radius in Y, knapp ueber dem Stiel (liegt auf, D3)."""
    h = (z1 - z0) / (n + (n - 1) * 0.22)
    for k in range(n):
        za = z0 + k * h * 1.22
        handle(mb, [(r, za), (r, za + h)], flat_x, mat, segs)

def tube(mb, pts, r, mat, segs=4, ry=None, side=(1, 0, 0), closed=False):
    """Stab mit festem Querschnitt entlang eines Linienzugs, an den Knicken exakt auf Gehrung (eine geschlossene Insel).
    r = halbe Breite in Richtung side, ry = halbe Breite quer dazu (Vorgabe r). segs=4: Rechteckprofil, sonst Vieleck.
    closed=True: Ring (Schnur, Band), sonst mit Endflaechen."""
    P = [Vector(p) for p in pts]; n = len(P); ry = r if ry is None else ry
    def d(i): return (P[(i + 1) % n] - P[i]).normalized()
    side = Vector(side); d0 = d(0)
    if abs(side.dot(d0)) > 0.95: side = Vector((0, 1, 0)) if abs(d0.y) < 0.9 else Vector((0, 0, 1))
    u = (side - d0 * side.dot(d0)).normalized(); w = d0.cross(u)
    k = math.sqrt(2.0) if segs == 4 else 1.0; ph = math.pi / segs
    ring = [P[0] + u * (r * k * math.cos(ph + TAU * i / segs)) + w * (ry * k * math.sin(ph + TAU * i / segs)) for i in range(segs)]
    def onto(vs, along, p, normal):
        return [v + along * ((p - v).dot(normal) / along.dot(normal)) for v in vs]
    if closed: ring = onto(ring, d0, P[0], (d(n - 1) + d0).normalized())
    rings = [ring]
    for i in range(1, n):
        din = d(i - 1)
        normal = (din + d(i)).normalized() if (closed or i < n - 1) else din
        rings.append(onto(rings[-1], din, P[i], normal))
    tb = bmesh.new(); V = [[tb.verts.new(v) for v in rg] for rg in rings]
    pairs = list(zip(V, V[1:])) + ([(V[-1], V[0])] if closed else [])
    for a, b in pairs:
        for i in range(segs):
            j = (i + 1) % segs
            tb.faces.new((a[i], a[j], b[j], b[i]))
    if not closed:
        tb.faces.new(list(reversed(V[0]))); tb.faces.new(V[-1])
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces)
    return _finish(mb, tb, mat, None, True)

def hull2d(pts):
    """Konvexe Huelle in 2D (gegen den Uhrzeigersinn), ohne kollineare Punkte."""
    pts = sorted(set((round(a, 6), round(b, 6)) for a, b in pts))
    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 1e-9:
                out.pop()
            out.append(p)
        return out[:-1]
    return half(pts) + half(pts[::-1])

def offset2d(poly, dist):
    """Konvexes Vieleck (gegen den Uhrzeigersinn) um dist nach aussen versetzen."""
    out = []; n = len(poly)
    for i in range(n):
        a, b, c = Vector(poly[i - 1]), Vector(poly[i]), Vector(poly[(i + 1) % n])
        n1 = Vector(((b - a).y, -(b - a).x)).normalized(); n2 = Vector(((c - b).y, -(c - b).x)).normalized()
        m = (n1 + n2).normalized()
        out.append(tuple(b + m * (dist / m.dot(n1))))
    return out

def lens(mb, M, r_out, length, mat, glass_inset=0.008, wall=0.005, r_back=None, segs=8):
    """Objektiv-/Lampenrohr entlang lokal Z mit echter Vertiefung vorn und Glasscheibe auf dem Grund der Vertiefung."""
    ph = math.pi / segs
    prof = [(r_back or r_out, 0.0), (r_out, length), (r_out - wall, length), (r_out - wall, length - glass_inset)]
    if r_back and r_back != r_out: prof.insert(1, (r_out, length * 0.35))
    lathe(mb, prof, segs, mat, M, phase=ph)
    lathe(mb, [(r_out - wall - 0.0006, length - glass_inset), (r_out - wall - 0.0006, length - glass_inset + 0.002)], segs, "PAL_Glass", M, phase=ph)

# --- Trag-Gegenstaende (Pivot Boden-Mitte, je hoechstens 1500 Dreiecke) -----------------------------------------------
def _billet(mb, rng, ring, x0, x1, bark, M, inner="PAL_WoodFresh"):
    """Holzscheit entlang lokal X: ring = Querschnitt [(y, z)], bark(k) = Feld k ist Rinde; Enden helle Saegeflaechen mit Jahrringen."""
    rings = []; n = len(ring)
    for i, x in enumerate((x0, x0 + .006, x0 + (x1 - x0) * .33, x0 + (x1 - x0) * .67, x1 - .006, x1)):
        k = .965 if i in (0, 5) else 1.0; j = [1 + (rng.uniform(-.045, .045) if 0 < i < 5 else 0) for _ in range(n)]
        rings.append([(x, y * k * j[a], z * k * j[a]) for a, (y, z) in enumerate(ring)])
    skin(mb, rings, lambda j, k: "PAL_Bark" if bark(k) and 0 < j < 4 else inner, 34, "PAL_WoodEnd", "PAL_WoodEnd", M=M)

def item_wood(name="SM_Item_Wood"):
    """Buendel Brennholz: ein Rundling, ein halbes und zwei gespaltene Scheite mit Rinde, Saegeflaechen mit Jahrringen, Aststummel und
    zweimal gewickeltem Seil mit Knoten."""
    mb = MeshBuilder(); rng = random.Random(11); L = .40; r = .048
    full = [(r * math.cos(TAU * i / 14), r * math.sin(TAU * i / 14)) for i in range(14)]
    half = arc(0, -.020, .056, 0, 180, 9) + [(-.020, -.024), (.018, -.017)]
    wedge = arc(-.030, -.028, .078, 4, 86, 7) + [(-.034, -.034)]
    quart = arc(-.024, -.024, .066, -2, 92, 7) + [(-.026, -.030)]
    parts = [(full, lambda k: True, at((-.006, -.050, .0475))), (wedge, lambda k: k < 7, at((.008, .042, .0342))),
             (half, lambda k: k < 9, at((.004, -.012, .1195), _rot("X", 6))), (quart, lambda k: k < 7, at((-.010, .070, .1130), _rot("X", -52)))]
    out = []
    for ring, bark, M in parts:
        _billet(mb, rng, ring, -L / 2 + rng.uniform(-.010, .006), L / 2 + rng.uniform(-.006, .010), bark, M)
        out += [((M @ Vector((0, y, z))).y, max((M @ Vector((0, y, z))).z, .003)) for y, z in ring]
    zmin = min(p[1] for p in out); loop = offset2d(hull2d(out), .003)
    for x in (.012, .030): sweep(mb, [(x + .003 * math.sin(i), y, z) for i, (y, z) in enumerate(loop)], .0052, "PAL_Rope", 6, 1, closed=True)
    top = max(loop, key=lambda p: p[1])
    ball(mb, .0125, (.021, top[0], top[1] + .003), "PAL_Rope", 8, 5, (1.2, 1, .8))
    sweep(mb, [(.021, top[0], top[1] + .004), (.040, top[0] - .016, top[1] + .008), (.052, top[0] - .034, top[1] - .006)], .0045, "PAL_Rope", 6, 3)
    sweep(mb, [(.021, top[0], top[1] + .004), (.002, top[0] + .012, top[1] + .010), (-.012, top[0] + .030, top[1] - .004)], .0045, "PAL_Rope", 6, 3)
    turn(mb, [(.013, 0), (.011, .018), (.0095, .020)], lambda j, k: "PAL_Bark", 8, at((-.110, -.012, .154), _rot("X", 14)))
    ob = done(mb, name); lo = min(v.co.z for v in ob.data.vertices)
    for v in ob.data.vertices: v.co.z -= lo
    return ob

def _strap_loop(mb, x, hy, z0, z1, mat="PAL_Rope", w=0.012, t=0.002):
    """Band um ein rechteckiges Buendel (Schleife in der YZ-Ebene bei x), liegt aussen auf."""
    tube(mb, [(x, -hy - t, z0 - t), (x, hy + t, z0 - t), (x, hy + t, z1 + t), (x, -hy - t, z1 + t)], w, mat, segs=4, ry=t, closed=True)

def _board(mb, L, w, t, M, mat="PAL_WoodFresh", c=.002, cup=0.0):
    """Gehobeltes Brett entlang lokal X mit gebrochenen Laengskanten und Stirnholz an den Enden; cup = leichte Schuesselung."""
    q = [(-w / 2 + c, 0), (0, cup), (w / 2 - c, 0), (w / 2, c), (w / 2, t - c), (w / 2 - c, t), (0, t + cup), (-w / 2 + c, t), (-w / 2, t - c), (-w / 2, c)]
    skin(mb, [[(x, y, z) for y, z in q] for x in (-L / 2, L / 2)], mat, 0, "PAL_WoodEnd", "PAL_WoodEnd", M=M)

def item_plank(name="SM_Item_Plank"):
    """Bretterbuendel 0.60 x 0.24 m: sieben Bretter ungleicher Laenge mit Stirnholz, Astloechern, Naegeln und Zimmermannsstrichen,
    ein graues Altbrett obenauf, zwei Seilbunde mit Knoten."""
    mb = MeshBuilder(); rng = random.Random(6); th = .022; z = 0.0
    rows = [((-.0615, .118, .600, "PAL_WoodFresh"), (.0605, .119, .585, "PAL_WoodFresh")), ((-.0595, .120, .575, "PAL_WoodFresh"), (.0625, .114, .602, "PAL_WoodWeathered")),
            ((-.0615, .116, .596, "PAL_WoodFresh"), (.0590, .118, .570, "PAL_WoodFresh"))]
    for j, row in enumerate(rows):
        for y, w, L, m in row: _board(mb, L, w, th - .0012, at((rng.uniform(-.012, .012), y, j * th), _rot("Z", rng.uniform(-.6, .6))), m)
    _board(mb, .540, .090, .019, at((.014, -.018, 3 * th), _rot("Z", 3.5)), "PAL_WoodWeathered", cup=.0015)
    tr = tree_of(mb); zt = 3 * th + .06
    for x, y, r in ((-.115, -.030, .010), (.090, .000, .007), (.215, .092, .009), (-.225, .080, .007)):      # Astloecher
        patch(mb, at((x, y, zt)), 1, 1, "PAL_WoodDark", .0004, 4, 2, tree=tr, sink=.0006, shape=lambda a, b, x=x, r=r: (r * 1.5 * (2 * a - 1), r * .8 * (2 * b - 1) * math.sqrt(max(.05, 1 - (2 * a - 1) ** 2))))
    for x, y in ((-.235, -.040), (-.235, .000), (.262, -.022), (.262, .012)): rivet(mb, at((x + .014, y, 3 * th + .019)), .0042, "PAL_MetalRust")
    for x in (.02, .026): patch(mb, at((x, .085, zt), _rot("Z", 4)), .0012, .060, "PAL_MetalDark", .0003, 1, 1, tree=tr, sink=.0004)
    for x in (-.165, .170):
        for d in (-.006, .0065):
            out = [(-.1215, -.0015), (.1225, -.0015), (.1225, 3 * th), (.030, 3 * th + .0212), (-.066, 3 * th + .0212), (-.1215, 3 * th)]
            sweep(mb, [(x + d, y, zz) for y, zz in offset2d(hull2d(out), .0044)], .0045, "PAL_Rope", 6, 1, closed=True)
        ball(mb, .0115, (x, -.1290, .046), "PAL_Rope", 8, 5, (1.25, .8, 1)); sweep(mb, [(x, -.131, .046), (x + .010, -.139, .030), (x + .012, -.137, .008)], .0040, "PAL_Rope", 6, 3)
    ob = done(mb, name); lo = min(v.co.z for v in ob.data.vertices)
    for v in ob.data.vertices: v.co.z -= lo
    return ob

def item_stone(name="SM_Item_Stone"):
    """Vier kantige Bruchsteine (assets_stone.chip_stone), der grosse mit heller Ader und Moospolster, Splitter am Fuss."""
    mb = MeshBuilder(); rng = random.Random(7)
    tops = chip_stone(mb, rng, (-.040, .012), (.215, .175, .145), cuts=15, yaw=.35, lean=(.08, -.06), dark=.25, keep=(.70, .95))
    if tops: moss_pad(mb, tops[0], lift=.010, sink=.006, shrink=.62, rng=rng)
    chip_stone(mb, rng, (.112, -.028), (.120, .100, .082), cuts=13, yaw=1.2, lean=(-.1, .12), mats=("PAL_RockDark", "PAL_RockDark", "PAL_Rock"), keep=(.70, .95))
    chip_stone(mb, rng, (.088, .078), (.090, .072, .052), cuts=12, yaw=2.1, mats=("PAL_RockDark", "PAL_Ash", "PAL_CrateStencil"), keep=(.70, .95))
    chip_stone(mb, rng, (.018, -.106), (.070, .052, .036), cuts=11, yaw=.8, keep=(.70, .95))
    for x, y, s in ((-.105, -.095, .026), (-.072, -.112, .018), (.150, .040, .020), (.075, -.098, .016)): chip_stone(mb, rng, (x, y), (s, s * .8, s * .55), cuts=5)
    tr = tree_of(mb); P = [(-.140, .030), (-.105, .046), (-.070, .040), (-.035, .062), (.004, .070), (.040, .092)]    # Quarzader an der Vorderseite
    patch(mb, at((-.04, -.30, 0), FACE_FRONT), 1, 1, "PAL_CrateStencil", .0007, 10, 1, tree=tr, sink=.002, dist=.36, shape=lambda a, b: (-.105 + .150 * a, .040 + .055 * a + .007 * math.sin(a * 17) + (.004 + .004 * math.sin(a * 9) ** 2) * (b - .5) * 2 * min(1, 6 * a, 6 * (1 - a)) + .0004 * b))
    return done(mb, name)

def _gear2d(r0, r1, n):
    out = []
    for i in range(n):
        a = TAU * i / n; w = TAU / n
        out += [(r * math.cos(a + d * w), r * math.sin(a + d * w)) for r, d in ((r0, -.32), (r1, -.17), (r1, .17), (r0, .32))]
    return out

def item_scrap(name="SM_Item_Scrap"):
    """Altmetall: verbogenes Winkelblech mit Loechern und ausgefranster Kante, Rohrstueck mit Flansch, Zahnrad mit Speichenloechern,
    Spiralfeder, Kettenrest, Bolzen und Muttern. Alles liegt auf dem Blech."""
    mb = MeshBuilder(); t = .005; rng = random.Random(3)
    edge = [(-.150, -.108), (.105, -.112), (.128, -.100), (.146, -.112), (.152, -.060), (.140, -.045), (.151, -.020), (.149, .085), (.120, .112), (-.150, .110)]
    plate(mb, edge, t, "PAL_MetalRust", holes=[circle(.118, .080, .008, 8), circle(.118, -.075, .008, 8)])
    plate(mb, [(-.108, 0), (.110, 0), (.106, .098), (.060, .110), (.030, .094), (-.020, .112), (-.108, .104)], t, "PAL_MetalRust", at((-.1465, 0, .003), _rot("Y", -7) @ FACE_LEFT), holes=[circle(-.070, .070, .008, 8), circle(.075, .066, .008, 8)])
    M = at((-.125, .068, t + .0285), ALONG_X); turn(mb, [(.0285, 0), (.0285, .009), (.0205, .010), (.0205, .215), (.0230, .217), (.0230, .232), (.0165, .232), (.0165, .205)], "PAL_MetalGrey", 14, M)   # Rohr mit Flansch
    for a in range(45, 360, 90): hexnut(mb, M @ at((.0245 * math.cos(math.radians(a)), .0245 * math.sin(math.radians(a)), .009)), .0042, .004, "PAL_MetalRust", None)
    G = at((.040, -.036, t), _rot("Z", 8)); hol = [circle(.0225 * math.cos(math.radians(a)), .0225 * math.sin(math.radians(a)), .0072, 8) for a in range(0, 360, 72)]
    plate(mb, _gear2d(.0410, .0500, 14), .010, "PAL_MetalDark", G, holes=hol + [circle(0, 0, .0065, 8)]); ring_band(mb, .0068, .018, .0048, 0, "PAL_Steel", G, 12)
    n = 26; sweep(mb, [(-.108 + .052 * i / n, -.066 + .013 * math.cos(i * 1.05), t + .0155 + .013 * math.sin(i * 1.05)) for i in range(n + 1)], .0021, "PAL_Steel", 5, 1)     # Feder
    for i in range(4):                                                                              # Kette
        torus(mb, .0068, .0019, "PAL_MetalGrey", at((.098 + .0085 * i, .028 - .012 * i, t + (.0024 if i % 2 == 0 else .0068)), _rot("Z", -52) @ _rot("X", 90 if i % 2 else 8)), 8, 4, 1.35)
    B = at((-.062, .004, t + .0072), _rot("Z", 35) @ ALONG_X); turn(mb, [(.0075, 0), (.0082, .001), (.0082, .006), (.0075, .007)], "PAL_MetalRust", 6, B, sharp=20); turn(mb, [(.0042, .006), (.0042, .044), (.0034, .046)], "PAL_MetalRust", 8, B)
    hexnut(mb, at((-.020, -.090, t), _rot("Z", 12)), .0100, .0075, "PAL_MetalGrey", None); hexnut(mb, at((.112, -.030, t), _rot("Z", 40)), .0085, .0065, "PAL_Brass", None)
    return done(mb, name)

def item_metal_sheet(name="SM_Item_MetalSheet"):
    """Zwei flache Bleche (oberes mit hochgebogener Ecke), darauf zwei Wellbleche mit runden Wellen, Rostflecken, Nagelloechern und
    Beulen, mit Draht gebuendelt."""
    mb = MeshBuilder(); t = .004; rng = random.Random(8)
    plate(mb, [(-.250, -.175), (.250, -.175), (.250, .175), (-.250, .175)], t, "PAL_MetalDark")
    q = [[(x, y, t + .0012 + (max(0, (x + y * 1.2 - .30)) ** 1.5 * .62)) for y in [-.172 + .344 * j / 6 for j in range(7)]] for x in [-.246 + .496 * i / 7 for i in range(8)]]
    skin(mb, [r + [(x, y, z + .0025) for x, y, z in reversed(r)] for r in q], "PAL_MetalGrey", 30, M=_rot("Z", 3).to_4x4())
    def wavy(x0, L, w, waves, amp, z, mat, yaw, n=5):
        m = waves * 4; rows = []
        for i in range(n + 1):
            x = x0 + L * i / n; lo = [(x, -w / 2 + w * j / m, z + amp * (1 - math.cos(TAU * waves * j / m)) + rng.uniform(-.0008, .0008) * (0 < i < n)) for j in range(m + 1)]
            rows.append(lo + [(a, b, c + .0022) for a, b, c in reversed(lo)])
        skin(mb, rows, mat, 62, M=_rot("Z", yaw).to_4x4())
    wavy(-.250, .490, .335, 7, .0085, .0095, "PAL_MetalGrey", -4); wavy(-.235, .478, .300, 6, .0092, .0320, "PAL_Steel", 2.5, 4)
    tr = tree_of(mb)
    for x, y, w, h in ((-.19, .09, .085, .060), (.17, -.10, .070, .075), (-.02, .125, .10, .030), (.205, .07, .040, .055)):
        qq = [rng.uniform(.65, 1.2) for _ in range(8)]
        patch(mb, at((x, y, .12)), w, h, "PAL_MetalRust", .0006, 5, 5, tree=tr, sink=.0012, shape=lambda a, b, w=w, h=h, qq=qq: ((a - .5) * w * math.sqrt(max(.08, 1 - (2 * b - 1) ** 2)) * qq[int(b * 7)], (b - .5) * h * qq[int(a * 7)]))
    for x in (-.215, .222):
        for y in (-.098, .002, .100): rivet(mb, facing((x, y, .0535), (0, 0, 1)), .0050, "PAL_MetalRust", 6)
    for x in (-.090, .110):                                                                         # Bindedraht
        sweep(mb, [(x, -.178, -.0005), (x, .178, -.0005), (x, .182, .020), (x, .150, .0545), (x, 0, .0555), (x, -.150, .0545), (x, -.182, .020)], .0017, "PAL_MetalDark", 5, 1, closed=True)
        sweep(mb, [(x, -.030, .0565), (x + .010, -.034, .064), (x + .016, -.026, .072)], .0016, "PAL_MetalDark", 5, 2)
    return done(mb, name)

def item_small_parts(name="SM_Item_SmallParts"):
    """Offene Sortierschachtel 0.20 x 0.14 m mit Fingerzinken, zwei Trennwaenden und Etikett: Muttern, Messingbuchsen, Schrauben, Naegel,
    Feder, kleines Zahnrad."""
    mb = MeshBuilder(); W, D, H, t = .20, .14, .060, .009; rng = random.Random(12)
    mb.box((W - 2 * t, D - 2 * t, .008), loc=(0, 0, .004), mat="PAL_WoodDark", bevel=0)
    for sy in (-1, 1): mb.box((W, t, H), loc=(0, sy * (D / 2 - t / 2), H / 2), mat="PAL_WoodFresh", bevel=.0012)
    for sx in (-1, 1):
        mb.box((t, D - 2 * t, H), loc=(sx * (W / 2 - t / 2), 0, H / 2), mat="PAL_WoodFresh", bevel=.0012)
        for sy in (-1, 1):                                                                          # Zinken, als Stirnholz sichtbar
            for k in (0, 1): gbox(mb, (t * .98, .0012, .013), (sx * (W / 2 - t / 2), sy * (D / 2 + .0002), .014 + k * .028), "PAL_WoodDark")
    gbox(mb, (.005, D - 2 * t, H - .016), (-.018, 0, H / 2 - .004), "PAL_WoodWeathered"); gbox(mb, (W / 2 + .018 - t - .0025, .005, H - .018), (-.0155 + (W / 2 + .018 - t) / 2, .008, H / 2 - .005), "PAL_WoodWeathered")
    zb = .024
    gbox(mb, (.066, D - 2 * t - .001, .016), (-.0555, 0, .016), "PAL_MetalGrey"); gbox(mb, (.104, .050, .014), (.0370, .0365, .015), "PAL_Brass"); gbox(mb, (.104, .064, .014), (.0370, -.0285, .015), "PAL_MetalDark")
    for i in range(9):                                                                              # Muttern
        x, y = -.074 + (i % 3) * .019 + rng.uniform(-.002, .002), -.046 + (i // 3) * .038 + rng.uniform(-.008, .008)
        hexnut(mb, at((x, y, zb + rng.uniform(-.002, .003)), _rot("X", rng.uniform(-22, 22)) @ _rot("Y", rng.uniform(-20, 20)) @ _rot("Z", rng.uniform(0, 60))), rng.choice((.0085, .0100)), .0065, rng.choice(("PAL_Steel", "PAL_MetalGrey")), None)
        hexnut(mb, at((x + .006, y + .010, zb - .003), _rot("X", 30)), .006, .005, "PAL_MetalDark", None) if i % 2 else None
    for i in range(5):                                                                              # Messingbuchsen
        M = at((-.002 + i * .019, .036 + (.010 if i % 2 else -.008), zb - .004), _rot("X", rng.uniform(-14, 14)) @ (_rot("Y", 82) if i == 2 else _rot("Y", rng.uniform(-12, 12)))); ring_band(mb, .0048, rng.uniform(.014, .022), .0024, 0, "PAL_Brass", M, 10)
    for i in range(7):                                                                              # Holzschrauben und Naegel
        a = rng.uniform(-60, 60); M = at((-.004 + i * .0125, -.030 + rng.uniform(-.014, .014), zb + rng.uniform(0, .005)), _rot("Z", a) @ _rot("Y", rng.uniform(78, 96)))
        turn(mb, [(.0046, 0), (.0046, .0012), (.0020, .0040), (.0018, .018), (.0003, .024)], "PAL_Steel" if i % 2 else "PAL_MetalRust", 7, M @ at((0, 0, -.012)))
    n = 18; sweep(mb, [(.046 + .034 * i / n, -.050 + .0062 * math.cos(i * 1.4), zb + .006 + .0062 * math.sin(i * 1.4)) for i in range(n + 1)], .0011, "PAL_Steel", 4, 1)
    plate(mb, _gear2d(.0100, .0130, 10), .004, "PAL_Brass", at((.070, -.018, zb + .002), _rot("X", 16)), holes=[circle(0, 0, .0035, 6)])
    plate(mb, rrect(.060, .026, .003, 1), .0010, "PAL_Paper", at((-.030, -D / 2, .031), FACE_FRONT)); text(mb, "M8", .013, at((-.030, -D / 2 - .001, .031), FACE_FRONT), "PAL_MetalDark", .15, .0004)
    for sx in (-1, 1): rivet(mb, facing((-.030 + sx * .026, -D / 2 - .0010, .031), (0, -1, 0)), .0018, "PAL_Brass", 6)
    return done(mb, name)

def item_glass(name="SM_Item_Glass"):
    """Zwei Glasscheiben 0.40 x 0.40 m im Transportrahmen: Sockel mit Kufen und Nut, verzapfte Pfosten, Diagonalstreben, Filzstreifen,
    Tragleiste mit Seilgriff, Papierkreuz auf der Scheibe, Warnschild."""
    mb = MeshBuilder()
    for sx in (-1, 1): mb.box((.050, .130, .020), loc=(sx * .185, 0, .010), mat="PAL_WoodDark", bevel=.003)
    for sy in (-1, 1): mb.box((.460, .036, .020), loc=(0, sy * .032, .030), mat="PAL_WoodFresh", bevel=.002)
    mb.box((.440, .024, .012), loc=(0, 0, .026), mat="PAL_WoodWeathered", bevel=0)
    for sx in (-1, 1):
        mb.box((.028, .046, .428), loc=(sx * .2155, 0, .254), mat="PAL_WoodFresh", bevel=.002)
        for sy in (-1, 1):
            mb.beam((sx * .2155, sy * .058, .018), (sx * .2155, sy * .022, .150), .020, .012, mat="PAL_WoodWeathered", bevel=.0015, up=(1, 0, 0))
            for z in (.034, .444): screw(mb, facing((sx * .2155, sy * (.0505 if z < .1 else .0235), z), (0, sy, 0)), .0050, "PAL_Brass", 40, segs=8)
    mb.box((.470, .050, .026), loc=(0, 0, .455), mat="PAL_WoodFresh", bevel=.003)
    for y in (-.0085, .0085): mb.box((.402, .0040, .400), loc=(0, y, .238), mat="PAL_Glass", bevel=0)
    for sx in (-1, 1): gbox(mb, (.006, .030, .360), (sx * .1985, 0, .238), "PAL_WoolRed")          # Filz
    F = at((0, -.0106, .238), FACE_FRONT)
    for a in (45, -45): plate(mb, [(-.250, -.009), (.250, -.009), (.250, .009), (-.250, .009)], .0005, "PAL_Paper", F @ _rot("Z", a).to_4x4() @ at((0, 0, .0004 if a > 0 else 0)))
    plate(mb, rrect(.120, .070, .006, 2), .0024, "PAL_Paper", at((0, -.0116, .238), FACE_FRONT)); text(mb, "GLAS", .026, at((0, -.0140, .238), FACE_FRONT), "PAL_SignalRed", .15, .0005)
    sweep(mb, [(-.070, 0, .466), (-.066, 0, .486), (-.030, 0, .500), (.030, 0, .500), (.066, 0, .486), (.070, 0, .466)], .0060, "PAL_Rope", 8, 3)
    for sx in (-1, 1): turn(mb, bead(.0095, 0, .004, .001), "PAL_MetalDark", 10, at((sx * .070, 0, .467)))
    return done(mb, name)

def item_paint(name="SM_Item_Paint"):
    """Farbdose 0.11 m, 0.12 m hoch: gerollte Raender, Deckelfalz mit Farbe, Papieretikett mit Tanne und Farbfeld, Farbnasen ueber den Rand,
    Drahtbuegel mit Holzgriff, angelehntes Ruehrholz."""
    mb = MeshBuilder(); r, h = .055, .120; st = "PAL_Steel"; red = "PAL_SignalRed"
    turn(mb, [(r - .003, .0), (r + .0014, .0008), (r + .0020, .0030), (r, .0052), (r, h - .008), (r + .0020, h - .0058), (r + .0020, h - .0020), (r, h), (r - .0052, h), (r - .0060, h - .0060)], st, 22)
    turn(mb, [(r - .0065, h - .0085), (r - .0065, h - .0045), (r - .012, h - .0040), (0, h - .0036)], red, 20, sharp=60)
    turn(mb, [(r + .0002, .020), (r + .0009, .0203), (r + .0009, .0957), (r + .0002, .096)], "PAL_Paper", 22)
    turn(mb, [(r + .0009, .024), (r + .0014, .0243), (r + .0014, .0417), (r + .0009, .042)], red, 22)
    tr = tree_of(mb); F = at((0, -.2, .068), FACE_FRONT)
    for k, (w, y0, hh) in enumerate(((.034, -.018, .018), (.027, -.006, .016), (.018, .005, .016))): patch(mb, F, 1, 1, "PAL_PinNeedle", .0005, 4, 1, tree=tr, sink=.0004, shape=lambda a, b, w=w, y0=y0, hh=hh: ((a - .5) * w * (1.04 - b), y0 + b * hh))
    text(mb, "ROT", .012, at((0, -.2, .033), FACE_FRONT), "PAL_Paper", .16, .0004, tr)
    for az, w, L in ((-70, .010, .046), (-52, .007, .026), (-118, .012, .034), (60, .009, .040), (150, .010, .022)):
        a = math.radians(az); d = Vector((math.cos(a), math.sin(a), 0)); patch(mb, facing(d * .2 + Vector((0, 0, h - L / 2 - .001)), d), w, L, red, .0010, 3, 5, tree=tr, sink=.0006, puff=.0010, shape=lambda p, q, w=w, L=L: ((p - .5) * w * (.75 + .5 * (1 - q) ** 3 if q < .8 else 1.0) * (1 if q > .05 else .5), (q - .5) * L))
        ball(mb, w * .5, d * (r - .001) + Vector((0, 0, h + .0002)), red, 6, 4, (1, 1, .5))
    for sx in (-1, 1): turn(mb, [(.0090, -.001), (.0085, .0015), (.0055, .0030), (.0030, .0055), (.0024, .0070)], st, 12, at((sx * r, 0, .104), ALONG_X if sx > 0 else ALONG_NEG_X))
    x0 = r + .0052; sweep(mb, [(x0, 0, .104), (x0 + .003, 0, .125), (x0 - .006, 0, .152), (.032, 0, .172), (0, 0, .178), (-.032, 0, .172), (-x0 + .006, 0, .152), (-x0 - .003, 0, .125), (-x0, 0, .104)], .0016, "PAL_MetalDark", 6, 3)
    turn(mb, [(.0040, -.026), (.0068, -.022), (.0074, 0), (.0068, .022), (.0040, .026)], "PAL_WoodFresh", 12, at((0, 0, .1772), ALONG_X), sharp=50)
    _board(mb, .150, .016, .0035, at((.0690, .026, .0735), _rot("Z", 25) @ _rot("Y", -78)), "PAL_WoodFresh", .0008)
    return done(mb, name)

def item_cloth(name="SM_Item_Cloth"):
    """Drei gefaltete Stoffbahnen (Leinen, rote Wolle mit Streifen, helles Tuch): jede in Lagen mit runder Bugkante gelegt, ein Zipfel haengt
    heraus, kreuzweise verschnuert mit Schleife, Garnrolle obenauf."""
    mb = MeshBuilder(); z = 0.0; rng = random.Random(5)
    def fold(W, D, n, t, mat, z, yaw, stripe=None):
        """Schlangenfalte: Querschnitt (y, z) einer einzigen Stoffbahn, entlang X gezogen."""
        mid = []; hd = D / 2
        for k in range(n):
            s = 1 if k % 2 == 0 else -1; zc = z + t * (k + .5); e = hd - t * .5 - rng.uniform(0, .006)
            mid += [(-s * (hd - t * .6 if k else hd - .004), zc), (0, zc + rng.uniform(-.0008, .0010)), (s * e, zc)]
            if k < n - 1: mid.append((s * (e + t * .62), zc + t * .5))
        half = t * .46; P = [Vector(p) for p in mid]; L, R = [], []
        for i, p in enumerate(P):
            d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized(); q = Vector((-d.y, d.x)) * half; L.append(p + q); R.append(p - q)
        loop = L + R[::-1]
        rows = [[(x, y * (1 + .010 * math.sin(x * 40 + k)), zz) for k, (y, zz) in enumerate(loop)] for x in (-W / 2, -W * .16, W * .16, W / 2)]
        skin(mb, rows, (lambda j, k: stripe if j == 1 else mat) if stripe else mat, 62, M=_rot("Z", yaw).to_4x4())
        return z + t * n
    z = fold(.300, .222, 3, .0125, "PAL_Canvas", 0, 0); z = fold(.288, .206, 3, .0105, "PAL_WoolRed", z, 1.6, "PAL_WoolCream"); z = fold(.296, .212, 3, .0090, "PAL_WoolCream", z, -1.4)
    tr = tree_of(mb)
    patch(mb, at((.085, -.26, .026), FACE_FRONT), .070, .050, "PAL_WoolBlue", .0022, 4, 4, tree=tr, puff=.003, shape=lambda a, b: ((a - .5) * .070 * (.3 + .7 * b), (b - .5) * .050))        # Flicken / Zipfel
    for k in range(6): patch(mb, at((-.140 + k * .009, 0, z + .05)), .0016, .20, "PAL_WoolRed", .0006, 1, 3, tree=tr, sink=.0004)
    for x in (.030,): sweep(mb, [(x, -.1125, -.0015), (x, .1125, -.0015), (x, .1165, .045), (x, .104, z + .001), (x, 0, z + .0035), (x, -.104, z + .001), (x, -.1165, .045)], .0032, "PAL_Rope", 6, 1, closed=True)
    sweep(mb, [(-.151, -.020, -.0015), (.151, -.020, -.0015), (.1535, -.020, .045), (.147, -.020, z + .001), (0, -.020, z + .0038), (-.147, -.020, z + .001), (-.1535, -.020, .045)], .0032, "PAL_Rope", 6, 1, closed=True)
    ball(mb, .0080, (.030, -.020, z + .006), "PAL_Rope", 7, 5)
    for s in (-1, 1):
        sweep(mb, [(.030, -.020, z + .007), (.030 + s * .020, -.030, z + .020), (.030 + s * .046, -.040, z + .014), (.030 + s * .038, -.050, z + .005), (.030 + s * .012, -.032, z + .006)], .0028, "PAL_Rope", 5, 2)
        sweep(mb, [(.030, -.020, z + .006), (.030 + s * .016, -.044, z + .008), (.030 + s * .026, -.070, z + .004)], .0028, "PAL_Rope", 5, 2)
    M = at((-.085, .045, z + .0125), _rot("Z", 25) @ ALONG_X); turn(mb, [(.0125, -.022), (.0125, -.018), (.0105, -.0165), (.0112, 0), (.0105, .0165), (.0125, .018), (.0125, .022)], lambda j, k: "PAL_WoodFresh" if j in (0, 1, 4, 5) else "PAL_WoolBlue", 14, M)
    return done(mb, name)

def item_electronics(name="SM_Item_Electronics"):
    """Roehren-Baugruppe: gekantetes Blechchassis, Trafo mit Blechpaket und Wicklung, zwei Roehren mit Innenleben auf Bakelitsockeln,
    Elko, Drehkondensator, Widerstaende, Kabelbaum, vorn Zeigerinstrument und Drehknopf."""
    mb = MeshBuilder(); zt = .040; dk, st = "PAL_MetalDark", "PAL_Steel"
    mb.box((.180, .120, .0030), loc=(0, 0, zt - .0015), mat="PAL_MetalGrey", bevel=.001)
    for sy in (-1, 1): mb.box((.180, .0030, zt - .003), loc=(0, sy * .0585, (zt - .003) / 2), mat="PAL_MetalGrey", bevel=.001)
    for sx in (-1, 1): mb.box((.0030, .114, zt - .008), loc=(sx * .0865, 0, (zt - .008) / 2 + .005), mat="PAL_MetalGrey", bevel=0)
    # Trafo
    for k in range(4): gbox(mb, (.056, .0050, .044), (-.050, .0055 + k * .0070, zt + .023), dk if k % 2 else "PAL_MetalGrey")
    rbox(mb, (.038, .046, .026), (-.050, .016, zt + .023), "PAL_Cork", .006, 2); gbox(mb, (.040, .0480, .0060), (-.050, .016, zt + .023), "PAL_Paper")
    for sx in (-1, 1): screw(mb, at((-.050 + sx * .023, -.0005, zt + .0005)), .0040, "PAL_Brass", 30, segs=8)
    for x in (.020, .062):                                                                          # Roehren
        M = at((x, .024, zt)); turn(mb, [(.0165, 0), (.0165, .004), (.0135, .0055), (.0130, .0140)], "PAL_LeatherDark", 14, M)
        turn(mb, [(.0118, .013), (.0138, .020), (.0138, .044), (.0115, .053), (.0060, .058), (.0030, .0625), (0, .0640)], "PAL_Glass", 14, M, sharp=60)
        turn(mb, [(.0062, .015), (.0062, .043)], st, 8, M); turn(mb, bead(.0092, .0425, .0440, .0004), st, 10, M); turn(mb, [(.0022, .043), (.0022, .049)], "PAL_LampWarm", 6, M)
    turn(mb, [(.0118, zt), (.0118, zt + .034), (.0100, zt + .0360), (.0100, zt + .0345)], "PAL_WoolBlue", 14, at((.044, -.030, 0))); turn(mb, bead(.0121, zt + .004, zt + .009, .0004), "PAL_CrateStencil", 14, at((.044, -.030, 0)))
    turn(mb, bead(.0085, zt, zt + .024, .0012), "PAL_SignalRed", 12, at((.070, -.028, 0)))
    for k in range(5): plate(mb, arc(0, 0, .0135, -20, 200, 6), .0012, st, at((-.012 + k * .0032, -.020, zt + .006), ALONG_X))
    for k, (x, y, c) in enumerate(((-.030, -.038, "PAL_Cork"), (-.055, -.036, "PAL_LeatherDark"), (.012, -.044, "PAL_Cork"))):      # Widerstaende mit Farbringen
        M = at((x - .009, y, zt + .0050), ALONG_X); turn(mb, bead(.0036, 0, .018, .0012), c, 8, M)
        for j, m in enumerate(("PAL_SignalRed", "PAL_FlowerYellow")): turn(mb, [(.0039, .005 + j * .005), (.0039, .0070 + j * .005)], m, 8, M)
        sweep(mb, [(x - .016, y, zt), (x - .015, y, zt + .005), (x, y, zt + .005), (x + .015, y, zt + .005), (x + .016, y, zt)], .0007, st, 4, 1)
    for m, P in (("PAL_SignalRed", [(-.030, .010, zt + .036), (-.012, .014, zt + .030), (.002, .022, zt + .010), (.008, .024, zt + .002)]), ("PAL_FlowerYellow", [(-.030, .022, zt + .036), (0, .044, zt + .028), (.040, .048, zt + .012), (.058, .040, zt + .003)]), ("PAL_MetalDark", [(-.075, .005, zt + .012), (-.082, -.022, zt + .010), (-.074, -.045, zt + .001)])):
        sweep(mb, P, .0014, m, 5, 3)
    # Front: Instrument, Knopf, Buchse
    F = at((.036, -.060, .0205), FACE_FRONT); plate(mb, rrect(.062, .030, .003, 2), .0032, dk, F, holes=[rrect(.054, .022, .002, 1)]); gbox(mb, (.055, .0012, .023), (.036, -.0608, .0205), "PAL_LampWarm")
    for i in range(7): gbox(mb, (.0009, .0008, .006), (.036 + .019 * math.sin((i - 3) * .32), -.0616, .0150 + .012 * math.cos((i - 3) * .32)), dk, rot=_rot("Y", math.degrees((i - 3) * .32)))
    mb.beam((.036, -.0620, .0115), (.045, -.0620, .0265), .0008, .0012, mat="PAL_SignalRed", bevel=0)
    K = at((-.045, -.060, .020), ALONG_NEG_Y); turn(mb, bead(.0140, 0, .0020, .0005), st, 16, K); ribbed(mb, .0105, .0115, 14, .002, .0120, "PAL_LeatherDark", K); gbox(mb, (.0014, .0008, .0085), (-.045, -.0722, .0245), "PAL_CrateStencil")
    turn(mb, [(.0050, 0), (.0050, .004), (.0030, .0042), (.0030, .0020)], "PAL_Brass", 10, at((-.075, -.060, .020), ALONG_NEG_Y))
    return done(mb, name)

def item_fuel(name="SM_Item_Fuel"):
    """Benzinkanister 20 l: roter Blechkoerper aus zwei Halbschalen mit umlaufender Schweissnaht und X-Sicken, Schulter, dreifacher
    Rohrgriff, Hebelverschluss, Aufschrift, blankgescheuerte Kanten."""
    mb = MeshBuilder(); red = "PAL_SignalRed"; zs = .365; dk = "PAL_MetalDark"; rng = random.Random(4)
    P = [(-.170, .012), (-.158, 0), (.158, 0), (.170, .012), (.170, .335), (.152, .372), (.115, .398), (.060, .402), (-.128, .402), (-.170, .360)]
    plate(mb, P, .148, red, at((0, .074, 0), FACE_FRONT), ch=.012, sharp=50)
    ring_like(mb, P, .0035, .0050, red)
    for sy in (-1, 1):                                                                              # Sicken als X mit Rahmen
        F = at((0, sy * .0738, .185), FACE_FRONT if sy < 0 else FACE_BACK)
        plate(mb, rrect(.262, .270, .020, 3), .0032, red, F, holes=[rrect(.238, .246, .014, 3)], sharp=0)
        for a in (46, -46):
            for s in (-1, 1): plate(mb, [(.024, -.009), (.148, -.009), (.148, .009), (.024, .009)], .0044, red, F @ _rot("Z", a + (180 if s < 0 else 0)).to_4x4(), ch=.0028)
        turn(mb, [(.034, 0), (.034, .0026), (.031, .0048), (0, .0052)], red, 16, F, sharp=40)
        text(mb, "20 L", .018, F @ at((0, 0, .0051)), "PAL_CrateStencil", .16, .0006) if sy > 0 else text(mb, "B", .036, F @ at((0, 0, .0051)), "PAL_CrateStencil", .16, .0006)
    for y in (-.046, 0, .046):                                                                      # drei Rohrgriffe
        sweep(mb, [(-.112, y, .398), (-.108, y, .428), (-.088, y, .441), (.012, y, .441), (.032, y, .428), (.036, y, .398)], .0078, red, 10, 3)
    for x in (-.070, -.006): turn(mb, [(.0046, -.052), (.0046, .052)], red, 8, at((x, 0, .441), ALONG_NEG_Y))
    turn(mb, [(.0300, .384), (.0260, .398), (.0230, .404), (.0230, .414)], red, 18, at((.104, 0, 0))); turn(mb, [(.0265, .412), (.0290, .4135), (.0290, .4260), (.0250, .4300), (.0120, .4310), (0, .4310)], dk, 18, at((.104, 0, 0)))
    sweep(mb, [(.074, 0, .414, .0085, .0020), (.082, 0, .4335, .0085, .0020), (.104, 0, .4365, .0085, .0020), (.128, 0, .4330, .0080, .0020), (.140, 0, .4180, .0060, .0020)], .008, "PAL_MetalGrey", 4, 3, side=(0, 1, 0))
    turn(mb, bead(.0036, -.020, .020, .0006), "PAL_MetalGrey", 8, at((.0755, 0, .4120), ALONG_NEG_Y))
    tr = tree_of(mb)
    for k in range(9):
        x, z = rng.choice(((rng.choice((-.163, .163)), rng.uniform(.02, .32)), (rng.uniform(-.14, .14), .012))); w, h = rng.uniform(.006, .012), rng.uniform(.006, .018); s = rng.choice((-1, 1)); g = [rng.uniform(.6, 1.3) for _ in range(6)]
        patch(mb, at((x, s * .2, z), FACE_FRONT if s < 0 else FACE_BACK), w, h, "PAL_MetalRust" if k % 3 == 0 else "PAL_MetalGrey", .0005, 2, 2, tree=tr, sink=.0006, shape=lambda a, b, w=w, h=h, g=g: ((a - .5) * w * g[int(2 * b)], (b - .5) * h * g[3 + int(2 * a)]))
    return done(mb, name)

def ring_like(mb, P, out, hw, mat):
    """Flache Schweissnaht um einen konvexen Umriss P (x, z) in der Ebene y = 0: steht um out vor, Breite 2 * hw."""
    ccw = P if sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(P, P[1:] + P[:1])) > 0 else P[::-1]; Q = offset2d(ccw, out); I = offset2d(ccw, -.004)
    skin(mb, [[(i[0], -hw, i[1]), (q[0], -hw * .5, q[1]), (q[0], hw * .5, q[1]), (i[0], hw, i[1])] for i, q in zip(I, Q)], mat, 30, closed=True)

def _basket(mb):
    """Geflochtener Weidenkorb: Ruten laufen abwechselnd aussen und innen an 14 Staken vorbei, gedrehter Rand, Henkel mit Lederwicklung.
    Rueckgabe: Hoehe des Innenbodens."""
    n = 28; rows = 6; O = []
    for j in range(rows + 1):
        z = .002 + .063 * j / rows; r = .074 + .020 * (j / rows) ** .8
        for zz in ((z,) if j in (0, rows) else (z,)): O.append([((r + (.0022 if (i // 2 + j) % 2 else -.0016)) * math.cos(TAU * i / n), (r + (.0022 if (i // 2 + j) % 2 else -.0016)) * math.sin(TAU * i / n), zz) for i in range(n)])
    I = [[(r * math.cos(TAU * i / n), r * math.sin(TAU * i / n), z) for i in range(n)] for r, z in ((.0875, .0650), (.0690, .0110))]
    skin(mb, O + I, lambda j, k: "PAL_Cork" if j % 2 == 0 else "PAL_WoodDark" if j == 3 else "PAL_Batter", 42)
    for ph in (0, math.pi): sweep(mb, [((.0915 + .0030 * math.cos(i * 1.4 + ph)) * math.cos(TAU * i / 27), (.0915 + .0030 * math.cos(i * 1.4 + ph)) * math.sin(TAU * i / 27), .0655 + .0030 * math.sin(i * 1.4 + ph)) for i in range(27)], .0032, "PAL_Cork" if ph else "PAL_Batter", 4, 1, closed=True)
    H = [(.0900, 0, .050), (.0925, 0, .085), (.0840, 0, .125), (.0540, 0, .156), (0, 0, .168), (-.0540, 0, .156), (-.0840, 0, .125), (-.0925, 0, .085), (-.0900, 0, .050)]
    sweep(mb, H, .0056, "PAL_WoodDark", 6, 2, ry=.0040, side=(0, 1, 0)); sweep(mb, [(-.030, 0, .1645), (-.015, 0, .1675), (0, 0, .1682), (.015, 0, .1675), (.030, 0, .1645)], .0070, "PAL_Leather", 8, 1, ry=.0056, side=(0, 1, 0))
    return .012

def _leaf3d(mb, p, yaw, tilt, L, w, mat):
    """Kleines gewoelbtes Blatt aus einer duennen, geschlossenen Platte."""
    q = [(-.02, 0), (.18, .36), (.50, .50), (.80, .30), (1.0, 0), (.80, -.30), (.50, -.50), (.18, -.36)]; M = at(p, _rot("Z", yaw) @ _rot("Y", tilt)); cu = lambda x, y: -.25 * L * x * x + abs(y) * L * .28
    skin(mb, [[(x * L, y * w, cu(x, y) + d) for x, y in q] for d in (0, .0009)], mat, 50, M=M)

def item_berries(name="SM_Item_Berries"):
    """Weidenkorb voll Heidelbeeren, ein paar Preiselbeeren und Blaetter dazwischen."""
    mb = MeshBuilder(); z0 = _basket(mb); rng = random.Random(14)
    turn(mb, [(.0690, z0), (.0830, .052), (.055, .061), (0, .066)], "PAL_BerryDark", 12, sharp=70)
    pts = []
    for k in range(400):
        a = rng.uniform(0, TAU); d = .078 * math.sqrt(rng.random()); r = rng.uniform(.0095, .0125); p = Vector((d * math.cos(a), d * math.sin(a), .068 - 1.6 * d * d + rng.uniform(-.002, .003)))
        if all((p - q).length > (r + s) * .80 for q, s, _ in pts): pts.append((p, r, 0))
        if len(pts) >= 21: break
    for i, (p, r, _) in enumerate(pts): ball(mb, r, p, "PAL_SignalRed" if i % 9 == 4 else ("PAL_BerryBlue" if i % 3 else "PAL_BerryDark"), 6, 4, rot=_rot("X", rng.uniform(0, 90)), sharp=80)
    for x, y, yaw in ((.052, .040, 40), (-.060, -.030, 200), (-.020, .064, 110)): _leaf3d(mb, (x, y, .066), yaw, -20, .034, .020, "PAL_LeafBirch" if yaw > 100 else "PAL_Leaf")
    return done(mb, name)

def _mushroom(mb, x, y, z, h, tilt, yaw, cap="PAL_MushroomCap", R=.030, segs=12):
    """Pilz mit bauchigem Stiel, gewoelbtem Hut und heller Unterseite."""
    M = _mat4((x, y, z), _rot("Z", yaw) @ _rot("X", tilt))
    turn(mb, [(R * .34, 0), (R * .42, h * .12), (R * .28, h * .5), (R * .25, h)], "PAL_CrateStencil", 8, M, sharp=60)
    turn(mb, [(R * .26, h - .001), (R * .92, h - R * .20), (R, h - R * .06), (R * .93, h + R * .22), (R * .62, h + R * .52), (0, h + R * .66)], lambda j, k: "PAL_WoolCream" if j == 0 else cap, segs, M, sharp=70)

def item_mushrooms(name="SM_Item_Mushrooms"):
    """Weidenkorb mit fuenf Pilzen (Steinpilze, Pfifferlinge) auf Moos, die ueber den Rand schauen."""
    mb = MeshBuilder(); z0 = _basket(mb); rng = random.Random(2)
    turn(mb, [(.0690, z0), (.0800, .042), (.045, .050), (0, .052)], "PAL_Moss", 12, sharp=70, wob=.05, rng=rng)
    for a in ((-.032, .024, .030, .060, 10, 30, "PAL_MushroomCap", .037), (.036, .016, .030, .050, -14, 100, "PAL_Crust", .033), (-.002, -.040, .034, .036, 16, 200, "PAL_MushroomCap", .028),
              (.048, -.034, .034, .034, 26, 230, "PAL_FlowerYellow", .021), (-.052, -.026, .036, .030, -24, 60, "PAL_FlowerYellow", .020)): _mushroom(mb, *a)
    _leaf3d(mb, (.010, .058, .050), 70, -25, .040, .024, "PAL_Crust"); _leaf3d(mb, (-.070, .010, .056), 170, -10, .032, .020, "PAL_LeafBirch")
    return done(mb, name)

def _trout(mb, M, raw=True, tail=1.0):
    """Forelle auf der Seite, Kopf bei -X, Ruecken nach +Y: glatter Koerper, Kiemen, Auge, Maul, Flossen mit Strahlen, Tupfen."""
    n = 16; back, side_, pink, belly = ("PAL_PinNeedleDark", "PAL_FishSilver", "PAL_Cheek", "PAL_FlowerWhite") if raw else ("PAL_LeatherDark", "PAL_Crust", "PAL_Crust", "PAL_Batter")
    S = spline([(-.150, .0025, .0060, -.001), (-.140, .0110, .0105, 0), (-.112, .0235, .0165, .001), (-.080, .0320, .0200, .001), (-.030, .0370, .0220, .001), (.025, .0320, .0195, .001), (.070, .0205, .0135, .001), (.102, .0125, .0085, .001), (.112, .0130, .0060, .001)], 2)
    def ring(x, hy, hz, dy):
        q = oval((x, dy, hz * .80), (0, 1, 0), (0, 0, 1), hy, hz, n, 2.1); return [(p.x, p.y, max(p.z, .0004 * (1 + i % 2))) for i, p in enumerate(q)]
    fm = lambda j, k: back if k in (0, 1, 15, 14) else side_ if k in (2, 3, 12, 13) else pink if k in (4,) else belly if k in (6, 7, 8, 9) else side_
    skin(mb, [ring(*s) for s in S], fm, 60, M=M)
    fin = back if raw else "PAL_WoodCharred"
    def fan(p0, p1, tips, z, t, m):                                                                 # Flosse: Zacken aussen, duenn auslaufend
        base = [Vector(p0).lerp(Vector(p1), i / (len(tips) - 1)) for i in range(len(tips))]; lo = [(b.x, b.y, z - t) for b in base] + [(x, y, z - t * .2) for x, y in reversed(tips)]; hi = [(b.x, b.y, z + t) for b in base] + [(x, y, z + t * .2) for x, y in reversed(tips)]
        skin(mb, [lo, hi], m, 30, M=M)
    fan((.106, -.011), (.106, .012), [(.158 * tail, -.046), (.146, -.030), (.143, -.014), (.137, 0), (.143, .014), (.147, .031), (.160 * tail, .048)], .0050, .0030, fin)
    fan((-.040, .032), (.022, .030), [(-.022, .060), (-.008, .057), (.004, .056), (.018, .050), (.034, .042)], .0150, .0016, fin)
    fan((.030, -.024), (.056, -.018), [(.046, -.046), (.056, -.043), (.066, -.036)], .0120, .0014, fin); fan((-.030, -.030), (-.006, -.031), [(-.012, -.054), (-.002, -.052), (.010, -.045)], .0130, .0014, fin)
    fan((.068, .019), (.078, .016), [(.080, .028), (.086, .024), (.088, .020)], .0110, .0014, fin)
    tr = BVHTree.FromBMesh(mb.bm)
    top = lambda x, y: M @ at((x, y, .10))
    patch(mb, top(-.094, -.002), 1, 1, back, .0006, 1, 6, tree=tr, sink=.0006, shape=lambda a, b: (-.0 + .010 * math.sin(b * math.pi) + a * .0022, (b - .5) * .036))                                    # Kiemen
    patch(mb, top(-.070, -.012), 1, 1, belly if raw else fin, .0012, 3, 2, tree=tr, sink=.0006, shape=lambda a, b: (a * .034, (b - .5) * .017 * a + .001 * b - a * .006))                               # Brustflosse
    e = tr.ray_cast(M @ Vector((-.126, .006, .1)), (M.to_3x3() @ Vector((0, 0, -1))).normalized())[0] or M @ Vector((-.126, .006, .02)); s = M.to_scale().x
    rivet(mb, at(e), .0056 * s, "PAL_FlowerYellow" if raw else "PAL_FlowerWhite", 10); rivet(mb, at(e + Vector((0, 0, .0016 * s))), .0034 * s, "PAL_WoodCharred", 8)
    return tr, top

def item_fish_raw(name="SM_Item_FishRaw"):
    """Rohe Forelle, 0.30 m, liegt auf der Seite auf zwei Farnwedeln, dunkle Tupfen, rosa Seitenstreifen, Schnur durch die Kiemen."""
    mb = MeshBuilder(); rng = random.Random(31); M = at((-.005, 0, .0035)); tr, top = _trout(mb, M)
    for k in range(17):
        x = rng.uniform(-.075, .085); y = rng.uniform(.004, .024) * (1 - abs(x) * 5 * (x > .02) * .8); r = rng.uniform(.0014, .0026)
        patch(mb, top(x, y), 1, 1, "PAL_WoodCharred", .0004, 2, 2, tree=tr, sink=.0004, shape=lambda a, b, r=r: (r * (2 * a - 1) * (1 if .2 < b < .8 else .6), r * (2 * b - 1) * (1 if .2 < a < .8 else .6)))
    sweep(mb, [(-.100, -.022, .012), (-.112, -.040, .006), (-.140, -.052, .0025), (-.160, -.036, .0025), (-.150, -.014, .006), (-.140, -.004, .014)], .0014, "PAL_Rope", 5, 3)
    for x0, y0, yaw in ((-.120, .020, -14), (.100, -.030, 168)):                                     # Farnwedel als Unterlage
        F = at((x0, y0, .0008), _rot("Z", yaw)); plate(mb, [(0, -.0014), (.150, -.0006), (.150, .0006), (0, .0014)], .0016, "PAL_Fern", F)
        for k in range(8):
            L = .040 * (1 - k / 9.5) + .006; x = .012 + k * .0165
            for s in (-1, 1): plate(mb, [(x, 0), (x + .006, s * L * .45), (x + .016, s * L), (x + .012, s * L * .40), (x + .010, 0)][::s], .0011, "PAL_Fern", F)
    return done(mb, name)

def _plate(mb, sx=1.0, segs=24):
    """Emailteller mit Rand (echte Vertiefung), blauer Rand, ein Abplatzer. Rueckgabe: Hoehe des Tellerbodens."""
    turn(mb, [(.064, 0), (.070, .0015), (.092, .0110), (.108, .0145), (.1105, .0158), (.1085, .0170), (.092, .0135), (.070, .0055), (.066, .0050)], lambda j, k: "PAL_WoolBlue" if j in (3, 4, 5) else "PAL_FlowerWhite", segs, sx=sx, sharp=50)
    return .005

def _lemon(mb, M, r=.017, half=False):
    """Zitronenscheibe mit Schale und Fruchtsegmenten."""
    turn(mb, bead(r, 0, .0042, .0007), "PAL_FlowerYellow", 14, M); turn(mb, [(r * .90, .0040), (r * .90, .0045)], "PAL_FlowerWhite", 14, M)
    for k in range(6):
        a = 60 * k + 6; plate(mb, [(r * .10 * math.cos(math.radians(a + 24)), r * .10 * math.sin(math.radians(a + 24)))] + arc(0, 0, r * .80, a, a + 48, 2), .0008, "PAL_FlowerYellow", M, z0=.0044)

def item_fish_cooked(name="SM_Item_FishCooked"):
    """Gebratene Forelle auf ovalem Emailteller: goldbraune Haut mit Grillstreifen, zwei Zitronenscheiben, Kraeuter, Roestkartoffeln."""
    mb = MeshBuilder(); z0 = _plate(mb, 1.5); M = at((-.004, .012, z0 + .001), _rot("Z", 5)) @ Matrix.Scale(.80, 4); tr, top = _trout(mb, M, False, .92)
    for k in range(6): patch(mb, top(-.070 + k * .028, 0), 1, 1, "PAL_WoodCharred", .0005, 1, 5, tree=tr, sink=.0006, shape=lambda a, b: ((b - .5) * .022 + a * .0042 * math.sin(math.pi * min(max(b, .08), .92)) , (b - .5) * .048))
    _lemon(mb, at((-.052, -.050, z0 + .0030), _rot("X", 12))); _lemon(mb, at((-.026, -.056, z0 + .0052), _rot("Y", 14)), .015)
    rng = random.Random(8)
    for k in range(5): rbox(mb, (.017, .014, .011), (.030 + (k % 3) * .021, -.044 - (k // 3) * .014 + rng.uniform(-.003, .003), z0 + .0065 + (.004 if k > 2 else 0)), "PAL_Batter" if k % 2 else "PAL_Crust", .003, 1, _rot("Z", rng.uniform(0, 80)))
    for x, y, yaw in ((-.006, .010, 20), (.012, .004, 150), (-.030, .016, 260), (.100, .020, 30), (.108, .012, -40)): _leaf3d(mb, (x, y, z0 + (.030 if x < .05 else .004)), yaw, 4, .015, .008, "PAL_PinNeedleLite")
    return done(mb, name)

def item_mushroom_pan(name="SM_Item_MushroomPan"):
    """Gusseiserne Pfanne mit Ausguss, Griff mit Loch und gebratenen Pilzen: ganze Huete, Scheiben im Profil, Zwiebelringe, Kraeuter."""
    mb = MeshBuilder(); dk = "PAL_MetalDark"; rng = random.Random(19)
    lip = lambda i, r, z, n=26: 1 + (.055 * max(0, math.cos((TAU * i / n - math.pi / 2)) - .93) / .07 + .055 * max(0, math.cos((TAU * i / n + math.pi / 2)) - .93) / .07) * (1 if z > .03 else 0)
    skin(mb, [[(r * lip(i, r, z) * math.cos(TAU * i / 26), r * lip(i, r, z) * math.sin(TAU * i / 26), z) for i in range(26)] for r, z in ((.086, 0), (.091, .002), (.108, .036), (.1115, .0385), (.1110, .0415), (.1045, .0415), (.1010, .036), (.0885, .0085), (.085, .0075))], dk, 44)
    n = [(.100, .0125, .0055), (.120, .0100, .0050), (.160, .0105, .0052), (.205, .0135, .0055), (.232, .0160, .0052), (.246, .0120, .0045)]
    skin(mb, [oval((x, 0, .0335 + (x - .10) * .035), (0, 1, 0), (0, 0, 1), a, b, 12, 3) for x, a, b in spline(n, 2)], dk, 45)
    turn(mb, [(.0072, -.0062), (.0072, .0062)], "PAL_WoodCharred", 12, at((.2295, 0, .0381))); torus(mb, .0078, .0014, "PAL_MetalGrey", at((.2295, 0, .0438)), 12, 4)
    turn(mb, [(.0875, .0078), (.0875, .0098), (0, .0108)], "PAL_Crust", 18, sharp=60)               # Bratfett
    for x, y, yaw, cap, R in ((-.044, .024, 10, "PAL_MushroomCap", .024), (.034, .044, 80, "PAL_Crust", .021), (.046, -.022, 150, "PAL_MushroomCap", .022), (-.018, -.052, 220, "PAL_Crust", .023)):
        turn(mb, [(R * .85, .010), (R, .014), (R * .85, .014 + R * .34), (R * .45, .014 + R * .52), (0, .014 + R * .56)], cap, 12, _mat4((x, y, 0), _rot("Z", yaw) @ _rot("X", 6)), sharp=70)
    S = [(-.005, -.016), (.005, -.016), (.0055, -.002), (.017, -.003), (.0185, .005), (.012, .0145), (0, .018), (-.012, .0145), (-.0185, .005), (-.017, -.003), (-.0055, -.002)]
    for x, y, yaw, t in ((.004, .000, 30, 12), (-.052, -.022, 120, -14), (.010, .066, 200, 10), (.004, -.030, 280, 16), (.066, .012, 330, -10), (-.018, .052, 75, 14)):
        plate(mb, S, .0048, "PAL_Batter", at((x, y, .0135), _rot("Z", yaw) @ _rot("X", t)), ch=.0008)
    for x, y in ((.024, .020), (-.030, .000), (.030, -.050)): torus(mb, .0105, .0016, "PAL_WoolCream", at((x, y, .0185), _rot("X", rng.uniform(-20, 20))), 10, 4)
    for x, y, yaw in ((-.004, .030, 40), (.026, -.004, 170), (-.030, -.032, 300), (.050, .030, 90), (-.060, .004, 10)): _leaf3d(mb, (x, y, .0245), yaw, 6, .012, .007, "PAL_PinNeedleLite")
    return done(mb, name)

def item_ration(name="SM_Item_Ration"):
    """Rationspaket: olivgruener Karton mit Deckellaschen, Schnur und Aufdruck, daneben Konservendose mit Rillen, Etikett und
    Dosenoeffner, davor eine Rolle Kekse."""
    mb = MeshBuilder(); ol = "PAL_CrateOlive"
    mb.box((.158, .108, .066), loc=(-.035, .004, .033), mat=ol, bevel=.0015)
    for sy in (-1, 1): plate(mb, [(-.079, -.0265), (.079, -.0265), (.077, .0265), (-.077, .0265)], .0022, ol, at((-.035, .004 + sy * .0272, .0662), _rot("X", sy * 1.8) @ _rot("Z", 0 if sy < 0 else 180)), ch=.0005)
    plate(mb, [(-.014, -.030), (.014, -.030), (.014, .030), (-.014, .030)], .0004, "PAL_Batter", at((-.095, .004, .0690)))
    plate(mb, rrect(.096, .040, .002, 1), .0006, "PAL_CrateStencil", at((-.035, -.0500, .034), FACE_FRONT)); text(mb, "RATION", .0165, at((-.035, -.0506, .038), FACE_FRONT), ol, .16, .0004)
    for w, z in ((.060, .0245), (.040, .0200)): gbox(mb, (w, .0006, .0018), (-.035, -.0508, z), ol)
    text(mb, "24 H", .020, at((-.030, .004, .0692)), "PAL_CrateStencil", .15, .0006)
    for P in ([(.010, -.0525, -.001), (.010, .0605, -.001), (.010, .0605, .071), (.010, -.0525, .071)], ): tube(mb, [(x, y, z) for x, y, z in P], .0018, "PAL_Rope", segs=6, closed=True)
    # Dose
    M = at((.086, .010, 0)); R = .034; prof = [(R - .002, 0), (R + .0012, .0008), (R + .0012, .0030), (R, .0042)]
    for k in range(3): prof += [(R, .0068 + k * .0045), (R - .0011, .0090 + k * .0045)]
    prof += [(R, .0205), (R, .0465), (R + .0012, .0475), (R + .0012, .0500), (R - .0010, .0506), (R - .0022, .0506), (R - .0030, .0488)]
    turn(mb, prof, "PAL_Steel", 20, M, sharp=50); turn(mb, [(R + .0001, .0215), (R + .0007, .0217), (R + .0007, .0453), (R + .0001, .0455)], "PAL_WoolRed", 20, M)
    turn(mb, [(R * .62, .0486), (R * .60, .0494), (R * .56, .0494), (R * .54, .0486)], "PAL_Steel", 16, M)
    tr = tree_of(mb); patch(mb, at((.086, -.1, .0335), FACE_FRONT), .030, .016, "PAL_CrateStencil", .0004, 4, 1, tree=tr, sink=.0004); text(mb, "BOHNEN", .0062, at((.086, -.1, .0335), FACE_FRONT), "PAL_MetalDark", .16, .0008, tr)
    plate(mb, [(-.0040, 0), (.0040, 0), (.0040, .030), (.0075, .036), (.0040, .042), (-.0040, .042)], .0016, "PAL_MetalGrey", at((.082, .000, .0508), _rot("Z", 40)), holes=[circle(0, .036, .0016, 6)])
    # Kekse
    for k in range(5): turn(mb, [(.0175, 0), (.0188, .0014), (.0188, .0036), (.0175, .0050)], "PAL_Batter" if k % 2 else "PAL_Crust", 14, at((.028 + k * .0054, -.0745, .0190), _rot("Y", 6) @ ALONG_X))
    turn(mb, [(.0196, 0), (.0196, .020)], "PAL_Paper", 14, at((.0545, -.0745, .0196), ALONG_X)); turn(mb, [(.0196, 0), (.0100, .006), (.0060, .010), (.0110, .016)], "PAL_Paper", 14, at((.0740, -.0745, .0196), ALONG_X), wob=.06, rng=random.Random(1))
    return done(mb, name)

def item_pancakes(name="SM_Item_Pancakes"):
    """Vier Pfannkuchen auf dem Emailteller: unrunde Fladen mit goldbrauner Backseite und hellem Rand, zerlaufende Butter, Sirup, der in
    Nasen herabrinnt, Heidelbeeren und Gabel."""
    mb = MeshBuilder(); z = _plate(mb) + .001; rng = random.Random(23); n = 20
    for r, dx, dy in ((.066, .000, .002), (.063, .004, -.003), (.064, -.004, .001), (.060, .002, .003)):
        w = [1 + .030 * math.sin(2 * TAU * i / n + r * 900) + .020 * math.sin(3 * TAU * i / n + dx * 700) for i in range(n)]; s = [.0010 * math.sin(2 * TAU * i / n + r * 500) for i in range(n)]
        ring = lambda k, h: [(dx + r * k * w[i] * math.cos(TAU * i / n), dy + r * k * w[i] * math.sin(TAU * i / n), z + h + s[i] * (1 if k > .8 else 0)) for i in range(n)]
        skin(mb, [ring(.93, 0), ring(1.0, .0030), ring(1.0, .0070), ring(.94, .0098), ring(.86, .0104), [(dx, dy, z + .0108)]], lambda j, k: "PAL_Crust" if j in (3, 4) else "PAL_Batter", 62); z += .0104
    tr = tree_of(mb); syr = "PAL_Leather"
    a = [1, .82, 1.12, .78, 1.05, .70, 1.10, .86, 1.0, .75, 1.08, .8]; skin(mb, [[(.034 * q * math.cos(TAU * i / 12), .034 * q * math.sin(TAU * i / 12), z - .0006 + h) for i, q in enumerate(a)] for h in (0, .0012)] + [[(0, 0, z + .0020)]], syr, 60)
    for az, L in ((-75, .036), (-30, .026), (-128, .030), (50, .034), (165, .024)):
        d = Vector((math.cos(math.radians(az)), math.sin(math.radians(az)), 0)); w = .0085
        patch(mb, facing(d * .15 + Vector((0, 0, z - L / 2 + .0015)), d), w, L, syr, .0013, 3, 6, tree=tr, sink=.0008, puff=.0014, shape=lambda p, q, w=w, L=L: ((p - .5) * w * (1.15 if q < .22 else .72 + .28 * q), (q - .5) * L))
        patch(mb, at((d.x * .046, d.y * .046, z + .05), _rot("Z", az)), .034, w * 1.1, syr, .0013, 3, 2, tree=tr, sink=.0008, puff=.0010)
    rbox(mb, (.021, .019, .0075), (.002, -.002, z + .0048), "PAL_FlowerYellow", .0022, 2, _rot("Z", 20) @ _rot("X", 4))
    for x, y in ((.040, .026), (.030, .036), (-.036, .030), (.081, -.020), (.083, .004)): ball(mb, .0062, (x, y, (z + .005) if x < .07 else .0165), "PAL_BerryBlue", 8, 5, sharp=80)
    G = at((-.088, -.020, .0165), _rot("Z", 78) @ _rot("Y", 0)); st = "PAL_Steel"                    # Gabel auf dem Tellerrand
    plate(mb, [(-.070, -.0036), (-.020, -.0020), (.004, -.0024), (.014, -.0075), (.046, -.0075), (.046, -.0052), (.022, -.0050), (.022, -.0014), (.046, -.0014), (.046, .0014), (.022, .0014), (.022, .0050), (.046, .0052), (.046, .0075), (.014, .0075), (.004, .0024), (-.020, .0020), (-.070, .0036)], .0016, st, G)
    return done(mb, name)

# --- Rucksack und Werkzeugstaender ------------------------------------------------------------------------------------
def backpack(name="SM_Prop_Backpack"):
    """Segeltuch-Rucksack 0.36 x 0.25 x 0.46 m: nach oben schmaler Sack, Deckelklappe mit zwei Lederriemen und Schnallen,
    Vortasche, Tragriemen hinten, gerollte Decke unter Riemen obenauf. Front -Y."""
    mb = MeshBuilder(); yf = -0.070; yk = 0.070; zb = 0.34
    hull(mb, [(x, y, 0.0) for x in (-0.165, 0.165) for y in (yf, yk)] + [(x, y, 0.10) for x in (-0.170, 0.170) for y in (yf, yk)] +
             [(x, y, zb) for x in (-0.150, 0.150) for y in (yf, yk - 0.010)], "PAL_CrateOlive")
    # Deckel: Platte obenauf, vorn heruntergezogene Klappe
    gbox(mb, (0.32, yk - yf + 0.005, 0.022), (0, -0.0075, zb + 0.011), "PAL_Canvas")
    flap_y = yf - 0.015; zf = 0.215
    hull(mb, [(x, y, zb) for x in (-0.160, 0.160) for y in (flap_y, yf)] + [(x, y, zf + 0.03) for x in (-0.160, 0.160) for y in (flap_y, yf)] +
             [(x, y, zf) for x in (-0.115, 0.115) for y in (flap_y, yf)], "PAL_Canvas")
    # Vortasche unter der Klappe
    gbox(mb, (0.21, 0.036, 0.135), (0, yf - 0.018, 0.095), "PAL_CrateOlive")
    gbox(mb, (0.22, 0.042, 0.028), (0, yf - 0.021, 0.1625 + 0.014 - 0.004), "PAL_Canvas")     # Taschenklappe
    # Lederriemen: oben auf der Klappe, darunter auf dem Sack, Schnalle am Uebergang
    for sx in (-1, 1):
        x = sx * 0.125
        gbox(mb, (0.026, 0.004, zb - zf - 0.035), (x, flap_y - 0.002, (zb + zf + 0.035) / 2), "PAL_WoodDark")
        gbox(mb, (0.026, 0.004, 0.090), (x, yf - 0.002, zf + 0.035 - 0.045), "PAL_WoodDark")
        gbox(mb, (0.036, 0.021, 0.022), (x, yf - 0.0105, zf + 0.035 - 0.006), "PAL_Brass")
        # Tragriemen hinten: vom Deckelansatz im Bogen zur Unterkante
        tube(mb, [(sx * 0.080, yk - 0.018, zb - 0.01), (sx * 0.090, yk + 0.032, zb - 0.07), (sx * 0.110, yk + 0.040, 0.15), (sx * 0.130, yk - 0.008, 0.03)],
             0.020, "PAL_WoodDark", segs=4, ry=0.004)
    # Deckenrolle obenauf, zwei Riemen darum
    rr = 0.050; zr = zb + 0.022 + rr * math.cos(math.pi / 8)
    lathe(mb, [(rr, 0.0), (rr, 0.36)], 8, "PAL_SignalRed", _mat4((-0.18, -0.005, zr), ALONG_X), phase=math.pi / 8)
    for x in (-0.10, 0.10):
        lathe(mb, [(rr + 0.003, 0.0), (rr + 0.003, 0.024)], 8, "PAL_WoodDark", _mat4((x - 0.012, -0.005, zr), ALONG_X), phase=math.pi / 8)
    return mb.build_object(name)

def tool_rack(name="SM_Prop_ToolRack"):
    """Werkzeugstaender 1.2 m breit, 1.5 m hoch: zwei Pfosten auf Querfuessen mit Kopfbaendern, oben eine Leiste mit vier
    Zapfenpaaren (je ein Werkzeug haengt mit dem Kopf zwischen zwei Zapfen), unten eine Anschlagleiste fuer die Stiele. Front -Y."""
    mb = MeshBuilder(); px = 0.565; ph = 1.50; pw = 0.055
    for sx in (-1, 1):
        mb.box((0.07, 0.46, 0.05), loc=(sx * px, 0, 0.025), mat="PAL_WoodWeathered", bevel=0.006)             # Fuss
        mb.box((pw, pw, ph - 0.05), loc=(sx * px, 0, 0.05 + (ph - 0.05) / 2), mat="PAL_WoodWeathered", bevel=0.006)
        for sy in (-1, 1):                                                                                      # Streben, auf Gehrung
            sec = [(sy * 0.20, 0.05), (sy * 0.15, 0.05), (sy * pw / 2, 0.30), (sy * pw / 2, 0.40)]
            if sy < 0: sec = sec[::-1]
            prism(mb, sec, 0.04, "PAL_WoodDark", _mat4((sx * px, 0, 0), YZ_ALONG_X))
    yr = -pw / 2 - 0.011
    mb.box((1.20, 0.022, 0.12), loc=(0, yr, 1.36), mat="PAL_WoodFresh", bevel=0.006)                           # Zapfenleiste
    mb.box((1.20, 0.022, 0.09), loc=(0, yr, 0.42), mat="PAL_WoodFresh", bevel=0.006)                           # Anschlagleiste
    for i in range(4):
        xc = -0.39 + i * 0.26
        for dx in (-0.050, 0.050):
            mb.beam((xc + dx, yr + 0.004, 1.350), (xc + dx, yr - 0.011 - 0.125, 1.390), 0.030, 0.030, mat="PAL_WoodDark", bevel=0.0)
    return mb.build_object(name)

# --- Kochstelle am Lagerfeuer ------------------------------------------------------------------------------------------
def cook_tripod(name="SM_Prop_CookTripod"):
    """Dreibein ueber der Feuerstelle (SM_Prop_Campfire: Steinring bis ca. 0.58 m Radius): drei geschaelte Stangen, Fuesse auf
    0.68 m Radius (eine Stange hinten bei +Y, vorn offen), oben mit Seil gebunden, Kette, gusseiserner Topf mit Buegel und
    Eintopf. Hoehe 1.32 m, Topfboden 0.50 m ueber dem Boden (ueber Scheiten und Flammenfuss). Pivot Boden-Mitte = Feuermitte."""
    mb = MeshBuilder(); rf = 0.68; zc = 1.17; ph = math.pi / 8
    for k in range(3):
        a = math.radians(90 + 120 * k)
        foot = Vector((rf * math.cos(a), rf * math.sin(a), 0.0))
        cross = Vector((-math.sin(a) * 0.029, math.cos(a) * 0.029, zc))        # Stangen liegen oben nebeneinander, nicht ineinander
        rod(mb, foot, foot + (cross - foot) * 1.13, 0.029, 0.021, segs=6, mat="PAL_WoodWeathered", ground=0.0)
    lathe(mb, [(0.052, zc - 0.062), (0.067, zc - 0.045), (0.058, zc - 0.028), (0.067, zc - 0.010), (0.058, zc + 0.008), (0.067, zc + 0.026),
               (0.052, zc + 0.044)], 6, "PAL_Rope", phase=math.pi / 6)                                             # Bund: drei Seilwindungen
    zb = 0.50                                                                  # Topfboden
    z_bail = zb + 0.395                                                        # Scheitel des Buegels
    z = z_bail + 0.020; i = 0
    while z - 0.031 < zc - 0.050:                                              # Kette: Glieder abwechselnd um 90 Grad gedreht
        gbox(mb, (0.028, 0.008, 0.062), (0, 0, z), "PAL_MetalDark", rot=_rot("Z", 90 * (i % 2))); z += 0.050; i += 1
    # Topf: bauchig, Wulstrand, echte Vertiefung
    lathe(mb, [(0.085, 0.0), (0.135, 0.045), (0.150, 0.110), (0.135, 0.175), (0.148, 0.185), (0.148, 0.200), (0.128, 0.200), (0.120, 0.110)],
          8, "PAL_MetalDark", _mat4((0, 0, zb)), phase=ph)
    lathe(mb, [(0.1195, zb + 0.109), (0.1225, zb + 0.150)], 8, "PAL_MetalRust", phase=ph)                           # Eintopf
    for x, y, m in ((0.045, 0.030, "PAL_FlowerYellow"), (-0.050, 0.010, "PAL_MushroomCap"), (0.000, -0.055, "PAL_FlowerYellow")):
        gbox(mb, (0.034, 0.030, 0.020), (x, y, zb + 0.152), m, rot=_rot("Z", 40 * x * 100))
    xl = 0.146
    for sx in (-1, 1):
        gbox(mb, (0.022, 0.034, 0.030), (sx * xl, 0, zb + 0.180), "PAL_MetalDark")                                  # Oese am Rand
    tube(mb, [(xl, 0, zb + 0.190), (xl, 0, zb + 0.270), (0.085, 0, z_bail), (-0.085, 0, z_bail), (-xl, 0, zb + 0.270), (-xl, 0, zb + 0.190)],
         0.006, "PAL_MetalGrey", segs=4, side=(0, 1, 0))
    return mb.build_object(name)

def _field_stone(mb, x, y, r, h, rng, mat):
    """Kantiger Feldstein (Bruchstein) mit ebener Oberseite auf Hoehe h (traegt den Rost)."""
    chip_stone(mb, rng, (x, y), (r * 2.2, r * 1.75, h), cuts=8, mats=("PAL_RockDark", mat, "PAL_Rock"), el=(0.0, 0.85), keep=(0.72, 0.92),
               taper=(0.72, 0.95), flat_top=True, dark=0.2)

def grill_grate(name="SM_Prop_GrillGrate", seed=17):
    """Niedriger Grillrost (0.54 x 0.34 m, Oberkante 0.144 m) auf vier Feldsteinen, darunter Glut im Aschebett, darauf eine kleine
    gusseiserne Pfanne mit Pilzen (Stiel nach vorn links). Steht neben dem Feuer, Front -Y zeigt vom Feuer weg."""
    rng = random.Random(seed); mb = MeshBuilder(); h = 0.130; t = 0.014; zr = h + t / 2
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        _field_stone(mb, sx * 0.225, sy * 0.150, rng.uniform(0.072, 0.082), h, rng, "PAL_Rock" if i % 2 == 0 else "PAL_RockDark")
    lathe(mb, [(0.130, 0.0), (0.095, 0.022)], 7, "PAL_Ash", Matrix.Diagonal((1.35, 1.0, 1.0, 1.0)), jitter=0.06, rng=rng)
    for x, y, r in ((-0.05, 0.02, 0.026), (0.045, -0.025, 0.022), (0.065, 0.040, 0.019)):
        octa(mb, r, (x, y, 0.028), "PAL_Ember")
    yl = 0.163; xl = 0.270
    for sy in (-1, 1): gbox(mb, (2 * xl, t, t), (0, sy * yl, zr), "PAL_MetalDark")                    # Rahmen laengs
    for sx in (-1, 1): gbox(mb, (t, 2 * yl - t, t), (sx * (xl - t / 2), 0, zr), "PAL_MetalDark")     # Rahmen quer
    for i in range(7):                                                                                # Staebe
        gbox(mb, (0.009, 2 * yl - t, 0.009), (-0.195 + i * 0.065, 0, zr + 0.001), "PAL_MetalGrey")
    # Pfanne
    zp = h + t; R = _rot("Z", -125); P = Vector((-0.085, 0.010, zp)); pph = math.pi / 8
    lathe(mb, [(0.078, 0.0), (0.098, 0.034), (0.090, 0.034), (0.076, 0.008)], 8, "PAL_MetalDark", _mat4(P, R), phase=pph)
    ap = 0.098 * math.cos(pph)
    gbox(mb, (0.150, 0.026, 0.011), P + R @ Vector((ap - 0.004 + 0.075, 0, 0.0285)), "PAL_MetalDark", rot=R)
    for x, y, yaw, cap in ((-0.030, 0.022, 10, "PAL_MushroomCap"), (0.032, 0.020, 80, "PAL_CrateStencil"), (0.004, -0.034, 150, "PAL_MushroomCap")):
        lathe(mb, [(0.023, 0.008), (0.009, 0.021)], 5, cap, _mat4(P + Vector((x, y, 0)), _rot("Z", yaw)))
    return mb.build_object(name)

# (Funktion, Herkunft in den Daten)
MODELS = [
    (axe, "equipment.tools: axe"), (pickaxe, "equipment.tools: pickaxe"), (saw_bow, "equipment.tools: saw_bow"),
    (hammer, "equipment.tools: hammer"), (paint_brush, "equipment.tools: paint_brush"), (paint_roller, "equipment.tools: paint_roller"),
    (stencil_set, "equipment.tools: stencil_set"), (fishing_rod, "equipment.tools: rod"), (flashlight, "equipment.tools: flashlight"),
    (handheld_radio, "equipment.tools: handheld_radio"), (camera_photo, "equipment.tools: camera_photo"),
    (binoculars_old, "equipment.tools: binoculars_old"), (binoculars_8x, "equipment.tools: binoculars_8x"),
    (spotting_scope, "equipment.tools: spotting_scope"),
    (item_wood, "materials: wood"), (item_plank, "materials: plank"), (item_stone, "materials: stone"), (item_scrap, "materials: scrap"),
    (item_metal_sheet, "materials: metal_sheet"), (item_small_parts, "materials: small_parts"), (item_glass, "materials: glass"),
    (item_paint, "materials: paint"), (item_cloth, "materials: cloth"), (item_electronics, "materials: electronics"), (item_fuel, "materials: fuel"),
    (item_berries, "food: berries"), (item_mushrooms, "food: mushrooms"), (item_fish_raw, "food: fish_raw"), (item_fish_cooked, "food: fish_cooked"),
    (item_mushroom_pan, "food: mushroom_pan"), (item_ration, "food: ration"), (item_pancakes, "food: pancakes"),
    (backpack, "Requisit (upgrades: backpack_large)"), (tool_rack, "Requisit"),
    (cook_tripod, "Requisit (tuning: cook, Kochstelle am Lagerfeuer)"), (grill_grate, "Requisit (Kochstelle am Lagerfeuer)"),
]
ALL = [fn for fn, _ in MODELS]
# Werkzeuge mit Pivot Boden-Mitte statt Griffpunkt (stehen, werden nicht gehalten)
GROUND_PIVOT_TOOLS = ("SM_Tool_SpottingScope",)
# Pivot bewusst nicht in der Mitte der Bounding-Box: Dreibein steht mit dem Pivot auf der Feuermitte (Schwerpunkt der drei
# Fuesse); die Box eines Dreiecks liegt um ein Viertel des Fussradius daneben.
OFF_CENTRE_PIVOT = ("SM_Prop_CookTripod",)
