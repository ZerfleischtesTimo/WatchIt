"""Kleinzeug zum Hinstellen auf Tisch, Kommode und Fussboden: SM_Furn_<id>, Verzeichnis SMALL = {id: Funktion}. Regeln wie assets_home.py: Groesse aus SIZE
(Breite X, Tiefe Y, Hoehe Z), Pivot Boden-Mitte, Front -Y. Ein Stueck ist immer eine kleine Szene aus mehreren echten Dingen, nie ein einzelner Koerper."""
import math, random
from stylekit import MeshBuilder
import cozykit as K
import assets_furn as F
import assets_home as H
from cozykit import V, UP, TAU, polar, rx, ry, rz, at, plank, bit, tube, turn, cyl, sheet, slab, spline

FRESH, DARK, OLD, RED = "PAL_WoodFresh", "PAL_WoodDark", "PAL_WoodWeathered", "PAL_WoodRed"
IRON, GREY, BRASS = "PAL_MetalDark", "PAL_MetalGrey", "PAL_Brass"
SIZE = {"vase_flowers": (.28, .28, .36), "bread_board": (.46, .28, .13), "coffee_set": (.42, .25, .21), "fruit_bowl": (.28, .28, .14), "book_stack": (.30, .26, .155),
        "candle_group": (.26, .22, .16), "table_radio": (.30, .18, .24), "globe_desk": (.22, .22, .27), "place_setting": (.44, .28, .082), "fern_bowl": (.36, .36, .26), "wash_set": (.66, .30, .255)}


def _fit(ob, fid, tol=.14):
    """Bounding-Box genau auf den Soll-Quader. Kleine Dinge duerfen etwas mehr gestreckt werden als Moebel, sonst meldet der Export den Fehler."""
    vs = ob.data.vertices; w, d, h = SIZE[fid]
    for i, (a, b) in enumerate(((-w / 2, w / 2), (-d / 2, d / 2), (0.0, h))):
        mn, mx = min(v.co[i] for v in vs), max(v.co[i] for v in vs); k = (b - a) / (mx - mn)
        assert 1 - tol < k < 1 + tol, f"{ob.name}: Achse {'xyz'[i]} ist {mn:.3f}..{mx:.3f} statt {a:.3f}..{b:.3f}"
        for v in vs: v.co[i] = a + (v.co[i] - mn) * k
    return ob


def _doily(mb, r, mat="PAL_WoolCream", n=32, z=.0):
    """Gehaekeltes Deckchen mit Bogenrand."""
    slab(mb, [(math.cos(a) * q, math.sin(a) * q) for a, q in [(TAU * k / n, r if k % 2 else r * .93) for k in range(n)]], .003, mat, at((0, 0, z)))
    turn(mb, [(r * .70, .0015), (r * .70, .0042), (r * .64, .0042), (r * .64, .0015)], "PAL_WoolBlue" if mat == "PAL_WoolCream" else "PAL_WoolCream", at((0, 0, z)), 24)


def _apple(mb, c, m, a=0.0, s=1.0):
    c = V(c); turn(mb, [(0, -.029 * s), (.020 * s, -.028 * s), (.034 * s, -.002 * s), (.022 * s, .026 * s), (0, .019 * s)], m, at(c, rx(12) @ ry(a)), 11, sharp=None)
    tube(mb, [c + UP * .016 * s, c + V((.004, 0, .040 * s))], .0018, DARK, 4)


def vase_flowers(name="SM_Furn_vase_flowers"):
    """Emailkrug mit Wiesenblumen auf einem Deckchen, zwei Blueten sind abgefallen."""
    mb = MeshBuilder(); rng = random.Random(201); _doily(mb, .118)
    H.jug(mb, (0, 0, .003), .062, .165, "PAL_EnamelBlue", "PAL_Enamel", 205, 16)
    H.bunch(mb, rng, (0, 0, .135), .205, 17, .115, ("PAL_FlowerWhite", "PAL_FlowerYellow", "PAL_SignalRed", "PAL_FlowerWhite", "PAL_FlowerViolet"))
    H.blossom(mb, (.080, -.062, .004), (0, .1, 1), .020, "PAL_FlowerWhite"); H.blossom(mb, (-.050, -.092, .004), (.1, 0, 1), .017, "PAL_FlowerYellow", "PAL_WoodDark")
    return _fit(mb.build_object(name), "vase_flowers", .20)


