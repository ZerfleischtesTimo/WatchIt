"""Einrichtung fuer selbst gebaute Haeuser: SM_Furn_<id>, Verzeichnis HOME = {id: Funktion}. Gleiche Regeln wie assets_furn.py: Grundflaeche und Hoehe
aus SIZE (Breite X, Tiefe Y, Hoehe Z), Pivot Boden-Mitte, Front -Y, Rueckwand bei +Y, Anstrich auf PAINT_A / PAINT_B, blankes Holz fuer Sitz- und
Tischflaechen, Stoff weich mit Falten. Gebautes bleibt kantig (Fase hoechstens 8 mm).
fireplace: oben mittig (x 0, y +0.12) sitzt eine 0.30 x 0.30 m grosse Blechhaube, Oberkante 1.5 m; dort setzt das Spiel ein Ofenrohr an."""
import math, random
import bmesh
from mathutils import Matrix
from stylekit import MeshBuilder
from assets_stone import _cut, chip_stone
import assets_furn as F
import cozykit as K
from cozykit import V, UP, TAU, polar, rx, ry, rz, at, plank, bit, stud, tube, turn, cyl, sheet, slab, spline

FRESH, DARK, OLD, RED = "PAL_WoodFresh", "PAL_WoodDark", "PAL_WoodWeathered", "PAL_WoodRed"
IRON, GREY, BRASS = "PAL_MetalDark", "PAL_MetalGrey", "PAL_Brass"
FRONT = rx(90)                                                                  # Zeichnung (lokal XY) steht aufrecht und schaut nach -Y

SIZE = {"table_long": (1.8, .9, 1.05), "stool": (.4, .4, .46), "bookshelf": (.9, .35, 1.9), "wardrobe": (1.0, .55, 1.95), "kitchen_counter": (1.2, .6, 1.25),
        "fireplace": (1.4, .6, 1.5), "rocking_chair": (.65, .9, 1.1), "floor_lamp": (.4, .4, 1.6), "rug_long": (2.0, .8, .03), "writing_desk": (1.1, .6, 1.1),
        "dresser": (.95, .45, 1.15)}


def _fit(ob, fid, tol=0.06):
    """Wie assets_furn._fit, aber gegen SIZE: Bounding-Box genau auf den Soll-Quader, hoechstens um tol gestreckt."""
    vs = ob.data.vertices; w, d, h = SIZE[fid]
    for i, (a, b) in enumerate(((-w / 2, w / 2), (-d / 2, d / 2), (0.0, h))):
        mn, mx = min(v.co[i] for v in vs), max(v.co[i] for v in vs); k = (b - a) / (mx - mn)
        assert 1 - tol < k < 1 + tol, f"{ob.name}: Achse {'xyz'[i]} ist {mn:.3f}..{mx:.3f} statt {a:.3f}..{b:.3f}"
        for v in vs: v.co[i] = a + (v.co[i] - mn) * k
    return ob


# ---------------------------------------------------------------------------------------------------------------- Bausteine
def bx(mb, M, size, loc, mat, bevel=.004, rot=None):
    """Kantiges Brett in einem gedrehten Rahmen M (Tuer, Koffer, Buch)."""
    R = M.to_3x3(); mb.box(size, loc=M @ V(loc), mat=mat, bevel=bevel, rot=R @ rot if rot else R)

def loft(mb, rings, mat, M=None, smooth=True, sharp=40, caps=(None, None)):
    """Huelle ueber gleich lange Punktringe; Eintrag (Ring, Material) wechselt das Material ab dort. Enden mit Deckeln geschlossen."""
    tb = bmesh.new(); mi = mb._mat_index(mat); R, m = [], []
    for r in rings:
        if isinstance(r, tuple) and isinstance(r[1], str): r, mi = r[0], mb._mat_index(r[1])
        R.append([tb.verts.new(p) for p in r]); m.append(mi)
    n = len(R[0])
    for i in range(len(R) - 1):
        for k in range(n): f = tb.faces.new((R[i][k], R[i][(k + 1) % n], R[i + 1][(k + 1) % n], R[i + 1][k])); f.smooth = smooth; f.material_index = m[i]
    for r, c, mm in ((R[0][::-1], caps[0], m[0]), (R[-1], caps[1], m[-1])): f = tb.faces.new(r); f.material_index = mb._mat_index(c) if c else mm; f.smooth = False
    K.emit(mb, tb, M, sharp if smooth else None)

def rrect(hx, hy, r, z, c=(0, 0), n=3):
    """Punktring: Rechteck mit runden Ecken."""
    return [V((c[0] + sx * (hx - r) + math.cos(a) * r, c[1] + sy * (hy - r) + math.sin(a) * r, z)) for q, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))) for a in [math.pi / 2 * (q + k / n) for k in range(n + 1)]]

def ell(cx, cy, a, b, deg=0, n=8):
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg)); return [(cx + a * math.cos(t) * c - b * math.sin(t) * s, cy + a * math.cos(t) * s + b * math.sin(t) * c) for t in [TAU * k / n for k in range(n)]]

def jug(mb, loc, r=.06, h=.19, mat="PAL_Enamel", rim="PAL_EnamelBlue", yaw=0.0, n=16, fill=None):
    """Bauchiger Krug mit ausgezogener Schnauze (lokal +X) und Henkel gegenueber."""
    M = at(loc, rz(yaw)); q = lambda rr, z, s=0.0: [V(((rr + s * max(0, math.cos(a)) ** 6) * math.cos(a), rr * math.sin(a), z * h + s * .35 * max(0, math.cos(a)) ** 6)) for a in [TAU * k / n for k in range(n)]]
    loft(mb, [q(r * .72, 0), q(r * .80, .03), q(r, .26), q(r * .98, .45), q(r * .66, .74), q(r * .62, .84, r * .15), (q(r * .74, .955, r * .45), rim), q(r * .75, .985, r * .5), q(r * .69, .985, r * .5), (q(r * .56, .84, r * .15), mat), (q(r * .55, .78), fill or mat)], mat, M)
    tube(mb, [M @ V(p) for p in spline([(-r * .62, 0, h * .90), (-r * 1.18, 0, h * .95), (-r * 1.42, 0, h * .68), (-r * 1.20, 0, h * .42), (-r * .93, 0, h * .36)], 3)], r * .095, mat, 6)

def plate(mb, loc, r=.105, mat="PAL_Enamel", rim="PAL_EnamelBlue", rot=None, segs=20):
    turn(mb, [(0, 0), (r * .55, 0), (r * .66, .004), (r * .985, .013), (r, .0155, rim), (r * .985, .0175), (r * .93, .0165, mat), (r * .64, .0075), (r * .54, .004), (0, .004)], mat, at(loc, rot), segs)

def fork(mb, M, s=1.0, mat="PAL_Steel"):
    slab(mb, [(x * s, y * s) for x, y in ((-.004, -.09), (.004, -.09), (.003, .03), (.010, .045), (.010, .09), (.006, .09), (.005, .055), (.002, .055), (.0018, .09), (-.0018, .09), (-.002, .055), (-.005, .055), (-.006, .09), (-.010, .09), (-.010, .045), (-.003, .03))], .0022, mat, M)

def knife(mb, M, L=.20, grip=RED, w=.018):
    """Messer flach liegend, Klinge nach +Y."""
    slab(mb, [(-w * .35, -.002), (w * .5, -.002), (w * .5, L * .42), (w * .1, L * .55), (-w * .5, L * .60), (-w * .5, L * .05)], .002, "PAL_Steel", M @ at((0, 0, .004))); slab(mb, [(-w * .45, -L * .42), (w * .35, -L * .42), (w * .5, -L * .36), (w * .4, 0), (-w * .5, 0), (-w * .55, -L * .3)], .010, grip, M, .002)
    for y in (-.10, -.28): K.bit_m(mb, (.004, .004, .001), M @ at((0, L * y, .0102)), BRASS)

def loaf(mb, M, L=.20, w=.11, h=.085):
    """Brotlaib entlang X, bei +X angeschnitten, mit drei Einschnitten im Teig."""
    def ring_(x, s): return [V((x, math.copysign(abs(math.cos(a)) ** .8, math.cos(a)) * w / 2 * s, h * .42 + math.sin(a) * (h * .58 * s if math.sin(a) > 0 else h * .42))) for a in [TAU * k / 12 for k in range(12)]]
    loft(mb, [ring_(-L / 2 + L * t, s) for t, s in ((0, .34), (.03, .62), (.10, .84), (.25, .97), (.5, 1.0), (.75, 1.0), (1, .97))], "PAL_Crust", M, True, 60, (None, "PAL_Batter"))
    for k in range(3): x = -L * .28 + k * L * .24; tube(mb, [M @ V((x + .012 * t, t * w * .30, h * (1.0 if not t else .915) - (.002 if k else .006))) for t in (-1, 0, 1)], [.002, .0055, .002], "PAL_Batter", 5, flat=.5)

def slice_(mb, M, w=.10, h=.078, t=.013):
    pts = lambda k: [(math.copysign(abs(math.cos(a)) ** .8, math.cos(a)) * w / 2 * k, math.sin(a) * (h * .58 if math.sin(a) > 0 else h * .42) * k) for a in [TAU * i / 12 for i in range(12)]]
    slab(mb, pts(1), t, "PAL_Crust", M @ at((0, 0, .0006))); slab(mb, pts(.88), t + .0012, "PAL_Batter", M)

def blossom(mb, p, n, r, mat, core="PAL_FlowerYellow", petals=5):
    M = at(p, V(n).normalized().to_track_quat("Z", "Y").to_matrix()); slab(mb, [(math.cos(a) * r * (1 if k % 2 else .48), math.sin(a) * r * (1 if k % 2 else .48)) for k, a in enumerate([TAU * k / (2 * petals) for k in range(2 * petals)])], .0035, mat, M); turn(mb, [(r * .34, .002), (0, .010)], core, M, 6)

def bunch(mb, rng, c, L, n, spread, mats, leaf="PAL_LeafBush"):
    """Wiesenblumen im Krug: Stiele faechern ab Punkt c, Bluetenscheiben schauen nach aussen, dazwischen Laub."""
    c = V(c)
    for k in range(n):
        a = 2.4 * k + .5; t = math.sqrt((k + .3) / n); d = polar(a); l = L * (1 - .30 * t) * rng.uniform(.93, 1.0); e = c + d * spread * t + UP * l
        tube(mb, [c - UP * .03 + d * .008, c + d * spread * t * .35 + UP * l * .6, e], .0022, "PAL_Leaf", 3); blossom(mb, e, d * t * .9 + UP * .75 + V((0, -.35, 0)), rng.uniform(.021, .029), mats[k % len(mats)], "PAL_WoodDark" if mats[k % len(mats)] == "PAL_FlowerYellow" else "PAL_FlowerYellow")
    for k in range(7):
        a = 2.4 * k; d = polar(a); l = L * rng.uniform(.55, .8); mb.strip([c, c + d * spread * .45 + UP * l * .6, c + d * spread * 1.0 + UP * l * .72], (-d.y, d.x, 0), .055, k % 4, leaf, (.6, 1.2), (d + UP).normalized(), fold=.1)

def mug(mb, loc, mat="PAL_Enamel", rim="PAL_EnamelBlue", yaw=0.0, r=.037, h=.076, fill="PAL_Coffee", M=None, segs=11):
    """Emailtasse wie cozykit.mug mit weniger Ringen (steht hier zu mehreren je Modell); fill=None = leer."""
    M = M or at(loc, rz(yaw)); turn(mb, [(0, 0), (r * .94, 0), (r, .007), (r, h - .006), (r + .0015, h - .005, rim), (r + .0012, h), (r - .003, h)] + ([(r - .003, h * .80, fill), (0, h * .79)] if fill else [(r - .003, .006, mat), (0, .006)]), mat, M, segs)
    tube(mb, [M @ V(p) for p in ((r - .002, 0, h * .84), (r + .017, 0, h * .84), (r + .026, 0, h * .64), (r + .021, 0, h * .40), (r - .001, 0, h * .24))], .0042, mat, 5)

def jar(mb, loc, r=.036, h=.10, fill="PAL_BerryBlue", cloth=None, segs=12):
    """Einmachglas mit Inhalt und Etikett, Blechdeckel oder Stoffhaube mit Schnur."""
    M = at(loc); turn(mb, [(r - .003, .003), (r - .003, h * .72)], fill, M, segs); turn(mb, [(r * .95, 0), (r, .006), (r, h * .80), (r * .84, h * .92)], "PAL_Glass", M, segs)
    if cloth: turn(mb, [(r * 1.12, h * .79), (r * .90, h * .885, "PAL_Rope"), (r * .90, h * .915, cloth), (r * .92, h * .96), (r * .6, h), (0, h)], cloth, M, segs, wob=.06, rng=random.Random(int(abs(loc[0]) * 999)))
    else: turn(mb, [(r * .91, h * .90), (r * .91, h * .985), (r * .85, h)], BRASS, M, segs)
    K.arc_label(mb, M, r + .0006, h * .28, h * .62, 90, "PAL_Paper", 3)

def tin(mb, loc, r=.035, h=.09, label="PAL_WoolRed", segs=12, open_top=False):
    turn(mb, [(r * 1.03, 0), (r * 1.03, .006), (r, .010, label), (r, h - .010, GREY), (r * 1.03, h - .006), (r * 1.03, h)] + ([(r * .93, h), (r * .93, h * .3), (0, h * .3)] if open_top else [(r * .94, h), (r * .92, h - .003), (0, h - .003)]), GREY, at(loc), segs)

def candle(mb, loc, r=.017, h=.07, segs=9):
    """Kerze auf Messingteller mit Griffring, eine Wachsnase, Docht und Flamme."""
    M = at(loc); turn(mb, [(r * 1.9, 0), (r * 2.9, .010), (r * 2.75, .013), (r * 1.8, .004), (0, .004)], BRASS, M, 14); tube(mb, [M @ V((r * 2.75 + .011 + math.cos(a) * .012, 0, .012 + math.sin(a) * .012)) for a in [TAU * k / 7 for k in range(7)]], .0025, BRASS, 4, closed=True)
    turn(mb, [(r * 1.15, .003), (r, .012), (r * 1.05, h * .92), (r * .8, h + .004), (0, h)], "PAL_Wax", M, segs, wob=.05, rng=random.Random(7)); tube(mb, [M @ polar(-1.2, r * .98, h * .96), M @ polar(-1.2, r * 1.06, h * .74), M @ polar(-1.2, r * 1.02, h * .50)], [.003, .0034, .0045], "PAL_Wax", 5)
    cyl(mb, M @ V((0, 0, h - .001)), M @ V((.001, 0, h + .010)), .0014, None, "PAL_WoodCharred", 3); turn(mb, [(0, 0), (.0062, .007), (.0052, .014), (0, .027)], "PAL_LampWarm", M @ at((0, 0, h + .007)), 7, sharp=None)

def cone(mb, M, s=1.0):
    """Tannenzapfen: vier gestaffelte Schuppenkraenze."""
    prof = [(.010, 0)]
    for i in range(4): r = (.021, .026, .021, .013)[i]; prof += [(r, .008 + i * .015), (r * .66, .019 + i * .015)]
    turn(mb, prof + [(0, .072)], DARK, M @ Matrix.Scale(s, 4), 9, sharp=30, wob=.10, rng=random.Random(3))

def knob(mb, p, r=.013, mat=BRASS, segs=9):
    turn(mb, [(r * .8, 0), (r * .42, .005), (r * .45, .011), (r, .019), (r * .75, .027), (0, .028)], mat, at(p, FRONT), segs, sharp=60)

def drawer(mb, c, w, h, out=0.0, depth=0.12, pull="knob"):
    """Schublade wie assets_furn.drawer mit sparsamem Griff; c = Mitte der Rueckseite der Front, out = so weit offen."""
    x, y, z = c; y -= out; plank(mb, (w, .016, h), (x, y - .008, z), "PAINT_B", None, bevel=.004); plank(mb, (w - .05, .006, h - .045), (x, y - .018, z), "PAINT_B", None, bevel=.003)
    if pull == "knob": knob(mb, (x, y - .021, z))
    elif pull:
        for s in (-1, 1): turn(mb, [(.010, 0), (.009, .004), (.004, .006), (.004, .020)], BRASS, at((x + s * .042, y - .0205, z), FRONT), 8)
        cyl(mb, (x - .052, y - .042, z), (x + .052, y - .042, z), .0048, None, BRASS, 7)
    if out: [bit(mb, (.010, depth, h * .72), (x + s * (w / 2 - .018), y + depth / 2, z - .004), OLD) for s in (-1, 1)]; bit(mb, (w - .046, depth, .006), (x, y + depth / 2, z - h * .34), OLD)

