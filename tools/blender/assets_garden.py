"""Garten und Platz vor dem Turm: Hochbeet mit drei Wuchsstufen, Holzstapel, Wegweiser, Fahnenmast mit Tuch, Sonnensegel, Vogelhaus, Briefkasten,
Pflanzkuebel, Steingrill. SM_Furn_<id aus furniture.json> (Koerper = `boxes` dort, in Blender: x, -z, y), dazu SM_Prop_GardenStage1..3 (Pivot = Mitte
der Erdoberflaeche) und SM_Prop_Flag (Pivot = Mastkante oben, haengt nach +X). Pivot sonst Boden-Mitte, Front -Y; Pfosten und Fundamente reichen
0.3 m unter den Boden (unebenes Gelaende). Bauweise: viele Einzelteile (cozykit), Anstrich auf PAINT_A / PAINT_B. Aufruf ueber export_garden.py."""
import math, random
import bmesh
from mathutils import Matrix, Vector, geometry
from stylekit import MeshBuilder
from assets_stone import chip_stone
import cozykit as K
from cozykit import V, UP, TAU, polar, rx, ry, rz, at, plank, bit, stud, tube, turn, cyl, sheet, slab, spline

FRESH, DARK, OLD, RED = "PAL_WoodFresh", "PAL_WoodDark", "PAL_WoodWeathered", "PAL_WoodRed"
IRON, GREY, BRASS, ROPE = "PAL_MetalDark", "PAL_MetalGrey", "PAL_Brass", "PAL_Rope"
INK = "PAL_CrateStencil"
DEEP = -.30          # m, so tief stecken Pfosten im Boden (Quader in furniture.json)

# --- Bausteine ----------------------------------------------------------------------------------------------------------
def _inside(p, poly):
    x, y = p; c = False
    for (x0, y0), (x1, y1) in zip(poly, poly[1:] + poly[:1]):
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0: c = not c
    return c

def plate(mb, outer, t, mat, M=None, holes=(), zones=(), step=0.0, soft=False):
    """Platte (lokal XY, z 0..t) aus einem beliebigen Vieleck mit echten Loechern und eingelegten Farbfeldern zones = [(Vieleck, Material)]
    (Muster liegt in der Flaeche, auf beiden Seiten). step > 0: zusaetzliches Punktraster (Tuch, das sich biegen soll);
    soft: Raender glatt schattiert (gewoelbtes Blech)."""
    pts, edges = [], []
    for poly in [list(outer)] + [list(h) for h in holes] + [list(z[0]) for z in zones]:
        n = len(poly); o = len(pts); pts += poly; edges += [(o + i, o + (i + 1) % n) for i in range(n)]
    outer = list(outer); x0, x1 = min(p[0] for p in outer), max(p[0] for p in outer); y0, y1 = min(p[1] for p in outer), max(p[1] for p in outer)
    if step:
        nx, ny = round((x1 - x0) / step), round((y1 - y0) / step); near = lambda q: any(math.dist(q, p) < step * .30 for p in fixed); fixed = list(pts)
        pts += [q for i in range(nx + 1) for j in range(ny + 1) for q in [(x0 + (x1 - x0) * i / nx, y0 + (y1 - y0) * j / ny)] if not near(q)]
    vs, _, fs = geometry.delaunay_2d_cdt([Vector(p) for p in pts], edges, [], 0, 1e-6)[:3]
    tb = bmesh.new(); lo = [tb.verts.new((v.x, v.y, 0)) for v in vs]; hi = [tb.verts.new((v.x, v.y, t)) for v in vs]; side = {}
    for f in fs:
        c = (sum(vs[i].x for i in f) / len(f), sum(vs[i].y for i in f) / len(f))
        if not _inside(c, outer) or any(_inside(c, list(h)) for h in holes): continue
        m = mat
        for z, zm in zones:
            if _inside(c, list(z)): m = zm
        mi = mb._mat_index(m); a = tb.faces.new([hi[i] for i in f]); b = tb.faces.new([lo[i] for i in reversed(f)]); a.material_index = b.material_index = mi
        for i in range(len(f)):
            e = (f[i], f[(i + 1) % len(f)]); k = (min(e), max(e))
            if k in side: side[k] = None
            else: side[k] = (e, mi)
    for v in side.values():
        if v: (i, j), mi = v; f = tb.faces.new((lo[i], lo[j], hi[j], hi[i])); f.material_index = mi; f.tag = True
    for v in [v for v in tb.verts if not v.link_faces]: tb.verts.remove(v)
    for f in tb.faces: f.smooth = soft and f.tag
    K.emit(mb, tb, M, 35 if soft else None)

FRONT = rx(90)       # lokal XY -> Ansicht von vorn (x, z), Dicke nach -Y
def fir(h, w=None, x=0.0, y=0.0):
    """Umriss einer Tanne (Zeichen im ganzen Spiel): drei Stufen und Stamm, Hoehe h, Fuss bei (x, y)."""
    w = w or h * .72; R = [(.06, 0), (.06, .14), (.50, .14), (.22, .42), (.38, .42), (.16, .68), (.26, .68)]
    return [(x + a * w, y + b * h) for a, b in R] + [(x, y + h)] + [(x - a * w, y + b * h) for a, b in reversed(R)]

def arch(w, h, n=8):
    r = w / 2; return [(-r, 0), (r, 0)] + [(r * math.cos(math.pi * i / n), h - r + r * math.sin(math.pi * i / n)) for i in range(n + 1)]

def disc(r, n=14, x=0.0, y=0.0): return [(x + r * math.cos(TAU * k / n), y + r * math.sin(TAU * k / n)) for k in range(n)]

def block(mb, rng, lo, hi, mat, j=.006, bevel=.007):
    """Behauener Mauerstein: Quader mit leicht verschobenen Ecken und schmaler Fase."""
    tb = bmesh.new(); bmesh.ops.create_cube(tb, size=1.0)
    for v in tb.verts: v.co = V([(lo[i] + hi[i]) / 2 + v.co[i] * (hi[i] - lo[i]) + rng.uniform(-j, j) for i in range(3)])
    bmesh.ops.bevel(tb, geom=list(tb.edges), offset=bevel, segments=1, profile=.5, affect="EDGES", clamp_overlap=True); mi = mb._mat_index(mat)
    for f in tb.faces: f.material_index = mi; f.smooth = False
    K.emit(mb, tb)

def post(mb, x, y, z0, z1, w, mat="PAINT_A", d=None):
    mb.box((w, d or w, z1 - z0), loc=(x, y, (z0 + z1) / 2), mat=mat, bevel=.007)

def grass(mb, rng, c, n=5, h=.12, w=.09, mat="PAL_GrassBlades", cell=None, lean=.55, tone=(.45, 1.05)):
    """Gras- oder Blumenbueschel aus Streifen am Punkt c."""
    c = V(c); a0 = rng.uniform(0, TAU)
    for k in range(n):
        d = polar(a0 + TAU * k / n + rng.uniform(-.3, .3)); l = h * rng.uniform(.8, 1.15)
        mb.strip([c - UP * .01, c + d * l * lean * .25 + UP * l * .6, c + d * l * lean + UP * l], (-d.y, d.x, 0), w, rng.randrange(4) if cell is None else cell, mat, tone, (d * .5 + UP).normalized())

def leaves(mb, rng, c, n, L, w, mat, el, tone=(.5, 1.1), droop=.25, fold=.12, cell=None, turn0=None):
    """Kranz aus Blattstreifen (2 Abschnitte) am Punkt c; el = (kleinster, groesster) Hoehenwinkel in rad."""
    c = V(c); a = rng.uniform(0, TAU) if turn0 is None else turn0
    for k in range(n):
        a += TAU / n + rng.uniform(-.15, .15); e = rng.uniform(*el); l = L * rng.uniform(.88, 1.12); d = polar(a); q = [c + d * (l * math.cos(e) * t) + UP * (l * (math.sin(e) * t - droop * t * t)) for t in (0, .55, 1)]
        mb.strip(q, (-d.y, d.x, 0), w, rng.randrange(4) if cell is None else cell, mat, tone, (d * .7 + UP).normalized(), fold=fold)

def footing(mb, rng, r, n, size=.11, z0=-.10, a0=.3):
    """Steine rund um einen Pfostenfuss, mit Moos und Gras."""
    for k in range(n):
        a = a0 + TAU * k / n; s = size * rng.uniform(.8, 1.15); q = polar(a, r)
        chip_stone(mb, rng, (q.x, q.y), (s * 1.15, s * .85, -z0 + s * rng.uniform(.35, .6)), cuts=4, ground=z0, yaw=a + 1.57 + rng.uniform(-.3, .3), keep=(.72, .92))

def cleat(mb, M, s=1.0, mat=IRON):
    """Klampe: zwei Fuesse, waagrechte Hoerner (lokal Front -Y, Hoerner entlang Z)."""
    for z in (-.018, .018): cyl(mb, M @ V((0, 0, z * s)), M @ V((0, -.026 * s, z * s)), .007 * s, .006 * s, mat, 8)
    tube(mb, [M @ V((0, y * s, z * s)) for y, z in ((-.034, -.070), (-.028, -.040), (-.026, 0), (-.028, .040), (-.034, .070))], [.004 * s, .008 * s, .0095 * s, .008 * s, .004 * s], mat, 7)

def hank(mb, M, L=.20, W=.045, r=.005, n=4, mat=ROPE):
    """Aufgeschossenes Seil, das an einem Haken haengt (lokal XZ, Aufhaengung im Ursprung): n Schlaufen und Bindsel."""
    for i in range(n):
        o = (i - (n - 1) / 2); l = L * (1 - .07 * abs(o)); w = W * (.75 + .16 * i); tube(mb, [M @ V((x * w, -.004 - r * 1.7 * i, z * l)) for x, z in ((0, .0), (.55, -.12), (.85, -.50), (.62, -.88), (0, -1.0), (-.62, -.88), (-.85, -.50), (-.55, -.12))], r, mat, 5, closed=True)
    tube(mb, [M @ V((x, y, -L * .30)) for x, y in ((-W * 1.1, -.004 - r), (-W * .6, -.010 - r * 1.8 * n), (W * .6, -.010 - r * 1.8 * n), (W * 1.1, -.004 - r), (W * .6, .003), (-W * .6, .003))], r * 1.1, mat, 5, closed=True)

def drop_pack(rng, x0, x1, z0, z1, r=(.040, .072), gap=.002, tries=9):
    """Kreise von oben in einen Kasten fallen lassen (jeder rutscht an die tiefste freie Stelle): Lage der Scheite in einem Stapel."""
    out = []; miss = 0
    while miss < tries:
        q = rng.uniform(*r) if miss < 3 else r[0] * rng.uniform(1, 1.1); best = None
        for i in range(90):
            x = x0 + q + (x1 - x0 - 2 * q) * i / 89; z = z0 + q
            for cx, cz, cr in out:
                s = q + cr + gap
                if abs(x - cx) < s: z = max(z, cz + math.sqrt(s * s - (x - cx) ** 2))
            if best is None or z < best[1] - 1e-5: best = (x, z, q)
        if best[1] + q > z1: miss += 1; continue
        out.append(best)
    return out

