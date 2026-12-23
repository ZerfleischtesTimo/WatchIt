"""Huehnerstall fuer den Platz und alles dazu: SM_Furn_chicken_coop (Quader = `boxes` in furniture.json, in Blender: x, -z, y), SM_Prop_Egg
(Pivot = Unterseite, liegt im Nest; das Spiel setzt eines je Ei), SM_Item_Eggs (Korb) und SM_Item_FriedEggs (Pfanne).
Die Hennen stehen bei den Tieren (assets_wildlife.py). Aufruf ueber export_garden.py."""
import math, random
from mathutils import Vector
from stylekit import MeshBuilder
import cozykit as K
from cozykit import V, UP, TAU, polar, rx, ry, rz, at, plank, bit, stud, tube, turn, cyl, slab
from assets_garden import post, grass, cleat, FRONT, FRESH, DARK, OLD, RED, IRON, GREY, BRASS, ROPE, DEEP
import assets_tools as T
from assets_stone import chip_stone

STRAW = "PAL_ReedDry"
# Haus: Breite x0..x1, vorn yf, hinten yb, Boden zb, Traufe ze, First zr (Mitte xm); Nest rechts daran
X0, X1, YF, YB, ZB, ZE, ZR = -.70, .40, .02, .80, .50, 1.17, 1.60
XM = (X0 + X1) / 2
NX, NY0, NY1, NZ0, NZ1 = .80, .16, .64, .52, .84

def straw(mb, rng, lo, hi, n, L=(.10, .20), lift=.012, r=.0022):
    """Halme kreuz und quer, flach in einem Rechteck (lo, hi = (x, y)) auf der Hoehe lo[2]."""
    for _ in range(n):
        a = rng.uniform(0, TAU); l = rng.uniform(*L); d = polar(a) * l / 2; c = V((rng.uniform(lo[0], hi[0]), rng.uniform(lo[1], hi[1]), lo[2] + rng.uniform(.002, lift)))
        p = [c - d, c + UP * rng.uniform(0, .008), c + d + UP * rng.uniform(-.002, .010)]
        for q in p: q.x = min(max(q.x, lo[0]), hi[0]); q.y = min(max(q.y, lo[1]), hi[1])
        if (p[0] - p[2]).length > .03: tube(mb, p, r, STRAW, 3)

def shingles(mb, rng, top, u, L, y0, y1, side, rows, mats, lift=.014, w=(.075, .125)):
    """Schindelreihen auf einer Dachflaeche: top = First, u = Richtung abwaerts, L = Laenge, side = +-1 (Neigungssinn)."""
    ang = math.degrees(math.atan2(-u.z, u.x * side)); R = ry(side * ang); nrm = R @ UP; step = L / rows
    for i in range(rows):
        c = L - step * (i + .5) + step * .10; y = y0
        while y < y1 - 1e-4:
            q = min(rng.uniform(*w), y1 - y); q = y1 - y if y1 - y - q < .045 else q
            mb.box((step * 1.45, q - .004, .010), loc=top + u * (c + rng.uniform(-.006, .006)) + nrm * (lift + .008) + V((0, y + q / 2, 0)), mat=mats[rng.randrange(len(mats))], bevel=0.0, rot=R @ ry(side * 4)); y += q

def gable(x, top=ZR):
    """Oberkante der Giebelwand bei x."""
    return ZE + (top - ZE) * (1 - abs(x - XM) / ((X1 - X0) / 2))