def books(mb, x0, x1, y, z, rng, h=(.16, .22), d=(.11, .15), mats=K.BOOKS):
    """Buchreihe wie cozykit.books, je Buch Einband und Schnitt als zwei Quader (viele Buecher je Regal); das letzte lehnt am Nachbarn."""
    x = x0; last = None; hp = 0
    while True:
        t, hh, dd = rng.uniform(.021, .041), rng.uniform(*h), rng.uniform(*d); m = rng.choice([q for q in mats if q != last]); last = m; a = 0.0
        if hp and x + t * 2.2 + .035 > x1: a = math.radians(11); x += math.tan(a) * min(hp, hh * math.cos(a)) + .001
        if x + t / math.cos(a) > x1: return x
        M = at((x, y + dd / 2 + rng.uniform(0, .008), z), ry(-math.degrees(a))); K.bit_m(mb, (t, dd, hh), M @ at((t / 2, 0, hh / 2)), m); K.bit_m(mb, (t - .006, dd - .004, hh - .004), M @ at((t / 2, .0032, hh / 2 + .0028)), "PAL_Paper")
        for q in rng.choice(((), (.78,), (.80, .16), ())): K.bit_m(mb, (t + .0008, .003, .005), M @ at((t / 2, -dd / 2, hh * q)), BRASS)
        if a: return x
        x += t + .0014; hp = hh

def pile(mb, c, items, w=.125, d=.18):
    """Liegender Buecherstapel: items = [(Dicke, Material, Drehung), ...]. Rueckgabe: Oberkante."""
    x, y, z = c
    for t, m, a in items: K.book(mb, (x, y, z), (w, d, t - .0006), m, rz(90 + a), 1); z += t
    return z - .0006

def globe(mb, c, r=.085):
    """Globus: Kugel mit Land aus Rauschen, schraege Achse im Messingbogen, gedrechselter Fuss."""
    c = V(c); g = c + V((0, 0, r * 1.62)); M = at(g, ry(23)); n, m = 13, 8; tb = bmesh.new(); sea, land, ice = (mb._mat_index(q) for q in ("PAL_EnamelBlue", "PAL_Grass", "PAL_Enamel"))
    P = lambda i, k: polar(TAU * k / n, r * math.sin(math.pi * i / m), -r * math.cos(math.pi * i / m)); R = [[tb.verts.new(P(i, k)) for k in range(n)] if 0 < i < m else [tb.verts.new((0, 0, -r if not i else r))] for i in range(m + 1)]
    for i in range(m):
        for k in range(n):
            j = (k + 1) % n; a, b = R[i], R[i + 1]; f = tb.faces.new((a[0], b[j], b[k]) if len(a) == 1 else (a[k], a[j], b[0]) if len(b) == 1 else (a[k], a[j], b[j], b[k])); q = P(i + .5, k + .5) / r; f.smooth = True
            f.material_index = ice if i in (0, m - 1) else land if K.wrinkle(q.x + 3, q.y, q.z * 1.6 + 1.3, 1.6) > .06 else sea
    K.emit(mb, tb, M)
    tube(mb, [M @ V((math.sin(a) * r * 1.13, 0, math.cos(a) * r * 1.13)) for a in [math.pi * k / 8 for k in range(9)]], .0042, BRASS, 5)
    for s in (-1, 1): cyl(mb, M @ V((0, 0, s * r * .97)), M @ V((0, 0, s * r * 1.20)), .0045, None, BRASS, 8)
    b = M @ V((r * 1.13, 0, 0)); e = M @ V((math.sin(math.radians(157)) * r * 1.13, 0, math.cos(math.radians(157)) * r * 1.13)); z = e.z - c.z
    turn(mb, [(0, 0), (r * .72, 0), (r * .74, .006), (r * .66, .014), (r * .28, .020), (r * .14, .028), (r * .16, z * .7), (r * .08, z)], RED, at((e.x, c.y, c.z)), 13)

def ribbon(mb, pts, w, mat, side, t=.003):
    """Flaches Band entlang der Punkte, Breite entlang `side`."""
    P = [V(p) for p in pts]; s = V(side); sheet(mb, lambda u, v: P[round(v * (len(P) - 1))] + s * ((u - .5) * w), 1, len(P) - 1, t, mat)

def herbs(mb, p, L=.13, n=9, mat="PAL_LeafBush", w=.05):
    """Kraeuterbund, kopfueber an einem Nagel (Punkt p)."""
    p = V(p); c = p - UP * .022; tube(mb, [p, c], .002, "PAL_Rope", 4); turn(mb, [(.006, -.012), (.010, -.006), (.010, .004), (.005, .010)], "PAL_Rope", at(c), 8)
    for k in range(n): a = -.75 + 1.5 * k / (n - 1); q = c - UP * .008; o = -.018 * (k % 3); mb.strip([q, q + V((math.sin(a) * L * .35, o * .5, -L * .45)), q + V((math.sin(a) * L * .62, o, -L * (1 - .25 * abs(a))))], (1, .3 * math.sin(k * 2), 0), w, k % 4, mat, (.65, 1.1), (0, -1, .3))

def fold(mb, M, w, d, t, mats, n=3):
    """Gefaltete Tuecher oder Decken als Stapel."""
    for k in range(n): K.softbox(mb, (w - .008 * (k % 2), d - .006 * (k % 2), t), mats[k % len(mats)], M @ at((0, 0, t / 2 + k * t * .97), rz((-3, 2, -1)[k % 3])), t * .42, 2, .002)


# ---------------------------------------------------------------------------------------------------------------- Tisch und Hocker
def table_long(name="SM_Furn_table_long"):
    """Esstisch: dicke Bohlen mit Hirnleisten und eingelassenem Schwalbenschwanz ueber einem Riss, geschweifte Wangen auf Kufen, Zugbalken mit Keilen, gewebter
    Laeufer bis ueber die Schmalseiten; gedeckt fuer zwei: Brot mit Messer, Krug mit Wiesenblumen, Kerze, Teller, Aepfel."""
    mb = MeshBuilder(); rng = random.Random(61); K.paint("#6A7F63", "#EFE6CF"); top = .76; th = .052; L = 1.74; zl = top - th; xe = .60
    for s in (-1, 1):
        mb.box((.095, .74, .065), loc=(s * xe, 0, .0525), mat="PAINT_A", bevel=.008); mb.box((.085, .72, .060), loc=(s * xe, 0, zl - .030), mat="PAINT_A", bevel=.008)
        for q in (-1, 1): bit(mb, (.105, .13, .020), (s * xe, q * .300, .010), DARK); stud(mb, (s * xe, q * .30, .085), UP, .009, .004, IRON)
        half = [(.215, .085), (.200, .16), (.125, .23), (.105, .32), (.120, .42), (.185, .52), (.255, .60), (.270, zl - .060)]; pts = half + [(-y, z) for y, z in half[::-1]]      # Wange, geschweift
        slab(mb, pts, .050, "PAINT_A", Matrix(((0, 0, 1, s * xe - .025), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))), .005)
        mb.box((.018, .20, .15), loc=(s * (xe + .034), 0, .32), mat="PAINT_B", bevel=.004)                                                                     # Zapfenschild
        for q in (-1, 1): stud(mb, (s * (xe + .043), q * .078, .32), (s, 0, 0), .007, .004, IRON)
        mb.box((.034, .050, .19), loc=(s * (xe + .090), .001, .325), mat=DARK, bevel=.004, rot=ry(s * 4))                                                        # Keil
    mb.box((2 * xe + .27, .036, .10), loc=(0, 0, .32), mat=FRESH, bevel=.006)
    for s in (-1, 1): mb.beam((s * .30, 0, .366), (s * (xe - .03), 0, zl - .075), .034, .045, mat="PAINT_A", bevel=.005, up=(0, 1, 0))
    F.top_boards(mb, L, .90, top, th, 5, rng, FRESH, bevel=.006)
    slab(mb, [(-.045, -.026), (0, -.010), (.045, -.026), (.045, .026), (0, .010), (-.045, .026)], .004, DARK, at((.50, .275, top - .003), rz(90)))               # Schwalbenschwanz quer zur Fuge
    for x, y, a, l in ((-.60, -.335, 12, .06), (-.55, -.32, -8, .045), (.70, -.34, 30, .05)): bit(mb, (l, .0022, .0012), (x, y, top + .0002), DARK, rz(a))       # Messerspuren
    st = [(.8935, .535), (.8915, .60), (.8895, .67), (.888, .725), (.884, .757), (.868, .7685), (.845, .7655)]                                               # Laeufer, faellt an beiden Enden ueber die Kante
    P = [(-x, z) for x, z in st] + [(-.80 + .1 * 4 / 3 * k, .7650) for k in range(13)] + st[::-1]; nu = len(P) - 1
    def run(u, v):
        i = round(u * nu); x, z = P[i]; low = max(0, .76 - z) / .22; y = (v - .5) * (.350 - .015 * low); f = math.sin(v * 9 + (1 if x > 0 else 3)); return x + math.copysign(.0045 * low * f, x), y + .004 * math.sin(x * 7), z + (.0012 * (1 + math.sin(x * 23 + v * 5)) if abs(x) < .81 else 0) + low * .010 * f * (abs(z - .535) < .01)
    sheet(mb, run, nu, 8, .006, "PAL_WoolCream", lambda i, j: "PAL_WoolRed" if j in (0, 7) or i in (2, nu - 3) else "PAL_WoolBlue" if i in (4, nu - 5) or (j in (3, 4) and i % 4 == 1 and 6 < i < nu - 6) else "PAL_WoolOchre" if j in (2, 5) and i % 4 == 3 and 6 < i < nu - 6 else None)
    for s in (-1, 1):
        for k in range(11): p = V(run(0 if s < 0 else 1, .04 + .92 * k / 10)); tube(mb, [p + UP * .004, p + V((-s * .001, .002, -.018)), p + V((-s * .002, -.002, -.043))], [.0040, .0032, .0052], "PAL_WoolCream", 3)
    zr = .7705
    M = at((-.36, -.015, zr), rz(-7)); pts = [(-.20, -.10), (.19, -.105), (.20, -.09), (.20, .09), (.19, .105), (-.20, .10), (-.215, .035), (-.275, .030), (-.29, .012), (-.29, -.012), (-.275, -.030), (-.215, -.035)]      # Brot auf dem Brett
    slab(mb, pts, .022, DARK, M, .005); loaf(mb, M @ at((-.065, .012, .022), rz(6)), .215, .125, .098); slice_(mb, M @ at((.108, .022, .0222), rz(80))); slice_(mb, M @ at((.128, -.030, .0365), rz(66) @ rx(5) @ ry(-12))); knife(mb, M @ at((-.02, -.083, .022), rz(-86)), .25, RED, .022)
    for k in range(7): a = 2.4 * k; mb.lump(.0035, (1, 1, .8), M @ V((.17 + .012 * math.cos(a), .06 + .020 * math.sin(a * 1.3), .0235)), "PAL_Crust", 0, .2, rng)
    jug(mb, (.06, .03, zr), .068, .165, "PAL_EnamelBlue", "PAL_Enamel", 150, 15); bunch(mb, rng, (.06, .03, zr + .13), .150, 11, .115, ("PAL_FlowerWhite", "PAL_FlowerYellow", "PAL_FlowerWhite", "PAL_SignalRed", "PAL_FlowerViolet"))
    blossom(mb, (.175, -.055, zr + .0005), (0, .1, 1), .022, "PAL_FlowerWhite")                                                                                    # ein Bluetenkopf ist abgefallen
    candle(mb, (.30, -.01, zr), .019, .085)
    turn(mb, [(0, 0), (.055, 0), (.060, .008), (.098, .040), (.112, .058), (.110, .064), (.102, .060), (.085, .036), (.05, .016), (0, .014)], RED, at((.56, .0, zr)), 16)        # Holzschale mit Aepfeln
    for x, y, z, m in ((-.036, -.026, .050, "PAL_SignalRed"), (.040, -.014, .050, "PAL_MushroomCap"), (-.002, .040, .050, "PAL_LeafBirch"), (.004, .002, .098, "PAL_SignalRed")):
        c = V((.56 + x, y, zr + z)); turn(mb, [(0, -.029), (.020, -.028), (.034, -.002), (.022, .026), (0, .019)], m, at(c, rx(12) @ ry(x * 300)), 10, sharp=None); tube(mb, [c + UP * .016, c + V((.004, 0, .040))], .0018, DARK, 4)
    for px, py, a, m in ((-.10, -.305, 0, "PAL_EnamelBlue"), (.30, .305, 180, "PAL_EnamelRed")):                                                                    # zwei Gedecke
        R = rz(a); M = at((px, py, top), R); plate(mb, (px, py, top + .0003), .112, "PAL_Enamel", m, segs=14); fork(mb, M @ at((-.150, -.005, .0003), rz(3))); knife(mb, M @ at((.150, .005, 0), rz(-2)), .19, DARK, .015)
        sheet(mb, lambda u, v: M @ V((-.205 + (u - .5) * .062 + .003 * math.sin(v * 6), (v - .5) * .17, .004 + .0022 * math.sin(u * 5 + v * 4))), 3, 5, .004, "PAL_WoolRed" if a else "PAL_WoolBlue", lambda i, j: "PAL_WoolCream" if j in (0, 4) else None)
    slice_(mb, at((-.115, -.300, top + .006), rz(25)), .085, .066, .012); mug(mb, (.105, -.245, top), "PAL_Enamel", "PAL_EnamelBlue", -40); mug(mb, (.115, .300, top), "PAL_Enamel", "PAL_EnamelRed", 140)
    return _fit(mb.build_object(name), "table_long")


def stool(name="SM_Furn_stool"):
    """Melkschemel: runder Sitz aus drei Bohlen mit Gratleiste, drei gespreizte Beine mit durchgestemmten Zapfen und farbig getauchten Fuessen, Sprossen,
    gehaekeltes Kissen in Rot und Creme mit Muschelkante und Bindebaendern, Lederschlaufe zum Aufhaengen. Sitzhoehe 0.44 m."""
    mb = MeshBuilder(); rng = random.Random(62); K.paint("#A5543C", "#EFE6CF"); R = .178; zs = .362; t = .040; n = 3
    for i in range(n):
        y0, y1 = -R + i * 2 * R / n + .0025, -R + (i + 1) * 2 * R / n - .0025; f = lambda y: math.sqrt(max(R * R - y * y, 1e-4)); m = 7; ys = [y0 + (y1 - y0) * k / m for k in range(m + 1)]
        slab(mb, [(f(y), y) for y in ys] + [(-f(y), y) for y in ys[::-1]], t, FRESH, at((0, 0, zs)), .005)
    mb.box((.050, .29, .022), loc=(0, 0, zs - .010), mat=DARK, bevel=.004)
    feet = [polar(math.radians(a), 1) for a in (-90, 30, 150)]
    for d in feet:
        p0, p1 = d * .185, d * .105 + UP * (zs + .006); q = lambda s: p0.lerp(p1, s); R0 = (p1 - p0).to_track_quat("Z", "Y").to_matrix(); ln = (p1 - p0).length
        turn(mb, [(.0155, 0), (.019, .006), (.0215, .10), (.0215, .102, FRESH), (.0245, .17), (.0215, .235), (.0245, .243), (.0215, .251), (.0195, .30), (.0165, ln)], "PAINT_A", at(p0, R0), 12)
    for i, z in enumerate((.15, .175, .20)):
        a, b = feet[i], feet[(i + 1) % 3]; rr = .185 - .080 * z / (zs + .006); cyl(mb, a * rr + UP * z, b * rr + UP * (z + .004), .0095, None, FRESH, 8)
    zt = zs + t; cols = ("PAL_WoolCream", "PAL_WoolRed", "PAL_WoolRed", "PAL_WoolCream", "PAL_WoolRed", "PAL_WoolCream", "PAL_WoolCream", "PAL_WoolRed"); prof = [(.155, zt - .001), (.181, zt + .010)]    # Haekelkissen: Runden als Wuelste
    for i, c in enumerate(cols): r1 = .186 - i * .0218; z = zt + .014 + .032 * math.sin(min(1, (i + .6) / 5.5) * math.pi / 2); prof += [(r1, z, c), (r1 - .010, z + .006)]
    turn(mb, prof + [(.016, zt + .047), (0, zt + .044)], cols[0], None, 28, sharp=None, wob=.008, rng=rng); turn(mb, [(.004, zt + .040), (.013, zt + .046), (.012, zt + .052), (0, zt + .053)], "PAL_Leather", None, 9)
    for k in range(22):                                                         # Muschelkante, haengt ueber den Sitzrand
        a = TAU * k / 22; M = at(polar(a, .1745, zt + .010), rz(math.degrees(a) - 90)); sheet(mb, lambda u, v: M @ V(((u - .5) * .051 * math.cos(v * 1.25), .010 + .012 * math.sin(v * 1.6), .004 - .030 * v)), 2, 2, .0050, "PAL_WoolCream" if k % 2 else "PAL_WoolRed")
    for d in feet[1:]:                                                          # Bindebaender um die Beine
        s = V((-d.y, d.x, 0)); K.ring(mb, [(.0220, -.006), (.0255, -.004), (.0255, .004), (.0220, .006)], "PAL_WoolRed", at(d * .1185 + UP * (zs - .060)), 10)
        for g in (-1, 1): tube(mb, [d * .143 + UP * (zs - .060), d * .150 + s * g * .012 + UP * (zs - .078), d * .150 + s * g * .017 + UP * (zs - .108)], [.0035, .003, .0045], "PAL_WoolRed", 4)
    a = math.radians(-35); d = polar(a); s = V((-d.y, d.x, 0)); c = d * (R + .001) + UP * (zs + .012)              # Lederschlaufe am Sitzrand
    tube(mb, [c - s * .010, c - s * .015 + d * .005 - UP * .040, c - s * .008 + d * .006 - UP * .080, c + s * .008 + d * .006 - UP * .080, c + s * .015 + d * .005 - UP * .040, c + s * .010], .0045, "PAL_Leather", 5, flat=.5, side=d); stud(mb, c - UP * .001, d, .012, .007, BRASS, 8)
    return _fit(mb.build_object(name), "stool")