def billet(mb, rng, x, y, z, r, L, kind, segs=10):
    """Scheit entlang Y im Kreis (x, z, r): 1 = Rundholz, 2 = halbiert, 3 = gedrittelt."""
    y += rng.uniform(-.014, .014)
    if kind == 1: K.log(mb, (x, y - L / 2, z), (x, y + L / 2, z), r * .95, r * .93, rng, segs=segs, wob=.05); return
    a0 = rng.uniform(0, 360); s = r - .005
    for k in range(kind):
        R = rz(90) @ rx(a0 + 360 / kind * k); K.split(mb, V((x, y + rng.uniform(-.010, .010), z)) - R @ V((0, 0, s * .5 + .003)), L * rng.uniform(.95, 1.0), s, R, rng, 170 if kind == 2 else 113)

def axe(mb, M, L=.52):
    """Spaltaxt: Stiel entlang lokal Z (Kopf oben), Schneide nach +X, flach in XZ."""
    tube(mb, [M @ V(p) for p in ((.010, 0, 0), (.004, 0, .03), (-.004, 0, L * .35), (0, 0, L * .75), (0, 0, L + .012))], [.015, .0125, .0125, .012, .0125], RED, 8, flat=.72, side=(M.to_3x3() @ V((1, 0, 0))), cap="PAL_WoodEnd")
    slab(mb, [(-.045, -.026), (.020, -.022), (.075, -.044), (.090, -.040), (.096, 0), (.090, .040), (.075, .036), (.020, .020), (-.045, .024)], .030, IRON, M @ at((0, .015, L - .02), rx(90)), .005)
    slab(mb, [(.076, -.043), (.091, -.040), (.097, 0), (.091, .040), (.076, .035)], .014, "PAL_Steel", M @ at((.003, .007, L - .02), rx(90)), .003)

# --- Zeichen fuer Schilder: Vielecke in Einheitshoehe 1 (x um 0) -----------------------------------------------------------
def _lines(*segs, w=.09):
    out = []
    for (x0, y0), (x1, y1) in segs: d = Vector((x1 - x0, y1 - y0)).normalized() * w / 2; out.append([(x0 + d.y, y0 - d.x), (x1 + d.y, y1 - d.x), (x1 - d.y, y1 + d.x), (x0 - d.y, y0 + d.x)])
    return out
ICONS = {
    "tower": _lines(((-.36, 0), (-.19, .50)), ((.36, 0), (.19, .50)), ((-.29, .20), (.27, .235)), ((-.20, .47), (.29, .05))) + [[(-.40, .50), (.40, .50), (.40, .57), (.28, .57), (.28, .78), (-.28, .78), (-.28, .57), (-.40, .57)], [(-.42, .80), (.42, .80), (0, 1.0)]],
    "tent": [[(-.72, 0), (-.16, 0), (0, .56), (.16, 0), (.72, 0), (.06, .92), (.13, 1.02), (.06, 1.05), (0, .99), (-.06, 1.05), (-.13, 1.02), (-.06, .92)]],
    "fish": [[(-.80, .50), (-.62, .70), (-.25, .84), (.15, .74), (.45, .55), (.80, .82), (.72, .50), (.80, .18), (.45, .45), (.15, .26), (-.25, .16), (-.62, .30)]],
    "wave": [[(-.8, .30), (-.5, .52), (-.2, .30), (.1, .52), (.4, .30), (.7, .52), (.7, .66), (.4, .44), (.1, .66), (-.2, .44), (-.5, .66), (-.8, .44)]],
    "fir": [fir(1.0, .8)],
    "salad": [[(0, 0), (.30, .06), (.55, .30), (.50, .55), (.62, .72), (.36, .80), (.24, 1.0), (0, .88), (-.24, 1.0), (-.36, .80), (-.62, .72), (-.50, .55), (-.55, .30), (-.30, .06)]],
    "carrot": [[(0, 0), (.20, .40), (.22, .60), (.10, .68), (-.10, .68), (-.22, .60), (-.20, .40)]], "round": [disc(.42, 12, 0, .42)],
    "log": [disc(.45, 12, 0, .45)],
}
def icon(mb, key, h, M, mat=INK, t=.0022):
    """Gemaltes Zeichen auf einem Brett (lokal XY, Mitte im Ursprung)."""
    for p in ICONS[key]: slab(mb, [(x * h, (y - .5) * h) for x, y in p], t, mat, M)

# --- Hochbeet -------------------------------------------------------------------------------------------------------------
SOIL = .42           # Oberkante Erde = point_m des Hochbeets
def watering_can(mb, M, mat="PAL_EnamelRed"):
    """Giesskanne: Tuelle nach +X mit Brause, Buegel und Griff hinten, halber Deckel."""
    p = lambda *q: M @ V(q)
    turn(mb, [(0, 0), (.068, 0), (.072, .004), (.072, .012), (.069, .016), (.066, .125), (.069, .129), (.069, .135), (.064, .138), (.061, .132), (.062, .100, "PAL_LensBlue"), (0, .100)], mat, M, 15)
    slab(mb, [(-.062 * math.sin(math.pi * k / 8), .062 * math.cos(math.pi * k / 8)) for k in range(9)], .004, mat, M @ at((0, 0, .134)))
    tube(mb, [p(*q) for q in spline([(.060, 0, .030), (.105, 0, .065), (.150, 0, .130), (.180, 0, .165)], 2)], [.017, .016, .0145, .013, .012, .011, .0105], mat, 9)
    turn(mb, [(.010, 0), (.013, .004), (.027, .030), (.027, .034), (0, .040, GREY)], mat, M @ at((.175, 0, .160), ry(50)), 12); cyl(mb, p(.062, 0, .118), p(.142, 0, .118), .0035, None, mat, 5)
    tube(mb, [p(*q) for q in spline([(-.064, 0, .030), (-.112, 0, .060), (-.110, 0, .125), (-.052, 0, .175), (.020, 0, .180), (.058, 0, .136)], 3)], .0065, mat, 7)

def trowel(mb, M):
    """Handschaufel, Blattspitze im Ursprung nach unten."""
    sheet(mb, lambda u, v: M @ V(((u - .5) * .074 * min(1, .12 + 1.7 * v) * (1 - .15 * max(0, v - .7)), -.016 * (1 - (2 * u - 1) ** 2) * min(1, v * 2), .135 * v)), 4, 4, .003, "PAL_Steel")
    tube(mb, [M @ V(q) for q in ((0, -.012, .115), (0, -.010, .150), (0, .006, .175), (0, .004, .200))], [.007, .0055, .0055, .006], "PAL_Steel", 7); turn(mb, [(.009, 0), (.0125, .006), (.0115, .030), (.0145, .070), (.0135, .092), (0, .100)], RED, M @ at((0, .004, .192)), 10); turn(mb, [(.0128, 0), (.0135, .002), (.0132, .010), (.012, .012)], BRASS, M @ at((0, .004, .188)), 10)

def raised_bed(name="SM_Furn_raised_bed"):
    """Hochbeet: gestrichene Bretter zwischen Eckpfosten, ein ausgetauschtes Brett, Winkel und Schrauben, gehackte Erde mit Rillen, drei Schildchen
    (Salat, Tomate, Ruebli), Handschaufel in der Erde, hinten rechts ein Eckbrett mit roter Giesskanne."""
    mb = MeshBuilder(); rng = random.Random(41); K.paint("#7F9470", "#EFE6CF"); px, py = .7625, .3625
    for sx in (-1, 1):
        for sy in (-1, 1):
            post(mb, sx * px, sy * py, DEEP, .475, .075, "PAINT_B"); slab(mb, [(-.043, -.043), (.043, -.043), (.043, .043), (-.043, .043)], .012, DARK, at((sx * px, sy * py, .475)), .005)
    zs = [DEEP + .152 * i for i in range(6)]
    for i, (z0, z1) in enumerate(zip(zs, zs[1:])):
        h = z1 - z0 - .006; z = (z0 + z1) / 2
        b = .005 if i > 1 else 0.0                                                                              # die zwei untersten Reihen stecken im Boden
        for sy in (-1, 1): plank(mb, (1.446, .040, h), (0, sy * .366, z), FRESH if (i, sy) == (3, -1) else "PAINT_A", rng, bevel=b, wild=.5)
        for sx in (-1, 1): plank(mb, (.040, .646, h), (sx * .766, 0, z), "PAINT_A", rng, bevel=b, wild=.4)
    for sy in (-1, 1):
        post(mb, -.05, sy * .394, DEEP, .452, .062, "PAINT_B", .018)                                                 # Leiste in der Mitte haelt die Bretter
        for z in zs[1:-1]: stud(mb, (-.05 + .012 * sy, sy * .403, z + .076), (0, sy, 0), .007, .003, GREY)
        for sx in (-1, 1):
            for z in zs[2:-1]: stud(mb, (sx * .700, sy * .386, z + .09), (0, sy, 0), .006, .003, GREY)
            for z in (.10, .37): bit(mb, (.110, .004, .030), (sx * .745, sy * .4015, z), IRON); bit(mb, (.004, .110, .030), (sx * .8015, sy * .345, z), IRON); [stud(mb, (sx * x, sy * .4035, z), (0, sy, 0), .006, .003, GREY) for x in (.712, .778)]
    def soil(u, v): x, y = (u - .5) * 1.50, (v - .5) * .70; e = min(1, 9 * min(u, 1 - u), 5 * min(v, 1 - v)); return x, y, SOIL - .018 + .014 * math.cos(TAU * y / .30 + math.pi) * e + .012 * K.wrinkle(x, y, 3, 9) - .016 * (1 - e)
    sheet(mb, soil, 17, 11, .05, "PAL_Dirt")
    for k in range(16): x, y = rng.uniform(-.70, .70), rng.choice((-.29, 0, .02, .28)) + rng.uniform(-.03, .03); mb.lump(rng.uniform(.010, .022), (1.2, 1, .7), (x, y, SOIL - .022), "PAL_Dirt" if k % 4 else "PAL_Rock", 1, .2, rng)
    for x, key, col, a in ((-.44, "salad", "PAL_Leaf", 6), (.02, "round", "PAL_SignalRed", -5), (.44, "carrot", "PAL_MushroomCap", 4)):   # Schildchen am vorderen Rand
        M = at((x, -.318, SOIL - .06), rz(a) @ rx(9)); K.bit_m(mb, (.016, .006, .15), M @ at((0, 0, .075)), FRESH); slab(mb, [(-.042, 0), (.040, .002), (.046, .030), (.040, .062), (-.041, .060)], .008, "PAL_Paper", M @ at((0, .001, .105), FRONT), .002)
        S = M @ at((0, -.0068, .136), FRONT); icon(mb, key, .040 if key != "round" else .034, S, col)
        if key != "salad": slab(mb, [(-.010, 0), (-.004, .003), (0, .013), (.004, .003), (.010, 0), (0, -.003)], .0022, "PAL_Leaf", S @ at((0, .007 if key == "carrot" else .013, .0006)))
        stud(mb, M @ V((0, -.008, .158)), M.to_3x3() @ V((0, -1, 0)), .0035, .0015, IRON)
    slab(mb, [(.800, .400), (.545, .400), (.545, .375), (.775, .145), (.800, .145)], .022, FRESH, at((0, 0, .488)), .004)     # Eckbrett auf dem Pfosten
    bit(mb, (.20, .024, .028), (.668, .366, .474), OLD); bit(mb, (.024, .16, .028), (.766, .235, .474), OLD); [stud(mb, (x, y, .510), UP, .006, .002, GREY) for x, y in ((.60, .378), (.775, .20), (.765, .366))]
    watering_can(mb, at((.700, .292, .510), rz(-158)))
    trowel(mb, at((.655, -.215, SOIL - .070), rz(28) @ rx(-14)))
    for x, y in ((-.80, -.30), (-.42, -.43), (.30, -.42), (.83, .10), (.60, .43), (-.30, .43), (-.84, .22)): grass(mb, rng, (x, y, 0), 5, .13, .10)
    for x, y in ((-.62, -.425), (.52, -.43), (-.83, 0)): K.moss(mb, rng, (x, y, 0), .045, .4)
    return mb.build_object(name)

