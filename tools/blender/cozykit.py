"""Baukasten fuer gemuetliche Einrichtung (Moebel, Lager, Werkplatz): runde Drehteile, Rohre, Stoff mit Falten, Kissen, Buecher, Geschirr,
Lampen und Kleinkram. Baut auf stylekit.MeshBuilder auf (UV, Textur und Verschattung kommen dort von selbst), jede Insel ist geschlossen.
Rundes ist glatt schattiert mit scharfen Kanten, wo das Profil knickt; Gebautes kommt weiter aus MeshBuilder.box (kantig, schmale Fase).
Masse in Metern, Z oben, Front -Y. Aufruf nur aus assets_furn.py, assets_camp.py, assets_work.py, assets_cozy.py."""
import math, random
import bmesh
from mathutils import Matrix, Vector, noise
import stylekit as sk
from stylekit import MeshBuilder

TAU = math.tau; V = Vector; UP = V((0, 0, 1))
polar = lambda a, r=1.0, z=0.0: V((math.cos(a) * r, math.sin(a) * r, z))
rz = lambda deg: Matrix.Rotation(math.radians(deg), 3, "Z")
rx = lambda deg: Matrix.Rotation(math.radians(deg), 3, "X")
ry = lambda deg: Matrix.Rotation(math.radians(deg), 3, "Y")

def at(loc=(0, 0, 0), rot=None):
    return Matrix.Translation(V(loc)) @ (rot.to_4x4() if rot is not None else Matrix())

def paint(a="#7C8F6A", b="#EFE6CF"):
    """Vorgabefarbe der Anmal-Slots fuer das naechste Modell (gehen als Grundfarbe ins .glb, bis der Spieler anmalt)."""
    sk.material("PAINT_A", a); sk.material("PAINT_B", b)

# --- Grundkoerper -------------------------------------------------------------------------------------------------------
def emit(mb, tb, M=None, sharp=None):
    """Haengt ein bmesh mit fertigen Materialnummern an. sharp = Winkel in Grad, ab dem Kanten zwischen glatten Flaechen hart bleiben."""
    if M is not None: bmesh.ops.transform(tb, matrix=M, verts=tb.verts)
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces)
    if sharp:
        lim = math.radians(sharp)
        for e in tb.edges:
            if len(e.link_faces) == 2 and e.calc_face_angle(0) > lim: e.smooth = False
    tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)

def turn(mb, profile, mat, M=None, segs=16, sharp=38, phase=0.0, wob=0.0, rng=None, squash=(1, 1)):
    """Glatter Drehkoerper um Z. profile = [(r, z), ...] oder [(r, z, Material ab hier), ...] von unten nach oben; r = 0 = Pol, sonst Deckel.
    Fuer Gefaesse das Profil aussen hoch und innen wieder hinunter fuehren."""
    tb = bmesh.new(); rings = []; mi = mb._mat_index(mat); seg_m = []
    w = [1 + (rng.uniform(-wob, wob) if rng else 0) for _ in range(segs)]
    for p in profile:
        r, z = p[0], p[1]
        if len(p) > 2: mi = mb._mat_index(p[2])
        seg_m.append(mi)
        rings.append([tb.verts.new((0, 0, z))] if r < 1e-5 else
                     [tb.verts.new((r * w[k] * math.cos(phase + TAU * k / segs) * squash[0], r * w[k] * math.sin(phase + TAU * k / segs) * squash[1], z)) for k in range(segs)])
    for i, (a, b) in enumerate(zip(rings, rings[1:])):
        for k in range(segs):
            j = (k + 1) % segs
            f = tb.faces.new((a[k], a[j], b[0]) if len(b) == 1 else (a[0], b[j], b[k]) if len(a) == 1 else (a[k], a[j], b[j], b[k]))
            f.smooth = True; f.material_index = seg_m[i]
    for ring, m, rev in ((rings[0], seg_m[0], True), (rings[-1], seg_m[-1], False)):
        if len(ring) > 1: f = tb.faces.new(ring[::-1] if rev else ring); f.material_index = m; f.smooth = False
    emit(mb, tb, M, sharp)

def ring(mb, profile, mat, M=None, segs=20, sharp=38):
    """Ring mit offener Mitte: geschlossenes Profil [(r, z), ...] um Z gedreht (Reif, Fassung, Gradring)."""
    tb = bmesh.new(); mi = mb._mat_index(mat); n = len(profile); R = [[tb.verts.new((r * math.cos(TAU * k / segs), r * math.sin(TAU * k / segs), z)) for k in range(segs)] for r, z in profile]
    for i in range(n):
        for k in range(segs): f = tb.faces.new((R[i][k], R[i][(k + 1) % segs], R[(i + 1) % n][(k + 1) % segs], R[(i + 1) % n][k])); f.smooth = True; f.material_index = mi
    emit(mb, tb, M, sharp)

def cyl(mb, p0, p1, r0, r1=None, mat="PAL_MetalDark", segs=12, cap=None, smooth=True, phase=0.0, wob=0.0, rng=None):
    """Zylinder oder Kegelstumpf von p0 nach p1; cap = Material der Stirnflaechen (z. B. PAL_WoodEnd bei Rundholz)."""
    p0, p1 = V(p0), V(p1); d = p1 - p0; tb = bmesh.new(); r1 = r0 if r1 is None else r1; mi = mb._mat_index(mat); ci = mb._mat_index(cap or mat)
    q = d.to_track_quat("Z", "Y").to_matrix(); w = [1 + (rng.uniform(-wob, wob) if rng else 0) for _ in range(segs)]
    A, B = ([tb.verts.new(p + q @ polar(phase + TAU * k / segs, r * w[k])) for k in range(segs)] for p, r in ((p0, r0), (p1, r1)))
    for k in range(segs):
        j = (k + 1) % segs; f = tb.faces.new((A[k], A[j], B[j], B[k])); f.smooth = smooth; f.material_index = mi
    for ring in (A[::-1], B): f = tb.faces.new(ring); f.material_index = ci
    emit(mb, tb)