# ---------------------------------------------------------------------------------------------------------------- Regal und Schraenke
def _wood_box(mb, rng, c, w, d, h, label=True):
    """Holzkistchen mit Leisten, Griffloch-Seil und Etikett; Standflaeche c. Rueckgabe: Oberkante des Bodens."""
    x, y, z = c; n = 2; bh = (h - .004) / n
    for i in range(n):
        for s in (-1, 1): plank(mb, (w, .010, bh - .002), (x, y + s * (d / 2 - .005), z + bh * (i + .5)), FRESH if (i + s) % 3 else OLD, rng, bevel=.002 if s < 0 else 0, wild=.4); bit(mb, (.010, d - .021, bh - .002), (x + s * (w / 2 - .005), y, z + bh * (i + .5)), FRESH)
    bit(mb, (w - .018, d - .018, .010), (x, y, z + .0045), OLD)
    for s in (-1, 1): bit(mb, (.020, .005, h - .006), (x + s * (w / 2 - .022), y - d / 2 - .0025, z + h / 2), DARK)
    if label: bit(mb, (.070, .002, .036), (x, y - d / 2 - .001, z + h * .73), "PAL_Paper"); [bit(mb, (q, .001, .003), (x, y - d / 2 - .0025, z + h * .73 + o), DARK) for q, o in ((.05, .006), (.036, -.006))]
    tube(mb, spline([(x - .040, y - d / 2 - .004, z + h * .42), (x - .030, y - d / 2 - .010, z + h * .26), (x + .030, y - d / 2 - .010, z + h * .26), (x + .040, y - d / 2 - .004, z + h * .42)], 2), .004, "PAL_Rope", 4)
    return z + .010

def small_radio(mb, c, w=.25, h=.155, d=.115):
    """Kleines Holzradio: Stoffbespannung mit Leisten, Skala, zwei Knoepfe, Ledergriff, ausgezogene Antenne."""
    x, y, z = c; f = y - d / 2; mb.box((w, d, h), loc=(x, y, z + .006 + h / 2), mat=RED, bevel=.007); [bit(mb, (.024, .08, .008), (x + s * (w / 2 - .03), y, z + .004), IRON) for s in (-1, 1)]
    bit(mb, (w * .50, .003, h * .74), (x - w * .19, f - .0005, z + .006 + h / 2), "PAL_WoolOchre"); [bit(mb, (.007, .006, h * .78), (x - w * .19 + (k - 1.5) * w * .115, f - .003, z + .006 + h / 2), DARK) for k in range(4)]
    bit(mb, (w * .34, .004, h * .30), (x + w * .27, f - .001, z + h * .74), BRASS); bit(mb, (w * .30, .003, h * .22), (x + w * .27, f - .003, z + h * .74), "PAL_LampWarm"); [bit(mb, (.0014, .001, .010), (x + w * (.15 + .048 * k), f - .005, z + h * .77), IRON) for k in range(6)]; bit(mb, (.0022, .001, h * .19), (x + w * .30, f - .0052, z + h * .74), "PAL_SignalRed")
    for k in (0, 1): knob(mb, (x + w * (.17 + .20 * k), f + .001, z + h * .33), .012, "PAL_CrateStencil", 8)
    tube(mb, spline([(x - w * .30, y, z + h + .004), (x - w * .26, y, z + h + .024), (x + w * .26, y, z + h + .024), (x + w * .30, y, z + h + .004)], 2), .006, "PAL_Leather", 4, flat=.5, side=(0, 1, 0))

def trailing(mb, c, r, lens, a0=-2.9, a1=-.2, w=.062, mat="PAL_LeafBush", back=.0, up=.05):
    """Haengepflanze: Ranken steigen ueber den Topfrand (Radius r) und fallen vorn und seitlich herunter; Laub obenauf."""
    c = V(c); n = len(lens)
    for k, L in enumerate(lens):
        a = a0 + (a1 - a0) * k / (n - 1); o = polar(a) * r; mb.strip([c, c + o * .7 + UP * up, c + o * 1.15 + UP * .004, c + o * 1.28 - UP * L * .5, c + o * 1.22 - UP * L], polar(a + 1.57), w, k % 4, mat, (.65, 1.18), (o.normalized() + UP * .5).normalized(), fold=.1)
    for k in range(9): a = 2.4 * k; d = polar(a); mb.strip([c, c + d * r * .5 + UP * up * 1.1, c + d * r * (.9 + .15 * (k % 2)) + UP * up * (1.6 - .5 * (k % 3))], (-d.y, d.x, 0), w * 1.05, k % 4, mat, (.6, 1.25), (d * .5 + UP).normalized(), fold=.12)

def flowerpot(mb, c, r=.06, h=.095, mat="PAL_Terracotta", segs=16):
    turn(mb, [(0, 0), (r * .70, 0), (r * .92, h * .78), (r * 1.02, h * .80), (r * 1.04, h * .98), (r * .98, h), (r * .88, h * .98), (r * .86, h * .86, "PAL_Dirt"), (0, h * .88)], mat, at(c), segs)

def bookshelf(name="SM_Furn_bookshelf"):
    """Buecherregal: Wangen mit geschweiftem Kopf, Rueckwand aus Brettern, vier Boeden mit Nutleisten, Sockel und Kranz; Buchreihen, Kistchen, Globus, Radio, Bild,
    Lesezeichen, ein offen liegen gelassenes Buch, oben Haengepflanze und Hutschachtel."""
    w, d, h = SIZE["bookshelf"]; mb = MeshBuilder(); rng = random.Random(63); K.paint("#4F6B62", "#D9C79A"); yb = d / 2; H = 1.640; xi = w / 2 - .036; B = [.105, .455, .790, 1.085, 1.360]
    for s in (-1, 1):
        pts = [(.010, 0), (.300, 0), (.312, .012), (.312, H - .16), (.285, H - .10), (.300, H - .045), (.300, H), (.010, H)]                                       # Wange im Profil
        slab(mb, pts, .024, "PAINT_A", Matrix(((0, 0, 1, s * (w / 2 - .024) - .012), (-1, 0, 0, yb), (0, 1, 0, 0), (0, 0, 0, 1))), .003)
        for a, b in zip([.06] + [z + .01 for z in B[1:]], B[1:] + [H]): bit(mb, (.004, .20, b - a - .075), (s * (w / 2 - .0105), yb - .155, (a + b) / 2 + .01), "PAINT_B")   # Fuellungen aussen
    n = 7
    for i in range(n): bw = 2 * xi / n; plank(mb, (bw - .0015, .012, H - .03), (-xi + bw * (i + .5), yb - .008, H / 2 + .005), OLD if i in (2, 5) else FRESH, rng, bevel=0, wild=.3)
    for k, z in enumerate(B): plank(mb, (2 * xi, .277, .022), (0, yb - .0135 - .1380, z - .011), FRESH, None, bevel=0); plank(mb, (2 * xi, .016, .030), (0, yb - .299, z - .013), "PAINT_A", None, bevel=0)
    bit(mb, (2 * xi, .018, .078), (0, yb - .290, .042), "PAINT_A"); plank(mb, (w - .016, .016, .060), (0, yb - .3205, .032), "PAINT_B", None, bevel=.004)
    plank(mb, (w, .335, .024), (0, yb - .1675, H + .012), "PAINT_A", None, bevel=.006); plank(mb, (w - .03, .020, .048), (0, yb - .318, H - .024), "PAINT_B", None, bevel=.005)
    for k in range(11): bit(mb, (.032, .010, .018), (-.405 + k * .081, yb - .331, H - .018), "PAINT_A")                                                             # Zahnschnitt am Kranz
    yf = yb - .262
    z = B[0]; zb = _wood_box(mb, rng, (-.245, yb - .165, z), .33, .235, .205)                                                                                      # unten: Kistchen mit Wolle, grosse Atlanten
    for x, y, r, m in ((-.345, -.02, .056, "PAL_WoolRed"), (-.240, .034, .060, "PAL_WoolOchre"), (-.140, -.02, .054, "PAL_WoolBlue"), (-.243, -.064, .040, "PAL_WoolCream")):
        p = V((x, yb - .165 + y, z + .158)); K.ball(mb, p, r, m, 9, 6); [tube(mb, [p + (rz(40 * q) @ rx(62 + 22 * q)) @ polar(TAU * k / 9, r * 1.03) for k in range(9)], .0036, m, 3, closed=True) for q in range(1)]
    cyl(mb, (-.255, yb - .15, z + .17), (-.190, yb - .11, z + .305), .0032, None, FRESH, 6); cyl(mb, (-.225, yb - .15, z + .17), (-.285, yb - .10, z + .300), .0032, None, FRESH, 6)
    books(mb, -.060, .190, yf - .010, z, rng, (.255, .305), (.19, .225), ("PAL_Leather", "PAL_WoolBlue", "PAL_CrateOlive", "PAL_WoolRed"))
    pile(mb, (.304, yb - .15, z), ((.034, "PAL_WoolGreen", 3), (.034, "PAL_Leather", -4), (.034, "PAL_WoolBlue", 6)), .145, .205)
    z = B[1]; books(mb, -.408, .010, yf, z, rng, (.20, .285), (.13, .18))                                                                                       # zweites Fach: Reihe, Globus, Tasse
    globe(mb, (.165, yb - .155, z), .083); mug(mb, (.335, yb - .205, z), "PAL_EnamelGreen", "PAL_Enamel", -30)
    for k in range(2): K.book(mb, None, (.14, .22, .028), ("PAL_WoolRed", "PAL_WoolOchre")[k], M=at((.352 + k * .030, yb - .09, z), K.STAND) @ at((0, .11, 0)))
    z = B[2]; small_radio(mb, (-.250, yb - .165, z), .285, .165); books(mb, -.050, .412, yf, z, rng, (.17, .245), (.12, .165))   # drittes Fach
    z = B[3]; books(mb, -.408, -.115, yf, z, rng, (.18, .235), (.12, .16)); M = at((.030, yb - .120, z), rx(-9)); F.frame(mb, M @ at((0, 0, .110)), .185, .215, .022, .018, BRASS)     # viertes Fach
    cone(mb, at((.180, yb - .20, z)), .95); zo = pile(mb, (.312, yb - .15, z), ((.029, "PAL_CrateOlive", -5), (.029, "PAL_WoolRed", 4), (.029, "PAL_WoolCream", -2)), .13, .185)
    K.open_book(mb, (.312, yb - .155, zo), -8, .085, .13, "PAL_WoolBlue")
    z = B[4]; zb = _wood_box(mb, rng, (.245, yb - .165, z), .30, .22, .150); books(mb, -.408, .060, yf, z, rng, (.17, .235), (.12, .16))                             # fuenftes Fach: Kistchen mit Briefen
    for k in range(7): K.bit_m(mb, (.16 + .01 * (k % 3), .0025, .105 + .008 * (k % 2)), at((.235 + .006 * (k % 2), yb - .235 + k * .022, zb + .050), rx(-7)), ("PAL_Paper", "PAL_WoolCream", "PAL_Canvas")[k % 3])
    ribbon(mb, [(-.255, yf + .010, z + .02), (-.255, yf - .012, z + .012), (-.257, yf - .046, z - .004), (-.259, yf - .054, z - .030), (-.256, yf - .056, z - .075)], .012, "PAL_WoolRed", (1, 0, 0), .002)       # Lesezeichen
    zt = H + .024; c = (-.255, yb - .165, zt); turn(mb, [(0, 0), (.075, 0), (.086, .010), (.082, .012), (.070, .004), (0, .004)], "PAL_Terracotta", at(c), 14); flowerpot(mb, (c[0], c[1], zt + .004), .070, .112, "PAL_EnamelBlue", 14)
    trailing(mb, (c[0], c[1], zt + .098), .090, (.20, .34, .50, .30, .58, .42, .26, .46, .22), -2.7, -.45, .075, up=.075)
    M = at((.215, yb - .170, zt), rz(7)); turn(mb, [(0, 0), (.128, 0), (.131, .004), (.131, .098), (.128, .100)], "PAL_WoolCream", M, 18); turn(mb, [(.133, .082), (.137, .085), (.137, .097, "PAL_WoolOchre"), (.137, .113, "PAL_WoolBlue"), (.137, .122), (.132, .128), (0, .130)], "PAL_WoolBlue", M, 18)      # Hutschachtel mit Band
    for s in (-1, 1): tube(mb, spline([M @ V((0, 0, .134)), M @ V((s * .030, .008, .150)), M @ V((s * .052, .0, .140)), M @ V((s * .030, -.010, .133)), M @ V((0, 0, .134))], 2), .005, "PAL_WoolOchre", 4, flat=.45, side=(0, 1, 0)); tube(mb, [M @ V((0, 0, .134)), M @ V((s * .030, -.040, .134)), M @ V((s * .038, -.075, .133))], .005, "PAL_WoolOchre", 4, flat=.45, side=(0, 1, 0))
    return _fit(mb.build_object(name), "bookshelf")


def _tulip(mb, M, s=1.0, deep=.0):
    """Bauernmalerei (lokal XZ, Front -Y): Vase mit Herz, drei Tulpen, Blaetter, Tupfen; Hoehe rund 0.40 s."""
    P = lambda pts, k, m: slab(mb, [(x * s, y * s) for x, y in pts], .0008, m, M @ at((0, -.0006 * k, 0), FRONT)); red, blue, gold, leaf = "PAL_MushroomCap", "PAL_EnamelBlue", "PAL_FlowerYellow", "PAL_Leaf"
    P([(-.003, -.10), (.003, -.10), (.003, .11), (-.003, .11)], 0, leaf)
    for q in (-1, 1):
        P([(q * x, y) for x, y in ((0, -.10), (.008, -.10), (.050, -.03), (.074, .035), (.068, .037), (.044, -.025))][::q], 0, leaf); P(ell(q * .050, -.082, .040, .013, q * 32), 1, leaf); P(ell(q * .030, .030, .034, .011, q * 58), 1, leaf)
        P([(q * .070 + x, .035 + y) for x, y in ((-.010, 0), (.010, 0), (.024, .022), (.022, .058), (.008, .036), (0, .062), (-.008, .036), (-.022, .058), (-.024, .022))], 1, blue); P(ell(q * .070, .050, .007, .012), 2, gold)
        for x, y in ((.105, .000), (.098, -.050), (.032, .118)): P(ell(q * x, y, .007, .007, 0, 8), 0, gold)
    P([(-.012, .10), (.012, .10), (.031, .128), (.028, .172), (.011, .146), (0, .180), (-.011, .146), (-.028, .172), (-.031, .128)], 1, red); P(ell(0, .122, .009, .015), 2, gold)
    P([(-.028, -.185), (.028, -.185), (.048, -.140), (.034, -.105), (.042, -.092), (-.042, -.092), (-.034, -.105), (-.048, -.140)], 2, blue)
    P([(0, -.172), (.021, -.144), (.020, -.129), (.010, -.123), (0, -.131), (-.010, -.123), (-.020, -.129), (-.021, -.144)], 3, red)