def bread_board(name="SM_Furn_bread_board"):
    """Brotzeit: angeschnittener Laib, Kaeseecke mit Loechern, Messer und Krumen auf einem Brett mit Griff und Schnur."""
    mb = MeshBuilder(); rng = random.Random(202)
    pts = [(-.155, -.125), (.20, -.13), (.215, -.115), (.215, .115), (.20, .13), (-.155, .125), (-.170, .045), (-.205, .034), (-.232, .020), (-.232, -.020), (-.205, -.034), (-.170, -.045)]
    slab(mb, pts, .020, DARK, None, .004); turn(mb, [(.010, .0202), (.010, .0212), (0, .0212)], IRON, at((-.212, 0, 0)), 8)
    H.loaf(mb, at((-.055, .040, .020), rz(5)), .20, .125, .100); H.slice_(mb, at((.085, .048, .0204), rz(82)), .11, .085, .013); H.slice_(mb, at((.098, .010, .034), rz(70) @ rx(6)), .11, .085, .013)
    M = at((.145, -.062, .020), rz(24)); slab(mb, [(-.060, -.030), (.055, -.030), (.055, .030)], .052, "PAL_FlowerYellow", M, .002)               # Kaeseecke
    for x, z, r in ((-.010, .030, .007), (.022, .014, .009), (.036, .037, .006)): turn(mb, [(r, 0), (r * .7, .0008), (0, .0008)], "PAL_WoolOchre", M @ at((x, -.0301, z), rx(90)), 9)
    H.knife(mb, at((-.045, -.080, .0202), rz(-84)), .23, RED, .020)
    for k in range(11): a = 2.4 * k; mb.lump(.0034 + .001 * (k % 2), (1, 1, .8), V((.055 + .035 * math.cos(a), -.020 + .035 * math.sin(a * 1.3), .0215)), "PAL_Crust", 0, .2, rng)
    return _fit(mb.build_object(name), "bread_board")


def coffee_set(name="SM_Furn_coffee_set"):
    """Kaffeekanne aus Email auf einem Holzuntersetzer, zwei Tassen, Zuckerdose mit Loeffel."""
    mb = MeshBuilder(); rng = random.Random(203)
    turn(mb, [(0, 0), (.088, 0), (.090, .003), (.090, .012), (.086, .015), (0, .015)], "PAL_WoodEnd", at((-.095, .035, 0)), 20); turn(mb, [(.090, .002), (.0925, .004), (.0925, .011), (.090, .013)], "PAL_Bark", at((-.095, .035, 0)), 20, wob=.02, rng=rng)
    K.kettle(mb, (-.095, .035, .015), 188, "PAL_EnamelRed", .92)
    H.mug(mb, (.055, -.075, 0), "PAL_Enamel", "PAL_EnamelRed", -35, segs=18); H.mug(mb, (.155, -.030, 0), "PAL_Enamel", "PAL_EnamelBlue", 40, segs=18)
    turn(mb, [(0, 0), (.030, 0), (.040, .014), (.041, .038), (.034, .046), (.036, .049), (.032, .050), (.030, .044), (0, .043)], "PAL_Enamel", at((.085, .080, 0)), 14)                     # Zuckerdose
    for k in range(5): a = 2.4 * k; bit(mb, (.013, .013, .012), (.085 + .013 * math.cos(a), .080 + .013 * math.sin(a), .047 + .002 * (k % 2)), "PAL_Paper", rz(a * 40))
    tube(mb, [(.095, .075, .046), (.118, .062, .072), (.128, .056, .083)], [.0032, .0022, .0036], "PAL_Steel", 5, flat=.5)
    return _fit(mb.build_object(name), "coffee_set")


