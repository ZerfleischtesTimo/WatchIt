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
    for i, m in enumerate(("PAL_WoolBlue", "PAL_WoolBlue", "PAL_WoolOchre", "PAL_WoolBlue", "PAL_WoolBlue", "PAL_WoolBlue", "PAL_WoolOchre")):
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
    def knit(u, v): y, z = K.path_at(prof, v); f = math.sin(u * TAU * 2.4) * (1 if v < .3 else .3); x = -.33 + .56 * u + .02 * (v - .5); return x, max(-d / 2 + .004, y - (.004 + .006 * f if v < .35 else 0)), (max(z, zt + ztop(x, y) + .034) if y > yf + .03 else z) + .003 * math.sin(v * 40)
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
        K.ball(mb, (x, yb - .135 + y, z1 + z), r, m, 10, 6); [tube(mb, [V((x, yb - .135 + y, z1 + z)) + (rz(35 * q) @ rx(60 + 20 * q)) @ polar(TAU * k / 12, r * 1.02) for k in range(10)], .0030, m, 3, closed=True) for q in range(2)]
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
    for k, (m, r2) in enumerate((("PAL_Enamel", "PAL_EnamelBlue"), ("PAL_EnamelBlue", "PAL_Enamel"), ("PAL_EnamelRed", "PAL_Enamel"))): hang_mug(mb, (-.50 + k * .20, yb - .050, .086), m, r2)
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
    """Fundstueck-Regal: Setzkasten mit Giebeldach, Geweih und acht freien Faechern mit Zettelchen; die Stuecke dazu findet man im Wald
    (assets_curio.py). Von Anfang an da: Buecher, Kerze, Zapfen und Margits Zettel mit dem naechsten Hinweis."""
    w, d, h = _dims("trophy_shelf"); mb = MeshBuilder(); rng = random.Random(43); K.paint("#A0553F", "#EFE6CF"); yb = d / 2; dep = .27; H = .50
    n = 8
    for i in range(n): plank(mb, ((w - .06) / n - .003, .012, H - .02), (-w / 2 + .03 + (w - .06) / n * (i + .5), yb - .006, H / 2 + .005), OLD if i % 3 == 1 else FRESH, rng, wild=.3)
    for z in (.012, .255, H): plank(mb, (w - (.0 if z != .255 else .05), dep, .022), (0, yb - dep / 2, z), "PAINT_A" if z != .255 else FRESH, rng, wild=0)
    for x in (-w / 2 + .012, w / 2 - .012): plank(mb, (.022, dep - .004, H - .02), (x, yb - dep / 2, H / 2), "PAINT_A", None)
    for x, z0, z1 in ((-.20, .023, .244), (.22, .023, .244), (-.34, .266, .489), (.05, .266, .489), (.36, .266, .489)): plank(mb, (.016, dep - .012, z1 - z0), (x, yb - dep / 2 + .002, (z0 + z1) / 2), FRESH, None, bevel=.003)
    A = V((0, 0, .735))                                                                                         # Giebel
    slab(mb, [(-w / 2 + .05, .511), (w / 2 - .05, .511), (0, .765)], .014, "PAINT_B", at((0, yb, 0), rx(90)), .003)
    for s in (-1, 1): e = V((s * w / 2, 0, .515)); u = (e - V((0, 0, .782))).normalized(); mb.box((( e - V((0, 0, .782))).length, dep + .02, .020), loc=(e + V((0, 0, .782))) / 2 + V((0, yb - dep / 2 - .01, .004)), mat="PAINT_A", bevel=.005, rot=ry(-math.degrees(math.atan2(u.z, u.x))))
    rowz = (.023, .266); lab = lambda x, z: (bit(mb, (.075, .002, .015), (x, yb - dep - .001, z), "PAL_Paper"), bit(mb, (.05, .001, .002), (x, yb - dep - .0025, z), DARK))
    for x, z in ((-.40, .012), (0, .012), (.40, .012), (-.46, .255), (-.14, .255), (.20, .255), (.47, .255)): lab(x, z)
    y0 = yb - .145                                                                                              # Faecher bleiben frei: die Fundstuecke setzt das Spiel (tuning.curios.shelf_m)
    K.books(mb, -.575, -.43, yb - .225, rowz[1], rng, (.14, .19), (.11, .14)); K.candle(mb, (-.385, y0 - .02, rowz[1]), .013, .05, None); pine_cone(mb, (.565, y0 - .03, rowz[0]), .80); pine_cone(mb, (-.555, y0 - .02, rowz[0]), .90)
    slab(mb, [(-.050, -.036), (.050, -.036), (.050, .036), (-.050, .036)], .0012, "PAL_Paper", at((.295, yb - .013, rowz[1] + .125), rx(90) @ rz(-4))); stud(mb, (.295, yb - .015, rowz[1] + .152), (0, -1, 0), .004, .003, "PAL_SignalRed")   # Margits Zettel
    for k in range(4): bit(mb, (.070 - .012 * (k == 3), .001, .0025), (.293 - .006 * (k == 3), yb - .0146, rowz[1] + .137 - .013 * k), DARK)
    for s in (-1, 1): _antler(mb, (s * .016, yb - .036, .585), s, .60)                                                   # Geweih am Giebel
    slab(mb, [(-.036, -.035), (0, -.054), (.036, -.035), (.038, .02), (0, .036), (-.038, .02)], .014, DARK, at((0, yb - .014, .585), rx(90)), .004)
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


def _antler(mb, p, s, k=1.0):
    p = V(p); P = [(0, -.02, 0), (.05, -.05, .03), (.13, -.07, .06), (.20, -.06, .12), (.225, -.04, .19)]; tube(mb, spline([p + V((s * x, y, z)) * k for x, y, z in P], 3), [r * k ** .5 for r in (.012, .012, .0115, .011, .0105, .010, .0095, .009, .008, .007, .005, .003, .001)], "PAL_Ash", 7)
    for a, b in (((.045, -.05, .028), (.050, -.105, .075)), ((.125, -.07, .058), (.105, -.095, .135)), ((.19, -.06, .105), (.255, -.09, .135))): a, b = V(a), V(b); tube(mb, [p + V((s * q.x, q.y, q.z)) * k for q in (a, a.lerp(b, .5) + V((0, -.012, 0)), b)], [.008 * k ** .5, .006 * k ** .5, .001], "PAL_Ash", 6)


# ---------------------------------------------------------------------------------------------------------------- Lager
def fireproof_chest(name="SM_Furn_fireproof_chest"):
    """Feuerfeste Truhe: Blechkorpus mit gewoelbtem Deckel, vernieteten Baendern, Eckbeschlaegen, Ueberfallen und Vorhaengeschloss, Klappgriffen,
    Holzkufen, rotem Warnfeld mit Flamme; auf dem Deckel eine zusammengelegte Loeschdecke mit Riemen."""
    w, d, h = _dims("fireproof_chest"); mb = MeshBuilder(); K.paint("#7A3B2E", "#EFE6CF"); D = .53; W = .80; yb = d / 2; y0 = yb - D; cy = (y0 + yb) / 2 - .004; D -= .012; zb, zl = .055, .375; R = .30
    for s in (-1, 1): mb.box((.075, D - .03, zb), loc=(s * .30, cy, zb / 2), mat=DARK, bevel=.006)
    mb.box((W, D, zl - zb), loc=(0, cy, (zb + zl) / 2), mat="PAINT_A", bevel=.006); n = 8; H = .125
    arc = lambda o, k0=0, k1=n: [(-(D / 2 + o) * math.cos(math.pi * k / n), zl + .008 + (H + o) * math.sin(math.pi * k / n) ** .8) for k in range(k0, k1 + 1)]
    side = lambda pts, x, L, mat, b=0.0: slab(mb, pts, L, mat, Matrix(((0, 0, 1, x), (1, 0, 0, cy), (0, 1, 0, 0), (0, 0, 0, 1))), b)
    side(arc(0), -W / 2, W, "PAINT_A"); bit(mb, (W - .02, D - .02, .010), (0, cy, zl + .003), IRON)
    for x in (-.392, -.20, .152, .344):                                                                        # Baender um Deckel und Korpus, Nieten
        P = arc(.005); Q = arc(-.003); side(P + Q[::-1], x, .048, IRON)
        for y, q in ((cy - D / 2 - .0025, -1), (cy + D / 2 + .0025, 1)): bit(mb, (.048, .005, zl - zb - .01), (x + .024, y, (zb + zl) / 2), IRON); [stud(mb, (x + .024, y + q * .002, z), (0, q, 0), .009, .005, GREY) for z in (zb + .04, (zb + zl) / 2, zl - .05)]
        for k in (1, 3, 5, 7): a, b = P[k]; nn = V((0, a / (D / 2) ** 2, (b - zl) / H ** 2)); stud(mb, (x + .024, cy + a, b), nn, .009, .005, GREY)
    for z in (zl - .014, zl + .020, zb + .014): [bit(mb, (W + .008, .004, .022), (0, cy + q * (D / 2 + .004), z), GREY) for q in (-1, 1)]; [bit(mb, (.004, D + .004, .022), (q * (W / 2 + .002), cy, z), GREY) for q in (-1, 1)]
    for sx in (-1, 1):
        for sy in (-1, 1): bit(mb, (.055, .055, .055), (sx * (W / 2 - .021), cy + sy * (D / 2 - .021), zb + .028), BRASS)
        x = sx * W / 2; bit(mb, (.006, .15, .055), (x + sx * .003, cy, .27), IRON); tube(mb, spline([(x + sx * .008, cy - .055, .272), (x + sx * .030, cy - .055, .262), (x + sx * .036, cy - .045, .225), (x + sx * .036, cy + .045, .225), (x + sx * .030, cy + .055, .262), (x + sx * .008, cy + .055, .272)], 2), .0065, GREY, 8)
        cyl(mb, (x + sx * .036, cy - .038, .2245), (x + sx * .036, cy + .038, .2245), .013, None, RED, 10); [stud(mb, (x + sx * .006, cy + q * .062, .27), (sx, 0, 0), .008, .005, GREY) for q in (-1, 1)]
    yf = cy - D / 2 - .006
    for x in (-.30, .30): bit(mb, (.044, .008, .115), (x, yf - .003, zl + .002), BRASS); bit(mb, (.056, .012, .032), (x, yf - .004, zl - .045), IRON); tube(mb, [(x - .016, yf - .010, zl - .03), (x - .016, yf - .022, zl - .035), (x + .016, yf - .022, zl - .035), (x + .016, yf - .010, zl - .03)], .004, GREY, 6)
    bit(mb, (.058, .008, .10), (0, yf - .003, zl + .004), IRON); tube(mb, spline([(-.017, yf - .017, zl - .062), (-.017, yf - .017, zl - .034), (0, yf - .017, zl - .016), (.017, yf - .017, zl - .034), (.017, yf - .017, zl - .062)], 3), .0048, GREY, 8); mb.box((.060, .024, .050), loc=(0, yf - .018, zl - .084), mat=BRASS, bevel=.006); cyl(mb, (0, yf - .029, zl - .078), (0, yf - .0315, zl - .078), .006, None, IRON, 8); bit(mb, (.004, .002, .014), (0, yf - .0305, zl - .088), IRON)
    M = at((0, yf + .003, .19), rx(90)); slab(mb, [(-.075, -.06), (.075, -.06), (.075, .06), (-.075, .06)], .004, "PAINT_B", M, .002)
    fl = [(0, -.045), (.026, -.036), (.034, -.010), (.022, .012), (.018, -.004), (.008, .030), (-.004, .046), (-.006, .020), (-.022, .006), (-.034, -.014), (-.026, -.036)]; slab(mb, fl, .0055, "PAL_SignalRed", M); slab(mb, [(0, -.038), (.012, -.030), (.012, -.014), (0, .006), (-.012, -.014), (-.012, -.030)], .007, "PAL_FlowerYellow", M)
    zt = zl + .008 + H                                                                                           # Loeschdecke
    for k in range(3): K.softbox(mb, (.29 - .008 * k, .21, .026), "PAL_WoolCream" if k != 1 else "PAL_WoolRed", at((-.05, cy, zt + .010 + k * .024), rz(-7 + 2 * k)), .011, 2, .003)
    for x in (-.135, .035): K.strap(mb, [V((x, cy + y - .012 * (x > 0), zt + z)) for y, z in ((-.112, -.005), (-.114, .03), (-.108, .066), (-.09, .0745), (0, .077), (.09, .0745), (.108, .066), (.112, .03), (.112, -.005))], .022, "PAL_Leather", .003, buckle=3)
    q = V((.255, cy - .02, zt - .018)); K.coil(mb, q, .062, .008, 3, rng=random.Random(2))
    tube(mb, [V((0, yf - .02, .30)), V((0, yf - .03, .29)), V((.0, -d / 2 + .004, .20)), V((.0, -d / 2 + .004, .125))], .003, "PAL_Rope", 4); slab(mb, [(-.018, -.05), (.018, -.05), (.018, 0), (0, .012), (-.018, 0)], .003, "PAL_Paper", at((0, -d / 2 + .0055, .125), rx(90)))   # Anhaenger
    return _fit(mb.build_object(name), "fireproof_chest", .08)