def _wardrobe_door(mb, M, s, w, h):
    """Tuer im Rahmen M (Bandkante x 0, Blatt nach -s X, Mitte in z): Rahmen, zwei bemalte Fuellungen, Baender."""
    X = lambda x: -s * x; f = .062; mid = -h * .16
    for x in (f / 2, w - f / 2): bx(mb, M, (f, .022, h), (X(x), -.011, 0), "PAINT_A", .004)
    for z, t in ((h / 2 - f / 2, f), (mid, f), (-h / 2 + f * .6, f * 1.2)): bx(mb, M, (w - 2 * f, .020, t), (X(w / 2), -.010, z), "PAINT_A", .003)
    for z0, z1, big in ((mid + f / 2, h / 2 - f, True), (-h / 2 + f * 1.2, mid - f / 2, False)):
        W, H, zc = w - 2 * f, z1 - z0, (z0 + z1) / 2; bx(mb, M, (W, .008, H), (X(w / 2), -.006, zc), "PAINT_B", 0)
        for q in (-1, 1): bx(mb, M, (.012, .010, H), (X(w / 2) + q * (W / 2 - .006), -.015, zc), "PAINT_B", .003); bx(mb, M, (W - .024, .010, .012), (X(w / 2), -.015, zc + q * (H / 2 - .006)), "PAINT_B", .003)
        a, b = W / 2 - .030, H / 2 - .030; pts = [(-a, -b), (a, -b), (a, b - (.05 if big else 0))] + ([(a * math.cos(t), b - .05 + .05 * math.sin(t)) for t in [math.pi * k / 8 for k in range(1, 8)]] if big else [(a, b), (-a, b)][1:]) + ([(-a, b - .05)] if big else [])
        slab(mb, pts, .007, "PAINT_B", M @ at((X(w / 2), -.010, zc), FRONT), .003); D = M @ at((X(w / 2), -.0172, zc))
        if big: _tulip(mb, D @ at((0, 0, .005)), 1.18)
        else:
            P = lambda q, k, m: slab(mb, q, .0008, m, D @ at((0, -.0006 * k, 0), FRONT)); P([(0, -.075), (.075, .012), (.072, .050), (.040, .070), (0, .040), (-.040, .070), (-.072, .050), (-.075, .012)], 0, "PAL_MushroomCap"); P([(0, -.045), (.046, .014), (.043, .036), (.024, .046), (0, .022), (-.024, .046), (-.043, .036), (-.046, .014)], 1, "PAL_FlowerYellow")
            for q in (-1, 1): P(ell(q * .068, -.065, .036, .011, q * 50), 0, "PAL_Leaf"); P(ell(q * .022, -.100, .032, .010, q * 25), 0, "PAL_Leaf")
    for z in (-h * .36, h * .02, h * .38):                                      # Bandhaken
        slab(mb, [(X(-.012), -.011), (X(.040), -.011), (X(.072), 0), (X(.040), .011), (X(-.012), .011)][::-s], .003, IRON, M @ at((0, -.022, z), FRONT)); cyl(mb, M @ V((X(-.004), -.024, z - .020)), M @ V((X(-.004), -.024, z + .020)), .006, None, IRON, 8); [stud(mb, M @ V((X(q), -.025, z)), M.to_3x3() @ V((0, -1, 0)), .0045, .002, GREY) for q in (.030,)]

def suitcase(mb, M, w=.56, d=.36, h=.16):
    """Alter Lederkoffer, flach liegend: Schale und Deckel, Ecken, Riemen mit Schnallen, Griff und Schloesser nach -Y, Aufkleber."""
    bx(mb, M, (w, d, h * .60), (0, 0, h * .30), "PAL_Leather", .008); bx(mb, M, (w + .004, d + .004, h * .385), (0, 0, h * .8075), "PAL_Leather", .008); bx(mb, M, (w - .008, d - .008, .006), (0, 0, h * .607), BRASS, 0)
    for sx in (-1, 1):
        for sy in (-1, 1): [bx(mb, M, (.046, .046, h * .16), (sx * (w / 2 - .020), sy * (d / 2 - .020), z), "PAL_LeatherDark", 0) for z in (h * .09, h * .925)]
        x = sx * w * .27; y = d / 2 + .0045; q = [(x, y, .02), (x, y, h * .97), (x, y - .010, h + .0035), (x, -y + .010, h + .0035), (x, -y, h * .97), (x, -y, .02)]; ribbon(mb, [M @ V(p) for p in q], .028, "PAL_LeatherDark", M.to_3x3() @ V((1, 0, 0)), .004)
        tube(mb, [M @ V((x + a * .020, -y - .004, h * .50 + b * .016)) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))], .0026, BRASS, 5, closed=True); bx(mb, M, (.034, .005, .030), (sx * w * .12, -d / 2 - .004, h * .61), BRASS, .001)
    tube(mb, spline([M @ V(p) for p in ((-.052, -d / 2 - .002, h * .42), (-.046, -d / 2 - .020, h * .36), (.046, -d / 2 - .020, h * .36), (.052, -d / 2 - .002, h * .42))], 3), .0065, "PAL_LeatherDark", 6)
    for x, y, a, m, m2 in ((-.10, -.05, 12, "PAL_EnamelBlue", "PAL_Paper"), (.03, .07, -20, "PAL_FlowerYellow", "PAL_WoolRed")): D = M @ at((x, y, h), rz(a)); K.bit_m(mb, (.085, .060, .0012), D @ at((0, 0, .0005)), m2); slab(mb, [(-.036, -.022), (.036, -.022), (.018, .012), (.006, .000), (-.012, .022)], .0008, m, D @ at((0, 0, .0010)))

def straw_hat(mb, M, r=.155):
    turn(mb, [(r * .50, 0), (r * .85, .001), (r, .008), (r * 1.005, .012), (r * .86, .007), (r * .53, .008, "PAL_WoolRed"), (r * .52, .028, "PAL_Rope"), (r * .49, .056), (r * .40, .068), (r * .18, .066), (0, .063)], "PAL_Rope", M, 18, sharp=50, squash=(1, .93))

def wardrobe(name="SM_Furn_wardrobe"):
    """Bauernschrank: Pfosten, Fuellungen an den Seiten, Sockel auf Kugelfuessen, Kranz; zwei Tueren mit Bauernmalerei, die rechte steht einen Spalt offen und
    klemmt einen Schal ein; unten Schublade; obendrauf Lederkoffer und Strohhut."""
    mb = MeshBuilder(); rng = random.Random(64); K.paint("#3F6F72", "#E8DCB8"); yF, yb = -.203, .270; yc = (yF + yb) / 2; dp = yb - yF; zt = 1.640; xw = .470
    for sx in (-1, 1):
        for y in (yF + .035, yb - .035): turn(mb, [(.018, 0), (.040, .020), (.040, .042), (.022, .062), (.030, .070), (.030, .086)], DARK, at((sx * (xw - .045), y, 0)), 13 if y < 0 else 8)
        for y in (yF + .025, yb - .025): mb.box((.050, .050, zt - .13), loc=(sx * (xw - .025), y, .13 + (zt - .13) / 2), mat="PAINT_A", bevel=.007)
        for z0, z1 in ((.155, .575), (.625, 1.095), (1.145, zt - .035)):                                                                                          # Seite: Rahmen mit Fuellungen
            bit(mb, (.012, dp - .098, z1 - z0 + .004), (sx * (xw - .022), yc, (z0 + z1) / 2), "PAINT_B"); mb.box((.012, dp - .17, z1 - z0 - .07), loc=(sx * (xw - .014), yc, (z0 + z1) / 2), mat="PAINT_B", bevel=.005)
        for z, t in ((.143, .030), (.600, .050), (1.120, .050), (zt - .0185, .037)): bit(mb, (.030, dp - .098, t), (sx * (xw - .020), yc, z), "PAINT_A")
    for i in range(6): bw = (2 * xw - .10) / 6; plank(mb, (bw - .004, .012, zt - .14), (-xw + .05 + bw * (i + .5), yb - .014, .135 + (zt - .14) / 2), OLD if i % 2 else FRESH, rng, bevel=0, wild=.3)
    for z in (.137, .352, zt - .012): bit(mb, (2 * xw - .062, dp - .032, .018), (0, yc - .004, z), OLD)
    mb.box((2 * xw + .026, .030, .052), loc=(0, yF - .002, .108), mat="PAINT_B", bevel=.006); [mb.box((.030, dp - .018, .052), loc=(s * (xw - .002), yc + .014, .108), mat="PAINT_B", bevel=.006) for s in (-1, 1)]
    bit(mb, (2 * xw - .102, .030, .026), (0, yF + .016, .354), "PAINT_A")
    bit(mb, (2 * xw - .098, .008, .200), (0, yF + .016, .240), OLD)
    plank(mb, (2 * xw - .108, .016, .190), (0, yF + .004, .240), "PAINT_A", None, bevel=.004); plank(mb, (2 * xw - .175, .008, .130), (0, yF - .007, .240), "PAINT_B", None, bevel=.003)      # Schublade
    for s in (-1, 1): slab(mb, ell(s * .24, 0, .040, .016, 0, 12), .003, BRASS, at((0, yF - .011, .245), FRONT)); K.handle(mb, (s * .24 - .028, yF - .013, .248), (s * .24 + .028, yF - .013, .248), (0, -.018, -.008), .0038, BRASS, False)
    _P = lambda pts, k, m: slab(mb, pts, .0008, m, at((0, yF - .0112 - .0006 * k, .240), FRONT))
    for q in (-1, 1): _P(ell(q * .052, -.006, .040, .012, q * 14), 0, "PAL_Leaf"); _P(ell(q * .100, .012, .010, .010, 0, 8), 0, "PAL_FlowerYellow")
    _P([(math.cos(a) * (.032 if k % 2 else .019), math.sin(a) * (.032 if k % 2 else .019)) for k, a in enumerate([TAU * k / 12 for k in range(12)])], 1, "PAL_MushroomCap"); _P(ell(0, 0, .011, .011, 0, 8), 2, "PAL_FlowerYellow")
    hd = zt - .037 - .372; zc = .371 + hd / 2; wd = .4165
    for s, a in ((-1, 0), (1, 6.0)): _wardrobe_door(mb, at((s * (xw - .052), yF + .012, zc), rz(a)), s, wd, hd)
    bit(mb, (2 * xw - .102, .024, .034), (0, yF + .014, zt - .017), "PAINT_A")
    zs = 1.02
    prof = [(yF + .060, zs + .02), (yF + .010, zs + .015), (yF - .034, zs), (yF - .052, zs - .03), (yF - .056, zs - .10), (yF - .054, zs - .17), (yF - .057, zs - .24), (yF - .055, zs - .31)]        # Schal im Tuerspalt
    sheet(mb, lambda u, v: (lambda p, w: (-.014 + (u - .5) * w + .005 * math.sin(v * 5), p[0] - .003 * math.sin(u * 8 + v * 4), p[1] + .010 * (u - .5)))(prof[round(v * 7)], .026 + .062 * min(1, max(0, v - .28) * 3)), 4, 7, .006, "PAL_WoolRed", lambda i, j: "PAL_WoolCream" if j in (4, 6) else None)
    for k in range(6): x = -.050 + k * .0140; tube(mb, [(x, prof[-1][0], zs - .308 - .001 * k), (x, prof[-1][0] - .002, zs - .345)], [.0035, .0045], "PAL_WoolCream", 4)
    M = at((-.030, yF - .0105, zc - .02)); slab(mb, ell(0, 0, .011, .022, 0, 10), .003, BRASS, M @ at((0, 0, 0), FRONT)); cyl(mb, M @ V((0, 0, 0)), M @ V((0, -.026, 0)), .003, None, IRON, 6); tube(mb, [M @ V((math.cos(a) * .011, -.031, math.sin(a) * .010 )) for a in [TAU * k / 8 for k in range(8)]], .0026, IRON, 4, closed=True)      # Schluessel mit Quaste
    tube(mb, [M @ V((0, -.032, -.010)), M @ V((.001, -.033, -.030))], .0016, "PAL_WoolOchre", 4); turn(mb, [(.010, -.046), (.0085, -.016), (.004, -.006), (.005, 0), (0, .004)], "PAL_WoolOchre", M @ at((.001, -.033, -.030)), 8)
    for z, t, o in ((zt + .011, .022, .006), (zt + .032, .020, .018), (zt + .055, .026, .030)): y0 = yF - o - .012 * (o > .02); mb.box((2 * (xw + min(o, .030)), yb + .005 - y0, t), loc=(0, (yb + .005 + y0) / 2, z), mat="PAINT_B" if o == .018 else "PAINT_A", bevel=.006)     # Kranz
    z = zt + .068; suitcase(mb, at((-.115, .035, z), rz(-5)), .58, .37, .155); straw_hat(mb, at((-.20, .045, z + .160), rz(20) @ rx(3)), .150)
    fold(mb, at((.335, .06, z), rz(4)), .25, .32, .050, ("PAL_WoolOchre", "PAL_WoolCream", "PAL_WoolGreen"), 3)
    return _fit(mb.build_object(name), "wardrobe")