def fruit_bowl(name="SM_Furn_fruit_bowl"):
    """Gedrechselte Holzschale mit Aepfeln und einem Zweig Heidelbeeren."""
    mb = MeshBuilder(); rng = random.Random(204)
    turn(mb, [(0, 0), (.066, 0), (.070, .009), (.112, .044), (.135, .070), (.136, .076), (.128, .076), (.104, .046), (.060, .018), (0, .016)], RED, None, 24)
    turn(mb, [(.1225, .0535), (.1265, .0585), (.1265, .0610), (.1235, .0600)], "PAL_WoodDark", None, 24)
    for x, y, z, m, a in ((-.052, -.036, .056, "PAL_SignalRed", 10), (.050, -.036, .056, "PAL_LeafBirch", 60), (.064, .034, .060, "PAL_MushroomCap", 120), (-.004, .062, .057, "PAL_SignalRed", 200), (-.066, .032, .060, "PAL_LeafBirch", 260), (-.004, .006, .098, "PAL_MushroomCap", 30)): _apple(mb, (x, y, z), m, a, 1.08)
    for k in range(9): a = -1.9 + .16 * k; mb.lump(.0085, (1, 1, .95), V((.100 * math.cos(a) * (1 - .10 * (k % 2)), .100 * math.sin(a), .072 + .006 * (k % 3))), "PAL_BerryBlue", 1, .05, rng)
    return _fit(mb.build_object(name), "fruit_bowl", .2)


def book_stack(name="SM_Furn_book_stack"):
    """Lesestapel: vier Buecher, obenauf ein aufgeschlagenes Heft unter der Brille, daneben Tasse und Bleistift."""
    mb = MeshBuilder()
    z = H.pile(mb, (-.035, .015, 0), [(.036, "PAL_WoolGreen", 3), (.028, "PAL_WoolRed", -6), (.033, "PAL_Leather", 5), (.024, "PAL_WoolBlue", -13), (.026, "PAL_WoodRed", 9)], .145, .200)
    M = at((-.035, .012, z + .001), rz(8))
    for s in (-1, 1):                                                                                                                                                 # Brille
        tube(mb, [M @ V((s * .026 + math.cos(a) * .019, math.sin(a) * .016 - .02, .003)) for a in [TAU * k / 12 for k in range(12)]], .0018, BRASS, 5, closed=True)
        slab(mb, [(s * .026 + math.cos(TAU * k / 12) * .0175, math.sin(TAU * k / 12) * .0145 - .02) for k in range(12)], .0008, "PAL_Glass", M @ at((0, 0, .0026)))
        tube(mb, [M @ V(p) for p in ((s * .045, -.020, .003), (s * .047, .020, .0045), (s * .040, .055, .003), (s * .036, .062, .002))], .0015, BRASS, 4)
    tube(mb, [M @ V((-.007, -.018, .003)), M @ V((0, -.014, .005)), M @ V((.007, -.018, .003))], .0016, BRASS, 5)
    H.mug(mb, (.105, -.060, 0), "PAL_EnamelBlue", "PAL_Enamel", 20, segs=18); K.pencil(mb, (-.030, -.117, 0), 8, .16)
    tube(mb, spline([(-.030, -.085, .052), (-.028, -.104, .046), (-.026, -.108, .020), (-.022, -.112, .006)], 3), .0022, "PAL_WoolRed", 4, flat=.4, side=(1, 0, 0))                         # Lesezeichen
    return _fit(mb.build_object(name), "book_stack", .25)


def candle_group(name="SM_Furn_candle_group"):
    """Drei Kerzen, verschieden weit heruntergebrannt, auf einer Schieferplatte mit Zapfen und Streichhoelzern."""
    mb = MeshBuilder(); rng = random.Random(206)
    P = [(-.120, -.070), (-.075, -.102), (.040, -.096), (.112, -.078), (.124, .010), (.095, .088), (.010, .102), (-.090, .090), (-.126, .025)]; slab(mb, P, .011, "PAL_RockDark", None, .003)
    slab(mb, [(x * .93, y * .91) for x, y in P], .002, "PAL_Rock", at((0, 0, .0105)))
    for x, y, r, h in ((-.050, .035, .024, .110), (.018, .045, .021, .072), (-.012, -.020, .027, .048)): K.candle(mb, (x, y, .0120), r, h, None)
    F.pine_cone(mb, None, .60, at((.078, .012, .026), rz(40) @ rx(86))); K.matchbox(mb, (.045, -.062, .0125), 14)
    q0 = V((-.100, -.060, .015)); q1 = V((-.040, -.048, .019)); tube(mb, [q0, q1], [.0022, .0014], DARK, 5)                                                       # Tannenzweig
    for k in range(9):
        for e in (-1, 1): c = q0.lerp(q1, .12 + .10 * k); tube(mb, [c, c + V((.012, e * .015, .004))], [.0016, .0008], "PAL_PinNeedle", 4)
    return _fit(mb.build_object(name), "candle_group", .2)