def spline(pts, n=6, closed=False):
    """Glatte Kurve durch die Punkte (Catmull-Rom), n Abschnitte je Strecke."""
    P = [V(p) for p in pts]; m = len(P); out = []
    for i in range(m if closed else m - 1):
        a, b, c, d = ((P[(i + k) % m] for k in (-1, 0, 1, 2)) if closed else (P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, m - 1)]))
        for k in range(n):
            t = k / n; out.append(.5 * ((2 * b) + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return out if closed else out + [P[-1]]

def tube(mb, pts, r, mat, segs=6, closed=False, cap=None, smooth=True, flat=1.0, side=None):
    """Rohr, Draht, Seil oder Riemen entlang der Punkte. r = Radius oder Liste je Punkt (0 an den Enden = Spitze); flat < 1 = Querschnitt
    quer zu `side` flachgedrueckt (Riemen, Band)."""
    P = [V(p) for p in pts]; n = len(P); R = r if isinstance(r, (list, tuple)) else [r] * n; tb = bmesh.new(); mi = mb._mat_index(mat); ci = mb._mat_index(cap or mat); rings = []; s = V(side) if side else None
    for i in range(n):
        d = (P[(i + 1) % n] - P[i - 1]) if closed else (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]); d.normalize()
        s = (s - d * s.dot(d)) if s is not None else (d.cross(UP) if abs(d.z) < .95 else d.cross(V((0, 1, 0))))
        if s.length < 1e-5: s = d.orthogonal()
        s.normalize(); q = d.cross(s)
        rings.append([tb.verts.new(P[i])] if R[i] <= 1e-6 else [tb.verts.new(P[i] + (s * math.cos(TAU * k / segs) + q * math.sin(TAU * k / segs) * flat) * R[i]) for k in range(segs)])
    if closed:                                                                # Verdrehung am Schluss: Ring mit dem naechsten Eckpunkt verbinden
        sh = min(range(segs), key=lambda k: (rings[0][k].co - rings[-1][0].co).length)
    for i in range(n if closed else n - 1):
        a, b = rings[i], rings[(i + 1) % n]; o = sh if closed and i == n - 1 else 0
        for k in range(segs):
            j = (k + 1) % segs
            f = tb.faces.new((a[k], a[j], b[0]) if len(b) == 1 else (a[0], b[j], b[k]) if len(a) == 1 else (a[k], a[j], b[(j + o) % segs], b[(k + o) % segs])); f.smooth = smooth; f.material_index = mi
    if not closed:
        for ring in (rings[0][::-1], rings[-1]):
            if len(ring) > 1: f = tb.faces.new(ring); f.material_index = ci
    emit(mb, tb)

def ball(mb, c, r, mat, segs=8, rings=5, squash=1.0):
    turn(mb, [(r * math.sin(math.pi * i / rings), -r * squash * math.cos(math.pi * i / rings)) for i in range(rings + 1)], mat, at(c), segs, sharp=None)

def slab(mb, pts, t, mat, M=None, bevel=0.0):
    """Vieleck (lokal XY, auch konkav) als Platte der Dicke t (z 0..t), kantig."""
    tb = bmesh.new(); mi = mb._mat_index(mat); lo = [tb.verts.new((x, y, 0)) for x, y in pts]; hi = [tb.verts.new((x, y, t)) for x, y in pts]; n = len(pts)
    for i in range(n): tb.faces.new((lo[i], lo[(i + 1) % n], hi[(i + 1) % n], hi[i]))
    tb.faces.new(lo[::-1]); top = tb.faces.new(hi)
    if bevel: bmesh.ops.bevel(tb, geom=list(top.edges), offset=bevel, segments=1, profile=.5, affect="EDGES", clamp_overlap=True)
    for f in tb.faces: f.material_index = mi; f.smooth = False
    emit(mb, tb, M)

# --- Holz ---------------------------------------------------------------------------------------------------------------
def plank(mb, size, loc, mat, rng=None, rot=None, bevel=0.005, wild=1.0):
    """Ein Brett mit eigener kleiner Abweichung (Laenge bis 8 mm kuerzer, Winkel bis 0.5 Grad, Hoehe bis 1 mm)."""
    size = list(size); loc = V(loc); R = rot or Matrix.Identity(3)
    if rng:
        k = max(range(3), key=lambda i: size[i]); size[k] -= rng.uniform(0, .008) * wild
        R = R @ Matrix.Rotation(math.radians(rng.uniform(-.45, .45) * wild), 3, "XYZ"[min(range(3), key=lambda i: size[i])])
    mb.box(size, loc=loc, mat=mat, bevel=bevel, rot=R)

def bit(mb, size, loc, mat, rot=None):
    """Kleinteil ohne Fase (12 Dreiecke)."""
    mb.box(size, loc=loc, mat=mat, bevel=0.0, rot=rot)

def stud(mb, p, n=(0, -1, 0), r=0.006, h=0.003, mat="PAL_MetalDark", segs=6):
    """Nagel- oder Schraubenkopf auf einer Flaeche (Normale n)."""
    p, n = V(p), V(n).normalized(); cyl(mb, p - n * .002, p + n * h, r, r * .72, mat, segs, smooth=False)

def log(mb, p0, p1, r0, r1=None, rng=None, mat="PAL_Bark", cap="PAL_WoodEnd", segs=11, wob=0.06, bend=0.0):
    """Rundholz mit Rinde und Jahrringen an den Schnittflaechen."""
    p0, p1 = V(p0), V(p1); r1 = r0 if r1 is None else r1
    if not bend: cyl(mb, p0, p1, r0, r1, mat, segs, cap, True, 0.0, wob, rng); return
    d = p1 - p0; s = d.cross(UP); s = s.normalized() if s.length > 1e-4 else V((1, 0, 0)); u = s.cross(d).normalized(); a = rng.uniform(0, TAU) if rng else 0
    tube(mb, [p0 + d * t + (s * math.cos(a) + u * math.sin(a)) * bend * math.sin(math.pi * t) for t in (0, .3, .65, 1)], [r0 + (r1 - r0) * t for t in (0, .3, .65, 1)], mat, segs, cap=cap)

def split(mb, c, L, r, rot, rng=None, ang=70):
    """Gespaltenes Scheit entlang lokal X: zwei helle Spaltflaechen, runde Rindenseite, Jahrringe an den Enden."""
    tb = bmesh.new(); n = 5; a0 = math.radians(-ang / 2 - 90); poly = [(0.0, r * .5)] + [(math.cos(a0 + math.radians(ang) * i / (n - 1)) * r, math.sin(a0 + math.radians(ang) * i / (n - 1)) * r + r * .5) for i in range(n)]
    A, B = ([tb.verts.new((x, y, z)) for y, z in poly] for x in (-L / 2, L / 2)); m = len(poly)
    for i in range(m):
        j = (i + 1) % m; f = tb.faces.new((A[i], A[j], B[j], B[i])); bark = i not in (0, m - 1); f.smooth = bark; f.material_index = mb._mat_index("PAL_Bark" if bark else "PAL_WoodFresh")
    for ring in (A[::-1], B): tb.faces.new(ring).material_index = mb._mat_index("PAL_WoodEnd")
    emit(mb, tb, at(c, rot))

# --- Stoff --------------------------------------------------------------------------------------------------------------
def sheet(mb, fn, nu, nv, t, mat, stripe=None, sharp=50):
    """Stoffbahn der Dicke t: fn(u, v) -> Punkt (u, v 0..1). stripe(i, j) -> Material je Feld (Streifen, Karo) oder None."""
    tb = bmesh.new(); P = [[V(fn(i / nu, j / nv)) for j in range(nv + 1)] for i in range(nu + 1)]; T, B = [], []
    for i in range(nu + 1):
        T.append([]); B.append([])
        for j in range(nv + 1):
            n = (P[min(i + 1, nu)][j] - P[max(i - 1, 0)][j]).cross(P[i][min(j + 1, nv)] - P[i][max(j - 1, 0)]); n = n.normalized() if n.length > 1e-9 else UP
            T[-1].append(tb.verts.new(P[i][j] + n * t / 2)); B[-1].append(tb.verts.new(P[i][j] - n * t / 2))
    base = mb._mat_index(mat)
    def face(vs, m): f = tb.faces.new(vs); f.smooth = True; f.material_index = m
    for i in range(nu):
        for j in range(nv):
            s = stripe(i, j) if stripe else None; m = mb._mat_index(s) if s else base
            face((T[i][j], T[i + 1][j], T[i + 1][j + 1], T[i][j + 1]), m); face((B[i][j], B[i][j + 1], B[i + 1][j + 1], B[i + 1][j]), m)
            if i == 0: face((T[0][j], T[0][j + 1], B[0][j + 1], B[0][j]), m)
            if i == nu - 1: face((T[nu][j], B[nu][j], B[nu][j + 1], T[nu][j + 1]), m)
            if j == 0: face((T[i][0], B[i][0], B[i + 1][0], T[i + 1][0]), m)
            if j == nv - 1: face((T[i][nv], T[i + 1][nv], B[i + 1][nv], B[i][nv]), m)
    emit(mb, tb, None, sharp)

def path_at(P, s):
    """Punkt auf einem Linienzug [(a, b), ...] bei Anteil s der Laenge."""
    L = [0.0]
    for p, q in zip(P, P[1:]): L.append(L[-1] + math.dist(p, q))
    x = min(max(s, 0), 1) * L[-1]
    for i, (p, q) in enumerate(zip(P, P[1:])):
        if x <= L[i + 1] or i == len(P) - 2: k = (x - L[i]) / max(L[i + 1] - L[i], 1e-9); return p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k

def wrinkle(x, y, z=0.0, f=6.0): return noise.noise(V((x * f, y * f, z)))

def cushion(mb, w, d, h, mat, M=None, nu=8, nv=6, dent=0.0, stripe=None, pinch=0.06, seed=0.0, piping=None):
    """Kissen: Naht rundum in halber Hoehe, prall in der Mitte, Ecken spitz ausgezogen, leichte Knitter. dent = Mulde oben."""
    tb = bmesh.new(); base = mb._mat_index(mat)
    def p(u, v, s):
        a, b = 2 * u - 1, 2 * v - 1; e = (1 - abs(a) ** 2.6) * (1 - abs(b) ** 2.6); z = max(h / 2 * e ** .42, .0028)
        x = a * w / 2 * (1 - pinch * (1 - b * b) * abs(a)); y = b * d / 2 * (1 - pinch * (1 - a * a) * abs(b))
        z *= 1 + .16 * wrinkle(a + seed, b, s, 2.4)
        if s > 0: z -= dent * math.exp(-(a * a + b * b) * 3.2)
        return V((x, y, s * z + h / 2))
    T = [[None] * (nv + 1) for _ in range(nu + 1)]; B = [[None] * (nv + 1) for _ in range(nu + 1)]
    for i in range(nu + 1):
        for j in range(nv + 1):
            T[i][j] = tb.verts.new(p(i / nu, j / nv, 1)); B[i][j] = tb.verts.new(p(i / nu, j / nv, -1))
    for i in range(nu):
        for j in range(nv):
            s = stripe(i, j) if stripe else None; m = mb._mat_index(s) if s else base
            for q in ((T[i][j], T[i + 1][j], T[i + 1][j + 1], T[i][j + 1]), (B[i][j], B[i][j + 1], B[i + 1][j + 1], B[i + 1][j])):
                f = tb.faces.new(q); f.smooth = True; f.material_index = m
    loop = [(i, 0) for i in range(nu)] + [(nu, j) for j in range(nv)] + [(nu - i, nv) for i in range(nu)] + [(0, nv - j) for j in range(nv)]
    for (a, b), (c, e) in zip(loop, loop[1:] + loop[:1]): f = tb.faces.new((T[a][b], B[a][b], B[c][e], T[c][e])); f.smooth = True; f.material_index = base
    rim = [p(i / nu, 0, 1) for i in range(nu)] + [p(1, j / nv, 1) for j in range(nv)] + [p(1 - i / nu, 1, 1) for i in range(nu)] + [p(0, 1 - j / nv, 1) for j in range(nv)]
    emit(mb, tb, M)
    if piping: tube(mb, [(M or Matrix()) @ q for q in rim], .0045, piping, 4, closed=True)

def softbox(mb, size, mat, M=None, r=0.03, segs=2, bulge=0.0, cuts=0):
    """Polster oder Matratze: Quader mit weicher Rundung r und leicht gewoelbten Flaechen."""
    tb = bmesh.new(); bmesh.ops.create_cube(tb, size=1.0)
    if cuts: bmesh.ops.subdivide_edges(tb, edges=tb.edges, cuts=cuts, use_grid_fill=True)
    for v in tb.verts:
        a, b, c = (v.co * 2); g = lambda x, y: (1 - x * x) * (1 - y * y) * bulge
        v.co = V((a * size[0] / 2 + math.copysign(g(b, c), a) * (abs(a) > .99), b * size[1] / 2 + math.copysign(g(a, c), b) * (abs(b) > .99), c * size[2] / 2 + math.copysign(g(a, b), c) * (abs(c) > .99)))
    hard = [e for e in tb.edges if len(e.link_faces) == 2 and e.calc_face_angle(0) > .9]
    bmesh.ops.bevel(tb, geom=hard, offset=r, segments=segs, profile=.5, affect="EDGES", clamp_overlap=True)
    mi = mb._mat_index(mat)
    for f in tb.faces: f.smooth = True; f.material_index = mi
    emit(mb, tb, M)

def throw(mb, x0, x1, prof, nu, nv, t, mat, stripe=None, rng_seed=0.0, amp=0.006, hem=0.02, skew=0.0):
    """Decke, die ueber eine Kante faellt: prof = Linienzug (y, z) von einem Saum zum andern, gezogen von x0 nach x1. Die haengenden Enden werfen
    Laengsfalten, der Saum ist ungleich lang, die liegende Flaeche knittert."""
    zt = max(p[1] for p in prof)
    def fn(u, v):
        s = v + skew * (u - .5); y, z = path_at(prof, s); x = x0 + (x1 - x0) * u; low = min(1.0, max(0.0, (zt - z) / .12)); f = math.sin(u * TAU * 2.6 + rng_seed) * .6 + math.sin(u * TAU * 5.3 + rng_seed * 2) * .4
        edge = 1 if v > .5 else -1
        y += edge * (.004 + .013 * (f * .5 + .5)) * low; z += (1 - low) * (amp * (wrinkle(x, y, rng_seed, 7) + .6 * wrinkle(x, y, rng_seed + 5, 15)) + amp * .5) + low * hem * f * .35
        return x, y, z
    sheet(mb, fn, nu, nv, t, mat, stripe)

def plaid(mats, every=4, wide=1):
    """Karo- oder Streifenmuster fuer sheet/cushion: jede `every`-te Reihe in einer anderen Farbe."""
    return lambda i, j: mats[(j // every) % len(mats)] if j % every < wide else None

def drape_x(mb, x0, x1, z0, z1, y, folds, depth, t, mat, nu=None, nv=6, gather=None, stripe=None, seed=0.0):
    """Haengender Stoff mit Falten (Vorhang): Breite x0..x1, Falten in y; gather = (Hoehe, Anteil, Seite) rafft ihn dort zusammen."""
    nu = nu or folds * 4
    def fn(u, v):
        z = z1 + (z0 - z1) * v; w = 1.0; cx = .5
        if gather: gz, k, cx = gather; e = math.exp(-((z - gz) / (.16 if z > gz else .22)) ** 2); w = 1 - (1 - k) * e
        x = x0 + (x1 - x0) * (cx + (u - cx) * w); ph = u * folds * TAU + seed; d = depth * (.55 + .45 * v) * (.75 + .25 * math.sin(seed + u * 9))
        return x, y + d * math.sin(ph) + .15 * d * math.sin(ph * 2 + v * 3), z + .004 * math.sin(ph) * v
    sheet(mb, fn, nu, nv, t, mat, stripe)

# --- Kleinkram ----------------------------------------------------------------------------------------------------------
def book(mb, loc, size, cover, rot=None, bands=2, M=None):
    """Buch: size = (Breite, Hoehe, Dicke), lokal liegend mit dem Ruecken bei -X. Deckel, Buchblock 3 mm eingerueckt, Goldlinien am Ruecken."""
    w, h, t = size; c = .003; M = M or at(loc, rot)
    slab(mb, [(0, 0), (w, 0), (w, c), (c * 1.4, c), (c * 1.4, t - c), (w, t - c), (w, t), (0, t)], h, cover, M @ at((-w / 2, h / 2, 0), rx(90)))
    bit_m(mb, (w - .008, h - .010, t - 2 * c), M @ at((.0005, 0, t / 2)), "PAL_Paper")
    for i in range(bands): bit_m(mb, (.0024, .005, t * .98), M @ at((-w / 2, h * (.32 if i else -.30), t / 2)), "PAL_Brass")

def bit_m(mb, size, M, mat):
    tb = bmesh.new(); bmesh.ops.create_cube(tb, size=1.0); bmesh.ops.scale(tb, vec=V(size), verts=tb.verts); mi = mb._mat_index(mat)
    for f in tb.faces: f.material_index = mi; f.smooth = False
    emit(mb, tb, M)

BOOKS = ("PAL_WoolRed", "PAL_WoolBlue", "PAL_Leather", "PAL_WoolGreen", "PAL_WoolOchre", "PAL_CrateOlive", "PAL_WoodRed")
STAND = Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0)))                               # Buch hochkant: Ruecken nach -Y, Dicke entlang X
def books(mb, x0, x1, y, z, rng, h=(.16, .22), d=(.11, .15), lean=True, mats=BOOKS):
    """Buchreihe von x0 bis x1, Ruecken nach -Y buendig bei y; das letzte Buch lehnt am Nachbarn. Rueckgabe: Ende in x."""
    x = x0; last = None; hp = 0
    while True:
        t = rng.uniform(.017, .036); hh = rng.uniform(*h); dd = rng.uniform(*d); m = rng.choice([q for q in mats if q != last]); last = m; a = 0.0
        if lean and hp and x + t * 2.2 + .035 > x1: a = math.radians(11); x += math.tan(a) * min(hp, hh * math.cos(a)) + .001
        if x + t / math.cos(a) > x1: return x
        book(mb, None, (dd, hh, t), m, bands=rng.choice((0, 1, 2, 2)), M=at((x, y + dd / 2 + rng.uniform(0, .008), z), ry(-math.degrees(a)) @ STAND) @ at((0, hh / 2, 0)))
        x += t / math.cos(a) + .0012; hp = hh
        if a: return x

