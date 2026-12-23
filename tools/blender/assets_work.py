"""Werkplatz, Lager und Lieferung: Saegebock, Lagerkiste (leer/voll), Werkbank, Abwurfkiste, Reparatur-Markierung,
Anschlagbrett, Waescheleine. Jede Funktion gibt ein Objekt zurueck. Konventionen wie stylekit: Meter, Z-up, Front -Y,
Pivot Boden-Mitte. Nur Palettenmaterial PAL_*. Gebautes ist kantig und aus einzelnen Brettern, Gedrehtes, Stoff und Seil sind glatt (cozykit).
Aufruf ueber tools/blender/export_work.py oder export_cozy.py."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
import cozykit as K
import assets_furn as F
from cozykit import V, UP, TAU, polar, rx, ry, rz, at, plank, bit, stud, tube, turn, cyl, sheet, slab, spline

FRESH, DARK, OLD, RED = "PAL_WoodFresh", "PAL_WoodDark", "PAL_WoodWeathered", "PAL_WoodRed"
IRON, GREY, BRASS, STEEL = "PAL_MetalDark", "PAL_MetalGrey", "PAL_Brass", "PAL_Steel"
X_AX = Vector((1, 0, 0))

def _shavings(mb, rng, pts):
    """Hobelspaene: kleine helle Locken."""
    for x, y, z in pts: a = rng.uniform(0, 6); c = V((x, y, z + .010)); d = polar(a); tube(mb, [c + d * (.0045 * q) + V((0, 0, .009 * math.sin(q * 1.15))) + V((-d.y, d.x, 0)) * .009 * math.cos(q * 1.15) for q in range(7)], .0034, "PAL_WoodEnd", 4, flat=.3, side=d)

def _saw(mb, M, L=.40):
    """Fuchsschwanz (lokal XZ, Front -Y): Griff links bei x = 0, Blatt nach +X, mit Zaehnen."""
    n = 16; teeth = []
    for i in range(n): x = .055 + (L - .055) * i / n; w = (L - .055) / n; teeth += [(x, -.050 + .0), (x + w * .5, -.057)]
    slab(mb, teeth + [(L, -.050), (L, -.010), (.055, .045)], .0022, STEEL, M @ at((0, .0011, 0), rx(90)))
    slab(mb, [(-.055, -.050), (-.020, -.062), (.055, -.052), (.075, -.020), (.070, .020), (.058, .050), (.010, .056), (-.020, .066), (-.050, .058), (-.040, .030), (-.052, -.010)], .020, RED, M @ at((0, .010, 0), rx(90)), .004)
    slab(mb, [(-.026, -.030), (.018, -.032), (.026, -.010), (.018, .026), (-.016, .032), (-.024, .010)], .0215, DARK, M @ at((0, .01075, 0), rx(90))); [stud(mb, M @ V((x, -.010, z)), M.to_3x3() @ V((0, -1, 0)), .006, .002, BRASS) for x, z in ((.045, -.034), (.050, .028))]

def _hammer(mb, M, L=.30):
    """Schreinerhammer (Stiel entlang lokal Z, Kopf oben, Bahn nach +X)."""
    tube(mb, [M @ V((0, 0, z)) for z in (0, L * .25, L * .5, L * .8, L)], [.013, .0145, .0115, .010, .0105], FRESH, 9); turn(mb, [(.0, -.055), (.014, -.055), (.016, -.050), (.016, -.036), (.012, -.028), (.013, .012), (.0, .012)], STEEL, M @ at((0, 0, L - .014), ry(-90)), 12)
    slab(mb, [(.010, -.012), (.050, -.005), (.066, -.018), (.056, .006), (.010, .013)], .018, STEEL, M @ at((0, .009, L - .014), rx(90)), .003)

# --- Saegebock ------------------------------------------------------------------------------------------------
def sawhorse(name="SM_Prop_Sawhorse"):
    """Saegebock (ca. 1.15 x 0.75 x 0.86 m): zwei X-Boecke aus Kantholz, verbolzt, Laengsholme; in der Gabel liegt ein Stamm mit Rinde, halb durchgesaegt,
    die Buegelsaege steckt im Schnitt. Am Boden abgesaegte Rollen, gespaltene Scheite, Saegemehl und Spaene; am Holm haengen Handschuhe."""
    mb = MeshBuilder(); rng = random.Random(6); H = .78; zx = .50; hw = .30
    for xc in (-.32, .32):
        for k, s in enumerate((-1, 1)): b = V((xc + (k - .5) * .060, s * hw, 0)); t = V((xc + (k - .5) * .060, -s * hw * (H - zx) / zx, H)); d = (t - b); sec = [(b.y - .036, 0), (b.y + .036, 0), (t.y + .036, H), (t.y - .036, H)]; slab(mb, sec, .056, (FRESH, OLD)[(k + (xc > 0)) % 2], Matrix(((0, 0, 1, b.x - .028), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))), .005)
        for q in (-1, 1): stud(mb, (xc + q * .058, 0, zx), (q, 0, 0), .017, .010, IRON, 6); K.ring(mb, [(.017, 0), (.026, 0), (.026, .003), (.017, .003)], GREY, at((xc + q * .058, 0, zx), ry(90 * q)), 12)
    for s in (-1, 1):
        y = s * (hw * (1 - .20 / zx) + .036 + .012); plank(mb, (.86, .024, .085), (0, y, .20), OLD if s < 0 else FRESH, None, rot=rx(s * 31)); [stud(mb, (x + q, y + s * .012, .200 + .015 * (q > 0)), (0, s, .5), .007, .004, IRON) for x in (-.32, .32) for q in (-.018, .018)]
    zl = zx + .150; r = .088                                                                                    # Stamm in der Gabel, Saegeschnitt bei x = 0.47
    K.log(mb, (-.530, 0, zl), (.448, .004, zl), r, r * .96, rng, segs=15, wob=.05); K.log(mb, (.453, .004, zl), (.652, .006, zl - .002), r * .96, r * .95, rng, segs=15, wob=.05); cyl(mb, (.446, .004, zl - .02), (.455, .004, zl - .02), r * .60, None, "PAL_WoodEnd", 14)
    tube(mb, [(-.20, -.05, zl + .06), (-.215, -.085, zl + .115), (-.245, -.10, zl + .15)], [.024, .019, .016], "PAL_Bark", 8, cap="PAL_WoodEnd")
    bx = .4505; zb = zl + .035; bit(mb, (.0022, .66, .026), (bx, .02, zb), STEEL); n = 30; [bit(mb, (.0024, .010, .010), (bx, -.29 + k * .0214, zb - .014), STEEL, rx(45)) for k in range(n)]      # Buegelsaege steckt im Schnitt
    tube(mb, spline([(bx, -.305, zb - .02), (bx, -.310, zb + .06), (bx, -.27, zb + .15), (bx, -.10, zb + .185), (bx, .18, zb + .180), (bx, .33, zb + .10), (bx, .345, zb - .02)], 3), .0095, "PAL_EnamelRed", 9); [stud(mb, (bx + .004, y, zb), (1, 0, 0), .009, .005, GREY) for y in (-.303, .343)]; tube(mb, [(bx, -.312, zb + .03), (bx, -.302, zb + .10), (bx, -.272, zb + .150)], .0135, "PAL_Coffee", 9)
    for x, y, rr, L, a in ((.42, -.20, .078, .235, 0), (.30, .24, .070, .215, 30)): K.log(mb, (x, y, 0), (x + .004, y, L), rr, rr * .97, rng, segs=14, wob=.05)
    K.log(mb, (-.53, -.255, .072), (-.33, -.335, .072), .072, .070, rng, segs=14, wob=.05); K.split(mb, (.02, -.30, .035), .26, .075, rz(14), rng); K.split(mb, (.06, -.235, .040), .25, .070, rz(-20) @ rx(110), rng); K.split(mb, (-.12, .25, .035), .27, .070, rz(8), rng)
    turn(mb, [(.155, 0), (.10, .010), (.04, .024), (0, .028)], "PAL_WoodEnd", at((.455, .02, 0)) @ Matrix.Diagonal((.72, 1.25, 1, 1)), 16, sharp=None, wob=.16, rng=rng); turn(mb, [(.09, 0), (.04, .010), (0, .013)], "PAL_WoodEnd", at((.52, -.17, 0)), 12, sharp=None, wob=.2, rng=rng)
    _shavings(mb, rng, [(.33, -.06, 0), (.24, -.12, 0), (.55, .20, .0), (.18, -.02, 0), (.30, .06, .0)])
    for s in (-1, 1):                                                                                           # Handschuhe ueber dem vorderen Holm
        M = at((-.06 + s * .055, -.268, .225), rz(s * 5) @ rx(-10)); K.softbox(mb, (.080, .026, .110), "PAL_Leather", M @ at((0, 0, -.030)), .012, 2); K.softbox(mb, (.090, .034, .040), "PAL_WoolOchre", M @ at((0, 0, .034)), .012, 2)
        for k in range(4): tube(mb, [M @ V((-.030 + .020 * k, 0, -.078)), M @ V((-.031 + .0205 * k, -.004, -.125 - .008 * (k in (1, 2))))], [.0125, .0105], "PAL_Leather", 7)
        tube(mb, [M @ V((s * .034, 0, -.030)), M @ V((s * .052, -.003, -.060)), M @ V((s * .056, -.003, -.082))], [.0125, .0125, .010], "PAL_Leather", 7)
    return mb.build_object(name)

# --- Lagerkiste -----------------------------------------------------------------------------------------------
CRATE = dict(W=0.78, D=0.45, H=0.48, t=0.022, oy=-0.065)

def _crate_body(mb, rng):
    """Offene Bretterkiste auf Kufen: Boden, je Seite drei Bretter mit Fugen, Eckleisten, Eckwinkel aus Blech, Schablonen-Feld, Seilgriffe, Scharniere; der Deckel
    lehnt hinten an, innen haengt ein Lagerzettel. Alles innerhalb 0.80 x 0.60 x 0.60 m (Quader des Spiels)."""
    W, D, H, t, oy = (CRATE[k] for k in ("W", "D", "H", "t", "oy")); z0 = .035; g = .008; bh = (H - z0 - 2 * g) / 3; yf = oy - D / 2
    for x in (-.28, .28): mb.box((.07, D - .02, z0), loc=(x, oy, z0 / 2), mat=DARK, bevel=.005)
    for k in range(4): plank(mb, (W - 2 * t, (D - 2 * t) / 4 - .003, .018), (0, oy - D / 2 + t + (D - 2 * t) / 4 * (k + .5), z0 + .010), OLD, rng)
    for i in range(3):
        z = z0 + bh / 2 + i * (bh + g)
        for s in (-1, 1): plank(mb, (W, t, bh), (0, oy + s * (D / 2 - t / 2), z), (FRESH, OLD, FRESH, RED, FRESH)[(i * 2 + (s > 0)) % 5], rng, wild=.6); plank(mb, (t, D - 2 * t, bh), (s * (W / 2 - t / 2), oy, z), (OLD, FRESH, FRESH)[(i + (s > 0)) % 3], rng, wild=.6)
    for sx in (-1, 1):
        x = sx * (W / 2 - .034)
        for s in (-1, 1): plank(mb, (.056, .016, H - z0), (x, oy + s * (D / 2 + .008), (H + z0) / 2), DARK); [stud(mb, (x + q, oy + s * (D / 2 + .016), z0 + bh / 2 + i * (bh + g)), (0, s, 0), .006, .003, IRON) for i in range(3) for q in (-.013, .013)]
        for z in (z0 + .030, H - .030): bit(mb, (.080, .004, .050), (sx * (W / 2 - .036), yf - .0175, z), IRON); bit(mb, (.004, .060, .050), (sx * (W / 2 + .002), yf + .012, z), IRON); stud(mb, (sx * (W / 2 + .004), yf + .024, z), (sx, 0, 0), .006, .003, GREY)
        xo = sx * (W / 2 + .001); zh = H - bh / 2 - .01; [turn(mb, [(.013, 0), (.013, .004), (.008, .008)], IRON, at((xo, oy + q * .078, zh), ry(90 * sx)), 10) for q in (-1, 1)]
        tube(mb, spline([(xo, oy - .078, zh), (xo + sx * .0085, oy - .080, zh - .012), (xo + sx * .0085, oy - .050, zh - .075), (xo + sx * .0085, oy + .050, zh - .075), (xo + sx * .0085, oy + .080, zh - .012), (xo, oy + .078, zh)], 3), .0085, "PAL_Rope", 7)
    zm = z0 + bh * 1.5 + g                                                                                      # Schablone: Tanne im Kreis, Striche
    [bit(mb, (.10, .0015, .006), (s * .13, yf - .0005, zm + q), "PAL_CrateStencil") for s in (-1, 1) for q in (-.022, 0, .022)]; K.ring(mb, [(.046, 0), (.053, 0), (.053, .0016), (.046, .0016)], "PAL_CrateStencil", at((0, yf + .0002, zm), rx(90)), 22)
    for k in range(3): slab(mb, [(-.026 + .005 * k, -.026 + .018 * k), (.026 - .005 * k, -.026 + .018 * k), (0, .008 + .013 * k)], .0016, "PAL_CrateStencil", at((0, yf + .0002, zm), rx(90)))
    bit(mb, (.05, .006, .055), (0, yf - .003, H - .040), IRON); tube(mb, [(-.014, yf - .006, H - .030), (-.014, yf - .018, H - .036), (.014, yf - .018, H - .036), (.014, yf - .006, H - .030)], .0045, GREY, 6)
    a = math.radians(78); u = V((0, -math.cos(a), math.sin(a))); n = V((0, math.sin(a), math.cos(a))); lt = .018; Ll = .60 / math.sin(a) - .012; base = V((0, oy + D / 2 + .016 + (H + .002) * math.cos(a) / math.sin(a) + lt / 2 + .003, .004)); R = Matrix((u, X_AX, n)).transposed(); bw = Ll / 4
    for k in range(4): plank(mb, (bw - .005, W, lt), base + u * (bw * (k + .5)), (FRESH, OLD, FRESH, FRESH)[k], None, rot=R)
    for sx in (-1, 1): plank(mb, (Ll - .04, .055, .018), base + u * (Ll / 2) + X_AX * (sx * .27) + n * (lt / 2 + .009), DARK, None, rot=R); [stud(mb, base + u * (bw * (k + .5)) + X_AX * (sx * .27) + n * (lt / 2 + .018), n, .006, .003, IRON) for k in range(4)]
    P = at(base + u * (Ll - .030) - n * (lt / 2 + .001) + X_AX * .20, Matrix((X_AX, u, -n)).transposed()); return P

def storage_crate(name="SM_Prop_StorageCrate"):
    """Lagerkiste, leer (0.80 x 0.60 x 0.60 m): etwas Stroh, ein vergessener Seilring und ein Lagerzettel am Deckel."""
    mb = MeshBuilder(); rng = random.Random(16); P = _crate_body(mb, rng); oy = CRATE["oy"]; K.coil(mb, (.18, oy + .02, .056), .085, .009, 4, rng=rng)
    for k in range(26): a = rng.uniform(0, TAU); c = V((rng.uniform(-.30, .30), oy + rng.uniform(-.15, .15), .058 + rng.uniform(0, .014))); d = polar(a, .055); mb.beam(c - d, c + d + UP * rng.uniform(-.004, .008), .0045, .0025, mat="PAL_GrassDry", bevel=0)
    K.paper(mb, None, .11, .055, M=P, lines=2); return _crate_fit(mb.build_object(name))

def _crate_fit(ob):
    vs = ob.data.vertices; e = [(min(v.co[i] for v in vs), max(v.co[i] for v in vs)) for i in range(3)]; tgt = ((-.40, .40), (-.30, .30), (0, .60))
    for i in (0, 1):
        k = (tgt[i][1] - tgt[i][0]) / (e[i][1] - e[i][0]); assert .93 < k < 1.07, (ob.name, i, e)
        for v in vs: v.co[i] = tgt[i][0] + (v.co[i] - e[i][0]) * k
    return ob

def storage_crate_full(name="SM_Prop_StorageCrateFull", seed=17):
    """Dieselbe Lagerkiste, gefuellt: links Scheite und Bretter, rechts ein zugebundener Jutesack, davor Aepfel im Korb, Einmachglaeser, eine zusammengelegte Wolldecke
    und eine Seilrolle; Bretter und Sackhals ragen ueber den Rand."""
    mb = MeshBuilder(); rng = random.Random(seed); P = _crate_body(mb, rng); oy = CRATE["oy"]; H = CRATE["H"]; yb = oy + CRATE["D"] / 2 - .022
    bit(mb, (.70, .38, .24), (0, oy, .18), OLD)                                                                # Fuellung unter dem Kram (nicht sichtbar bis 0.30)
    for k in range(4): K.split(mb, (-.255 + .080 * k, oy - .085, .350 + .008 * (k % 2)), .20, .062, rz(90 + rng.uniform(-6, 6)) @ rx((20, 170, 60, 200)[k]), rng)
    for k in range(3): K.split(mb, (-.215 + .085 * k, oy - .080, .420), .19, .060, rz(90 + rng.uniform(-8, 8)) @ rx((150, 30, 190)[k]), rng)
    K.log(mb, (-.305, oy + .055, .335), (-.02, oy + .060, .340), .040, .036, rng, segs=12); K.log(mb, (-.30, oy + .080, .405), (-.04, oy + .075, .410), .036, .034, rng, "PAL_BirchBark", segs=12)
    for x, L, m in ((-.27, .56, FRESH), (-.155, .595, OLD)): mb.box((.10, .020, L - .30), loc=(x, yb - .022, .30 + (L - .30) / 2), mat=m, bevel=.003, rot=rx(-3) @ ry(2))
    M = at((.235, oy + .055, .285), rz(20) @ ry(5)); turn(mb, [(.100, 0), (.128, .040), (.128, .13), (.100, .205), (.045, .245), (.034, .255), (.044, .268), (.070, .292), (.062, .296), (0, .270)], "PAL_Canvas", M, 18, sharp=None, wob=.07, rng=rng); [K.ring(mb, [(.034, z - .006), (.043, z), (.034, z + .006)], "PAL_Rope", M, 12) for z in (.250, .261)]     # Sack
    tube(mb, [M @ V(q) for q in spline([(.03, -.028, .255), (.055, -.055, .235), (.045, -.085, .195), (.055, -.10, .160)], 2)], .005, "PAL_Rope", 5)
    c = V((.075, oy - .105, .300)); turn(mb, [(0, 0), (.066, 0), (.080, .05), (.084, .10), (.090, .102), (.090, .114), (.078, .114), (.072, .06), (0, .06)], "PAL_Rope", at(c), 18)          # Korb mit Aepfeln
    for a, r, z in ((0, .040, .108), (1.6, .040, .112), (3.1, .040, .106), (4.7, .038, .110), (.8, .004, .145)): q = c + polar(a, r, z); turn(mb, [(0, -.020), (.014, -.024), (.026, -.010), (.028, .006), (.018, .022), (.006, .020), (0, .014)], ("PAL_EnamelRed", "PAL_FlowerYellow", "PAL_EnamelRed", "PAL_LeafBirch", "PAL_EnamelRed")[int(a * 1.1) % 5], at(q, rx(14 * a)), 11, sharp=None); tube(mb, [q + V((0, 0, .014)), q + V((.004, 0, .032))], .0016, "PAL_Bark", 4)
    K.jar(mb, (.200, oy - .130, .300), .037, .115, "PAL_MushroomCap", cloth="PAL_WoolBlue"); K.jar(mb, (.285, oy - .115, .300), .035, .100, "PAL_Leaf", cloth="PAL_WoolOchre")
    for k in range(3): K.softbox(mb, (.19, .115, .024), ("PAL_WoolGreen", "PAL_WoolCream", "PAL_WoolGreen")[k], at((.06, oy + .110, .400 + .023 * k), rz(3 * k - 3)), .010, 2, .003)
    bit(mb, (.20, .13, .09), (.06, oy + .110, .343), FRESH); K.paper(mb, None, .11, .055, M=P, lines=2); return _crate_fit(mb.build_object(name))

# --- Werkbank -------------------------------------------------------------------------------------------------
def workbench(name="SM_Prop_Workbench"):
    """Schwere Werkbank (1.6 x 0.7 x 0.9 m, Rueckwand bis 1.48 m): Beine 90 mm mit Zapfen, Bohlenplatte, Schublade, Ablage mit Werkzeugkasten, Farbdosen und Kiste;
    Schraubstock mit eingespanntem Holzvogel, Hobel mit Spaenen; Werkzeugwand mit Umriss-Schatten: Hammer, Fuchsschwanz, Schraubendreher, Zange, Winkel, Seil,
    dazu Regal mit Schraubenglaesern, Klemmlampe, Kaffee und Skizze."""
    mb = MeshBuilder(); rng = random.Random(29); top = .90; pt = .06; lh = top - pt; lx, ly, lw = .70, .28, .09; yb = ly + lw / 2
    for sx in (-1, 1):
        for sy in (-1, 1): mb.box((lw, lw, lh), loc=(sx * lx, sy * ly, lh / 2), mat=DARK, bevel=.007); [stud(mb, (sx * lx + q, sy * (ly + lw / 2), lh - .055 - q), (0, sy, 0), .010, .005, GREY) for q in (-.018, .018)]
        plank(mb, (.032, 2 * ly - lw, .12), (sx * (lx + lw / 2 - .022), 0, lh - .062), DARK); plank(mb, (.045, 2 * ly - lw, .07), (sx * lx, 0, .245), DARK)
    for sy in (-1, 1): plank(mb, (2 * lx - lw, .032, .12), (0, sy * (ly + lw / 2 - .022), lh - .062), DARK)
    plank(mb, (.46, .018, .096), (.26, -yb + .004, lh - .062), FRESH); K.handle(mb, (.19, -yb - .005, lh - .058), (.33, -yb - .005, lh - .058), (0, -.026, 0), .005, IRON)
    pw = .225; yf = yb - 3 * pw - .01
    for k in range(3): mb.box((1.60, pw, pt), loc=(0, yb - pw / 2 - k * (pw + .005), top - pt / 2 + (.0, .0008, -.0005)[k]), mat=FRESH, bevel=.007); [cyl(mb, (s * .74, yb - pw / 2 - k * (pw + .005) + q, top - .004), (s * .74, yb - pw / 2 - k * (pw + .005) + q, top + .0012), .011, None, DARK, 10) for s in (-1, 1) for q in (-.055, .055)]
    for y in (-.19, -.064, .062, .188): plank(mb, (1.44, .118, .024), (0, y, .292), OLD, rng)
    zs = .305; M = at((.40, -.03, zs), rz(-6)); mb.box((.42, .20, .145), loc=M @ V((0, 0, .0745)), mat="PAL_EnamelRed", bevel=.006, rot=rz(-6)); mb.box((.424, .204, .028), loc=M @ V((0, 0, .150)), mat="PAL_EnamelRed", bevel=.006, rot=rz(-6)); K.bit_m(mb, (.426, .206, .004), M @ at((0, 0, .134)), IRON)       # Werkzeugkasten
    for s in (-1, 1): K.bit_m(mb, (.030, .010, .046), M @ at((s * .13, -.103, .132)), GREY)
    tube(mb, [M @ V(q) for q in ((-.09, 0, .162), (-.085, 0, .195), (.085, 0, .195), (.09, 0, .162))], .007, IRON, 7); K.bit_m(mb, (.12, .001, .045), M @ at((0, -.1012, .066)), "PAL_Paper")
    for x, y, c in ((-.08, -.03, "PAL_EnamelGreen"), (.055, .02, "PAL_FlowerYellow"), (-.01, .13, "PAL_EnamelBlue")): turn(mb, [(.055, 0), (.058, .003), (.055, .007), (.055, .020, "PAL_Paper"), (.055, .090, GREY), (.055, .118), (.0585, .120), (.0585, .126), (.050, .126), (.048, .121, c), (0, .121)], GREY, at((x, y, zs)), 18); tube(mb, [(x + math.cos(t) * .057, y - .010 - .050 * math.sin(t) * .8, zs + .108 - .055 * math.sin(t)) for t in [math.pi * k / 8 for k in range(9)]], .0022, IRON, 4); [tube(mb, [(x + dx, y - .0555 + abs(dx) * .3, zs + .124), (x + dx, y - .058 + abs(dx) * .3, zs + .124 - L)], [.004, .005], c, 5) for dx, L in ((-.016, .05), (.004, .078), (.02, .035))]
    for q in range(3): [plank(mb, (.36, .014, .060), (-.42, s * .13 + .0, zs + .034 + q * .068), (OLD, FRESH)[(q + (s > 0)) % 2], rng) for s in (-1, 1)]; [plank(mb, (.014, .246, .060), (-.42 + s * .173, 0, zs + .034 + q * .068), OLD, rng) for s in (-1, 1)]    # Restekiste
    for x, y, a, L in ((-.52, -.05, 4, .34), (-.46, .04, -5, .29), (-.38, -.04, 7, .32), (-.33, .05, 3, .25)): mb.box((.055, .022, L), loc=(x, y, zs + L / 2 + .004), mat=(FRESH, RED, OLD)[int(abs(a)) % 3], bevel=.002, rot=ry(a) @ rz(20 * a))
    # Rueckwand
    for sx in (-1, 0, 1): plank(mb, (.07, .030, .98), (sx * .66, yb + .015, .99), DARK)
    yp = yb - .020
    for k in range(3): plank(mb, (1.42, .020, .183), (0, yb - .010, top + .007 + .0915 + k * .189), (OLD, FRESH, OLD)[k], None); [stud(mb, (s * .66, yp, top + .10 + k * .189 + q), (0, -1, 0), .006, .003, IRON) for s in (-1, 1) for q in (-.05, .05)]
    peg = lambda x, z: (cyl(mb, (x, yp + .002, z), (x, yp - .042, z + .006), .006, None, FRESH, 8))
    M = at((.345, yp - .022, 1.105)); _hammer(mb, M, .27); [peg(.345 + s * .026, 1.105 + .27 - .040) for s in (-1, 1)]
    M = at((-.20, yp - .014, 1.375), ry(4)); _saw(mb, M, .44); peg(-.20, 1.385); peg(.12, 1.345)
    for k, (c, L) in enumerate((("PAL_EnamelRed", .17), ("PAL_FlowerYellow", .15), ("PAL_EnamelBlue", .19), ("PAL_EnamelRed", .14))): x = .455 + .040 * k; turn(mb, [(0, 0), (.011, .002), (.013, .012), (.011, .030), (.013, .062), (.009, .072), (0, .074)], c, at((x, yp - .026, 1.395)), 10); cyl(mb, (x, yp - .026, 1.397), (x, yp - .026, 1.395 - L * .62), .0032, None, STEEL, 6)
    bit(mb, (.19, .040, .012), (.515, yp - .020, 1.383), FRESH)
    slab(mb, [(0, 0), (.028, 0), (.028, .15), (.17, .15), (.17, .178), (0, .178)], .004, STEEL, at((-.40, yp - .004, 1.13), rx(90))); bit(mb, (.030, .014, .178), (-.386, yp - .010, 1.219), RED)
    M = at((.52, yp - .012, 1.20)); [tube(mb, [M @ V(q) for q in ((s * .004, 0, .055), (s * .010, 0, .03), (-s * .004, 0, .008), (-s * .020, 0, -.03), (-s * .022, 0, -.095))], [.006, .009, .009, .0085, .007], IRON, 8) for s in (-1, 1)]; stud(mb, M @ V((0, -.008, .010)), (0, -1, 0), .009, .004, STEEL, 10); [tube(mb, [M @ V((s * .019, -.001, -.030)), M @ V((s * .022, -.001, -.092))], .0098, "PAL_EnamelRed", 8) for s in (-1, 1)]; peg(.52, 1.235)
    Mr = at((-.545, yp - .012, 1.255), rx(90)); [K.ring(mb, [(r - .007, -.007 + q), (r, -.012 + q), (r + .007, -.007 + q), (r + .007, .005 + q), (r - .007, .005 + q)], "PAL_Rope", Mr, 22) for r, q in ((.075, 0), (.066, .013), (.080, .012))]; peg(-.545, 1.322)
    zr = 1.055; plank(mb, (.50, .095, .016), (.42, yp - .048, zr), FRESH); [slab(mb, [(0, 0), (-.075, 0), (0, -.075)], .014, DARK, Matrix(((0, 0, 1, x - .007), (1, 0, 0, yp), (0, 1, 0, zr - .008), (0, 0, 0, 1)))) for x in (.22, .62)]     # Regal mit Glaesern
    for k, c in enumerate((GREY, BRASS, "PAL_MetalRust", "PAL_Copper", GREY)): K.jar(mb, (.215 + .076 * k, yp - .052, zr + .008), .030, .072, c, "PAL_EnamelRed" if k % 2 else BRASS, .55, label=True)
    # Schraubstock mit Schnitzerei
    vx = -.50; yv = yf + .105; mb.box((.17, .15, .020), loc=(vx, yv, top + .010), mat=IRON, bevel=.004); turn(mb, [(.062, 0), (.058, .012), (.046, .020), (.046, .034)], IRON, at((vx, yv, top + .018)), 18); [stud(mb, (vx + a * .066, yv + b * .055, top + .020), (0, 0, 1), .009, .006, GREY) for a in (-1, 1) for b in (-1, 1)]
    zj = top + .125; mb.box((.095, .115, .062), loc=(vx, yv + .010, top + .081), mat="PAL_EnamelBlue", bevel=.007); mb.box((.150, .034, .062), loc=(vx, yv - .040, zj), mat="PAL_EnamelBlue", bevel=.006); gap = .040; ym = yv - .057 - gap; mb.box((.150, .034, .115), loc=(vx, ym - .017, zj - .026), mat="PAL_EnamelBlue", bevel=.006); bit(mb, (.052, .11, .036), (vx, ym + .035, top + .073), GREY)
    [bit(mb, (.146, .007, .030), (vx, y, zj + .017), STEEL) for y in (yv - .0595, ym + .0025)]
    zsp = top + .073; cyl(mb, (vx, ym - .030, zsp), (vx, ym - .072, zsp), .015, None, STEEL, 12); cyl(mb, (vx - .075, ym - .058, zsp - .030), (vx + .075, ym - .058, zsp + .030), .0065, None, STEEL, 8); [K.ball(mb, (vx + s * .077, ym - .058, zsp + s * .031), .010, STEEL, 8, 5) for s in (-1, 1)]
    c = V((vx, yv - .057 - gap / 2, zj + .010)); mb.box((.058, gap - .001, .060), loc=c, mat=FRESH, bevel=.003); turn(mb, [(0, -.060), (.016, -.050), (.027, -.018), (.026, .012), (.015, .042), (0, .052)], FRESH, at(c + V((.002, 0, .066)), ry(68)), 9, sharp=20); K.ball(mb, c + V((.050, 0, .100)), .021, FRESH, 8, 5); turn(mb, [(.007, 0), (0, .022)], "PAL_WoolOchre", at(c + V((.067, 0, .101)), ry(96)), 6); slab(mb, [(-.045, .0), (.0, -.010), (.0, .010), (-.050, .018)], .012, FRESH, at(c + V((-.036, .006, .058)), rx(90) @ rz(-20))) ; [K.ball(mb, c + V((.056, s * .017, .106)), .0035, "PAL_Coffee", 5, 3) for s in (-1, 1)]      # geschnitzter Vogel
    # Auf der Platte: Hobel, Spaene, Skizze, Bleistift, Kaffee, Lampe
    M = at((-.06, -.08, top), rz(-24)); mb.box((.235, .062, .046), loc=M @ V((0, 0, .024)), mat=RED, bevel=.005, rot=rz(-24)); tube(mb, [M @ V(q) for q in spline([(-.075, 0, .044), (-.092, 0, .072), (-.080, 0, .098), (-.052, 0, .102)], 2)], [.011, .013, .013, .012, .012, .011, .009], DARK, 8); K.ball(mb, M @ V((.082, 0, .058)), .017, DARK, 10, 6); mb.box((.070, .046, .005), loc=M @ V((.006, 0, .070)), mat=STEEL, bevel=.001, rot=rz(-24) @ ry(48)); mb.box((.048, .044, .020), loc=M @ V((.004, 0, .062)), mat=FRESH, bevel=.002, rot=rz(-24) @ ry(48))
    mb.box((.50, .105, .022), loc=(-.03, -.245, top + .011), mat=FRESH, bevel=.002, rot=rz(-3)); _shavings(mb, rng, [(.06, -.145, top), (.10, -.20, top + .022), (.02, -.215, top + .022), (.135, -.12, top), (-.18, -.10, top), (.04, -.09, top), (-.10, -.23, top + .022)])
    K.paper(mb, (.36, -.13, top), .24, .17, 9, "PAL_Paper", .02, 0); Mp = at((.36, -.13, top + .0024), rz(9)); [K.bit_m(mb, (a, b, .0008), Mp @ at((x, y, 0))
        , "PAL_EnamelBlue") for a, b, x, y in ((.13, .0025, -.01, -.045), (.13, .0025, -.01, .030), (.0025, .078, -.075, -.008), (.0025, .078, .055, -.008), (.07, .002, -.01, .058), (.0025, .04, -.01, .010))]
    K.pencil(mb, (.40, -.20, top), 30, .15, "PAL_SignalRed", .0045); K.mug(mb, (.60, -.18, top), "PAL_EnamelGreen", "PAL_Enamel", -35, .037, .076); K.tin(mb, (.16, .12, top), .040, .10, GREY, "PAL_EnamelRed", True); [cyl(mb, (.16 + .012 * k - .012, .12, top + .03), (.16 + .034 * k - .034, .12 + .012 * (k % 2), top + .185), .004, None, (FRESH, "PAL_FlowerYellow", RED)[k], 6) for k in range(3)]
    p = V((.735, yb - .02, 1.20)); bit(mb, (.035, .045, .055), p, IRON); tube(mb, [p + V(q) for q in spline([(0, 0, .02), (.012, -.03, .12), (-.02, -.10, .205), (-.07, -.17, .200)], 3)], .0055, BRASS, 7); L = at(p + V((-.075, -.178, .195)), rx(-30) @ ry(18)); turn(mb, [(0, .036), (.015, .034), (.019, .022), (.032, .004), (.062, -.040), (.064, -.044), (.060, -.044), (.030, -.002), (0, .004)][::-1], "PAL_EnamelGreen", L, 18); turn(mb, [(0, -.036), (.015, -.030), (.019, -.017), (.010, .002)], "PAL_LampWarm", L, 10, sharp=None)     # Klemmlampe
    ob = mb.build_object(name); return ob

# --- Abwurfkiste ----------------------------------------------------------------------------------------------
def drop_crate(name="SM_Prop_DropCrate", seed=5):
    """Abwurfkiste der Forstverwaltung (ca. 0.88 x 0.9 x 0.75 m): olive Kiste aus Brettern auf Kufen, Spanngurte mit Schnallen, Schablonen-Tanne, Lieferschein in Huelle,
    Blechecken; obenauf der zusammengefallene Fallschirm in Bahnen (weiss/rot), eine Bahn haengt ueber die Kante, acht Leinen laufen zu den Ringen."""
    rng = random.Random(seed); mb = MeshBuilder(); W, D, H, sk = .80, .80, .50, .07; T = sk + H; G = "PAL_CrateOlive"
    for x in (-.32, .32): mb.box((.10, D, sk), loc=(x, 0, sk / 2), mat=DARK, bevel=.007)
    bit(mb, (W - .05, D - .05, H - .03), (0, 0, sk + H / 2), DARK); bh = (H - .012) / 4
    for i in range(4):
        z = sk + bh / 2 + i * (bh + .004)
        for s in (-1, 1): plank(mb, (W, .024, bh), (0, s * (D / 2 - .012), z), G, rng, wild=.4); plank(mb, (.024, D - .050, bh), (s * (W / 2 - .012), 0, z), G, rng, wild=.4)
    for k in range(5): plank(mb, (W + .012, (D + .012) / 5 - .004, .022), (0, -(D + .012) / 2 + (D + .012) / 5 * (k + .5), T - .008), G, rng, wild=.3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for z in (sk + .035, T - .060): bit(mb, (.075, .005, .062), (sx * (W / 2 - .034), sy * (D / 2 + .0025), z), IRON); bit(mb, (.005, .075, .062), (sx * (W / 2 + .0025), sy * (D / 2 - .034), z), IRON); stud(mb, (sx * (W / 2 - .045), sy * (D / 2 + .005), z), (0, sy, 0), .007, .004, GREY); stud(mb, (sx * (W / 2 + .005), sy * (D / 2 - .045), z), (sx, 0, 0), .007, .004, GREY)
            K.ring(mb, [(.017, -.004), (.024, 0), (.017, .004)], GREY, at((sx * .35, sy * .35, T + .022), rz(45 * sx * sy) @ rx(90)), 14); bit(mb, (.045, .045, .005), (sx * .35, sy * .35, T + .005), IRON)
        K.handle(mb, (sx * (W / 2 + .001), -.085, sk + H * .52), (sx * (W / 2 + .001), .085, sk + H * .52), (sx * .034, 0, 0), .010, "PAL_Rope")
    for x in (-.24, .24):                                                                                       # Spanngurte
        K.strap(mb, [(x, -D / 2 - .006, .075), (x, -D / 2 - .006, sk + H * .45), (x, -D / 2 - .010, T - .004), (x, -D / 2 + .03, T + .006), (x, 0, T + .006), (x, D / 2 - .03, T + .006), (x, D / 2 + .010, T - .004), (x, D / 2 + .006, .075)], .046, "PAL_WoolOchre", .004); y = -D / 2 - .012; z = sk + H * .46; bit(mb, (.062, .010, .052), (x, y, z), GREY); bit(mb, (.050, .014, .012), (x, y - .004, z + .010), IRON); K.strap(mb, [(x + .003, y - .002, z - .02), (x + .006, y - .010, z - .07), (x + .014, y - .004, z - .13)], .040, "PAL_WoolOchre", .003)
    Y = -D / 2 - .0008; zc = sk + H * .50; K.ring(mb, [(.098, 0), (.110, 0), (.110, .0018), (.098, .0018)], "PAL_CrateStencil", at((0, Y + .0006, zc), rx(90)), 28); [slab(mb, [(-.058 + .012 * k, -.052 + .036 * k), (.058 - .012 * k, -.052 + .036 * k), (0, .016 + .027 * k)], .0018, "PAL_CrateStencil", at((0, Y + .0006, zc), rx(90))) for k in range(3)]; bit(mb, (.016, .0018, .025), (0, Y, zc - .064), "PAL_CrateStencil")
    [bit(mb, (w_, .0018, .020), (x_, Y, sk + .040), "PAL_CrateStencil") for w_, x_ in ((.09, -.11), (.05, -.025), (.12, .08))]; M = at((.335, Y - .001, sk + H * .72), rx(90) @ rz(-4)); K.paper(mb, None, .085, .125, 0, "PAL_Paper", .004, 4, M=M)
    # Fallschirm: Kuppel in Bahnen, zusammengefallen
    n = 40; m = 9; off = V((3.1, 1.7, .4))
    def kappe(u, v):
        a = u * TAU; r = (.03 + .97 * v) * (.325 + .035 * math.sin(a * 2 + .7)); f = math.sin(a * 10); x, y = math.cos(a) * r * 1.05, math.sin(a) * r + .03; hh = .150 * (1 - v ** 2.2) * (.75 + .45 * K.wrinkle(x, y, 2.2, 5)) + .030 * v * (1 - v) * 4 * (.5 + .5 * f); return x, y, T + .012 + max(0, hh) + .010 * (1 + K.wrinkle(x, y, 7, 12)) + .008 * (.5 + .5 * f) * v
    import bmesh; tb = bmesh.new(); iw, ir = mb._mat_index("PAL_WoolCream"), mb._mat_index("PAL_WoolRed"); top = [[tb.verts.new(kappe(k / n, j / m)) for k in range(n)] for j in range(m + 1)]; low = [[tb.verts.new(V((*V(kappe(k / n, j / m)).xy, T + .0085))) for k in range(n)] for j in (m,)]
    for j in range(m):
        for k in range(n): f = tb.faces.new((top[j][k], top[j + 1][k], top[j + 1][(k + 1) % n], top[j][(k + 1) % n])); f.smooth = True; f.material_index = ir if (k // 4) % 2 else iw
    tb.faces.new(top[0]).material_index = iw
    for k in range(n): tb.faces.new((top[m][k], low[0][k], low[0][(k + 1) % n], top[m][(k + 1) % n])).material_index = ir if (k // 4) % 2 else iw
    tb.faces.new(low[0][::-1]).material_index = iw; K.emit(mb, tb)
    bahn = lambda x0, x1, prof, seed, st: K.throw(mb, x0, x1, prof, 14, 14, .007, "PAL_WoolCream", st, seed, .010, .05)
    bahn(-.12, .30, [(.10, T + .060), (.22, T + .050), (.34, T + .026), (.412, T + .010), (.424, T - .05), (.428, T - .20), (.432, T - .37)], 1.0, lambda i, j: "PAL_WoolRed" if (i // 4) % 2 else None)
    def links(u, v): y, z = K.path_at([(-.12, T + .055), (-.26, T + .046), (-.36, T + .024), (-.412, T + .010), (-.424, T - .05), (-.428, T - .16), (-.432, T - .27)], v); f = math.sin(u * 15 + 1); d = max(0, v - .55); return y - .010 * (1 + f) * (v > .5), -.06 + .34 * u + .05 * d, z + .008 * f * (v < .5) + .05 * d * math.sin(u * 7)
    sheet(mb, links, 13, 14, .007, "PAL_WoolRed", lambda i, j: "PAL_WoolCream" if (i // 4) % 2 else None)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for q in (-1, 1): e = V((sx * (.18 + .03 * q), sy * (.20 - .05 * q) + .03, T + .070)); s0 = V((sx * .35, sy * .35, T + .042)); tube(mb, [s0 - UP * .008, s0.lerp(e, .5) + V((.02 * q, 0, .012)), e], .0042, "PAL_Rope", 5)
    return mb.build_object(name)

# --- Reparatur-Markierung -------------------------------------------------------------------------------------
def repair_marker(name="SM_Prop_RepairMarker", seed=3):
    """Markierung fuer eine Reparaturstelle (ca. 0.5 x 0.35 x 0.87 m): Bock aus Latten mit Stuetze, Schild mit rotem Rand und Hammer-Zeichen, rotes Halstuch
    am Pfosten; darunter Lattenbuendel mit Schnur, Eimer mit Naegeln und Hammer."""
    rng = random.Random(seed); mb = MeshBuilder(); zt, y0, y1 = .86, -.155, -.035; phi = math.atan2(y1 - y0, zt); R = rx(-math.degrees(phi)); on = lambda x, z: V((x, y0 + (y1 - y0) * z / zt, z)); nf = R @ V((0, -1, 0))
    for sx in (-1, 1): mb.beam(on(sx * .205, .006), on(sx * .125, zt), .046, .024, mat=OLD if sx < 0 else FRESH, bevel=.004, up=nf)
    mb.beam(on(-.185, .30) - nf * .022, on(.185, .30) - nf * .022, .040, .018, mat=OLD, bevel=.003, up=nf); mb.beam(on(-.15, .80) - nf * .022, on(.15, .80) - nf * .022, .045, .020, mat=DARK, bevel=.003, up=nf); mb.beam(on(0, .80) - nf * .034, (0, .168, .006), .024, .040, mat=OLD, bevel=.003, up=(1, 0, 0))
    M = at(on(0, .645) + nf * .0205, R)
    for k in range(3): K_ = .0885; mb.box((.42, .016, K_ - .003), loc=M @ V((0, 0, (k - 1) * K_)), mat="PAL_CrateStencil", bevel=.003, rot=R)
    for s in (-1, 1): K.bit_m(mb, (.42, .004, .016), M @ at((0, -.0095, s * .121)), "PAL_SignalRed"); K.bit_m(mb, (.016, .004, .226), M @ at((s * .201, -.0095, 0)), "PAL_SignalRed"); [stud(mb, M @ V((s * .155, -.008, z)), nf, .007, .004, IRON) for z in (-.09, .09)]
    S = M @ at((-.002, -.0085, -.008), ry(38)); slab(mb, [(-.013, -.085), (.013, -.085), (.011, .045), (-.011, .045)], .004, "PAL_SignalRed", S @ at((0, 0, 0), rx(90)), .001); slab(mb, [(-.055, .045), (.022, .045), (.058, .056), (.066, .075), (.030, .082), (-.055, .084)], .004, "PAL_SignalRed", S @ at((0, 0, 0), rx(90)), .001)
    q = on(.135, .845); K.ring(mb, [(.026, -.016), (.034, -.012), (.034, .012), (.026, .016)], "PAL_WoolRed", at(q - UP * .020, R) @ Matrix.Diagonal((1.05, .75, 1, 1)), 12); K.ball(mb, q + nf * .026 - UP * .020, .014, "PAL_WoolRed", 8, 5)      # Halstuch
    for s in (-1, 1): sheet(mb, lambda u, v: q + nf * (.030 + .008 * math.sin(v * 5 + s)) + V((s * (.010 + .045 * v) + (u - .5) * (.018 + .055 * v), 0, -.022 - .10 * v + .010 * math.sin(u * 6) * v)), 3, 5, .004, "PAL_WoolRed", lambda i, j: "PAL_WoolCream" if j == 3 else None)
    for layer in range(2):
        for k in range(3): L = rng.uniform(.46, .50); plank(mb, (L, .040, .022), (rng.uniform(-.01, .01), .030 + (k - 1) * .042, .011 + layer * .022), (FRESH, OLD, RED)[(layer * 2 + k) % 3], None, bevel=.003)
    for x in (-.14, .14): [tube(mb, [(x + w_, -.036, .004), (x + w_, -.040, .024), (x + w_, -.034, .046), (x + w_, .030, .049), (x + w_, .094, .046), (x + w_, .100, .024), (x + w_, .096, .004)], .0045, "PAL_Rope", 6) for w_ in (-.005, .005)]; K.ball(mb, (x, -.043, .030), .010, "PAL_Rope", 7, 4)
    c = V((-.055, -.115, 0)); turn(mb, [(0, 0), (.048, 0), (.050, .004), (.062, .100), (.066, .102), (.066, .108), (.059, .108), (.054, .070), (0, .070)], GREY, at(c), 18); [cyl(mb, c + V((rng.uniform(-.03, .03), rng.uniform(-.03, .03), .062)), c + V((rng.uniform(-.045, .045), rng.uniform(-.045, .045), .118 + .012 * (k % 2))), .0022, .0022, STEEL, 5) for k in range(11)]
    tube(mb, [c + V((math.cos(t) * .066, -.012 - .052 * math.sin(t), .098 - .055 * math.sin(t))) for t in [math.pi * k / 10 for k in range(11)]], .0026, IRON, 5); _hammer(mb, at((.03, .032, .062), rz(12) @ ry(90) @ rz(90)) @ at((0, 0, -.13)), .26)
    return mb.build_object(name)

# --- Anschlagbrett --------------------------------------------------------------------------------------------
def notice_board(name="SM_Prop_NoticeBoard"):
    """Anschlagbrett (ca. 1.26 x 0.4 x 1.87 m): zwei Rundpfosten mit Streben und Steinen am Fuss, Bretterwand mit Rahmen, Schindeldach, geschnitztes Kopfschild mit Tanne;
    daran Karte mit Route, Steckbrief-Foto, Zettel mit Reissnaegeln, Fuchs-Skizze, rote Schnur; unter dem Dach eine kleine Laterne, unten ein Zettelkasten."""
    mb = MeshBuilder(); rng = random.Random(23); px = .535; ph = 1.785
    for s in (-1, 1):
        K.log(mb, (s * px, .02, 0), (s * px, .02, ph), .052, .046, rng, "PAL_Bark", segs=12, wob=.05); mb.beam((s * px, .05, .50), (s * px, .185, .012), .045, .045, mat=DARK, bevel=.004, up=(1, 0, 0))
        mb.beam((s * px, .02, 1.60), (s * px, -.155, 1.725), .035, .040, mat=DARK, bevel=.004, up=(1, 0, 0)); mb.beam((s * px, .02, 1.60), (s * px, .175, 1.715), .035, .040, mat=DARK, bevel=.004, up=(1, 0, 0))
        from assets_stone import chip_stone
        [chip_stone(mb, rng, (s * px + x, .02 + y), (sz, sz * .8, sz * .6), cuts=6, dark=.3) for x, y, sz in ((-.085, -.05, .11), (.075, -.045, .10), (.03, .085, .10), (-.06, .07, .075))]
        for k in range(5): a = 1.3 * k + s; d = polar(a); c = V((s * px, .02, 0)) + d * .105; mb.strip([c, c + d * .012 + UP * .07, c + d * .05 + UP * .13], (-d.y, d.x, 0), .09, k % 4, "PAL_GrassBlades", (.5, 1.1), (d * .5 + UP).normalized())
    yp = -.038                                                                                                  # Wand
    for i in range(6): plank(mb, (1.02, .022, .118), (0, yp, .845 + .059 + i * .1215), (FRESH, OLD, FRESH, FRESH, RED, OLD)[i], rng, wild=.7)
    bit(mb, (1.00, .008, .70), (0, yp + .0155, 1.208), DARK)                                                     # Rueckwand: kein Himmel durch die Fugen
    for z in (.835, 1.585): plank(mb, (1.16, .040, .050), (0, yp - .006, z), DARK)
    for s in (-1, 1): plank(mb, (.050, .036, .70), (s * .515, yp - .006, 1.210), DARK); [stud(mb, (s * .515, yp - .026, z), (0, -1, 0), .010, .006, IRON) for z in (.838, 1.582)]
    ys = yp - .0115; apex = 1.845; pitch = 26; L = .200 / math.cos(math.radians(pitch)); mb.box((1.20, .045, .045), loc=(0, .01, apex - .040), mat=DARK, bevel=.004)                          # Dach
    for s in (-1, 1):
        u = V((0, s * math.cos(math.radians(pitch)), -math.sin(math.radians(pitch)))); nn = V((0, s * math.sin(math.radians(pitch)), math.cos(math.radians(pitch)))); o = V((0, .01, apex - .012)); mb.box((1.22, L, .012), loc=o + u * (L / 2), mat=OLD, bevel=.002, rot=rx(-s * pitch))
        for r in range(3):
            x = -.63
            while x < .625: w_ = min(rng.uniform(.085, .135), .63 - x); mb.box((w_ - .004, L / 3 + .030, .010), loc=o + u * (L * (r + .56) / 3) + nn * (.014 + .003 * rng.random()) + V((x + w_ / 2, 0, 0)), mat=("PAL_Shingle", OLD, "PAL_Shingle", DARK)[rng.randrange(4)], bevel=0, rot=rx(-s * (pitch - 5))); x += w_
    mb.box((1.26, .060, .016), loc=(0, .01, apex + .008), mat=DARK, bevel=.004)
    [K.moss(mb, rng, (x, y, z), .035, .35) for x, y, z in ((-.40, -.08, 1.825), (-.33, -.12, 1.805), (.28, .10, 1.815), (.46, -.06, 1.832))]
    slab(mb, [(-.27, 0), (.27, 0), (.30, .05), (.25, .098), (.10, .105), (0, .125), (-.10, .105), (-.25, .098), (-.30, .05)], .024, "PAL_CrateOlive", at((0, yp - .022, 1.500), rx(90)), .004); yk = yp - .0465; F_ = lambda pts, m=.0025: slab(mb, pts, m, "PAL_CrateStencil", at((0, yk + .0005, 1.500), rx(90)))
    for x0, sc in ((0, 1.0), (-.045, .7), (.045, .7)): [F_([(x0 - .022 * sc + .005 * k, .018 + .020 * k * sc), (x0 + .022 * sc - .005 * k, .018 + .020 * k * sc), (x0, .052 * sc + .018 * (1 - sc) + .020 * k * sc)]) for k in range(3)]
    for s in (-1, 1): [F_([(s * .16 - w_ / 2, z), (s * .16 + w_ / 2, z), (s * .16 + w_ / 2, z + .010), (s * .16 - w_ / 2, z + .010)]) for z, w_ in ((.030, .12), (.052, .15), (.074, .10))]
    Z = lambda x, z, deg: at((x, ys, z), rx(90) @ rz(deg)); pn = lambda x, z, m="PAL_SignalRed": (cyl(mb, (x, ys, z), (x, ys - .010, z), .0014, None, GREY, 4), K.ball(mb, (x, ys - .013, z), .0085, m, 8, 5))
    M = Z(-.255, 1.215, 2); K.paper(mb, None, .40, .43, M=M, nu=5, curl=.03); m_ = lambda pts, k, c: slab(mb, pts, .0008, c, M @ at((0, 0, .0020 + .0004 * k)))                # Karte
    m_([(-.17, -.02), (-.05, -.05), (.02, .03), (-.03, .12), (-.12, .15), (-.18, .10)], 0, "PAL_Leaf"); m_([(.03, -.17), (.17, -.15), (.18, -.02), (.09, .02), (.02, -.06)], 0, "PAL_LeafBirch"); m_([(.05, .07), (.12, .06), (.17, .11), (.13, .17), (.06, .15)], 0, "PAL_EnamelBlue"); m_([(-.17, -.18), (-.06, -.19), (-.07, -.11), (-.15, -.10)], 0, "PAL_GrassDry")
    tube(mb, [M @ V((x, y, .004)) for x, y in ((.10, .115), (.06, .03), (.07, -.05), (0, -.10), (-.04, -.16), (-.12, -.20))], .0032, "PAL_EnamelBlue", 4, flat=.4, side=(0, 0, 1)); [K.bit_m(mb, (.020, .004, .001), M @ at((-.13 + .034 * k, .02 + .028 * math.sin(k * .9), .0045), rz(40 * math.cos(k * .9))), "PAL_SignalRed") for k in range(8)]; [K.bit_m(mb, (.036, .006, .001), M @ at((.115, .052 - .09, .0048), rz(a)), "PAL_SignalRed") for a in (45, -45)]
    [pn(-.255 + a, 1.215 + b) for a, b in ((-.18, .20), (.185, .205), (-.185, -.20), (.17, -.195))]
    M = Z(.085, 1.345, -4); K.bit_m(mb, (.150, .180, .0015), M @ at((0, 0, .001)), "PAL_Paper"); F._scene(mb, M @ at((0, .016, .002), rx(-90)), .126, .118); pn(.088, 1.425, "PAL_FlowerYellow")
    M = Z(.305, 1.345, 5); K.paper(mb, None, .17, .22, M=M, mat="PAL_FlowerYellow", lines=5, curl=.03); pn(.297, 1.440)
    M = Z(.090, 1.085, 3); K.paper(mb, None, .19, .21, M=M, lines=0, curl=.03); fx = lambda pts, c, k=0: slab(mb, pts, .0008, c, M @ at((0, .008, .0022 + .0004 * k))); fx([(-.050, .045), (-.030, .020), (.030, .020), (.050, .045), (.046, -.005), (0, -.048), (-.046, -.005)], "PAL_Crust"); fx([(-.040, -.010), (-.012, -.008), (0, -.046)], "PAL_Enamel", 1); fx([(.040, -.010), (0, -.046), (.012, -.008)], "PAL_Enamel", 1); [K.ball(mb, M @ V((x, y, .003)), .0045, "PAL_Coffee", 6, 4) for x, y in ((-.018, .010), (.018, .010), (0, -.036))]; [K.bit_m(mb, (L_, .004, .0008), M @ at((0, y, .0024)), OLD) for L_, y in ((.13, -.066), (.09, -.080))]; pn(.093, 1.175, "PAL_EnamelBlue")
    M = Z(.330, 1.075, -6); K.paper(mb, None, .15, .17, M=M, mat="PAL_WoolCream", lines=4, curl=.03); pn(.338, 1.145)
    M = Z(.435, 1.210, 8); K.bit_m(mb, (.062, .062, .0015), M @ at((0, 0, .001)), "PAL_LeafBirch"); pn(.437, 1.228)
    tube(mb, [(x, ys - .009 - .003 * (k % 2), z) for k, (x, z) in enumerate(((-.140, 1.180), (-.02, 1.262), (.088, 1.425), (.20, 1.425), (.297, 1.440)))], .0020, "PAL_WoolRed", 4); pn(-.140, 1.180, "PAL_FlowerYellow")
    mb.box((.24, .085, .13), loc=(.30, yp - .058, .765), mat=FRESH, bevel=.004); mb.box((.262, .115, .014), loc=(.30, yp - .062, .838), mat=RED, bevel=.003, rot=rx(9)); bit(mb, (.15, .003, .012), (.30, yp - .1015, .800), "PAL_Coffee"); bit(mb, (.070, .010, .060), (.31, yp - .104, .815), "PAL_Paper", rx(12))      # Zettelkasten
    K.lantern(mb, 1.395, .80, at((-.445, -.135, 0)), True, False, "PAL_EnamelRed", BRASS, .27, 12); tube(mb, [(-.445, -.135, 1.660), (-.445, -.135, 1.682), (-.445, -.130, 1.70), (-.445, -.110, 1.752)], .0035, IRON, 5)
    return mb.build_object(name)

def trail_board(name="SM_Prop_TrailBoard"):
    """Kartentafel im Hauptmenue (ca. 2.75 x 0.7 x 2.62 m): Rundpfosten mit Streben und Steinen, Bretterwand mit tiefem Rahmen um ein Feld von 1.95 x 1.30 m (Mitte 1.55 m, dort liegt
    die Karte des Spiels), Schindeldach, Laterne, Ablage mit Kartenrollen, Fernglasriemen und Becher, Blumen am Fuss. Der Anschlag bleibt frei: dort stehen Texte."""
    from assets_stone import chip_stone
    mb = MeshBuilder(); rng = random.Random(41); px = 1.165; ph = 2.40; yp = -.022
    for s in (-1, 1):
        K.log(mb, (s * px, .03, 0), (s * px, .03, ph), .072, .062, rng, "PAL_Bark", segs=14, wob=.05); mb.beam((s * px, .07, .75), (s * px, .30, .012), .060, .060, mat=DARK, bevel=.005, up=(1, 0, 0))
        for y1, z1 in ((-.245, 2.34), (.285, 2.33)): mb.beam((s * px, .03, 2.12), (s * px, y1, z1), .050, .055, mat=DARK, bevel=.005, up=(1, 0, 0))
        for x, y, sz in ((-.12, -.08, .17), (.11, -.075, .15), (.03, .13, .15), (-.09, .10, .11), (.02, -.15, .09)): chip_stone(mb, rng, (s * px + x, .03 + y), (sz, sz * .8, sz * .6), cuts=6, dark=.3)
        for k in range(9):
            a = .72 * k + s; d = polar(a); c = V((s * px, .03, 0)) + d * (.17 + .03 * (k % 3)); mb.strip([c, c + d * .02 + UP * .13, c + d * .08 + UP * .24], (-d.y, d.x, 0), .16, k % 4, "PAL_GrassBlades", (.5, 1.1), (d * .5 + UP).normalized())
        tube(mb, [V((s * px, .03, 0)) + polar(a * .45 + s, .073, 1.80 + .0016 * a) for a in range(70)], .0095, "PAL_Rope", 5)             # Seilwicklung
    for i in range(11): plank(mb, (2.20, .026, .1335), (0, yp, .885 + i * .1365), (FRESH, OLD, FRESH, FRESH, OLD)[i % 5], rng, wild=.7)
    bit(mb, (2.18, .008, 1.48), (0, yp + .0185, 1.565), DARK)
    for z, h in ((.860, .085), (2.243, .085)): plank(mb, (2.30, .062, h), (0, yp - .020, z), RED if z > 2 else DARK, rng)                                                    # Rahmen, steht 3 cm vor
    for s in (-1, 1):
        plank(mb, (1.30, .056, .116), (s * 1.042, yp - .018, 1.5515), DARK, rng, rot=Matrix.Rotation(math.pi / 2, 3, "Y"))
        for z in (.862, 2.240): [stud(mb, (s * (1.026 + dx), yp - .051, z), (0, -1, 0), .011, .007, IRON) for dx in (-.03, .03)]
        for z in (.905, 2.197):                                                                                  # Eckwinkel aus Eisen
            t = 1 if z < 1.5 else -1; mb.box((.20, .004, .032), loc=(s * .965, yp - .0535, z - t * .043), mat=IRON, bevel=.001); mb.box((.032, .004, .20), loc=(s * 1.049, yp - .049, z + t * .055), mat=IRON, bevel=.001)
    apex = 2.600; pitch = 27; L = .375 / math.cos(math.radians(pitch)); mb.box((2.62, .070, .070), loc=(0, .03, apex - .055), mat=DARK, bevel=.005)                             # Dach
    for s in (-1, 1):
        u = V((0, s * math.cos(math.radians(pitch)), -math.sin(math.radians(pitch)))); nn = V((0, s * math.sin(math.radians(pitch)), math.cos(math.radians(pitch)))); o = V((0, .03, apex - .016))
        for r in range(3): plank(mb, (2.66, L / 3 - .004, .018), o + u * (L * (r + .5) / 3), OLD, rng, rot=rx(-s * pitch))
        for r in range(5):
            x = -1.37
            while x < 1.365: w_ = min(rng.uniform(.10, .17), 1.37 - x); mb.box((w_ - .005, L / 5 + .040, .013), loc=o + u * (L * (r + .54) / 5) + nn * (.022 + .004 * rng.random()) + V((x + w_ / 2, 0, 0)), mat=("PAL_Shingle", OLD, "PAL_Shingle", DARK, "PAL_Shingle")[rng.randrange(5)], bevel=0, rot=rx(-s * (pitch - 5))); x += w_
    mb.box((2.74, .085, .020), loc=(0, .03, apex + .016), mat=DARK, bevel=.004)
    for x, y, z, r in ((-.95, -.12, 2.565, .06), (-.80, -.20, 2.520, .045), (.55, .16, 2.545, .05), (1.02, -.10, 2.575, .055), (.20, -.25, 2.500, .04), (-.35, .06, 2.625, .04)): K.moss(mb, rng, (x, y, z), r, .35)
    mb.box((1.55, .130, .022), loc=(-.18, yp - .078, .795), mat=FRESH, bevel=.004)                                                                                              # Ablage unter der Karte
    for x in (-.80, -.18, .44): mb.beam((x, yp - .015, .690), (x, yp - .115, .785), .030, .030, mat=DARK, bevel=.003, up=(1, 0, 0))
    for k, (x, r_, m) in enumerate(((-.70, .022, "PAL_Paper"), (-.62, .019, "PAL_WoolCream"), (-.55, .024, "PAL_Paper"))):                                                       # Kartenrollen
        cyl(mb, (x - .10, yp - .085 - .012 * (k % 2), .806 + r_), (x + .33, yp - .095 + .010 * k, .806 + r_), r_, None, m, 12); cyl(mb, (x + .10, yp - .088 - .002 * k, .806 + r_), (x + .125, yp - .0885 - .002 * k, .806 + r_), r_ + .0025, None, "PAL_WoolRed", 12)
    K.mug(mb, (.10, yp - .085, .806), "PAL_Enamel", "PAL_EnamelBlue", .6); K.candle(mb, (.30, yp - .082, .806)); K.pencil(mb, (.20, yp - .115, .810), .3)
    K.lantern(mb, 1.62, 1.15, at((-1.245, -.175, 0)), True, False, "PAL_EnamelRed", BRASS, .40, 14); tube(mb, [(-1.245, -.175, 2.02), (-1.245, -.175, 2.12), (-1.225, -.14, 2.20), (-1.18, -.09, 2.24)], .0055, IRON, 6)
    for k, (x, y) in enumerate(((-1.42, -.10), (-.98, -.20), (1.40, -.05), (.95, -.19), (1.28, -.24))):                                                                        # Blumen
        for j in range(4): a = j * 1.57 + k; d = polar(a, .03); c = V((x, y, 0)) + d; mb.strip([c, c + d * .6 + UP * .15, c + d * 1.4 + UP * .30], (-d.y, d.x, 0), .15, j % 4, "PAL_GrassBlades", (.5, 1.1), (d.normalized() * .5 + UP).normalized())
        for j in range(5):
            c = V((x, y, 0)) + polar(j * 1.26 + k, .055); t = c + polar(j * 1.26 + k, .03, rng.uniform(.20, .34)); tube(mb, [c, c.lerp(t, .5) + UP * .01, t], .0028, "PAL_Leaf", 4); m = ("PAL_FlowerYellow", "PAL_FlowerWhite", "PAL_FlowerViolet")[k % 3]
            for q in range(5): K.ball(mb, t + polar(q * TAU / 5, .014), .010, m, 6, 3, .5)
            K.ball(mb, t + UP * .003, .008, "PAL_WoolOchre", 6, 4, .7)
    return mb.build_object(name)

# --- Waescheleine ---------------------------------------------------------------------------------------------
def wash_line(name="SM_Prop_WashLine", seed=9):
    """Waescheleine (ca. 2.95 x 0.55 x 1.82 m): zwei Astgabel-Pfosten mit Spannschnur und Hering, durchhaengende Leine; daran Karohemd, gestreiftes Tuch, zwei Socken und
    Latzhose mit Klammern, Klammerbeutel; darunter Zinkzuber mit Schaum und Waschbrett."""
    rng = random.Random(seed); mb = MeshBuilder(); xp, zh = 1.40, 1.68; sag = lambda x: zh - .12 * (1 - (x / xp) ** 2)
    for s in (-1, 1):
        tube(mb, spline([(s * xp, 0, 0), (s * (xp + .012), .006, .6), (s * (xp - .006), -.004, 1.2), (s * xp, 0, 1.62)], 3), [.050 - .0014 * k for k in range(10)], "PAL_Bark" if s < 0 else "PAL_BirchBark", 11, cap="PAL_WoodEnd")
        for q in (-1, 1): tube(mb, [(s * xp, 0, 1.56), (s * xp + q * .020, q * .024, 1.68), (s * xp + q * .030, q * .058, 1.80)], [.034, .026, .021], "PAL_Bark" if s < 0 else "PAL_BirchBark", 9, cap="PAL_WoodEnd")
        [K.ring(mb, [(.038, -.008), (.050, 0), (.038, .008)], "PAL_Rope", at((s * xp, 0, 1.600 + .015 * k)), 12) for k in range(2)]
        [K.moss(mb, rng, (s * xp + a, b, .01), .040, .7) for a, b in ((-.05, -.03), (.03, .05))]
        for k in range(6): a = 1.05 * k; d = polar(a); c = V((s * xp, 0, 0)) + d * .055; mb.strip([c, c + d * .012 + UP * .07, c + d * .05 + UP * .13], (-d.y, d.x, 0), .09, k % 4, "PAL_GrassBlades", (.5, 1.1), (d * .5 + UP).normalized())
    tube(mb, [(x, 0, sag(x)) for x in [-xp + 2 * xp * k / 16 for k in range(17)]], .0065, "PAL_Rope", 6)
    def clip(x, y=0.0): z = sag(x); [bit(mb, (.012, .007, .070), (x, y + q * .0075, z - .008), FRESH, rx(q * 4)) for q in (-1, 1)]; K.ring(mb, [(.004, -.007), (.007, -.007), (.007, .007), (.004, .007)], GREY, at((x, y, z + .006), ry(90)), 7)
    wind = lambda x, dz: .035 * dz + .020 * math.sin(x * 7 + dz * 4) * min(1, dz * 3)
    # Karohemd
    X = -.72; z0 = sag(X); karo = lambda i, j: "PAL_WoolCream" if (i % 3 == 1) != (j % 3 == 1) else "PAL_WoolOchre" if i % 3 == 1 else None
    def torso(sd):
        def fn(u, v): e = 2 * u - 1; w_ = .20 + .055 * min(1, v * 6) * (1 - .15 * v); dz = .62 * v + .050 * abs(e) ** 2 * (1 - v) + .012 * math.sin(e * 5) * v; x = X + e * w_; return x, sd * (.012 + .045 * (1 - e * e) * min(1, v * 3) * (1 + .3 * math.sin(e * 7 + v * 3))) + wind(x, dz), z0 - .012 - dz
        return fn
    sheet(mb, torso(-1), 12, 13, .006, "PAL_WoolRed", karo); sheet(mb, torso(1), 12, 13, .006, "PAL_WoolRed", karo)
    for s in (-1, 1): P = spline([(X + s * .19, 0, z0 - .075), (X + s * .285, .010, z0 - .20), (X + s * .325, .022, z0 - .36), (X + s * .330, .034, z0 - .50)], 2); tube(mb, P, [.062, .064, .058, .054, .050, .046, .045], "PAL_WoolRed", 10, flat=.42, side=(1, 0, 0)); tube(mb, [P[-1] + V((0, 0, .02)), P[-1] - V((0, 0, .030))], [.050, .049], "PAL_WoolCream", 10, flat=.46, side=(1, 0, 0))
    for s in (-1, 1): slab(mb, [(0, 0), (s * .085, -.004), (s * .080, -.045), (s * .020, -.070)][::s], .010, "PAL_WoolCream", at((X, -.026, z0 - .008), rx(82)))
    for k in range(5): z = z0 - .13 - .10 * k; y = -.062 + wind(X, z0 - z); turn(mb, [(0, 0), (.0075, 0), (.0075, .003), (0, .004)], "PAL_Enamel", at((X, y - .004, z), rx(88)), 8)
    mb.box((.075, .006, .080), loc=(X + .105, -.053 + wind(X + .1, .2), z0 - .205), mat="PAL_WoolCream", bevel=.002, rot=rx(-3)); clip(X - .16); clip(X + .16)
    # Tuch ueber der Leine
    x0, x1 = -.17, .36
    def tuch(u, v): x = x0 + (x1 - x0) * u; y, dz = K.path_at([(-.016, .60), (-.012, .30), (-.010, .02), (0, -.010), (.010, .02), (.014, .38)], v); f = math.sin(u * 13 + 1) * .6 + math.sin(u * 27) * .4; q = max(0, dz); return x + .012 * f * q, y + (1 if y > 0 else -1) * .006 + (.012 + .030 * f) * q * 1.3 + wind(x, q) * .8, sag(x) - dz + .010 * f * q
    sheet(mb, tuch, 16, 14, .007, "PAL_WoolCream", lambda i, j: "PAL_WoolBlue" if j in (1, 3, 12) else "PAL_WoolOchre" if j == 2 else None)
    [tube(mb, [V(tuch((k + .5) / 14, 0)), V(tuch((k + .5) / 14, 0)) - UP * .035], [.004, .0055], "PAL_WoolCream", 4) for k in range(14)]; clip(x0 + .035); clip(x1 - .035)
    for x, a, c1, c2 in ((.50, 8, "PAL_WoolGreen", "PAL_WoolCream"), (.63, -10, "PAL_WoolGreen", "PAL_WoolCream")): K.sock(mb, None, c1, c2, at((x, .004, sag(x) - .010), rz(a)), .22, .040); clip(x)
    # Latzhose
    X = .97; z0 = sag(X); B = "PAL_WoolBlue"
    for s in (-1, 1): P = [(X + s * .072, .004, z0 - .27), (X + s * .078, .012, z0 - .45), (X + s * .086, .026, z0 - .65), (X + s * .092, .040, z0 - .82)]; tube(mb, spline(P, 2), [.092, .088, .084, .080, .076, .074, .075], B, 11, flat=.44, side=(1, 0, 0)); tube(mb, [V(P[-1]) + V((0, -.001, .035)), V(P[-1]) - V((0, -.002, .012))], [.078, .080], "PAL_WoolCream", 11, flat=.46, side=(1, 0, 0)); K.strap(mb, [(X + s * .085, .012, z0 - .20), (X + s * .078, .014, z0 - .08), (X + s * .070, .004, z0 + .002), (X + s * .066, -.010, z0 - .03), (X + s * .062, -.026, z0 - .075)], .030, B, .006); turn(mb, [(0, 0), (.011, 0), (.011, .004), (0, .005)], BRASS, at((X + s * .062, -.029, z0 - .082), rx(90)), 10); clip(X + s * .070)
    tube(mb, [(X, .003, z0 - .175), (X, .003, z0 - .24), (X, .004, z0 - .33)], [.150, .158, .160], B, 14, flat=.30, side=(1, 0, 0)); sheet(mb, lambda u, v: (X + (u - .5) * (.17 + .06 * v), -.024 - .012 * v - .006 * math.sin(u * 3.1), z0 - .070 - .13 * v), 5, 4, .008, B); mb.box((.090, .007, .070), loc=(X, -.043, z0 - .145), mat=B, bevel=.002, rot=rx(-5)); bit(mb, (.094, .003, .008), (X, -.045, z0 - .112), "PAL_WoolOchre")
    # Klammerbeutel, Zuber, Waschbrett
    x = -1.16; K.cushion(mb, .17, .20, .09, "PAL_WoolOchre", at((x, -.004, sag(x) - .13), rx(90)), 7, 7, stripe=lambda i, j: "PAL_WoolCream" if j == 5 else None); [tube(mb, [(x + s * .062, -.004, sag(x) - .040), (x + s * .03, -.004, sag(x) + .003)], .0035, "PAL_Rope", 5) for s in (-1, 1)]
    c = V((.10, -.02, 0)); turn(mb, [(.180, 0), (.182, .010), (.196, .060), (.202, .064), (.200, .072), (.228, .185), (.236, .188), (.236, .198), (.222, .198), (.206, .155), (0, .155)], GREY, at(c), 26); [K.handle(mb, c + V((s * .218, -.045, .150)), c + V((s * .218, .045, .150)), (s * .036, 0, .006), .007, IRON) for s in (-1, 1)]
    turn(mb, [(.206, .140), (.204, .158), (0, .160)], "PAL_EnamelBlue", at(c), 22)
    for k in range(17): a = 2.4 * k; r = .036 * math.sqrt(k) * 1.12; K.ball(mb, c + polar(a, r, .165 + .010 * math.sin(k)), rng.uniform(.024, .042), "PAL_Enamel", 8, 4, .75)
    M = at(c + V((.03, .10, .185)), rz(-8) @ rx(-24)); [K.bit_m(mb, (.022, .024, .40), M @ at((s * .115, 0, .03)), FRESH) for s in (-1, 1)]; K.bit_m(mb, (.21, .018, .10), M @ at((0, 0, .175)), FRESH); K.bit_m(mb, (.21, .018, .03), M @ at((0, 0, -.10)), FRESH); sheet(mb, lambda u, v: M @ V(((u - .5) * .212, .0045 * math.sin(v * TAU * 7), -.085 + .21 * v)), 1, 28, .003, STEEL, sharp=None); K.bit_m(mb, (.065, .040, .022), M @ at((-.03, -.022, .205), rx(0)), "PAL_LeafBirch")
    M = at((-.14, -.17, 0), rz(28)); [K.bit_m(mb, (.018, .20, .060), M @ at((s * .13, 0, .05)), OLD) for s in (-1, 1)]; [K.bit_m(mb, (.275, .046, .012), M @ at((0, -.076 + .051 * k, .086)), FRESH) for k in range(4)]; [K.bit_m(mb, (.275, .012, .045), M @ at((0, s * .094, .055)), FRESH) for s in (-1, 1)]; K.tin(mb, M @ V((.05, .01, .092)), .036, .10, GREY, "PAL_EnamelBlue")
    return mb.build_object(name)

ALL = [sawhorse, storage_crate, storage_crate_full, workbench, drop_crate, repair_marker, notice_board, wash_line, trail_board]