def dresser(name="SM_Furn_dresser"):
    """Kommode mit vier Schubladen, die mittlere steht offen und laesst eine Wolldecke heraushaengen; auf der Platte Waschschuessel mit Krug, Handtuch, Seife,
    Haarbuerste, Kamm und ein Bild im Messingrahmen auf einem gehaekelten Deckchen."""
    mb = MeshBuilder(); rng = random.Random(65); K.paint("#8FA58C", "#EFE6CF"); w = .875; yF, yb = -.128, .212; yc = (yF + yb) / 2; dp = yb - yF; top = .85; zl = top - .028
    for sx in (-1, 1):
        for y in (yF + .024, yb - .024): mb.box((.044, .044, zl - .02), loc=(sx * (w / 2 - .022), y, .02 + (zl - .02) / 2), mat="PAINT_A", bevel=.006); turn(mb, [(.015, 0), (.021, .005), (.021, .021)], DARK, at((sx * (w / 2 - .022), y, 0)), 10)
        for i in range(3): z0 = .115 + i * (zl - .115) / 3; bh = (zl - .115) / 3; plank(mb, (.014, dp - .09, bh - .004), (sx * (w / 2 - .018), yc, z0 + bh / 2), "PAINT_A", rng, bevel=.003, wild=.2)
    pts = [(-w / 2 + .044, .175), (-w / 2 + .044, .075), (-w / 2 + .075, .080), (-w / 2 + .115, .118), (-.16, .122), (-.07, .100), (0, .092), (.07, .100), (.16, .122), (w / 2 - .115, .118), (w / 2 - .075, .080), (w / 2 - .044, .075), (w / 2 - .044, .175)]
    slab(mb, pts, .018, "PAINT_A", at((0, yF + .020, 0), FRONT), .003)                                                                      # geschweifter Sockel
    for i in range(4): bh = (zl - .10) / 4; plank(mb, (w - .084, .010, bh - .004), (0, yb - .010, .10 + bh * (i + .5)), OLD if i % 2 else FRESH, rng, bevel=.002, wild=.2)
    zr = [.185, .422, .640, zl - .012]; [bit(mb, (w - .088, .030, .018), (0, yF + .016, z), "PAINT_A") for z in zr[:3]]; bit(mb, (w - .088, .030, .016), (0, yF + .016, zl - .008), "PAINT_A"); bit(mb, (.024, .026, .160), (0, yF + .016, .728), "PAINT_A"); bit(mb, (w - .06, dp - .04, .010), (0, yc, .185), OLD); bit(mb, (w - .084, .008, .60), (0, yF + .042, .50), DARK); bit(mb, (w - .090, .008, .150), (0, yF + .014, .7275), OLD)
    y = yF + .010; W = w - .100
    for s in (-1, 1):                                                                                                                                                # oben zwei kleine
        drawer(mb, (s * (W / 4 + .007), y, .7275), W / 2 - .016, .148); slab(mb, ell(0, 0, .011, .015, 0, 10), .002, BRASS, at((s * (W / 4 + .007), y - .0205, .765), FRONT)); bit(mb, (.003, .001, .010), (s * (W / 4 + .007), y - .0228, .763), IRON)
    def big(z, h, out=0.0):
        drawer(mb, (0, y, z), W, h, out, .09, None); yy = y - out
        for s in (-1, 1): knob(mb, (s * W * .28, yy - .021, z), .015, BRASS, 12); slab(mb, ell(0, 0, .022, .022, 0, 12), .002, BRASS, at((s * W * .28, yy - .0205, z), FRONT))
    big(.304, .216); big(.5315, .198, .040); zo = .5315 + .099; yy = y - .040                                                                                        # offene Schublade mit Waesche
    for x, m, L in ((-.285, "PAL_WoolCream", .15), (.02, "PAL_WoolBlue", .19), (.25, "PAL_WoolOchre", .15)): K.softbox(mb, (L, .060, .070), m, at((x, yy + .034, zo - .040), rz(2)), .018, 2, .003, 1)
    prof = [(yy + .040, zo - .003), (yy + .022, zo + .010), (yy + .004, zo + .012), (yy - .010, zo + .009), (yy - .0215, zo + .001), (yy - .0275, zo - .030), (yy - .0270, zo - .075), (yy - .0290, zo - .120), (yy - .0275, zo - .165)]
    sheet(mb, lambda u, v: (lambda p, low: (-.075 + .165 * (u - .5) * (1 + .12 * low) + .006 * math.sin(v * 5), p[0] - low * .0035 * (1 + math.sin(u * 13 + 1)), p[1] + low * .018 * (u - .5) + .002 * math.sin(u * 9)))(prof[round(v * 8)], max(0, v - .5) * 2), 9, 8, .007, "PAL_WoolRed", lambda i, j: "PAL_WoolCream" if j in (5, 7) or i in (2, 6) and j < 5 else "PAL_WoolOchre" if j == 6 and i % 2 else None)
    n = 3; bw = (dp + .058) / n                                                                                                                                         # Platte
    for i in range(n): plank(mb, (.945, bw - .004, .028), (0, yF - .046 + bw * (i + .5), top - .014), FRESH, rng, bevel=.006, wild=.5)
    plank(mb, (.90, .014, .075), (0, yb + .0045, top + .0375), "PAINT_A", None, bevel=.004); slab(mb, [(-.20, 0), (.20, 0), (.16, .018), (.08, .030), (0, .036), (-.08, .030), (-.16, .018)], .014, "PAINT_A", at((0, yb + .0115, top + .0745), FRONT), .003)
    c = V((-.205, .020, top)); n = 32                                                                                                                                   # Deckchen, Schuessel, Krug
    slab(mb, [(math.cos(a) * r * 1.12, math.sin(a) * r * .86) for k in range(n) for a, r in [(TAU * k / n, .182 if k % 2 else .172)]], .002, "PAL_WoolCream", at((c.x, c.y, top + .0002)))
    turn(mb, [(0, .002), (.072, .002), (.075, .012), (.105, .034), (.140, .070), (.153, .086), (.158, .090, "PAL_EnamelBlue"), (.157, .095), (.149, .094), (.136, .074, "PAL_Enamel"), (.122, .057), (.121, .056, "PAL_EnamelBlue"), (0, .056)], "PAL_Enamel", at(c), 26)
    jug(mb, (.115, .055, top), .082, .255, "PAL_Enamel", "PAL_EnamelBlue", -145, 20)
    for k in range(3): a = -90 + (k - 1) * 34; M = at((.115, .055, top + .082), rz(a + 90)); slab(mb, ell(0, 0, .013, .013, 0, 8), .002, "PAL_WoolRed" if k == 1 else "PAL_EnamelBlue", M @ at((0, -.0800, 0), FRONT))
    fold(mb, at((.330, .050, top), rz(-6)), .19, .20, .026, ("PAL_WoolCream", "PAL_WoolRed", "PAL_WoolCream"), 3)
    turn(mb, [(0, 0), (.030, 0), (.044, .010), (.042, .013), (.028, .005), (0, .005)], "PAL_EnamelGreen", at((.150, -.105, top), None) @ Matrix.Diagonal((1.15, .8, 1, 1)), 16); K.softbox(mb, (.050, .032, .018), "PAL_Wax", at((.150, -.105, top + .014), rz(14)), .007, 2)
    M = at((.300, -.115, top), rz(-18)); slab(mb, ell(0, 0, .045, .024, 0, 14), .012, RED, M @ at((0, 0, .014)), .003); slab(mb, [(.035, -.008), (.125, -.006), (.132, 0), (.125, .006), (.035, .008)], .011, RED, M @ at((0, 0, .0145)), .002); [K.bit_m(mb, (.066, .006, .015), M @ at((0, y, .0075)), "PAL_WoodCharred") for y in (-.011, 0, .011)]      # Buerste
    M = at((-.030, .165, top), rz(5) @ rx(-10)); F.frame(mb, M @ at((0, 0, .082)), .125, .160, .018, .014, BRASS)
    return _fit(mb.build_object(name), "dresser")


# ---------------------------------------------------------------------------------------------------------------- Kueche
def kitchen_counter(name="SM_Furn_kitchen_counter"):
    """Kuechenzeile: Bretterplatte, Emailbecken mit Schuerze, gusseiserne Handpumpe vor Kacheln, vier Schubladen (eine offen mit Tuch), Vorhang am Messingstab mit
    Blecheimer dahinter; links Bord mit Vorratsglaesern und Haken, auf der Platte Schneidebrett mit Ruebli, Messer und Kraeutertopf."""
    mb = MeshBuilder(); rng = random.Random(66); K.paint("#5E7F86", "#EFE6CF"); yb, yF = .285, -.222; top = .90; th = .038; zl = top - th; xw = .575; xm = .030; dp = yb - yF; yc = (yb + yF) / 2
    for x in (-xw + .022, xm, xw - .022): mb.box((.044, .044, zl), loc=(x, yF + .022, zl / 2), mat="PAINT_A", bevel=.006); bit(mb, (.044, .044, zl), (x, yb - .022, zl / 2), "PAINT_A")
    for s in (-1, 1):
        for i in range(4): bw = (dp - .090) / 4; plank(mb, (.014, bw - .004, zl - .09), (s * (xw - .016), yF + .045 + bw * (i + .5), .08 + (zl - .09) / 2), "PAINT_A", rng, bevel=0, wild=.2)
        bit(mb, (.010, dp - .092, .050), (s * (xw - .005), yc, .110), "PAINT_A"); bit(mb, (.010, dp - .092, .050), (s * (xw - .005), yc, zl - .030), "PAINT_A")
    for i in range(5): bh = (zl - .08) / 5; plank(mb, (2 * xw - .046, .010, bh - .004), (0, yb - .008, .08 + bh * (i + .5)), OLD if i % 2 else FRESH, rng, bevel=0, wild=.3)
    for i in range(3): plank(mb, (2 * xw - .050, .150, .018), (0, yF + .118 + i * .154, .099), OLD, rng, bevel=0, wild=.3)
    bit(mb, (2 * xw - .046, .018, .070), (0, yF + .040, .040), DARK); bit(mb, (.014, dp - .09, zl - .11), (xm, yc, .11 + (zl - .11) / 2), OLD)
    X0, X1 = -xw + .044, xm - .022; W = X1 - X0; cx = (X0 + X1) / 2; [bit(mb, (W + .002, .030, .016), (cx, yF + .018, z), "PAINT_A") for z in (.116, .396, .640, zl - .008)]; bit(mb, (.022, .026, .190), (cx, yF + .018, .744), "PAINT_A"); [bit(mb, (W + .020, .008, b - a), (cx, yF + .016, (a + b) / 2), DARK) for a, b in ((.12, .392), (.644, .850))]
    y = yF + .012
    for s in (-1, 1): drawer(mb, (cx + s * (W / 4 + .005), y, .743), W / 2 - .020, .180)                                                                                # Schubladen
    drawer(mb, (cx, y, .256), W - .008, .256, pull="handle"); yo = y - .026
    drawer(mb, (cx, y, .518), W - .008, .220, .026, .12, "handle"); bit(mb, (W + .010, .020, .014), (cx, yF + .040, .4345), OLD)                                    # offen, laeuft auf einer Leiste
    prof = [(yo + .050, .610), (yo + .026, .630), (yo + .004, .634), (yo - .012, .633), (yo - .0235, .622), (yo - .0285, .585), (yo - .0275, .540), (yo - .0295, .490), (yo - .0285, .448)]                         # Geschirrtuch aus der offenen Schublade
    sheet(mb, lambda u, v: (lambda p, low: (cx - .150 + .130 * (u - .5) * (1 + .15 * low), p[0] - .0025 * low * (1 + math.sin(u * 14)), p[1] + low * .016 * (.5 - u)))(prof[round(v * 8)], max(0, v - .45) * 1.8), 6, 8, .005, "PAL_WoolCream", lambda i, j: "PAL_WoolRed" if j == 6 or i in (1, 4) else None)
    # Platte um das Becken herum
    bxc, byc = .288, -.078; hx, hy = .236, .204; x0, x1 = -.598, bxc - hx - .003; ya, ym = -.287, .130
    for i in range(3): bw = (ym - ya) / 3; plank(mb, (x1 - x0, bw - .004, th), ((x0 + x1) / 2, ya + bw * (i + .5), top - th / 2), FRESH, rng, bevel=.006, wild=.0)
    for i in range(2): plank(mb, (1.196, .080, th), (0, ym + .042 + i * .084, top - th / 2), FRESH, rng, bevel=.006, wild=.4)
    x0 = bxc + hx + .003; plank(mb, (.598 - x0, ym - ya - .004, th), ((x0 + .598) / 2, (ya + ym) / 2, top - th / 2), FRESH, None, bevel=.006)
    q = lambda k, z, r=.045: rrect(hx * k + (k - 1) * .02, hy * k + (k - 1) * .02, r, z, (bxc, byc))
    loft(mb, [q(.93, .690, .035), q(.99, .705), q(1, .725), (q(1, .893), "PAL_EnamelBlue"), q(1.012, .904), q(1.005, .914), q(.93, .914, .035), (q(.90, .900, .035), "PAL_Enamel"), q(.84, .765, .04), q(.76, .745, .05)], "PAL_Enamel", None, True, 50)      # Emailbecken
    for x, z, a, b in ((.205, .742, .011, .008), (.232, .728, .006, .005), (.430, .872, .009, .006)): slab(mb, ell(x, z, a, b, 20, 7), .0012, IRON, at((0, byc - hy + .0002, 0), FRONT))       # abgeplatzte Stellen
    turn(mb, [(.026, 0), (.026, .003), (.017, .002), (0, .002)], BRASS, at((bxc, byc, .745)), 11)
    plate(mb, (bxc - .056, byc + .030, .7900), .100, "PAL_Enamel", "PAL_EnamelRed", rx(20) @ ry(26), 15)
    cyl(mb, (xm + .010, yF - .016, .668), (xw - .004, yF - .016, .668), .0055, None, BRASS, 8)                                  # Vorhang
    for x in (xm + .006, xw - .008): turn(mb, [(.011, 0), (.011, .004), (.007, .010), (.007, .022), (0, .024)], BRASS, at((x, yF + .001, .668), FRONT), 8)
    K.drape_x(mb, .205, xw - .020, .070, .660, yF - .018, 7, .013, .005, "PAL_WoolCream", 17, 5, (.40, .80, 1), lambda i, j: "PAL_WoolRed" if j == 4 else "PAL_WoolBlue" if i % 3 == 1 else None, 1.1)
    for k in range(4): x = .220 + k * .102; tube(mb, [(x, yF - .016 + math.cos(a) * .0085, .666 + math.sin(a) * .0085) for a in [TAU * q / 7 for q in range(7)]], .0016, BRASS, 3, closed=True)
    c = V((.150, yF + .130, .108)); turn(mb, [(0, 0), (.074, 0), (.076, .006), (.100, .200), (.104, .204), (.102, .210), (.096, .206), (.074, .012), (0, .012)], "PAL_Steel", at(c), 12); tube(mb, ([c + V(p) for p in ((-.100, 0, .190), (-.092, -.050, .150), (0, -.108, .120), (.092, -.050, .150), (.100, 0, .190))]), .003, GREY, 4)      # Eimer
    # Kacheln und Pumpe
    plank(mb, (.505, .010, .212), (.3425, yb + .008, top + .106), OLD, None, bevel=.002)
    for i in range(5):
        for j in range(2): bit(mb, (.094, .008, .094), (.1465 + i * .098, yb - .001, top + .053 + j * .098), "PAL_EnamelBlue" if (i, j) in ((1, 1), (3, 0)) else "PAL_Enamel")
    plank(mb, (.515, .030, .014), (.3425, yb - .002, top + .219), "PAINT_A", None, bevel=.004)
    p = V((bxc, .192, top)); G = "PAL_EnamelGreen"
    turn(mb, [(.052, 0), (.052, .008), (.034, .014), (.028, .030), (.028, .150), (.036, .156), (.036, .166), (.040, .176), (.040, .206), (.034, .212), (.010, .232)], G, at(p), 11)
    turn(mb, [(.0290, .060), (.0315, .063), (.0315, .070), (.0290, .073)], BRASS, at(p), 13); tube(mb, [p + V(q) for q in spline([(0, -.030, .188), (0, -.090, .196), (0, -.150, .184), (0, -.170, .140)], 2)], [.019, .0175, .0165, .016, .016, .017, .020], G, 9, cap=IRON)
    cyl(mb, p + UP * .228, p + UP * .286, .0055, None, "PAL_Steel", 8); mb.beam(p + V((.034, 0, .190)), p + V((.062, 0, .262)), .014, .018, mat=G, bevel=.003); cyl(mb, p + V((.062, -.014, .262)), p + V((.062, .014, .262)), .008, None, BRASS, 8)
    tube(mb, [p + V(q) for q in spline([(-.006, 0, .284), (.062, 0, .266), (.150, 0, .230), (.205, 0, .160)], 2)], [.007, .009, .010, .009, .0085, .008, .008], G, 6); turn(mb, [(.008, 0), (.013, .010), (.012, .045), (.014, .062), (0, .070)], RED, at(p + V((.196, 0, .178)), ry(142)), 10)
    cyl(mb, p + V((-.012, 0, .284)), p + V((.006, 0, .284)), .009, None, BRASS, 8)
    # Bord links
    xa, xb = -.590, .070
    for x in (xa, xb): slab(mb, [(0, 0), (.060, 0), (.050, .050), (.075, .110), (.128, .150), (.128, .212), (0, .212)], .018, "PAINT_A", Matrix(((0, 0, 1, x - .009), (-1, 0, 0, yb + .013), (0, 1, 0, top), (0, 0, 0, 1))), .003)
    for i in range(4): bw = (xb - xa - .020) / 4; plank(mb, (bw - .003, .010, .212), (xa + .010 + bw * (i + .5), yb + .006, top + .106), "PAINT_B", None, bevel=0)
    ys = yb - .055; zs = top + .230; plank(mb, (xb - xa + .022, .136, .018), ((xa + xb) / 2, ys, top + .221), FRESH, None, bevel=.005); jars = ((-.535, .037, .112, "PAL_MushroomCap", "PAL_WoolRed"), (-.430, .042, .126, "PAL_Batter", None))
    for x, r, hh, f, cl in jars: jar(mb, (x, ys, zs), r, hh, f, cl, 10)
    tin(mb, (-.325, ys + .006, zs), .040, .098, "PAL_WoolGreen", 11); books(mb, -.250, -.050, ys - .060, zs, rng, (.092, .118), (.095, .11))
    K.ball(mb, (.010, ys - .010, zs + .030), .032, "PAL_MushroomCap", 9, 6, .92); cyl(mb, (.010, ys - .010, zs + .054), (.013, ys - .011, zs + .070), .0022, None, DARK, 4)                       # Apfel
    for k, x in enumerate((-.470, -.330, -.200, -.060)):                                                                                                                 # Haken unter dem Bord
        yh = ys - .020; tube(mb, [(x, yh, top + .213), (x, yh, top + .198), (x, yh - .010, top + .190), (x, yh - .014, top + .200)], .003, BRASS, 5)
        if k == 0: mug(mb, None, ("PAL_Enamel", "PAL_EnamelRed")[k], ("PAL_EnamelBlue", "PAL_Enamel")[k], M=at((x, yh - .010, top + .186)) @ ry(72).to_4x4() @ at((.050, 0, -.036)) @ rz(180).to_4x4(), r=.032, h=.062, fill=None, segs=10)
        elif k == 1: herbs(mb, (x, yh - .010, top + .192), .115, 9)
        elif k == 2: sheet(mb, lambda u, v: (x + (u - .5) * (.020 + .075 * min(1, v * 2.4)), yh - .014 - .007 * math.sin(u * 12) * (1 - .4 * v), top + .197 - .120 * v), 6, 4, .005, "PAL_WoolRed", lambda i, j: "PAL_WoolCream" if j == 3 or i % 3 == 1 else None)
        else: cyl(mb, (x, yh - .010, top + .194), (x, yh - .010, top + .060), .0035, None, "PAL_Steel", 6); turn(mb, [(0, -.022), (.020, -.014), (.027, .002), (.025, .002), (.018, -.010), (0, -.017)], "PAL_Steel", at((x, yh - .032, top + .063), rx(-15)), 10)
    M = at((-.330, -.085, top), rz(8)); slab(mb, [(-.165, -.100), (.155, -.104), (.165, -.094), (.165, .094), (.155, .104), (-.165, .100)], .022, RED, M, .005); [K.bit_m(mb, (.006, .175, .0012), M @ at((x, 0, .0222)), DARK) for x in (-.135, .135)]       # Schneidebrett
    for (x, y, a, L) in ((-.030, .040, 6, .16),):                                                                                               # Ruebli mit Kraut
        C = M @ at((x, y, .038), rz(a) @ ry(90)); turn(mb, [(0, -L / 2), (.005, -L * .42), (.011, 0), (.0155, L * .38), (.012, L * .48), (0, L / 2)], "PAL_WoolOchre", C, 8); e = C @ V((0, 0, L * .48)); d = (C.to_3x3() @ V((0, 0, 1))).normalized()
        for k in range(3): s = V((-d.y, d.x, 0)); mb.strip([e, e + d * .04 + UP * (.016 + .004 * k) + s * (k - 1) * .012, e + d * .085 + UP * (.004 + .006 * k) + s * (k - 1) * .030], s, .038, k, "PAL_FernFrond", (.6, 1.15), UP, fold=.1)
    for k in range(3): turn(mb, [(.0120, 0), (.0125, .005), (0, .005)], "PAL_WoolOchre", M @ at((-.125 + k * .017, -.050 + .008 * (k % 2), .0224 + .003 * (k % 2)), rx(12 * (k % 2))), 8)
    knife(mb, M @ at((.045, -.060, .022), rz(100)), .24, DARK, .026)
    flowerpot(mb, (-.520, .115, top), .050, .080, segs=13); K.frond_plant(mb, rng, (-.520, .115, top + .070), 7, .085, .050, "PAL_LeafBush", (.5, 1.3), .35)
    mug(mb, (-.055, -.150, top), "PAL_Enamel", "PAL_EnamelBlue", -50)
    return _fit(mb.build_object(name), "kitchen_counter")