def chicken_coop(name="SM_Furn_chicken_coop"):
    """Huehnerstall auf Pfosten: Bretterhaus mit Schindeldach, Schieber an der Schnur ueber dem Schlupfloch, Huehnerleiter mit Latten, Drahtfenster,
    rechts der offene Legekasten mit Stroh, darunter Futtertrog und Traenke im Schatten, Hufeisen am Giebel."""
    mb = MeshBuilder(); rng = random.Random(91); K.paint("#A34A34", "#EFE6CF"); W = (X1 - X0) / 2
    # Gestell
    for x in (X0 + .045, X1 - .045):
        for y in (YF + .045, YB - .045): post(mb, x, y, DEEP, ZB - .05, .085, OLD); chip_stone(mb, rng, (x + rng.choice((-.07, .07)), y - .05), (.12, .09, .15), cuts=4, ground=-.10, yaw=rng.uniform(0, 3), keep=(.72, .92))
    for y in (YF + .045, YB - .045): plank(mb, (X1 - X0 + .02, .055, .075), (XM, y, ZB - .055), OLD, rng, bevel=.004)
    for x, s in ((X0 + .045, 1), (X1 - .045, -1)): mb.beam((x, YB - .06, .17), (x, YB - .30, ZB - .08), .045, .035, mat=OLD, bevel=.003, up=(1, 0, 0))
    n = 8                                                                                                       # Bodenbretter quer
    for i in range(n): d = (YB - YF) / n; plank(mb, (X1 - X0 - .004, d - .004, .022), (XM, YF + d * (i + .5), ZB - .008), FRESH, rng, bevel=.002)
    straw(mb, rng, (X0 + .05, YF + .02, ZB + .004), (X1 - .05, YF + .42, 0), 34)
    # Waende: senkrechte Bretter, vorn mit Schlupfloch (drei Bretter breit)
    m = 11; w = (X1 - X0) / m; dz0, dz1 = ZB + .045, ZB + .455; hole = range(4, 7)
    for i in range(m):
        a, b = X0 + w * i + .0025, X0 + w * (i + 1) - .0025; lo = ZB - .015 - rng.uniform(0, .012); mat = "PAINT_A"
        def board(z0, z1a, z1b, y, zm=None):
            pts = [(a, z0), (b, z0), (b, z1b)] + ([(XM, zm)] if zm else []) + [(a, z1a)]; slab(mb, pts, .020, mat, at((0, y, 0), FRONT), .002)
        mid = gable(XM) - .012 if a < XM < b else None; za, zb_ = gable(a) - .012, gable(b) - .012
        if i in hole: board(lo, dz0, dz0, YF + .020); board(dz1, za, zb_, YF + .020, mid)
        else: board(lo, za, zb_, YF + .020, mid)
        board(lo, za, zb_, YB, mid)
        for z in (ZB + .02, ZE - .03):
            if not (i in hole and z < dz1 and z > dz0): stud(mb, ((a + b) / 2, YF, z), (0, -1, 0), .005, .002, GREY)
    k = 7; d = (YB - YF - .044) / k; wy0, wy1 = YF + .022 + d * 2, YF + .022 + d * 5; wz0, wz1 = ZB + .28, ZE - .12
    for i in range(k):
        y = YF + .022 + d * (i + .5); lo = ZB - .015 - rng.uniform(0, .012)
        for sx in (-1, 1):
            x = XM + sx * (W - .010); spans = [(lo, wz0), (wz1, ZE - .01)] if sx < 0 and 2 <= i < 5 else [(lo, ZE - .01)]
            for z0, z1 in spans: plank(mb, (.020, d - .005, z1 - z0), (x, y, (z0 + z1) / 2), "PAINT_A", rng, bevel=.002, wild=.3)
    for sx in (-1, 1):                                                                                          # Eckleisten und Ortgang
        for y, s in ((YF, -1), (YB, 1)):
            mb.box((.058, .016, ZE - ZB + .055), loc=(XM + sx * (W - .024), y + s * .008, (ZE + ZB) / 2 - .010), mat="PAINT_B", bevel=.003); mb.box((.016, .044, ZE - ZB + .055), loc=(XM + sx * (W + .008), y - s * .022, (ZE + ZB) / 2 - .010), mat="PAINT_B", bevel=.003)
    # Schlupfloch: Rahmen, hochgezogener Schieber an der Schnur ueber eine Rolle, Schwelle
    hx0, hx1 = X0 + w * 4, X0 + w * 7; hc = (hx0 + hx1) / 2
    for x in (hx0 - .018, hx1 + .018): mb.box((.044, .018, dz1 - dz0 + .33), loc=(x, YF - .009, (dz0 + dz1) / 2 + .155), mat="PAINT_B", bevel=.003)
    mb.box((hx1 - hx0 + .13, .022, .044), loc=(hc, YF - .011, dz1 + .335), mat="PAINT_B", bevel=.003); mb.box((hx1 - hx0 + .10, .050, .026), loc=(hc, YF - .020, dz0 - .010), mat=OLD, bevel=.003)
    sz = dz1 + .145
    for i in range(3): plank(mb, (.104, .012, .28), (hc + (i - 1) * .1085 * .97, YF - .010, sz), FRESH, rng, bevel=.002)
    for z in (-.095, .095): plank(mb, (.300, .010, .030), (hc, YF - .021, sz + z), OLD, None, bevel=.002); [stud(mb, (hc + x, YF - .026, sz + z), (0, -1, 0), .005, .003, IRON) for x in (-.11, 0, .11)]
    ring = V((hc, YF - .030, sz + .095)); K.ring(mb, [(.008, 0), (.014, 0), (.014, .005), (.008, .005)], BRASS, at((hc, YF - .026, sz + .095), FRONT), 10)
    pul = V((hc, YF - .040, ZR - .165)); cyl(mb, pul + V((-.010, 0, 0)), pul + V((.010, 0, 0)), .020, None, BRASS, 12); mb.box((.030, .040, .030), loc=(hc, YF - .018, ZR - .150), mat=IRON, bevel=.002)
    tube(mb, [ring + V((0, -.004, .010)), pul + V((0, -.021, -.002)), pul + V((.006, -.006, .021)), V((hx1 + .110, YF - .030, ZE - .02)), V((hx1 + .125, YF - .034, ZB + .36))], .0035, ROPE, 5); cleat(mb, at((hx1 + .125, YF, ZB + .33)), .8)
    tube(mb, [V((hx1 + .125 + sx * .016, YF - .038, ZB + .33 + z)) for sx, z in ((0, .04), (1, .0), (0, -.05), (-1, 0), (0, .045), (.8, -.10), (.2, -.17))], .0035, ROPE, 5)
    # Zierblende, Loch im Giebel mit Rahmen und Hufeisen
    for s in (-1, 1):
        ang = math.degrees(math.atan2(ZR - ZE, W)); R = ry(s * ang); u = R @ V((s, 0, 0)); nrm = R @ UP; L = W / math.cos(math.radians(ang)) + .16; top = V((XM, 0, ZR + .012))
        for y0, y1 in ((-.13, .16), (.165, .48), (.485, .90)): plank(mb, (L, y1 - y0 - .004, .018), top + u * L / 2 + nrm * .009 + V((0, (y0 + y1) / 2, 0)), OLD, rng, rot=R, bevel=.002)
        shingles(mb, rng, top + nrm * .010, u, L + .015, -.140, .905, s, 7, ("PAL_Shingle", "PAL_Shingle", RED, "PAL_ShingleGreen"))
        for y in (-.146, .894): mb.box((L + .01, .020, .062), loc=top + u * (L / 2) + nrm * -.018 + V((0, y + .008, 0)), mat="PAINT_B", bevel=.003, rot=R)
        for y in (.06, .30, .54, .76): q = top + u * (W / math.cos(math.radians(ang)) + .06) - nrm * .022; mb.box((.13, .032, .040), loc=q + V((0, y, 0)), mat=DARK, bevel=.003, rot=R)
    mb.box((.075, 1.070, .016), loc=(XM - .030, .380, ZR + .050), mat=DARK, bevel=.003, rot=ry(-34)); mb.box((.075, 1.070, .016), loc=(XM + .030, .380, ZR + .050), mat=DARK, bevel=.003, rot=ry(34))
    for x, y, r in ((-.42, .20, .05), (-.52, .62, .06), (.02, .70, .05), (.16, .05, .045), (-.60, .02, .04)): z = gable(x) + .055; K.moss(mb, rng, (x, y, z), r, .35)
    # Drahtfenster links
    M = at((XM - W, (wy0 + wy1) / 2, (wz0 + wz1) / 2), rz(-90)); fw, fh = wy1 - wy0, wz1 - wz0
    for z in (-fh / 2 - .012, fh / 2 + .012): K.bit_m(mb, (fw + .09, .020, .036), M @ at((0, -.010, z)), "PAINT_B")
    for x in (-fw / 2 - .012, fw / 2 + .012): K.bit_m(mb, (.036, .020, fh - .012), M @ at((x, -.010, 0)), "PAINT_B")
    for i in range(1, 9): x = -fw / 2 + fw * i / 9; cyl(mb, M @ V((x, -.001, -fh / 2)), M @ V((x, -.001, fh / 2)), .0016, None, GREY, 4)
    for i in range(1, 8): z = -fh / 2 + fh * i / 8; cyl(mb, M @ V((-fw / 2, -.003, z)), M @ V((fw / 2, -.003, z)), .0016, None, GREY, 4)
    # Sitzstange innen (durch Draht und Schlupfloch zu sehen)
    cyl(mb, (X0 + .03, .52, ZB + .30), (X1 - .03, .52, ZB + .30), .017, None, "PAL_Bark", 8)
    # Legekasten rechts, vorn offen mit niedriger Leiste; Deckel als Pultdach mit Baendern
    for i in range(3): d = (NY1 - NY0) / 3; plank(mb, (NX - X1 - .004, d - .004, .020), ((NX + X1) / 2, NY0 + d * (i + .5), NZ0), FRESH, rng, bevel=.002)
    for i in range(4): d = (NY1 - NY0) / 4; h = .245; plank(mb, (.018, d - .004, h), (NX - .009, NY0 + d * (i + .5), NZ0 + .010 + h / 2), "PAINT_A", rng, bevel=.002, wild=.3)
    slab(mb, [(X1 + .002, NZ0 + .01), (NX - .020, NZ0 + .01), (NX - .020, NZ0 + .255), (X1 + .002, NZ1 - .01)], .018, "PAINT_A", at((0, NY1, 0), FRONT), .002)
    plank(mb, (NX - X1 - .002, .020, .075), ((NX + X1) / 2, NY0 + .010, NZ0 + .045), "PAINT_B", rng, bevel=.003)
    for x in (X1 + .020, NX - .018): mb.box((.036, .022, .24 if x > .6 else .29), loc=(x, NY0 + .009, NZ0 + (.13 if x > .6 else .155)), mat="PAINT_B", bevel=.003)
    a = math.degrees(math.atan2(NZ1 - NZ0 - .265, NX - X1)); R = ry(a); u = R @ V((1, 0, 0)); L = (NX - X1) / math.cos(math.radians(a)) + .04; o = V((X1 + .010, 0, NZ1 + .012))
    for i in range(4): d = (NY1 - NY0 + .10) / 4; plank(mb, (L, d - .004, .018), o + u * L / 2 + V((0, NY0 - .05 + d * (i + .5), 0)), OLD, rng, rot=R, bevel=.002)
    for y in (NY0 + .02, NY1 - .02): plank(mb, (L * .86, .036, .014), o + u * L * .48 + V((0, y, 0)) + R @ V((0, 0, .016)), DARK, None, rot=R, bevel=.002); K.bit_m(mb, (.11, .022, .004), at(o + u * .06 + V((0, y, 0)) + R @ V((0, 0, .025)), R), IRON)
    mb.beam((X1 + .01, NY1 - .06, ZB - .10), (NX - .06, NY1 - .06, NZ0 - .012), .034, .030, mat=OLD, bevel=.003, up=(0, 1, 0)); mb.beam((X1 + .01, NY0 + .06, ZB - .10), (NX - .06, NY0 + .06, NZ0 - .012), .034, .030, mat=OLD, bevel=.003, up=(0, 1, 0))
    turn(mb, [(.180, NZ0 + .012), (.178, NZ0 + .050), (.140, NZ0 + .066), (.080, NZ0 + .046), (0, NZ0 + .040)], STRAW, at((.592, .385, 0)), 16, wob=.10, rng=rng, squash=(.95, 1.10))
    for _ in range(46):                                                                                         # Halme rund ums Nest
        a = rng.uniform(0, TAU); r = rng.uniform(.10, .16); c = V((.592 + r * math.cos(a) * .95, .385 + r * math.sin(a) * 1.05, NZ0 + .062 + rng.uniform(-.004, .012))); d = polar(a + 1.57 + rng.uniform(-.5, .5)) * rng.uniform(.04, .075)
        tube(mb, [c - d, c + UP * .006, c + d + UP * rng.uniform(-.012, .006)], .0022, STRAW, 3)
    for k in range(9): x = .43 + .036 * k + rng.uniform(-.01, .01); y = NY0; tube(mb, [V((x, y + .05, NZ0 + .07)), V((x + .005, y + .010, NZ0 + .090)), V((x + rng.uniform(-.02, .02), y - .014, NZ0 + .070 - rng.uniform(0, .045)))], .0022, STRAW, 3)
    # Huehnerleiter
    p0, p1 = V((hc, -.84, .015)), V((hc, YF - .012, dz0 - .030)); D = (p1 - p0); el = math.degrees(math.atan2(D.z, D.y)); R = rx(el); LL = D.length
    for x in (-.075, .075): plank(mb, (.146, LL, .024), (p0 + p1) / 2 + V((x, 0, 0)), OLD if x < 0 else FRESH, rng, rot=R, bevel=.003)
    for i in range(8): plank(mb, (.285 + rng.uniform(-.02, .02), .030, .018), p0 + D * ((i + .6) / 8.2) + R @ V((0, 0, .021)), DARK, rng, rot=R @ rz(rng.uniform(-2.5, 2.5)), bevel=.003)
    # Unter dem Haus: Futtertrog mit Koernern, Traenke; Hufeisen am Giebel
    M = at((-.44, .36, 0), rz(8))
    for s in (-1, 1): K.bit_m(mb, (.36, .014, .070), M @ at((0, s * .048, .048), rx(s * -24)), OLD); K.bit_m(mb, (.016, .150, .100), M @ at((s * .186, 0, .050)), OLD)
    K.bit_m(mb, (.36, .070, .012), M @ at((0, 0, .018)), OLD); K.bit_m(mb, (.350, .082, .030), M @ at((0, 0, .040)), "PAL_Batter")
    turn(mb, [(0, 0), (.115, 0), (.120, .006), (.120, .034), (.112, .036), (.108, .020), (.075, .020), (.075, .185), (.066, .205), (.022, .222), (0, .224)], GREY, at((.10, .40, 0)), 18); K.ring(mb, [(.107, .024), (.076, .024), (.076, .029), (.107, .029)], "PAL_LensBlue", at((.10, .40, 0)), 18)
    tube(mb, [V((.10 + x, .40, z)) for x, z in ((-.030, .216), (-.022, .246), (.022, .246), (.030, .216))], .004, IRON, 5)
    hs = [(math.cos(a) * .050 * (1 if math.sin(a) > -.2 else .86), math.sin(a) * .056) for a in [math.radians(-62 + 304 * i / 14) for i in range(15)]]
    tube(mb, [V((XM - .31, YF - .008, 1.215)) + V((x, 0, z)) for x, z in hs], .0085, IRON, 5, flat=.55, side=V((0, 1, 0)))
    for k in range(26): a = rng.uniform(0, TAU); q = V((rng.uniform(-.55, .15), rng.uniform(-.75, -.05), .002)); mb.box((.012, .007, .005), loc=q, mat="PAL_Batter", bevel=0.0, rot=rz(math.degrees(a))) if abs(q.x - hc) > .19 else None
    for x, y in ((X0 - .02, YF - .01), (X1 + .03, YF + .02), (X0 - .01, YB + .02), (X1 + .02, YB), (-.36, YB + .02), (.05, YB + .03), (X0 - .03, .40), (-.36, -.70), (.08, -.74)): grass(mb, rng, (x, y, 0), 5, .15, .10)
    for x, y, c in ((X0 - .05, .20, 0), (X1 + .08, .72, 2), (.14, -.50, 1)): grass(mb, rng, (x, y, 0), 3, .22, .16, "PAL_Bloom", c, .45, (.75, 1.1))
    return mb.build_object(name)