def open_book(mb, loc, yaw=0.0, w=.13, h=.19, cover="PAL_Leather", ribbon="PAL_WoolRed"):
    """Aufgeschlagenes Buch: zwei gewoelbte Seitenbloecke auf dem Einband, Zeilen, Lesezeichen."""
    M = at(loc, rz(yaw)); bit_m(mb, (w * 2 + .012, h + .010, .004), M @ at((0, 0, .002)), cover)
    for s in (-1, 1):
        n = 5; top = [(s * w * i / n, .006 + .016 * math.sin(math.pi * min(1, (i / n) * .85 + .12)) ** .8) for i in range(n + 1)]
        pts = [(0, .004)] + [(x, z) for x, z in top] + [(s * w, .004)]
        slab(mb, pts if s < 0 else pts, h, "PAL_Paper", M @ at((0, h / 2, 0), rx(90)))
        for k in range(6):
            L = w * (.62 if k in (2, 5) else .74); bit_m(mb, (L, .0035, .0012), M @ at((s * w * .52 - (w * .74 - L) / 2, h * (.33 - k * .125), .0215), ry(s * 3)), "PAL_WoodWeathered")
    sheet(mb, lambda u, v: M @ V((.004 + .012 * u + .01 * v, -h * .3 - v * (h * .42), .0235 - .02 * max(0, v - .5) * 2)), 1, 4, .0012, ribbon)