# ---------------------------------------------------------------------------------------------------------------- Kamin
def _rubble(mb, rng, lo, hi, mat=None, chips=1, tilt=.035, gap=.005, world=(), bevel=.006):
    """Bruchstein im Mauerverband: ebene, leicht schiefe Lager- und Sichtflaechen, abgeschlagene Ecken, schmale Fase. world = [(Punkt, Normale)]: gemeinsame Schnitte
    (Bogen, Schraege)."""
    lo, hi = [a + gap for a in lo], [b - gap for b in hi]; c = V([(a + b) / 2 for a, b in zip(lo, hi)]); h = V([(b - a) / 2 for a, b in zip(lo, hi)]); tb = bmesh.new(); bmesh.ops.create_cube(tb, size=1.0)
    for v in tb.verts: v.co = c + V([v.co[i] * 2 * (h[i] + .03) for i in range(3)])
    for i in range(3):
        for s in (-1, 1): n = V([rng.uniform(-tilt, tilt) for _ in range(3)]); n[i] = s; _cut(tb, c + V([h[k] * s * (k == i) for k in range(3)]), n.normalized())
    for _ in range(chips):
        s = V((rng.choice((-1, 1)), -1 if rng.random() < .8 else 1, rng.choice((-1, 1)))); p = c + V([h[k] * s[k] for k in range(3)]); n = V([s[k] * rng.uniform(.5, 1.0) for k in range(3)]).normalized(); _cut(tb, p - n * rng.uniform(.010, .026), n)
    for co, no in world: _cut(tb, V(co), V(no).normalized())
    bmesh.ops.remove_doubles(tb, verts=tb.verts, dist=.004); bmesh.ops.dissolve_limit(tb, angle_limit=.02, verts=tb.verts, edges=tb.edges); bmesh.ops.bevel(tb, geom=list(tb.edges), offset=bevel, segments=1, profile=.5, affect="EDGES", clamp_overlap=True) if bevel else None
    bmesh.ops.dissolve_degenerate(tb, dist=1e-5, edges=tb.edges); mi = mb._mat_index(mat or rng.choice(("PAL_Rock", "PAL_RockDark", "PAL_Ash", "PAL_Rock", "PAL_Ash")))
    for f in tb.faces: f.material_index = mi; f.smooth = False
    K.emit(mb, tb)

def _hewn(mb, rng, x0, x1, y0, y1, z0, z1, mat, n=9, j=.004):
    """Mit dem Beil behauener Balken entlang X: Achteck-Querschnitt mit unregelmaessigen Facetten, Schnittflaechen mit Jahrringen."""
    c = .007; R = []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n; a, b, d, e = (q + rng.uniform(-j, j) for q in (y0, y1, z0, z1)); e = z1
        R.append([V((x, a + c, d)), V((x, b - c, d)), V((x, b, d + c)), V((x, b, e - c)), V((x, b - c, e)), V((x, a + c, e)), V((x, a, e - c)), V((x, a, d + c))])
    loft(mb, R, mat, None, False, None, ("PAL_WoodEnd", "PAL_WoodEnd"))

def fireplace(name="SM_Furn_fireplace"):
    """Kamin aus Bruchstein: Herdplatten, Pfeiler, Stichbogen mit Schlussstein, behauener Balken als Sims auf Konsolen, nach oben verjuengter Schlot mit Blechhaube
    (0.30 x 0.30 m um x 0, y 0.12, Oberkante 1.5). Im Feuer Kesselhaken mit Topf, Feuerboecke und Glut; Korb mit Scheiten, Schuerhaken; auf dem Sims Kerzen, Bild,
    Uhr und Zapfen."""
    mb = MeshBuilder(); rng = random.Random(67); K.paint("#8C4A38", "#EFE6CF"); yF, yB = -.118, .282; hz = .070; X = .655; Xi = .355
    xs = [-.70, -.36, .03, .39, .70]                                            # Herdplatten
    for a, b in zip(xs, xs[1:]): _rubble(mb, rng, (a, -.300, 0), (b, -.04 + rng.uniform(-.03, .03), hz + .002), None, 0, .010, .003)
    bit(mb, (1.30, .33, hz - .006), (0, .118, (hz - .006) / 2), "PAL_RockDark")
    Ri = (Xi ** 2 + .15 ** 2) / .30; zc = .650 - Ri; half = math.asin(Xi / Ri); Ra = Ri + .125                                                                          # Stichbogen: Radius innen, Mittelpunkt
    arc = [((Ri + .006) * math.sin(a), zc + (Ri + .006) * math.cos(a)) for a in [-half + 2 * half * k / 10 for k in range(11)]]
    core = [(-X + .010, hz - .01), (-Xi - .010, hz - .01), (-Xi - .010, .50)] + arc + [(Xi + .010, .50), (Xi + .010, hz - .01), (X - .010, hz - .01), (X - .010, .892), (-X + .010, .892)]
    slab(mb, core, yB - yF - .024, "PAL_Ash", at((0, yB - .010, 0), FRONT))                                                                    # Moertelkern
    zs = (hz, .205, .355, .500)
    for s in (-1, 1):
        for i, (a, b) in enumerate(zip(zs, zs[1:])):
            cut = [Xi, X] if i % 2 == (s > 0) else [Xi, Xi + .135 + rng.uniform(-.02, .02), X]
            for p, q in zip(cut, cut[1:]): x0, x1 = sorted((s * p, s * q)); _rubble(mb, rng, (x0, yF - rng.uniform(0, .008), a), (x1, .085, b), None, 1)
            x0, x1 = sorted((s * Xi, s * X)); _rubble(mb, rng, (x0, .085, a), (x1, yB, b), None, 0, bevel=0)
        for (p, q), (a, b) in (((.41, X), (.500, .632)), ((.225, .440), (.632, .775)), ((.440, X), (.632, .775))):                                                         # Zwickel, am Bogen angeschnitten
            t = math.atan2((p + q) / 2 * .92, (a + b) / 2 - zc); n = V((-s * math.sin(t), 0, -math.cos(t))); x0, x1 = sorted((s * p, s * q)); _rubble(mb, rng, (x0, yF - rng.uniform(0, .008), a), (x1, .06, b), None, 1, world=[(V((0, 0, zc)) - n * (Ra + .012), n)])
        x0, x1 = sorted((s * .47, s * X)); _rubble(mb, rng, (x0, .06, .500), (x1, yB, .775), None, 0, bevel=0)
    m = 7                                                                       # Bogensteine
    for k in range(m):
        a0, a1 = -half + 2 * half * k / m + .008, -half + 2 * half * (k + 1) / m - .008; key = k == m // 2; r1 = Ra + (.0 if not key else .014); o = .010 if key else rng.uniform(0, .005)
        pts = [(math.sin(a) * r, zc + math.cos(a) * r) for a, r in ((a0, Ri), (a1, Ri), (a1, r1), (a0, r1))]; slab(mb, pts, .17, ("PAL_Rock", "PAL_RockDark", "PAL_Rock")[k % 3] if not key else "PAL_Ash", at((0, yF - .010 - o + .17, 0), FRONT), .006)
    cut = [-X, -.40, -.12, .17, .43, X]
    for p, q in zip(cut, cut[1:]): _rubble(mb, rng, (p, yF - rng.uniform(0, .006), .785), (q, yB, .900), None, 1)
    for i, (a, b) in enumerate(zip((hz, .24, .42, .60, .775), (.24, .42, .60, .775, .90))):                                                                               # Rueckseite: glatte Lagen
        c = [-.65, -.33 + .10 * (i % 2), .02 - .08 * (i % 2), .30 + .06 * (i % 2), .65]; [_rubble(mb, rng, (p, .262, a), (q, .300, b), None, 0, .012, .004, bevel=0) for p, q in zip(c, c[1:])] if i < 4 else None
    bit(mb, (2 * Xi + .018, .030, .60), (0, .252, hz + .29), "PAL_RockDark")                                                                                              # Feuerraum: verrusste Ziegel
    for j in range(2, 8):
        for k in range(5): x = -.284 + k * .142 + (.035 if j % 2 else -.035); w = .136; a, b = max(-Xi + .003, x - w / 2), min(Xi - .003, x + w / 2); bit(mb, (b - a, .014, .062), ((a + b) / 2, .232, hz + .034 + j * .066), "PAL_WoodCharred" if (j * 3 + k * 2) % 5 < 2 or j < 2 else "PAL_Brick") if j < 7 or abs(x) < .24 else None
    # Sims
    z0, z1 = .903, 1.018; _hewn(mb, rng, -.700, .700, -.292, -.052, z0, z1, DARK, 8, .004)
    for s in (-1, 1):
        slab(mb, [(-.095, 0), (-.250, 0), (-.250, -.035), (-.205, -.050), (-.175, -.095), (-.135, -.120), (-.118, -.165), (-.095, -.165)][::-1], .075, FRESH, Matrix(((0, 0, 1, s * .505 - .0375), (1, 0, 0, -.006), (0, 1, 0, z0 - .003), (0, 0, 0, 1))), .005)
    for x, l in ((-.30, .16), (.18, .24), (.50, .10)): bit(mb, (l, .006, .003), (x, -.2925, z0 + .055 + .02 * math.sin(x * 9)), "PAL_WoodCharred")                       # Schwundrisse
    # Schlot
    zz = (.903, 1.025, 1.140, 1.255, 1.352); hw = lambda z: .420 - (z - .903) / (1.352 - .903) * .220; ySf = -.046
    slab(mb, [(-hw(.90) + .014, .895), (hw(.90) - .014, .895), (hw(1.352) - .014, 1.353), (-hw(1.352) + .014, 1.353)], .30, "PAL_Ash", at((0, yB - .010, 0), FRONT))
    side = V((.449, 0, .220)).normalized()
    for i, (a, b) in enumerate(zip(zz, zz[1:])):
        H = hw(a); c = [-H, -H * .30, H * .36, H] if i % 2 == 0 else [-H, H * (.12 if i == 1 else -.1), H]
        for k, (p, q) in enumerate(zip(c, c[1:])): _rubble(mb, rng, (p - (.02 if k == 0 else 0), ySf - rng.uniform(0, .006), a), (q + (.02 if k == len(c) - 2 else 0), yB, b), None, (i + k) % 2, world=[(V((s * H, 0, a)), V((s * side.x, 0, side.z))) for s in (-1, 1)])
    for s in (-1, 1): x0, x1 = sorted((s * .425, s * .662)); _rubble(mb, rng, (x0, -.046, .894), (x1, yB + .004, .962), "PAL_RockDark", 0, .012, .002)                             # Schulterplatten
    # Blechhaube, Mass fest: das Ofenrohr des Spiels setzt hier an
    cy = .12; mb.box((.300, .300, .018), loc=(0, cy, 1.357), mat=IRON, bevel=.003); mb.box((.276, .276, .112), loc=(0, cy, 1.420), mat=IRON, bevel=.004); mb.box((.300, .300, .026), loc=(0, cy, 1.487), mat=GREY, bevel=.005)
    for s in (-1, 1):
        for q in (-1, 0, 1): bit(mb, (.007, .010, .106), (q * .092, cy + s * .140, 1.420), GREY); bit(mb, (.010, .007, .106), (s * .140, cy + q * .092, 1.420), GREY)
        for q in (-.120, -.046, .046, .120) if s < 0 else (): stud(mb, (q, cy + s * .138, 1.386), (0, s, 0), .005, .004, BRASS, 5)
    # Feuer
    turn(mb, [(.215, 0), (.18, .018), (.09, .034), (0, .038)], "PAL_Ash", at((0, .055, hz - .002)) @ Matrix.Diagonal((1.25, .68, 1, 1)), 16, sharp=None, wob=.07, rng=rng)
    for k in range(15): a = 2.4 * k + .5; q = .046 * math.sqrt(k); g = "ERCRCCERCRRCCRR"[k]; e = .72 if g == "E" else 1.05; chip_stone(mb, rng, (math.cos(a) * q * 1.20, .060 + math.sin(a) * q * .60), (rng.uniform(.044, .062) * e, rng.uniform(.034, .046) * e, rng.uniform(.034, .050) * e), cuts=1, mats=({"E": "PAL_Ember", "R": "PAL_SignalRed", "C": "PAL_WoodCharred"}[g],) * 3, dark=.2, ground=hz + .030 - .10 * q)
    for s in (-1, 1):                                                                                                                                                      # Feuerboecke
        x = s * .175; tube(mb, spline([(x - .045, -.075, hz), (x - .030, -.075, hz + .030), (x, -.075, hz + .045), (x + .030, -.075, hz + .030), (x + .045, -.075, hz)], 1), .008, IRON, 5); mb.box((.016, .270, .014), loc=(x, .062, hz + .070), mat=IRON, bevel=.003); bit(mb, (.014, .014, .070), (x, .180, hz + .033), IRON)
        cyl(mb, (x, -.075, hz + .040), (x, -.075, hz + .170), .0095, None, IRON, 7); K.ball(mb, (x, -.075, hz + .188), .021, BRASS, 9, 5)
    zl = hz + .070
    for x0, y0, x1, y1, z, r in ((-.255, .000, .235, .018, zl + .034, .034), (-.225, .108, .260, .092, zl + .038, .038), (-.200, .062, .215, .040, zl + .090, .031)):         # Scheite: verkohlt, Glut in den Rissen und an den Enden
        p0, p1 = V((x0, y0, z)), V((x1, y1, z + .006)); cyl(mb, p0, p1, r, r * .92, "PAL_WoodCharred", 9, "PAL_WoodRed", False, 0, .10, rng); d = (p1 - p0)
        for k in range(3): a = -2.2 + .85 * k; o = V((0, math.cos(a), math.sin(a))); t = .12 + .15 * k; tube(mb, [p0 + d * t + o * r * .93, p0 + d * (t + .10) + o * r * .985, p0 + d * (t + .22) + o * r * .91], [.002, .0042, .002], "PAL_Ember" if k % 2 else "PAL_SignalRed", 4)
    tube(mb, [(-Xi - .004, .150, .505), (-.20, .120, .510), (.020, .060, .512)], .009, IRON, 7); mb.beam((-Xi - .002, .148, .400), (-.200, .120, .502), .010, .010, mat=IRON, bevel=.002)                                             # Kesselhaken mit Topf
    tube(mb, [(.004, .064, .522), (.004, .050, .500), (.004, .062, .470), (.004, .052, .455), (.004, .044, .468)], .0042, GREY, 4); c = V((.004, .055, .318)); K.pot(mb, c, .088, .098, IRON, "PAL_MushroomCap", .72, 12, False); tube(mb, ([c + V(p) for p in ((-.096, 0, .080), (-.082, 0, .122), (0, 0, .145), (.082, 0, .122), (.096, 0, .080))]), .0036, GREY, 4)
    # Korb mit Scheiten links, Schuerhaken rechts
    M = at((-.545, -.206, hz)) @ Matrix.Diagonal((1.0, .62, 1, 1)); turn(mb, [(0, 0), (.110, 0), (.124, .040), (.134, .120), (.141, .125), (.141, .142), (.126, .142), (.116, .020), (0, .020)], "PAL_Rope", M, 14)
    for x, y, a, b, L, r in ((-.075, .012, 5, -9, .27, .034), (-.020, -.022, -5, 3, .30, .036), (.040, .018, 4, 8, .25, .033), (.078, -.014, -3, 12, .22, .028),): R0 = rx(a) @ ry(b); c = V((-.545 + x, -.206 + y, hz + .024)); K.log(mb, c, c + R0 @ V((0, 0, L)), r, r * .95, rng, segs=9) if x > 0 else K.split(mb, c + R0 @ V((0, 0, L / 2)), L, r * 1.25, R0 @ ry(90) @ rx(180), rng, 100)
    for s in (-1, 1): tube(mb, spline([M @ V(p) for p in ((s * .130, -.035, .132), (s * .150, -.030, .172), (s * .150, .030, .172), (s * .130, .035, .132))], 1), .006, "PAL_Leather", 5)
    x = .570                                                                                                                                                                   # Schuerhaken lehnt am Pfeiler
    p0, p1 = V((x, -.232, hz + .004)), V((x + .004, yF - .020, .580)); tube(mb, [p0, p0.lerp(p1, .5), p1], .0055, IRON, 6); turn(mb, [(.006, 0), (.011, .012), (.010, .075), (.013, .090), (0, .100)], RED, at(p1 - UP * .02, rx(-11)), 8)
    tube(mb, [p0 + V((0, .004, .055)), p0 + V((0, -.022, .058)), p0 + V((0, -.030, .078))], [.0055, .005, .002], IRON, 5)
    # auf dem Sims
    candle(mb, (-.590, -.170, z1), .021, .100); cyl(mb, (-.500, -.200, z1), (-.500, -.200, z1 + .048), .021, .019, "PAL_Wax", 9); cyl(mb, (-.500, -.200, z1 + .047), (-.499, -.200, z1 + .057), .0016, None, "PAL_WoodCharred", 3)
    M = at((.560, -.125, z1), rz(-9) @ rx(-9)); F.frame(mb, M @ at((0, 0, .118)), .175, .230, .026, .020, RED)
    x = -.02; y = -.135; arch = [(-.105, 0), (.105, 0), (.105, .085)] + [(.105 * math.cos(t), .085 + .080 * math.sin(t)) for t in [math.pi * k / 10 for k in range(1, 10)]] + [(-.105, .085)]                                     # Sims-Uhr
    slab(mb, arch, .072, RED, at((x, y + .036, z1 + .016), FRONT), .004); mb.box((.240, .090, .016), loc=(x, y, z1 + .008), mat=DARK, bevel=.004); D = at((x, y - .036, z1 + .090), FRONT); turn(mb, [(.062, 0), (.064, .005), (.056, .009), (.054, .005), (.054, .0045, "PAL_Paper"), (0, .0045)], BRASS, D, 15)
    for k in range(4): a = TAU * k / 4; K.bit_m(mb, (.004, .008, .0008), D @ at(polar(a, .046, .0050), rz(math.degrees(a) - 90)), IRON)
    for a, l in ((35, .036), (-62, .026)): K.bit_m(mb, (.0032, l, .001), D @ at((math.sin(math.radians(-a)) * l * .42, math.cos(math.radians(a)) * l * .42, .0062), rz(a)), IRON)
    cone(mb, at((.200, -.200, z1)))
    zo = pile(mb, (.345, -.170, z1), ((.026, "PAL_WoolBlue", 6), (.026, "PAL_WoolOchre", -5)), .105, .150); mug(mb, (.345, -.170, zo), "PAL_Enamel", "PAL_EnamelRed", 200, .034, .066, segs=9)
    turn(mb, [(0, 0), (.030, 0), (.042, .030), (.034, .070), (.018, .090), (.022, .100), (.017, .100), (0, .088)], "PAL_EnamelGreen", at((-.285, -.165, z1)), 10); bunch(mb, rng, (-.285, -.165, z1 + .080), .125, 3, .060, ("PAL_WoolRed", "PAL_GrassDry"), "PAL_LeafAutumn")
    return _fit(mb.build_object(name), "fireplace", .02)


