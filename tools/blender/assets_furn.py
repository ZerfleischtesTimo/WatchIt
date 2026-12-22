"""Moebel fuer das Baumenue (data/furniture.json): SM_Furn_<Id>, Export ueber tools/blender/export_cozy.py (und export_build.py --only=furn fuer
die ungesperrten). Jedes Moebel aus der Datei hat hier ein Modell, ausser denen mit eigenem Requisiten-Modell (Feldbett, Werkbank, Saegebock,
Lagerkiste: SM_Prop_*). Grundflaeche = footprint (X = footprint[0], Y = footprint[1]), Hoehe = height_m (fehlt =
tuning.build.place.furniture_height_m = 0.8), Pivot Boden-Mitte, Front -Y, Rueckwand bei +Y. Die Aussenmasse treffen den Quader des Spiels
(build_shapes.expect). Sitzflaechen liegen auf 0.45 m (tuning.build.function.sit), Lampenlicht bei 0.22 m (function.light).
Bauweise: viele Einzelteile (cozykit), Anstrich auf PAINT_A / PAINT_B, Sitz- und Tischflaechen als blankes Holz, Stoff weich mit Falten."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
import build_shapes as S
import cozykit as K
from cozykit import V, UP, TAU, polar, rx, ry, rz, at, plank, bit, stud, tube, turn, cyl, sheet, slab, spline

FRESH, DARK, OLD, RED = "PAL_WoodFresh", "PAL_WoodDark", "PAL_WoodWeathered", "PAL_WoodRed"
IRON, GREY, BRASS = "PAL_MetalDark", "PAL_MetalGrey", "PAL_Brass"


def _dims(fid):
    f = S.FURNITURE[fid]
    return f["footprint"][0], f["footprint"][1], f.get("height_m") or S.PLACE["furniture_height_m"]


def _fit(ob, fid, tol=0.06):
    """Bringt die Bounding-Box genau auf den Soll-Quader (lineare Streckung je Achse, hoechstens tol: sonst stimmt der Entwurf nicht)."""
    w, d, h = _dims(fid); vs = ob.data.vertices
    mn = [min(v.co[i] for v in vs) for i in range(3)]; mx = [max(v.co[i] for v in vs) for i in range(3)]
    tgt = ((-w / 2, w / 2), (-d / 2, d / 2), (0.0, h))
    for i in range(3):
        k = (tgt[i][1] - tgt[i][0]) / (mx[i] - mn[i])
        assert 1 - tol < k < 1 + tol, f"{ob.name}: Achse {'xyz'[i]} ist {mn[i]:.3f}..{mx[i]:.3f} statt {tgt[i][0]:.3f}..{tgt[i][1]:.3f}"
        for v in vs: v.co[i] = tgt[i][0] + (v.co[i] - mn[i]) * k
    return ob


def top_boards(mb, w, d, z, th, n, rng, mat=FRESH, ends=True, over=0.0, cx=0.0, cy=0.0, bevel=0.005):
    """Tischblatt: n Bretter entlang X mit Fugen, an den Schmalseiten Hirnleisten mit Holznaegeln. z = Oberkante."""
    e = .055 if ends else 0.0; g = .006; bw = (d - g * (n - 1)) / n
    for i in range(n): plank(mb, (w - 2 * e - .002 * (e > 0), bw, th), (cx, cy - d / 2 + bw / 2 + i * (bw + g), z - th / 2), mat, rng, bevel=bevel, wild=.4 if ends else .8)
    if ends:
        for s in (-1, 1):
            plank(mb, (e, d + over, th * 1.06), (cx + s * (w / 2 - e / 2), cy, z - th * .53), DARK, None, bevel=bevel)
            for i in range(n): cyl(mb, (cx + s * (w / 2 - e / 2), cy - d / 2 + bw / 2 + i * (bw + g), z - .004), (cx + s * (w / 2 - e / 2), cy - d / 2 + bw / 2 + i * (bw + g), z + .0008), .007, None, FRESH, 8, smooth=False)


def drawer(mb, c, w, h, mat="PAINT_B", out=0.0, depth=0.22, pull="knob", inside=None):
    """Schublade: aufgedoppelte Front mit Rahmenfuge, Knopf oder Griff; out > 0 = so weit offen, dann mit Kasten und Inhalt."""
    x, y, z = c; y -= out
    plank(mb, (w, .016, h), (x, y - .008, z), mat, None, bevel=.004); plank(mb, (w - .05, .006, h - .04), (x, y - .018, z), mat, None, bevel=.003)
    if pull == "knob": K.knob(mb, (x, y - .021, z))
    else: K.handle(mb, (x - .04, y - .021, z), (x + .04, y - .021, z), (0, -.022, 0))
    if out:
        for s in (-1, 1): bit(mb, (.010, depth, h * .72), (x + s * (w / 2 - .018), y + depth / 2, z - .004), OLD)
        bit(mb, (w - .046, depth, .006), (x, y + depth / 2, z - h * .34), OLD)
        if inside: inside(x, y, z - h * .34 + .003)


# ---------------------------------------------------------------------------------------------------------------- Sitzen
def chair_wood(name="SM_Furn_chair_wood"):
    """Holzstuhl: gestrichenes Gestell, blanke Sitzbretter, geschwungene Lehnenbretter, Karokissen mit Baendern, ueber der Lehne ein
    Wollschal. Sitzhoehe 0.45 m."""
    w, d, h = _dims("chair_wood"); mb = MeshBuilder(); rng = random.Random(3); K.paint("#7F9470", "#EFE6CF"); lg = .042; ex, ey = w / 2 - .034, d / 2 - .034; sh = .405
    for s in (-1, 1):
        mb.beam((s * ex, -ey, 0), (s * (ex - .012), -ey + .006, sh), lg, lg, mat="PAINT_A", bevel=.006, up=(0, 1, 0))
        mb.beam((s * ex, ey - .012, 0), (s * (ex - .012), ey - .035, sh), lg, lg, mat="PAINT_A", bevel=.006, up=(0, 1, 0))
        mb.beam((s * (ex - .012), ey - .035, sh - .004), (s * (ex - .012), ey + .012, h - .004), lg, lg * .9, mat="PAINT_A", bevel=.006, up=(0, 1, 0))
        bit(mb, (.022, 2 * ey - .06, .055), (s * (ex - .012), -.012, sh - .032), "PAINT_A"); cyl(mb, (s * (ex - .004), -ey + .01, .15), (s * (ex - .004), ey - .03, .17), .012, None, FRESH, 8)
        cyl(mb, (s * (ex - .004), -ey + .01, .27), (s * (ex - .004), ey - .03, .28), .011, None, FRESH, 8); turn(mb, [(.013, 0), (.017, .004), (.017, .012)], IRON, at((s * ex, -ey, -.001)), 8)
    for y in (-ey + .004, ey - .036): bit(mb, (2 * ex - .06, .022, .055), (0, y, sh - .032), "PAINT_A")
    cyl(mb, (-ex + .01, -ey, .20), (ex - .01, -ey, .20), .013, None, FRESH, 8)
    n = 5; sd = d - .045; bw = (sd - .005 * (n - 1)) / n
    for i in range(n): plank(mb, (w - (.0 if i < 4 else .10), bw, .022), (0, -d / 2 + bw / 2 + i * (bw + .005), sh + .011), FRESH, rng, wild=.6)
    for i in (0, 3):
        for s in (-1, 1): stud(mb, (s * (ex - .012), -d / 2 + bw / 2 + i * (bw + .005), sh + .022), UP, .005, .002)
    for z, hh, c in ((.56, .06, .012), (.68, .06, .014), (.815, .10, .030)):                                    # Lehnenbretter, oben geschwungen
        y = ey - .035 + (z - sh) / (h - sh) * .047; m = 10; x1 = ex - .03
        pts = [(-x1 + 2 * x1 * i / m, -hh / 2) for i in range(m + 1)] + [(x1 - 2 * x1 * i / m, hh / 2 + c * math.sin(math.pi * i / m)) for i in range(m + 1)]
        slab(mb, pts, .018, "PAINT_B" if c > .02 else "PAINT_A", at((0, y + .009, z), rx(90 - 5.4)), bevel=.003)
    slab(mb, [(0, .036), (-.024, .006), (-.012, .008), (-.030, -.020), (-.006, -.020), (-.006, -.034), (.006, -.034), (.006, -.020), (.030, -.020), (.012, .008), (.024, .006)], .004, "PAL_WoolGreen", at((0, ey - .018 - .008, .828), rx(90 - 5.4)))   # Tannen-Intarsie
    K.cushion(mb, .40, .39, .046, "PAL_WoolRed", at((0, -.03, sh + .019)), 10, 9, dent=.012, stripe=lambda i, j: "PAL_WoolCream" if i % 3 == 1 and j % 3 == 1 else "PAL_WoolRed" if i % 3 != 1 and j % 3 != 1 else "PAL_WoolOchre", piping="PAL_WoolCream")
    for s in (-1, 1): tube(mb, spline([(s * .175, .14, sh + .045), (s * .205, .175, sh + .05), (s * .236, .19, sh + .02), (s * .234, .168, sh - .05)], 3), .004, "PAL_WoolCream", 5)
    yb = lambda z: ey - .035 + (z - sh) / (h - sh) * .047                                                       # Schal ueber der obersten Lehne
    prof = [(yb(.60) - .030, .56), (yb(.80) - .026, .79), (yb(.86) - .018, .872), (yb(.87) + .004, .892), (yb(.86) + .021, .868), (yb(.78) + .022, .70)]
    K.throw(mb, .055, .165, [(min(y, d / 2 - .012), z) for y, z in prof], 5, 14, .009, "PAL_WoolOchre", lambda i, j: "PAL_WoolCream" if j in (1, 2, 12) else None, 1.0, .002, .006)
    for k in range(5): tube(mb, [(.062 + k * .024, prof[0][0] - .002, .562), (.060 + k * .025, prof[0][0] - .006, .535), (.062 + k * .025, prof[0][0] - .003, .512)], [.0035, .003, .004], "PAL_WoolCream", 4)
    return _fit(mb.build_object(name), "chair_wood")


def armchair(name="SM_Furn_armchair"):
    """Ohrensessel: gepolsterter Korpus mit Ohren, geknoepfte Lehne, dickes Sitzkissen (0.45 m), gerollte Armlehnen mit Holzbacken, gedrechselte
    Fuesse, Karodecke ueber dem Arm, Kissen in der Ecke."""
    mb = MeshBuilder(); rng = random.Random(8); K.paint("#6B4A34", "#EFE6CF"); C = "PAL_WoolGreen"
    for sx in (-1, 1):
        for y in (-.36, .33): turn(mb, [(.016, 0), (.022, .006), (.018, .03), (.030, .06), (.034, .075), (.026, .09), (.034, .105)], "PAINT_A", at((sx * .34, y, 0)), 14)
    for y in (-.392, .392): bit(mb, (.754, .022, .05), (0, y * .97, .125), "PAINT_A")
    for sx in (-1, 1): bit(mb, (.022, .784, .05), (sx * .388, 0, .125), "PAINT_A")
    K.softbox(mb, (.60, .80, .17), C, at((0, -.02, .225)), .025, 1, .006, 1)                                        # Unterbau
    K.softbox(mb, (.575, .60, .155), C, at((0, -.125, .378), rx(1.5)), .045, 2, .014, 2)                             # Sitzkissen, Oberkante 0.46
    tube(mb, [(x, y - .125, .388 + .006 * math.sin(k)) for k, (x, y) in enumerate([(-.296, -.22), (-.286, -.292), (-.262, -.313), (0, -.322), (.262, -.313), (.286, -.292), (.296, -.22), (.292, .24), (-.292, .24)])], .005, "PAL_WoolCream", 5, closed=True)
    K.softbox(mb, (.60, .17, .60), C, at((0, .315, .59), rx(-9)), .055, 2, .020, 2)                                  # Lehne
    for r, zz in enumerate((.60, .73)):                                                                         # Knopfheftung
        for k in range(3 - r):
            x = (k - (2 - r) / 2) * .17; yy = .315 - .094 + (zz - .59) * .158 - .013; turn(mb, [(.004, 0), (.013, .002), (.011, .008), (0, .010)], "PAL_Leather", at((x, yy, zz), rx(90)), 10)
    for sx in (-1, 1):
        K.softbox(mb, (.115, .70, .36), C, at((sx * .355, -.03, .34)), .03, 1, .006, 1)                             # Seitenteil
        turn(mb, [(.03, 0), (.062, .012), (.070, .05), (.071, .35), (.069, .66), (.060, .70), (.03, .712)], C, at((sx * .372, -.415, .555), rx(-90)), 14)   # Armrolle nach hinten
        turn(mb, [(0, 0), (.024, .002), (.050, .006), (.052, .014), (.045, .016)], "PAINT_A", at((sx * .372, -.400, .555), rx(90)), 14); turn(mb, [(.004, 0), (.012, .003), (0, .008)], BRASS, at((sx * .372, -.417, .555), rx(90)), 8)
        def wing(u, v, sx=sx):                                                                                  # Ohr: von der Lehne nach vorn, oben rund
            z = .60 + .285 * v; reach = .245 * math.sin(math.pi * min(1, .30 + .70 * v)) ** .7 + .03; y = .36 - reach * u + (z - .59) * .158; return sx * (.318 + .040 * u ** 2 - .02 * u + .018 * math.sin(math.pi * v)), y, z
        sheet(mb, wing, 5, 6, .058, C, sharp=100)
        for k in range(7): stud(mb, (sx * .3995, -.36, .20 + k * .042), (0, -1, 0), .006, .004, BRASS)
    K.cushion(mb, .34, .32, .12, "PAL_WoolCream", at((-.15, .135, .47), rz(8) @ rx(68)), 9, 8, stripe=lambda i, j: "PAL_WoolRed" if j in (2, 5) else "PAL_WoolOchre" if j == 3 or j == 4 and i % 2 else None, piping="PAL_WoolRed")
    prof = [(-.264, .47), (-.300, .56), (-.320, .612), (-.350, .632), (-.390, .632), (-.425, .610), (-.440, .56), (-.442, .40), (-.440, .22)]   # Decke ueber dem linken Arm
    seed = 2.0
    def thr(u, v):
        x, z = K.path_at(prof, v); y = -.28 + .30 * u + .02 * math.sin(v * 5); low = max(0, (.6 - z) / .3) if v > .5 else 0; f = math.sin(u * TAU * 2.2 + seed) * .5 + .5
        return -(-x) - .004 - low * .010 * f if v > .5 else x + .010, y + .02 * low * (u - .5), z + .004 * f + low * .012 * math.sin(u * 9)
    plaid = lambda i, j: "PAL_WoolCream" if (j % 4 == 1) != (i % 4 == 1) else "PAL_WoolOchre" if j % 4 == 1 else None
    sheet(mb, thr, 9, 15, .010, "PAL_WoolRed", plaid)
    for k in range(9): y = -.27 + k * .035; tube(mb, [(-.443, y, .222), (-.446, y + .003, .20), (-.444, y - .002, .175)], [.004, .003, .0045], "PAL_WoolCream", 4)
    return _fit(mb.build_object(name), "armchair", .08)


def lightning_stool(name="SM_Furn_lightning_stool"):
    """Blitzhocker: niedriger Hocker auf vier Glas-Isolatoren (wie an Telegrafenmasten), Sitzbretter mit Lammfell, Kupferband, eingelassener
    Blitz aus Messing vorn. Sitzhoehe 0.45 m."""
    mb = MeshBuilder(); rng = random.Random(14); K.paint("#C99A3F", "#EFE6CF"); zg = .115
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = (sx * .195, sy * .195, 0)
            turn(mb, [(.040, 0), (.048, .006), (.048, .020), (.036, .030), (.046, .040), (.046, .052), (.034, .064), (.036, .078), (.030, .094), (.018, .100)], "PAL_Glass", at(p), 16)
            cyl(mb, V(p) + V((0, 0, .03)), V(p) + V((0, 0, .118)), .011, None, IRON, 8); turn(mb, [(.030, .098), (.030, .108), (.020, .114)], "PAL_Copper", at(p), 12)
            mb.beam((sx * .195, sy * .195, zg - .002), (sx * .185, sy * .185, .385), .052, .052, mat="PAINT_A", bevel=.006, up=(0, 1, 0))
    for s in (-1, 1):
        bit(mb, (.33, .024, .075), (0, s * .188, .345), "PAINT_A"); bit(mb, (.024, .33, .075), (s * .188, 0, .345), "PAINT_A"); bit(mb, (.024, .34, .030), (s * .192, 0, .20), "PAINT_A")
    bit(mb, (.36, .030, .024), (0, 0, .20), "PAINT_A")
    slab(mb, [(.012, .034), (-.026, -.004), (-.002, -.002), (-.014, -.036), (.028, .008), (.003, .006)], .004, BRASS, at((0, -.2, .345), rx(90)))
    top_boards(mb, .50, .50, .412, .026, 5, rng, FRESH, ends=False)
    for s in (-1, 1):
        for i in range(5): stud(mb, (s * .185, -.2 + i * .1, .412), UP, .006, .0025, "PAL_Copper")
    prof = [(.205, .4125)]                                                                                      # geflochtenes Sitzpolster: Wollzopf in Ringen
    for i, m in enumerate(("PAL_WoolBlue", "PAL_WoolCream", "PAL_WoolCream", "PAL_WoolBlue", "PAL_WoolRed", "PAL_WoolCream", "PAL_WoolBlue")):
        r1 = .205 - i * .0275; zt = .438 + min(i, 3) * .003; prof += [(r1 + .003, zt - .012, m), (r1 - .008, zt), (r1 - .020, zt), (r1 - .0265, zt - .008)]
    turn(mb, prof + [(0, .4495)], "PAL_WoolBlue", None, 26, sharp=None, wob=.012, rng=rng)
    tube(mb, spline([(.19, .195, .108), (.235, .235, .10), (.243, .20, .05), (.235, .10, .012), (.243, -.02, .006), (.22, -.08, .006)], 4), .005, "PAL_Copper", 6)      # Erdungslitze
    return _fit(mb.build_object(name), "lightning_stool")


# ---------------------------------------------------------------------------------------------------------------- Tische
def table_small(name="SM_Furn_table_small"):
    """Kleiner Tisch: blankes Blatt mit Hirnleisten (frei), gestrichenes Gestell, halb offene Schublade mit Briefen, unten Lattenablage mit
    Buechern, Wolldecke und Dose."""
    w, d, h = _dims("table_small"); mb = MeshBuilder(); rng = random.Random(5); K.paint("#6F8A94", "#EFE6CF"); th = .030; ex, ey = w / 2 - .075, d / 2 - .075; zl = h - th
    for sx in (-1, 1):
        for sy in (-1, 1): mb.beam((sx * (ex + .012), sy * (ey + .012), 0), (sx * ex, sy * ey, zl), .052, .052, mat="PAINT_A", bevel=.006, up=(0, 1, 0))
        bit(mb, (.022, 2 * ey - .05, .085), (sx * ex, 0, zl - .0425), "PAINT_A"); plank(mb, (.028, 2 * ey - .02, .035), (sx * (ex + .009), 0, .16), "PAINT_A", None)
    bit(mb, (2 * ex - .05, .022, .085), (0, ey, zl - .0425), "PAINT_A")
    for s in (-1, 1): bit(mb, (.135, .022, .085), (s * (ex - .092), -ey, zl - .0425), "PAINT_A")                      # Zarge vorn neben der Schublade
    bit(mb, (.36, .022, .012), (0, -ey, zl - .079), "PAINT_A")
    def inside(x, y, z):
        K.paper(mb, (x - .05, y + .055, z), .13, .085, 12, "PAL_Paper", .02, 2); K.paper(mb, (x - .02, y + .06, z + .004), .12, .08, -9, "PAL_WoolCream", .0, 0); cyl(mb, (x + .09, y + .05, z), (x + .09, y + .05, z + .028), .014, None, "PAL_WoolRed", 10); cyl(mb, (x + .09, y + .05, z + .028), (x + .09, y + .05, z + .032), .018, None, FRESH, 10)
    drawer(mb, (0, -ey - .011, zl - .042), .33, .062, out=.032, depth=.20, inside=inside)
    top_boards(mb, w, d, h, th, 6, rng)
    n = 7
    for i in range(n): plank(mb, (2 * ex + .02, .062, .014), (0, -ey + .035 + i * (2 * ey - .07) / (n - 1), .1845), FRESH if i % 3 else OLD, rng, wild=1.6)
    z = .1915
    for t, m, a, s in ((.032, "PAL_WoolBlue", 4, (.15, .21)), (.024, "PAL_Leather", -7, (.14, .20)), (.028, "PAL_WoolGreen", 9, (.13, .185))): K.book(mb, (-.17, -.06, z), (s[0], s[1], t), m, rz(90 + a)); z += t
    for k in range(3): K.softbox(mb, (.27 - k * .006, .30, .036), ("PAL_WoolRed", "PAL_WoolCream", "PAL_WoolRed")[k], at((.14, .02, .2105 + k * .034), rz(-3 + 2 * k)), .015, 2, .004)
    K.tin(mb, (-.02, .17, .1915), .036, .085, label="PAL_WoolOchre")
    return _fit(mb.build_object(name), "table_small")


def _map(mb, M, w, h, rng):
    """Karte des Forsts: Blatt mit hochgebogenen Ecken und Faltkanten, Waldflaechen, See, Bach, Hoehenlinien, Raster, rote Route."""
    Z = lambda x, y: .0014 + .0011 * abs(math.sin(x / w * math.pi * 3)) + .020 * max(0, (x / w + y / h) - .72) ** 2 * 6 + .018 * max(0, (-x / w - y / h) - .74) ** 2 * 6
    sheet(mb, lambda u, v: M @ V(((u - .5) * w, (v - .5) * h, Z((u - .5) * w, (v - .5) * h))), 12, 8, .0012, "PAL_Paper"); up = .0024
    def blob(cx, cy, r, mat, lob, z, sq=1.0): slab(mb, [(cx + math.cos(a) * r * (1 + .22 * math.sin(a * lob + cx * 40)) * sq, cy + math.sin(a) * r * (1 + .16 * math.cos(a * (lob + 1)))) for a in [TAU * i / 14 for i in range(14)]], .0007, mat, M @ at((0, 0, z)))
    for cx, cy, r, l, q in ((-.22, .12, .13, 3, 1.5), (.20, .15, .11, 4, 1.4), (-.10, -.16, .10, 3, 1.8), (.27, -.13, .075, 5, 1.2)): blob(cx * w / .9, cy * h / .62, r * h / .62, "PAL_Grass", l, up, q)
    blob(.05 * w / .9, .02, .055, "PAL_EnamelBlue", 3, up + .0008, 1.7)
    line = lambda pts, r, mat, z=up + .0014: tube(mb, [M @ V((x, y, z)) for x, y in pts], r, mat, 4)
    line(spline([(-w * .46, h * .30), (-w * .25, h * .14), (-.05, .05), (.12, -.03), (w * .30, -h * .20), (w * .44, -h * .34)], 3), .0016, "PAL_EnamelBlue")
    for r in (.030, .050, .072): tube(mb, [M @ V((-w * .30 + math.cos(a) * r * 1.4, h * .22 + math.sin(a) * r * (1 + .2 * math.sin(3 * a)), up + .0012)) for a in [TAU * i / 12 for i in range(12)]], .0009, "PAL_WoodDark", 3, closed=True)
    for i in range(1, 4): bit_line(mb, M, (-w / 2 + .03 + (w - .06) * i / 4, -h / 2 + .03), (-w / 2 + .03 + (w - .06) * i / 4, h / 2 - .03), up)
    for i in range(1, 3): bit_line(mb, M, (-w / 2 + .03, -h / 2 + .03 + (h - .06) * i / 3), (w / 2 - .03, -h / 2 + .03 + (h - .06) * i / 3), up)
    route = [(-w * .33, -h * .28), (-w * .14, -h * .10), (.06, h * .17), (w * .24, h * .23)]
    for (x0, y0), (x1, y1) in zip(route, route[1:]):
        for k in range(5): t0, t1 = k / 5 + .03, k / 5 + .13; line([(x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0), (x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1)], .0018, "PAL_SignalRed", up + .0020)
    return [M @ V((x, y, up)) for x, y in route]


def bit_line(mb, M, a, b, z, w=.0012, mat="PAL_WoodWeathered"):
    a, b = V((*a, z)), V((*b, z)); d = b - a; K.bit_m(mb, (d.length, w, .0006), M @ at((a + b) / 2, Matrix.Rotation(math.atan2(d.y, d.x), 3, "Z")), mat)


def map_table(name="SM_Furn_map_table"):
    """Kartentisch: Blatt mit Karte des Forsts (Nadeln, roter Faden, Kompass, Lupe, Lineal, Kaffee, Notizbuch), zwei flache Kartenschubladen je Seite,
    unten Fach mit Kartenrollen im Korb und Buechern."""
    w, d, h = _dims("map_table"); mb = MeshBuilder(); rng = random.Random(9); K.paint("#5C7058", "#D9C79A"); top = h - .082; th = .036; ex, ey = w / 2 - .085, d / 2 - .085; zl = top - th
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.beam((sx * ex, sy * ey, 0), (sx * ex, sy * ey, zl), .070, .070, mat="PAINT_A", bevel=.007, up=(0, 1, 0)); bit(mb, (.082, .082, .05), (sx * ex, sy * ey, .025), DARK)
        bit(mb, (.024, 2 * ey - .07, .17), (sx * ex, 0, zl - .085), "PAINT_A"); plank(mb, (.03, 2 * ey - .07, .05), (sx * ex, 0, .20), "PAINT_A", None)
    bit(mb, (2 * ex - .07, .024, .17), (0, ey, zl - .085), "PAINT_A"); bit(mb, (2 * ex - .07, .022, .17), (0, -ey + .012, zl - .085), DARK)
    for r in range(2):                                                                                          # vier flache Schubladen mit Etikett und Griffmuschel
        for s in (-1, 1):
            c = (s * .285, -ey - .001 - (.028 if (r, s) == (0, 1) else 0), zl - .044 - r * .082); plank(mb, (.545, .020, .074), c, "PAINT_B", rng, bevel=.004, wild=.3)
            for q in (-1, 1): turn(mb, [(.013, 0), (.012, .006), (.007, .012), (0, .013)], BRASS, at((c[0] + q * .17, c[1] - .010, c[2]), rx(90)), 10)
            bit(mb, (.085, .002, .030), (c[0], c[1] - .011, c[2]), BRASS); bit(mb, (.074, .002, .021), (c[0], c[1] - .0125, c[2]), "PAL_Paper")
    top_boards(mb, w, d, top, th, 6, rng, FRESH)
    for y in (-.22, -.075, .07, .215): plank(mb, (2 * ex + .02, .135, .018), (0, y, .234), OLD if y == .07 else FRESH, rng, wild=1.4)
    z0 = .243; bx = .36                                                                                         # Korb mit Kartenrollen
    turn(mb, [(0, 0), (.105, 0), (.125, .05), (.130, .13), (.137, .135), (.137, .15), (.122, .15), (.112, .03), (0, .03)], "PAL_Rope", at((bx, 0, z0)), 16)
    for x, y, r, L, a, b in ((-.05, .03, .022, .30, 6, -14), (.03, .05, .026, .31, -9, 8), (.055, -.03, .020, .28, 10, 12), (-.02, -.05, .024, .32, 12, -4), (-.005, .005, .017, .27, -3, 3)):
        M = at((bx + x, y, z0 + .035), rx(a) @ ry(b)); turn(mb, [(0, 0), (r, 0), (r, L), (r * .72, L), (r * .72, L - .03, "PAL_WoodDark"), (0, L - .03)], "PAL_Paper", M, 12); turn(mb, [(r, L * .62), (r + .002, L * .63), (r + .002, L * .67), (r, L * .68)], "PAL_WoolRed", M, 12)
    K.books(mb, -.56, -.24, -.12, z0, rng, (.17, .23), (.13, .17))
    for k, (m, yaw) in enumerate((("PAL_CrateOlive", 5), ("PAL_WoolRed", -8))): K.book(mb, (-.06, .02, z0 + k * .032), (.17, .23, .030), m, rz(90 + yaw))
    M = at((-.06, .035, top + .0006), rz(3)); route = _map(mb, M, .90, .62, rng)
    for p, m in zip(route, ("PAL_SignalRed", "PAL_FlowerYellow", "PAL_SignalRed", "PAL_WoolBlue")): K.pin(mb, p, m, .026, .006)
    hz = V((0, 0, .022)); tube(mb, [p + hz for p in route], .0011, "PAL_SignalRed", 4)
    c = (.52, .27, top); turn(mb, [(0, 0), (.040, 0), (.043, .004), (.043, .014), (.039, .017), (.036, .013), (.036, .012, "PAL_Enamel"), (0, .012)], BRASS, at(c), 20)   # Kompass
    for s, m in ((1, "PAL_SignalRed"), (-1, "PAL_MetalDark")): slab(mb, [(0, -.005), (s * .030, 0), (0, .005)][::s], .0015, m, at((c[0], c[1], top + .0135), rz(35)))
    K.ring(mb, [(.036, .0), (.045, .002), (.045, .006), (.036, .007)], BRASS, at((c[0] + .004, c[1] + .055, top + .034), rx(66)), 18)
    lp = V((.22, -.18, top + .010)); tube(mb, [lp + polar(TAU * k / 18, .040) for k in range(18)], .0045, BRASS, 6, closed=True); cyl(mb, lp - V((0, 0, .002)), lp + V((0, 0, .002)), .038, None, "PAL_Glass", 18); cyl(mb, lp + polar(-.7, .044), lp + polar(-.7, .058), .005, None, BRASS, 8); cyl(mb, lp + polar(-.7, .056), lp + polar(-.7, .135), .0075, .009, RED, 10)
    bit(mb, (.40, .030, .003), (-.25, -.24, top + .0045), BRASS, rz(9))
    for k in range(9): q = rz(9) @ V((-.18 + k * .045, .010, 0)); bit(mb, (.0014, .010 if k % 2 else .007, .0008), (-.25 + q.x, -.24 + q.y, top + .0063), IRON, rz(9))
    K.mug(mb, (.53, -.30, top), yaw=-35, h=.0815, r=.038); K.pencil(mb, (.05, -.335, top + .0002), 12)
    K.open_book(mb, (.55, -.02, top), 82, .095, .14, "PAL_WoolBlue"); K.pencil(mb, (.53, -.02, top + .022), 60, .13, "PAL_WoolRed")
    chip = [(-.03, -.022), (.02, -.028), (.034, .006), (.006, .028), (-.030, .016)]; slab(mb, chip, .024, "PAL_Rock", at((-.44, .29, top + .002), rz(20)), .006)
    turn(mb, [(0, 0), (.020, 0), (.020, .30), (.014, .30), (.014, .28, DARK), (0, .28)], "PAL_Paper", at((-.62, -.18, top + .020), rx(-90)), 12)
    return _fit(mb.build_object(name), "map_table")


def firefinder_stand(name="SM_Furn_firefinder_stand"):
    """Feuerpeiler nach Osborne-Art auf Schraenkchen: Korpus mit Rahmentueren, Messingscharnieren und Lueftungsschlitz, runder Tisch mit Kartenscheibe,
    Gradring mit Teilstrichen, drehbarer Ring mit Diopter und Rosshaar-Visier, Stift und Notizblock am Schrank, Fernglasriemen."""
    w, d, h = _dims("firefinder_stand"); mb = MeshBuilder(); rng = random.Random(4); K.paint("#8C4A38", "#EFE6CF"); R = w / 2; zc = h - .20
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.beam((sx * .27, sy * .27, 0), (sx * .265, sy * .265, zc - .03), .055, .055, mat="PAINT_A", bevel=.006, up=(0, 1, 0)); mb.beam((sx * .262, sy * .262, zc - .14), (sx * .325, sy * .325, zc - .030), .04, .035, mat=DARK, bevel=.004)
    for i in range(4): z = .10 + i * .115; [plank(mb, (.016, .49, .110), (s * .268, 0, z + .03), "PAINT_A", rng, wild=.3) for s in (-1, 1)]; plank(mb, (.49, .016, .110), (0, .268, z + .03), "PAINT_A", rng, wild=.3)
    bit(mb, (.50, .50, .02), (0, 0, .075), DARK); bit(mb, (.49, .018, .05), (0, -.27, zc - .055), "PAINT_A"); bit(mb, (.49, .018, .035), (0, -.27, .083), "PAINT_A"); bit(mb, (.50, .012, .40), (0, -.245, .30), DARK)
    zd, hd = .306, .395
    for s in (-1, 1):                                                                                           # zwei Rahmentueren
        x = s * .1225; plank(mb, (.236, .012, hd), (x, -.262, zd), "PAINT_B", None, bevel=.003)
        for q in (-1, 1): bit(mb, (.036, .010, hd), (x + q * .100, -.273, zd), "PAINT_A"); bit(mb, (.166, .010, .036), (x, -.273, zd + q * (hd / 2 - .018)), "PAINT_A")
        for q in (-1, 1): K.hinge(mb, (s * .243, -.277, zd + q * .13), None, .034, .038, BRASS)
        K.knob(mb, (s * .026, -.278, zd + .02), r=.010)
    n = 7                                                                                                       # runde Platte aus Brettern
    for i in range(n):
        y0, y1 = -R * .985 + i * (2 * R * .985) / n + .0025, -R * .985 + (i + 1) * (2 * R * .985) / n - .0025; f = lambda y: math.sqrt(max(R * R - y * y, .006)); m = 5
        pts = [(-f(y0 + (y1 - y0) * k / m), y0 + (y1 - y0) * k / m) for k in range(m + 1)][::-1] + [(f(y0 + (y1 - y0) * k / m), y0 + (y1 - y0) * k / m) for k in range(m + 1)]; slab(mb, pts, .030, FRESH, at((0, 0, zc - .012)), .004)
    K.ring(mb, [(R * .60, zc - .03), (R * .93, zc - .03), (R * .93, zc - .012), (R * .60, zc - .012)], DARK, None, 28); zt = zc + .018
    turn(mb, [(0, zt), (.385, zt), (.385, zt + .006), (0, zt + .006)], "PAL_Paper", None, 40); zp = zt + .006
    K.ring(mb, [(.386, zt), (.440, zt), (.444, zt + .004), (.444, zt + .012), (.440, zt + .015), (.390, zt + .015), (.386, zt + .011)], BRASS, None, 48)
    for k in range(36): a = TAU * k / 36; L = .026 if k % 9 == 0 else .018 if k % 3 == 0 else .010; bit(mb, (L, .0022 if k % 3 else .0036, .001), polar(a, .436 - L / 2, zt + .0152), IRON, rz(math.degrees(a)))
    blob = lambda cx, cy, r, m, l, z: slab(mb, [(cx + math.cos(a) * r * (1 + .25 * math.sin(a * l)) * 1.3, cy + math.sin(a) * r * (1 + .2 * math.cos(a * 3))) for a in [TAU * i / 14 for i in range(14)]], .0008, m, at((0, 0, z)))
    for q in ((-.16, .14, .09, "PAL_Grass", 3), (.15, .17, .08, "PAL_Grass", 4), (-.15, -.17, .085, "PAL_Grass", 5), (.19, -.10, .07, "PAL_Grass", 3), (.06, .02, .035, "PAL_EnamelBlue", 2)): blob(*q, zp)
    for r in (.10, .20, .30): tube(mb, [polar(TAU * k / 32, r, zp + .001) for k in range(32)], .0008, OLD, 3, closed=True)
    for k in range(4): a = math.pi / 4 * k; bit(mb, (.74, .0014, .0006), (0, 0, zp + .0005), OLD, rz(45 * k))
    tube(mb, spline([(-.34, -.05, zp + .001), (-.15, .0, zp + .001), (.06, .02, zp + .001), (.22, .06, zp + .001), (.33, .16, zp + .001)], 4), .0015, "PAL_EnamelBlue", 4)
    slab(mb, [(-.014, .25), (0, .24), (.014, .25), (0, .33)], .0012, "PAL_SignalRed", at((0, 0, zp + .0006)))
    yaw = math.radians(28); D = rz(28); zb = zt + .0165                                                          # drehbarer Ring mit Visieren
    K.ring(mb, [(.398, zb), (.424, zb), (.424, zb + .007), (.398, zb + .007)], IRON, None, 40)
    P = lambda x, y, z: D @ V((x, y, 0)) + V((0, 0, z))
    bit(mb, (.80, .020, .005), P(0, 0, zb + .010), BRASS, D)
    for k in range(17): bit(mb, (.0014, .009 if k % 4 else .014, .0008), P(-.36 + k * .045, -.004, zb + .0128), IRON, D)
    zs = zb + .0125; hh = h - zs                                                                                # hinteres Visier: Rahmen mit Rosshaar; vorderes: Diopterblech
    for q in (-1, 1): bit(mb, (.007, .006, hh - .006), P(.405, q * .034, zs + hh / 2 - .003), BRASS, D); cyl(mb, P(.405, q * .034, zs + hh - .010), P(.405, q * .034, zs + hh), .006, .004, BRASS, 8)
    bit(mb, (.007, .074, .006), P(.405, 0, zs + hh - .010), BRASS, D); bit(mb, (.016, .080, .008), P(.405, 0, zs + .002), BRASS, D); cyl(mb, P(.405, 0, zs), P(.405, 0, zs + hh - .010), .0009, None, IRON, 4)
    slab(mb, [(-.026, 0), (.026, 0), (.022, .10), (.0, .118), (-.022, .10)], .004, BRASS, at(P(-.407, 0, zs), D @ rz(90) @ rx(90))); cyl(mb, P(-.4125, 0, zs + .072), P(-.4005, 0, zs + .072), .006, None, IRON, 10); bit(mb, (.018, .062, .008), P(-.407, 0, zs + .002), BRASS, D)
    cyl(mb, P(-.10, .010, zb + .012), P(-.10, .010, zb + .028), .009, .007, BRASS, 10)
    M = at((-.291, -.02, .42), rz(-90)); K.bit_m(mb, (.12, .006, .16), M @ at((0, -.003, 0)), DARK); sheet(mb, lambda u, v: M @ V(((u - .5) * .105, -.0075 - .014 * max(0, .4 - v) ** 2 * 5, (v - .5) * .14)), 2, 5, .0015, "PAL_Paper")   # Klemmbrett links
    for k in range(5): K.bit_m(mb, (.07 if k != 3 else .045, .001, .003), M @ at((-.006, -.009, .038 - k * .016)), OLD)
    K.bit_m(mb, (.05, .008, .016), M @ at((0, -.009, .072)), GREY); tube(mb, [M @ V((.05, -.006, .06)), M @ V((.066, -.014, .02)), M @ V((.060, -.012, -.05))], .0012, "PAL_Rope", 4); cyl(mb, M @ V((.060, -.012, -.05)), M @ V((.058, -.012, -.14)), .004, .0035, "PAL_WoolOchre", 6)
    return _fit(mb.build_object(name), "firefinder_stand")


# ---------------------------------------------------------------------------------------------------------------- Ofen
def stove_wood(name="SM_Furn_stove_wood"):
    """Gusseiserner Holzofen auf Steinplatten: geschwungene Beine, Feuertuer mit gewoelbtem Sichtfenster und Glut, Zierleisten, Aschenlade, Reling mit
    Topflappen und Wollsocken zum Trocknen, Kochringe, Emaillekessel, Rohr mit Drosselklappe; daneben gestapelte Scheite, Schuerhaken und Schaufel."""
    w, d, h = _dims("stove_wood"); mb = MeshBuilder(); rng = random.Random(21); st = .036; g = .008; bx = -.085
    xs = (-.40, -.13, .14, .40); ys = (-.40, -.01, .40)                                                          # Steinplatten, ungleich
    for i in range(3):
        for j in range(2):
            x0, x1, y0, y1 = xs[i] + (g / 2 if i else 0), xs[i + 1] - (g / 2 if i < 2 else 0), ys[j] + (g / 2 if j else 0) + (.03 * (i - 1) if j else 0), ys[j + 1] - (g / 2 if not j else 0) + (.03 * (i - 1) if not j else 0); t = st - rng.uniform(0, .004)
            mb.box((x1 - x0, y1 - y0, t), loc=((x0 + x1) / 2, (y0 + y1) / 2, t / 2), mat="PAL_Rock" if (i + j) % 2 else "PAL_Ash", bevel=.007)
    bw, bd, bh, z0 = .46, .42, .38, st + .10; cy = .045; fy = cy - bd / 2; top = z0 + bh + .045
    for sx in (-1, 1):                                                                                          # geschwungene Beine
        for sy in (-1, 1): tube(mb, spline([(bx + sx * (bw / 2 - .05), cy + sy * (bd / 2 - .05), z0 + .02), (bx + sx * (bw / 2 - .012), cy + sy * (bd / 2 - .012), z0 - .02), (bx + sx * (bw / 2 - .030), cy + sy * (bd / 2 - .030), st + .035), (bx + sx * (bw / 2 + .004), cy + sy * (bd / 2 + .004), st + .010)], 3), [.030, .029, .028, .026, .022, .018, .015, .016, .020, .020], IRON, 8)
    mb.box((bw + .03, bd + .03, .022), loc=(bx, cy, z0 + .004), mat=IRON, bevel=.006); mb.box((bw, bd, bh), loc=(bx, cy, z0 + bh / 2), mat=IRON, bevel=.008)
    mb.box((bw + .036, bd + .036, .016), loc=(bx, cy, z0 + bh + .004), mat=IRON, bevel=.006); mb.box((bw + .07, bd + .07, .030), loc=(bx, cy, top - .015), mat=IRON, bevel=.008)
    for sx in (-1, 1):                                                                                          # Seitenbleche mit Rahmen und Rippen
        x = bx + sx * (bw / 2 + .004); bit(mb, (.010, bd - .07, bh - .08), (x, cy, z0 + bh / 2), IRON)
        for k in range(5): bit(mb, (.010, .010, bh - .12), (x + sx * .007, cy - .12 + k * .06, z0 + bh / 2), GREY)
    arch = lambda W, H, r, n=8: [(-W / 2, 0), (W / 2, 0)] + [(W / 2 * math.cos(math.pi * i / n), H - r + r * math.sin(math.pi * i / n)) for i in range(n + 1)]
    F = lambda x, y, z: at((bx + x, y, z), rx(90)); zt = z0 + .115
    slab(mb, arch(.30, .245, .10), .014, GREY, F(0, fy + .002, zt), .003); slab(mb, arch(.255, .205, .085), .010, IRON, F(0, fy - .012, zt + .02), .003); slab(mb, arch(.175, .120, .055), .003, "PAL_Ember", F(0, fy - .0215, zt + .062))
    for k in (-1, 0, 1): bit(mb, (.007, .006, .118 if k == 0 else .092), (bx + k * .044, fy - .0265, zt + (.120 if k == 0 else .108)), IRON)
    bit(mb, (.172, .006, .007), (bx, fy - .0265, zt + .105), IRON); tube(mb, [(bx + x, fy - .023, zt + .062 + z) for x, z in arch(.182, .127, .058)], .006, BRASS, 6, closed=True)
    for z in (.045, .125): cyl(mb, (bx - .152, fy - .012, zt + z - .018), (bx - .152, fy - .012, zt + z + .018), .009, None, GREY, 10)
    tube(mb, spline([(bx + .118, fy - .020, zt + .115), (bx + .135, fy - .045, zt + .115), (bx + .140, fy - .060, zt + .095), (bx + .140, fy - .060, zt + .045)], 3), .0055, GREY, 7); turn(mb, [(.006, 0), (.011, .010), (.012, .035), (.008, .058), (0, .062)], RED, at((bx + .140, fy - .060, zt + .062), rx(180)), 10)
    mb.box((.27, .014, .062), loc=(bx, fy - .007, z0 + .058), mat=GREY, bevel=.004); K.handle(mb, (bx - .035, fy - .014, z0 + .058), (bx + .035, fy - .014, z0 + .058), (0, -.022, 0), .004)
    for x, y, r in ((-.115, -.075, .082), (.115, -.075, .066)):                                                  # Kochringe
        turn(mb, [(r, 0), (r + .008, .003), (r, .005), (r - .006, .003), (r * .55, .003), (r * .52, .005), (r * .46, .003), (0, .003)], GREY, at((bx + x, cy + y, top - .001)), 20)
    px, py = bx, cy + .115; turn(mb, [(.078, 0), (.078, .010), (.064, .016), (.060, .05), (.056, .052)], IRON, at((px, py, top)), 18); cyl(mb, (px, py, top + .04), (px, py, h - .10), .052, None, IRON, 18)
    turn(mb, [(.052, 0), (.058, .004), (.058, .020), (.052, .024)], GREY, at((px, py, h - .14)), 18); cyl(mb, (px, py, h - .12), (px, py, h), .0545, None, IRON, 18)
    cyl(mb, (px + .05, py, top + .17), (px + .085, py, top + .17), .004, None, GREY, 6); turn(mb, [(.004, 0), (.010, .004), (.011, .024), (.006, .030)], BRASS, at((px + .083, py, top + .17), ry(90)), 10)
    K.kettle(mb, (bx - .115, cy - .075, top + .004), 200, "PAL_EnamelBlue", .92)
    turn(mb, [(0, 0), (.052, 0), (.060, .008), (.062, .048), (.066, .050), (.066, .054), (.058, .054), (.056, .040), (.056, .038, "PAL_MushroomCap"), (0, .040)], "PAL_Enamel", at((bx + .115, cy - .075, top + .004)), 16); tube(mb, [(bx + .172, cy - .080, top + .05), (bx + .26, cy - .10, top + .058)], [.006, .0075], "PAL_Enamel", 6)
    tube(mb, [(bx + .09, cy - .06, top + .044), (bx + .05, cy - .01, top + .12)], [.007, .0055], FRESH, 6)
    yr = fy - .058; zr = top - .035                                                                              # Reling vorn, daran Socken und Topflappen
    cyl(mb, (bx - .25, yr, zr), (bx + .25, yr, zr), .0065, None, BRASS, 10)
    for x in (-.235, .235): cyl(mb, (bx + x, yr, zr), (bx + x, fy - .015, zr + .010), .005, None, BRASS, 8); K.ball(mb, (bx + x * 1.075, yr, zr), .010, BRASS, 10, 6)
    for x, m, b in ((.150, "PAL_WoolRed", "PAL_WoolCream"), (.222, "PAL_WoolCream", "PAL_WoolRed")):
        K.sock(mb, None, m, b, at((bx + x - .018, yr - .008, zr - .008), rz(-14)), .165, .026); tube(mb, [(bx + x - .018, yr - .008, zr - .01), (bx + x - .018, yr - .004, zr + .009), (bx + x - .018, yr + .009, zr + .004), (bx + x - .018, yr + .007, zr - .018)], .004, b, 5)
    sheet(mb, lambda u, v: (bx - .205 + (u - .5) * .10, yr - .008 - .006 * math.sin(v * 3 + u * 4), zr - .012 - v * .105), 4, 4, .010, "PAL_WoolOchre", lambda i, j: "PAL_WoolCream" if (i + j) % 2 else None); tube(mb, [(bx - .205 + math.cos(a) * .010, yr - .003, zr - .002 + math.sin(a) * .014) for a in [TAU * k / 8 for k in range(8)]], .003, "PAL_WoolRed", 4, closed=True)
    sx0 = .285; R = Matrix.Rotation(math.pi / 2, 3, "Z")                                                          # Scheite rechts gestapelt
    for x, z, a, L in ((sx0 - .045, 0, 0, .34), (sx0 + .050, 0, 180, .36), (sx0 + .004, .046, 90, .33), (sx0 - .045, .092, 0, .35), (sx0 + .052, .095, 200, .32), (sx0 + .004, .140, 180, .34)): K.split(mb, (x, .10 + rng.uniform(-.015, .015), st + .046 + z), L, .052, R @ rx(a) , rng, 84)
    K.log(mb, (sx0 - .035, -.07, st + .224), (sx0 - .030, .26, st + .222), .036, .034, rng); K.log(mb, (sx0 + .045, -.05, st + .218), (sx0 + .043, .25, st + .220), .030, .032, rng)
    hx = .372; hy = -.20                                                                                        # Staender mit Schuerhaken und Schaufel
    turn(mb, [(0, 0), (.046, 0), (.046, .006), (.012, .016), (.007, .022), (.007, .40), (.012, .405), (.010, .42), (0, .425)], IRON, at((hx - .025, hy, st)), 14); tube(mb, [(hx - .058, hy - .035, st + .375), (hx - .025, hy, st + .385), (hx + .004, hy - .035, st + .375)], .004, IRON, 5)
    q = V((hx - .060, hy - .040, st)); tube(mb, [q + V(p) for p in ((0, 0, .392), (0, 0, .07), (-.004, -.012, .045), (-.006, -.032, .048))], .004, GREY, 6); turn(mb, [(.005, 0), (.009, .01), (.008, .05), (.011, .06), (0, .066)], RED, at(q + V((0, 0, .375))), 8)
    q = V((hx + .004, hy - .040, st)); tube(mb, [q + V((0, 0, .392)), q + V((0, 0, .12))], .004, GREY, 6); turn(mb, [(.005, 0), (.009, .01), (.008, .05), (.011, .06), (0, .066)], RED, at(q + V((0, 0, .375))), 8); sheet(mb, lambda u, v: q + V(((u - .5) * .062, .004 - .016 * (2 * u - 1) ** 2, .125 - v * .085)), 4, 2, .003, GREY)
    return _fit(mb.build_object(name), "stove_wood")


# ---------------------------------------------------------------------------------------------------------------- Betten
def bed_wood(name="SM_Furn_bed_wood"):
    """Holzbett: Pfosten aus geschaeltem Rundholz, Kopfteil aus Brettern mit ausgesaegter Tanne, Matratze, umgeschlagenes Leintuch, Karodecke mit Falten,
    zwei Kissen, gestrickte Decke ueber dem Fussende, offenes Buch; unter dem Bett eine Schublade auf Kufen und Hausschuhe. Kopf bei +Y."""
    w, d, h = _dims("bed_wood"); mb = MeshBuilder(); rng = random.Random(31); K.paint("#A65E44", "#EFE6CF"); yh, yf = d / 2 - .045, -d / 2 + .045; xp = w / 2 - .045
    for x in (-xp, xp):
        for y, top in ((yh, h), (yf, .475)):
            turn(mb, [(.036, 0), (.041, .01), (.042, .12), (.040, .30), (.041, top - .045), (.034, top - .030), (.040, top - .018), (.036, top - .005), (.022, top)], FRESH, at((x, y, 0)), 12, wob=.03, rng=rng)
        plank(mb, (.032, d - .17, .13), (x + math.copysign(.004, x), 0, .235), "PAINT_A", None)
        for y in (yh - .075, yf + .075): turn(mb, [(.012, 0), (.011, .004), (0, .006)], BRASS, at((x + math.copysign(.020, x), y, .235), ry(90 if x > 0 else -90)), 8)
    for i in range(3): plank(mb, (2 * xp - .05, .024, .094), (0, yh, .30 + i * .099), "PAINT_A", rng, wild=.4)
    pts = [(-.40, 0), (.40, 0), (.40, .012)] + [(.40 - .8 * k / 10, .012 + .028 * math.sin(math.pi * k / 10)) for k in range(1, 10)] + [(-.40, .012)]
    slab(mb, pts, .034, FRESH, at((0, yh + .017, .549), rx(90)), .004)
    for i in range(2): plank(mb, (2 * xp - .05, .024, .094), (0, yf, .235 + i * .099), "PAINT_A", rng, wild=.4)
    cyl(mb, (-xp, yf, .41), (xp, yf, .41), .024, None, FRESH, 10)
    for k in range(9): bit(mb, (.86, .06, .014), (0, -.86 + k * .215, .245), OLD)
    K.softbox(mb, (.885, 1.93, .155), "PAL_WoolCream", at((0, 0, .333)), .045, 2, .008, 2)                          # Matratze, Oberkante 0.41
    for x in (-.24, .20): K.cushion(mb, .42, .32, .13, "PAL_WoolCream", at((x, .74, .412), rz(rng.uniform(-5, 5)) @ rx(16)), 9, 7, dent=.022, pinch=.05, seed=x, piping="PAL_WoolBlue")
    zt = .425; P = [(-.462, .20), (-.468, .30), (-.462, .385), (-.435, .418), (-.38, zt), (.38, zt), (.435, .418), (.462, .385), (.468, .30), (.462, .185)]
    ztop = lambda x, y: .012 + .016 * K.wrinkle(x, y, 1.0, 4.5) + .010 * K.wrinkle(x, y, 3, 11) + .018 * math.exp(-((x - .08) ** 2 / .05 + (y + .2) ** 2 / .3))
    def quilt(u, v, y0=-.97, y1=.40, lift=0.0, seed=1.0):                                                          # Decke: liegt auf, wirft Beulen (jemand hat hier geschlafen)
        x, z = K.path_at(P, u); y = y0 + (y1 - y0) * v; flat = max(0, 1 - max(0, abs(x) - .30) / .14); side = 1 - flat; f = math.sin(v * TAU * 3.2 + seed) * .6 + math.sin(v * TAU * 6.1 + 2 * seed) * .4
        z += lift + flat * ztop(x, y); x += math.copysign(side * (.006 + .010 * (f * .5 + .5) + lift * .8), x); z += (.018 * f if u < .06 or u > .94 else 0)
        return max(-.4985, min(.4985, x)), y, z
    karo = lambda i, j: "PAL_WoolCream" if (i % 4 == 1) != (j % 4 == 1) else "PAL_WoolOchre" if i % 4 == 1 else None
    sheet(mb, quilt, 24, 20, .020, "PAL_WoolRed", karo)
    sheet(mb, lambda u, v: quilt(u, v, .30, .47, .018, 1.0), 22, 3, .012, "PAL_WoolCream", lambda i, j: "PAL_WoolBlue" if j == 1 else None)      # umgeschlagenes Leintuch
    prof = [(yf - .052, .20), (yf - .052, .36), (yf - .040, .425), (yf, .446), (yf + .045, .438), (yf + .10, .448), (yf + .30, .452)]      # Strickdecke ueber dem Fussende
    def knit(u, v): y, z = K.path_at(prof, v); f = math.sin(u * TAU * 2.4) * (1 if v < .3 else .3); x = -.33 + .56 * u + .02 * (v - .5); return x, max(-d / 2 + .004, y - (.004 + .006 * f if v < .35 else 0)), (max(z, zt + ztop(x, y) + .026) if y > yf + .07 else z) + .003 * math.sin(v * 40)
    sheet(mb, knit, 9, 16, .012, "PAL_WoolGreen", lambda i, j: "PAL_WoolCream" if j in (2, 4, 13) else "PAL_WoolOchre" if j == 3 else None)
    K.open_book(mb, (.20, .12, .452), 24, .10, .15, "PAL_WoolBlue"); M = at((-.12, .20, .446), rz(-20))                 # Buch, Brille
    for s in (-1, 1): tube(mb, [M @ V((s * .030 + math.cos(a) * .022, math.sin(a) * .017, .006)) for a in [TAU * k / 10 for k in range(10)]], .0016, BRASS, 4, closed=True); tube(mb, [M @ V((s * .052, 0, .006)), M @ V((s * .055, .05, .012)), M @ V((s * .048, .10, .004))], .0014, BRASS, 4)
    tube(mb, [M @ V((-.008, .004, .007)), M @ V((0, .008, .008)), M @ V((.008, .004, .007))], .0014, BRASS, 4)
    x = w / 2 - .075                                                                                            # Bettkasten rechts: Front mit Seilgriff
    plank(mb, (.018, .80, .125), (x, .22, .092), FRESH, rng); bit(mb, (.50, .76, .012), (x - .26, .22, .038), OLD)
    for y in (-.17, .61): bit(mb, (.50, .014, .10), (x - .26, y, .09), OLD); bit(mb, (.50, .03, .03), (x - .26, y - .03 * (1 if y > 0 else -1), .015), DARK)
    tube(mb, spline([(x + .008, .14, .115), (x + .020, .15, .10), (x + .024, .22, .080), (x + .020, .29, .10), (x + .008, .30, .115)], 3), .006, "PAL_Rope", 6)
    for k in range(2): K.softbox(mb, (.30, .30, .05), ("PAL_WoolBlue", "PAL_WoolOchre")[k], at((x - .20 - .02 * k, .10 + .02 * k, .070 + k * .046)), .02, 1)
    return _fit(mb.build_object(name), "bed_wood")


def hammock(name="SM_Furn_hammock"):
    """Haengematte mit Gestell: Laengsbalken, zwei Kreuzfuesse, schraeg stehende Ausleger mit Streben, gestreiftes Tuch mit Spreizstab, Faecherschnueren,
    Fransen; darin Kissen, zerknuellte Decke und ein Buch. Kopf bei +Y."""
    w, d, h = _dims("hammock"); mb = MeshBuilder(); rng = random.Random(33); K.paint("#5F7D86", "#EFE6CF"); L = d / 2
    mb.beam((0, -.98, .105), (0, .98, .105), .075, .09, mat=FRESH, bevel=.007)
    for s in (-1, 1):
        plank(mb, (w, .085, .055), (0, s * .72, .0325), "PAINT_A", None, bevel=.007); [bit(mb, (.07, .09, .012), (q * (w / 2 - .035), s * .72, .006), IRON) for q in (-1, 1)]
        mb.beam((0, s * .90, .12), (0, s * (L - .040), h - .012), .07, .075, mat="PAINT_A", bevel=.007, up=(1, 0, 0)); mb.beam((0, s * .52, .14), (0, s * 1.105, .47), .05, .055, mat="PAINT_A", bevel=.006, up=(1, 0, 0))
        for q in (-1, 1):
            for y, z in ((s * .93, .13), (s * .93, .17), (s * 1.08, .45), (s * .56, .155)): stud(mb, (q * .036, y, z), (q, 0, 0), .010, .006, IRON)
        hk = V((0, s * (L - .105), h - .060)); tube(mb, [hk + V((0, s * .05, .01)), hk + V((0, s * .01, .006)), hk + V((0, -s * .012, -.012)), hk + V((0, s * .004, -.028)), hk + V((0, s * .018, -.012))], .005, GREY, 6); ring_y = hk + V((0, -s * .012, -.022))
        K.ring(mb, [(.016, -.003), (.022, 0), (.016, .003)], GREY, at(ring_y, rx(90)), 12)
        ye, ze = s * .90, .625; cyl(mb, (-.345, ye, ze), (.345, ye, ze), .014, None, FRESH, 10)
        for k in range(9): x = -.32 + k * .08; tube(mb, [ring_y + V((x * .02, -s * .012, 0)), ring_y.lerp(V((x, ye, ze)), .5) + V((0, 0, -.012)), (x, ye, ze + .012), (x, ye - s * .014, ze + .002)], .0030, "PAL_Rope", 4)
    def bed(u, v):
        x, y = (u - .5) * .68, -.89 + 1.78 * v; q = abs(2 * v - 1); sag = .29 * (1 - q ** 2.0); cup = .07 * (2 * u - 1) ** 2 * (1 - q ** 3) + .010 * math.sin(v * 26 + u * 4) * (1 - q) * abs(2 * u - 1); return x * (1 - .05 * (1 - q)), y, .628 - sag + cup
    stripes = ("PAL_WoolCream", "PAL_WoolBlue", "PAL_WoolCream", "PAL_WoolRed", "PAL_WoolCream", "PAL_WoolOchre", "PAL_WoolCream", "PAL_WoolRed", "PAL_WoolCream", "PAL_WoolBlue", "PAL_WoolCream")
    sheet(mb, bed, 11, 22, .012, "PAL_WoolCream", lambda i, j: stripes[i])
    for u in (0, 1):
        for k in range(24): p = V(bed(u, (k + 1) / 25)); o = 1 if u else -1; tube(mb, [p, p + V((o * .010, 0, -.022)), p + V((o * .007, rng.uniform(-.006, .006), -.058))], [.0035, .003, .0048], "PAL_WoolCream", 3)
    K.cushion(mb, .42, .27, .13, "PAL_WoolRed", at((0, .60, .49), rx(20)), 9, 7, dent=.02, stripe=lambda i, j: "PAL_WoolCream" if j in (2, 4) else None, piping="PAL_WoolCream")
    def bl(u, v):                                                                                               # Decke haengt links ueber den Rand
        t = u; q = -.78 + .62 * v; p = V(bed(min(1, .10 + t * 1.05) if t < .85 else .99, (q + .89) / 1.78)); w0 = .020 + .012 * K.wrinkle(u * 3, v * 3, 2, 1.6)
        if t < .28: k = (.28 - t) / .28; e = V(bed(.02, (q + .89) / 1.78)); return e.x - .022 - .010 * math.sin(v * 13), q, e.z + .022 - k * .20 + .012 * math.sin(v * 9)
        return p.x, q, p.z + w0 + .010
    sheet(mb, bl, 13, 10, .014, "PAL_WoolGreen", lambda i, j: "PAL_WoolCream" if j in (1, 8) else "PAL_WoolOchre" if j == 2 or j == 7 else None)
    p = V(bed(.62, .60)); K.book(mb, p + V((0, 0, .012)), (.13, .19, .026), "PAL_Leather", rz(28) @ rx(4))
    return _fit(mb.build_object(name), "hammock")


# ---------------------------------------------------------------------------------------------------------------- Wandregale
def _bracket(mb, x, y, z, s=.18, mat=IRON):
    """Regaltraeger aus Flachstahl mit Volute."""
    bit(mb, (.022, .005, s * 1.15), (x, y - .003, z - s * .575), mat); bit(mb, (.022, s * 1.1, .005), (x, y - s * .55, z - .0025), mat); tube(mb, spline([(x, y - .008, z - s * .95), (x, y - s * .30, z - s * .74), (x, y - s * .74, z - s * .34), (x, y - s * .95, z - .008)], 3), .005, mat, 5)
    for q in (.25, .85): stud(mb, (x, y - .005, z - s * q), (0, -1, 0), .006, .003, GREY)


def shelf_wall(name="SM_Furn_shelf_wall"):
    """Wandregal: zwei Bretter mit Seitenwangen, Rueckleisten und Reling; Buecher, Einmachglaeser mit Stoffhauben, Korb, Dosen, Kerze, Haengepflanze,
    unten Hakenleiste mit Tassen, Handtuch und Kraeuterbund."""
    w, d, h = _dims("shelf_wall"); mb = MeshBuilder(); rng = random.Random(41); K.paint("#6E8B7B", "#EFE6CF"); yb = d / 2
    for s in (-1, 1):                                                                                           # Wangen, unten geschweift
        pts = [(0, .12), (.10, .13), (.155, .19), (.28, .215), (.295, .235), (.295, .30), (.21, .40), (.20, .47), (.225, .52), (.225, .60), (.19, .70), (.09, .775), (0, h)]
        slab(mb, pts, .022, "PAINT_A", Matrix(((0, 0, 1, s * (w / 2 - .011) - .011), (-1, 0, 0, yb), (0, 1, 0, 0), (0, 0, 0, 1))), .003)
    for z, t in ((.755, .07), (.485, .06), (.18, .08)): plank(mb, (w - .046, .016, t), (0, yb - .008, z), "PAINT_A", rng, wild=0)
    for z, dep in ((.235, .280), (.545, .215)):
        n = 2; bw = (dep - .004) / n
        for i in range(n): plank(mb, (w - .046, bw, .022), (0, yb - bw / 2 - i * (bw + .004), z), FRESH, rng, wild=.3)
    cyl(mb, (-w / 2 + .02, yb - .205, .605), (w / 2 - .02, yb - .205, .605), .006, None, BRASS, 8)
    z1, z2 = .246, .556
    e = K.books(mb, -.565, -.27, yb - .195, z1, rng, (.17, .225), (.13, .16))
    for k, (r, hh, f, c) in enumerate(((.040, .125, "PAL_MushroomCap", "PAL_WoolRed"), (.036, .105, "PAL_FlowerYellow", None), (.042, .14, "PAL_BerryBlue", "PAL_WoolBlue"), (.034, .095, "PAL_Leaf", None))): K.jar(mb, (-.19 + k * .092, yb - .115 - .028 * (k % 2), z1), r, hh, f, cloth=c)
    turn(mb, [(0, 0), (.078, 0), (.092, .045), (.096, .10), (.102, .103), (.102, .116), (.088, .116), (.080, .02), (0, .02)], "PAL_Rope", at((.27, yb - .135, z1)), 16)                      # Korb mit Wolle
    for x, y, z, r, m in ((.235, 0, .10, .043, "PAL_WoolRed"), (.305, -.015, .098, .041, "PAL_WoolOchre"), (.275, .045, .115, .040, "PAL_WoolBlue")):
        K.ball(mb, (x, yb - .135 + y, z1 + z), r, m, 10, 6); [tube(mb, [V((x, yb - .135 + y, z1 + z)) + (rz(35 * q) @ rx(60 + 20 * q)) @ polar(TAU * k / 12, r * 1.02) for k in range(12)], .0026, m, 3, closed=True) for q in range(3)]
    for a in (-.35, .4): cyl(mb, (.285, yb - .14, z1 + .10), (.285 + a * .10, yb - .11 - abs(a) * .1, z1 + .235), .0032, .0032, FRESH, 6); K.ball(mb, (.285 + a * .10, yb - .11 - abs(a) * .1, z1 + .237), .006, "PAL_WoodRed", 6, 4)
    K.tin(mb, (.44, yb - .10, z1), .044, .115, label="PAL_WoolGreen"); K.tin(mb, (.525, yb - .15, z1), .036, .075, label="PAL_WoolOchre"); K.tin(mb, (.44, yb - .10, z1 + .115), .040, .07, "PAL_MetalGrey", "PAL_WoolRed")
    K.candle(mb, (-.42, yb - .115, z2), .019, .09, BRASS); K.matchbox(mb, (-.30, yb - .13, z2), 20)
    for k, m in enumerate(("PAL_WoolGreen", "PAL_WoolRed", "PAL_Leather")): K.book(mb, (-.14, yb - .105, z2 + k * .029), (.13, .19, .028), m, rz(90 + (-5, 6, -2)[k]))
    K.mug(mb, (-.13, yb - .10, z2 + .087), "PAL_EnamelGreen", "PAL_Enamel", 30, .034, .066, None)
    turn(mb, [(0, 0), (.040, 0), (.052, .075), (.057, .077), (.057, .092), (.047, .092), (.046, .080, "PAL_Dirt"), (0, .080)], "PAL_Brick", at((.10, yb - .105, z2)), 16)
    for k in range(9):                                                                                          # Efeu haengt ueber die Reling
        a = -2.7 + k * .30; out = V((math.cos(a) * .11, -abs(math.sin(a)) * .085, 0)); L = (.10, .16, .24, .20, .27, .17, .23, .14, .08)[k]; c = V((.10, yb - .105, z2 + .085))
        mb.strip([c, c + out * .6 + UP * .045, c + out + UP * .005, c + out * 1.12 - UP * L * .55, c + out * 1.10 - UP * L], polar(a + 1.57), .072, k % 4, "PAL_LeafBush", (.7, 1.15), (out.normalized() + UP * .5).normalized(), fold=.1)
    M = at((.32, yb - .035, z2), rx(-8)); K.bit_m(mb, (.17, .014, .125), M @ at((0, 0, .065)), RED); K.bit_m(mb, (.142, .003, .098), M @ at((0, -.008, .065)), "PAL_Paper"); _scene(mb, M @ at((0, -.0098, .065)), .125, .082)
    pine_cone(mb, (.50, yb - .11, z2), 1.0)
    plank(mb, (w - .06, .020, .055), (0, yb - .018, .115), FRESH, rng)                                              # Hakenleiste
    for k in range(6):
        x = -.50 + k * .20; tube(mb, [(x, yb - .026, .118), (x, yb - .055, .112), (x, yb - .062, .094), (x, yb - .050, .080), (x, yb - .038, .090)], .0036, BRASS, 5); cyl(mb, (x, yb - .027, .118), (x, yb - .031, .118), .010, None, BRASS, 10)
    for k, (m, r2) in enumerate((("PAL_Enamel", "PAL_EnamelBlue"), ("PAL_EnamelBlue", "PAL_Enamel"), ("PAL_WoolRed", "PAL_Enamel"))): hang_mug(mb, (-.50 + k * .20, yb - .050, .086), m, r2)
    sheet(mb, lambda u, v: (.10 + (u - .5) * (.03 + .115 * min(1, v * 2.2)), yb - .052 - .010 * math.sin(u * 14) * (1 - v * .5), .092 - v * .092), 9, 6, .006, "PAL_WoolCream", lambda i, j: "PAL_WoolRed" if j == 4 else None)
    for k in range(9): a = -.7 + k * .17; c = V((.30, yb - .050, .078)); mb.strip([c, c + V((math.sin(a) * .03, -.012 * math.cos(k * 2), -.035)), c + V((math.sin(a) * .06, -.02 * math.cos(k * 2), -.076))], (1, .3 * math.sin(k), 0), .034, k % 4, "PAL_LeafBush", (.7, 1.1), (0, -1, .3))
    turn(mb, [(.007, -.008), (.010, 0), (.007, .008)], "PAL_Rope", at((.30, yb - .050, .072)), 8); tube(mb, [(.30, yb - .050, .075), (.30, yb - .050, .096)], .002, "PAL_Rope", 4)
    turn(mb, [(0, 0), (.030, 0), (.037, .010), (.037, .013), (.029, .004), (0, .004)], IRON, at((.50, yb - .034, .040), rx(90)), 16); tube(mb, [(.50, yb - .036, .074), (.50, yb - .042, .096)], .004, IRON, 5)
    return _fit(mb.build_object(name), "shelf_wall")


def hang_mug(mb, p, mat, rim):
    """Tasse, die am Henkel an einem Haken haengt (Oeffnung schraeg nach unten vorn)."""
    p = V(p); r, h = .032, .062; M = at(p) @ ry(72).to_4x4() @ at((r + .016, 0, -h * .55)); q = lambda *c: M @ V(c)
    turn(mb, [(0, 0), (r * .92, 0), (r, .006), (r, h - .005), (r + .0014, h - .005, rim), (r + .0014, h), (r - .003, h), (r - .003, .006, mat), (0, .006)], mat, M, 14)
    tube(mb, [q(*c) for c in spline([(-r + .002, 0, h * .82), (-r - .018, 0, h * .78), (-r - .021, 0, h * .46), (-r + .001, 0, h * .24)], 3)], .0036, mat, 6)


def pine_cone(mb, loc, s=1.0, M=None, mat=DARK):
    """Tannenzapfen: gestaffelte Schuppenkraenze."""
    M = (M or at(loc)) @ Matrix.Scale(s, 4); prof = []; n = 6
    for i in range(n): t = i / n; r = .026 * math.sin(math.pi * (.22 + .74 * t)); z = .070 * t; prof += [(r * .72, z), (r, z + .003), (r * .95, z + .007)]
    turn(mb, prof + [(0, .074)], mat, M, 10, sharp=30, wob=.10, rng=random.Random(3))


def _scene(mb, M, w, h):
    """Kleines Landschaftsbild (lokal XZ, Front -Y): Himmel, Sonne, zwei Bergzuege, Tannen, See."""
    F = lambda pts, k, m: slab(mb, pts, .0006, m, M @ at((0, -.0004 * k, 0), rx(90))); a, b = w / 2, h / 2
    F([(-a, -b), (a, -b), (a, b), (-a, b)], 0, "PAL_FlowerYellow"); F([(a * .35 + math.cos(t) * h * .13, b * .35 + math.sin(t) * h * .13) for t in [TAU * i / 12 for i in range(12)]], 1, "PAL_MushroomCap")
    F([(-a, -b), (a, -b), (a, b * .1), (a * .6, b * .32), (a * .25, -b * .05), (-a * .15, b * .5), (-a * .5, b * .05), (-a, b * .3)], 2, "PAL_WoolBlue"); F([(-a, -b), (a, -b), (a, -b * .25), (a * .3, -b * .1), (-a * .3, -b * .35), (-a, -b * .12)], 3, "PAL_WoolGreen")
    F([(-a * .5, -b), (a * .7, -b), (a * .55, -b * .72), (-a * .1, -b * .62), (-a * .45, -b * .78)], 4, "PAL_EnamelBlue")
    for x, s in ((-.78, 1.0), (-.6, .7), (.82, .9)): F([(a * x - w * .055 * s, -b * .8), (a * x + w * .055 * s, -b * .8), (a * x, -b * .8 + h * .42 * s)], 5, "PAL_PinNeedle")


def frame(mb, M, w, h, t=.028, dep=.022, mat=RED, mat_board="PAL_Paper", art=True):
    """Bilderrahmen auf Gehrung (lokal XZ, Front -Y) mit Passepartout, Bild und Glasleiste."""
    a, b = w / 2, h / 2
    for pts in ([(-a, -b), (a, -b), (a - t, -b + t), (-a + t, -b + t)], [(a, -b), (a, b), (a - t, b - t), (a - t, -b + t)], [(a, b), (-a, b), (-a + t, b - t), (a - t, b - t)], [(-a, b), (-a, -b), (-a + t, -b + t), (-a + t, b - t)]): slab(mb, pts, dep, mat, M @ at((0, dep / 2, 0), rx(90)), .004)
    K.bit_m(mb, (w - 2 * t + .004, .005, h - 2 * t + .004), M @ at((0, .002, 0)), mat_board)
    if art: _scene(mb, M @ at((0, -.0016, 0)), w - 2 * t - .035, h - 2 * t - .035)


def trophy_shelf(name="SM_Furn_trophy_shelf"):
    """Fundstueck-Regal: Setzkasten mit Giebeldach und Faechern; Geweihstange, Ammonit, Bergkristalle, geschnitzter Baer, Vogelnest mit Eiern, Zapfen,
    Federn im Glas, alter Kompass, Muenze, Turmmodell, Zettelchen an jedem Fach."""
    w, d, h = _dims("trophy_shelf"); mb = MeshBuilder(); rng = random.Random(43); K.paint("#A0553F", "#EFE6CF"); yb = d / 2; dep = .27; H = .50
    n = 8
    for i in range(n): plank(mb, ((w - .06) / n - .003, .012, H - .02), (-w / 2 + .03 + (w - .06) / n * (i + .5), yb - .006, H / 2 + .005), OLD if i % 3 == 1 else FRESH, rng, wild=.3)
    for z in (.012, .255, H): plank(mb, (w - (.0 if z != .255 else .05), dep, .022), (0, yb - dep / 2, z), "PAINT_A", rng, wild=0)
    for x in (-w / 2 + .012, w / 2 - .012): plank(mb, (.022, dep - .004, H - .02), (x, yb - dep / 2, H / 2), "PAINT_A", None)
    for x, z0, z1 in ((-.20, .023, .244), (.22, .023, .244), (-.34, .266, .489), (.05, .266, .489), (.36, .266, .489)): plank(mb, (.016, dep - .012, z1 - z0), (x, yb - dep / 2 + .002, (z0 + z1) / 2), "PAINT_A", None, bevel=.003)
    A = V((0, 0, .735))                                                                                         # Giebel
    slab(mb, [(-w / 2 + .05, .511), (w / 2 - .05, .511), (0, .700)], .014, "PAINT_B", at((0, yb, 0), rx(90)), .003)
    for s in (-1, 1): e = V((s * w / 2, 0, .515)); u = (e - V((0, 0, .72))).normalized(); mb.box((( e - V((0, 0, .72))).length, dep + .02, .020), loc=(e + V((0, 0, .72))) / 2 + V((0, yb - dep / 2 - .01, .004)), mat="PAINT_A", bevel=.005, rot=ry(-math.degrees(math.atan2(u.z, u.x))))
    rowz = (.023, .266); lab = lambda x, z: (bit(mb, (.075, .002, .015), (x, yb - dep - .001, z), "PAL_Paper"), bit(mb, (.05, .001, .002), (x, yb - dep - .0025, z), DARK))
    for x, z in ((-.40, .012), (0, .012), (.40, .012), (-.46, .255), (-.14, .255), (.20, .255), (.47, .255)): lab(x, z)
    y0 = yb - .145
    ap = [(math.cos(t) * .012 * 1.19 ** (t * 1.35), 0, math.sin(t) * .012 * 1.19 ** (t * 1.35)) for t in [k * .42 for k in range(36)]]; M = at((-.45, y0, rowz[0] + .085), rx(-10))      # Ammonit auf Holzstaender
    tube(mb, [M @ V(p) for p in ap], [.004 + .0155 * (k / 35) ** 1.6 for k in range(36)], "PAL_Ash", 8); mb.box((.10, .05, .018), loc=(-.45, y0, rowz[0] + .009), mat=DARK, bevel=.004)
    for a, L, t, r in ((0, .105, 4, .017), (1.2, .075, 24, .013), (2.6, .062, 30, .012), (4.2, .082, 20, .014), (5.3, .050, 36, .010)):                                   # Kristallstufe
        M = at((-.30, y0, rowz[0] + .010), rz(math.degrees(a)) @ ry(t)); turn(mb, [(r * .9, 0), (r, L * .72), (0, L)], "PAL_EnamelBlue" if L > .08 else "PAL_FlowerViolet", M, 6, sharp=1)
    mb.lump(.055, (1.1, .85, .45), (-.30, y0, rowz[0] + .012), "PAL_RockDark", 1, .2, rng)
    _tower(mb, (.01, y0 - .005, rowz[0]), .205); _nest(mb, rng, (.40, y0, rowz[0]), .075)
    turn(mb, [(0, 0), (.028, 0), (.031, .003), (.031, .012), (.027, .013), (.026, .010, "PAL_Enamel"), (0, .010)], BRASS, at((-.11, y0 - .03, rowz[0])), 16); slab(mb, [(0, -.004), (.021, 0), (0, .004), (-.021, 0)], .0015, "PAL_SignalRed", at((-.11, y0 - .03, rowz[0] + .0105), rz(40)))
    for k in range(3): turn(mb, [(0, 0), (.013, 0), (.014, .001), (.014, .0025), (.013, .0035), (0, .0035)], (BRASS, "PAL_Copper", GREY)[k], at((.13 + k * .022, y0 - .05 + .02 * (k % 2), rowz[0] + .0035 * (k == 2)), rx(3 * k)), 12)
    M = at((.155, yb - .080, rowz[0] + .055), rx(-10)); frame(mb, M, .085, .11, .012, .010, DARK)
    _bear(mb, (-.18, y0, rowz[1]), .95); pine_cone(mb, (-.03, y0 - .02, rowz[1]), 1.15); pine_cone(mb, None, .9, at((.005, y0 + .02, rowz[1] + .022), rx(84)), "PAL_WoodRed")
    K.jar(mb, (.20, y0, rowz[1]), .033, .085, "PAL_Paper", level=.1, label=False)                                         # Federn im Glas
    for k, (a, m) in enumerate(((-.30, "PAL_WoolBlue"), (.02, "PAL_Paper"), (.32, "PAL_WoodDark"))): _feather(mb, (.20, y0 - .004 + .004 * k, rowz[1] + .02), a, .185, m)
    K.jar(mb, (.285, y0 + .01, rowz[1]), .027, .07, "PAL_FlowerYellow", label=True); K.books(mb, -.575, -.43, yb - .225, rowz[1], rng, (.14, .19), (.11, .14)); K.candle(mb, (-.385, y0 - .02, rowz[1]), .013, .05, None)
    M = at((.47, y0 - .01, rowz[1])); turn(mb, [(.030, 0), (.034, .004), (.034, .012), (.012, .020), (.010, .040)], RED, M, 14); K.ball(mb, (.47, y0 - .01, rowz[1] + .098), .052, "PAL_EnamelBlue", 16, 9); K.ring(mb, [(.0545, -.003), (.0585, 0), (.0545, .003)], BRASS, at((.47, y0 - .01, rowz[1] + .098), rx(68)), 20)   # Globus
    for a, b, r in ((.3, .4, .030), (1.9, -.2, .026), (-1.4, .1, .034), (-2.4, .6, .022)): p = V((.47, y0 - .01, rowz[1] + .098)); q = polar(a, math.cos(b), math.sin(b)); turn(mb, [(0, 0), (r * .6, -.0008), (r, -.008)], "PAL_Leaf", at(p + q * .0530, q.to_track_quat("Z", "Y").to_matrix()), 7, sharp=None)
    for s in (-1, 1): _antler(mb, (s * .025, yb - .055, .60), s)                                                   # Geweih am Giebel
    slab(mb, [(-.05, -.055), (0, -.085), (.05, -.055), (.055, .03), (0, .055), (-.055, .03)], .018, DARK, at((0, yb - .014, .60), rx(90)), .004)
    return _fit(mb.build_object(name), "trophy_shelf")


def _tower(mb, c, H):
    """Modell des Feuerwachturms."""
    c = V(c); k = H / .205; bit(mb, (.10 * k, .10 * k, .008), c + V((0, 0, .004)), DARK); zc = .125 * k; f = lambda sx, sy, z: c + V((sx * (.040 - .018 * z / zc) * k, sy * (.040 - .018 * z / zc) * k, .008 + z))
    for sx in (-1, 1):
        for sy in (-1, 1): mb.beam(f(sx, sy, 0), f(sx, sy, zc), .006 * k, .006 * k, mat=FRESH, bevel=0)
    for (ax, ay), (bx, by) in (((-1, -1), (1, -1)), ((1, -1), (1, 1)), ((1, 1), (-1, 1)), ((-1, 1), (-1, -1))):
        for i in range(2): z0, z1 = zc * i / 2 + .004, zc * (i + 1) / 2; mb.beam(f(ax, ay, z0), f(bx, by, z1), .003, .003, mat=OLD, bevel=0); mb.beam(f(bx, by, z0), f(ax, ay, z1), .003, .003, mat=OLD, bevel=0)
    t = c + V((0, 0, .008 + zc)); bit(mb, (.082 * k, .082 * k, .005), t + V((0, 0, .0025)), FRESH); bit(mb, (.050 * k, .050 * k, .034 * k), t + V((0, 0, .005 + .017 * k)), "PAL_WoolRed")
    for a in range(4): bit(mb, (.034 * k, .002, .014 * k), t + rz(90 * a) @ V((0, -.0255 * k, .026 * k)), "PAL_LampWarm")
    turn(mb, [(.047 * k, 0), (.045 * k, .003), (0, .030 * k)], DARK, at(t + V((0, 0, .005 + .034 * k)), rz(45)), 4, sharp=1); cyl(mb, t + V((0, 0, .05 * k)), t + V((0, 0, .077 * k)), .0012, None, GREY, 4)


def _nest(mb, rng, c, r):
    c = V(c)
    for k in range(13):
        a0 = rng.uniform(0, TAU); q = r * rng.uniform(.62, .95); z = .010 + .030 * rng.random() + .018 * (q / r - .6); tube(mb, [c + polar(a0 + t * .55, q * (1 + .08 * math.sin(t * 2 + k)), z + .010 * math.sin(t * 1.7 + k)) for t in range(7)], .0042, (OLD, DARK, "PAL_GrassDry")[k % 3], 4)
    turn(mb, [(0, .004), (r * .72, .006), (r * .80, .022), (r * .6, .020), (0, .012)], "PAL_GrassDry", at(c), 12, wob=.1, rng=rng)
    for a in (.3, 2.4, 4.5): M = at(c + polar(a, .020, .030), rx(70) @ ry(math.degrees(a))); turn(mb, [(0, -.017), (.009, -.012), (.0125, -.002), (.010, .009), (.005, .015), (0, .017)], "PAL_EnamelBlue" if a < 4 else "PAL_Enamel", M, 9, sharp=None)


def _bear(mb, c, s):
    """Geschnitzter Holzbaer, kantig facettiert."""
    M = at(c) @ Matrix.Scale(s, 4); e = lambda p, r, sq, m=RED, sg=8: turn(mb, [(r[0] * math.sin(math.pi * i / 5), -r[1] * math.cos(math.pi * i / 5)) for i in range(6)], m, M @ at(p) @ sq.to_4x4(), sg, sharp=20)
    e((0, 0, .065), (.040, .066), ry(82)); e((.020, 0, .082), (.030, .036), ry(60)); e((-.073, 0, .080), (.027, .031), ry(75)); e((-.103, 0, .070), (.013, .017), ry(85), DARK)
    for x, y in ((-.045, -.024), (-.040, .024), (.046, -.026), (.050, .024)): mb.cone(.015 * s, .017 * s, .055 * s, V(c) + V((x, y, 0)) * s, RED, 7, True)
    for y in (-.018, .018): e((-.066, y, .105), (.008, .008), rx(0)); K.ball(mb, M @ V((-.094, y * .6, .087)), .003, "PAL_Coffee", 6, 4)


def _feather(mb, p, a, L, mat):
    p = V(p); d = V((math.sin(a), 0, math.cos(a))); s = V((d.z, 0, -d.x)); q = lambda t, w: p + d * (L * t) + s * (w + .012 * t * t)
    tube(mb, [q(t, 0) for t in (0, .3, .65, 1)], [.0016, .0016, .0012, .0004], "PAL_Paper", 4); sheet(mb, lambda u, v: q(.30 + .70 * u, (v - .5) * .034 * math.sin(math.pi * min(1, .12 + .88 * u)) ** .6 * (1 - .15 * (v < .5))) + V((0, .002 * math.sin(v * 3.1), 0)), 7, 2, .0014, mat, lambda i, j: "PAL_Paper" if i == 5 else None)


def _antler(mb, p, s):
    p = V(p); P = [(0, -.02, 0), (.05, -.05, .03), (.13, -.07, .06), (.20, -.06, .12), (.225, -.04, .19)]; tube(mb, spline([p + V((s * x, y, z)) for x, y, z in P], 3), [.012, .012, .0115, .011, .0105, .010, .0095, .009, .008, .007, .005, .003, .001], "PAL_Ash", 7)
    for a, b in (((.045, -.05, .028), (.050, -.105, .075)), ((.125, -.07, .058), (.105, -.095, .135)), ((.19, -.06, .105), (.255, -.09, .135))): a, b = V(a), V(b); tube(mb, [p + V((s * q.x, q.y, q.z)) for q in (a, a.lerp(b, .5) + V((0, -.012, 0)), b)], [.008, .006, .001], "PAL_Ash", 6)


FURNITURE = {"chair_wood": chair_wood, "armchair": armchair, "lightning_stool": lightning_stool, "table_small": table_small, "map_table": map_table,
             "firefinder_stand": firefinder_stand, "stove_wood": stove_wood, "bed_wood": bed_wood, "hammock": hammock, "shelf_wall": shelf_wall, "trophy_shelf": trophy_shelf}