def mug(mb, loc, mat="PAL_Enamel", rim="PAL_EnamelBlue", yaw=0.0, r=.038, h=.078, fill="PAL_Coffee", segs=14):
    """Emailletasse mit farbigem Rand, Henkel und Kaffee darin."""
    M = at(loc, rz(yaw)); t = .003
    turn(mb, [(0, 0), (r * .92, 0), (r, .008), (r, h - .006), (r + .0015, h - .006, rim), (r + .0015, h), (r - t, h), (r - t, h * .80, mat), (r - t, h * .78, fill or mat), (0, h * .78)], mat, M, segs)
    tube(mb, [M @ V(p) for p in spline([(r - .002, 0, h * .82), (r + .022, 0, h * .80), (r + .026, 0, h * .48), (r - .001, 0, h * .24)], 3)], .0042, mat, 6)

def jar(mb, loc, r=.036, h=.10, fill="PAL_BerryBlue", lid="PAL_Brass", level=.72, cloth=None, label=True, segs=12):
    """Einmachglas mit Inhalt, Deckel und Etikett. cloth = Stoffhaube mit Schnur statt Blechdeckel."""
    M = at(loc); turn(mb, [(r - .003, .003), (r - .003, h * level)], fill, M, segs)
    turn(mb, [(r * .94, 0), (r, .006), (r, h * .80), (r * .84, h * .90), (r * .84, h * .93)], "PAL_Glass", M, segs)
    if cloth:
        turn(mb, [(r * 1.12, h * .80), (r * 1.0, h * .86), (r * .86, h * .90), (r * .9, h * .95), (r * .7, h), (0, h * 1.01)], cloth, M, segs, wob=.07, rng=random.Random(int(loc[0] * 999)))
        turn(mb, [(r * .87, h * .885), (r * .94, h * .893), (r * .94, h * .908), (r * .87, h * .915)], "PAL_Rope", M, segs)
    else: turn(mb, [(r * .90, h * .90), (r * .90, h * .985), (r * .85, h)], lid, M, segs)
    if label: arc_label(mb, M, r + .0006, h * .28, h * .62, 100, "PAL_Paper")