# ---------------------------------------------------------------------------------------------------------------- Deko
def rug_round(name="SM_Furn_rug_round"):
    """Runder Flechtteppich: Zoepfe in Ringen, Farben von innen nach aussen wechselnd, Rand leicht uneben."""
    w, d, h = _dims("rug_round"); mb = MeshBuilder(); rng = random.Random(6); K.paint("#A8432F", "#EFE6CF"); R = w / 2; n = 13; dr = R / n
    cols = ("PAL_WoolRed", "PAL_WoolCream", "PAL_WoolBlue", "PAL_WoolBlue", "PAL_WoolCream", "PAL_WoolOchre", "PAL_WoolCream", "PAL_WoolGreen", "PAL_WoolGreen", "PAL_WoolCream", "PAL_WoolRed", "PAL_WoolOchre", "PAL_WoolCream")
    prof = [(R - .004, 0)]
    for i in range(n): r1 = R - i * dr; t = .021 + .009 * ((i % 3) == 1); prof += [(r1, .010 if not i else .012, cols[i]), (r1 - dr * .30, t), (r1 - dr * .72, t)]
    prof = prof[:-2] + [(dr * .5, .029), (0, .030)]; turn(mb, prof, "PAL_WoolRed", None, 44, sharp=None)
    for r, mat, z in ((R - dr * 2.5, "PAL_WoolCream", .0215), (R - dr * 7.5, "PAL_WoolOchre", .0215)):
        for k in range(24): a = TAU * k / 24; bit(mb, (dr * 1.5, .016, .005), polar(a, r, z), mat, rz(math.degrees(a) + 38))
    return _fit(mb.build_object(name), "rug_round")


def plant_pot(name="SM_Furn_plant_pot"):
    """Topfpflanze: Tontopf mit Wulstrand und gemaltem Band auf Untersetzer und Holzrost, Erde mit Kieseln, buschiger Farn mit jungen Trieben,
    handbeschriftetes Holzschild und kleine Giesskelle."""
    mb = MeshBuilder(); rng = random.Random(12); K.paint("#EFE6CF", "#EFE6CF")
    for k in range(4): plank(mb, (.27, .050, .012), (0, -.096 + k * .064, .024), FRESH, rng)
    for s in (-1, 1): bit(mb, (.03, .24, .018), (s * .09, 0, .009), DARK)
    turn(mb, [(0, .030), (.112, .030), (.126, .046), (.121, .048), (.106, .036), (0, .036)], "PAL_Terracotta", None, 22)
    turn(mb, [(0, .036), (.082, .036), (.090, .044), (.106, .115), (.108, .122, "PAINT_A"), (.1125, .140), (.115, .150, "PAL_Terracotta"), (.121, .178), (.134, .180), (.137, .186), (.137, .208), (.133, .213), (.120, .213), (.115, .196), (.115, .194, "PAL_Dirt"), (.05, .202), (0, .204)], "PAL_Terracotta", None, 24)
    for k in range(12): a = TAU * k / 12; M = at(polar(a, .1122, .131), rz(math.degrees(a) + 90) @ rx(12)); K.bit_m(mb, (.016, .004, .008), M, "PAL_WoolBlue")
    for k in range(6): a = 1.1 * k; mb.lump(.012, (1.2, 1, .7), polar(a, .088 + .01 * (k % 2), .202), "PAL_Rock", 1, .2, rng)
    c = V((0, 0, .195)); K.frond_plant(mb, rng, c, 9, .185, .105, "PAL_FernFrond", (.25, .55), .55); K.frond_plant(mb, rng, c, 8, .24, .10, "PAL_FernFrond", (.80, 1.05), .55, tone=1.08)
    for a in (0, math.pi / 2, math.pi, -math.pi / 2): d = polar(a); mb.strip([c, c + d * .08 + UP * .055, c + d * .15 + UP * .06, c + d * .203 + UP * .012], V((-d.y, d.x, 0)), .10, 1, "PAL_FernFrond", (.5, 1.2), (d * .6 + UP).normalized(), fold=.12)
    for a, L in ((.4, .305), (2.5, .27), (4.4, .25)): d = polar(a, .25); mb.strip([c, c + d * .05 + UP * L * .45, c + d * .14 + UP * L * .85, c + d * .30 + UP * L], V((-d.y, d.x, 0)), .085, 2, "PAL_FernFrond", (.6, 1.28), (d + UP).normalized(), fold=.12)
    M = at((.055, -.100, .19), rz(-12) @ rx(8)); K.bit_m(mb, (.014, .005, .11), M @ at((0, 0, .03)), FRESH); slab(mb, [(-.032, 0), (.032, 0), (.036, .014), (.032, .028), (-.032, .028)], .006, FRESH, M @ at((0, .003, .078), rx(90))); [K.bit_m(mb, (L, .001, .003), M @ at((-.004, -.0036, z)), DARK) for L, z in ((.044, .096), (.034, .087))]
    return _fit(mb.build_object(name), "plant_pot", .16)