EGG = [(0, 0), (.0105, .0012), (.0175, .0065), (.0212, .0150), (.0215, .0235), (.0190, .0335), (.0140, .0430), (.0075, .0495), (0, .0520)]
def _egg(mb, M, s=1.0, mat="PAL_Skin", segs=12): T.turn(mb, [(r * s, z * s) for r, z in EGG], mat, segs, M, sharp=80)

def egg(name="SM_Prop_Egg"):
    """Ein Huehnerei, liegend (Laengsachse nach +X)."""
    mb = MeshBuilder(); _egg(mb, at((-.026, 0, .0212), ry(90)), 1.0, "PAL_Skin", 16); return T.done(mb, name)

def item_eggs(name="SM_Item_Eggs"):
    """Weidenkorb mit Stroh und sechs Eiern in drei Toenen."""
    mb = MeshBuilder(); z0 = T._basket(mb); rng = random.Random(23)
    turn(mb, [(.0690, z0), (.0800, .046), (.055, .052), (0, .052)], STRAW, None, 14)
    for _ in range(40):
        a = rng.uniform(0, TAU); r = rng.uniform(.045, .078); c = V((r * math.cos(a), r * math.sin(a), .055 + rng.uniform(0, .008))); d = polar(a + 1.57 + rng.uniform(-.7, .7)) * rng.uniform(.018, .034); tube(mb, [c - d, c + UP * .005, c + d], .0013, STRAW, 3)
    tone = ("PAL_Skin", "PAL_FlowerWhite", "PAL_Cork")
    for i, (x, y, z, yaw, tilt) in enumerate(((-.036, .026, .064, 20, 82), (.030, .034, .064, 130, 80), (.044, -.020, .066, 250, 84), (-.004, -.044, .064, 300, 80), (-.046, -.022, .065, 190, 86), (0, .000, .080, 60, 62)) ):
        R = rz(yaw) @ ry(tilt); _egg(mb, at(V((x, y, z)) - R @ V((0, 0, .024)), R), .92, tone[i % 3], 18)
    return T.done(mb, name)