# Pflanzplaetze (x, y) auf der Erde, in allen drei Stufen gleich
SALAD = [(-.545, -.135), (-.30, -.140), (-.530, .125), (-.275, .130)]
TOMATO = [(-.02, .12), (.23, .10)]
BASIL = [(-.08, -.165), (.08, -.160), (.235, -.170)]
CARROT = [(.350 + .068 * k + (.03 if j else 0), y) for j, y in enumerate((-.19, -.06)) for k in range(4 - j)]

def _leaflet(mb, p, d, L, w, mat="PAL_LeafBirch", up=.35):
    """Einzelnes Keimblatt: gefaltete Raute als duenne Platte."""
    p, d = V(p), V(d).normalized(); s = V((-d.y, d.x, 0)); tb = bmesh.new(); mi = mb._mat_index(mat); q = [p, p + d * L * .55 + s * w / 2 + UP * L * up, p + d * L + UP * L * up * .7, p + d * L * .55 - s * w / 2 + UP * L * up]
    a = [tb.verts.new(v + UP * .0012) for v in q]; b = [tb.verts.new(v - UP * .0012) for v in q]
    for f in ((a[0], a[1], a[2]), (a[0], a[2], a[3]), (b[0], b[2], b[1]), (b[0], b[3], b[2]), *[(a[i], b[i], b[(i + 1) % 4], a[(i + 1) % 4]) for i in range(4)]): f = tb.faces.new(f); f.material_index = mi; f.smooth = False
    K.emit(mb, tb)

def _stakes(mb, rng, h):
    for x, y in TOMATO: cyl(mb, (x + .030, y + .025, -.05), (x + .026, y + .022, h), .008, .007, FRESH, 6, smooth=False, cap="PAL_WoodEnd")

def garden_stage1(name="SM_Prop_GardenStage1"):
    """Keimlinge: Zweiblaettchen in Reihen, Setzstaebe fuer die Tomaten, eine Schnur markiert die Rueblireihe."""
    mb = MeshBuilder(); rng = random.Random(5); _stakes(mb, rng, .30)
    def sprout(x, y, h, L, w, mat, n=2):
        a = rng.uniform(0, TAU); top = V((x + rng.uniform(-.006, .006), y, h)); tube(mb, [(x, y, -.012), top], [.0026, .0018], "PAL_LeafBirch", 4)
        for k in range(n): _leaflet(mb, top, polar(a + TAU * k / n), L * rng.uniform(.85, 1.1), w, mat, .30 if k < 2 else .7)
    for x, y in SALAD:
        for k in range(2): sprout(x + rng.uniform(-.02, .02) + .05 * k - .025, y + rng.uniform(-.02, .02), .022, .032, .024, "PAL_LeafBirch", 3)
    for x, y in TOMATO: sprout(x, y, .060, .045, .024, "PAL_Leaf", 4); sprout(x + .002, y, .035, .030, .018, "PAL_Leaf", 2)
    for x, y in BASIL: sprout(x, y, .024, .026, .020, "PAL_Leaf", 4)
    for x, y in CARROT: sprout(x, y, .030, .034, .007, "PAL_LeafBirch", 3)
    for y in (-.125,):
        for x in (.33, .62): cyl(mb, (x, y, -.03), (x, y, .05), .005, .0045, FRESH, 5, smooth=False)
        tube(mb, [(.33, y, .040), (.475, y, .034), (.62, y, .040)], .0016, "PAL_WoolRed", 4)
    return mb.build_object(name)

def _salad(mb, rng, x, y, s):
    c = V((x, y, .006)); leaves(mb, rng, c, 6, .130 * s, .140 * s, "PAL_LeafBirchCard", (.32, .55), (.50, .98), .22, .12 if s < 1 else 0); leaves(mb, rng, c + UP * .012 * s, 5, .115 * s, .120 * s, "PAL_LeafBirchCard", (.75, .95), (.55, 1.15), .18, 0); leaves(mb, rng, c + UP * .02 * s, 3, .095 * s, .090 * s, "PAL_LeafBirchCard", (1.15, 1.3), (.7, 1.28), .1, 0)

def _tomato(mb, rng, x, y, h, n, fruit):
    tube(mb, spline([(x, y, -.01), (x + .012, y + .008, h * .5), (x + .010, y + .010, h)], 2), [.0065, .006, .005, .004, .003], "PAL_Leaf", 5)
    for k in range(n):
        t = (k + .6) / n; a = 2.4 * k + x * 9; d = polar(a); L = .135 * (1.12 - .45 * t); p = V((x + .010 * t, y + .008 * t, h * (.16 + .82 * t))); e = .25 + .55 * t
        mb.strip([p, p + d * L * .55 * math.cos(e) + UP * L * .55 * math.sin(e), p + d * L * math.cos(e) + UP * (L * math.sin(e) - .030)], (-d.y, d.x, 0), .105, k % 4, "PAL_LeafOak", (.50, .92 + .28 * t), (d * .8 + UP).normalized(), fold=.12)
    K.ring(mb, [(.017, -.003), (.021, -.003), (.021, .003), (.017, .003)], ROPE, at((x + .020, y + .016, h * .62)), 6)
    for deg, z, r, m in fruit:
        d = polar(math.radians(deg)); q = V((x, y, h * z)) + d * .075; tube(mb, [q - d * .06 + UP * .038, q + UP * r * .8], .0022, "PAL_Leaf", 3); K.ball(mb, q, r, m, 8, 4, .88)
        mb.card([q + UP * r * .86 + polar(math.radians(90 * j + 20), r * 1.05) - UP * r * .10 for j in range(4)], [mb_uv(0, *uv) for uv in ((.25, .25), (.75, .25), (.75, .75), (.25, .75))], "PAL_LeafBush", (.8, .8, .8), (0, 0, 1))

def mb_uv(cell, u, v):
    import surfacekit; return surfacekit.cell_uv(cell, u, v)

def _carrot(mb, rng, x, y, h, root):
    if root: turn(mb, [(.010, -.030), (.0175, .004), (.0150, .020), (0, .022)], "PAL_MushroomCap", at((x, y, 0), rx(rng.uniform(-8, 8))), 7)
    leaves(mb, rng, (x, y, .012 if root else 0), 4, h, h * .42, "PAL_FernFrond", (1.0, 1.35), (.50, 1.15), .26, 0)

def garden_stage2(name="SM_Prop_GardenStage2"):
    """Halbhoch: junge Salatkoepfe, Tomaten am Stab mit gelben Blueten und gruenen Fruechten, Kraeuter, Rueblikraut."""
    mb = MeshBuilder(); rng = random.Random(6); _stakes(mb, rng, .42)
    for x, y in SALAD: _salad(mb, rng, x, y, .66)
    for i, (x, y) in enumerate(TOMATO):
        _tomato(mb, rng, x, y, .27, 9, ((250 - 40 * i, .42, .014, "PAL_LeafBirch"), (320 - 30 * i, .55, .011, "PAL_LeafBirch")))
        for a in (.6, 3.4, 4.9): q = V((x, y, .235)) + polar(a + i, .055); turn(mb, [(0, 0), (.004, .001), (.011, .006), (.003, .004), (0, .009)], "PAL_FlowerYellow", at(q, rx(25)), 5, sharp=None)
    for x, y in BASIL: leaves(mb, rng, (x, y, 0), 5, .075, .075, "PAL_LeafBush", (.45, .9), (.5, 1.1), .2)
    for x, y in CARROT: _carrot(mb, rng, x, y, .135, False)
    return mb.build_object(name)

def garden_stage3(name="SM_Prop_GardenStage3"):
    """Erntereif: grosse Salatkoepfe, Tomaten rot am Stab, Erdbeeren am vorderen Rand, orange Ruebli schauen aus der Erde."""
    mb = MeshBuilder(); rng = random.Random(7); _stakes(mb, rng, .50)
    for x, y in SALAD: _salad(mb, rng, x, y, 1.12)
    T, G, O = "PAL_SignalRed", "PAL_LeafBirch", "PAL_FlowerYellow"
    _tomato(mb, rng, *TOMATO[0], .46, 13, ((262, .30, .029, T), (300, .50, .027, T), (205, .44, .026, T), (240, .70, .022, O)))
    _tomato(mb, rng, *TOMATO[1], .43, 12, ((245, .34, .028, T), (290, .30, .025, T), (325, .58, .026, T), (215, .62, .019, G)))
    for i, (x, y) in enumerate(BASIL):                                                                          # Erdbeeren
        leaves(mb, rng, (x, y, .010), 6, .125, .110, "PAL_LeafBush", (.45, .95), (.45, 1.1), .28, 0)
        for a in (-1.9, -.9): q = V((x, y, .032)) + polar(a + .3 * i, .098); turn(mb, [(0, -.022), (.013, -.008), (.0150, .004), (0, .013)], "PAL_SignalRed", at(q, rx(18)), 7, sharp=None); tube(mb, [q + UP * .010, V((x, y, .060))], .0018, "PAL_Leaf", 3)
    for x, y in CARROT: _carrot(mb, rng, x, y, .205, True)
    return mb.build_object(name)