def hat_rack(name="SM_Furn_hat_rack"):
    """Hutstaender aus einem jungen Birkenstamm mit natuerlichen Astgabeln: Rangerhut obenauf, Regenmantel, Wollschal und Umhaengetasche an den Aesten,
    Kreuzfuss mit Streben, daran ein Schirm."""
    w, d, h = _dims("hat_rack"); mb = MeshBuilder(); rng = random.Random(19); K.paint("#6B7F5A", "#EFE6CF"); zt = 1.565
    mb.box((w, .062, .045), loc=(0, 0, .0425), mat="PAINT_A", bevel=.007)
    for s in (-1, 1):
        mb.box((.062, d / 2 - .031, .045), loc=(0, s * (d / 4 + .0155), .0425), mat="PAINT_A", bevel=.007)
        for M in (at((s * .175, 0, 0)), at((0, s * .175, 0))): turn(mb, [(0, 0), (.022, 0), (.024, .006), (.020, .021)], DARK, M, 10)
        mb.beam((s * .135, 0, .064), (s * .022, 0, .20), .026, .030, mat="PAINT_A", bevel=.004); mb.beam((0, s * .135, .064), (0, s * .022, .20), .026, .030, mat="PAINT_A", bevel=.004)
    P = [(0, 0, .05), (.004, .002, .35), (-.008, .004, .75), (.006, -.004, 1.15), (0, 0, zt)]; tube(mb, spline(P, 3), [.030 - .0012 * k + .0015 * (k % 2) for k in range(13)], "PAL_BirchBark", 11, cap="PAL_WoodEnd")
    br = []
    for a, z, L, up in ((35, 1.33, .165, .10), (150, 1.38, .16, .09), (-70, 1.42, .165, .075), (-140, 1.27, .15, .09), (95, 1.21, .15, .085)):
        u = polar(math.radians(a)); p = [u * .012 + UP * z, u * L * .55 + UP * (z + up * .30), u * L + UP * (z + up)]; tube(mb, spline(p, 2), [.014, .0125, .011, .010, .009], "PAL_BirchBark", 7, cap="PAL_WoodEnd"); br.append((u, V(p[1]), V(p[2])))
    # Rangerhut
    M = at((0, 0, zt - .024), rx(4) @ ry(-5)); n, m = 26, 3
    def brim(a, r): return V((math.cos(a) * r, math.sin(a) * r * .94, .010 * math.cos(2 * a) * ((r - .08) / .1) ** 2 * 1.6 + .006 * ((r - .08) / .1)))
    import bmesh; tb = bmesh.new(); mi = mb._mat_index("PAL_Canvas"); rows = [[tb.verts.new(brim(TAU * k / n, r) + V((0, 0, z))) for k in range(n)] for r, z in ((.070, .006), (.13, .007), (.182, .007), (.185, .0035), (.182, 0), (.13, 0), (.070, 0))]
    for i in range(7):
        for k in range(n): f = tb.faces.new((rows[i][k], rows[(i + 1) % 7][k], rows[(i + 1) % 7][(k + 1) % n], rows[i][(k + 1) % n])); f.smooth = True; f.material_index = mi
    K.emit(mb, tb, M)
    turn(mb, [(.084, .002), (.0865, .010, "PAL_Leather"), (.0855, .032), (.0830, .033, "PAL_Canvas"), (.079, .080), (.070, .118), (.046, .132), (.022, .118), (0, .112)], "PAL_Canvas", M, 22, sharp=None, squash=(1, .88))
    for s in (-1, 1): K.ball(mb, M @ V((s * .050, -.036, .110)), .020, "PAL_Canvas", 8, 5, .6)
    turn(mb, [(0, 0), (.014, 0), (.015, .003), (0, .005)], BRASS, M @ at((0, -.0755, .021), rx(86)), 10)
    # Regenmantel an Ast 3 (vorn), Schal, Tasche
    u, a, b = br[2]; c = b + UP * -.012
    def coat(q, v):                                                                                             # geschlossene Glocke mit Falten
        t = q * TAU; W = .045 + .088 * min(1, v * 2.6) ** .7 + .012 * v; D = .024 + .030 * min(1, v * 2) + .012 * v; f = 1 + (.10 + .10 * v) * math.sin(t * 5 + 1) * min(1, v * 3); return V((math.sin(t) * W * f, -math.cos(t) * D * f, -.72 * v - .02 * math.sin(math.pi * min(1, v * 3)) * abs(math.sin(t))))
    n, m = 20, 9; tb = bmesh.new(); C = at(c, rz(20)); mi = mb._mat_index("PAL_WoolOchre"); mc = mb._mat_index("PAL_Leather"); rows = [[tb.verts.new(coat(k / n, j / m)) for k in range(n)] for j in range(m + 1)]
    for x, y in zip(rows, rows[1:]):
        for k in range(n): f = tb.faces.new((x[k], y[k], y[(k + 1) % n], x[(k + 1) % n])); f.smooth = True; f.material_index = mi
    tb.faces.new(rows[0][::-1]).material_index = mc; tb.faces.new(rows[-1]).material_index = mc; K.emit(mb, tb, C)
    K.ring(mb, [(.034, -.012), (.050, -.020), (.046, .022), (.036, .020)], "PAL_WoolBlue", C @ Matrix.Diagonal((1.1, .70, 1, 1)), 12)
    for s in (-1, 1): tube(mb, [C @ V(p) for p in spline([(s * .085, 0, -.060), (s * .128, -.012, -.16), (s * .140, -.022, -.30), (s * .128, -.036, -.42)], 2)], [.026, .030, .031, .030, .029, .028, .027], "PAL_WoolOchre", 9, cap="PAL_WoolBlue")
    for k in range(4): p = C @ V((.012, -.052 - .012 * k * .5, -.12 - .13 * k)); turn(mb, [(0, 0), (.008, 0), (.008, .003), (0, .005)], DARK, at(p, rz(20) @ rx(86)), 8)
    for s in (-1, 1): bit_p = C @ V((s * .066, -.056, -.44)); mb.box((.062, .008, .070), loc=bit_p, mat="PAL_WoolOchre", bevel=.003, rot=rz(20 + s * 24)); mb.box((.066, .011, .020), loc=bit_p + UP * .034, mat="PAL_WoolOchre", bevel=.003, rot=rz(20 + s * 24))
    u, a, b = br[0]; s = V((-u.y, u.x, 0)); P = [(-.030, -.42), (-.032, -.15), (-.024, .012), (0, .030), (.022, .010), (.030, -.18), (.032, -.62)]; q0 = a.lerp(b, .55)       # Schal
    def scarf(x, v): o, z = K.path_at(P, v); return q0 + u * o + s * ((x - .5) * (.085 + .02 * abs(v - .45)) + .008 * math.sin(v * 11)) + UP * (z - .010 * math.cos((x - .5) * 5) * (abs(v - .45) < .2)) + u * (.005 * math.sin(x * 9 + v * 5))
    sheet(mb, scarf, 5, 18, .010, "PAL_WoolRed", lambda i, j: "PAL_WoolCream" if j in (1, 2, 4, 14, 16) else None)
    for v, e in ((0, -1), (1, 1)): [tube(mb, [V(scarf((k + .5) / 6, v)), V(scarf((k + .5) / 6, v)) + V((0, 0, -.045))], [.004, .005], "PAL_WoolCream", 4) for k in range(6)]
    u, a, b = br[1]; s = V((-u.y, u.x, 0)); q0 = a.lerp(b, .7); R = Matrix((s, -u, UP)).transposed()                                                                     # Tasche
    tube(mb, spline([q0 + UP * .010, q0 + s * .045 - UP * .10, q0 + s * .085 - UP * .40], 4), .007, "PAL_Leather", 6, flat=.35, side=u); tube(mb, spline([q0 + UP * .010, q0 - s * .045 - UP * .10, q0 - s * .085 - UP * .40], 4), .007, "PAL_Leather", 6, flat=.35, side=u)
    T = at(q0 - UP * .485 + u * .012, R); K.softbox(mb, (.205, .062, .175), "PAL_CanvasGreen", T, .018, 2, .010, 1); sheet(mb, lambda x, v: T @ V(((x - .5) * .212, -.036 - .004 * math.sin(math.pi * v) if v > .22 else .02 - .056 * v / .22, .092 + .006 * math.sin(math.pi * min(1, v / .3)) - max(0, v - .2) * .135)), 3, 6, .005, "PAL_CanvasGreen")
    for x in (-.055, .055): K.bit_m(mb, (.018, .004, .085), T @ at((x, -.0425, -.022)), "PAL_Leather"); K.ring(mb, [(.007, -.0015), (.011, -.0015), (.011, .0015), (.007, .0015)], BRASS, T @ at((x, -.046, -.045), rx(90)), 8)
    return _fit(mb.build_object(name), "hat_rack", .13)


def curtains(name="SM_Furn_curtains"):
    """Vorhang: Holzstange auf Schmiedehaken mit Kugelenden und Ringen, zwei geraffte Bahnen mit Baendern, Borte und Kraeuselkante, Schabracke mit Zacken."""
    w, d, h = _dims("curtains"); mb = MeshBuilder(); K.paint("#B08A5A", "#EFE6CF"); yr = 0.0; zr = h - .030
    cyl(mb, (-w / 2 + .03, yr, zr), (w / 2 - .03, yr, zr), .011, None, "PAINT_A", 12)
    for s in (-1, 1):
        turn(mb, [(.008, 0), (.015, .003), (.015, .007), (.009, .010), (.018, .018), (.021, .027), (.016, .037), (.006, .042), (0, .043)], "PAINT_A", at((s * (w / 2 - .043), yr, zr), ry(90 * s)), 14)
        x = s * (w / 2 - .075); bit(mb, (.024, .006, .09), (x, d / 2 - .003, zr - .025), IRON); tube(mb, spline([(x, d / 2 - .006, zr - .045), (x, yr + .016, zr - .034), (x, yr - .004, zr - .016), (x, yr - .017, zr - .004), (x, yr - .016, zr + .012)], 2), .005, IRON, 6)
        for q in (-.02, -.055): stud(mb, (x, d / 2 - .006, zr + q + .012), (0, -1, 0), .006, .003, GREY)
        x0, x1 = (-.46, -.015) if s < 0 else (.015, .46); zc = .335
        hem = lambda i, j: "PAL_WoolRed" if j == 12 else "PAL_WoolOchre" if j == 10 else None
        K.drape_x(mb, x0, x1, .0, zr - .030, yr, 6, .017, .005, "PAL_WoolCream", 24, 14, (zc, .30, 0 if s < 0 else 1), hem, s * 1.3)
        cx = x0 + .060 if s < 0 else x1 - .060; K.ring(mb, [(.074, -.014), (.079, -.013), (.079, .013), (.074, .014)], "PAL_WoolRed", at((cx, yr, zc), ry(s * -14)) @ Matrix.Diagonal((1, .46, 1, 1)), 20)
        for k in range(2): p = V((cx - s * .02 * k, yr - .036, zc - .012)); tube(mb, spline([p, p + V((s * -.014, -.008, -.03)), p + V((s * -.012 * (k + 1), -.003, -.085))], 2), [.005, .0055, .006, .007, .008], "PAL_WoolRed", 6)
        for k in range(6): xx = x0 + .036 + k * (x1 - x0 - .072) / 5; K.ring(mb, [(.0135, -.002), (.0175, -.002), (.0175, .002), (.0135, .002)], BRASS, at((xx, yr, zr - .004), ry(90) @ rx(8 * (k % 2))), 12); tube(mb, [(xx, yr, zr - .020), (xx, yr, zr - .036)], .003, BRASS, 5)
    return _fit(mb.build_object(name), "curtains")


