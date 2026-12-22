"""Kochstelle am Lagerfeuer: Dreibein mit Kessel (SM_Prop_CookTripod) und Grillrost (SM_Prop_GrillGrate). Beide Pivots und Hoehen gehoeren zur Feuerstelle
(SM_Prop_Campfire, tuning.camp): Dreibein steht um die Feuermitte, Fuesse auf 0.68 m Radius, Topfboden 0.50 m. Aufruf ueber export_cozy.py."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_stone import chip_stone
import cozykit as K
from cozykit import V, UP, TAU, polar, rx, ry, rz, at, plank, bit, stud, tube, turn, cyl, sheet, slab, spline

FRESH, DARK, OLD = "PAL_WoodFresh", "PAL_WoodDark", "PAL_WoodWeathered"
IRON, GREY, BRASS = "PAL_MetalDark", "PAL_MetalGrey", "PAL_Brass"

def cook_tripod(name="SM_Prop_CookTripod"):
    """Drei Stangen (Birke und Fichte, geschaelte Stellen), oben mit Seil gebunden, Kette mit Haken, gusseiserner Topf mit Buegel, Deckel halb offen, Eintopf und
    Schoepfkelle; an einer Stange haengen Kelle, Topflappen und ein Buendel Kraeuter. Hoehe 1.32 m."""
    mb = MeshBuilder(); rng = random.Random(3); rf, zc = .68, 1.17; legs = []
    for k in range(3):
        a = math.radians(90 + 120 * k); foot = polar(a, rf); cross = V((-math.sin(a) * .029, math.cos(a) * .029, zc)); tip = foot + (cross - foot) * 1.125; s = V((-math.sin(a), math.cos(a), 0)); legs.append((foot, cross))
        P = [foot, foot.lerp(tip, .33) + s * .010, foot.lerp(tip, .66) - s * .004, foot.lerp(tip, .885), tip]; tube(mb, P, [.031, .029, .026, .023, .020], ("PAL_Bark", "PAL_BirchBark", OLD)[k], 11, cap="PAL_WoodEnd"); q = foot.lerp(tip, .52); d = (tip - foot).normalized(); o = (s * (1 if k else -1) + UP * .6).normalized(); tube(mb, [q, q + o * .035, q + o * .060 + UP * .01], [.012, .010, .008], ("PAL_Bark", "PAL_BirchBark", OLD)[k], 7, cap="PAL_WoodEnd")
    for i in range(5): tube(mb, [polar(TAU * j / 14, .056 + .005 * math.cos(3 * TAU * j / 14 + 1.57), zc - .042 + .018 * i + .008 * math.sin(TAU * j / 14 + i)) for j in range(14)], .0105, "PAL_Rope", 6, closed=True)
    tube(mb, spline([(.05, -.035, zc + .02), (.075, -.06, zc - .02), (.070, -.062, zc - .09), (.085, -.066, zc - .15)], 3), [.0085] * 9 + [.012], "PAL_Rope", 6)
    zb = .50; zt = zb + .395; z = zt + .010; i = 0
    while z < zc - .035: tube(mb, [V((0, 0, z)) + rz(90 * (i % 2)) @ V((math.cos(t) * .012, 0, .019 + math.sin(t) * .024)) for t in [TAU * j / 10 for j in range(10)]], .0038, IRON, 5, closed=True); z += .036; i += 1
    turn(mb, [(0, 0), (.070, 0), (.110, .018), (.140, .060), (.150, .110), (.143, .160), (.134, .178), (.148, .186), (.151, .194), (.148, .203), (.132, .204), (.124, .186), (.134, .140), (.132, .138, "PAL_Crust"), (.06, .144), (0, .146)], IRON, at((0, 0, zb)), 26)
    for k in range(3): a = 2.094 * k + .5; tube(mb, [polar(a, .085, zb + .014), polar(a, .098, zb - .008), polar(a, .100, zb - .0)], [.012, .009, .006], IRON, 6)
    for k in range(13):                                                                                         # Eintopf: Ruebli, Kartoffeln, Pilze, Kraeuter
        a = 2.4 * k; q = polar(a, .030 * math.sqrt(k), zb + .146); m = k % 4
        if m == 0: turn(mb, [(0, 0), (.015, 0), (.0155, .006), (.014, .010), (0, .010)], "PAL_MushroomCap", at(q - UP * .003, rx(12 * math.sin(k)) @ ry(14 * math.cos(k))), 9)
        elif m == 1: K.ball(mb, q, .017, "PAL_Batter", 8, 5, .7)
        elif m == 2: K.ball(mb, q - UP * .002, .013, "PAL_Leaf", 7, 4, .6)
        else: turn(mb, [(.005, -.006), (.006, .002), (.016, .003), (.015, .010), (0, .015)], "PAL_CrateStencil", at(q), 9)
    for s in (-1, 1): K.ring(mb, [(.010, -.005), (.018, -.005), (.018, .005), (.010, .005)], IRON, at((s * .152, 0, zb + .182), rx(90)), 12)
    tube(mb, spline([(-.153, 0, zb + .176), (-.160, 0, zb + .215), (-.140, 0, zb + .300), (-.075, 0, zb + .375), (0, 0, zt), (.075, 0, zb + .375), (.140, 0, zb + .300), (.160, 0, zb + .215), (.153, 0, zb + .176)], 3), .0055, GREY, 7); turn(mb, [(.007, -.045), (.012, -.040), (.013, 0), (.012, .040), (.007, .045)], "PAL_WoodRed", at((0, 0, zt), ry(90)), 10)
    M = at((.030, .040, zb + .150), rz(35) @ ry(24)); tube(mb, [M @ V((0, 0, z)) for z in (0, .10, .20, .275)], [.006, .0062, .0075, .0085], FRESH, 8)
    foot, cross = legs[2]; q = foot.lerp(cross, .60); o = -V((q.x, q.y, 0)).normalized(); stud(mb, q + o * .024, o, .006, .020, IRON)                                                            # rechts vorn, Innenseite (die Stange laeuft nach aussen weg): Kelle, Topflappen
    h_ = q + o * .040; tube(mb, [h_ + UP * .006, h_ - UP * .03, h_ - UP * .20, h_ - UP * .235 + o * .006], [.0055, .0045, .0045, .0050], GREY, 7); turn(mb, [(0, -.026), (.020, -.021), (.031, -.006), (.034, .004), (.031, .004), (.018, -.015), (0, -.020)], GREY, at(h_ - UP * .245 + o * .034, rz(math.degrees(math.atan2(o.y, o.x)))), 14)
    s = V((-o.y, o.x, 0)); c = h_ + s * .010; sheet(mb, lambda u, v: c + s * ((u - .5) * .13 + .02) + o * (.010 + .006 * math.sin(u * 7)) - UP * (.035 + .13 * v - .025 * (1 - abs(2 * u - 1)) * (1 - v)), 5, 5, .010, "PAL_WoolRed", lambda i, j: "PAL_WoolCream" if (i + j) % 2 else None)
    foot, cross = legs[1]; q = foot.lerp(cross, .62); o = -V((q.x, q.y, 0)).normalized(); h_ = q + o * .034 - UP * .02; stud(mb, q + o * .020, o, .006, .016, IRON); turn(mb, [(.009, -.010), (.013, 0), (.009, .010)], "PAL_Rope", at(h_ - UP * .008), 10)                  # links vorn: Kraeuter
    for k in range(9): a = TAU * k / 9; d = polar(a); mb.strip([h_, h_ + d * .022 - UP * .06, h_ + d * .045 - UP * .145], (-d.y, d.x, 0), .055, k % 4, "PAL_LeafBush", (.6, 1.1), (d + UP * .3).normalized())
    ob = mb.build_object(name); top = max(v.co.z for v in ob.data.vertices)
    for v in ob.data.vertices:
        if v.co.z < 0: v.co.z = 0.0
    return ob

def grill_grate(name="SM_Prop_GrillGrate", seed=17):
    """Niedriger Grillrost (0.54 x 0.34 m, Oberkante 0.144 m) auf vier Bruchsteinen, darunter Asche mit Glut und Kohle, darauf eine gusseiserne Pfanne mit Pilzen und Spiegelei,
    ein Kaffeekaennchen und zwei Maiskolben. Front -Y zeigt vom Feuer weg."""
    rng = random.Random(seed); mb = MeshBuilder(); h = .130; t = .014
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))): chip_stone(mb, rng, (sx * .205, sy * .120), (.115, .095, h), cuts=7, mats=("PAL_RockDark", "PAL_Rock", "PAL_Rock"), keep=(.75, .95), dark=.35, flat_top=True)
    turn(mb, [(.150, 0), (.13, .012), (.07, .024), (0, .028)], "PAL_Ash", Matrix.Diagonal((1.30, .95, 1, 1)), 18, sharp=None, wob=.06, rng=rng)
    for k in range(15): a = 2.4 * k; r = .030 * math.sqrt(k); chip_stone(mb, rng, (math.cos(a) * r * 1.2, math.sin(a) * r * .85), (rng.uniform(.026, .044), rng.uniform(.022, .034), rng.uniform(.024, .036)), cuts=2, mats=(("PAL_Ember",) * 3 if k % 3 == 1 else ("PAL_WoodCharred",) * 3), dark=.2, ground=.020)
    yl, xl, zr = .163, .270, h + t / 2; tube(mb, [(sx * (xl - .006), sy * yl, zr) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))], t / 2, IRON, 8, closed=True); [cyl(mb, (-.234 + i * .039, -yl, zr + .001), (-.234 + i * .039, yl, zr + .001), .0042, None, GREY, 7) for i in range(13)]; cyl(mb, (-xl + .01, 0, zr - .006), (xl - .01, 0, zr - .006), .0045, None, IRON, 7)
    zp = h + t; P = V((-.100, .010, zp)); turn(mb, [(0, 0), (.078, 0), (.084, .004), (.102, .034), (.104, .037), (.099, .038), (.080, .009), (0, .008)], IRON, at(P), 26); R = rz(-125); H_ = at(P, R); slab(mb, [(.094, -.012), (.125, -.008), (.215, -.014), (.232, -.008), (.236, 0), (.232, .008), (.215, .014), (.125, .008), (.094, .012)], .010, IRON, H_ @ at((0, 0, .026)), .003); K.ring(mb, [(.005, 0), (.009, 0), (.009, .003), (.005, .003)], GREY, H_ @ at((.222, 0, .035)), 10)
    turn(mb, [(.043, .009), (.045, .011), (.038, .0135), (0, .014)], "PAL_Enamel", at(P + V((-.026, .022, 0))), 16, wob=.13, rng=rng); K.ball(mb, P + V((-.024, .024, .0145)), .0155, "PAL_FlowerYellow", 12, 6, .55)
    for x, y, a, c in ((.040, .028, 10, "PAL_MushroomCap"), (.045, -.020, 80, "PAL_Crust"), (.004, -.048, 150, "PAL_MushroomCap"), (-.044, -.036, 200, "PAL_Crust"), (.018, -.010, 300, "PAL_Crust")): turn(mb, [(0, .008), (.008, .008), (.008, .016), (.020, .017), (.0215, .021, c), (.016, .031), (0, .034)], "PAL_CrateStencil", at(P + V((x, y, 0)), rx(9 * math.sin(a)) @ rz(a)), 11)
    c = V((.145, .070, zp)); turn(mb, [(0, 0), (.044, 0), (.047, .004), (.044, .050), (.034, .088), (.034, .094), (.036, .096), (.036, .100), (.020, .108), (.006, .110), (.005, .116), (.009, .121), (0, .126)], "PAL_EnamelBlue", at(c), 18); tube(mb, [c + V(q) for q in spline([(-.040, 0, .046), (-.062, -.004, .062), (-.070, -.006, .086), (-.082, -.008, .096)], 2)], [.011, .010, .009, .008, .0075, .007, .0065], "PAL_EnamelBlue", 8, cap="PAL_Coffee"); tube(mb, [c + V(q) for q in spline([(.034, 0, .086), (.064, 0, .084), (.072, 0, .056), (.044, 0, .026)], 3)], .0050, "PAL_EnamelBlue", 7)
    for k, (x, y, a) in enumerate(((.135, -.055, 12), (.150, -.105, 4))):                                         # Mais mit Huellblaettern
        M = at((x, y, zp + .017), rz(a) @ ry(90)); turn(mb, [(0, -.062)] + [(r * (1 + .07 * (-1) ** i), -.058 + .0085 * i) for i, r in enumerate((.009, .0125, .0145, .0155, .016, .016, .016, .016, .0155, .015, .0145, .014, .013))] + [(0, .050)], "PAL_FlowerYellow", M, 12, sharp=20); [slab(mb, [(.036, -.006), (.075, -.012), (.110, -.004), (.108, .006), (.070, .011), (.036, .006)], .003, "PAL_LeafBirch", at((x, y, zp + .012 + .004 * q), rz(a + (-9, 8, 0)[q]) @ rx((-25, 25, 0)[q]))) for q in range(3)]
    return mb.build_object(name)

ALL = [cook_tripod, grill_grate]