# ---------------------------------------------------------------------------------------------------------------- Schaukelstuhl, Lampe, Laeufer
def rocking_chair(name="SM_Furn_rocking_chair"):
    """Schaukelstuhl: gebogene Kufen, gedrechselte Beine und Docken, geschwungene Armlehnen, Sitz aus Brettern; Karokissen, Wolldecke ueber der Lehne, Strickzeug
    auf dem Sitz. Sitzhoehe 0.42 m."""
    mb = MeshBuilder(); rng = random.Random(68); K.paint("#8A4F30", "#EFE6CF"); R = 1.12; xr = .250; zsit = .375
    low = lambda y: R - math.sqrt(R * R - (y - .03) ** 2)
    for s in (-1, 1):                                                                                                                                                       # Kufen, hinten laenger
        ys = [-.445 + .890 * k / 16 for k in range(17)]; pts = [(y, low(y)) for y in ys] + [(y, low(y) + .044 - .016 * abs(2 * k / 16 - 1) ** 4) for k, y in reversed(list(enumerate(ys)))]
        slab(mb, pts, .034, "PAINT_A", Matrix(((0, 0, 1, s * xr - .017), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))), .004)
        def leg(p0, p1, prof, mat="PAINT_A"): p0, p1 = V(p0), V(p1); L = (p1 - p0).length; turn(mb, [(r, z * L) for r, z in prof], mat, at(p0, (p1 - p0).to_track_quat("Z", "Y").to_matrix()), 12)
        T = [(.014, 0), (.017, .06), (.020, .20), (.0245, .36), (.020, .44), (.0245, .46), (.0245, .48), (.020, .50), (.017, .58), (.022, .72), (.019, .90), (.014, 1)]
        leg((s * xr, -.215, low(-.215) + .036), (s * (xr + .018), -.225, .612), T); leg((s * xr, .200, low(.2) + .036), (s * (xr - .020), .175, zsit), T[:6] + [(.020, .60), (.015, 1)])
        cyl(mb, (s * (xr + .002), -.212, .215), (s * (xr - .006), .190, .225), .0105, None, FRESH, 8); cyl(mb, (s * (xr + .003), -.214, .285), (s * (xr - .010), .186, .295), .0095, None, FRESH, 8)
        arm = [(-.300, -.026), (-.306, .000), (-.292, .026), (-.250, .036), (-.17, .030), (0, .020), (.17, .016), (.262, .014), (.262, -.016), (.05, -.020), (-.15, -.034), (-.25, -.042), (-.286, -.038)]                                 # Armlehne
        slab(mb, [(s * (xr + .030 + x), y) for y, x in arm][::s], .024, FRESH, at((0, 0, .612)), .004); stud(mb, (s * (xr + .018), -.225, .636), UP, .010, .0025, DARK, 8)
        leg((s * (xr + .022), .010, zsit + .010), (s * (xr + .026), .005, .613), [(.010, 0), (.014, .3), (.010, .5), (.014, .7), (.010, 1)], FRESH)
    for y, z, r in ((-.214, .235, .012), (-.216, .310, .010), (.190, .260, .011)): cyl(mb, (-xr, y, z), (xr, y, z), r, None, FRESH, 8)
    for y, x in ((-.225, xr), (.165, xr - .030)): mb.box((2 * x + .010, .030, .042), loc=(0, y, zsit - .020), mat="PAINT_A", bevel=.005)                                             # Sitz
    for s in (-1, 1): mb.beam((s * (xr - .006), -.210, zsit - .020), (s * (xr - .030), .150, zsit - .020), .026, .042, mat="PAINT_A", bevel=.004)
    n = 6; sd = .470
    for i in range(n): y = -.265 + sd / n * (i + .5); plank(mb, (.556 - .012 * i, sd / n - .004, .018), (0, y, zsit + .010 - .004 * math.sin(math.pi * i / (n - 1))), FRESH, rng, wild=.5)
    y0, y1 = .188, .365; Y = lambda z: y0 + (y1 - y0) * ((z - zsit) / (1.06 - zsit)) ** 1.1; a = math.degrees(math.atan2(y1 - y0, 1.06 - zsit))                                       # Lehne
    for s in (-1, 1):
        q = [V((s * (.228 + .022 * t), Y(zsit - .03 + (1.045 - zsit) * t) if t > .05 else y0 - .008, zsit - .03 + (1.045 - zsit) * t)) for t in (0, .12, .25, .4, .55, .7, .85, 1)]; tube(mb, q, [.017, .020, .0215, .019, .0215, .020, .018, .017], "PAINT_A", 10)
        K.ball(mb, q[-1] + UP * .024 + V((0, .004, 0)), .0245, "PAINT_A", 12, 7)
    crest = [(-.245 + .49 * k / 12, -.052 - .010 * math.sin(math.pi * k / 12)) for k in range(13)] + [(.245 - .49 * k / 12, .028 + .040 * math.sin(math.pi * k / 12) - .012 * math.sin(math.pi * 3 * k / 12)) for k in range(13)]
    slab(mb, crest, .024, "PAINT_A", at((0, Y(.990) + .012, .990), rx(90 - a)), .004); slab(mb, [(-.232, -.022), (.232, -.022), (.234, .022), (-.234, .022)], .022, "PAINT_A", at((0, Y(.505) + .011, .505), rx(90 - a)), .003)
    F_ = [(0, .036), (-.024, .006), (-.012, .008), (-.030, -.020), (-.006, -.020), (-.006, -.034), (.006, -.034), (.006, -.020), (.030, -.020), (.012, .008), (.024, .006)]; slab(mb, F_, .003, BRASS, at((-.150, Y(.990) - .0118, .992), rx(90 - a)))     # Tanne im Kopfbrett
    for k in range(6): x = -.165 + k * .066; p0, p1 = V((x, Y(.525), .522)), V((x * 1.06, Y(.940), .942)); turn(mb, [(.0075, 0), (.009, .10), (.013, .20), (.009, .30), (.0085, .43)], FRESH, at(p0, (p1 - p0).to_track_quat("Z", "Y").to_matrix()), 8)
    karo = lambda i, j: "PAL_WoolCream" if (i % 3 == 1) != (j % 3 == 1) else "PAL_WoolOchre" if i % 3 == 1 else None
    K.cushion(mb, .47, .43, .062, "PAL_WoolRed", at((0, -.045, zsit + .018)), 11, 10, dent=.012, stripe=karo, piping="PAL_WoolCream", pinch=.04)
    M = at((.020, .112, zsit + .066), rz(-6) @ rx(90 - a - 9)); K.cushion(mb, .33, .28, .10, "PAL_WoolCream", M, 9, 8, stripe=lambda i, j: "PAL_WoolBlue" if j in (2, 5) else "PAL_WoolOchre" if j in (3, 4) and (i + j) % 2 else None, piping="PAL_WoolBlue", seed=2)
    yt = Y(1.0); prof = [(yt - .115, .63), (yt - .088, .72), (yt - .062, .82), (yt - .041, .92), (yt - .026, 1.02), (yt - .014, 1.068), (yt + .014, 1.082), (yt + .034, 1.060), (yt + .036, 1.00), (yt + .034, .90), (yt + .038, .78), (yt + .034, .66), (yt + .036, .55)]      # Decke ueber der Lehne
    nv = len(prof) - 1
    def thr(u, v): i = round(v * nv); y, z = prof[i]; e = abs(i - 6) / 6; f = math.sin(u * TAU * 2.1 + .8 * i / 6) * .5 + .5; return -.262 + .205 * u + .010 * math.sin(i * .9) * e, y + (1 if i > 6 else -1) * .010 * f * e, z + .012 * (u - .5) * (1 if i > 6 else -1) * e + .003 * math.sin(u * 8)
    sheet(mb, thr, 9, nv, .010, "PAL_WoolGreen", lambda i, j: "PAL_WoolCream" if j in (1, 10) else "PAL_WoolOchre" if j in (2, 9) or i == 4 else None)
    for v in (0, 1):
        for k in range(9): p = V(thr((k + .4) / 9, v)); tube(mb, [p, p - UP * .022 + V((.002, 0, 0)), p - UP * .046], [.004, .003, .005], "PAL_WoolCream", 4)
    c = V((-.110, -.135, zsit + .118)); K.ball(mb, c, .040, "PAL_WoolBlue", 12, 7); [tube(mb, [c + (rz(50 * q) @ rx(35 + 40 * q)) @ polar(TAU * k / 12, .0408) for k in range(12)], .0028, "PAL_WoolBlue", 3, closed=True) for q in range(3)]                          # Strickzeug
    sheet(mb, lambda u, v: (.020 + .115 * u, -.205 + .13 * v, zsit + .0855 + .004 * math.sin(u * 7 + v * 5) - .010 * (2 * v - 1) ** 2 - .006 * u), 6, 7, .008, "PAL_WoolBlue", lambda i, j: "PAL_WoolCream" if j in (2, 3) else None)
    for s, a2 in ((0, 8), (1, -14)): d = rz(a2) @ V((1, 0, 0)); p = V((.070, -.094 + .010 * s, zsit + .0880 + .005 * s)); cyl(mb, p - d * .12, p + d * .12, .0032, None, FRESH, 6); K.ball(mb, p + d * .122, .0065, "PAL_WoodRed", 7, 4)
    tube(mb, spline([c + V((.030, -.020, -.020)), (-.050, -.175, zsit + .089), (-.015, -.150, zsit + .090), (.024, -.190, zsit + .088)], 3), .0026, "PAL_WoolBlue", 4)
    return _fit(mb.build_object(name), "rocking_chair")


