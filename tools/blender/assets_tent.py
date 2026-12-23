"""Wandzelt im Startlager: SM_Prop_RangerTent. Zwei Bockgestelle aus Birkenstangen, Firststange, Segeltuch mit Naehten, Flicken und
durchhaengenden Bahnen, hochgebundene Eingangsplanen, Abspannseile mit Heringen; innen Webteppich, Kiste mit Laterne, Buch und Becher,
Kleiderhaken, Stiefel. Pivot Boden-Mitte, Eingang -Y. Das Feldbett (SM_Prop_FieldCot) stellt das Spiel links hinein (sleep.start_cot_*).
Dazu das Lager am Feuer: SM_Prop_CampTable, SM_Prop_ChopPlace, SM_Prop_LanternPost. Export: tools/blender/export_cozy.py --only=<Name>."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
import cozykit as K
from cozykit import V, UP, TAU, rx, ry, rz, at, plank, bit, stud, tube, turn, cyl, sheet, slab, spline

W, D, H, TOP = 1.50, 1.50, 1.12, 2.34          # halbe Breite, halbe Tiefe, Wandhoehe, First (m)
BIRCH, ROPE, CANVAS, GREEN, BRASS, IRON = "PAL_BirchBark", "PAL_Rope", "PAL_Canvas", "PAL_CanvasGreen", "PAL_Brass", "PAL_MetalDark"
EAVE = .16                                     # so weit steht das Dachtuch ueber die Seitenwand


def _roof_z(x): return TOP - (TOP - H) * abs(x) / W


def ranger_tent(name="SM_Prop_RangerTent"):
    mb = MeshBuilder(); rng = random.Random(12)
    # Gestell: vorn und hinten zwei gekreuzte Stangen, darin die Firststange, Bindung aus Seil
    for y in (-D - .15, D + .13):
        for s in (-1, 1):
            foot, head = V((s * (W + .06), y + s * .035, -.05)), V((-s * .17, y + s * .035, TOP + .22)); K.log(mb, foot, head, .036, .027, rng, BIRCH, segs=9, bend=.012)
        for k in range(5): a = .06 * (k - 2); K.ring(mb, [(.052, -.006), (.064, -.006), (.064, .006), (.052, .006)], ROPE, at((0, y, TOP - .010 + a * .30), rx(90) @ rz(0)) @ at((0, 0, a * .35)), 12)
    K.log(mb, (0, -D - .42, TOP + .030), (0, D + .32, TOP + .030), .033, .028, rng, BIRCH, segs=10, bend=.010)
    # Dachbahnen: haengen zwischen First und Traufe durch, dunkler Saum an First und Traufe, Naht alle 75 cm
    n, m = 16, 9
    for s in (-1, 1):
        def roof(u, v, s=s):
            y = -D - .10 + (2 * D + .20) * u; q = v * (W + EAVE) / W; x = s * q * W; sag = math.sin(math.pi * min(v * 1.05, 1)) * (.035 + .040 * math.sin(math.pi * u) + .012 * math.sin(u * TAU * 2))
            z = TOP + .062 - (TOP - H) * q - sag * .75; return x - s * sag * .30 if v > .02 else x, y, z + .006 * K.wrinkle(x, y, 2, 4) * v
        sheet(mb, roof, n, m, .010, CANVAS, lambda i, j: GREEN if j in (0, m - 1) else None)
        for u in (.25, .5, .75): tube(mb, [V(roof(u, v / 9)) + V((s * .003, 0, .006)) for v in range(10)], .0045, "PAL_WoolCream", 4)
        # Seitenwand, unten 6 cm auf dem Boden, zwischen den Seilen leicht nach innen gezogen
        def wall(u, v, s=s): y = -D + 2 * D * u; z = H + .020 - (H + .05) * v; b = .035 * math.sin(math.pi * v) * (.5 + .5 * math.cos(u * TAU * 4)); return s * (W + .012 - b + .03 * v), y, z
        sheet(mb, wall, n, 6, .009, CANVAS, lambda i, j: GREEN if j == 5 else None)
        # Abspannseile: Oese im Saum, Seil mit Spannholz, Hering schraeg im Boden, daneben ein Stein
        for u in (.04, .35, .65, .96):
            p = V(roof(u, .985)); K.ring(mb, [(.010, -.008), (.020, -.008), (.020, .008), (.010, .008)], BRASS, at(p, ry(s * 38)), 10)
            q = V((s * (W + .92 + rng.uniform(-.05, .08)), p.y + (u - .5) * .35 + rng.uniform(-.05, .05), .05)); tube(mb, [p, p.lerp(q, .5) - UP * .02, q], .0055, ROPE, 5); g = p.lerp(q, .62) - UP * .017; slab(mb, [(-.045, -.012), (.045, -.012), (.045, .012), (-.045, .012)], .010, "PAL_WoodFresh", at(g - UP * .004, rz(20)))
            d = V((s * .35, 0, 1)).normalized(); cyl(mb, q - d * .11, q + d * .05, .008, .014, "PAL_WoodFresh", 8, "PAL_WoodEnd")
    # Rueckwand und Giebelstreifen vorn
    def back(u, v): x = (2 * u - 1) * W; z = -.03 + (_roof_z(x) + .035 + .03) * v; return x, D - .010 + .030 * math.sin(math.pi * v) * math.sin(math.pi * u) + .004 * math.sin(u * 23) * (1 - v), z
    sheet(mb, back, 18, 10, .009, CANVAS, lambda i, j: GREEN if j == 0 else None)
    # kleines Rueckfenster mit hochgerollter Klappe: Rahmen und Scheibe beidseitig, das Tuch dahinter ist verdeckt
    for sy in (-1, 1):
        y = D + .024 + sy * .012
        slab(mb, [(-.16, -.11), (.16, -.11), (.16, .11), (-.16, .11)], .006, "PAL_Glass", at((0, y, 1.45), rx(90)))
        for sx in (-1, 1): bit(mb, (.036, .016, .30), (sx * .178, y, 1.45), GREEN); bit(mb, (.36, .016, .036), (0, y, 1.45 + sx * .13), GREEN)
        bit(mb, (.010, .014, .22), (0, y, 1.45), GREEN); bit(mb, (.32, .014, .010), (0, y, 1.45), GREEN)
    cyl(mb, (-.22, D + .045, 1.635), (.22, D + .045, 1.635), .028, None, CANVAS, 12)
    for x in (-.13, .13): K.ring(mb, [(.028, -.010), (.032, -.010), (.032, .010), (.028, .010)], "PAL_Leather", at((x, D + .045, 1.635), ry(90)), 12)
    # Eingang: zwei Planen, auf Schulterhoehe zur Seite gebunden
    for s in (-1, 1):
        def flap(u, v, s=s):
            z = (_roof_z(s * W * (.02 + .98 * u)) + .02) * (1 - v) - .02 * v; tie = math.exp(-((z - 1.02) / (.42 if z > 1.02 else .55)) ** 2); inner = .02 + .74 * tie + (.30 if z < 1.02 else 0) * (1 - tie)
            x = inner + (1 - inner) * u; zz = (_roof_z(x * W) + .02) * (1 - v) - .02 * v; f = math.sin(u * TAU * 3.2 + s) * (.020 + .035 * tie) * min(1, v * 3)
            return s * x * W, -D - .02 - .012 + f, zz
        sheet(mb, flap, 16, 14, .009, CANVAS, lambda i, j: GREEN if i == 0 else None)
        tube(mb, [V((s * x, -D + y, z)) for x, y, z in ((1.08, -.07, 1.03), (1.24, -.115, 1.01), (1.43, -.085, 1.03), (1.47, -.02, 1.04), (1.40, .045, 1.03), (1.22, .055, 1.01), (1.09, .02, 1.03))], .016, "PAL_WoolRed", 8, closed=True)
    # Flicken auf dem Dach, mit Stichen
    for x, u, w, h, mat, a in ((.72, .32, .26, .22, "PAL_WoolOchre", 6), (-.62, .70, .22, .24, "PAL_WoolBlue", -8)):
        s = 1 if x > 0 else -1; y = -D + 2 * D * u; z = TOP + .062 - (TOP - H) * abs(x) / W - .034; M = at((x - s * .008, y, z), ry(s * math.degrees(math.atan2(TOP - H, W))) @ rz(a)); slab(mb, [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)], .006, mat, M)
        for k in range(14): t = k / 14 * 4; e = int(t); f = t - e - .5; c = [(f * w, -h / 2), (w / 2, f * h), (-f * w, h / 2), (-w / 2, -f * h)][e]; bit(mb, (.024, .005, .004), M @ V((c[0], c[1], .0075)), "PAL_WoolCream", M.to_3x3() @ rz(0 if e % 2 else 90))
    # Wimpel am First
    line = [V((.0, -D - .32, TOP - .02)), V((.62, -D - .27, 1.86)), V((1.44, -D - .24, 1.23))]
    for s in (-1, 1): tube(mb, [V((p.x * s, p.y, p.z)) for p in spline(line, 5)], .0035, ROPE, 4)
    for s in (-1, 1):
        L = spline(line, 5)
        for k, mat in enumerate(("PAL_WoolRed", "PAL_WoolCream", "PAL_WoolGreen", "PAL_WoolOchre")):
            p, q = (L[min(int(t * (len(L) - 1)), len(L) - 1)] for t in (.12 + k * .20, .12 + k * .20 + .12)); p, q = V((p.x * s, p.y, p.z)), V((q.x * s, q.y, q.z))
            if (q - p).length < .03: continue
            o = V((0, -.012, 0)); tip = (p + q) / 2 - UP * .15; sheet(mb, lambda u, v, p=p, q=q, tip=tip: p.lerp(q, u).lerp(tip, v * .96) + V((0, -.004 + .010 * math.sin(v * 3 + k), 0)), 2, 3, .004, mat)
    # Innen: Webteppich, Nachtkiste mit Laterne, Buch und Becher, Haken mit Jacke und Hut, Stiefel am Eingang
    def rug(u, v): x = .16 + 1.02 * (u - .5) * 1.0; y = -.20 + 2.0 * (v - .5); return x, y, .034 + .007 * K.wrinkle(x, y, 4, 5) + .010 * math.sin(v * 11) * (u - .5)
    sheet(mb, rug, 10, 24, .012, "PAL_WoolRed", lambda i, j: "PAL_WoolCream" if j in (2, 21) or (j % 6 == 3 and i % 2) else "PAL_WoolBlue" if j in (3, 4, 19, 20) else "PAL_WoolOchre" if j % 6 == 0 else None)
    for y in (-1.21, .81):
        for k in range(17): x = -.34 + k * .0625; tube(mb, [(x, y, .034), (x + .006, y + (.05 if y > 0 else -.05), .022)], .004, "PAL_WoolCream", 4)
    cx, cy = .20, 1.10
    for z in (.055, .165, .275):
        for (sx, sy, dx, dy) in ((.46, .018, 0, -.17), (.46, .018, 0, .17), (.018, .322, -.221, 0), (.018, .322, .221, 0)): plank(mb, (sx, sy, .096), (cx + dx, cy + dy, z), "PAL_WoodFresh", rng, bevel=.003)
    for sx in (-1, 1):
        for sy in (-1, 1): bit(mb, (.030, .030, .31), (cx + sx * .195, cy + sy * .146, .165), "PAL_WoodDark")
    for k in range(4): plank(mb, (.49, .086, .020), (cx, cy - .132 + k * .088, .335), "PAL_WoodWeathered", rng, bevel=.003)
    K.lantern(mb, .346, .86, at((cx - .10, cy + .02, 0)) , top=.30); K.book(mb, (cx + .13, cy + .06, .347), (.13, .18, .026), "PAL_WoolBlue", rz(-14)); K.book(mb, (cx + .125, cy + .055, .375), (.12, .165, .020), "PAL_Leather", rz(9)); K.mug(mb, (cx + .12, cy - .10, .347), yaw=.6)
    # Leine quer hinten, daran Hemd (Karo) und Socken
    A, B = V((.55, D - .16, 1.62)), V((1.22, D - .60, 1.28)); tube(mb, [A, A.lerp(B, .5) - UP * .035, B], .004, ROPE, 5)
    for t, c in ((.30, "PAL_WoolRed"), (.44, "PAL_WoolRed"), (.72, "PAL_WoolOchre"), (.86, "PAL_WoolOchre")): p = A.lerp(B, t) - UP * (.035 * math.sin(math.pi * t) + .002); K.sock(mb, p, c, L=.19)
    for k, (x, y, a) in enumerate(((1.02, -1.10, 14), (1.15, -1.02, 4))):                                          # Stiefel
        M = at((x, y, .012), rz(a)); slab(mb, [(-.045, -.15), (.045, -.15), (.050, -.05), (.040, .12), (-.040, .12), (-.050, -.05)], .022, "PAL_WoodCharred", M, .004)
        sheet(mb, lambda u, v, M=M: M @ V(((.046 - .006 * v) * math.cos(TAU * u), .065 + (.052 - .004 * v) * math.sin(TAU * u), .020 + .20 * v)), 14, 5, .006, "PAL_Leather", lambda i, j: "PAL_WoolCream" if j == 4 else None)
        K.ball(mb, M @ V((0, -.070, .048)), .052, "PAL_Leather", 12, 7, .72); cyl(mb, M @ V((0, .01, .045)), M @ V((0, -.075, .045)), .050, .046, "PAL_Leather", 12)
        for z in (.09, .125, .16): tube(mb, [M @ V((-.022, .008, z)), M @ V((0, .000, z + .006)), M @ V((.022, .008, z))], .0035, "PAL_WoolOchre", 4)
    return mb.build_object(name)


def camp_table(name="SM_Prop_CampTable"):
    """Tisch auf zwei Boecken: Bretterplatte mit Karotuch, Kaffeekanne, zwei Becher, Brot auf dem Brett, Beeren im Glas, Karte mit Kompass und Stift.
    1.30 x 0.68 m, Platte auf 0.72 m, Pivot Boden-Mitte."""
    mb = MeshBuilder(); rng = random.Random(21); h = .72
    for k in range(5): plank(mb, (1.30 + rng.uniform(-.03, .02), .128, .030), (rng.uniform(-.008, .008), -.268 + k * .134, h - .015), "PAL_WoodWeathered", rng, bevel=.004)
    for s in (-1, 1):
        x = s * .44; bit(mb, (.050, .62, .045), (x, 0, h - .053), "PAL_WoodDark")
        for q in (-1, 1):
            for o in (-1, 1): K.log(mb, (x + o * .14, q * .27, 0), (x + o * .030, q * .20, h - .06), .021, .018, rng, BIRCH, segs=8)
            tube(mb, [(x - .105, q * .245, .24), (x + .105, q * .245, .24)], .013, "PAL_WoodFresh", 6, cap="PAL_WoodEnd")
        K.log(mb, (x, -.285, .266), (x, .285, .266), .014, .013, rng, BIRCH, segs=7)
    K.throw(mb, -.60, .02, [(-.375, .56), (-.352, .64), (-.348, h + .006), (0, h + .008), (.348, h + .006), (.352, .64), (.372, .58)], 20, 26, .005, "PAL_WoolCream", lambda i, j: "PAL_WoolRed" if (i // 2 + j // 2) % 2 == 0 else "PAL_WoolCream", rng_seed=1.4, amp=.0015, hem=.02)
    z = h + .012; K.kettle(mb, (-.36, .12, z), yaw=2.4, s=1.05); K.mug(mb, (-.13, .02, z), yaw=.7); K.mug(mb, (-.46, -.17, z), mat="PAL_WoolRed", rim="PAL_Enamel", yaw=3.6)
    plank(mb, (.27, .17, .016), (-.18, -.20, z + .006), "PAL_WoodFresh", rng, rz(11), bevel=.004); M = at((-.20, -.195, z + .012), rz(11))   # Brot, angeschnitten
    P = [V((x, 0, 0)) for x in (-.085, -.080, -.055, -.02, .02, .045, .050)]; tube(mb, [M @ (p + UP * .036) for p in P], [.012, .030, .042, .046, .046, .044, .043], "PAL_WoolOchre", 12, cap="PAL_WoolCream", flat=.82, side=(0, 0, 1))
    for k in range(3): bit(mb, (.006, .052, .004), M @ V((-.045 + k * .032, 0, .078 if k else .072)), "PAL_WoolCream", rz(35))
    for k in range(2): slab(mb, [(.042 * math.cos(TAU * i / 12), .034 * math.sin(TAU * i / 12)) for i in range(12)], .010, "PAL_WoolCream", at((-.115 + k * .012, -.215 + k * .010, z + .020 + k * .011), rz(20 + k * 15)), .001)
    K.jar(mb, (.10, .20, z - .010)); K.jar(mb, (.19, .235, z - .010), r=.030, h=.085, fill="PAL_WoolOchre", cloth="PAL_WoolRed")
    z = h + .001; K.paper(mb, (.36, -.06, z), .40, .30, yaw=math.radians(-9), curl=.010, lines=7); K.pencil(mb, (.30, -.19, z + .008), yaw=.5)
    turn(mb, [(0, 0), (.032, 0), (.034, .004), (.034, .012), (.030, .014), (.029, .012, "PAL_WoolCream"), (0, .012, "PAL_WoolCream")], BRASS, at((.50, .045, z + .006)), 18); slab(mb, [(0, -.004), (.024, 0), (0, .004), (-.024, 0)], .002, "PAL_SignalRed", at((.50, .045, z + .020), rz(60)))
    K.lantern(mb, z, .95, at((.42, .22, 0)), top=.31)
    return mb.build_object(name)


def chop_place(name="SM_Prop_ChopPlace"):
    """Holzplatz: Scheiterbeige zwischen vier Pfosten auf Unterlagshoelzern, Segeltuch darueber, davor der Hackklotz mit Axt, Spaene und frische Scheite.
    2.0 x 1.7 m, Beige hinten (+Y), Pivot Boden-Mitte."""
    import assets_garden as AG
    mb = MeshBuilder(); rng = random.Random(33); y0, L, w = .52, .42, .80
    for s in (-1, 1): K.log(mb, (-w - .10, y0 + s * .13, .045), (w + .10, y0 + s * .13, .045), .045, .042, rng, segs=10)
    for sx in (-1, 1):
        for sy in (-1, 1): K.log(mb, (sx * (w + .045), y0 + sy * .13, -.05), (sx * (w + .070), y0 + sy * .13, 1.02 + rng.uniform(-.03, .03)), .032, .027, rng, BIRCH, segs=9)
        tube(mb, [(sx * (w + .10), y0 - .13, .90), (sx * (w + .105), y0, .885), (sx * (w + .10), y0 + .13, .90)], .008, ROPE, 5)
    z = .092
    for row in range(8):
        x = -w + .065 + (row % 2) * .035
        while x < w - .055:
            r = rng.uniform(.098, .122); K.split(mb, (x, y0 + rng.uniform(-.022, .022), z), L + rng.uniform(-.03, .02), r, rz(90 + rng.uniform(-2.5, 2.5)) @ rx(180 if (row + int(x * 9)) % 2 else rng.uniform(-14, 14)), rng); x += .108 + rng.uniform(0, .014)
        z += .088
    top = z + .035
    def tarp(u, v):
        x = (-w - .13) + (2 * w + .26) * u; e = 2 * v - 1; over = max(0, abs(e) - .62); y = y0 + e * .36 - (over * .30 if e > 0 else -over * .30); f = math.sin(u * TAU * 3.3 + e) * .02 * (over * 3)
        return x, y + f, top + .012 * K.wrinkle(x, y, 3, 5) + .02 * math.sin(u * math.pi) - over * .62 - .03 * abs(2 * u - 1) ** 3
    sheet(mb, tarp, 20, 14, .008, GREEN, lambda i, j: CANVAS if j in (0, 13) else None)
    for u in (.18, .5, .83):                                                                                     # Seile mit Stein als Gewicht
        p = V(tarp(u, 0)); tube(mb, [p + UP * .03, p + V((0, -.02, -.10)), p + V((.01, -.025, -.21))], .005, ROPE, 5); K.ball(mb, p + V((.01, -.028, -.25)), rng.uniform(.042, .052), "PAL_Rock", 8, 6, .85)
    K.log(mb, (-.18, -.36, -.03), (-.18, -.36, .42), .185, .172, rng, segs=18, wob=.05); K.ring(mb, [(.186, .30), (.192, .30), (.192, .325), (.184, .325)], IRON, at((-.18, -.36, 0)), 18)
    AG.axe(mb, at((-.55, -.50, .84), rz(20) @ ry(142)), .62)
    for x, y, a, t in ((.28, -.42, 20, 0), (.44, -.24, 75, 180), (.36, -.60, -35, 0), (-.58, -.50, 100, 0), (.33, -.36, 48, 180)): K.split(mb, (x, y, .005 if (x, y) != (.33, -.36) else .085), .40, .115, rz(a) @ rx(t), rng)
    for k in range(46):
        a = rng.uniform(0, TAU); r = rng.uniform(.20, .62); bit(mb, (rng.uniform(.018, .05), rng.uniform(.010, .022), .004), (-.18 + r * math.cos(a), -.36 + r * math.sin(a) * .75, .006 + rng.uniform(0, .006)), "PAL_WoodFresh", rz(rng.uniform(0, 180)) @ rx(rng.uniform(-14, 14)))
    return mb.build_object(name)


def lantern_post(name="SM_Prop_LanternPost"):
    """Birkenpfosten mit Ausleger, daran die Sturmlaterne; am Fuss Feldsteine, am Pfosten Hut und aufgerolltes Seil. Laterne nach -Y, 1.75 m hoch. Pivot Boden-Mitte."""
    mb = MeshBuilder(); rng = random.Random(8); h = 2.18
    K.log(mb, (0, 0, -.05), (.015, .02, h), .055, .042, rng, BIRCH, segs=12, bend=.012); K.log(mb, (.012, .14, h - .16), (.012, -.52, h - .10), .027, .022, rng, BIRCH, segs=9); K.log(mb, (.012, -.03, h - .62), (.012, -.34, h - .13), .020, .017, rng, BIRCH, segs=8)
    for z in (h - .20, h - .17, h - .14): K.ring(mb, [(.050, -.007), (.061, -.007), (.061, .007), (.050, .007)], ROPE, at((.012, .02, z), rx(8)), 12)
    hook = V((.012, -.46, h - .125)); tube(mb, spline([hook + UP * .02, hook - UP * .045, hook + V((0, -.020, -.070)), hook + V((0, 0, -.092)), hook + V((0, .018, -.074))], 3), .0045, IRON, 6); K.lantern(mb, h - .125 - .088 - .36, 1.12, at((.012, -.46, 0)), top=.36)
    for k in range(9): a = TAU * k / 9 + rng.uniform(-.15, .15); K.ball(mb, (math.cos(a) * .135, math.sin(a) * .135, .030), rng.uniform(.055, .078), "PAL_Rock", 9, 6, .72)
    tube(mb, [(0, -.045, 1.36), (0, -.10, 1.355), (0, -.112, 1.385)], .008, "PAL_WoodFresh", 6, cap="PAL_WoodEnd"); K.coil(mb, None, .085, .007, 4, M=at((.0, -.088, 1.275), rx(90)), rng=rng)
    return mb.build_object(name)


ALL = [ranger_tent, camp_table, chop_place, lantern_post]