def arc_label(mb, M, r, z0, z1, deg, mat, n=5, a0=-90, t=.0012):
    """Etikett, das der Rundung folgt (Mitte bei Winkel a0 Grad, Vorgabe vorn)."""
    sheet(mb, lambda u, v: M @ polar(math.radians(a0 + deg * (u - .5)), r + t / 2, z0 + (z1 - z0) * v), n, 1, t, mat)

def tin(mb, loc, r=.035, h=.09, mat="PAL_MetalGrey", label="PAL_WoolRed", open_top=False, segs=14):
    """Konservendose mit Wulstraendern und Papierbanderole."""
    M = at(loc); w = r * 1.045
    turn(mb, [(r * .97, 0), (w, .003), (w, .007), (r, .010), (r, .010, label or mat), (r, h - .010), (r, h - .010, mat), (w, h - .007), (w, h - .003), (r * .97, h)] + ([(r * .93, h), (r * .93, h * .25), (0, h * .25)] if open_top else [(r * .92, h - .003), (0, h - .003)]), mat, M, segs)

def candle(mb, loc, r=.017, h=.07, dish="PAL_Brass", lit=True, segs=12):
    """Kerze auf Tellerchen mit Griffring, heruntergelaufenes Wachs, Docht und Flamme."""
    M = at(loc); z = 0.0
    if dish:
        turn(mb, [(0, 0), (r * 2.0, 0), (r * 2.9, .010), (r * 2.8, .013), (r * 1.9, .004), (0, .004)], dish, M, segs + 2)
        tube(mb, [M @ V((r * 2.75 + .012 + math.cos(a) * .013, 0, .012 + math.sin(a) * .013)) for a in [TAU * k / 8 for k in range(8)]], .0025, dish, 4, closed=True); z = .004
    turn(mb, [(r * 1.15, z), (r * 1.02, z + .008), (r, z + h * .5), (r * 1.06, z + h * .9), (r * .8, z + h), (0, z + h - .005)], "PAL_Wax", M, segs, wob=.05, rng=random.Random(7))
    for a, l in ((.6, .5), (2.7, .32), (4.5, .62)): tube(mb, [M @ polar(a, r * .98, z + h * .93), M @ polar(a, r * 1.05, z + h * (.93 - l * .6)), M @ polar(a, r * 1.02, z + h * (.93 - l))], [.003, .0032, .0045], "PAL_Wax", 5)
    cyl(mb, M @ V((0, 0, z + h - .006)), M @ V((.001, 0, z + h + .007)), .0014, .001, "PAL_WoodCharred", 4)
    if lit: flame(mb, M @ V((0, 0, z + h + .004)), .007, .026)