# --- Holzstapel -----------------------------------------------------------------------------------------------------------
def wood_stack(name="SM_Furn_wood_stack"):
    """Holzunterstand: Kufen, vier Pfosten mit Riegeln, Scheite wie von Hand geschichtet (rund, halbiert, gedrittelt) mit Jahrringen nach vorn,
    Schindeldach nach hinten geneigt, Axt an der rechten Seite, Rindenstuecke am Boden."""
    mb = MeshBuilder(); rng = random.Random(23)
    for y in (-.17, .17): plank(mb, (1.60, .10, .12), (0, y, .036), DARK, rng, bevel=.007)
    for x in (-.60, 0, .60): bit(mb, (.12, .46, .09), (x, 0, -.055), DARK)
    for i in range(3): plank(mb, (1.44, .125, .020), (0, -.150 + i * .150, .106), OLD, rng)
    zf, zb = 1.165, 1.065; zr = lambda y: zf + (zb - zf) * (y + .27) / .54                                         # Dachflaeche: vorn hoch, hinten tief
    for sx in (-1, 1):
        for y in (-.195, .195): post(mb, sx * .76, y, -.10, zr(y) - .036, .07, OLD if sx * y > 0 else DARK)
        for z in (.20, .52, .86): plank(mb, (.022, .46, .075), (sx * .733, 0, z), OLD, rng, bevel=.004); [stud(mb, (sx * .796, y, z), (sx, 0, 0), .007, .003, IRON) for y in (-.195, .195)]
        mb.beam((sx * .76, -.25, zr(-.25) - .020), (sx * .76, .25, zr(.25) - .020), .055, .038, mat=DARK, bevel=.005)
    mb.beam((-.70, .222, .16), (.70, .222, .98), .020, .060, mat=OLD, bevel=.004, up=(0, 0, 1))                       # Strebe hinten
    kinds = [1, 1, 2, 3, 1, 2, 2, 3]
    for i, (x, z, r) in enumerate(drop_pack(rng, -.715, .715, .118, .965, (.050, .084))): billet(mb, rng, x, -.005, z, r, .40, 1 if r < .055 else kinds[i % 8])
    for y in (-.20, .20): plank(mb, (1.56, .045, .030), (0, y, zr(y) - .001), OLD, rng)
    tilt = math.degrees(math.atan2(zb - zf, .54)); n = 11                                                       # Schindeln in vier Reihen, unten beginnend
    for row in range(4):
        y = .225 - row * .142; x = -.815 + (row % 2) * -.0
        k = 0
        while x < .80:
            w = min(rng.uniform(.11, .19), .815 - x)
            if .815 - x - w < .05: w = .815 - x
            if (row, k) != (1, 6): mb.box((w - .006, .190, .013), loc=(x + w / 2, y + rng.uniform(-.008, .008), zr(y) + .029), mat=("PAL_Shingle", "PAL_Shingle", "PAL_ShingleGreen", OLD)[rng.randrange(4)], bevel=0.0, rot=rx(tilt + 5) @ rz(rng.uniform(-1.2, 1.2)))
            else: plank(mb, (.24, .17, .014), (x + w / 2, y, zr(y) + .034), FRESH, None, rot=rx(tilt + 5))              # Flickbrett
            x += w; k += 1
    K.moss(mb, rng, (-.52, .16, zr(.16) + .040), .040, .35); K.moss(mb, rng, (.44, .20, zr(.20) + .040), .034, .35)
    for z in (.42, .74): cyl(mb, (.790, -.02, z), (.850, -.02, z + .008), .008, .007, IRON, 7)
    axe(mb, at((.826, -.020, .30), rz(90) @ ry(3)))
    slab(mb, [(-.10, -.045), (.10, -.047), (.102, .045), (-.099, .047)], .014, "PAL_Enamel", at((-.60, -.232, 1.035), FRONT), .003)   # Emailschild mit Scheit
    S = at((-.60, -.2462, 1.035), FRONT); slab(mb, [(-.088, -.036), (.088, -.036), (.088, -.031), (-.088, -.031)], .0015, "PAL_EnamelRed", S); [slab(mb, disc(.019, 10, x, y), .0015, "PAL_EnamelRed", S) for x, y in ((-.024, -.006), (.024, -.006), (0, .024))]
    for x, y, a in ((-.40, -.30, 20), (.22, -.33, 75), (.50, -.29, 140)): K.bit_m(mb, (.075, .030, .010), at((x, y, .006), rz(a) @ rx(8)), "PAL_Bark")
    for x, y in ((-.82, -.20), (-.20, -.27), (.70, -.27), (.84, .20), (.20, .28), (-.60, .28)): grass(mb, rng, (x, y, 0), 5, .13, .09)
    return mb.build_object(name)

# --- Wegweiser ------------------------------------------------------------------------------------------------------------
def signpost(name="SM_Furn_signpost"):
    """Wegweiser: verwitterter Pfosten mit Blechhut, vier handgesaegte Pfeilbretter mit gemalten Zeichen (Turm, Fisch, Zelt, Tanne) und Punkten fuer die
    Entfernung, rotes Halstuch, Steine und Blumen am Fuss."""
    mb = MeshBuilder(); rng = random.Random(33); K.paint("#5F7F86", "#D8A545")
    post(mb, 0, 0, DEEP, 2.135, .095, OLD); slab(mb, [(-.060, -.060), (.060, -.060), (.060, .060), (-.060, .060)], .010, IRON, at((0, 0, 2.135)), .003)
    turn(mb, [(.076, 0), (.076, .006), (0, .055)], IRON, at((0, 0, 2.143)), 4, sharp=10, phase=math.pi / 4)
    for z, y in ((.62, -.048), (1.18, -.048)): bit(mb, (.006, .004, .34), (.018, y, z), DARK)                         # Trockenrisse
    def board(x0, x1, z, h, sgn, mat, key, dots, tilt, y=-.052, yaw=0.0, back=0):
        """Pfeilbrett zwischen x0 (stumpf) und x1 (Spitze)."""
        L = abs(x1 - x0); j = lambda q: rng.uniform(-q, q); t = .026; M = at((0, y, z), rz(yaw) @ ry(tilt)) @ at(((x0 + x1) / 2, 0, 0), FRONT); s = sgn
        P = [(-L / 2, -h / 2 + j(.006)), (L * .05, -h / 2 + j(.004)), (L / 2 - h * .62, -h / 2 + j(.004)), (L / 2, j(.008)), (L / 2 - h * .62, h / 2 + j(.004)), (-L * .1, h / 2 + j(.004)), (-L / 2 + .012, h / 2 + j(.004)), (-L / 2 + .026, .018), (-L / 2 + .006, -.012)]
        P = [(s * a, b) for a, b in P]; slab(mb, P if s > 0 else P[::-1], t, mat, M, .004)
        F_ = M @ at((0, 0, t)); ink = INK if mat != "PAINT_B" else DARK; icon(mb, key, h * .66, F_ @ at((s * (L * .5 - h * 1.08), 0, 0)), ink)
        for k in range(dots): slab(mb, disc(.010, 8, s * (L * .5 - h * 1.95 - .034 * k), j(.004)), .0022, ink, F_)
        q = [(s * (L / 2 - h * .60), h / 2 - .014), (s * (L / 2 - .026), 0), (s * (L / 2 - h * .60), -h / 2 + .014)]
        for a, b in zip(q, q[1:]): d = (Vector(b) - Vector(a)).normalized() * .003; slab(mb, [(a[0] + d.y, a[1] - d.x), (b[0] + d.y, b[1] - d.x), (b[0] - d.y, b[1] + d.x), (a[0] - d.y, a[1] + d.x)], .0018, ink, F_)
        o = -(x0 + x1) / 2
        for a, b in ((o - .020, h * .24), (o + .020, -h * .24)): stud(mb, F_ @ V((a, b, 0)), F_.to_3x3() @ V((0, 0, 1)), .0085, .004, IRON)
    board(-.18, .62, 1.85, .175, 1, "PAINT_A", "tower", 2, -2.0); board(.15, -.55, 1.60, .170, -1, "PAINT_B", "fish", 3, -2.4)
    board(-.13, .43, 1.385, .140, 1, FRESH, "tent", 1, 2.6); board(.11, -.36, 1.20, .120, -1, RED, "fir", 4, 1.5)
    sheet(mb, lambda u, v: (lambda a, r: (math.sin(a) * r, -math.cos(a) * r * .98, 1.035 + .030 * (v - .5) * (1 + .5 * math.cos(a)) + .010 * math.sin(3 * a)))(TAU * u, .073 + .006 * math.sin(5 * TAU * u) + .004 * v), 16, 2, .007, "PAL_WoolRed", lambda i, j: "PAL_WoolCream" if i % 4 == 1 and j == 0 else None)
    K.ball(mb, (.012, -.084, 1.032), .019, "PAL_WoolRed", 8, 5)
    for a, L in ((-28, .15), (14, .19)): M = at((.012, -.086, 1.030), ry(a)); sheet(mb, lambda u, v: M @ V(((u - .5) * (.018 + .060 * v), -.004 - .008 * math.sin(u * 6 + a), -v * L * (1 - .25 * abs(2 * u - 1)))), 3, 4, .005, "PAL_WoolRed", lambda i, j: "PAL_WoolCream" if (i + j) % 3 == 1 else None)
    footing(mb, rng, .135, 7, .13); [K.moss(mb, rng, (x, y, .05), .035, .5) for x, y in ((.06, -.13), (-.13, .05))]
    for a in (.2, 1.3, 2.7, 3.8, 5.2): grass(mb, rng, polar(a, .175), 5, .14, .10)
    for a, c in ((4.3, 0), (5.7, 3), (3.2, 0)): grass(mb, rng, polar(a, .175), 3, .22, .16, "PAL_Bloom", c, .42, (.75, 1.1))
    return mb.build_object(name)