def table_radio(name="SM_Furn_table_radio"):
    """Kofferradio aus Holz auf einem gestickten Deckchen, Antenne schraeg ausgezogen."""
    mb = MeshBuilder(); slab(mb, [(-.140, -.085), (.140, -.085), (.140, .085), (-.140, .085)], .003, "PAL_WoolCream"); bit(mb, (.284, .010, .0012), (0, -.070, .0035), "PAL_WoolRed"); bit(mb, (.284, .010, .0012), (0, .070, .0035), "PAL_WoolRed")
    H.small_radio(mb, (0, .004, .003), .25, .150, .110)
    a, b = V((.095, .045, .160)), V((.140, .050, .236)); turn(mb, [(.007, 0), (.006, .006), (0, .008)], IRON, at((.095, .045, .158)), 8); cyl(mb, a, a.lerp(b, .5), .0024, None, "PAL_Steel", 6); cyl(mb, a.lerp(b, .5), b, .0015, None, "PAL_Steel", 6); K.ball(mb, b, .0032, "PAL_Steel", 6, 4)
    return _fit(mb.build_object(name), "table_radio")


def globe_desk(name="SM_Furn_globe_desk"):
    """Tischglobus auf gedrechseltem Fuss, daneben ein Kompass."""
    mb = MeshBuilder(); H.globe(mb, (-.010, .020, 0), .088, 30, 20)
    M = at((.070, -.082, 0)); turn(mb, [(0, 0), (.022, 0), (.025, .003), (.025, .011), (.022, .013), (.0205, .0115, "PAL_Paper"), (0, .0115)], BRASS, M, 16)
    slab(mb, [(-.0025, 0), (0, -.015), (.0025, 0)], .001, IRON, M @ at((0, 0, .012), rz(35))); slab(mb, [(-.0025, 0), (.0025, 0), (0, .015)], .001, "PAL_SignalRed", M @ at((0, 0, .012), rz(35)))
    tube(mb, [M @ V((0, .025 + .008 + math.sin(q) * .008, .006 + math.cos(q) * .002)) + V((math.cos(q) * .008, 0, 0)) for q in [TAU * k / 9 for k in range(9)]], .0018, BRASS, 4, closed=True)
    return _fit(mb.build_object(name), "globe_desk", .2)


def place_setting(name="SM_Furn_place_setting"):
    """Gedeck: gewebtes Set, Emailteller mit Suppenschale, Besteck, Serviette und Tasse."""
    mb = MeshBuilder(); w, d = .215, .138
    sheet(mb, lambda u, v: ((u - .5) * 2 * w, (v - .5) * 2 * d, .0022 + .0006 * math.sin(u * 40) * math.sin(v * 31)), 16, 8, .004, "PAL_WoolOchre", lambda i, j: "PAL_WoolRed" if i in (1, 14) else "PAL_WoolCream" if i in (2, 13) else None)
    c = (-.022, 0, .0046); H.plate(mb, c, .108, "PAL_Enamel", "PAL_EnamelBlue", segs=22)
    turn(mb, [(0, .006), (.034, .006), (.040, .012), (.064, .034), (.071, .048), (.072, .050, "PAL_EnamelBlue"), (.070, .052), (.066, .050), (.058, .036, "PAL_Enamel"), (.057, .035, "PAL_MushroomCap"), (0, .036)], "PAL_Enamel", at(c), 20)     # Suppe
    for k in range(6): q = 2.4 * k; bit(mb, (.010, .008, .005), (c[0] + .032 * math.cos(q) * (.5 + .1 * k), .032 * math.sin(q) * (.5 + .1 * k), c[2] + .0372), ("PAL_WoolOchre", "PAL_Leaf")[k % 2], rz(q * 50))
    H.fork(mb, at((-.160, 0, .0050), rz(3))); H.knife(mb, at((.105, -.012, .0050), rz(-2)), .19, DARK, .015)
    sheet(mb, lambda u, v: (-.190 + (u - .5) * .034, (v - .5) * .16, .0072 + .0016 * math.sin(u * 5 + v * 4)), 3, 5, .004, "PAL_WoolBlue", lambda i, j: "PAL_WoolCream" if j in (0, 4) else None)
    H.mug(mb, (.160, .070, .0046), "PAL_Enamel", "PAL_EnamelBlue", -30, segs=18)
    return _fit(mb.build_object(name), "place_setting", .2)


