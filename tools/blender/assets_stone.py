"""Kantige Bruchsteine fuer Felsen, Lesesteine, Feuerring und Kochstelle (Review 21.12.2026, Durchgang 2).
Ein Stein entsteht aus einem Quader, von dem ebene Stuecke abgeschlagen werden (chip_stone): grosse, verschieden geneigte
Bruchflaechen statt Kugel-Facetten (Ikosaeder) oder gestapelter Platten. Mehrere Bloecke eines Felsens teilen sich eine
Kluft (world_cuts): beide Seiten werden an derselben Ebene geschnitten und liegen mit schmaler Fuge buendig aneinander,
nichts durchdringt sich (D1). Nur stylekit als Abhaengigkeit, damit assets_style, assets_camp, assets_tools und
assets_forest den Baustein teilen koennen."""
import math
import bmesh
from mathutils import Matrix, Vector

ROCK_MATS = ("PAL_RockDark", "PAL_Rock", "PAL_Ash")   # (frischer Bruch und Unterseite, Flanke, Oberseite)

def island(mb, verts, faces):
    """Eigene geschlossene Insel; faces = [(Indizes, Material)], flach schattiert."""
    tb = bmesh.new(); vs = [tb.verts.new(Vector(v)) for v in verts]
    for idx, mat in faces:
        f = tb.faces.new([vs[i] for i in idx]); f.material_index = mb._mat_index(mat); f.smooth = False
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces)
    tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)

def _cut(tb, co, no):
    """Schlaegt alles ab, was auf der Seite der Normalen liegt, und schliesst die Bruchflaeche."""
    bmesh.ops.bisect_plane(tb, geom=list(tb.verts) + list(tb.edges) + list(tb.faces), dist=1e-6, plane_co=co, plane_no=no, clear_outer=True)
    bmesh.ops.holes_fill(tb, edges=[e for e in tb.edges if len(e.link_faces) < 2], sides=0)

def chip_stone(mb, rng, c, size, cuts=7, mats=ROCK_MATS, yaw=None, lean=(0.0, 0.0), taper=(0.6, 0.92), dark=0.28, el=(0.05, 1.2),
               keep=(0.62, 0.9), sink=0.0, ground=0.0, top_lim=0.6, flat_top=False, world_cuts=(), slip=None):
    """Kantiger Bruchstein als eine geschlossene, konvexe Insel. c = (x, y) der Standflaeche, size = (Laenge, Breite, Hoehe)
    des Rohblocks. Der Block verjuengt sich nach oben (taper), dann werden `cuts` ebene Stuecke abgeschlagen: Normale mit
    Hoehenwinkel aus el (rad; flach = Flanke, steil = Kopf), Ebene bei keep * Ausdehnung in dieser Richtung. Danach Drehung
    (yaw, Vorgabe zufaellig) und Neigung lean = (rad um X, rad um Y); world_cuts = [(Punkt, Normale)] in Weltkoordinaten
    (Kluft zum Nachbarblock, abgeschlagen wird die Seite der Normalen). Zum Schluss wird der Stein um die Schieflage + sink
    in den Boden gesetzt und bei z = ground eben gekappt (ground=None: nicht kappen). flat_top: Oberseite bleibt eben und
    waagrecht auf Hoehe size[2] (traegt etwas). slip = Verschiebung nach den Kluft-Schnitten (ein Block ist an der Kluft
    verrutscht; die Richtung muss in der Kluft-Ebene liegen und waagrecht sein, sonst klafft die Fuge oder der Fuss schwebt).
    Material je Flaeche: mats = (Bruch/Unterseite, Flanke, Oberseite); der
    Anteil `dark` der Flanken ist frischer, dunkler Bruch.
    Rueckgabe: Oberflaechen [[Ecken], ...] mit Normalen-Z > 0.75, groesste zuerst (fuer Moospolster, Auflagen)."""
    sx, sy, sz = size; tb = bmesh.new(); bmesh.ops.create_cube(tb, size=1.0)
    ox, oy = rng.uniform(-0.1, 0.1) * sx, rng.uniform(-0.1, 0.1) * sy
    for v in tb.verts:
        top = v.co.z > 0; f = rng.uniform(*taper) if top else rng.uniform(0.92, 1.0)
        hz = 1.0 if (flat_top or not top) else rng.uniform(0.8, 1.0)
        v.co = Vector((v.co.x * sx * f + (ox if top else 0.0), v.co.y * sy * f + (oy if top else 0.0), (v.co.z + 0.5) * sz * hz))
    bmesh.ops.triangulate(tb, faces=tb.faces)
    ctr = Vector((0, 0, sz * 0.42))
    for _ in range(cuts):
        az = rng.uniform(0, math.tau); a = rng.uniform(*el)
        n = Vector((math.cos(az) * math.cos(a), math.sin(az) * math.cos(a), math.sin(a)))
        d = max((v.co - ctr).dot(n) for v in tb.verts)
        _cut(tb, ctr + n * (d * rng.uniform(*keep)), n)
    R = Matrix.Rotation(rng.uniform(0, math.tau) if yaw is None else yaw, 4, "Z") @ Matrix.Rotation(lean[0], 4, "X") @ Matrix.Rotation(lean[1], 4, "Y")
    base = [v for v in tb.verts if v.co.z < 1e-6]
    bmesh.ops.transform(tb, matrix=R, verts=tb.verts)
    g = 0.0 if ground is None else ground
    dz = g - (max(v.co.z for v in base) if (ground is not None and base) else min(v.co.z for v in tb.verts)) - sink
    bmesh.ops.translate(tb, vec=Vector((c[0], c[1], dz)), verts=tb.verts)
    for co, no in world_cuts: _cut(tb, Vector(co), Vector(no).normalized())
    if slip is not None: bmesh.ops.translate(tb, vec=Vector(slip), verts=tb.verts)
    if ground is not None and (sink > 0 or tuple(lean) != (0.0, 0.0)): _cut(tb, Vector((0, 0, ground)), Vector((0, 0, -1)))
    bmesh.ops.remove_doubles(tb, verts=tb.verts, dist=min(size) * 0.03)
    bmesh.ops.dissolve_degenerate(tb, dist=1e-5, edges=tb.edges)
    bmesh.ops.holes_fill(tb, edges=[e for e in tb.edges if len(e.link_faces) < 2], sides=0)
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces); tb.normal_update()
    if any(len(e.link_faces) != 2 for e in tb.edges): raise RuntimeError("chip_stone: Insel nicht geschlossen")
    tops = []
    for f in tb.faces:
        f.smooth = False; nz = f.normal.z
        f.material_index = mb._mat_index(mats[0] if nz < -0.3 else mats[2] if nz > top_lim else mats[0] if rng.random() < dark else mats[1])
        if nz > 0.75: tops.append((f.calc_area(), [v.co.copy() for v in f.verts]))
    tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)
    return [p for _, p in sorted(tops, key=lambda t: -t[0])]

