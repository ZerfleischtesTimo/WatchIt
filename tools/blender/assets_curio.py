"""Margits Schatzsuche: acht Fundstuecke (SM_Prop_Curio<Name>), der Baumstumpf mit rotem Wollband, auf dem sie im Wald liegen (SM_Prop_CurioStump),
und die Plaetze dafuer im Fundstueck-Regal (assets_furn.trophy_shelf laesst die Faecher frei, data/world.json -> curios sagt wo).
Jedes Stueck ist ein kleiner Gegenstand von 8 bis 19 cm, Pivot Boden-Mitte, Front -Y. Export: tools/blender/export_cozy.py."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
import cozykit as K
import assets_furn as F
from assets_tools import sweep
from cozykit import V, TAU, polar, rx, ry, rz, at, bit, tube, turn, cyl, slab, spline

FRESH, DARK, OLD = "PAL_WoodFresh", "PAL_WoodDark", "PAL_WoodWeathered"
GREY, BRASS = "PAL_MetalGrey", "PAL_Brass"


def ammonite(name="SM_Prop_CurioAmmonite"):
    """Versteinertes Schneckenhaus mit Rippen, zur Haelfte noch im Gestein."""
    mb = MeshBuilder(); rng = random.Random(5); M = at((0, .004, .080), rx(-12)); n = 112; g = 1.0238
    rho = lambda k: .062 * g ** (k - n + 1); c = lambda k: M @ V((math.cos(k * .27) * rho(k), 0, math.sin(k * .27) * rho(k)))
    q = lambda k: rho(k) * .28 * (1.0 if k % 2 else 1.10)
    sweep(mb, [(*c(k), q(k), q(k) * .92) for k in range(n)], .01, lambda j, k: "PAL_Crust" if j % 2 else "PAL_Batter", 10, 1, side=(0, 1, 0), sharp=80)
    K.ball(mb, M @ V((0, 0, 0)), .0050, "PAL_Batter", 10, 6)
    mb.lump(.062, (1.18, .52, .95), (.004, .052, .056), "PAL_RockDark", 2, .22, rng); mb.lump(.030, (1.5, 1.1, .5), (-.05, .0, .010), "PAL_RockDark", 1, .2, rng); mb.lump(.022, (1.2, 1.1, .6), (.058, -.006, .010), "PAL_Rock", 1, .2, rng)
    return mb.build_object(name)


def crystal(name="SM_Prop_CurioCrystal"):
    """Bergkristalle: ein grosser und viele kleine auf einem Brocken."""
    mb = MeshBuilder(); rng = random.Random(8)
    mb.lump(.062, (1.15, .95, .48), (0, 0, .022), "PAL_RockDark", 2, .24, rng)
    for i, (a, off, L, tilt, q) in enumerate(((0, .004, .135, 5, .0190), (.9, .026, .092, 22, .0145), (2.2, .028, .076, 28, .0130), (3.4, .030, .098, 24, .0150), (4.6, .027, .066, 30, .0120), (5.5, .034, .054, 40, .0100), (1.6, .044, .040, 46, .0080), (2.8, .046, .036, 50, .0075), (4.0, .046, .044, 44, .0085), (5.0, .048, .034, 52, .0070))):
        M = at(polar(a, off, .026), rz(math.degrees(a)) @ ry(tilt) @ rz(17 * i))
        turn(mb, [(q * .92, -.012), (q, L * .70), (q * .52, L * .87), (0, L)], ("PAL_EnamelBlue", "PAL_FlowerViolet", "PAL_FlowerViolet")[i % 3], M, 6, sharp=1)
    return mb.build_object(name)


def compass(name="SM_Prop_CurioCompass"):
    """Taschenkompass aus Messing mit aufgeklapptem Deckel, Windrose und Kette."""
    mb = MeshBuilder(); M = at((0, -.012, 0)); R = .046
    turn(mb, [(0, 0), (R * .9, 0), (R, .004), (R, .015), (R * .95, .018), (R * .88, .018), (R * .86, .0135, "PAL_Enamel"), (0, .0135)], BRASS, M, 28)
    for k in range(8):                                                                                          # Windrose
        a = TAU * k / 8; L = .033 if k % 2 == 0 else .021; w = .0052 if k % 2 == 0 else .0036; Q = M @ at((0, 0, .0138), rz(math.degrees(a)))
        slab(mb, [(0, 0), (w, w * 1.4), (0, L)], .0004, "PAL_EnamelGreen", Q); slab(mb, [(0, 0), (0, L), (-w, w * 1.4)], .0004, "PAL_MetalDark", Q)
    N = M @ at((0, 0, .0152), rz(28)); slab(mb, [(-.0040, 0), (.0040, 0), (0, .034)], .0010, "PAL_SignalRed", N); slab(mb, [(.0040, 0), (-.0040, 0), (0, -.034)], .0010, "PAL_FlowerWhite", N); K.ball(mb, M @ V((0, 0, .0165)), .0036, BRASS, 8, 5)
    L = at((0, .036, .019), rx(68)) @ at((0, R, 0))                                                                 # Deckel, hinten aufgeklappt
    turn(mb, [(0, 0), (R * .9, 0), (R, .0025), (R, .0075), (R * .94, .0075), (R * .90, .0035), (0, .0035)], BRASS, L, 28); turn(mb, [(0, -.0008), (.017, -.0008), (.018, .0004), (0, .0008)], "PAL_Copper", L, 8, sharp=1)
    cyl(mb, (-.014, .037, .017), (.014, .037, .017), .0042, None, BRASS, 10)
    K.ring(mb, [(.0075, -.0014), (.0100, -.0014), (.0100, .0014), (.0075, .0014)], BRASS, at((.052, -.012, .009), rx(0)), 14)
    P = spline([(.062, -.012, .003), (.078, -.028, .003), (.066, -.050, .003), (.034, -.060, .003), (.004, -.066, .003), (-.026, -.060, .003)], 4)
    for i in range(len(P) - 1): d = (P[i + 1] - P[i]).normalized(); K.ring(mb, [(.0022, -.0009), (.0038, -.0009), (.0038, .0009), (.0022, .0009)], BRASS, at((P[i] + P[i + 1]) / 2, rz(math.degrees(math.atan2(d.y, d.x))) @ rx(70 if i % 2 else 10)), 7)
    return mb.build_object(name)


def bear(name="SM_Prop_CurioBear"):
    """Geschnitzter Baer auf einem Rindenbrettchen, ein Fisch im Maul."""
    mb = MeshBuilder(); rng = random.Random(4); ring = [(.092 * math.cos(TAU * k / 14) * rng.uniform(.94, 1.05), .046 * math.sin(TAU * k / 14) * rng.uniform(.94, 1.05)) for k in range(14)]
    slab(mb, ring, .012, "PAL_Bark", None, .002); slab(mb, [(x * .92, y * .90) for x, y in ring], .0135, FRESH, None)
    F._bear(mb, (.010, 0, .012), 1.0); f = at((-.112, 0, .080), rz(90) @ rx(8))
    turn(mb, [(0, -.026), (.0055, -.016), (.0075, -.002), (.0050, .012), (.0018, .020), (0, .021)], "PAL_EnamelBlue", f @ at((0, 0, 0), rx(90)), 8, sharp=None, squash=(.6, 1)); slab(mb, [(0, 0), (.009, .013), (0, .009), (-.009, .013)], .0016, "PAL_EnamelBlue", f @ at((0, -.019, 0), rx(180) @ ry(90)))
    return mb.build_object(name)


def feathers(name="SM_Prop_CurioFeathers"):
    """Eulenfedern in einem blauen Tintenglas, mit Garn zusammengebunden."""
    mb = MeshBuilder()
    turn(mb, [(0, 0), (.030, 0), (.034, .004), (.034, .030), (.026, .040), (.014, .044), (.014, .052), (.018, .054), (.018, .058), (.011, .058), (.011, .046), (0, .044)], "PAL_EnamelBlue", None, 8, sharp=20); slab(mb, [(-.017, -.009), (.017, -.009), (.017, .009), (-.017, .009)], .0006, "PAL_Paper", at((0, -.0320, .019), rz(0) @ rx(90)))
    for a, L, m, y in ((-.40, .135, "PAL_WoodDark", .004), (-.14, .165, "PAL_Batter", -.003), (.10, .150, "PAL_WoodDark", .003), (.34, .140, "PAL_Batter", -.004), (.58, .105, "PAL_WoodDark", .001)): F._feather(mb, (0, y, .046), a, L, m)
    K.ring(mb, [(.0125, -.003), (.0160, -.003), (.0160, .003), (.0125, .003)], "PAL_WoolRed", at((0, 0, .049)), 14); tube(mb, spline([(.014, -.006, .049), (.024, -.016, .040), (.026, -.024, .022), (.033, -.028, .010)], 3), .0014, "PAL_WoolRed", 5)
    return mb.build_object(name)


def snowglobe(name="SM_Prop_CurioSnowglobe"):
    """Schneekugel mit dem Feuerwachturm und zwei Tannen auf gedrechseltem Sockel."""
    mb = MeshBuilder(); rng = random.Random(2); R = .056; z = .078
    turn(mb, [(0, 0), (.046, 0), (.048, .004), (.048, .010), (.043, .014), (.041, .020), (.044, .026), (.044, .031), (0, .031)], "PAL_WoodRed", None, 28); slab(mb, [(-.018, -.0055), (.018, -.0055), (.018, .0055), (-.018, .0055)], .0008, BRASS, at((0, -.0470, .0070), rx(90)))
    turn(mb, [(0, .031), (.030, .031), (.040, .040), (.034, .047), (.016, .051), (0, .052)], "PAL_FlowerWhite", None, 20, wob=.03, rng=rng)
    F._tower(mb, (.004, .006, .046), .072)
    for x, y, h in ((-.026, -.006, .036), (.027, -.012, .028), (-.012, -.024, .020)):
        for k in range(3): mb.cone(.0125 * h / .036 * (1 - .25 * k), .0010, h * .5, (x, y, .046 + h * (.30 + .24 * k)), "PAL_EnamelGreen", 8, True)
        cyl(mb, (x, y, .040), (x, y, .046 + h * .2), .0016, None, DARK, 5)
    for k in range(26): a, b, q = rng.uniform(0, TAU), rng.uniform(-.5, 1.2), rng.uniform(.026, .048); K.ball(mb, V((0, 0, z)) + polar(a, q * math.cos(b), q * math.sin(b)), .0011, "PAL_FlowerWhite", 4, 3)
    turn(mb, [(R * math.sin(t), z - R * math.cos(t)) for t in [math.radians(38 + 142 * i / 13) for i in range(13)]] + [(0, z + R)], "PAL_Glass", None, 28, sharp=None)
    K.ring(mb, [(.034, .029), (.040, .031), (.039, .036), (.033, .034)], BRASS, None, 28)
    return mb.build_object(name)


def mug(name="SM_Prop_CurioMug"):
    """Abes Tasse: Emaille, angeschlagen, mit Teebeutelfaden und Loeffel."""
    mb = MeshBuilder(); K.mug(mb, (0, 0, 0), "PAL_EnamelRed", "PAL_FlowerWhite", 35, .040, .080, "PAL_Coffee", 24)
    for a, zz, q in ((-1.9, .020, .0060), (-.8, .055, .0045), (2.6, .012, .0052)): turn(mb, [(0, -.0004), (q, -.0004), (q * .8, .0010), (0, .0012)], "PAL_MetalDark", at(polar(a, .0402, zz), rz(math.degrees(a)) @ ry(90)), 7, sharp=1)
    for k, pts in enumerate(([(-.012, -.010), (-.0085, -.010), (.0015, .012), (-.0015, .012)], [(.0125, -.010), (.0090, -.010), (-.0015, .012), (.0015, .012)], [(-.006, -.0035), (.006, -.0035), (.005, -.0005), (-.005, -.0005)])): slab(mb, pts, .0009, "PAL_FlowerWhite", at((0, -.0412, .042), rx(90)) @ at((0, 0, .0002 * k)))
    tube(mb, spline([(.030, .012, .078), (.044, .016, .082), (.050, .018, .060), (.051, .018, .046)], 3), .0008, "PAL_Paper", 4); slab(mb, [(-.007, -.009), (.007, -.009), (.007, .009), (-.007, .009)], .0010, "PAL_EnamelGreen", at((.0525, .018, .038), rz(90) @ rx(90)))
    tube(mb, [(-.012, .016, .040), (-.024, .028, .100), (-.030, .034, .124)], [.0022, .0020, .0030], GREY, 6)
    return mb.build_object(name)


def tin(name="SM_Prop_CurioTin"):
    """Keksdose mit alten Muenzen, einem Schluessel und einer Murmel; der Deckel lehnt daran."""
    mb = MeshBuilder(); rng = random.Random(6); R = .060
    turn(mb, [(0, 0), (R, 0), (R, .004), (R - .001, .040), (R + .001, .043), (R - .003, .043), (R - .004, .006), (0, .006)], "PAL_EnamelGreen", None, 32); K.ring(mb, [(R + .0004, .014), (R + .0014, .016), (R + .0014, .028), (R + .0004, .030)], "PAL_WoolCream", None, 32)
    for k in range(16): a = TAU * k / 16; slab(mb, [(0, -.0045), (.0045, 0), (0, .0045), (-.0045, 0)], .0006, "PAL_SignalRed", at(polar(a, R + .0012, .022), rz(math.degrees(a) + 90) @ rx(90)))
    turn(mb, [(0, .006), (R - .006, .006), (R - .010, .024), (0, .030)], "PAL_Copper", None, 14, wob=.05, rng=rng)
    for k in range(20): a, q = rng.uniform(0, TAU), .046 * math.sqrt(rng.random()); turn(mb, [(0, 0), (.0088, 0), (.0094, .0006), (.0094, .0016), (.0088, .0022), (0, .0022)], (BRASS, "PAL_Copper", GREY)[k % 3], at(polar(a, q, .0285 - .004 * q / .046 + .0012 * (k % 4)), rx(rng.uniform(-24, 24)) @ ry(rng.uniform(-24, 24))), 12)
    key = at((.012, -.012, .038), rz(35) @ rx(6)); K.ring(mb, [(.0060, -.0012), (.0092, -.0012), (.0092, .0012), (.0060, .0012)], "PAL_MetalDark", key @ at((-.020, 0, 0)), 12); cyl(mb, key @ V((-.011, 0, 0)), key @ V((.024, 0, 0)), .0017, None, "PAL_MetalDark", 6); [bit(mb, (.0032, .0080, .0020), key @ V((x, .0045, 0)), "PAL_MetalDark") for x in (.016, .022)]
    K.ball(mb, (-.022, .010, .041), .0085, "PAL_EnamelBlue", 14, 9)
    lid = at((0, R + .012, .0615), rx(82)); turn(mb, [(0, 0), (R + .002, 0), (R + .003, .002), (R + .003, .010), (R + .001, .010), (R, .003), (0, .003)], "PAL_EnamelGreen", lid, 32); turn(mb, [(0, -.0008), (.030, -.0008), (.030, .0004), (0, .0004)], "PAL_WoolCream", lid, 24); [slab(mb, [(0, 0), (.0050, .013), (0, .026), (-.0050, .013)], .0006, "PAL_SignalRed", lid @ at((0, 0, -.0014), rz(60 * k))) for k in range(6)]
    return mb.build_object(name)


def curio_stump(name="SM_Prop_CurioStump"):
    """Niedriger Baumstumpf mit rotem Wollband, Moos und Margits gefaltetem Zettel: Hier liegt ein Fundstueck (Oberkante 0.34 m)."""
    import assets_forest as A
    mb = MeshBuilder(); rng = random.Random(33); fl = lambda j, a: 1 + (.60, .48, .22, .05, 0)[j] * (.3 + (.5 + .5 * math.cos((a - .9) * 4)) ** 1.5)
    A.tube(mb, [(0, 0, -.08), (0, 0, .01), (0, 0, .10), (0, 0, .24), (0, 0, .342)], [.27, .27, .25, .235, .225], 20, "PAL_Bark", rng, .04, fl); A.end_disc(mb, (0, 0, .338), (0, 0, 1), .222, 20)
    band = [polar(TAU * k / 28, .252, .222 + .006 * math.sin(3 * TAU * k / 28)) for k in range(28)]
    for dz in (0, .013, .026): tube(mb, [p + V((0, 0, dz + .003 * math.sin(k * 1.3 + dz * 90))) for k, p in enumerate(band)], .0075, "PAL_WoolRed", 6, closed=True)
    kn = polar(-1.9, .262, .238); K.ball(mb, kn, .019, "PAL_WoolRed", 10, 6)                                       # Schleife mit zwei Enden
    for s in (-1, 1):
        q = polar(-1.9 + math.pi / 2, s); tube(mb, spline([kn, kn + q * .055 + V((0, -.012, .030)), kn + q * .078 + V((0, -.014, .004)), kn + q * .040 + V((0, -.010, -.010)), kn], 4), .0070, "PAL_WoolRed", 6)
        tube(mb, spline([kn, kn + q * .025 + V((0, -.016, -.045)), kn + q * .040 + V((0, -.012, -.110)), kn + q * .052 + V((0, -.020, -.150))], 4), .0070, "PAL_WoolRed", 6)
    slab(mb, [(-.045, -.030), (.045, -.030), (.045, .030), (-.045, .030)], .0015, "PAL_Paper", at((.128, -.092, .341), rz(28))); slab(mb, [(-.045, 0), (.045, 0), (.045, .030), (-.045, .030)], .0015, "PAL_Paper", at((.128, -.092, .3425), rz(28) @ rx(12)))
    A.moss_lumps(mb, rng, [polar(a, .245, z) for a, z in ((.6, .30), (1.1, .33), (1.7, .28))] + [polar(a, .36, .035) for a in (.2, 2.3, 4.0)], .075); A.toadstool(mb, rng, -.33, .16, .10, .046); A.toadstool(mb, rng, -.38, .08, .065, .032)
    A.sprigs(mb, rng, [(.33, .20), (-.20, .34), (-.30, -.22)], .24, "PAL_FernFrond")
    return mb.build_object(name)


ALL = [ammonite, crystal, compass, bear, feathers, snowglobe, mug, tin, curio_stump]