# --- Fahne ----------------------------------------------------------------------------------------------------------------
def flagpole(name="SM_Furn_flagpole"):
    """Fahnenmast ohne Tuch: Fundament aus Bruchsteinen, Eisenschuh mit Bolzen, verjuengter gestrichener Mast mit zwei Ringen in der Akzentfarbe,
    Umlenkrolle, Messingkugel, zweistraengige Leine, Klampe mit aufgeschossenem Seil, Messingplakette mit Tanne, Blumen am Fuss."""
    mb = MeshBuilder(); rng = random.Random(52); K.paint("#EFE6CF", "#A8432F"); r = lambda z: .045 - .0145 * z / 4.9; bit(mb, (.29, .29, .383), (0, 0, -.0635), "PAL_Rock")
    for i, (x, y, sx, sy, h) in enumerate(((-.095, -.105, .205, .185, .385), (.110, -.100, .175, .190, .40), (.095, .110, .205, .175, .39), (-.110, .100, .175, .195, .395))): chip_stone(mb, rng, (x, y), (sx, sy, h), cuts=5, ground=-.25, yaw=rng.uniform(-.06, .06), flat_top=True, taper=(.90, .98), keep=(.86, .97), el=(.3, 1.0))
    turn(mb, [(.074, .125), (.074, .137), (.056, .143), (.053, .30), (.049, .305)], IRON, None, 16)
    for z in (.19, .26): cyl(mb, (-.066, 0, z), (.066, 0, z), .007, None, GREY, 6, smooth=False)
    for a in range(4): q = polar(a * TAU / 4 + .785, .064, .137); stud(mb, q, UP, .008, .006, GREY)
    zs = [.10, 1.60, 1.60, 1.66, 1.66, 3.55, 3.55, 3.61, 3.61, 4.87]; turn(mb, [(r(zs[0]), zs[0], "PAINT_A"), (r(1.60), 1.60, "PAINT_B"), (r(1.60) + .0015, 1.601), (r(1.66) + .0015, 1.659), (r(1.66), 1.66, "PAINT_A"), (r(3.55), 3.55, "PAINT_B"), (r(3.55) + .0015, 3.551), (r(3.61) + .0015, 3.609), (r(3.61), 3.61, "PAINT_A"), (r(4.87), 4.87)], "PAINT_A", None, 14)
    turn(mb, [(.040, 4.858), (.058, 4.866), (.058, 4.880), (.030, 4.890), (.018, 4.898), (.018, 4.908), (.036, 4.918), (.053, 4.940), (.058, 4.962), (.051, 4.988), (.030, 5.008), (0, 5.015)], BRASS, None, 18, sharp=50)
    X = .085; bit(mb, (.075, .024, .008), (.055, 0, 4.862), IRON)                                                  # Rolle unter dem Ausleger
    for y in (-.010, .010): bit(mb, (.030, .003, .055), (X, y, 4.835), IRON)
    turn(mb, [(.006, -.007), (.017, -.007), (.013, 0), (.017, .007), (.006, .007)], BRASS, at((X, 0, 4.822), rx(90)), 12); x0, x1 = X - .015, X + .015
    tube(mb, [(x0 - .010, -.004, 1.13), (x0 - .004, 0, 1.6), (x0, 0, 3.2), (x0, 0, 4.822), (X - .009, 0, 4.835), (X, 0, 4.840), (X + .009, 0, 4.835), (x1, 0, 4.822), (x1 + .010, .006, 3.3), (x1 + .006, 0, 1.9), (x0 + .002, .004, 1.13)], .0042, ROPE, 5)
    C = at((r(1.1) - .002, 0, 1.10), rz(90)); cleat(mb, C, 1.15); [tube(mb, [C @ V(q) for q in ((-.012 * s, -.018, -.045), (0, -.046, -.010 * s), (.012 * s, -.020, .045), (0, -.012, .058), (-.012 * s, -.020, .045), (0, -.042, .008), (.012 * s, -.018, -.045), (0, -.010, -.058))], .0042, ROPE, 5, closed=True) for s in (1, -1)]
    hank(mb, C @ at((0, -.036, -.030)), .27, .055, .0048, 4)
    M = at((0, -r(1.35) - .001, 1.35), FRONT); slab(mb, [(-.034, -.045), (.034, -.045), (.034, .040), (.024, .050), (-.024, .050), (-.034, .040)], .005, BRASS, M @ at((0, 0, -.004)), .0015); slab(mb, fir(.062, None, 0, -.030), .0018, "PAL_EnamelGreen", M @ at((0, 0, .001)))
    for s in (-1, 1): stud(mb, M @ V((s * .026, -.037, .001)), (0, -1, 0), .003, .0015, IRON)
    for k in range(9): a = TAU * k / 9 + .2; q = polar(a, .27); grass(mb, rng, q, 4, .14, .10); (k % 2 == 0) and grass(mb, rng, polar(a + .3, .25), 3, .24, .17, "PAL_Bloom", (1, 0, 3, 2, 0)[k // 2], .45, (.75, 1.1))
    K.moss(mb, rng, (-.12, -.13, .115), .04, .4)
    return mb.build_object(name)

def flag(name="SM_Prop_Flag"):
    """Fahnentuch 1.10 x 0.70 m, flach gespannt in der Ebene y = 0, nach +X: Mastkante bei x = 0, Oberkante bei z = 0. Raster 5 cm fuer den Wind im
    Shader (Abstand vom Mast = Eckpunkt.x / 1.10). Grundfarbe PAINT_A, Tanne, Grundlinie und Endstreifen PAINT_B, am Mast Leinenband mit Messingoesen."""
    mb = MeshBuilder(); K.paint("#A8432F", "#EFE6CF"); W, H, t = 1.10, .70, .005; rect = lambda x0, x1, y0, y1: [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    eye = [(.022, y) for y in (-.035, -H + .035)]
    plate(mb, rect(0, W, -H, 0), t, "PAINT_A", at((0, t / 2, 0), FRONT), [disc(.008, 8, x, y) for x, y in eye],
          [(rect(0, .045, -H, 0), "PAL_WoolCream"), (rect(.98, 1.02, -H, 0), "PAINT_B"), (fir(.46, .36, .50, -.565), "PAINT_B"), (rect(.27, .73, -.605, -.588), "PAINT_B")], .05)
    for x, y in eye: K.ring(mb, [(.007, -.0045), (.014, -.0045), (.014, .0045), (.007, .0045)], BRASS, at((x, 0, y), rx(90)), 10)
    for x, y in eye: tube(mb, [(x + math.cos(a) * .017 - .015, math.sin(a) * .011, y + .003 * math.sin(a)) for a in [TAU * k / 10 for k in range(10)]], .0028, ROPE, 5, closed=True)
    return mb.build_object(name)

# --- Sonnensegel ----------------------------------------------------------------------------------------------------------
def sun_sail(name="SM_Furn_sun_sail"):
    """Sonnensegel: vier gestrichene Pfosten mit Kappen und Fusssteinen, Tuch aus Bahnen mit eingeschlagenem Saum, haengt in der Mitte durch, Messingoesen,
    Ecken mit Seil an Ringschrauben gespannt, Seilrollen an Klampen, vorn eine Wimpelkette."""
    mb = MeshBuilder(); rng = random.Random(61); K.paint("#7C5A3E", "#EFE6CF"); P, Z = 1.42, 2.468
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        post(mb, sx * P, sy * P, DEEP, 2.50, .10, "PAINT_A"); slab(mb, [(-.062, -.062), (.062, -.062), (.062, .062), (-.062, .062)], .018, "PAINT_B", at((sx * P, sy * P, 2.50)), .006); bit(mb, (.114, .114, .030), (sx * P, sy * P, 2.20), "PAINT_B")
        for k in range(3): a = 1.0 + i * .8 + TAU * k / 3; q = polar(a, .125); s = rng.uniform(.10, .15); chip_stone(mb, rng, (sx * P + q.x, sy * P + q.y), (s, s * .8, .10 + s * .45), cuts=3, ground=-.10, keep=(.75, .92))
        grass(mb, rng, (sx * P + .10, sy * P - .14, 0), 4, .15, .10); d = V((-sx, -sy, 0)).normalized(); e = V((sx * (P - .05), sy * (P - .05), Z - .010))
        q = e + d * .045; K.ring(mb, [(.013, -.004), (.021, -.004), (.021, .004), (.013, .004)], GREY, at(q, rz(math.degrees(math.atan2(d.y, d.x))) @ rx(90)), 10); cyl(mb, e - d * .02, e + d * .026, .006, None, GREY, 6)
        c = V((sx * 1.255, sy * 1.255, Z - .024)); s = d.cross(UP) * .010
        for m in (-1, 1): tube(mb, [q + d * .010 + s * m * .4, c + s * m], .0055, ROPE, 5)
        if i in (0, 2): C = at((sx * P, sy * P - .052, 1.32)); cleat(mb, C, 1.1); hank(mb, C @ at((0, -.034, -.02)), .30, .055, .0055, 3); tube(mb, [C @ V((.012, -.022, .03)), (sx * P + .022, sy * P - .060, 1.9), (sx * P + .010, sy * P - .055, 2.40)], .005, ROPE, 5)
    def sail(u, v):                                                                                             # Raender im Bogen eingezogen, Mitte haengt durch
        a, b = 2 * u - 1, 2 * v - 1; S = 1.28; x = a * S * (1 - .085 * (1 - b * b)); y = b * S * (1 - .085 * (1 - a * a)); sag = (1 - a * a) * (1 - b * b)
        return x, y, Z - .022 - .145 * sag ** .85 - .030 * ((1 - a * a) + (1 - b * b)) * .5 + .010 * math.sin(a * 5 + b * 3) * sag
    n = 16
    sheet(mb, sail, n, n, .008, "PAL_WoolCream", lambda i, j: "PAL_Canvas" if 0 in (i, j) or n - 1 in (i, j) else "PAL_WoolOchre" if i % 4 in (2, 3) else None)
    E = [k / 14 for k in range(15)]; rim = [(k, 0) for k in E[:-1]] + [(1, k) for k in E[:-1]] + [(1 - k, 1) for k in E[:-1]] + [(0, 1 - k) for k in E[:-1]]; tube(mb, [sail(u, v) for u, v in rim], .009, ROPE, 5, closed=True)   # Liektau im Saum
    for u, v in ((.030, .030), (.970, .030), (.970, .970), (.030, .970), (.5, .028), (.5, .972), (.028, .5), (.972, .5)): K.ring(mb, [(.013, -.0075), (.024, -.0075), (.024, .0075), (.013, .0075)], BRASS, at(sail(u, v)), 9)
    A, B = V((-P + .02, -P - .055, 2.36)), V((P - .02, -P - .055, 2.36)); line = lambda t: A.lerp(B, t) - UP * .20 * (1 - (2 * t - 1) ** 2)   # Wimpelkette vorn
    tube(mb, [line(k / 14) for k in range(15)], .0035, ROPE, 4); [stud(mb, p + V((0, .006, 0)), (0, -1, 0), .008, .012, IRON) for p in (A, B)]
    for k in range(13):
        t = (k + .75) / 13.5; p = line(t); q = line(t + .042); m = (p + q) / 2; L = .165; sheet(mb, lambda u, v: p.lerp(q, u).lerp(m, v * .97) + V((0, -.002 + .012 * math.sin(v * 2.5 + k), -L * v)), 1, 3, .0035, ("PAL_WoolRed", "PAL_WoolCream", "PAL_WoolBlue", "PAL_WoolOchre", "PAL_WoolGreen")[k % 5])
    return mb.build_object(name)

# --- Vogelhaus ------------------------------------------------------------------------------------------------------------
def birdhouse(name="SM_Furn_birdhouse"):
    """Nistkasten auf Pfosten: Giebelhaus aus Brettern, echtes Einflugloch mit Blechring, Sitzstange (Vogel sitzt auf 1.86 m), Schindeldach mit Moos,
    Zierblende, seitliche Putzklappe mit Riegel, Halme schauen heraus, Marderblech und Efeu am Pfosten."""
    mb = MeshBuilder(); rng = random.Random(72); K.paint("#5F8291", "#EFE6CF"); post(mb, 0, 0, DEEP, 1.775, .078, OLD)
    zb, ze, zr = 1.80, 2.055, 2.172; W, D = .13, .12; yf = -D                                                       # Boden, Traufe, First (Waende)
    mb.box((.29, .27, .020), loc=(0, 0, zb - .012), mat="PAINT_B", bevel=.004); [mb.beam((s * .036, 0, 1.655), (s * .108, 0, zb - .022), .030, .022, mat=DARK, bevel=.003, up=(0, 1, 0)) for s in (-1, 1)]
    gable = [(-W, 0), (W, 0), (W, ze - zb), (0, zr - zb), (-W, ze - zb)]; hz = 1.945 - zb
    plate(mb, gable, .016, "PAINT_A", at((0, yf + .016, zb), FRONT), [disc(.030, 16, 0, hz)]); plate(mb, gable, .016, "PAINT_A", at((0, D, zb), FRONT))
    for s in (-1, 1):
        for i in range(3): h = (ze - zb - .004) / 3; plank(mb, (.014, 2 * D - .034, h - .004), (s * (W - .007), 0, zb + h * (i + .5)), "PAINT_A", rng, bevel=.002, wild=.3)
        bit(mb, (.020, .008, ze - zb - .010), (s * (W - .008), yf - .003, (ze + zb) / 2 - .004), "PAINT_B"); bit(mb, (.020, .008, ze - zb - .010), (s * (W - .008), D + .003, (ze + zb) / 2 - .004), "PAINT_B")
    for x in (-.062, .062): bit(mb, (.003, .002, .20 if x else .30), (x, yf - .0003, zb + .11), DARK)
    bit(mb, (2 * W - .030, 2 * D - .040, .19), (0, .012, zb + .098), "PAL_Coffee"); K.ring(mb, [(.029, 0), (.038, 0), (.038, .004), (.029, .004)], BRASS, at((0, yf, 1.945), FRONT), 16)   # dunkler Innenraum 2.5 cm hinter dem Loch
    for k in range(6): a = -2.6 + .42 * k; q = V((.018 * math.cos(a), yf + .020, 1.945 + .020 * math.sin(a) - .004)); tube(mb, [q, q + V((.012 * math.cos(a * 2), -.026, -.004)), q + V((.030 * math.cos(a * 1.4), -.048 - .004 * k, -.016 - .006 * (k % 3)))], [.0016, .0015, .0008], "PAL_GrassDry", 4)
    cyl(mb, (0, yf + .004, 1.842), (0, -.245, 1.844), .0105, .0100, FRESH, 9, cap="PAL_WoodEnd"); K.ball(mb, (0, -.245, 1.844), .0135, "PAINT_B", 9, 5)
    q = [(0, .010), (.010, .020), (.018, .014), (.017, .003), (0, -.016), (-.017, .003), (-.018, .014), (-.010, .020)]; slab(mb, q, .003, "PAL_SignalRed", at((0, yf, 2.055), FRONT))   # rotes Herz unter dem First
    ang = math.degrees(math.atan2(zr - ze, W)); L = .205; n = 4
    for s in (-1, 1):                                                                                           # Dachbrett und Schindeln je Seite
        R = ry(s * ang); u = R @ V((s, 0, 0)); nrm = R @ UP; top = V((0, 0, zr + .004)); plank(mb, (L, .335, .012), top + u * L / 2 + nrm * .006, OLD, None, rot=R, bevel=.002)
        for i in range(n):
            c = L - .024 - i * .049; y = -.170; k = 0
            while y < .165:
                w = min(rng.uniform(.045, .075), .172 - y); w = .172 - y if .172 - y - w < .025 else w
                mb.box((.068, w - .003, .007), loc=top + u * (c + rng.uniform(-.003, .003)) + nrm * .0195 + V((0, y + w / 2, 0)), mat=("PAL_Shingle", RED, "PAL_Shingle", "PAL_ShingleGreen")[rng.randrange(4)], bevel=0.0, rot=R @ ry(s * 5)); y += w; k += 1
        slab(mb, [(0, 0), (L + .004, 0), (L + .004, -.020)] + [(L * (1 - (k + .5) / 7) , -.020 - (.010 if k % 2 == 0 else -.002)) for k in range(7)] + [(0, -.026)], .008, "PAINT_B", Matrix(((u.x, nrm.x, 0, top.x), (0, 0, -1, -.1655), (u.z, nrm.z, 0, top.z), (0, 0, 0, 1))))
    mb.box((.030, .352, .012), loc=(0, 0, zr + .030), mat=DARK, bevel=.003); K.moss(mb, rng, (-.095, .05, 2.120), .026, .45); K.moss(mb, rng, (.035, -.10, 2.182), .018, .5)
    for z in (zb + .05, ze - .045): K.hinge(mb, (W + .001, D - .032, z), rz(90), .032, .026, BRASS)                    # Putzklappe rechts
    cyl(mb, (W, -.070, zb + .125), (W + .010, -.070, zb + .125), .005, None, BRASS, 8); bit(mb, (.004, .040, .010), (W + .010, -.080, zb + .125), BRASS)
    turn(mb, [(.060, 1.275), (.105, 1.180), (.110, 1.178), (.108, 1.184), (.052, 1.292)], GREY, None, 16); bit(mb, (.092, .092, .016), (0, 0, 1.296), IRON)   # Marderblech
    P = [V((math.cos(a) * .052, math.sin(a) * .052, z)) for a, z in [(-2.4 + k * .52, .02 + k * .078) for k in range(14)]]; tube(mb, P, [.006 - .0003 * k for k in range(14)], "PAL_Bark", 5)
    for k, p in enumerate(P[1:]):
        for j in range(2): d = V((p.x, p.y, 0)).normalized(); d = (rz(-55 + 110 * j) @ d); mb.strip([p, p + d * .045 + UP * .012, p + d * .085 - UP * .020], (-d.y, d.x, 0), .080, (k + j) % 4, "PAL_LeafBush", (.55, 1.1), (d + UP * .5).normalized())
    footing(mb, rng, .10, 5, .10); [grass(mb, rng, polar(a, .17), 5, .15, .10) for a in (.4, 2.0, 3.7, 5.1)]; [grass(mb, rng, polar(a, .17), 3, .24, .17, "PAL_Bloom", c, .45, (.75, 1.1)) for a, c in ((4.5, 2), (5.8, 0))]
    return mb.build_object(name)

# --- Briefkasten ----------------------------------------------------------------------------------------------------------
def mailbox(name="SM_Furn_mailbox"):
    """Landbriefkasten: gewoelbter Blechkasten mit Sicken, Klappe vorn offen (Post und Faehnchen: mail_letters, mail_flag), Pfosten mit Streben,
    Zeitungsrohr mit gerollter Zeitung darunter, Tanne an der Seite, Blumen am Fuss."""
    mb = MeshBuilder(); rng = random.Random(81); K.paint("#56736A", "#8A5F3E"); z0, z1, y0, y1 = 1.082, 1.320, -.238, .200; w, h = .238, z1 - z0
    post(mb, 0, 0, DEEP, 1.052, .080, "PAINT_B"); mb.box((.215, .37, .026), loc=(0, -.010, z0 - .016), mat="PAINT_B", bevel=.005)
    for s in (-1, 1): mb.beam((0, s * .036, .86), (0, s * .150 - .010, z0 - .030), .034, .034, mat="PAINT_B", bevel=.004, up=(1, 0, 0))
    o = arch(w, h, 12); inn = [(x * .955, .005 + y * .963) for x, y in o]
    plate(mb, o, y1 - y0 - .004, "PAINT_A", at((0, y1 - .002, z0), FRONT), [inn], soft=True); plate(mb, arch(w + .012, h + .006, 12), .007, "PAINT_A", at((0, y1 + .005, z0 - .002), FRONT), soft=True); bit(mb, (w * .9, .003, h * .60), (0, y1 - .010, z0 + .075), "PAL_Coffee")
    for y in (y0 + .012, -.07, .09): R = arch(w + .008, h + .004, 12); plate(mb, R, .012, "PAINT_A", at((0, y + .006, z0 - .0005), FRONT), [[(x * .95, .004 + q * .965) for x, q in o]], soft=True)   # Sicken
    DOOR = at((0, y0 - .003, z0 + .002), rx(90 + 62)); plate(mb, arch(w + .002, h, 12), .005, "PAINT_A", DOOR @ at((0, 0, -.0025)), soft=True); plate(mb, arch(w * .80, h * .80, 10), .003, "PAINT_A", DOOR @ at((0, h * .09, .0025)))
    cyl(mb, (-w / 2 + .01, y0 - .003, z0 + .001), (w / 2 - .01, y0 - .003, z0 + .001), .0055, None, GREY, 8); q = DOOR @ V((0, h - .022, .0045)); K.knob(mb, q, DOOR.to_3x3() @ V((0, 0, 1)), .010, BRASS, 10)
    for s in (-1, 1): slab(mb, fir(.105, None, 0, -.05), .0022, INK, at((s * (w / 2 - .0005 + .0002), .015 if s < 0 else .055, 1.150), Matrix(((0, 0, s), (s, 0, 0), (0, 1, 0)))))
    zt = .955; T = at((0, .135, zt), FRONT); K.ring(mb, [(.043, 0), (.048, 0), (.048, .27), (.043, .27)], GREY, at((-.092, .135, zt), FRONT), 14); [bit(mb, (.028, .020, .012), (-.052, y, zt + .010), IRON) for y in (-.02, .02)]   # Zeitungsrohr
    cyl(mb, (-.092, .11, zt - .006), (-.092, -.215, zt - .004), .032, None, "PAL_Paper", 12); cyl(mb, (-.092, -.2145, zt - .004), (-.092, -.2175, zt - .004), .020, .020, "PAL_WoodWeathered", 10); K.ring(mb, [(.032, -.004), (.0345, -.004), (.0345, .004), (.032, .004)], "PAL_WoolRed", at((-.092, -.170, zt - .004), FRONT), 12)
    for s in (-1, 1): stud(mb, (s * .0405, 0, .90), (s, 0, 0), .007, .003, IRON); stud(mb, (.016 * s, -.0405, .80), (0, -1, 0), .006, .003, IRON)
    footing(mb, rng, .12, 6, .12); [grass(mb, rng, polar(a, .19), 5, .16, .10) for a in (.1, 1.2, 2.3, 3.4, 4.6, 5.5)]
    for a, c in ((4.1, 1), (5.0, 0), (5.9, 1), (3.0, 3), (.7, 2)): grass(mb, rng, polar(a, .185), 3, .27, .18, "PAL_Bloom", c, .40, (.75, 1.12))
    return mb.build_object(name)

def mail_letters(name="SM_Prop_MailLetters"):
    """Post im Briefkasten: drei Umschlaege mit Marke und Siegel, die vorn herausschauen. Pivot = Unterkante der Oeffnung (tuning mail.letters_m)."""
    mb = MeshBuilder(); y0 = z0 = 0.0
    for k, (x, a, tilt, m, ww, dd) in enumerate(((-.018, 5, 4, "PAL_Paper", .160, .110), (.012, -7, 8, "PAL_Enamel", .150, .105), (-.004, 3, 13, "PAL_WoolBlue", .165, .115))):   # Briefe schauen heraus
        M = at((x, y0 + .010 - .012 * k, z0 + .022 + .020 * k), rz(a) @ rx(tilt)); K.bit_m(mb, (ww, dd, .004), M, m); K.bit_m(mb, (.022, .026, .0012), M @ at((ww / 2 - .020, -dd / 2 + .022, .0024)), ("PAL_SignalRed", "PAL_Leaf", "PAL_FlowerYellow")[k])
        if k < 2: [K.bit_m(mb, (.060 - .014 * j, .0028, .0010), M @ at((-.020, -.010 - .014 * j, .0024)), "PAL_WoodDark") for j in range(2)]
    turn(mb, [(0, 0), (.009, 0), (.009, .003), (0, .0045)], "PAL_SignalRed", at((0, y0 + .010, z0 + .066) , rx(13)) @ at((-.03, -.035, .001)), 9)
    return mb.build_object(name)

def mail_flag(name="SM_Prop_MailFlag"):
    """Rotes Faehnchen des Briefkastens, aufgestellt = Post da. Pivot = Drehpunkt an der Seite (tuning mail.flag_m)."""
    mb = MeshBuilder(); X = 0.0
    cyl(mb, (X - .006, 0, 0), (X + .018, 0, 0), .010, .009, GREY, 10); bit(mb, (.006, .018, .170), (X + .014, 0, .080), "PAL_SignalRed"); slab(mb, [(-.009, 0), (.060, .004), (.048, .026), (.060, .048), (-.009, .050)], .006, "PAL_SignalRed", at((X + .011, 0, .117), Matrix(((0, 0, 1), (-1, 0, 0), (0, 1, 0)))), .0015)
    return mb.build_object(name)

# --- Pflanzkuebel ---------------------------------------------------------------------------------------------------------
def planter(name="SM_Furn_planter"):
    """Pflanzkuebel: Bretterkasten mit Eckpfosten und breitem Rand, Eisenband, aufgemalte Tanne, Erde, dichte Blumen (Margeriten, Mohn, Lavendel, gelbe
    Blumen), Haengepflanzen ueber dem Rand, Windraedchen aus Papier."""
    mb = MeshBuilder(); rng = random.Random(91); K.paint("#6F8B98", "#EFE6CF"); zt = .425
    for sx in (-1, 1):
        for sy in (-1, 1): post(mb, sx * .465, sy * .165, -.20, zt, .060, "PAINT_B")
    n = 9; bw = .866 / n
    for sy in (-1, 1):
        for i in range(n): plank(mb, (bw - .005, .022, .375 + rng.uniform(-.006, .006)), (-.433 + bw * (i + .5), sy * .172, .235), "PAINT_A" if (i, sy) != (6, -1) else FRESH, rng, bevel=.003, wild=.5)
        plank(mb, (.866, .016, .042), (0, sy * .189, .105), "PAINT_B", None, bevel=.004); [stud(mb, (-.433 + bw * (i + .5), sy * .197, .105), (0, sy, 0), .005, .0025, IRON) for i in range(n)]
    for sx in (-1, 1):
        for i in range(3): plank(mb, (.022, .083, .375), (sx * .472, -.09 + .09 * i, .235), "PAINT_A", rng, bevel=.003, wild=.5)
        plank(mb, (.016, .27, .042), (sx * .489, 0, .105), "PAINT_B", None, bevel=.004)
        M = at((sx * .492, 0, .300), rz(90 * sx)); K.handle(mb, M @ V((-.050, 0, 0)), M @ V((.050, 0, 0)), M.to_3x3() @ V((0, -.024, 0)), .005, IRON)
    for sy in (-1, 1): plank(mb, (1.02, .070, .024), (0, sy * .176, zt + .012), "PAINT_B", rng, bevel=.005, wild=.5)
    for sx in (-1, 1): plank(mb, (.070, .280, .024), (sx * .475, 0, zt + .0115), "PAINT_B", rng, bevel=.005, wild=.5)
    bit(mb, (.88, .30, .02), (0, 0, .06), DARK); sheet(mb, lambda u, v: ((u - .5) * .90, (v - .5) * .30, .405 + .020 * math.sin(math.pi * u) * math.sin(math.pi * v) + .008 * K.wrinkle(u * 3, v, 1, 4)), 8, 3, .03, "PAL_Dirt")
    icon(mb, "fir", .15, at((0, -.1835, .285), FRONT)); [icon(mb, "fir", .095, at((x, -.1835, .262), FRONT)) for x in (-.098, .098)]
    for k in range(15): leaves(mb, rng, (-.39 + .78 * (k + .5) / 15, rng.uniform(-.09, .09), .405), 4, .155, .130, "PAL_LeafBush", (.55, 1.15), (.40, 1.05), .20)
    for i, (x, y, c, h, m) in enumerate(((-.25, -.03, 1, .33, 4), (.05, .04, 0, .35, 4), (.30, -.04, 1, .31, 4), (-.38, .04, 2, .30, 3), (-.10, -.06, 2, .29, 3), (.17, .05, 2, .33, 3), (.40, .05, 3, .29, 3), (-.16, .06, 3, .30, 3), (.20, -.09, 0, .25, 3), (-.34, -.08, 0, .24, 3))): grass(mb, rng, (x, y, .405), m, h, .20, "PAL_Bloom", c, .42, (.80, 1.15))
    for x, s, m in ((-.40, -1, 3), (-.29, -1, 2), (.24, -1, 1), (.32, -1, 2), (.41, -1, 3), (.12, 1, 2), (-.25, 1, 3), (-.36, 1, 2)):   # Haengepflanze: kurze Zweige staffeln sich ueber den Rand
        mb.strip([V((x, s * .10, .440)), V((x, s * .185, .482)), V((x + .008, s * .238, .440))], (1, 0, 0), .125, m, "PAL_LeafBush", (.65, 1.1), (0, s * .5, 1), fold=.08)
        for k in range(m):
            z = .455 - .075 * k; dx = .022 * (-1) ** k; a = V((x + dx * .4, s * .214, z)); mb.strip([a, a + V((dx * .5, s * .022, -.050)), a + V((dx, s * .010, -.115))], (1, 0, 0), .115 - .018 * k, (k + m) % 4, "PAL_LeafBush", (.72, 1.18), (0, s, .5), fold=-.10)
    c = V((.440, -.105, .760)); cyl(mb, (c.x, c.y + .010, .40), c + V((0, .010, 0)), .0045, .004, FRESH, 6)            # Windraedchen
    for k in range(4):
        R = Matrix.Rotation(TAU * k / 4 + .35, 3, "Y"); sheet(mb, lambda u, v: (lambda q: c + R @ V((.062 * q * (1 - .35 * v), -.012 - .016 * math.sin(math.pi * v) * q, .004 + .062 * v * q)))(.10 + .90 * u), 2, 3, .0014, ("PAL_SignalRed", "PAL_Paper")[k % 2])
    cyl(mb, c + V((0, .012, 0)), c + V((0, -.022, 0)), .0022, None, GREY, 5); K.ball(mb, c + V((0, -.022, 0)), .006, BRASS, 8, 4)
    for x, y in ((-.54, -.12), (-.25, -.235), (.33, -.235), (.55, .08), (.10, .235)): grass(mb, rng, (x, y, 0), 5, .12, .09)
    return mb.build_object(name)

# --- Steingrill -----------------------------------------------------------------------------------------------------------
def _course(mb, rng, axis, a0, a1, c, t, z0, z1, n, shift, mats=("PAL_Fieldstone", "PAL_FieldstoneDark", "PAL_FieldstoneLight", "PAL_Fieldstone")):
    """Eine Steinlage entlang X (axis 0) oder Y (axis 1): n Steine ungleicher Laenge, Dicke t um c."""
    cut = [a0] + [a0 + (a1 - a0) * ((i + 1) / n + shift + rng.uniform(-.045, .045)) for i in range(n - 1)] + [a1]
    for p, q in zip(cut, cut[1:]):
        d = rng.uniform(-.006, .008); lo = [p + .004, c - t / 2 - d, z0 + .003]; hi = [q - .004, c + t / 2 + d, z1 - .004]
        if axis: lo[0], lo[1], hi[0], hi[1] = lo[1], lo[0], hi[1], hi[0]
        block(mb, rng, lo, hi, mats[rng.randrange(4)])

def grill_stone(name="SM_Furn_grill_stone"):
    """Gemauerter Grill: Rueckwand und zwei Wangen aus behauenen Steinen, Herdplatte mit Asche und Glut, verschraubter Rost, Holzfach mit Scheiten, Zange und
    Schaufel am Haken, kariertes Tuch an der linken Wange, Emailtasse auf der Mauer, Moos und Gras."""
    mb = MeshBuilder(); rng = random.Random(101); Y0, Y1 = -.395, .262
    for lo, hi in (((-.485, .275, -.30), (.485, .385, .88)), ((-.485, -.385, -.30), (-.375, .27, .78)), ((.375, -.385, -.30), (.485, .27, .78))): bit(mb, [b - a for a, b in zip(lo, hi)], [(a + b) / 2 for a, b in zip(lo, hi)], "PAL_FieldstoneDark")   # Moertelkern
    zs = [-.02, .150, .305, .470, .625, .798]
    for i, (a, b) in enumerate(zip(zs, zs[1:])):
        for s in (-1, 1): _course(mb, rng, 1, Y0, Y1, s * .43, .138, a, b, 2 + (i % 2 == (s > 0)), 0)
        _course(mb, rng, 0, -.498, .498, .330, .134, a, b, 3 + i % 2, 0)
    _course(mb, rng, 0, -.498, .498, .330, .134, .798, .905, 3, 0); block(mb, rng, (-.33, .272, .905), (-.06, .390, .955), "PAL_Fieldstone"); block(mb, rng, (.02, .268, .905), (.36, .392, .985), "PAL_FieldstoneDark")
    block(mb, rng, (-.358, -.392, -.20), (.358, .255, .018), "PAL_FieldstoneDark", .003); block(mb, rng, (-.356, -.405, .372), (.356, .256, .448), "PAL_Ash", .003); bit(mb, (.70, .02, .36), (0, .250, .19), "PAL_WoodCharred")
    for i, (x, z, r) in enumerate(drop_pack(rng, -.350, .350, .024, .345, (.044, .066))): billet(mb, rng, x, -.105, z, r, .44, (1, 2, 3, 2)[i % 4] if r > .05 else 1, 9)
    turn(mb, [(.260, 0), (.22, .020), (.12, .040), (0, .046)], "PAL_Ash", at((0, -.06, .444)) @ Matrix.Diagonal((1.18, .95, 1, 1)), 16, sharp=None, wob=.07, rng=rng)
    for k in range(14): a = 2.4 * k; q = .056 * math.sqrt(k); chip_stone(mb, rng, (math.cos(a) * q * 1.10, -.06 + math.sin(a) * q), (rng.uniform(.045, .066), rng.uniform(.036, .050), rng.uniform(.042, .060)), cuts=1, mats=(("PAL_Ember",) * 3 if k % 3 == 0 or k % 7 == 1 else ("PAL_WoodCharred",) * 3), dark=.2, ground=.470 - .10 * q)
    z = .780; yl0, yl1 = -.368, .228; tube(mb, [(-.350, yl0, z), (.350, yl0, z), (.350, yl1, z), (-.350, yl1, z)], .0095, IRON, 7, closed=True); [cyl(mb, (-.312 + i * .052, yl0, z + .004), (-.312 + i * .052, yl1, z + .004), .0055, None, GREY, 5) for i in range(13)]; [cyl(mb, (-.35, y, z - .008), (.35, y, z - .008), .006, None, IRON, 6) for y in (-.17, .03)]
    for s in (-1, 1):
        for y in (-.28, .13): bit(mb, (.050, .034, .012), (s * .352, y, z - .016), IRON)                              # Auflagewinkel in der Fuge
        tube(mb, [(s * .10, yl0, z), (s * .10, yl0 - .040, z - .004), (s * .055, yl0 - .052, z - .004)][:3], .007, IRON, 6)
    cyl(mb, (-.075, yl0 - .050, z - .004), (.075, yl0 - .050, z - .004), .0125, None, RED, 10, cap="PAL_WoodEnd")
    x = .400; y = Y0 - .012                                                                                      # rechte Wange vorn: Zange und Wender am Haken
    for dx, zz in ((0, .700), (.062, .705)): cyl(mb, (x + dx, y + .020, zz), (x + dx, y - .026, zz + .004), .0045, None, IRON, 6)
    for s in (-1, 1): tube(mb, spline([(x + s * .004, y - .018, .712), (x + s * .015, y - .018, .680), (x + s * .017, y - .018, .52), (x + s * .007, y - .018, .400), (x + s * .012, y - .018, .362)], 2), [.0045, .005, .005, .005, .005, .005, .0055, .008, .0045], "PAL_Steel", 6, flat=.6, side=(1, 0, 0))
    K.ring(mb, [(.014, -.003), (.019, -.003), (.019, .003), (.014, .003)], BRASS, at((x, y - .018, .630), None) @ Matrix.Diagonal((1.0, .45, 1, 1)), 10)
    x += .062; tube(mb, [(x, y - .016, .715), (x, y - .016, .60), (x, y - .015, .47)], [.0045, .0045, .004], "PAL_Steel", 6); turn(mb, [(.005, 0), (.0095, .008), (.0085, .05), (.0105, .085), (0, .092)], RED, at((x, y - .016, .610)), 8); slab(mb, [(-.028, 0), (.028, 0), (.024, .085), (.006, .100), (-.006, .100), (-.024, .085)], .003, "PAL_Steel", at((x, y - .013, .385), FRONT))
    cloth = lambda u, v: (-.502 - .010 - .006 * math.sin(u * 7 + v * 2), -.30 + .17 * u + .010 * math.sin(v * 4), .72 - .26 * v - .012 * math.sin(u * 5) * v); cyl(mb, (-.495, -.31, .722), (-.545, -.31, .726), .004, None, IRON, 6); cyl(mb, (-.495, -.12, .722), (-.545, -.12, .726), .004, None, IRON, 6); cyl(mb, (-.522, -.325, .727), (-.522, -.105, .727), .006, None, FRESH, 7)
    prof = [(-.508, .56), (-.511, .70), (-.522, .738), (-.534, .70), (-.537, .46)]                                    # Tuch ueber der Stange
    sheet(mb, lambda u, v: (lambda p: (p[0] - .004 * math.sin(u * 9) * (v > .5), -.285 + .150 * u + .006 * math.sin(v * 7), p[1] + .006 * math.sin(u * 6)))(K.path_at(prof, v)), 5, 8, .005, "PAL_WoolRed", lambda i, j: "PAL_WoolCream" if i % 2 and j % 2 else "PAL_WoolOchre" if not i % 2 and not j % 2 else None)
    K.mug(mb, (-.432, -.06, .796), "PAL_Enamel", "PAL_EnamelBlue", 215, segs=10)
    for p, r in (((-.47, .20, .80), .034), ((.28, .33, .980), .030)): K.moss(mb, rng, p, r, .42)
    for q in ((-.53, -.30, 0), (-.30, -.42, 0), (.53, -.36, 0), (.28, -.43, 0), (.54, .25, 0), (-.54, .20, 0)): grass(mb, rng, q, 5, .14, .10)
    return mb.build_object(name)

def _footing(name, seed):
    """Sockelmauer unter einem Bodenrand: 1 m lang, 0.9 m hoch (Oberkante = Unterseite des Bodens), vier Lagen Feldstein im Verband, Moertel zurueckgesetzt."""
    mb = MeshBuilder(); rng = random.Random(seed); bit(mb, (1.0, .125, .895), (0, 0, -.450), "PAL_FieldstoneDark")
    zs = [0, -.185, -.420, -.640, -.900]
    for i, (hi, lo) in enumerate(zip(zs, zs[1:])): _course(mb, rng, 0, -.5, .5, 0, .165 + .012 * i, lo, hi, 3 + (i + seed) % 2, 0)
    return mb.build_object(name)


def footing_a(name="SM_Prop_FootingA"): return _footing(name, 7)


def footing_b(name="SM_Prop_FootingB"): return _footing(name, 20)


def footing_pier(name="SM_Prop_FootingPier"):
    """Eckpfeiler zur Sockelmauer: Laeufer und Binder im Wechsel, etwas breiter als die Mauer."""
    mb = MeshBuilder(); rng = random.Random(33); zs = [0, -.16, -.34, -.53, -.71, -.90]; bit(mb, (.19, .19, .895), (0, 0, -.450), "PAL_FieldstoneDark")
    for i, (hi, lo) in enumerate(zip(zs, zs[1:])):
        w = .125 + .004 * i; m = ("PAL_Fieldstone", "PAL_FieldstoneLight", "PAL_FieldstoneDark")
        if i % 3 == 0: block(mb, rng, (-w, -w, lo + .003), (w, w, hi - .004), m[i % 3], .008, .010); continue
        c = rng.uniform(-.03, .03)
        for a, b in ((-w, c - .004), (c + .004, w)):
            lo3, hi3 = ((a, -w, lo + .003), (b, w, hi - .004)) if i % 2 else ((-w, a, lo + .003), (w, b, hi - .004)); block(mb, rng, lo3, hi3, m[rng.randrange(3)], .007, .009)
    return mb.build_object(name)


def door_step(name="SM_Prop_DoorStep"):
    """Tuerstufe: zwei Trittplatten mit Ueberstand auf Feldstein, 1.16 m breit, 0.36 m tief, reicht 0.9 m nach unten ins Gelaende. Pivot = Mitte der Trittflaeche."""
    mb = MeshBuilder(); rng = random.Random(58); bit(mb, (1.02, .27, .84), (0, .01, -.475), "PAL_FieldstoneDark")
    zs = [-.062, -.225, -.41, -.64, -.900]
    for i, (hi, lo) in enumerate(zip(zs, zs[1:])): _course(mb, rng, 0, -.545, .545, .008, .300 + .008 * i, lo, hi, 3 + i % 2, 0)
    block(mb, rng, (-.580, -.182, -.062), (.095, .180, 0), "PAL_FieldstoneLight", .004, .010); block(mb, rng, (.101, -.180, -.064), (.580, .180, -.001), "PAL_Fieldstone", .004, .010)
    for p, r in (((-.50, .12, -.004), .040), ((.40, -.150, -.045), .034)): K.moss(mb, rng, p, r, .35)
    return mb.build_object(name)


def flue_pipe(name="SM_Prop_FluePipe"):
    """Ofenrohr im Haus, 0.5 m lang, stapelbar: Mantel mit Falznaht, Muffe unten mit zwei Schrauben. Pivot unten Mitte."""
    mb = MeshBuilder(); cyl(mb, (0, 0, 0), (0, 0, .5), .054, None, IRON, 18); turn(mb, [(.054, -.004), (.060, 0), (.060, .034), (.054, .038)], GREY, at((0, 0, 0)), 18)
    bit(mb, (.008, .006, .46), (0, .055, .27), IRON)
    for x in (-1, 1): stud(mb, (x * .060, 0, .017), (x, 0, 0), .007, .005, IRON)
    return mb.build_object(name)


def flue_cap(name="SM_Prop_FlueCap"):
    """Kamin ueber dem Dach: Rohr mit Bleikragen (der Kegel steckt in der Dachflaeche, passt darum auf jede Neigung), Muffen, Regenhut auf drei Buegeln,
    Russ am Rand. Pivot = Durchstosspunkt durch die Dachflaeche."""
    mb = MeshBuilder(); cyl(mb, (0, 0, -.30), (0, 0, .74), .074, None, IRON, 18)
    turn(mb, [(.285, -.20), (.150, .02), (.092, .115), (.082, .165), (.074, .17)], GREY, at((0, 0, 0)), 20); turn(mb, [(.074, .150), (.090, .153), (.090, .175), (.074, .178)], IRON, at((0, 0, 0)), 18)
    for z in (.42, .70): turn(mb, [(.074, z - .018), (.083, z - .013), (.083, z + .013), (.074, z + .018)], GREY if z < .5 else IRON, at((0, 0, 0)), 18)
    turn(mb, [(0, .742), (.060, .742), (.066, .748), (.060, .752), (0, .752)], "PAL_Ash", at((0, 0, 0)), 18)
    for k in range(3): q = polar(TAU * k / 3 + .35, .078); tube(mb, [V((q[0], q[1], .66)), V((q[0] * 1.05, q[1] * 1.05, .78)), V((q[0] * 1.45, q[1] * 1.45, .872))], .006, GREY, 6)
    turn(mb, [(0, .925), (.060, .915), (.150, .868), (.152, .876), (.062, .935), (.020, .962), (0, .966)], IRON, at((0, 0, 0)), 20)
    return mb.build_object(name)


ALL = [flue_pipe, flue_cap, footing_a, footing_b, footing_pier, door_step, raised_bed, garden_stage1, garden_stage2, garden_stage3, wood_stack, signpost, flagpole, flag, sun_sail, birdhouse, mailbox, mail_letters, mail_flag, planter, grill_stone]