def moss_pad(mb, pts, mat="PAL_Moss", lift=0.04, sink=0.02, shrink=0.8, rng=None):
    """Flaches, kantiges Moospolster auf einer ebenen Flaeche (Ecken pts): Oberseite eingezogen und um lift angehoben, Rand
    faellt schraeg ab, Unterseite steckt um sink im Stein. Eine geschlossene Insel."""
    pts = [Vector(p) for p in pts]; n = len(pts); C = sum(pts, Vector()) / n; N = Vector()
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        N += Vector(((p.y - q.y) * (p.z + q.z), (p.z - q.z) * (p.x + q.x), (p.x - q.x) * (p.y + q.y)))
    N.normalize()
    if N.z < 0: N = -N
    j = (lambda: rng.uniform(0.86, 1.06)) if rng else (lambda: 1.0)
    wide = min(shrink + 0.14, 0.95)
    top = [C + (p - C) * shrink * j() + N * lift for p in pts]
    mid = [C + (p - C) * wide + N * (lift * 0.3) for p in pts]
    bot = [C + (p - C) * wide - N * sink for p in pts]
    faces = [(list(range(n)), mat), (list(range(2 * n, 3 * n))[::-1], mat)]
    for r in (0, 1):
        for k in range(n):
            a, b = r * n + k, r * n + (k + 1) % n
            faces.append(((a, b, b + n, a + n), mat))
    island(mb, top + mid + bot, faces)

def fit_box(ob, x0, x1, y0, y1, z0, z1):
    """Bringt das Objekt auf feste Aussenmasse (Kollision, Streuung und Interaktions-Quader rechnen damit)."""
    vs = ob.data.vertices
    mn = [min(v.co[k] for v in vs) for k in range(3)]; mx = [max(v.co[k] for v in vs) for k in range(3)]
    lo, hi = (x0, y0, z0), (x1, y1, z1)
    for v in vs:
        for k in range(3): v.co[k] = lo[k] + (v.co[k] - mn[k]) / (mx[k] - mn[k]) * (hi[k] - lo[k])
    return ob

def fit_size(ob, sx, sy, sz):
    """Skaliert das Objekt um den Pivot auf feste Aussenmasse: groesste Ausladung in X und Y = sx / 2 bzw. sy / 2, Hoehe sz
    (nur was ueber dem Boden liegt, die Unterkante bleibt)."""
    vs = ob.data.vertices
    ex = max(abs(v.co.x) for v in vs); ey = max(abs(v.co.y) for v in vs); top = max(v.co.z for v in vs)
    for v in vs:
        v.co.x *= sx / 2 / ex; v.co.y *= sy / 2 / ey
        if v.co.z > 0: v.co.z *= sz / top
    return ob