def photo_frame(name="SM_Furn_photo_frame"):
    """Bilder am Seil: Aststueck an der Wand, daran zwei gerahmte Bilder untereinander (Bergsee gross, Feuerwachturm klein), ein Trockenstrauss und ein
    angestecktes Polaroid."""
    w, d, h = _dims("photo_frame"); mb = MeshBuilder(); rng = random.Random(51); K.paint("#7A5238", "#EFE6CF"); yb = d / 2
    K.log(mb, (-w / 2 + .004, yb - .020, h - .062), (w / 2 - .004, yb - .020, h - .050), .018, .014, rng, segs=10, wob=.08); tube(mb, [(.09, yb - .024, h - .05), (.115, yb - .045, h - .03), (.13, yb - .055, h - .005)], [.009, .007, .005], "PAL_Bark", 6, cap="PAL_WoodEnd")
    for s in (-1, 1): turn(mb, [(.0195, -.010), (.0225, -.006), (.0195, 0), (.0225, .006), (.0195, .010)], "PAL_Rope", at((s * .135, yb - .020, h - .056 + .004 * s), ry(90)), 10); tube(mb, [(s * .135, yb - .020, h - .076), (s * .130, yb - .008, .64), (s * .100, yb - .008, .25)], .0035, "PAL_Rope", 5)
    M = at((0, yb - .026, .500), ry(-1.2)); frame(mb, M, .345, .275, .030, .026, "PAINT_A"); M2 = at((-.030, yb - .026, .185), ry(1.6)); frame(mb, M2, .215, .265, .024, .022, "PAINT_B", art=False)
    K.bit_m(mb, (.150, .003, .200), M2 @ at((0, -.0015, 0)), "PAL_WoolBlue"); slab(mb, [(-.075, -.10), (.075, -.10), (.075, -.045), (.02, -.03), (-.03, -.05), (-.075, -.035)], .0012, "PAL_PinNeedle", M2 @ at((0, -.003, 0), rx(90)))
    F = lambda pts, m: slab(mb, pts, .0012, m, M2 @ at((0, -.0042, 0), rx(90)))                                    # Turm als Silhouette
    for s in (-1, 1): F([(s * .030 - .004, -.075), (s * .030 + .004, -.075), (s * .017 + .003, .018), (s * .017 - .003, .018)], DARK); F([(s * .028, -.066), (s * .028 + .004, -.066), (-s * .018, .014), (-s * .018 - .004, .014)], DARK)
    F([(-.034, .018), (.034, .018), (.034, .023), (-.034, .023)], DARK); F([(-.022, .023), (.022, .023), (.022, .052), (-.022, .052)], "PAL_WoolRed"); F([(-.033, .052), (.033, .052), (0, .078)], DARK); slab(mb, [(-.015, .030), (.015, .030), (.015, .045), (-.015, .045)], .002, "PAL_FlowerYellow", M2 @ at((0, -.0045, 0), rx(90)))
    M3 = at((.135, yb - .050, .285), ry(7) @ rx(-4)); K.bit_m(mb, (.082, .002, .098), M3, "PAL_Paper"); _scene(mb, M3 @ at((0, -.0012, .009)), .066, .064); K.bit_m(mb, (.012, .014, .034), M3 @ at((0, -.002, .052)), FRESH)
    tube(mb, [M3 @ V((0, .008, .060)), (.112, yb - .032, .355)], .002, "PAL_Rope", 4)
    c = V((.035, yb - .055, .055))                                                                               # Trockenstrauss, haengt kopfueber am kleinen Rahmen
    tube(mb, [(-.030, yb - .040, .052), (.0, yb - .058, .056), (.10, yb - .040, .062)], .0022, "PAL_Rope", 4)
    for k in range(9):
        a = -.75 + k * .19; e = V((.10 + math.sin(a) * .075, yb - .055 - .022 * math.cos(k * 1.7), .148 - .12 * math.cos(a) - .02)); tube(mb, [(.10 + math.sin(a) * .01, yb - .048, .148), e], .0014, "PAL_GrassDry", 4); m = ("PAL_FlowerViolet", "PAL_FlowerYellow", "PAL_WoolCream")[k % 3]; turn(mb, [(0, -.010), (.008, -.004), (.0095, .003), (.004, .009), (0, .010)], m, at(e, rx(20 * math.sin(k)) @ ry(math.degrees(-a))), 7, sharp=None)
    turn(mb, [(.008, -.008), (.0115, 0), (.008, .008)], "PAL_WoolRed", at((.10, yb - .048, .148)), 8); tube(mb, [(.10, yb - .048, .15), (.108, yb - .034, .24)], .002, "PAL_Rope", 4)
    tube(mb, [(-.03, yb - .03, .06), (-.03, yb - .05, .012)], .0018, "PAL_Rope", 4); pine_cone(mb, None, .75, at((-.03, -d / 2 + .024, .055), rx(180)), "PAL_WoodRed")
    return _fit(mb.build_object(name), "photo_frame", .08)


def photo_large(name="SM_Furn_photo_large"):
    """Grosses Bild fuer die gute Wand: breiter Rahmen aus Brettern auf Gehrung mit innerer Leiste, Passepartout, gemalte Landschaft (davor haengt das
    eigene Foto, `photo_m`), Bilderleuchte aus Messing oben, Schild unten, Aufhaengung an einem Nagel."""
    w, d, h = _dims("photo_large"); mb = MeshBuilder(); K.paint("#6B4A33", "#C9A24B"); yb = d / 2
    z = .365; M = at((0, yb - .016, z)); a, b, t = w / 2, .365, .070
    for pts in ([(-a, -b), (a, -b), (a - t, -b + t), (-a + t, -b + t)], [(a, -b), (a, b), (a - t, b - t), (a - t, -b + t)], [(a, b), (-a, b), (-a + t, b - t), (a - t, b - t)], [(-a, b), (-a, -b), (-a + t, -b + t), (-a + t, b - t)]): slab(mb, pts, .030, "PAINT_A", M @ at((0, .015, 0), rx(90)), .005)
    a2, b2, t2 = a - t + .012, b - t + .012, .016                                                               # helle Innenleiste, steht vor
    for pts in ([(-a2, -b2), (a2, -b2), (a2 - t2, -b2 + t2), (-a2 + t2, -b2 + t2)], [(a2, -b2), (a2, b2), (a2 - t2, b2 - t2), (a2 - t2, -b2 + t2)], [(a2, b2), (-a2, b2), (-a2 + t2, b2 - t2), (a2 - t2, b2 - t2)], [(-a2, b2), (-a2, -b2), (-a2 + t2, -b2 + t2), (-a2 + t2, b2 - t2)]): slab(mb, pts, .016, "PAINT_B", M @ at((0, -.012, 0), rx(90)), .003)
    K.bit_m(mb, (2 * a2 - .010, .005, 2 * b2 - .010), M @ at((0, .004, 0)), "PAL_Paper"); _scene(mb, M @ at((0, -.0002, 0)), .752, .546)
    for sx in (-1, 1):
        for sz in (-1, 1): stud(mb, (sx * (a - .034), yb - .0475, z + sz * (b - .034)), (0, -1, 0), .007, .003, BRASS)
    bit(mb, (.130, .004, .030), (0, yb - .048, z - b + .034), BRASS); [bit(mb, (q, .0012, .003), (0, yb - .0506, z - b + o), "PAL_Coffee") for q, o in ((.090, .040), (.060, .029))]
    turn(mb, [(0, -.010), (.026, -.008), (.028, 0), (.022, .006), (0, .008)], BRASS, at((0, yb - .042, z + b - .030), rx(90)), 14)                       # Bilderleuchte
    tube(mb, spline([(0, yb - .044, z + b - .030), (0, yb - .06, z + b + .010), (0, yb - .056, z + b + .040), (0, -d / 2 + .024, z + b + .046)], 4), .0055, BRASS, 7)
    turn(mb, [(0, -.165), (.017, -.163), (.021, -.155), (.021, .155), (.017, .163), (0, .165)], BRASS, at((0, -d / 2 + .022, z + b + .046), ry(90)), 14); bit(mb, (.290, .016, .004), (0, -d / 2 + .020, z + b + .0255), "PAL_LampWarm")
    return _fit(mb.build_object(name), "photo_large", .08)


def wall_clock(name="SM_Furn_wall_clock"):
    """Kuckucksuhr: Haeuschen mit Schindeldach, Birkenleisten, Zifferblatt mit Messingzeigern, Tuerchen mit Vogel, Tannen aus Holz, darunter Pendel und
    zwei Tannenzapfen an Ketten. Das Spiel zeigt die Uhrzeit als Text, die Zeiger stehen auf zehn nach zehn."""
    w, d, h = _dims("wall_clock"); mb = MeshBuilder(); rng = random.Random(61); K.paint("#8A4F38", "#EFE6CF"); yb = d / 2; yf = yb - .066; z0, z1 = .335, .605
    for k in range(5): plank(mb, (.052, .058, z1 - z0 + .01), (-.108 + k * .054, yb - .031, (z0 + z1) / 2), "PAINT_A", rng, wild=.5)
    slab(mb, [(-.135, z1), (.135, z1), (0, .735)], .058, "PAINT_A", at((0, yb - .002, 0), rx(90)))
    mb.box((.31, .078, .020), loc=(0, yb - .040, z0 - .006), mat=DARK, bevel=.005)
    apex = V((0, 0, .775)); ang = math.degrees(math.atan2(.775 - .575, .198))
    for s in (-1, 1):                                                                                           # Dach: Schindelreihen und Giebelbretter mit Zacken
        u = V((s * .198, 0, -.200)); L = u.length; R = ry(s * ang)
        for r in range(5): c = apex + u * ((r + .5) / 5); nn = V((s * .200, 0, .198)).normalized(); [mb.box((L / 5 + .016, .028, .009), loc=c + V((0, yb - .016 - .0285 * q, 0)) + nn * (.004 + .002 * (r % 2) - .0015 * (4 - r) * .3), mat=OLD if (r * 2 + q) % 5 else RED, bevel=.0, rot=R @ ry(s * -4)) for q in range(3)]
        c = apex + u * .5; mb.box((L - .004, .010, .028), loc=c + V((0, yb - .092, 0)) - nn * .016, mat="PAINT_B", bevel=.003, rot=R)
        for q in range(6): p = apex + u * ((q + .75) / 6.4) - nn * .034; cyl(mb, (p.x, yb - .096, p.z), (p.x, yb - .088, p.z), .012, None, "PAINT_B", 10, smooth=False)
        tube(mb, [(s * .138, yf - .004, z0 + .004), (s * .139, yf - .005, z1 - .01)], .010, "PAL_BirchBark", 8, cap="PAL_WoodEnd")
    cyl(mb, (0, yb - .098, .778), (0, yb, .778), .012, None, DARK, 8)
    zc = .455; turn(mb, [(.098, 0), (.104, .003), (.104, .010), (.096, .016), (.088, .012), (.087, .008, "PAL_Paper"), (0, .008)], RED, at((0, yf + .001, zc), rx(90)), 28)
    for k in range(12): a = TAU * k / 12; b = k % 3 == 0; bit(mb, (.006 if b else .0035, .0016, .017 if b else .010), (math.sin(a) * .073, yf - .0085, zc + math.cos(a) * .073), IRON, ry(math.degrees(a)))
    for a, L, wd in ((305, .042, .008), (62, .064, .0055)): r = math.radians(a); slab(mb, [(-wd / 2, -.012), (wd / 2, -.012), (wd * .8, L * .72), (0, L), (-wd * .8, L * .72)], .002, IRON, at((0, yf - .0095 - (.003 if L > .05 else 0), zc), ry(a) @ rx(90)))
    turn(mb, [(.007, 0), (.007, .006), (.004, .009), (0, .009)], BRASS, at((0, yf - .008, zc), rx(90)), 10)
    zk = .640; bit(mb, (.056, .010, .066), (0, yf - .0005, zk), "PAL_Coffee"); [bit(mb, (.007, .012, .072), (q * .031, yf - .005, zk), "PAINT_B") for q in (-1, 1)]; slab(mb, [(-.036, 0), (.036, 0), (0, .026)], .012, "PAINT_B", at((0, yf + .001, zk + .034), rx(90)))
    [bit(mb, (.027, .004, .062), (q * .0465, yf - .013, zk), "PAL_WoolGreen", rz(q * 38)) for q in (-1, 1)]
    turn(mb, [(0, 0), (.009, .003), (.013, .014), (.010, .028), (.008, .036), (.006, .044), (0, .047)], "PAL_WoolBlue", at((0, yf - .012, zk - .026)), 9, sharp=None); turn(mb, [(.003, 0), (0, .011)], "PAL_WoolOchre", at((0, yf - .018, zk + .013), rx(94)), 6); [K.ball(mb, (q * .0055, yf - .0175, zk + .017), .0018, "PAL_Coffee", 5, 3) for q in (-1, 1)]; bit(mb, (.05, .022, .005), (0, yf - .012, zk - .030), FRESH)
    for x, s in ((-.128, 1.0), (.126, .85), (.098, .6)):                                                          # Tannen auf dem Sims
        for q in range(3): turn(mb, [(.024 * s * (1 - .22 * q), 0), (0, .036 * s)], "PAL_PinNeedle", at((x, yf - .006 - .002 * q, z0 + .010 + (.010 + .020 * q) * s)), 7, sharp=20)
        cyl(mb, (x, yf - .006, z0 + .002), (x, yf - .006, z0 + .014), .004, None, "PAL_Bark", 6)
    xp = -.006; tube(mb, [(0, yb - .045, z0 - .01), (xp, yb - .045, .125)], .0028, FRESH, 6); turn(mb, [(0, 0), (.030, .002), (.033, .005), (.030, .008), (.012, .012), (0, .012)], BRASS, at((xp + .004, yb - .039, .112), rx(90)), 18)      # Pendel
    for x, zb in ((-.085, .0), (.085, .105)):                                                                   # Ketten mit Zapfen
        n = int((z0 - .02 - zb - .075) / .016)
        for k in range(n): z = z0 - .024 - k * .016; bit(mb, (.007, .002, .013) if k % 2 else (.002, .007, .013), (x, yb - .045, z), BRASS)
        pine_cone(mb, None, 1.12, at((x, yb - .045, zb + .083), rx(180)), "PAL_WoodRed")
    return _fit(mb.build_object(name), "wall_clock", .08)