def fern_bowl(name="SM_Furn_fern_bowl"):
    """Waldgarten in der Tonschale: Farn, Moospolster, ein Stein und zwei Pilze."""
    mb = MeshBuilder(); rng = random.Random(210)
    turn(mb, [(0, 0), (.075, 0), (.080, .006), (.112, .062), (.120, .066), (.121, .082), (.113, .085), (.106, .078), (.104, .070, "PAL_Dirt"), (0, .074)], "PAL_Terracotta", None, 24)
    for x, y, r in ((.045, -.045, .038), (-.055, -.030, .032), (.000, -.070, .026), (.070, .030, .028)): K.moss(mb, rng, V((x, y, .073)), r)
    mb.lump(.030, (1.2, .9, .8), V((-.030, .055, .082)), "PAL_Rock", 1, .22, rng)
    K.frond_plant(mb, rng, V((.005, .012, .074)), 13, .260, .085, "PAL_FernFrond", (.70, 1.30), .45)
    for x, y, s in ((.050, -.052, 1.0), (.074, -.036, .7)):
        M = at((x, y, .088)); turn(mb, [(.0055 * s, 0), (.0045 * s, .024 * s)], "PAL_WoolCream", M, 7); turn(mb, [(.005 * s, .020 * s), (.018 * s, .022 * s), (.015 * s, .032 * s), (0, .038 * s)], "PAL_MushroomCap", M, 10, sharp=None)
    return _fit(mb.build_object(name), "fern_bowl", .35)


def wash_set(name="SM_Furn_wash_set"):
    """Waschgeschirr: Emailschuessel und bauchiger Krug mit Punkten auf dem Deckchen, Seife in der Schale, gefaltete Handtuecher, Buerste."""
    mb = MeshBuilder(); c = V((-.150, -.010, 0)); n = 36
    slab(mb, [(math.cos(a) * r * 1.06, math.sin(a) * r * .90) for k in range(n) for a, r in [(TAU * k / n, .168 if k % 2 else .158)]], .003, "PAL_WoolCream", at(c))
    turn(mb, [(0, .003), (.072, .003), (.075, .012), (.105, .034), (.135, .070), (.145, .086), (.150, .090, "PAL_EnamelBlue"), (.149, .095), (.141, .094), (.130, .074, "PAL_Enamel"), (.118, .057), (.117, .056, "PAL_EnamelBlue"), (0, .056)], "PAL_Enamel", at(c), 28)
    H.jug(mb, (.110, .055, 0), .078, .245, "PAL_Enamel", "PAL_EnamelBlue", -145, 20)
    for k in range(3): M = at((.110, .055, .079), rz((k - 1) * 34)); slab(mb, H.ell(0, 0, .013, .013, 0, 10), .002, "PAL_WoolRed" if k == 1 else "PAL_EnamelBlue", M @ at((0, -.0762, 0), H.FRONT))
    H.fold(mb, at((.262, .045, 0), rz(-6)), .125, .190, .026, ("PAL_WoolCream", "PAL_WoolRed", "PAL_WoolCream"), 3)
    turn(mb, [(0, 0), (.030, 0), (.044, .010), (.042, .013), (.028, .005), (0, .005)], "PAL_EnamelGreen", at((.075, -.105, 0)), 16); K.softbox(mb, (.050, .032, .018), "PAL_Wax", at((.075, -.105, .014), rz(14)), .007, 2)
    M = at((.190, -.115, 0), rz(-12)); slab(mb, H.ell(0, 0, .045, .024, 0, 14), .012, RED, M @ at((0, 0, .014)), .003); slab(mb, [(.035, -.008), (.115, -.006), (.122, 0), (.115, .006), (.035, .008)], .011, RED, M @ at((0, 0, .0145)), .002)
    for y in (-.012, 0, .012): K.bit_m(mb, (.066, .006, .015), M @ at((0, y, .0075)), "PAL_WoodCharred")
    return _fit(mb.build_object(name), "wash_set", .2)


SMALL = {"wash_set": wash_set, "vase_flowers": vase_flowers, "bread_board": bread_board, "coffee_set": coffee_set, "fruit_bowl": fruit_bowl, "book_stack": book_stack, "candle_group": candle_group,
         "table_radio": table_radio, "globe_desk": globe_desk, "place_setting": place_setting, "fern_bowl": fern_bowl}