def floor_lamp(name="SM_Furn_floor_lamp"):
    """Stehlampe: gedrechselter Schaft auf breitem Fuss mit Kugelfuessen, kleine Ablage mit Tasse und Buch, Stoffschirm mit Falten, Borten und Fransen, Birne auf 1.40 m,
    Zugkette, Stoffkabel."""
    mb = MeshBuilder(); K.paint("#8A4F30", "#EFE6CF"); n = 32
    for a in (.5, 2.6, 4.7): turn(mb, [(0, 0), (.014, .002), (.021, .014), (.015, .026)], BRASS, at(polar(a, .112)), 10)
    turn(mb, [(.128, .022), (.142, .030), (.142, .042), (.124, .052), (.112, .056), (.070, .070), (.040, .092), (.028, .115), (.036, .125), (.036, .135), (.022, .147), (.020, .20), (.029, .33), (.031, .40), (.021, .50), (.030, .512), (.030, .524), (.022, .535), (.022, .59)], "PAINT_A", None, 15)
    turn(mb, [(.024, .572), (.060, .586), (.165, .592), (.172, .598), (.172, .616), (.164, .616), (.160, .606), (0, .606)], FRESH, None, 22)                                       # Ablage
    turn(mb, [(.030, .605), (.034, .612), (.022, .628), (.018, .70), (.026, .84), (.024, .95), (.016, 1.06), (.026, 1.075), (.026, 1.088), (.016, 1.10), (.014, 1.20), (.022, 1.212), (.022, 1.225)], "PAINT_A", None, 13)
    mug(mb, (-.055, -.098, .606), "PAL_Enamel", "PAL_EnamelBlue", 200, .034, .066); K.book(mb, (.078, .055, .606), (.105, .150, .024), "PAL_WoolGreen", rz(38)); K.book(mb, (.080, .052, .630), (.100, .140, .018), "PAL_WoolRed", rz(22), bands=1)
    turn(mb, [(.020, 1.222), (.024, 1.230), (.024, 1.290), (.018, 1.300)], BRASS, None, 12); turn(mb, [(.013, 1.298), (.016, 1.320), (.032, 1.372), (.036, 1.400), (.028, 1.428), (0, 1.440)], "PAL_LampWarm", None, 14, sharp=None)                  # Fassung, Birne
    for s in (-1, 1): tube(mb, spline([(s * .022, 0, 1.262), (s * .058, 0, 1.330), (s * .062, 0, 1.430), (s * .030, 0, 1.520), (0, 0, 1.548)], 3), .0030, BRASS, 5)
    turn(mb, [(.012, 1.543), (.012, 1.550), (.007, 1.556), (.014, 1.572), (.012, 1.586), (.004, 1.594), (0, 1.600)], BRASS, None, 12)
    for a in (0, 1, 2): tube(mb, [polar(TAU * a / 3 + .4, .010, 1.546), polar(TAU * a / 3 + .4, .108, 1.530)], .0026, BRASS, 5)
    z0, z1 = 1.245, 1.535; wave = lambda k, z: .0028 * (1 if k % 2 else -1); P = lambda r, z, o=0.0, f=1: [polar(TAU * k / n, r + o + f * wave(k, z), z) for k in range(n)]                                                                              # Schirm: gefaeltelt, unten und oben offen
    tb = bmesh.new(); cr, rd, oc = (mb._mat_index(q) for q in ("PAL_WoolCream", "PAL_WoolRed", "PAL_WoolOchre")); prof = [(.190, z0, rd), (.1865, z0 + .022, cr), (.150, z0 + .150, cr), (.117, z1 - .018, rd), (.112, z1, cr), (.108, z1, cr), (.146, z0 + .150, cr), (.186, z0, rd)]
    rows = [[tb.verts.new(p) for p in P(r, z)] for r, z, _ in prof]
    for i in range(8):
        for k in range(n): f = tb.faces.new((rows[i][k], rows[i][(k + 1) % n], rows[(i + 1) % 8][(k + 1) % n], rows[(i + 1) % 8][k])); f.smooth = False; f.material_index = prof[i][2]
    K.emit(mb, tb)
    for k in range(28): a = TAU * (k + .5) / 28; tube(mb, [polar(a, .1885, z0 + .004), polar(a, .190, z0 - .016), polar(a, .189, z0 - .036)], [.0030, .0036, .0052], "PAL_WoolOchre" if k % 2 else "PAL_WoolRed", 3)
    tube(mb, [(.024, -.010, 1.262), (.046, -.022, 1.258), (.050, -.024, 1.20), (.050, -.024, 1.115)], .0016, BRASS, 4); slab(mb, [(0, .036), (-.024, .006), (-.012, .008), (-.030, -.020), (.030, -.020), (.012, .008), (.024, .006)], .006, FRESH, at((.050, -.021, 1.082), rx(90)))
    tube(mb, spline([(.05, .115, .032), (.06, .160, .012), (.02, .186, .0055), (-.07, .178, .0055), (-.130, .130, .0055), (-.170, .070, .0055)], 2), .0052, "PAL_WoolRed", 5); turn(mb, [(.007, 0), (.012, .004), (.013, .020), (.008, .026)], IRON, at((-.166, .076, .0125), rz(30) @ rx(78)), 8)
    return _fit(mb.build_object(name), "floor_lamp")


def rug_long(name="SM_Furn_rug_long"):
    """Gewebter Laeufer: Rautenband im Kelimmuster, Zickzack an den Raendern, Querstreifen und geknuepfte Fransen an beiden Enden, eine Ecke leicht aufgeworfen."""
    mb = MeshBuilder(); rng = random.Random(69); K.paint("#A8432F", "#EFE6CF"); nu, nv = 48, 13; W, D = 1.880, .796; red, cream, blue, ochre, green = ("PAL_Wool" + q for q in ("Red", "Cream", "Blue", "Ochre", "Green"))
    def pat(i, j):
        e = min(i, nu - 1 - i); c = abs(j - 6)
        if e == 0: return blue
        if e in (1, 4): return cream
        if e in (2, 3): return ochre if (j + e) % 2 else blue
        if c == 6: return blue
        if c == 5: return cream if (i // 2) % 2 else red
        k = (i - 5) % 10; q = abs(k - 4.5) - .5 + c                                                                                                       # Rauten im Zehner-Rapport
        return cream if q == 5 else ochre if q <= 0 else green if q == 1 else cream if q == 2 else blue if q <= 4 and q > 2 else red
    up = lambda x, y: .0155 * max(0, (x / (W / 2) - .72) / .28) ** 2 * max(0, (-y / (D / 2) - .35) / .65) ** 1.5
    def web(u, v): x, y = (u - .5) * W, (v - .5) * D; return x, y + .003 * math.sin(x * 6), .0068 + .0016 * (1 + math.sin(x * 8 + y * 5)) * (1 - abs(2 * v - 1) ** 4) + up(x, y)
    sheet(mb, web, nu, nv, .0120, red, pat, 100)
    for s in (0, 1):
        for k in range(26): p = V(web(s, (k + .5) / 26)); o = 1 if s else -1; q = rng.uniform(-.006, .006); tube(mb, [p - V((o * .004, 0, 0)), p + V((o * .020, 0, -.0005)), V((p.x + o * .060, p.y + q, .0045 + up(p.x, p.y) * .8))], [.0058, .0048, .0042], cream if k % 4 else ochre, 3)
    return _fit(mb.build_object(name), "rug_long", .12)


# ---------------------------------------------------------------------------------------------------------------- Schreibtisch
def writing_desk(name="SM_Furn_writing_desk"):
    """Schreibtisch: konische Beine, zwei Schubladen, Lederauflage; Aufsatz mit Brieffaechern, zwei Laedchen und Buechern, geschweifte Wangen. Auf der Platte
    aufgeschlagenes Tagebuch, Tintenglas mit Feder, Brief mit Siegel, Briefbuendel, Kaffee; obenauf Kerze, Globus und Buecher; darunter Papierkorb."""
    mb = MeshBuilder(); rng = random.Random(70); K.paint("#6C4A36", "#D9C79A"); w, d, _ = SIZE["writing_desk"]; top = .75; th = .030; zl = top - th; ex, ey = w / 2 - .060, d / 2 - .050
    for sx in (-1, 1):
        for sy in (-1, 1):
            c = V((sx * ex, sy * ey, 0)); R = lambda r, z: [c + V((a * r, b * r, z)) for a, b in ((1, 1), (-1, 1), (-1, -1), (1, -1))]; loft(mb, [(R(.0165, 0), BRASS), (R(.0185, .045), "PAINT_A"), R(.0175, .046), R(.027, .54), R(.027, zl)], BRASS, None, False)
        bit(mb, (.020, 2 * ey - .054, .125), (sx * ex, 0, zl - .0625), "PAINT_A"); plank(mb, (.024, 2 * ey - .030, .030), (sx * ex, 0, .150), "PAINT_A", None)
    bit(mb, (2 * ex - .054, .020, .125), (0, ey, zl - .0625), "PAINT_A"); plank(mb, (2 * ex - .024, .030, .024), (0, .06, .150), "PAINT_A", None); yF = -ey - .006
    for z, t in ((zl - .006, .012), (zl - .119, .012)): bit(mb, (2 * ex - .054, .024, t), (0, yF + .012, z), "PAINT_A")
    bit(mb, (.030, .024, .101), (0, yF + .012, zl - .0625), "PAINT_A"); bit(mb, (2 * ex - .050, .008, .112), (0, yF + .014, zl - .0625), DARK); W = ex - .027 - .015
    for s in (-1, 1): drawer(mb, (s * (.015 + W / 2), yF + .010, zl - .0625), W - .006, .096)
    for s in (-1, 1): slab(mb, [(-.052, 0), (0, 0), (0, -.050), (-.012, -.026), (-.030, -.010)] if s < 0 else [(0, 0), (.052, 0), (.030, -.010), (.012, -.026), (0, -.050)], .014, "PAINT_A", at((-s * (ex - .027), yF + .020, zl - .125), FRONT), .002)
    F.top_boards(mb, w, d, top, th, 5, rng, FRESH)
    sheet(mb, lambda u, v: (-.030 + (u - .5) * .56, -.130 + (v - .5) * .30, top + .0012), 1, 1, .0022, "PAL_WoolGreen"); [bit(mb, (.040, .306, .0036), (-.030 + s * .275, -.130, top + .0018), "PAL_Leather") for s in (-1, 1)]                                # Schreibunterlage
    zt = top + .0026
    # Aufsatz
    y1 = d / 2 - .012; y0 = .080; dp = y1 - y0; X = .515; Zs = top + .215; yc = (y0 + y1) / 2
    for s in (-1, 1): slab(mb, [(0, 0), (.255, 0), (.262, .012), (.240, .050), (.205, .085), (.200, .130), (.212, .170), (.212, .215), (0, .215)], .018, "PAINT_A", Matrix(((0, 0, 1, s * (X - .009) - .009), (-1, 0, 0, y1), (0, 1, 0, top), (0, 0, 0, 1))), .003)
    for i in range(6): bw = (2 * X - .036) / 6; plank(mb, (bw - .0004, .010, .205), (-X + .018 + bw * (i + .5), y1 - .007, top + .1045), "PAINT_A", rng, bevel=.002, wild=0)
    plank(mb, (2 * X + .030, .228, .018), (0, y1 - .110, Zs + .009), FRESH, None, bevel=.005); [bit(mb, (.010, .180, .206), (x, y1 - .103, top + .1045), FRESH) for x in (-.215, .215)]; bit(mb, (.419, .180, .009), (0, y1 - .103, top + .105), FRESH)
    for x in (-.108, 0, .108): bit(mb, (.007, .172, .098), (x, y1 - .100, top + .1595), FRESH)                                                                                             # vier Brieffaecher
    bit(mb, (.420, .006, .100), (0, y1 - .1815, top + .0505), DARK)
    for i, x in enumerate((-.161, -.054, .054, .161)):
        for k in range((4, 3, 5, 2)[i]): h_ = .072 + .006 * ((k + i) % 3); K.bit_m(mb, (.0024, .118 + .008 * (k % 2), h_), at((x - .028 + k * .0125, y1 - .108 - .010 * (k % 2), top + .111 + h_ / 2), ry(7)), ("PAL_Paper", "PAL_WoolCream", "PAL_Canvas", "PAL_Paper")[(k + i) % 4])
    for s in (-1, 1): x = s * .1055; plank(mb, (.200, .014, .088), (x, y1 - .190, top + .0530), "PAINT_B", None, bevel=.003); plank(mb, (.166, .006, .056), (x, y1 - .199, top + .0530), "PAINT_B", None, bevel=.002); knob(mb, (x, y1 - .202, top + .053), .009)                 # zwei Laedchen
    books(mb, -.490, -.225, y1 - .182, top + .0005, rng, (.135, .185), (.10, .135)); jar(mb, (.275, y1 - .110, top), .034, .105, "PAL_FlowerYellow")
    zo = pile(mb, (.395, y1 - .105, top), ((.027, "PAL_Leather", 3), (.027, "PAL_WoolBlue", -4), (.027, "PAL_WoolRed", 5)), .115, .160); cone(mb, at((.400, y1 - .110, zo)), .85)
    for s in (-1, 1): [turn(mb, [(.005, 0), (.007, .010), (.0045, .020), (.005, .030)], BRASS, at((s * (X - .010), y, Zs + .018)), 8) for y in (y1 - .200, y1 - .012)]; cyl(mb, (s * (X - .010), y1 - .206, Zs + .049), (s * (X - .010), y1 - .004, Zs + .049), .0045, None, BRASS, 8)                 # Reling
    cyl(mb, (-X + .006, y1 - .010, Zs + .049), (X - .006, y1 - .010, Zs + .049), .0045, None, BRASS, 8); [turn(mb, [(.005, 0), (.007, .010), (.0045, .020), (.005, .030)], BRASS, at((x, y1 - .010, Zs + .018)), 8) for x in (-.25, 0, .25)]
    z = Zs + .018; candle(mb, (-.430, y1 - .115, z), .017, .068); pile(mb, (-.245, y1 - .115, z), ((.026, "PAL_WoolGreen", -4), (.026, "PAL_WoolOchre", 5)))
    turn(mb, [(0, 0), (.028, 0), (.036, .022), (.034, .046), (.024, .056), (.026, .062), (.021, .062), (.019, .052), (0, .050)], "PAL_EnamelBlue", at((.020, y1 - .120, z)), 14); mb.strip([(.020, y1 - .12, z + .05), (.012, y1 - .13, z + .085), (-.012, y1 - .14, z + .112)], (0, 1, 0), .04, 1, "PAL_LeafAutumn", (.8, 1.2), (0, -.4, 1), fold=.1); mb.strip([(.020, y1 - .12, z + .05), (.030, y1 - .125, z + .080), (.056, y1 - .13, z + .104)], (0, 1, 0), .04, 2, "PAL_LeafAutumn", (.8, 1.2), (0, -.4, 1), fold=.1)
    M = at((.290, y1 - .095, z), rz(-8) @ rx(-10)); F.frame(mb, M @ at((0, 0, .0545)), .135, .108, .016, .014, BRASS)
    # auf der Platte
    K.open_book(mb, (-.055, -.135, zt), 6, .115, .165, "PAL_Leather"); K.pencil(mb, (.105, -.215, zt), 72, .13)
    c = V((.140, -.040, top)); turn(mb, [(0, 0), (.026, 0), (.028, .004), (.028, .026), (.016, .036), (.014, .046), (.017, .048), (.017, .052), (.012, .052), (.012, .036, "PAL_Coffee"), (0, .036)], "PAL_BerryDark", at(c), 12); [turn(mb, [(.004, 0), (.016, .002), (.016, .008), (0, .012)], "PAL_Cork", at(c + V((.046, -.010, 0))), 10)]           # Tintenglas mit Feder
    q0, q1 = c + V((-.004, 0, .038)), c + V((.055, .010, .215)); tube(mb, [q0, q0.lerp(q1, .45) + V((-.006, 0, 0)), q1], [.0016, .0018, .0008], "PAL_Paper", 5)
    sheet(mb, lambda u, v: q0.lerp(q1, .30 + .70 * v) + V((-.006 * math.sin(math.pi * (.30 + .70 * v)), 0, 0)) + V((.95, 0, -.31)) * ((u - .5) * .040 * math.sin(math.pi * min(1, .12 + v * .86)) ** .6) + V((.012 * v * v, 0, 0)), 2, 7, .0016, "PAL_FlowerWhite", lambda i, j: "PAL_WoolBlue" if j == 6 else None)
    M = at((.345, -.185, top), rz(-14)); K.bit_m(mb, (.165, .110, .003), M @ at((0, 0, .0016)), "PAL_WoolCream"); slab(mb, [(-.0825, .055), (0, -.010), (.0825, .055)][::1], .0010, "PAL_Paper", M @ at((0, 0, .0031))); turn(mb, [(.013, 0), (.013, .0025), (.009, .0035), (0, .003)], "PAL_SignalRed", M @ at((0, -.004, .0036)), 10)       # Brief mit Siegel
    M = at((-.435, -.160, top), rz(11)); [K.bit_m(mb, (.105, .150, .0055), M @ at((.002 * (k % 3 - 1), .002 * (k % 2), .0028 + k * .0062), rz((k % 3 - 1) * 2.0)), ("PAL_Paper", "PAL_WoolCream", "PAL_Canvas")[k % 3]) for k in range(6)]                       # Briefbuendel mit Schnur
    for v in (0, 1): R0 = rz(90 * v); a, b = (.058, .077)[v], .0385; tube(mb, [M @ (R0 @ V(p)) for p in ((-a, 0, .001), (-a, 0, b), (a, 0, b), (a, 0, .001))], .0016, "PAL_WoolRed", 4)
    for s in (-1, 1): tube(mb, spline([M @ V((0, 0, .040)), M @ V((s * .018, .008, .050)), M @ V((s * .026, 0, .042)), M @ V((0, 0, .040))], 2), .0016, "PAL_WoolRed", 4)
    mug(mb, (.455, -.030, top), "PAL_EnamelGreen", "PAL_Enamel", 35)
    turn(mb, [(0, 0), (.088, 0), (.104, .180), (.112, .188), (.112, .200), (.102, .200), (.086, .014), (0, .014)], "PAL_Rope", at((-.330, .070, .0)), 18)                                                 # Papierkorb
    [mb.lump(.040, (1, 1, .9), (-.330 + x, .070 + y, z), "PAL_Paper", 1, .24, rng) for x, y, z in ((-.030, .020, .150), (.040, -.015, .155), (0, .035, .190), (.200, -.120, .0215))]
    return _fit(mb.build_object(name), "writing_desk")


HOME = {"table_long": table_long, "stool": stool, "bookshelf": bookshelf, "wardrobe": wardrobe, "kitchen_counter": kitchen_counter, "fireplace": fireplace,
        "rocking_chair": rocking_chair, "floor_lamp": floor_lamp, "rug_long": rug_long, "writing_desk": writing_desk, "dresser": dresser}