def flame(mb, loc, r=.007, h=.026):
    turn(mb, [(0, 0), (r * .75, h * .14), (r, h * .32), (r * .7, h * .58), (r * .28, h * .82), (0, h)], "PAL_LampWarm", at(loc), 8, sharp=None)

def matchbox(mb, loc, yaw=0.0):
    M = at(loc, rz(yaw)); bit_m(mb, (.052, .034, .013), M @ at((0, 0, .0065)), "PAL_SignalRed"); bit_m(mb, (.036, .022, .001), M @ at((0, 0, .0133)), "PAL_Paper")
    bit_m(mb, (.046, .030, .009), M @ at((.012, 0, .0065)), "PAL_Paper")
    for k, (x, y, a) in enumerate(((.055, .012, 30), (.062, -.012, -14))):
        q = M @ at((x, y, .0015), rz(a)); bit_m(mb, (.040, .0024, .0024), q, "PAL_WoodFresh"); bit_m(mb, (.006, .0036, .0036), q @ at((.021, 0, .0003)), "PAL_SignalRed")

def pencil(mb, loc, yaw=0.0, L=.15, mat="PAL_WoolOchre", r=.0038):
    M = at(V(loc) + V((0, 0, r)), rz(yaw)); a = lambda x: M @ V((x, 0, 0))
    cyl(mb, a(-L / 2), a(L / 2 - .016), r, r, mat, 6, smooth=False); cyl(mb, a(L / 2 - .016), a(L / 2 - .003), r, .0011, "PAL_WoodFresh", 6, smooth=False); cyl(mb, a(L / 2 - .003), a(L / 2), .0011, .0003, "PAL_MetalDark", 4)
    cyl(mb, a(-L / 2 - .008), a(-L / 2), r * .95, r * .95, "PAL_WoolRed", 6)

def paper(mb, loc, w, h, yaw=0.0, mat="PAL_Paper", curl=.012, lines=0, M=None, nu=4, ink="PAL_WoodWeathered"):
    """Zettel mit hochgebogener Ecke, optional mit Textzeilen."""
    M = (M or at(loc, rz(yaw)))
    sheet(mb, lambda u, v: M @ V(((u - .5) * w, (v - .5) * h, .0012 + curl * max(0, u + (1 - v) - 1.35) ** 2 * 2.2)), nu, nu, .0010, mat)
    for k in range(lines):
        L = w * (.42 if k == lines - 1 else .68); bit_m(mb, (L, h * .022, .0008), M @ at((-(w * .72 - L) / 2, h * (.32 - k * .62 / max(lines - 1, 1)), .0022)), ink)

def coil(mb, loc, R=.09, r=.008, turns=4, mat="PAL_Rope", M=None, seg=18, tail=True, rng=None):
    """Aufgeschossenes Seil, flach liegend (Achse Z): Windungen neben- und uebereinander, mit zwei Bindseln und losem Ende."""
    rng = rng or random.Random(4); M = M or at(loc); pts = []
    for i in range(int(turns * seg) + 1):
        a = TAU * i / seg; k = i / seg; RR = R + r * 1.5 * math.sin(k * 2.4) + rng.uniform(-.0015, .0015); pts.append(M @ polar(a, RR, r + (k % 2.2) * r * 1.05 + (r * .8 if k > 2.2 else 0)))
    if tail: pts += [M @ polar(TAU * turns + .35, R * 1.25, r * 1.4), M @ polar(TAU * turns + .7, R * 1.6, r)]
    tube(mb, pts, r, mat, 5)
    for a in (1.0, 3.6): turn(mb, [(r * 2.9, -r * 1.4), (r * 3.2, 0), (r * 2.9, r * 1.4)], mat, M @ at(polar(a, R, r * 1.9)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4, "X"), 8)