# ---------------------------------------------------------------------------------------------------------------- Licht
def lamp_oil(name="SM_Furn_lamp_oil"):
    """Petroleumlampe zum Hinstellen: Sturmlaterne auf einer Baumscheibe, Buegel hochgestellt, daneben Streichhoelzer und ein Zapfen. Flamme auf 0.15 m, das Licht
    des Spiels haengt auf 0.22 m (tuning.build.function.light.offset_y_m)."""
    mb = MeshBuilder(); rng = random.Random(71)
    turn(mb, [(.146, 0), (.150, .006), (.149, .024)], "PAL_Bark", None, 24, wob=.022, rng=rng); turn(mb, [(.138, .020), (.138, .027)], "PAL_WoodEnd", None, 24)
    K.lantern(mb, .027, 1.0, at((.0, .022, 0), rz(-14)), True, True, "PAL_EnamelRed", BRASS, .323)
    K.matchbox(mb, (-.055, -.098, .0272), 22); pine_cone(mb, None, .62, at((.082, -.068, .040), rz(30) @ rx(88)))
    return _fit(mb.build_object(name), "lamp_oil")


def lamp_string(name="SM_Furn_lamp_string"):
    """Lichterkette: Kabel in Boegen an drei Haken, davon haengen ungleich lange Straenge mit warmen Birnchen in Messingfassungen, dazwischen kleine
    Holzsterne und Zapfen."""
    w, d, h = _dims("lamp_string"); mb = MeshBuilder(); rng = random.Random(81); yb = d / 2; y = yb - .062; cab = "PAL_EnamelGreen"; pts = []
    for x in (-w / 2 + .024, 0, w / 2 - .024): turn(mb, [(.017, 0), (.017, .004), (.008, .008)], BRASS, at((x, yb, h - .030), rx(90)), 12); tube(mb, spline([(x, yb - .006, h - .030), (x, y - .004, h - .034), (x, y - .018, h - .024), (x, y - .020, h - .008)], 2), .0045, BRASS, 6)
    for a, b in ((-w / 2 + .024, 0), (0, w / 2 - .024)):
        for k in range(12): t = k / 12; pts.append(V((a + (b - a) * t, y - .008, h - .032 - .105 * (1 - (2 * t - 1) ** 2))))
    pts.append(V((w / 2 - .024, y - .008, h - .032))); tube(mb, pts, .0042, cab, 5); tube(mb, [p + V((0, -.002 + .003 * math.sin(k * 1.3), .004 * math.cos(k * 1.3))) for k, p in enumerate(pts)], .0030, cab, 4)
    def bulb(p):
        M = at(p, rx(rng.uniform(-6, 6)) @ ry(rng.uniform(-8, 8))); turn(mb, [(.004, 0), (.0085, -.003), (.0085, -.017), (.0075, -.019)][::-1], BRASS, M, 8); turn(mb, [(.0065, -.018), (.0135, -.030), (.0155, -.041), (.011, -.052), (0, -.057)][::-1], "PAL_LampWarm", M, 9, sharp=None)
    lens = (.70, .40, .56, .30, .47, .24, .60, .34, .50, .27, .42)
    for i, L in enumerate(lens):
        p = pts[1 + round(i * 22 / 10)] if i < 11 else None; L = min(L, p.z - .0005); q = [p + V((.006 * math.sin(k * 1.7 + i), .004 * math.cos(k + i), -(L - .057) * k / 6)) for k in range(7)]; tube(mb, q, .0021, cab, 4); bulb(q[-1])
        for f in ([.5] if L < .45 else [.33, .67]):
            c = q[0].lerp(q[-1], f)
            if (i + int(f * 10)) % 3 == 0: slab(mb, [(math.sin(TAU * k / 10) * (.026 if k % 2 == 0 else .011), math.cos(TAU * k / 10) * (.026 if k % 2 == 0 else .011)) for k in range(10)][::-1], .006, (FRESH, "PAL_WoolRed")[i % 2], at(c + V((0, -.001, 0)), rz(rng.uniform(-25, 25)) @ rx(90)))
            else: tube(mb, [c, c + V((.012, -.006, -.004))], .0021, cab, 4); bulb(c + V((.012, -.006, -.003)))
    return _fit(mb.build_object(name), "lamp_string", .10)


# ---------------------------------------------------------------------------------------------------------------- Geraete
def _dial(mb, p, r, mat="PAL_RadioFace", a=40, rim=GREY, n=(0, -1, 0)):
    """Rundes Zeigerinstrument nach -Y."""
    M = at(p, rx(90)); turn(mb, [(r * 1.12, 0), (r * 1.15, .004), (r * 1.02, .008), (r, .005), (r, .0045, mat), (0, .0045)], rim, M, 16)
    for k in range(7): t = math.radians(-60 + 20 * k); K.bit_m(mb, (.0018, r * .20, .0008), M @ at((math.sin(t) * r * .78, math.cos(t) * r * .78 - r * .1, .005), rz(-math.degrees(t))), IRON)
    t = math.radians(a); K.bit_m(mb, (.0022, r * 1.0, .001), M @ at((math.sin(t) * r * .32, math.cos(t) * r * .32 - r * .1, .0062), rz(-a)), "PAL_SignalRed"); K.ball(mb, M @ V((0, -r * .12, .005)), r * .12, IRON, 8, 4)


def _knob(mb, p, r=.016, L=.018, mat=IRON):
    M = at(p, rx(90)); turn(mb, [(r * 1.25, 0), (r * 1.2, .003), (r, .004), (r * .92, L), (r * .75, L + .002), (0, L + .002)], mat, M, 12); K.bit_m(mb, (.0024, r * .8, .001), M @ at((0, r * .45, L + .0022)), "PAL_Paper")