def item_fried_eggs(name="SM_Item_FriedEggs"):
    """Gusseiserne Pfanne mit drei Spiegeleiern, Speckstreifen und Schnittlauch."""
    mb = MeshBuilder(); dk = "PAL_MetalDark"; rng = random.Random(29); N = 26
    T.skin(mb, [[(r * math.cos(TAU * i / N), r * math.sin(TAU * i / N), z) for i in range(N)] for r, z in ((.086, 0), (.091, .002), (.108, .036), (.1115, .0385), (.1110, .0415), (.1045, .0415), (.1010, .036), (.0885, .0085))], dk, 50)
    n = [(.100, .0125, .0055), (.120, .0100, .0050), (.160, .0105, .0052), (.205, .0135, .0055), (.232, .0160, .0052), (.246, .0120, .0045)]
    T.skin(mb, [T.oval((x, 0, .0335 + (x - .10) * .035), (0, 1, 0), (0, 0, 1), a, b, 12, 3) for x, a, b in T.spline(n, 2)], dk, 45)
    turn(mb, [(.0875, .0078), (.0875, .0092), (0, .0098)], "PAL_Crust", None, 18)
    for k, (x, y, R) in enumerate(((-.034, .030, .044), (.040, .024, .042), (-.004, -.044, .045))):
        ph = rng.uniform(0, 6); f = [1 + .13 * math.sin(3 * a + ph) + .07 * math.sin(5 * a + 2 * ph) for a in [TAU * i / 20 for i in range(20)]]; z = .0100 + .0012 * k
        ring = lambda q, h: [V((x + R * q * f[i] * math.cos(TAU * i / 20), y + R * q * f[i] * math.sin(TAU * i / 20), z + h + (.0010 * math.sin(4 * TAU * i / 20) if q > .9 else 0))) for i in range(20)]
        T.skin(mb, [ring(.96, 0), ring(1.0, .0014), ring(.90, .0030), ring(.55, .0042), [V((x, y, z + .0046))]], lambda j, i: "PAL_Crust" if j < 2 else "PAL_FlowerWhite", 60)
        T.ball(mb, .0165, (x + .003, y - .002, z + .0050), "PAL_FlowerYellow", 14, 8, (1, 1, .62), sharp=80)
        for _ in range(6): a = rng.uniform(0, TAU); q = V((x, y, z + .0052)) + polar(a) * R * rng.uniform(.52, .80); cyl(mb, q, q + polar(rng.uniform(0, 6)) * .006 + UP * .0004, .0012, None, "PAL_Leaf", 5)
    for s, (x, y, yaw) in enumerate(((.058, -.036, 62), (-.066, -.024, 100))):                                    # Speck: gewellte Streifen
        M = at((x, y, .0125), rz(yaw)); K.sheet(mb, lambda u, v, M=M, s=s: M @ V(((u - .5) * .070, (v - .5) * .019, .0042 * math.sin(u * 17 + s) + .004)), 14, 3, .0022, "PAL_WoolRed", stripe=lambda i, j: "PAL_WoolRed" if j != 1 else "PAL_FurCream")
    return T.done(mb, name)

ALL = [chicken_coop, egg, item_eggs, item_fried_eggs]