def sock(mb, top, mat="PAL_WoolRed", band="PAL_WoolCream", M=None, L=.20, r=.030):
    """Wollsocke, an der Oeffnung haengend: Schaft, Ferse, Fuss nach +X, helle Streifen und Spitze."""
    M = M or at(top); P = [(0, 0, 0), (0, 0, -L * .12), (0, 0, -L * .16), (0, 0, -L * .5), (.004, 0, -L * .78), (.028, 0, -L * .98), (.07, 0, -L * 1.02), (.105, 0, -L * 1.0), (.118, 0, -L * .99)]
    R = [r * 1.05, r * 1.08, r * .96, r * .93, r * 1.0, r * 1.05, r * .92, r * .7, 0]
    tube(mb, [M @ V(p) for p in P[2:]], R[2:], mat, 10, flat=.42, side=(1, 0, 0)); tube(mb, [M @ V(p) for p in P[:3]], [R[0], R[1], R[1] * .98], band, 10, flat=.46, side=(1, 0, 0))

def pin(mb, p, mat="PAL_SignalRed", h=.02, r=.005):
    p = V(p); cyl(mb, p, p + V((.001, 0, h)), .0011, .0011, "PAL_MetalGrey", 4); ball(mb, p + V((.001, 0, h + r * .6)), r, mat, 8, 4)

def hinge(mb, loc, rot=None, w=.05, h=.05, mat="PAL_MetalDark"):
    """Scharnier: zwei Lappen, Rolle, vier Schrauben (liegt in lokal XZ, Front -Y)."""
    M = at(loc, rot); bit_m(mb, (w, .003, h), M @ at((0, -.0015, 0)), mat); cyl(mb, M @ V((0, -.004, -h / 2 - .003)), M @ V((0, -.004, h / 2 + .003)), .0045, None, mat, 8)
    for sx in (-1, 1):
        for sz in (-1, 1): stud(mb, M @ V((sx * w * .33, -.003, sz * h * .3)), M.to_3x3() @ V((0, -1, 0)), .0035, .0015, "PAL_MetalGrey")

def handle(mb, a, b, out, r=.004, mat="PAL_Brass", plates=True):
    """Buegelgriff zwischen zwei Punkten, steht um den Vektor out vor."""
    a, b, o = V(a), V(b), V(out); tube(mb, [a, a + o * .8, a.lerp(b, .12) + o, a.lerp(b, .88) + o, b + o * .8, b], r, mat, 6)
    if plates:
        for p in (a, b): cyl(mb, p, p + o.normalized() * .003, r * 2.2, r * 2.0, mat, 10)

def knob(mb, p, n=(0, -1, 0), r=.013, mat="PAL_Brass", segs=12):
    """Gedrehter Schubladenknopf."""
    q = V(n).normalized().to_track_quat("Z", "Y").to_matrix(); turn(mb, [(r * .8, 0), (r * .8, .002), (r * .42, .005), (r * .42, .011), (r * .95, .017), (r, .021), (r * .6, .027), (0, .028)], mat, at(p, q), segs, sharp=60)

def strap(mb, pts, w=.03, mat="PAL_Leather", t=.004, buckle=None):
    """Lederriemen entlang der Punkte (Breite entlang X), optional Schnalle am Punkt mit Nummer buckle."""
    P = [V(p) for p in pts]; n = len(P) - 1
    def fn(u, v): i = min(int(v * n), n - 1); q = P[i].lerp(P[i + 1], v * n - i); return q.x + (u - .5) * w, q.y, q.z
    sheet(mb, fn, 1, n, t, mat)
    if buckle is not None:
        p = P[buckle]; d = (P[min(buckle + 1, n)] - P[max(buckle - 1, 0)]).normalized(); o = V((1, 0, 0)).cross(d).normalized(); h = w * .55
        tube(mb, [p + V((sx * w * .66, 0, 0)) + d * (sy * h) + o * (t * .8) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], .0028, "PAL_Brass", 5, closed=True); tube(mb, [p - d * h + o * t, p + d * h * .9 + o * t * 1.2], .002, "PAL_Brass", 5)

def lantern(mb, z0=0.0, s=1.0, M=None, bail_up=True, lit=True, body="PAL_WoolRed", metal="PAL_Brass", top=.32, segs=16):
    """Sturmlaterne: Tank mit Schulter und Einfuellstutzen, Korb, bauchiges Glas (eigenes Material PAL_Glass), Haube mit Kamin, Luftrohre,
    Dochtrad, Schutzdraht, Tragbuegel. Unterkante z0, Haube bis z0 + 0.255 s, Buegelscheitel bis z0 + top."""
    M = (M or Matrix()) @ at((0, 0, z0)) @ Matrix.Scale(s, 4); p = lambda *q: M @ V(q)
    turn(mb, [(.060, 0), (.072, .004), (.073, .010), (.070, .014), (.070, .040), (.073, .044), (.071, .050), (.050, .062), (.034, .066), (.034, .074), (.042, .076), (.042, .082), (.030, .084)], body, M, segs)
    turn(mb, [(.0705, .022), (.0725, .024), (.0725, .030), (.0705, .032)], metal, M, segs)
    turn(mb, [(.011, 0), (.011, .010), (.013, .011), (.013, .018), (.006, .021)], metal, M @ at((.042, -.030, .052)), 10)
    turn(mb, [(.028, .082), (.026, .092), (.012, .100), (.010, .106)], metal, M, 12)
    if lit: flame(mb, p(0, 0, .100), .010 * s, .042 * s)
    else: cyl(mb, p(0, 0, .100), p(0, 0, .112), .004 * s, None, "PAL_WoodCharred", 6)
    turn(mb, [(.031, .083), (.042, .102), (.047, .124), (.044, .146), (.036, .166), (.032, .178)], "PAL_Glass", M, segs, sharp=None)
    turn(mb, [(.035, .174), (.046, .180), (.047, .186), (.036, .200), (.028, .206), (.028, .222), (.036, .226), (.052, .232), (.050, .238), (.026, .250), (.008, .255)], body, M, segs)
    for k in range(6): a = TAU * k / 6 + .26; bit(mb, (.010 * s, .004 * s, .008 * s), p(*polar(a, .0285, .214)), "PAL_MetalDark", M.to_3x3().normalized() @ rz(math.degrees(a) + 90))
    for sx in (-1, 1): tube(mb, [p(*q) for q in spline([(sx * .066, 0, .040), (sx * .078, 0, .062), (sx * .078, 0, .120), (sx * .076, 0, .185), (sx * .060, 0, .216), (sx * .030, 0, .214)], 2)], .0055 * s, metal, 7)
    for z, r in ((.112, .050), (.140, .0495)): tube(mb, [p(*polar(TAU * k / 14, r, z)) for k in range(14)], .0014 * s, "PAL_MetalGrey", 4, closed=True)
    for k in range(4): a = TAU * k / 4 + .785; tube(mb, [p(*polar(a, .040, .082)), p(*polar(a, .050, .112)), p(*polar(a, .050, .140)), p(*polar(a, .041, .178))], .0014 * s, "PAL_MetalGrey", 4)
    cyl(mb, p(0, -.028, .090), p(0, -.060, .090), .0022 * s, None, "PAL_MetalGrey", 6); cyl(mb, p(0, -.058, .090), p(0, -.063, .090), .009 * s, None, metal, 10)
    h = (top / s) if bail_up else .10
    b = [(-.079, 0, .175), (-.086, 0, .19), (-.074, 0, h * .84), (-.036, 0, h * .965), (0, 0, h - .0025), (.036, 0, h * .965), (.074, 0, h * .84), (.086, 0, .19), (.079, 0, .175)] if bail_up else [(-.079, 0, .175), (-.086, .01, .168), (-.070, .075, .120), (-.03, .092, .100), (.03, .092, .100), (.070, .075, .120), (.086, .01, .168), (.079, 0, .175)]
    tube(mb, [p(*q) for q in spline(b, 3)], .0025 * s, "PAL_MetalGrey", 5)

