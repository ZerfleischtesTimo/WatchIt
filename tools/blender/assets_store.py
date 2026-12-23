"""Materialplatz am Turm: offener Schuppen SM_Prop_StoreShed (2.8 x 1.4 m, Front -Y, Pivot Boden-Mitte) und die Stapel, die das Spiel je nach Bestand
hineinstellt (tuning.storage.yard): SM_Prop_PileWood, PileStone, PileScrap, PileGlass, PileCloth, PilePaint, PileParts, PileFuel. Pivot jeweils Boden-Mitte.
Export: tools/blender/export_cozy.py --only=<Name>."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
import cozykit as K
from assets_forest import boulder
from cozykit import V, UP, TAU, rx, ry, rz, at, plank, bit, stud, tube, turn, cyl, sheet, slab

OLD, DARK, FRESH, IRON, GREY = "PAL_WoodWeathered", "PAL_WoodDark", "PAL_WoodFresh", "PAL_MetalDark", "PAL_MetalGrey"
W, D, HF, HB = 1.40, .70, 2.16, 1.74           # halbe Breite, halbe Tiefe, Hoehe vorn und hinten


def store_shed(name="SM_Prop_StoreShed"):
    mb = MeshBuilder(); rng = random.Random(41); z = lambda y: HF + (HB - HF) * (y + D) / (2 * D)
    for y in (-.52, 0, .52): bit(mb, (2 * W + .06, .11, .07), (0, y, .015), DARK)                                # Lager und Bodenrost
    for k in range(13): plank(mb, (.196, 2 * D + rng.uniform(-.03, .03), .026), (-W + .11 + k * .215, rng.uniform(-.01, .01), .063), OLD, rng, bevel=.003)
    for x in (-W + .045, .30, W - .045):                                                                         # Pfosten, Pfetten, Streben
        for y in (-D + .045, D - .045): bit(mb, (.085, .085, z(y) - .02), (x, y, (z(y) - .02) / 2), DARK)
    for y in (-D + .045, D - .045): bit(mb, (2 * W + .24, .075, .11), (0, y, z(y) + .035), DARK)
    for s in (-1, 1):
        x = s * (W - .045); a, b = V((x, -D + .09, 1.62)), V((x, -D + .42, z(-D + .42) - .02)); tube(mb, [a, b], .026, OLD, 4, smooth=False)
        a, b = V((s * (W - .09), -D + .045, 1.72)), V((s * (W - .46), -D + .045, z(-D) - .01)); tube(mb, [a, b], .026, OLD, 4, smooth=False)
    ang = math.degrees(math.atan2(HB - HF, 2 * D))
    for x in (-W + .02, -.55, .30, W - .02): bit(mb, (.055, 2 * D + .46, .075), (x, -.02, z(-.02) + .125), OLD, rx(ang))
    M = at((0, -.02, z(-.02) + .176), rx(ang)); L = (2 * D + .56) / 3                                            # Dach: drei Lagen Bretter wie Biberschwanz, darueber Deckleisten
    for row in range(3):
        k = 0; x = -W - .16
        while x < W + .10:
            w = min(rng.uniform(.15, .21), W + .16 - x); y = (1 - row) * L; bit(mb, (w - .006, L + .10, .020), M @ V((x + w / 2, y + rng.uniform(-.012, .012), .010 + .004 * (k % 2))), OLD if rng.random() < .8 else DARK, M.to_3x3() @ rx(-2.6) @ rz(rng.uniform(-.5, .5))); x += w; k += 1
    for s in (-1, 1): bit(mb, (.030, 2 * D + .64, .11), M @ V((s * (W + .175), 0, -.005)), "PAL_WoodRed", M.to_3x3())
    bit(mb, (2 * W + .38, .030, .11), M @ V((0, -D - .305, -.02)), "PAL_WoodRed", M.to_3x3())
    for c, r in (((-1.02, .52), .16), ((-.62, .60), .10), ((.92, -.55), .12)): p = M @ V((*c, .055)); K.moss(mb, rng, p, r, .12)
    for k in range(8):                                                                                           # Rueckwand mit Luft zwischen den Brettern
        plank(mb, (2 * W - .02, .022, .165), (rng.uniform(-.01, .01), D + .010, .19 + k * .196), OLD, rng, bevel=.003)
        for x in (-W + .045, .30, W - .045): stud(mb, (x, D + .022, .19 + k * .196), (0, 1, 0), .008, .004, IRON)
    for k in range(5): plank(mb, (.022, 2 * D - .12, .165), (-W - .006, 0, .19 + k * .205), OLD, rng, bevel=.003)     # linke Seite halbhoch
    for h in (.80, 1.24):                                                                                        # Regal rechts
        for q in (-1, 1): bit(mb, (1.03, .040, .045), (.85, q * .30 + .28, h - .035), DARK)
        for k in range(4): plank(mb, (1.06, .168, .022), (.85, -.02 + k * .176, h), FRESH, rng, bevel=.003)
        for x in (.33, 1.335): bit(mb, (.035, .76, .05), (x, .26, h - .037), DARK)
    for k in range(4): plank(mb, (.022, 2 * D - .06, .165), (W + .006, 0, .95 + k * .185), OLD, rng, bevel=.003)     # rechte Seite oben: Bretter fuer das Werkzeug
    # Werkzeug an der Aussenseite rechts: Saege und Seil; vorn ein Laternenhaken mit Laterne, Schild mit Balken-Zeichen
    X = W + .018
    slab(mb, [(-.30, -.045), (.26, -.020), (.26, .045), (-.30, .065)], .004, GREY, at((X + .012, -.05, 1.30), rz(90) @ rx(90)), .0006); slab(mb, [(-.42, -.06), (-.29, -.05), (-.29, .07), (-.40, .085), (-.44, .02)], .024, "PAL_WoodRed", at((X + .012, -.05, 1.30), rz(90) @ rx(90)), .004)
    for y in (-.22, .10): cyl(mb, (X - .02, y, 1.375), (X + .05, y, 1.385), .006, None, IRON, 6)
    K.coil(mb, None, .10, .009, 5, M=at((X + .004, .42, 1.32), ry(90)), rng=rng); cyl(mb, (X - .02, .42, 1.41), (X + .06, .42, 1.42), .008, None, FRESH, 6)
    slab(mb, [(-.27, -.10), (.27, -.10), (.27, .10), (-.27, .10)], .022, FRESH, at((-.52, -D - .008, 2.00), rx(90)), .004)
    for k, (x, h) in enumerate(((-.13, 0), (0, 0), (.13, 0), (-.065, .062), (.065, .062))): cyl(mb, (-.52 + x, -D - .029, 1.955 + h), (-.52 + x, -D - .038, 1.955 + h), .030, None, "PAL_WoodRed", 14); cyl(mb, (-.52 + x, -D - .038, 1.955 + h), (-.52 + x, -D - .041, 1.955 + h), .014, None, "PAL_WoolCream", 10)
    for x in (-.74, -.30): tube(mb, [(x, -D - .008, 2.09), (x, -D - .008, 2.16)], .004, IRON, 5)
    K.lantern(mb, 1.74, .95, at((.86, -D + .045, 0)), top=.335)
    return mb.build_object(name)


def pile_wood(name="SM_Prop_PileWood"):
    """Eine Lage Bauholz: vier Bretter auf zwei Latten, 1.50 x 0.50 x 0.085 m."""
    mb = MeshBuilder(); rng = random.Random(5)
    for x in (-.52, .50): bit(mb, (.045, .50, .026), (x, 0, .013), OLD)
    for k in range(4):
        L = 1.50 + rng.uniform(-.09, .02); x = rng.uniform(-.03, .03); y = -.186 + k * .124; plank(mb, (L, .114, .046), (x, y, .050), FRESH, rng, rz(rng.uniform(-.5, .5)), bevel=.003)
        for s in (-1, 1): bit(mb, (.003, .108, .040), (x + s * (L / 2 + .0005), y, .050), "PAL_WoodEnd")
    return mb.build_object(name)


def pile_stone(name="SM_Prop_PileStone"):
    """Feldsteine, ein flacher Haufen von 0.5 m."""
    mb = MeshBuilder(); rng = random.Random(6)
    for r0, n, z in ((.20, 6, 0.0), (.07, 3, .085)):
        for k in range(n): a = TAU * k / n + rng.uniform(-.2, .2); r = rng.uniform(.17, .22); boulder(mb, rng, (math.cos(a) * r0, math.sin(a) * r0, z + r * .30), (r, r * .85, r * .72), 120, 6, .3 if k == 1 else 0, None, .2, .10, .05, 0, ground=0.0 if z == 0 else None)
    return mb.build_object(name)


def slabs(mb, rng, c, r):
    """Kantiger Feldstein: verbeulter Vielflaechner, flach schattiert."""
    import bmesh
    tb = bmesh.new(); bmesh.ops.create_icosphere(tb, subdivisions=2, radius=1.0); sx, sy, sz = r * rng.uniform(.95, 1.25), r * rng.uniform(.8, 1.05), r * rng.uniform(.58, .74); seed = rng.uniform(0, 50); R = rz(rng.uniform(0, 180))
    cuts = [V((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(0, .8))).normalized() for _ in range(7)]
    for v in tb.verts:
        p = v.co.copy()
        for n in cuts: d = p.dot(n) - .66; p = p - n * d if d > 0 else p
        p *= 1 + .05 * K.wrinkle(p.x + seed, p.y, p.z, 1.6); v.co = c + R @ V((p.x * sx, p.y * sy, p.z * sz))
    mat = mb._mat_index(rng.choice(("PAL_Fieldstone", "PAL_FieldstoneLight", "PAL_FieldstoneDark")))
    for f in tb.faces: f.material_index = mat; f.smooth = False
    K.emit(mb, tb)


def pile_scrap(name="SM_Prop_PileScrap"):
    """Kiste mit Altmetall: Blechstreifen, Rohre, Zahnrad, Feder, Wellblech. 0.52 x 0.40 m."""
    mb = MeshBuilder(); rng = random.Random(7)
    for s in (-1, 1): [plank(mb, (.52, .016, .085), (0, s * .19, .055 + k * .095), OLD, rng, bevel=.002) for k in range(2)]; [plank(mb, (.016, .364, .085), (s * .252, 0, .055 + k * .095), OLD, rng, bevel=.002) for k in range(2)]
    bit(mb, (.49, .36, .02), (0, 0, .02), DARK); bit(mb, (.485, .36, .10), (0, 0, .085), IRON)
    for k, (x, y, a, t) in enumerate(((-.12, .06, 20, 52), (.05, -.05, -15, 60), (.16, .08, 48, 47))): c = V((x, y, .15)); d = rz(a) @ V((math.cos(math.radians(t)), 0, math.sin(math.radians(t)))); L = .30 - .04 * k; tube(mb, [c - d * .06, c + d * L], .017 - .002 * k, ("PAL_MetalRust", GREY, "PAL_Brass")[k], 9)
    turn(mb, [(.022, -.012), (.070, -.012), (.070, .012), (.022, .012), (.022, -.012)], IRON, at((-.13, -.09, .205), rx(62) @ ry(18)), 18)
    for k in range(10): a = TAU * k / 10; M = at((-.13, -.09, .205), rx(62) @ ry(18)); bit(mb, (.020, .018, .022), M @ V((math.cos(a) * .077, math.sin(a) * .077, 0)), IRON, M.to_3x3() @ rz(math.degrees(a)))
    tube(mb, [V((.02 + .030 * math.cos(i * .8), .11 + .030 * math.sin(i * .8), .15 + i * .0042)) for i in range(34)], .0045, GREY, 5)
    M = at((.10, -.06, .20), ry(-30) @ rz(6)); sheet(mb, lambda u, v: M @ V(((u - .5) * .26, (v - .5) * .15, .010 * math.sin(u * TAU * 4))), 24, 1, .004, "PAL_MetalRust")
    return mb.build_object(name)


def pile_glass(name="SM_Prop_PileGlass"):
    """Zwei Fensterscheiben im Holzrahmen, angelehnt nach +Y. 0.62 x 0.72 m."""
    mb = MeshBuilder()
    for k in (0, 1):
        M = at((0, -.012 + k * .040, .012), rx(-9)); w, h = .31 - .02 * k, .70 + .02 * k
        slab(mb, [(-w + .02, .02), (w - .02, .02), (w - .02, h - .02), (-w + .02, h - .02)], .005, "PAL_Glass", M @ at((0, 0, 0), rx(90)))
        for s in (-1, 1): bit(mb, (.034, .026, h), M @ V((s * (w - .010), 0, h / 2)), "PAL_Enamel", M.to_3x3())
        for q in (.012, h / 2, h - .012): bit(mb, (2 * w - .04, .024, .030), M @ V((0, 0, q)), "PAL_Enamel", M.to_3x3())
    return mb.build_object(name)


def pile_cloth(name="SM_Prop_PileCloth"):
    """Drei Stoffballen, liegend, 0.42 m tief: rot kariert, naturfarben, gruen."""
    mb = MeshBuilder()
    for k, (x, z, m, m2) in enumerate(((-.072, .066, "PAL_WoolRed", "PAL_WoolCream"), (.072, .066, "PAL_WoolCream", "PAL_WoolBlue"), (0, .186, "PAL_WoolGreen", "PAL_WoolOchre"))):
        M = at((x, 0, z), rx(90) @ rz(40 * k)); r = .066
        turn(mb, [(.017, -.205), (r * .94, -.205), (r, -.198), (r, -.13), (r + .0005, -.13, m2), (r + .0005, -.105, m2), (r, -.105, m), (r, .105), (r + .0005, .105, m2), (r + .0005, .13, m2), (r, .13, m), (r, .198), (r * .94, .205), (.017, .205)], m, M, 20)
        cyl(mb, M @ V((0, 0, -.222)), M @ V((0, 0, .222)), .016, None, "PAL_WoodFresh", 10, "PAL_WoodEnd")
        for q in (-1, 1): tube(mb, [M @ V((math.cos(i * .55) * (.022 + i * .0021), math.sin(i * .55) * (.022 + i * .0021), q * .206)) for i in range(20)], .0022, m2, 4)
    return mb.build_object(name)


def pile_paint(name="SM_Prop_PilePaint"):
    """Zwei Farbdosen mit Klecksen, darauf ein Pinsel."""
    mb = MeshBuilder()
    for k, (x, y, c) in enumerate(((-.062, .02, "PAL_EnamelRed"), (.068, -.015, "PAL_EnamelBlue"))):
        M = at((x, y, 0)); turn(mb, [(0, 0), (.054, 0), (.056, .004), (.054, .010), (.054, .030), (.0545, .030, c), (.0545, .092, c), (.054, .092, GREY), (.054, .120), (.057, .124), (.055, .130), (.046, .128), (.046, .124), (0, .124, c if k else GREY)], GREY, M, 20)
        for a in (.4, 2.1, 4.4): slab(mb, [(-.008, 0), (.008, 0), (.006, -.045 - .012 * a), (0, -.052 - .012 * a), (-.006, -.045 - .012 * a)], .003, c, M @ rz(math.degrees(a)).to_4x4() @ at((0, -.0555, .126), rx(90)))
        tube(mb, [M @ V((s * .057, 0, z)) if abs(s) == 1 else M @ V((s * .05, -.045, z)) for s, z in ((-1, .110), (-.8, .070), (0, .050), (.8, .070), (1, .110))], .002, GREY, 5)
    M = at((-.055, .02, .140), rz(28)); tube(mb, [M @ V((-.10, 0, .004)), M @ V((-.06, 0, .004)), M @ V((.01, 0, .003))], [.006, .009, .011], "PAL_WoodRed", 8, flat=.6, side=(0, 0, 1)); bit(mb, (.034, .034, .012), M @ V((.026, 0, .003)), "PAL_Brass", rz(28)); bit(mb, (.045, .032, .009), M @ V((.064, 0, .003)), "PAL_WoolCream", rz(28))
    return mb.build_object(name)


def pile_parts(name="SM_Prop_PileParts"):
    """Karton mit Funkteilen: Spule, Roehren, Kabelbund, Platine. 0.32 x 0.26 m."""
    mb = MeshBuilder(); C = "PAL_Cork"
    for s in (-1, 1): bit(mb, (.32, .006, .13), (0, s * .127, .066), C); bit(mb, (.006, .248, .13), (s * .157, 0, .066), C); bit(mb, (.32, .075, .005), (0, s * .160, .118), C, rx(-s * 32))
    bit(mb, (.308, .248, .06), (0, 0, .034), DARK); slab(mb, [(-.07, -.05), (.07, -.05), (.07, .05), (-.07, .05)], .005, "PAL_CanvasGreen", at((-.06, .04, .115), rx(28) @ ry(8)))
    for k in range(5): M = at((-.06, .04, .115), rx(28) @ ry(8)); cyl(mb, M @ V((-.05 + k * .025, (-1) ** k * .02, .002)), M @ V((-.05 + k * .025, (-1) ** k * .02, .018)), .007, None, ("PAL_WoolRed", GREY, "PAL_Brass")[k % 3], 8)
    turn(mb, [(.012, -.03), (.034, -.03), (.034, -.026), (.020, -.026, "PAL_Brass"), (.026, -.018), (.026, .018), (.020, .026), (.034, .026, "PAL_WoodCharred"), (.034, .03), (.012, .03)], "PAL_WoodCharred", at((.07, .05, .115), ry(70) @ rx(15)), 16)
    for x, y in ((.02, -.07), (.065, -.06), (.108, -.075)): M = at((x, y, .064), rx(8)); cyl(mb, M @ V((0, 0, 0)), M @ V((0, 0, .022)), .014, None, "PAL_WoodCharred", 10); turn(mb, [(.013, .022), (.016, .036), (.015, .066), (.008, .080), (.002, .086)], "PAL_Glass", M, 12, sharp=None); cyl(mb, M @ V((0, 0, .022)), M @ V((0, 0, .058)), .006, None, GREY, 6)
    K.coil(mb, None, .045, .005, 4, mat="PAL_WoolRed", M=at((-.085, -.065, .070), rx(18)))
    return mb.build_object(name)


def pile_fuel(name="SM_Prop_PileFuel"):
    """Benzinkanister mit Sicken, drei Griffen und Klappverschluss, 0.34 x 0.17 x 0.47 m."""
    mb = MeshBuilder(); c = "PAL_EnamelRed"
    slab(mb, [(-.165, .0), (.165, .0), (.170, .02), (.170, .37), (.145, .41), (-.105, .41), (-.170, .35), (-.170, .02)], .155, c, at((0, .0775, 0), rx(90)), .012)
    for s in (-1, 1):
        y = s * .0785
        for a, b in (((-.115, .07), (.115, .31)), ((.115, .07), (-.115, .31))): tube(mb, [(a[0], y, a[1]), (b[0], y, b[1])], .008, c, 6)
        tube(mb, [(-.13, y, .05), (.13, y, .05), (.13, y, .33), (-.13, y, .33)], .008, c, 6, closed=True)
    for y in (-.045, 0, .045): tube(mb, [(-.075, y, .405), (-.070, y, .442), (.085, y, .442), (.090, y, .405)], .009, c, 7)
    cyl(mb, (-.128, 0, .375), (-.165, 0, .425), .026, .024, GREY, 12); cyl(mb, (-.163, 0, .423), (-.176, 0, .440), .031, .029, GREY, 12); bit(mb, (.012, .070, .012), (-.140, 0, .430), IRON, ry(-35))
    return mb.build_object(name)


ALL = [store_shed, pile_wood, pile_stone, pile_scrap, pile_glass, pile_cloth, pile_paint, pile_parts, pile_fuel]