def radio_station(name="SM_Furn_radio_station"):
    """Funkstation: Tisch mit Schublade, grosses Funkgeraet (leuchtende Skala, Instrumente, Lautsprecher, Schalter), Netzteil, Tischmikrofon, Kopfhoerer am Haken,
    Morsetaste, aufgeschlagenes Funkbuch, Kaffee, Zettel; unten Batteriekasten mit Kabeln und Rucksackfunk-Tasche."""
    w, d, h = _dims("radio_station"); mb = MeshBuilder(); rng = random.Random(91); K.paint("#5F7256", "#D9C79A"); top = .515; th = .028; ex, ey = w / 2 - .055, d / 2 - .055; zl = top - th
    for sx in (-1, 1):
        for sy in (-1, 1): mb.beam((sx * ex, sy * ey, 0), (sx * ex, sy * ey, zl), .050, .050, mat="PAINT_A", bevel=.006, up=(0, 1, 0))
        bit(mb, (.020, 2 * ey - .05, .08), (sx * ex, 0, zl - .04), "PAINT_A"); bit(mb, (.024, 2 * ey - .05, .035), (sx * ex, 0, .10), "PAINT_A")
    bit(mb, (2 * ex - .05, .020, .08), (0, ey, zl - .04), "PAINT_A"); bit(mb, (2 * ex - .05, .018, .08), (0, -ey + .004, zl - .04), DARK); drawer(mb, (-.20, -ey - .004, zl - .040), .40, .066); drawer(mb, (.22, -ey - .004, zl - .040), .38, .066)
    top_boards(mb, w, d, top, th, 5, rng); [plank(mb, (2 * ex + .01, .10, .014), (0, y, .1245), OLD, rng) for y in (-.16, -.05, .06, .17)]
    X, Y, W, D, H = .085, .115, .50, .27, .255; fy = Y - D / 2; z = top + .012                                        # Funkgeraet
    mb.box((W, D, H), loc=(X, Y, z + H / 2), mat="PAL_RadioBody", bevel=.008); mb.box((W + .016, .012, H + .006), loc=(X, fy - .002, z + H / 2), mat=GREY, bevel=.004); bit(mb, (W - .012, .006, H - .022), (X, fy - .0095, z + H / 2), "PAL_RadioBody"); f = fy - .0125
    for sx in (-1, 1): [turn(mb, [(.013, -.013), (.015, -.010), (.014, .001)], IRON, at((X + sx * .21, Y + sy * .10, z)), 10) for sy in (-1, 1)]; K.handle(mb, (X + sx * .245, fy - .008, z + .06), (X + sx * .245, fy - .008, z + .195), (0, -.028, 0), .0045, GREY); [stud(mb, (X + sx * .236, f + .001, z + q), (0, -1, 0), .005, .002, GREY) for q in (.022, .233)]
    bit(mb, (.225, .004, .062), (X - .035, f - .001, z + .200), IRON); bit(mb, (.213, .004, .050), (X - .035, f - .0025, z + .200), "PAL_LampWarm")
    for k in range(15): bit(mb, (.0016, .001, .018 if k % 5 == 0 else .010), (X - .132 + k * .014, f - .005, z + .212), IRON)
    bit(mb, (.206, .001, .0014), (X - .035, f - .005, z + .202), IRON); bit(mb, (.0028, .0016, .046), (X - .008, f - .0055, z + .200), "PAL_SignalRed")
    _dial(mb, (X + .150, f + .001, z + .200), .030, "PAL_Paper", 25); M = at((X - .165, f + .001, z + .090), rx(90)); turn(mb, [(.058, 0), (.060, .004), (.052, .007), (.050, .003), (0, .003)], GREY, M, 22); [K.bit_m(mb, (2 * math.sqrt(.049 ** 2 - y * y), .005, .004), M @ at((0, y, .004)), IRON) for y in (-.036, -.024, -.012, 0, .012, .024, .036)]
    M = at((X + .005, f + .001, z + .095), rx(90)); turn(mb, [(.050, 0), (.050, .003), (.036, .004), (.034, .024), (.030, .028), (0, .028)], IRON, M, 22); turn(mb, [(.005, 0), (.005, .012), (.0065, .016), (0, .018)], BRASS, M @ at((.020, .010, .027)), 8); [K.bit_m(mb, (.0016, .008, .001), M @ at(polar(TAU * k / 16, .044, .0034), rz(360 * k / 16 - 90)), "PAL_Paper") for k in range(16)]
    for k, (x, zz) in enumerate(((.098, .120), (.150, .120), (.202, .120), (.098, .068), (.150, .068))): _knob(mb, (X + x, f + .001, z + zz), .0145)
    turn(mb, [(.009, 0), (.009, .004), (.007, .010), (0, .012)], "PAL_SignalRed", at((X + .205, f + .001, z + .070), rx(90)), 10)
    for k in range(5): x = X - .06 + k * .042; cyl(mb, (x, f, z + .030), (x, f - .004, z + .030), .007, None, GREY, 8); tube(mb, [(x, f - .003, z + .030), (x, f - .016, z + .030 + (.010 if k % 2 else -.010))], [.0025, .004], GREY, 6)
    K.handle(mb, (X - .10, Y, z + H), (X + .10, Y, z + H), (0, 0, .022), .006, "PAL_Leather", False)
    px = -.325; mb.box((.20, .21, .165), loc=(px, .13, top + .0885), mat=GREY, bevel=.007); [bit(mb, (.004, .15, .010), (px - .101, .13, top + .05 + .022 * k), IRON) for k in range(5)]; _dial(mb, (px - .040, .025, top + .120), .028, "PAL_Paper", -20); _dial(mb, (px + .046, .025, top + .120), .028, "PAL_Paper", 35); _knob(mb, (px - .045, .025, top + .050), .015); bit(mb, (.030, .008, .018), (px + .02, .022, top + .050), "PAL_SignalRed"); turn(mb, [(.006, 0), (.005, .006), (0, .008)], "PAL_LampWarm", at((px + .070, .025, top + .050), rx(90)), 8)
    q = V((px + .01, .12, top + .171)); [K.book(mb, q + V((0, .004 * k, .024 * k)), (.12, .17, .023), m, rz(90 + a)) for k, (m, a) in enumerate((("PAL_CrateOlive", 4), ("PAL_WoolRed", -7)))]
    mx = V((-.17, -.10, top)); turn(mb, [(0, 0), (.042, 0), (.044, .006), (.040, .016), (.014, .022), (.008, .030)], IRON, at(mx), 18); tube(mb, [mx + V(p) for p in spline([(0, .004, .024), (0, .012, .075), (0, .002, .120), (0, -.012, .142)], 3)], .0048, GREY, 7)    # Mikrofon
    M = at(mx + V((0, -.014, .146)), rx(78)); turn(mb, [(.012, -.026), (.019, -.018), (.020, .004), (.021, .005), (.021, .010), (.019, .011, GREY), (.019, .024), (.013, .034), (0, .037)], IRON, M, 14); bit(mb, (.018, .012, .006), mx + V((.018, -.018, .016)), "PAL_SignalRed")
    K.open_book(mb, (.115, -.175, top), -4, .105, .15, "PAL_WoolBlue"); K.pencil(mb, (.16, -.17, top + .024), 64, .13); K.mug(mb, (.375, -.10, top), "PAL_EnamelBlue", "PAL_Enamel", -40, .035, .072)
    m0 = V((-.35, -.14, top)); mb.box((.075, .125, .010), loc=m0 + V((0, 0, .005)), mat=DARK, bevel=.004); mb.beam(m0 + V((0, .045, .026)), m0 + V((0, -.050, .022)), .009, .006, mat=BRASS, bevel=0); [bit(mb, (.030, .012, .018), m0 + V((0, y, .018)), BRASS) for y in (.040, .0)]; turn(mb, [(.008, 0), (.018, .004), (.018, .010), (.010, .014), (0, .014)], IRON, at(m0 + V((0, -.050, .022))), 14)
    K.paper(mb, (-.44, -.03, top), .085, .11, 14, "PAL_FlowerYellow", .02, 4)
    hx = V((w / 2 - .030, -.10, top - .10)); tube(mb, [(ex + .008, -.10, top - .06), (ex + .035, -.10, top - .062), (ex + .044, -.10, top - .045)], .004, BRASS, 6)        # Kopfhoerer am Haken
    A = [V((ex + .034, -.10 + math.cos(t) * .070, top - .125 + math.sin(t) * .075)) for t in [math.radians(-20 + 220 * k / 12) for k in range(13)]]; tube(mb, A, .0065, "PAL_Leather", 6, flat=.6, side=(1, 0, 0)); [turn(mb, [(.024, -.012), (.031, -.008), (.031, .006), (.024, .012), (0, .012)], IRON, at(V((ex + .034, -.10 + s * .064, top - .165)), rx(90 * s)), 14) for s in (-1, 1)]
    bz = .132; mb.box((.22, .16, .15), loc=(-.22, .04, bz + .075), mat=IRON, bevel=.007); bit(mb, (.226, .166, .014), (-.22, .04, bz + .128), "PAL_SignalRed"); [turn(mb, [(.011, 0), (.011, .010), (.006, .012), (.006, .022), (0, .023)], c, at((-.22 + s * .065, .04, bz + .15)), 10) for s, c in ((-1, "PAL_Copper"), (1, GREY))]
    for s, c in ((-1, "PAL_SignalRed"), (1, "PAL_EnamelBlue")): tube(mb, spline([(-.22 + s * .065, .04, bz + .168), (-.22 + s * .08, .06, bz + .20), (-.26 + s * .05, .17, bz + .17), (-.28 + s * .03, .278, .32), (-.30 + s * .02, .285, .46), (-.31 + s * .02, .270, top + .05)], 3), .0042, c, 5)
    K.softbox(mb, (.24, .15, .18), "PAL_CanvasGreen", at((.13, .03, bz + .09), rz(6)), .025, 2, .010, 1); [K.strap(mb, [(.13 + x, .03 - .078 + y, bz + zz) for y, zz in ((.05, .186), (.0, .180), (-.006, .13), (-.006, .06))], .020, buckle=2) for x in (-.06, .055)]; K.coil(mb, (.355, .03, bz), .065, .008, 3)
    return _fit(mb.build_object(name), "radio_station", .08)


def tape_player(name="SM_Furn_tape_player"):
    """Kassettenrekorder auf einem Hocker-Regal: Geraet mit zwei Lautsprechern, Kassettenfach, Tasten, Skala, Tragegriff; Fach voller Kassetten, unten
    ein Korb mit Wolldecke, obenauf offene Kassettenhuelle."""
    w, d, h = _dims("tape_player"); mb = MeshBuilder(); rng = random.Random(95); K.paint("#C08A3A", "#EFE6CF"); top = .515
    for x in (-1, 1): plank(mb, (.018, d - .02, top - .018), (x * (w / 2 - .016), 0, (top - .018) / 2), "PAINT_A", None)
    for i in range(3): plank(mb, (w, (d - .008) / 3, .018), (0, -d / 2 + (d - .008) / 6 + i * ((d - .008) / 3 + .004), top - .009), FRESH, rng, wild=.3)
    for z in (.045, .30): [plank(mb, (w - .052, .128, .014), (0, y, z), FRESH, rng, wild=.5) for y in (-.068, .066)]
    for k in range(5): plank(mb, ((w - .052) / 5 - .003, .010, top - .04), (-(w - .052) / 2 + (w - .052) / 5 * (k + .5), d / 2 - .017, (top + .015) / 2), OLD, rng, wild=.4)
    bit(mb, (w - .05, .014, .028), (0, -d / 2 + .020, .038), "PAINT_A")
    x = -.165; cols = ("PAL_WoolRed", "PAL_Paper", "PAL_WoolBlue", "PAL_WoolOchre", "PAL_WoolGreen", "PAL_Paper", IRON)                     # Kassetten hochkant, oben eine Lage liegend
    for k in range(18):
        t = .0165; c = cols[(k * 3) % 7]; a = 0 if k < 15 else -9; bit(mb, (t, .070, .108), (x + t / 2, -.070 + rng.uniform(-.004, .004), .361 + (.002 if a else 0)), IRON, ry(a)); bit(mb, (t * .72, .0012, .094), (x + t / 2, -.1062 - .004, .361), c, ry(a)); x += t + (.0012 if k != 14 else .010)
    for k in range(3): bit(mb, (.108, .070, .0165), (-.10 + .012 * k, -.066 - .003 * k, .4235 + k * .0172), IRON, rz(4 * k - 4)); bit(mb, (.094, .0012, .012), (-.10 + .012 * k, -.1025 - .003 * k, .4235 + k * .0172), cols[k], rz(4 * k - 4))
    turn(mb, [(0, 0), (.112, 0), (.128, .05), (.130, .12), (.137, .122), (.137, .136), (.122, .136), (.116, .02), (0, .02)], "PAL_Rope", at((0, -.005, .052)) @ Matrix.Diagonal((1.15, .92, 1, 1)), 20); K.cushion(mb, .225, .16, .13, "PAL_WoolRed", at((0, -.005, .135), rz(4)), 8, 7, stripe=lambda i, j: "PAL_WoolCream" if j in (2, 4) else None)
    W, D, H = .345, .115, .195; X, Y, z = 0, .02, top + .006; fy = Y - D / 2                                         # Rekorder
    mb.box((W, D, H), loc=(X, Y, z + H / 2), mat=IRON, bevel=.008); mb.box((W - .010, .010, H - .012), loc=(X, fy - .002, z + H / 2), mat=GREY, bevel=.004); f = fy - .007
    for s in (-1, 1):
        M = at((X + s * .113, f + .001, z + .078), rx(90)); turn(mb, [(.052, 0), (.054, .004), (.047, .007), (.045, .003), (.020, .001), (.016, .005), (0, .007)], IRON, M, 22); [K.ring(mb, [(r, .003), (r + .002, .003), (r + .002, .005), (r, .005)], GREY, M, 18) for r in (.026, .036)]; [turn(mb, [(.012, 0), (.011, .006)], IRON, at((X + s * .13, Y + q * .03, top)), 8) for q in (-1, 1)]
    bit(mb, (.098, .005, .070), (X, f - .001, z + .072), IRON); bit(mb, (.084, .003, .052), (X, f - .004, z + .074), "PAL_Paper"); bit(mb, (.084, .001, .012), (X, f - .0058, z + .092), "PAL_WoolRed"); [turn(mb, [(.0095, 0), (.0095, .002), (.004, .002), (.004, .004), (0, .004)], IRON, at((X + s * .020, f - .0055, z + .070), rx(90)), 10) for s in (-1, 1)]; bit(mb, (.104, .003, .008), (X, f - .003, z + .032), BRASS)
    bit(mb, (.25, .004, .030), (X - .03, f - .001, z + .158), IRON); bit(mb, (.238, .002, .020), (X - .03, f - .0035, z + .158), "PAL_LampWarm"); [bit(mb, (.0014, .001, .010), (X - .135 + .0175 * k, f - .005, z + .160), IRON) for k in range(13)]; bit(mb, (.0026, .0012, .019), (X - .06, f - .0052, z + .158), "PAL_SignalRed"); _knob(mb, (X + .138, f + .001, z + .158), .014)
    for k in range(6): mb.box((.030, .024, .010), loc=(X - .0875 + k * .035, Y - .028, z + H + .003 - (.004 if k == 2 else 0)), mat="PAL_SignalRed" if k == 0 else "PAL_Paper", bevel=.002)
    hz = h - top - .006 - H; [tube(mb, [(X + s * (W / 2 - .004), Y + .010, z + H - .03), (X + s * (W / 2 + .006), Y + .010, z + H - .01), (X + s * (W / 2 + .004), Y + .010, z + H + hz * .7), (X + s * (W / 2 - .020), Y + .010, h - .0065)], .005, GREY, 7) for s in (-1, 1)]; cyl(mb, (X - W / 2 + .018, Y + .010, h - .009), (X + W / 2 - .018, Y + .010, h - .009), .009, None, IRON, 10)
    tube(mb, [(X + .12, Y + .045, z + H - .01), (X + .12, Y + .045, z + H + .006), (X - .13, Y + .049, z + H + .008)], [.004, .0032, .002], GREY, 6); K.ball(mb, (X - .13, Y + .049, z + H + .008), .004, GREY, 6, 4)
    M = at((-.130, -.105, top), rz(16)); K.bit_m(mb, (.100, .064, .012), M @ at((0, 0, .006)), IRON); K.bit_m(mb, (.086, .036, .001), M @ at((0, .004, .0125)), "PAL_WoolOchre"); [K.bit_m(mb, (.014, .014, .0012), M @ at((q * .021, .002, .0132)), "PAL_Paper") for q in (-1, 1)]
    K.pencil(mb, (.09, -.115, top), -8, .12, "PAL_WoolRed")
    return _fit(mb.build_object(name), "tape_player", .08)