def kettle(mb, loc, yaw=0.0, mat="PAL_EnamelBlue", s=1.0, bail=True, segs=16):
    """Emaillekessel mit Tuelle, Deckel mit Knauf, Drahtbuegel mit Holzgriff, abgestossene Stelle."""
    M = at(loc, rz(yaw)) @ Matrix.Scale(s, 4); p = lambda *q: M @ V(q)
    turn(mb, [(.070, 0), (.082, .006), (.084, .030), (.076, .072), (.058, .100), (.044, .108), (.044, .113)], mat, M, segs)
    turn(mb, [(.047, .112), (.047, .117), (.030, .126), (.010, .130), (.006, .134), (.012, .140), (.013, .147), (.007, .153), (0, .154)], mat, M, segs)
    tube(mb, [p(*q) for q in spline([(.070, 0, .040), (.100, 0, .056), (.116, 0, .088), (.138, 0, .108)], 3)], [.018 * s, .0175 * s, .017 * s, .015 * s, .013 * s, .0125 * s, .012 * s, .0115 * s, .011 * s, .010 * s], mat, 10, cap="PAL_Coffee")
    if bail:
        tube(mb, [p(*q) for q in spline([(-.066, 0, .092), (-.074, 0, .130), (-.052, 0, .182), (0, 0, .200), (.052, 0, .182), (.074, 0, .130), (.066, 0, .092)], 3)], .003 * s, "PAL_MetalGrey", 5)
        cyl(mb, p(-.036, 0, .194), p(.036, 0, .194), .0085 * s, None, "PAL_WoodRed", 10)

def pot(mb, loc, r=.12, h=.13, mat="PAL_MetalDark", fill=None, level=.7, segs=18, ears=True):
    """Bauchiger Topf mit Wulstrand und zwei Oesen, innen hohl."""
    M = at(loc); turn(mb, [(0, 0), (r * .72, 0), (r * .92, h * .12), (r, h * .42), (r * .95, h * .82), (r * .99, h * .90), (r * 1.05, h * .93), (r * 1.05, h * .985), (r * .97, h), (r * .90, h * .95), (r * .92, h * level), (r * .90, h * level, fill or mat), (0, h * level)], mat, M, segs)
    if ears:
        for sx in (-1, 1): tube(mb, [M @ V((sx * (r + x), y, h * .80 + z)) for x, y, z in ((-.006, -.022, 0), (.018, -.018, .004), (.022, 0, .006), (.018, .018, .004), (-.006, .022, 0))], .0055, mat, 6)

def frond_plant(mb, rng, c, n, L, w, mat, rise=(.5, 1.1), droop=.5, cell=None, tone=1.0):
    """Buschige Pflanze aus gebogenen Blattstreifen ab Punkt c."""
    c = V(c); a = rng.uniform(0, TAU)
    for k in range(n):
        a += 2.4; el = rng.uniform(*rise); l = L * rng.uniform(.8, 1.1); d = polar(a); s = V((-d.y, d.x, 0)); q = [c + d * (l * math.cos(el) * t) + UP * (l * (math.sin(el) * t - droop * t * t * math.cos(el))) for t in (0, .35, .7, 1)]
        mb.strip(q, s, w, cell if cell is not None else rng.randrange(4), mat, (.5 * tone, 1.2 * tone), (d * .6 + UP).normalized(), fold=.12)

def moss(mb, rng, p, r, flat=.42):
    """Weiches Moospolster (organischer Klumpen), halb in der Unterlage versenkt."""
    tb = bmesh.new(); bmesh.ops.create_icosphere(tb, subdivisions=2, radius=1.0); off = V([rng.uniform(-9, 9) for _ in range(3)]); k = r * rng.uniform(.85, 1.2); sx, sy = rng.uniform(.9, 1.4), rng.uniform(.8, 1.2); mi = mb._mat_index("PAL_Moss")
    for v in tb.verts: q = v.co * (1 + .30 * noise.noise(v.co * 1.8 + off)); v.co = V(p) + V((q.x * k * sx, q.y * k * sy, q.z * k * flat)); v.co.z = max(v.co.z, 0.0)
    for f in tb.faces: f.smooth = True; f.material_index = mi
    emit(mb, tb)