def weather_station(name="SM_Furn_weather_station"):
    """Wetterstation: weisse Lamellenhuette auf vier Beinen mit Pultdach, offener Tuer mit Thermometer und Barometer; auf dem Dach Schalenkreuz und Wetterfahne mit Hahn,
    seitlich Regenmesser und Logbuch am Band."""
    w, d, h = _dims("weather_station"); mb = MeshBuilder(); rng = random.Random(97); K.paint("#EFE6CF", "#9E4A38"); a = .150; z0, z1 = .200, .470; P = "PAINT_A"
    for sx in (-1, 1):
        for sy in (-1, 1): mb.beam((sx * .215, sy * .215, 0), (sx * a, sy * a, z1), .032, .032, mat=P, bevel=.004, up=(0, 1, 0)); bit(mb, (.062, .062, .016), (sx * .214, sy * .214, .008), DARK)
    for q in (-1, 1): mb.beam((-.198, q * .198, .075), (.198, q * .198, .075), .018, .026, mat=P, bevel=.003); mb.beam((q * .198, -.198, .075), (q * .198, .198, .075), .018, .026, mat=P, bevel=.003)
    bit(mb, (2 * a + .02, 2 * a + .02, .018), (0, 0, z0), P)
    for k in range(7):                                                                                          # Lamellen links, rechts, hinten
        z = z0 + .030 + k * .036
        for s in (-1, 1): mb.box((.007, 2 * a - .030, .038), loc=(s * (a + .002), 0, z), mat=P, bevel=0, rot=ry(-s * 32))
        mb.box((2 * a - .030, .007, .038), loc=(0, a + .002, z), mat=P, bevel=0, rot=rx(32))
    bit(mb, (.27, .010, .25), (0, a - .030, (z0 + z1) / 2), FRESH); bit(mb, (.27, .20, .008), (0, .01, z1 - .010), P)
    for q in (-1, 1):                                                                                           # zwei Tuerfluegel, offen
        D = at((q * (a + .003), -a - .010, 0), rz(-43 if q > 0 else 223)); zm = (z0 + z1) / 2 + .003
        for x in (.010, .113): K.bit_m(mb, (.020, .012, .25), D @ at((x, 0, zm)), P)
        for z in (z0 + .020, z1 - .014): K.bit_m(mb, (.090, .012, .022), D @ at((.0615, 0, z)), P)
        for k in range(6): K.bit_m(mb, (.086, .005, .032), D @ at((.0615, 0, z0 + .054 + k * .034), rx(30)), P)
        K.ball(mb, D @ V((.113, -q * .011, zm)), .007, BRASS, 8, 5)
    M = at((-.065, a - .037, .335)); K.bit_m(mb, (.044, .006, .185), M, "PAL_Paper"); K.bit_m(mb, (.004, .004, .125), M @ at((0, -.004, -.005)), "PAL_SignalRed"); K.ball(mb, M @ V((0, -.006, -.072)), .009, "PAL_SignalRed", 9, 6); [K.bit_m(mb, (.010 if k % 2 == 0 else .006, .001, .0016), M @ at((.012, -.0035, -.05 + k * .014)), IRON) for k in range(9)]
    _dial(mb, (.055, a - .035, .365), .048, "PAL_Paper", -28, BRASS); K.jar(mb, (.050, .04, z0 + .009), .020, .055, "PAL_EnamelBlue", level=.5, label=False); K.pencil(mb, (.0, -.09, z0 + .009), 15, .11)
    for s in (-1, 1): mb.box((.235, .46, .014), loc=(s * .106, -.006, z1 + .042), mat="PAINT_B", bevel=.004, rot=ry(s * 16)); slab(mb, [(-.15, 0), (.15, 0), (0, .045)], .010, P, at((0, s * .150 + .005, z1 + .004), rx(90)))
    bit(mb, (.030, .465, .014), (0, -.006, z1 + .077), DARK, ry(45)); zr = z1 + .082
    mx = V((0, .12, 0)); cyl(mb, mx + UP * (zr - .02), mx + UP * (h - .040), .0075, .006, GREY, 10); turn(mb, [(.012, 0), (.013, .010), (.010, .018), (0, .020)], IRON, at(mx + UP * (h - .042)), 12)       # Schalenkreuz
    for k in range(3): u = polar(TAU * k / 3 + .5); s = V((-u.y, u.x, 0)); c = mx + u * .100 + UP * (h - .031); cyl(mb, mx + UP * (h - .031), c, .003, None, GREY, 6); Q = at(c, s.to_track_quat("Z", "Y").to_matrix()); turn(mb, [(0, -.028), (.017, -.022), (.027, -.008), (.030, .006), (.027, .006), (.024, -.006), (.014, -.018), (0, -.023)], "PAINT_B", Q, 12, sharp=70)
    vx = V((0, -.13, 0)); cyl(mb, vx + UP * (zr - .02), vx + UP * (h - .075), .006, .005, IRON, 8); D2 = rz(25); [mb.beam(vx + UP * (zr + .075) - rz(90 * k) @ V((.055, 0, 0)), vx + UP * (zr + .075) + rz(90 * k) @ V((.055, 0, 0)), .005, .005, mat=IRON, bevel=0) for k in (0, 1)]; [K.ball(mb, vx + UP * (zr + .075) + polar(TAU * k / 4, .058), .0075, BRASS, 8, 5) for k in range(4)]
    A = at(vx + UP * (h - .085), D2 @ rx(90)); slab(mb, [(-.115, -.004), (.085, -.004), (.085, -.014), (.115, 0), (.085, .014), (.085, .004), (-.115, .004)], .004, IRON, A)
    rooster = [(-.020, .004), (.010, .004), (.022, .020), (.026, .042), (.036, .046), (.027, .052), (.026, .062), (.018, .066), (.012, .058), (.010, .040), (-.010, .032), (-.030, .058), (-.044, .060), (-.050, .044), (-.040, .024)]; slab(mb, rooster, .004, BRASS, A)
    g = V((w / 2 - .034, .05, 0)); turn(mb, [(0, .245), (.018, .245), (.019, .25), (.019, .35), (.030, .375), (.031, .392), (.028, .392), (.017, .355), (.016, .30), (.016, .298, "PAL_EnamelBlue"), (0, .298)], "PAL_Glass", at(g), 14); [K.ring(mb, [(.0195, -.004), (.0225, -.004), (.0225, .004), (.0195, .004)], BRASS, at(g + UP * z), 14) for z in (.265, .335)]; [bit(mb, (.045, .010, .006), g + V((-.036, 0, z)), BRASS) for z in (.265, .335)]      # Regenmesser
    M = at((-.045, -.224, .085 + .115), rx(-6)); K.book(mb, None, (.085, .115, .014), "PAL_Leather", M=at((-.06, -.212, .145), rx(84))); tube(mb, [(-.06, -.222, .20), (-.05, -.200, .24), (-.03, -a - .020, z0 + .06)], .002, "PAL_Rope", 4)
    return _fit(mb.build_object(name), "weather_station", .10)


def _screen(mb, M, w, h, seed, mats=("PAL_EnamelBlue", "PAL_WoolBlue", "PAL_PinNeedle", "PAL_PinNeedleDark")):
    """Kamerabild: Himmel, Huegel, Tannenreihe, Zeitstempel (lokal XZ, Front -Y)."""
    r = random.Random(seed); F = lambda pts, k, m: slab(mb, pts, .0008, m, M @ at((0, -.0005 * k, 0), rx(90))); a, b = w / 2, h / 2; F([(-a, -b), (a, -b), (a, b), (-a, b)], 0, mats[0]); n = 7
    F([(-a, -b), (a, -b)] + [(a - w * i / n, r.uniform(-.1, .45) * b) for i in range(n + 1)], 1, mats[1]); pts = [(-a, -b), (a, -b)]; m = 9
    for i in range(m): x1 = a - w * i / m; t = r.uniform(-.55, .2) * b; pts += [(x1, -b * .7), (x1 - w / m / 2, t + b * .1)]
    F(pts + [(-a, -b * .7)], 2, mats[2]); K.bit_m(mb, (w * .26, .0008, h * .045), M @ at((-a * .62, -.0028, b * .82)), "PAL_Paper"); K.ball(mb, M @ V((a * .82, -.002, b * .82)), h * .028, "PAL_SignalRed", 8, 4)


def monitor_desk(name="SM_Furn_monitor_desk"):
    """Kamerapult: zwei Roehrenmonitore und ein kleiner auf dem Regalbrett (Bilder der Waldkameras), Schaltpult mit Joystick, Tasten und Reglern, Schwanenhalslampe, Kaffee,
    Notizbuch, Klebezettel; darunter Rekorderturm, Kabel, Schublade."""
    w, d, h = _dims("monitor_desk"); mb = MeshBuilder(); rng = random.Random(99); K.paint("#5B6F78", "#D9C79A"); top = .515; th = .030
    for sx in (-1, 1):
        for i in range(4): plank(mb, (.022, (d - .06) / 4 - .004, top - th), (sx * (w / 2 - .05), -d / 2 + .03 + (d - .06) / 4 * (i + .5), (top - th) / 2), "PAINT_A", rng, wild=.3)
        bit(mb, (.05, d - .04, .03), (sx * (w / 2 - .05), 0, .015), DARK)
    plank(mb, (w - .12, .020, .30), (0, d / 2 - .06, top - th - .15), "PAINT_A", None); bit(mb, (w - .12, .020, .07), (0, -d / 2 + .06, top - th - .035), DARK); drawer(mb, (-.31, -d / 2 + .050, top - th - .036), .50, .062, pull="handle"); drawer(mb, (.31, -d / 2 + .050, top - th - .036), .50, .062, pull="handle")
    top_boards(mb, w, d, top, th, 6, rng)
    def crt(c, W, H, D, yaw, seed, face="PAL_RadioBody"):
        M = at(c, rz(yaw)); B = lambda s, p, m, b=0.0: (mb.box(s, loc=M @ V(p), mat=m, bevel=b, rot=M.to_3x3()))
        B((W, D * .40, H), (0, -D * .30, H / 2 + .012), face, .008); B((W * .82, D * .34, H * .84), (0, D * .05, H / 2 + .010), face, .008); B((W * .5, D * .30, H * .5), (0, D * .35, H / 2 + .010), IRON, .008); B((W * .7, D * .55, .014), (0, -D * .15, .007), IRON, .004); f = -D / 2
        t = .020; sw, sh = W - .075, H - .055; cx, cz = -.018, H / 2 + .014
        for s, p in (((sw + 2 * t, .012, t), (cx, f - .004, cz - sh / 2 - t / 2)), ((sw + 2 * t, .012, t), (cx, f - .004, cz + sh / 2 + t / 2)), ((t, .012, sh), (cx - sw / 2 - t / 2, f - .004, cz)), ((t, .012, sh), (cx + sw / 2 + t / 2, f - .004, cz))): B(s, p, IRON, .003)
        _screen(mb, M @ at((cx, f - .0025, cz)), sw, sh, seed)
        for k in range(3): turn(mb, [(.008, 0), (.007, .008), (0, .009)], GREY, M @ at((W / 2 - .016, f + .001, cz + .03 - k * .035), rx(90)), 8)
        turn(mb, [(.004, 0), (.004, .003), (0, .004)], "PAL_LampWarm", M @ at((W / 2 - .016, f + .001, cz - sh / 2 + .004), rx(90)), 6); [B((W * .5, .010, .004), (0, D * .02 + .022 * k, H * .92 + .012), IRON) for k in range(4)]
    crt((-.36, .16, top), .42, .325, .36, 9, 3); crt((.085, .19, top), .40, .305, .36, -4, 8, GREY)
    mb.box((.25, .30, .10), loc=(.46, .19, top + .052), mat=IRON, bevel=.006); bit(mb, (.21, .004, .030), (.46, .039, top + .072), "PAL_RadioFace"); [_knob(mb, (.39 + k * .035, .040, top + .030), .010, .010, GREY) for k in range(4)]; bit(mb, (.03, .005, .010), (.55, .039, top + .030), "PAL_LampWarm"); crt((.46, .17, top + .104), .235, .20, .24, -16, 5)
    c = V((-.13, -.215, top)); prof = [(-.10, 0), (.10, 0), (.10, .065), (-.10, .022)]                                # Schaltpult mit schraeger Flaeche
    slab(mb, prof, .52, "PAL_RadioBody", Matrix(((0, 0, 1, c.x - .26), (1, 0, 0, c.y), (0, 1, 0, c.z), (0, 0, 0, 1))), .003); th_ = math.degrees(math.atan2(.043, .20)); T = at(c + V((0, 0, .0435)), rx(th_))
    K.bit_m(mb, (.50, .185, .002), T @ at((0, 0, .001)), IRON); turn(mb, [(.034, 0), (.034, .003), (.026, .008), (.015, .014), (.010, .018)], "PAL_Coffee", T @ at((-.18, -.01, .001)), 16); tube(mb, [T @ V((-.18, -.01, .012)), T @ V((-.174, -.018, .055))], .0045, GREY, 7); turn(mb, [(.006, 0), (.011, .006), (.012, .020), (.008, .030), (0, .033)], IRON, T @ at((-.174, -.018, .050), rx(9)), 12)
    for r in range(3):
        for k in range(5): mb.box((.020, .018, .010), loc=T @ V((-.085 + k * .027, .045 - r * .030, .006)), mat=("PAL_SignalRed" if (r, k) in ((0, 0), (2, 3)) else "PAL_FlowerYellow" if (r, k) in ((1, 2), (0, 4)) else "PAL_RadioFace"), bevel=.002, rot=T.to_3x3())
    for k in range(4): x = .095 + k * .036; K.bit_m(mb, (.004, .125, .001), T @ at((x, .0, .0025)), "PAL_Coffee"); mb.box((.020, .012, .012), loc=T @ V((x, (-.035, .025, .0, .04)[k], .008)), mat=GREY, bevel=.002, rot=T.to_3x3()); K.bit_m(mb, (.014, .006, .0008), T @ at((x, .078, .0024)), "PAL_Paper")
    p = V((.63, .02, top)); turn(mb, [(0, 0), (.048, 0), (.050, .006), (.046, .014), (.012, .022), (.009, .030)], "PAL_EnamelGreen", at(p), 18); tube(mb, [p + V(q) for q in spline([(0, 0, .02), (.012, .01, .13), (.0, -.01, .25), (-.045, -.06, .325), (-.085, -.105, .315)], 3)], .0052, BRASS, 7)       # Schwanenhalslampe
    M = at(p + V((-.088, -.112, .312)), rx(-32) @ ry(28)); turn(mb, [(0, .034), (.014, .032), (.018, .020), (.030, .004), (.056, -.036), (.058, -.040), (.054, -.040), (.028, -.002), (0, .004)][::-1], "PAL_EnamelGreen", M, 18); turn(mb, [(0, -.034), (.014, -.028), (.018, -.016), (.010, .002)], "PAL_LampWarm", M, 10, sharp=None)
    K.mug(mb, (.305, -.12, top), "PAL_EnamelRed", "PAL_Enamel", 200, .036, .074); K.open_book(mb, (.47, -.225, top), -10, .10, .15, "PAL_WoolGreen"); K.pencil(mb, (.40, -.33, top), 20)
    for x, z, a, m in ((-.555, .285, 5, "PAL_FlowerYellow"), (-.550, .230, -6, "PAL_WoolCream")): bit(mb, (.045, .0015, .045), (x + .004, -.016 + (.012 if z > .25 else .012) - .012, top + z - .05), m, rz(9) @ ry(a))
    K.paper(mb, (-.52, -.24, top), .12, .16, 11, "PAL_Paper", .02, 6); K.matchbox(mb, (.62, -.32, top), 60)
    x0 = .40                                                                                                    # Rekorderturm unter dem Tisch
    for k in range(3): z = .02 + k * .118; mb.box((.34, .38, .105), loc=(x0, .06, z + .053), mat=(IRON, GREY, "PAL_RadioBody")[k], bevel=.005); bit(mb, (.17, .004, .030), (x0 - .06, -.131, z + .070), "PAL_Coffee"); [turn(mb, [(.011, 0), (.010, .008), (0, .009)], IRON if k else GREY, at((x0 + .06 + q * .03, -.130, z + .062), rx(90)), 10) for q in range(3)]; bit(mb, (.012, .003, .005), (x0 + .14, -.1315, z + .024), "PAL_LampWarm")
    for k, (a, b, m) in enumerate(((-.40, .30, "PAL_Coffee"), (.02, .34, "PAL_SignalRed"), (.10, .42, "PAL_Coffee"))): tube(mb, spline([(a, .345, top + .06), (a, .375, top - .01), (a + .05, .372, .30), ((a + b) / 2, .32, .06), (b, .27, .12 + .05 * k)], 3), .0055, m, 6)
    turn(mb, [(0, 0), (.095, 0), (.112, .20), (.118, .205), (.118, .214), (.108, .212), (.092, .012), (0, .012)], "PAL_Rope", at((-.42, .05, 0)), 18); [mb.lump(.045, (1, 1, .9), (-.42 + x, .05 + y, z), "PAL_Paper", 1, .22, rng) for x, y, z in ((-.03, .02, .155), (.045, -.02, .165), (0, .04, .195))]
    return _fit(mb.build_object(name), "monitor_desk")


FURNITURE = {"bed_wood": bed_wood, "hammock": hammock, "radio_station": radio_station, "map_table": map_table, "firefinder_stand": firefinder_stand, "stove_wood": stove_wood,
             "shelf_wall": shelf_wall, "fireproof_chest": fireproof_chest, "chair_wood": chair_wood, "armchair": armchair, "lightning_stool": lightning_stool, "table_small": table_small,
             "rug_round": rug_round, "curtains": curtains, "lamp_oil": lamp_oil, "lamp_string": lamp_string, "plant_pot": plant_pot, "tape_player": tape_player,
             "photo_frame": photo_frame, "photo_large": photo_large, "hat_rack": hat_rack, "trophy_shelf": trophy_shelf, "wall_clock": wall_clock, "weather_station": weather_station, "monitor_desk": monitor_desk}
