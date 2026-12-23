"""Feierabend am Turm: Feuerschale, Badezuber, Hollywoodschaukel, Rosenbogen, Windspiel, Regentonne, Vogeltraenke, Trockenmauer.
Export: tools/blender/export_yard.py. Koerper im Spiel = `boxes` in data/furniture.json bzw. buildparts.json. Was sich bewegt, ist ein eigenes Modell mit
dem Pivot an der Aufhaengung (SM_Prop_SwingSeat, SM_Prop_WindChime; furniture.json `sway`). Wasser macht das Spiel (`water_m`), die Gefaesse sind innen hohl."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_style import Kit
import cozykit as K
from cozykit import V, UP, TAU, polar, rx, ry, rz, at, plank, bit, stud, tube, turn, cyl, sheet, slab, spline
from assets_stone import chip_stone
from assets_yard import tuft, moss, WHITE
from assets_trees import tuft_card, blossom

FRESH, DARK, OLD, RED = "PAL_WoodFresh", "PAL_WoodDark", "PAL_WoodWeathered", "PAL_WoodRed"
IRON, GREY, BRASS, RUST = "PAL_MetalDark", "PAL_MetalGrey", "PAL_Brass", "PAL_MetalRust"
ROCKS = ("PAL_FieldstoneDark", "PAL_Fieldstone", "PAL_FieldstoneLight")


def staves(mb, prof, t, n, mats, rng, gap=.0022):
    """Bottich aus n Dauben: prof = [(Radius, z), ...] aussen von unten nach oben, Wandstaerke t. Jede Daube ist ein eigenes, leicht verschieden hohes Brett."""
    for k in range(n):
        a0, a1 = TAU * k / n, TAU * (k + 1) / n; g = gap; dz = rng.uniform(-.004, .004); m = mats[k % len(mats)]; rings = []
        for i, (r, z) in enumerate(prof):
            z += dz * (i == len(prof) - 1); q = []
            for rr, s in ((r, 1), (r - t, 1)):
                b = g / rr; q.append([V((rr * math.cos(a), rr * math.sin(a), z)) for a in ((a0 + b, a1 - b) if rr == r else (a1 - b, a0 + b))])
            rings.append(q[0] + q[1])
        mb.loft(rings, m)


def hoop(mb, r, z, w=.030, t=.005, mat=IRON, segs=36):
    """Fassreif mit Niet und Ueberlappung."""
    K.ring(mb, [(r - .001, z - w / 2), (r + t, z - w / 2), (r + t, z + w / 2), (r - .001, z + w / 2)], mat, None, segs)
    for d in (-.03, .03): stud(mb, polar(-1.2 + d, r + t, z), polar(-1.2 + d), .007, .003, GREY)


def rose_vine(mb, rng, pts, leaves, roses, size=.20, thick=.013, out=None):
    """Kletterrose entlang der Punkte: verholzte Ruten, Laubkarten und offene Blueten nach aussen."""
    tube(mb, pts, [thick * (1 - .6 * i / (len(pts) - 1)) for i in range(len(pts))], "PAL_Bark", 6)
    for k in range(leaves):
        p = pts[min(len(pts) - 1, int((k + rng.random()) / leaves * len(pts)))]
        o = (out(p) if out else UP); s = V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-.5, 1))).normalized(); q = p + s * rng.uniform(.02, .11); n = (o * .8 + s * .6 + UP * .3).normalized()
        b = rng.uniform(.55, 1.0); tuft_card(mb, rng, q, size * rng.uniform(.75, 1.25), "PAL_LeafBush", n, (b * .7, b * 1.2))
        if k % leaves < roses or rng.random() < roses / leaves:
            blossom(mb, rng, q + n * .055, n, rng.uniform(.042, .062), ("PAL_FlowerRose", "PAL_FlowerRose", "PAL_FlowerWhite")[k % 3], "PAL_FlowerYellow")


def fire_bowl(name="SM_Furn_fire_bowl"):
    """Feuerschale: geschmiedete Schale auf Dreibein mit Ringgriffen, gekreuzte Scheite in der Asche, Steinkranz, Schuerhaken und Zunder daneben."""
    mb = MeshBuilder(); rng = random.Random(12); z0 = .20
    turn(mb, [(0, z0), (.12, z0 + .008), (.24, z0 + .050), (.33, z0 + .125), (.365, z0 + .185), (.385, z0 + .190), (.385, z0 + .200), (.352, z0 + .200), (.315, z0 + .135), (.22, z0 + .068, "PAL_Ash"), (0, z0 + .062)], IRON, None, 28)
    for k in range(3):
        a = TAU * k / 3 + .4; tube(mb, spline([polar(a, .30, z0 + .105), polar(a, .35, z0 + .02), polar(a, .325, .10), polar(a, .37, -.02)], 4), .013, IRON, 6); turn(mb, [(.030, 0), (.030, .008), (.012, .014)], IRON, at(polar(a, .37, -.006)), 8)
        stud(mb, polar(a, .345, z0 + .135), polar(a), .012, .006, GREY)
    K.ring(mb, [(.318, .088), (.334, .088), (.334, .100), (.318, .100)], IRON, None, 28)
    for s in (-1, 1):
        c = V((s * .395, 0, z0 + .160)); tube(mb, [c + V((s * .012 + s * .026 * math.sin(t) * .5, .048 * math.cos(t), -.036 + .036 * math.sin(t))) for t in [TAU * i / 12 for i in range(12)]], .0065, GREY, 5, closed=True); bit(mb, (.030, .036, .020), c + V((-s * .006, 0, 0)), IRON)
    for k, (a, L, tilt) in enumerate(((.3, .44, 14), (1.4, .42, 16), (2.5, .43, 15), (3.6, .34, 24), (4.9, .32, 26))):
        d = polar(a); m = V((0, 0, z0 + .105 + .018 * k)); u = (d * math.cos(math.radians(tilt)) + UP * math.sin(math.radians(tilt)) * (1 if k % 2 else -1) * .35).normalized()
        K.log(mb, m - u * L / 2, m + u * L / 2, .030 - .002 * k, None, rng, "PAL_WoodCharred" if k < 2 else "PAL_Bark", "PAL_WoodEnd" if k > 1 else "PAL_WoodCharred", 8, .10)
    for k in range(16): a, r = rng.uniform(0, TAU), .19 * math.sqrt(rng.random()); mb.lump(rng.uniform(.010, .020), (1.2, 1, .7), tuple(polar(a, r, z0 + .078)), ("PAL_Ember", "PAL_WoodCharred")[k % 2], 1, .25, rng)
    n = 11
    for k in range(n): a = TAU * k / n + rng.uniform(-.06, .06); chip_stone(mb, rng, tuple(polar(a, .485))[:2], (.20 + rng.uniform(-.02, .03), .13, rng.uniform(.085, .13)), 5, ("PAL_RockDark", "PAL_Rock", "PAL_Rock"), a + math.pi / 2, sink=.02, ground=-.03)
    p, q = V((.47, -.23, -.01)), V((.36, -.14, .53)); cyl(mb, p, p.lerp(q, .78), .006, None, IRON, 6); cyl(mb, p.lerp(q, .76), q, .014, .012, RED, 8); tube(mb, [p, p + V((-.02, -.012, .004)), p + V((-.03, -.018, .024))], .005, IRON, 5)
    for a in (.9, 2.6, 5.2): tuft(mb, rng, polar(a, .56), .11, 3)
    return mb.build_object(name)


def hot_tub(name="SM_Furn_hot_tub"):
    """Badezuber: 26 Dauben mit drei Reifen, Sitzbank innen, Holzofen mit Rohr aussen am Rand, Trittstufe, Handtuch, Kelle, Kuebel und Laterne."""
    mb = Kit(); rng = random.Random(21); R, H, t = .92, .86, .050; K.paint("#6F8C95", WHITE)
    staves(mb, [(R - .030, -.04), (R - .012, .20), (R, .50), (R + .004, H)], t, 26, (FRESH, OLD, FRESH, "PAL_WoodRed"), rng)
    turn(mb, [(0, .10), (R - .055, .10), (R - .055, .14), (0, .14)], OLD, None, 26)
    for z, r in ((.12, R - .017), (.44, R - .002), (.76, R + .003)): hoop(mb, r, z)
    for k in range(13):                                                                                      # Handlauf auf dem Rand, einzelne Bogenstuecke
        a0, a1 = TAU * k / 13 + .006, TAU * (k + 1) / 13 - .006; q = [polar(a0 + (a1 - a0) * i / 4, 1.0) for i in range(5)]; r0, r1 = R - .075, R + .035
        pts = [(p.x * r1, p.y * r1) for p in q] + [(p.x * r0, p.y * r0) for p in q[::-1]]; slab(mb, pts, .030, (RED, "PAL_WoodRed", FRESH)[k % 3], at((0, 0, H - .006)), .004)
    for k in range(10):                                                                                      # Sitzbank ringsum
        a0, a1 = TAU * k / 10 + .01, TAU * (k + 1) / 10 - .01; r0, r1 = .50, R - .055; slab(mb, [(r1 * math.cos(a), r1 * math.sin(a)) for a in (a0, (a0 + a1) / 2, a1)] + [(r0 * math.cos(a), r0 * math.sin(a)) for a in (a1, (a0 + a1) / 2, a0)], .035, FRESH if k % 2 else OLD, at((0, 0, .36)), .003)
        bit(mb, (.05, .06, .22), polar(a0, .56, .25), OLD, rz(math.degrees(a0)))
    x, y = 0, R + .17                                                                                        # Aussenofen mit Klappe, Rohr und Haube
    turn(mb, [(0, .05), (.150, .05), (.158, .07), (.158, .60), (.150, .62), (.060, .66), (.052, .66)], IRON, at((x, y, 0)), 18); [cyl(mb, polar(a, .11) + V((x, y, -.03)), polar(a, .11) + V((x, y, .06)), .014, None, IRON, 6) for a in (.6, 2.2, 3.8, 5.4)]
    cyl(mb, (x, y, .65), (x, y, 1.62), .050, None, GREY, 14); [K.ring(mb, [(.050, z), (.058, z), (.058, z + .022), (.050, z + .022)], IRON, at((x, y, 0)), 14) for z in (.70, 1.12, 1.54)]
    turn(mb, [(.098, 1.685), (.102, 1.690), (.030, 1.745), (0, 1.75)], IRON, at((x, y, 0)), 14); [bit(mb, (.010, .004, .080), polar(a, .046) + V((x, y, 1.655)), IRON, rz(math.degrees(a) + 90)) for a in (.5, 2.6, 4.7)]
    bit(mb, (.150, .012, .130), (x + .158, y, .26), IRON, rz(90)); K.handle(mb, (x + .168, y - .035, .24), (x + .168, y - .035, .29), (.030, 0, 0), .004, BRASS); [cyl(mb, (x + .05 * s, y - .19, z), (x + .05 * s, y - .10, z), .020, None, "PAL_Copper", 8) for s, z in ((-1, .18), (1, .52))]
    for i, (yy, zz, w) in enumerate(((-R - .33, .16, .62), (-R - .14, .36, .62))):                                 # Tritt
        plank(mb, (w, .200, .032), (0, yy, zz), "PAINT_A", rng, bevel=.005)
        for s in (-1, 1): plank(mb, (.032, .175, zz + .03), (s * .26, yy, (zz - .016 - .03) / 2 - .002), "PAINT_B", None, bevel=.004)
    prof = [(R - .100, .60), (R - .092, .80), (R - .080, H + .022), (R + .035, H + .026), (R + .052, H - .01), (R + .046, .62), (R + .050, .44)]    # Handtuch ueber dem Rand
    K.throw(mb, .20, .56, [(-yy, zz) for yy, zz in prof], 8, 12, .008, "PAL_WoolCream", lambda i, j: "PAL_WoolRed" if j in (1, 3, 10) else None, 4.0, .003, .010)
    c = V((-.70, -.72, 0)); staves_at(mb, c, rng)                                                            # Kuebel mit Kelle
    K.lantern(mb, H + .024, .62, at(polar(2.55, R - .025)), True, True, "PAL_EnamelBlue")
    p = polar(3.35, R - .02, H + .036); cyl(mb, p + V((0, -.17, .012)), p + V((0, .06, .006)), .009, .008, FRESH, 7); turn(mb, [(0, .0), (.030, .004), (.040, .030), (.036, .030), (.026, .010), (0, .008)], "PAL_Copper", at(p + V((0, .10, -.008))), 12)
    for a in (.3, 1.0, 2.2, 3.6, 4.1): tuft(mb, rng, polar(a, R + .07), .14, 3)
    return mb.build_object(name)


def staves_at(mb, c, rng):
    """Kleiner Holzkuebel mit Seilbuegel."""
    n = 11; R = .135; H = .24
    for k in range(n):
        a0, a1 = TAU * k / n + .012, TAU * (k + 1) / n - .012; mb.loft([[c + V((r * math.cos(a), r * math.sin(a), z)) for r, a in ((r0, a0), (r0, a1), (r0 - .014, a1), (r0 - .014, a0))] for r0, z in ((R * .86, 0), (R, H + rng.uniform(-.003, .003)))], (FRESH, OLD)[k % 2])
    turn(mb, [(0, .012), (R * .80, .012), (R * .80, .022), (0, .022)], OLD, at(c), n); [K.ring(mb, [(r, z), (r + .004, z), (r + .004, z + .018), (r, z + .018)], BRASS, at(c), 20) for r, z in ((R * .885, .045), (R * .975, .185))]
    tube(mb, spline([c + V((-R, 0, H - .03)), c + V((-R - .02, 0, H + .05)), c + V((0, .05, H + .13)), c + V((R + .02, 0, H + .05)), c + V((R, 0, H - .03))], 4), .006, "PAL_Rope", 6)


SWING_Z = 1.86        # Aufhaengung der Schaukel ueber dem Boden
def swing_bench(name="SM_Furn_swing_bench"):
    """Gestell der Hollywoodschaukel: zwei A-Boecke, Tragbalken mit Haken, gestreiftes Dach mit Volant, Getraenkebrett und Laterne am Pfosten."""
    mb = MeshBuilder(); rng = random.Random(31); K.paint("#6F8466", WHITE); xl = .94
    for s in (-1, 1):
        x = s * xl
        for t in (-1, 1): mb.beam((x, t * .58, -.28), (x, t * .055, 2.02), .078, .056, mat="PAINT_B", bevel=.007, up=(1, 0, 0))
        plank(mb, (.044, .80, .070), (x, 0, .62), "PAINT_B", None, bevel=.006); [stud(mb, (x + s * .028, t * .355, .62), (s, 0, 0), .011, .006, GREY) for t in (-1, 1)]
        for t in (-1, 1): mb.beam((x - s * .02, 0, 1.55), (x - s * .42, 0, 1.90), .050, .036, mat="PAINT_B", bevel=.005, up=(0, 1, 0)) if t > 0 else None
    plank(mb, (2 * xl + .22, .090, .110), (0, 0, SWING_Z + .10), FRESH, rng, bevel=.007, wild=.5)
    for s in (-1, 1): cyl(mb, (s * .70, 0, SWING_Z + .050), (s * .70, 0, SWING_Z + .012), .007, None, IRON, 6); K.ring(mb, [(.012, -.004), (.020, -.004), (.020, .004), (.012, .004)], IRON, at((s * .70, 0, SWING_Z), rx(90)), 12)
    # Dach: zwei Sparren je Seite, gestreifte Plane, leicht durchhaengend, Volant mit Bogenkante
    ridge = SWING_Z + .335; w = 1.10; d = .70; drop = .20
    for s in (-1, 1):
        for t in (-1, 1): mb.beam((s * (xl + .02), 0, ridge - .058), (s * (xl + .02), t * (d - .03), ridge - drop - .058), .034, .028, mat="PAINT_B", bevel=.004, up=(1, 0, 0))
        plank(mb, (.050, .040, .24), (s * xl, 0, SWING_Z + .21), "PAINT_B", None, bevel=.004)
    for t in (-1, 1): plank(mb, (2 * w - .04, .026, .030), (0, t * (d - .02), ridge - drop - .020), "PAINT_B", None, bevel=.003)
    n = 22; f = lambda u, v: V((-w + 2 * w * u, (v * 2 - 1) * d, ridge - drop * abs(v * 2 - 1) - .030 * math.sin(math.pi * abs(v * 2 - 1)) * (.35 + .65 * math.sin(math.pi * u)) + .002))
    sheet(mb, f, n, 10, .006, "PAL_WoolCream", lambda i, j: "PAL_WoolGreen" if (i // 2) % 2 else None)
    for t in (-1, 1):
        for k in range(n // 2):                                                                              # Volant: je Streifen eine Zunge
            x0, x1 = -w + 2 * w * k / (n // 2), -w + 2 * w * (k + 1) / (n // 2); m = [(x0 + .001, 0), (x1 - .001, 0), (x1 - .001, -.075), ((x0 + x1) / 2 + .032, -.108), ((x0 + x1) / 2 - .032, -.108), (x0 + .001, -.075)]
            slab(mb, m, .005, "PAL_WoolGreen" if k % 2 else "PAL_WoolCream", at((0, t * (d + .003) + (.0025), ridge - drop + .004), rx(90 - 4 * t)))
    x = xl + .03; plank(mb, (.24, .30, .022), (x + .085, -.02, .665), FRESH, rng, bevel=.004); K.mug(mb, (x + .10, -.08, .676), "PAL_EnamelRed", "PAL_FlowerWhite", 120); K.book(mb, (x + .09, .06, .676), (.13, .17, .024), "PAL_WoolBlue", rz(14))
    for s in (-1, 1):
        for t in (-1, 1): tuft(mb, rng, (s * xl, t * .55, 0), .14, 3)
    return mb.build_object(name)


def swing_seat(name="SM_Prop_SwingSeat"):
    """Schaukelbank zum Gestell, Pivot an der Aufhaengung: Latten, Rueckenlehne mit Herz, Ketten, Polster, zwei Kissen und Plaid."""
    mb = MeshBuilder(); rng = random.Random(32); K.paint("#6F8466", WHITE); z = .43 - SWING_Z; W = 1.44
    for s in (-1, 1):
        x = s * .62; plank(mb, (.046, .52, .062), (x, .0, z - .045), "PAINT_B", None, bevel=.005); mb.beam((x, .225, z - .06), (x, .330, z + .47), .046, .036, mat="PAINT_B", bevel=.005, up=(1, 0, 0))
        plank(mb, (.060, .50, .024), (s * .69, -.01, z + .235), "PAINT_A", None, bevel=.005); cyl(mb, (s * .69, -.215, z - .02), (s * .69, -.215, z + .225), .017, .014, "PAINT_B", 8); mb.beam((s * .69, .20, z + .235), (s * .64, .275, z + .235), .040, .024, mat="PAINT_B", bevel=.003, up=(0, 0, 1))
        plank(mb, (.16, .050, .040), (s * .665, -.215, z - .035), "PAINT_B", None, bevel=.004)
        for y, zz in ((-.215, z + .248), (.262, z + .15)):                                                       # Kette: Glieder abwechselnd gedreht
            a, b = V((s * .70, y, zz)), V((s * .70, 0, -.004)); L = (b - a).length; m = int(L / .046); q = (b - a).to_track_quat("Z", "Y").to_matrix().to_4x4()
            for i in range(m): tb = Matrix.Translation(a.lerp(b, (i + .5) / m)) @ q @ rz(90 * (i % 2)).to_4x4(); tube(mb, [tb @ V((.0095 * math.cos(t), 0, .029 * math.sin(t))) for t in [TAU * j / 6 for j in range(6)]], .0034, GREY, 3, closed=True)
    for i, y in enumerate((-.215, -.110, -.005, .100, .200)): plank(mb, (W, .096, .024), (0, y, z - .002), (FRESH, OLD, FRESH)[i % 3], rng, bevel=.004, wild=.5)
    lean = rx(-11.2); yb = lambda zz: .225 + (zz - z + .06) * .198 - .028
    for h, w in ((.12, .080), (.245, .110), (.385, .120)): plank(mb, (W - .04, .020, w), (0, yb(z + h), z + h), "PAINT_A", rng, lean, .004, .4)
    heart = [(0, -.036), (.032, -.002), (.034, .016), (.020, .028), (.006, .022), (0, .012), (-.006, .022), (-.020, .028), (-.034, .016), (-.032, -.002)]
    slab(mb, heart, .006, "PAL_WoolRed", at((0, yb(z + .385) - .012, z + .385), lean @ rx(90)))
    K.cushion(mb, 1.22, .42, .075, "PAL_WoolCream", at((0, -.022, z + .010)), 16, 7, .006, lambda i, j: "PAL_WoolGreen" if i % 4 == 1 else None, seed=5.0)
    for x, m, r, sd in ((-.42, "PAL_WoolRed", 8, 1.0), (.40, "PAL_WoolOchre", -10, 2.0)): K.cushion(mb, .34, .32, .11, m, at((x, .115, z + .085), rz(r) @ rx(70)) @ at((0, .15, 0)), 9, 7, .010, lambda i, j: "PAL_WoolCream" if i in (2, 6) and m == "PAL_WoolRed" else None, seed=sd, piping="PAL_WoolCream")
    return mb.build_object(name)


def rose_arch(name="SM_Furn_rose_arch"):
    """Rosenbogen: zwei Rankgitter, geschwungene Kaempfer und Dachlatten, zwei Kletterrosen, die oben zusammenwachsen; Laterne im Scheitel."""
    mb = MeshBuilder(); rng = random.Random(41); K.paint("#EFE9DA", "#EFE9DA"); hw, hd, h = .68, .27, 1.92
    for s in (-1, 1):
        for t in (-1, 1): plank(mb, (.062, .062, h + .30), (s * hw, t * hd, (h - .30) / 2), "PAINT_A", None, bevel=.006)
        for z in (.18, .55, .92, 1.29, 1.66): plank(mb, (.022, 2 * hd + .02, .034), (s * hw, 0, z), "PAINT_B", None, bevel=.003)
        for y in (-.13, 0, .13): plank(mb, (.018, .028, 1.62), (s * (hw + .018), y, .93), "PAINT_B", None, bevel=.003)
    for t in (-1, 1):                                                                                         # Bogenhoelzer aus Brettsegmenten
        n = 9; o = [polar(math.pi * k / n, 1.0) for k in range(n + 1)]; ro, ri = (hw + .10, .44), (hw + .005, .355)
        pts = [(p.x * ro[0], p.y * ro[1]) for p in o] + [(p.x * ri[0], p.y * ri[1]) for p in o[::-1]]; slab(mb, pts, .036, "PAINT_A", at((0, t * (hd + .046) + .018, h - .10), rx(90)), .003)
    for k in range(9): a = math.pi * (k + .5) / 9; p = V((math.cos(a) * (hw + .115), 0, h - .10 + math.sin(a) * .455)); mb.box((.040, 2 * hd + .30, .024), loc=tuple(p), rot=ry(90 - math.degrees(a)), mat="PAINT_A", bevel=.003)
    for s in (-1, 1):
        for j, y in enumerate((-.20, .16)):
            P = [V((s * (hw + .02), y * 1.1, -.06))]; m = 11
            for i in range(1, m + 1): z = h * .92 * i / m; P.append(V((s * (hw + .045 + .02 * math.sin(i * 1.9 + j)), y + .10 * math.sin(i * 1.15 + j * 2.0), z)))
            for i in range(1, 7 - j): a = math.radians(14 + 13 * i); P.append(V((s * math.cos(a) * (hw + .13), y * .8 + .06 * math.sin(i * 2.0 + j), h - .10 + math.sin(a) * .49)))
            rose_vine(mb, rng, spline(P, 2), 52, 15, .21, .014, lambda p, s=s: (V((s, 0, 0)) if p.z < h else V((p.x, 0, .6))).normalized())
        for a in (0, 1.6, 3.0): tuft(mb, rng, V((s * hw, 0, 0)) + polar(a, .20), .15, 3)
    cyl(mb, (0, 0, h + .335), (0, 0, h + .225), .003, None, IRON, 5); K.lantern(mb, 0, .62, at((0, 0, h + .015)), True, True, "PAL_EnamelBlue")
    return mb.build_object(name)


CHIME_Z = 1.72
def wind_chime(name="SM_Furn_wind_chime"):
    """Schaeferhaken fuer das Windspiel: geschmiedeter Stab mit Schnecke, Blattwerk und Standfuss zwischen Steinen und Lavendel."""
    mb = MeshBuilder(); rng = random.Random(51)
    P = [V((-.14, 0, -.30)), V((-.14, 0, .6)), V((-.14, 0, 1.45)), V((-.13, 0, 1.75)), V((-.06, 0, 1.90)), V((.03, 0, 1.90)), V((.09, 0, 1.83)), V((.10, 0, 1.77)), V((.13, 0, 1.755)), V((.155, 0, 1.79))]; tube(mb, spline(P, 5), .0095, IRON, 7)
    tube(mb, [V((-.14 + .05 * (1 - t / 14) * math.cos(t * .62 + 3.14) + .05, 0, 1.30 + .055 * (1 - t / 14) * math.sin(t * .62 + 3.14))) for t in range(13)], .005, IRON, 5); [slab(mb, [(0, 0), (.022, .035), (0, .085), (-.022, .035)], .004, IRON, at((-.14, .002, z), ry(sg * 38) @ rx(90))) for z, sg in ((1.12, 1), (1.05, -1), (.72, 1))]
    for k, (a, r, q) in enumerate(((.4, .11, .15), (2.3, .12, .17), (4.2, .12, .14))): chip_stone(mb, rng, (-.14 + r * math.cos(a), r * math.sin(a)), (q, .11, .09), 5, ROCKS, a + 1.5, sink=.02, ground=-.03)
    for k in range(12): a = k * 2.4; p = V((-.14, 0, -.01)) + polar(a, rng.uniform(.05, .13)); e = p + polar(a, .05) + UP * rng.uniform(.22, .32); tube(mb, [p, p.lerp(e, .5) + UP * .02, e], .0022, "PAL_GrassDry", 3); [mb.cone(.0085 - .0012 * i, .003, .016, loc=tuple(e + UP * .013 * i), mat="PAL_FlowerViolet", segs=5) for i in range(5)]
    tuft(mb, rng, (-.05, .05, 0), .16, 4)
    return mb.build_object(name)


def chime(name="SM_Prop_WindChime"):
    """Windspiel, Pivot am Haken: gedrechselte Scheibe, sechs Klangrohre in Pentatonik-Laengen, Kloeppel, Windfahne in Tannenform."""
    mb = MeshBuilder(); z = -.10; K.ring(mb, [(.007, -.0016), (.0105, -.0016), (.0105, .0016), (.007, .0016)], BRASS, at((0, 0, -.008), rx(90)), 10)
    turn(mb, [(0, z), (.062, z), (.068, z + .006), (.066, z + .016), (.050, z + .021), (0, z + .023)], RED, None, 18)
    for k in range(3): a = TAU * k / 3; tube(mb, [V((0, 0, -.016)), polar(a, .050, z + .020)], .0013, "PAL_Rope", 4)
    for k, L in enumerate((.36, .32, .285, .255, .225, .20)): a = TAU * k / 6; p = polar(a, .050); tube(mb, [p + UP * (z + .002), p + UP * (z - .035)], .0011, "PAL_Rope", 4); turn(mb, [(.0085, z - .035 - L), (.0105, z - .035 - L), (.0105, z - .035), (.0085, z - .035), (.0083, z - .045), (.0083, z - .025 - L)], BRASS, at((p.x, p.y, 0)), 9)
    tube(mb, [V((0, 0, z + .002)), V((0, 0, z - .47))], .0012, "PAL_Rope", 4); turn(mb, [(0, z - .195), (.020, z - .192), (.024, z - .184), (.020, z - .176), (0, z - .173)], FRESH, None, 14)
    fir = [(-.006, -.07), (.006, -.07), (.006, -.050), (.040, -.050), (.022, -.018), (.032, -.018), (.015, .012), (.022, .012), (0, .052), (-.022, .012), (-.015, .012), (-.032, -.018), (-.022, -.018), (-.040, -.050), (-.006, -.050)]
    slab(mb, fir, .006, "PAL_EnamelGreen", at((0, .003, z - .52), rx(90)))
    return mb.build_object(name)


def rain_barrel(name="SM_Furn_rain_barrel"):
    """Regentonne auf Feldsteinen: Eichendauben, vier Reifen, halber Deckel mit Blumentopf, Zapfhahn, Giesskanne darunter, Seerosenblatt im Wasser."""
    mb = Kit(); rng = random.Random(61); H = .98; z0 = .12
    for k in range(5): a = TAU * k / 5 + .3; chip_stone(mb, rng, tuple(polar(a, .20))[:2], (.27, .22, z0 + .035), 4, ROCKS, a, flat_top=True, ground=-.03)
    prof = [(.285, z0), (.325, z0 + .18), (.345, z0 + .40), (.335, z0 + .62), (.300, z0 + H - z0)]; staves(mb, prof, .024, 20, (DARK, OLD, DARK, FRESH), rng); turn(mb, [(0, z0 + .03), (.262, z0 + .03), (.262, z0 + .05), (0, z0 + .05)], OLD, None, 20)
    for z, r in ((z0 + .06, .299), (z0 + .24, .333), (z0 + .58, .338), (z0 + .79, .312)): hoop(mb, r, z, .032)
    pts = [(.292 * math.cos(a), .292 * math.sin(a)) for a in [math.pi * k / 12 for k in range(13)]]; slab(mb, pts, .022, FRESH, at((0, .012, H - .002)), .003); [bit(mb, (.035, .20, .018), (s * .14, .125, H + .029), OLD) for s in (-1, 1)]
    turn(mb, [(.050, 0), (.062, .085), (.070, .087), (.070, .106), (.060, .106), (.058, .088, "PAL_Dirt"), (0, .092)], "PAL_Terracotta", at((.0, .125, H + .038)), 14)
    for k in range(7): a = k * 2.4; p = V((0, .125, H + .13)) + polar(a, .022); e = p + polar(a, .05) + UP * rng.uniform(.05, .09); tube(mb, [p, e], .002, "PAL_GrassDry", 3); blossom(mb, rng, e, (polar(a) * .6 + UP).normalized(), .026, ("PAL_FlowerRose", "PAL_FlowerWhite")[k % 2], "PAL_FlowerYellow")
    for k in range(6): tuft_card(mb, rng, V((0, .125, H + .15)) + polar(k * 1.05, .045), .10, "PAL_LeafBush", (polar(k * 1.05) + UP * .6).normalized(), (.7, 1.2))
    y = -.322; cyl(mb, (0, y + .02, z0 + .17), (0, y - .055, z0 + .17), .013, None, BRASS, 9); tube(mb, [V((0, y - .045, z0 + .172)), V((0, y - .070, z0 + .165)), V((0, y - .074, z0 + .135))], .010, BRASS, 8); cyl(mb, (0, y - .035, z0 + .18), (0, y - .035, z0 + .215), .005, None, BRASS, 6); bit(mb, (.056, .010, .010), (0, y - .035, z0 + .218), BRASS)
    from assets_garden import watering_can; watering_can(mb, at((.0, -.50, 0), rz(200)))
    turn(mb, [(0, 0), (.055, .001), (.062, .004), (.055, .005), (0, .005)], "PAL_Moss", at((-.09, -.12, H - .095)), 12, wob=.05, rng=rng); blossom(mb, rng, V((-.07, -.13, H - .078)), UP, .036, "PAL_FlowerWhite", "PAL_FlowerYellow")
    for a in (.8, 2.4, 3.6, 5.7): tuft(mb, rng, polar(a, .36), .14, 3)
    moss(mb, rng, polar(2.8, .30, .06), .06)
    return mb.build_object(name)


def bird_bath(name="SM_Furn_bird_bath"):
    """Vogeltraenke: gemeisselte Steinschale auf gedrehtem Fuss, Moos am Rand, Kieselinsel, Federn und Efeu am Sockel."""
    mb = MeshBuilder(); rng = random.Random(71)
    turn(mb, [(0, -.06), (.200, -.06), (.200, .055), (.180, .070)], "PAL_RockDark", None, 8, sharp=20, phase=.2); turn(mb, [(.150, .068), (.150, .100), (.125, .125), (.090, .150), (.078, .20), (.086, .34), (.080, .46), (.066, .56), (.078, .60), (.110, .63), (.120, .66), (0, .67)], "PAL_Rock", None, 16, wob=.02, rng=rng)
    turn(mb, [(.09, .655), (.20, .690), (.300, .745), (.345, .800), (.350, .826), (.335, .838), (.300, .834), (.255, .790), (.15, .760), (0, .752)], "PAL_Rock", None, 22, wob=.022, rng=rng)
    for k in range(12): a = TAU * k / 12; bit(mb, (.050, .012, .026), polar(a, .344, .812), "PAL_RockDark", rz(math.degrees(a) + 90))
    for k in range(7): a = k * 2.1; mb.lump(rng.uniform(.020, .036), (1.2, 1, .7), tuple(V((.11, .07, .775)) + polar(a, .045 * (k > 0))), ("PAL_Rock", "PAL_RockDark", "PAL_Fieldstone")[k % 3], 1, .18, rng)
    moss(mb, rng, polar(2.5, .30, .826), .055, .35); moss(mb, rng, polar(2.9, .315, .826), .038, .35); moss(mb, rng, polar(.6, .17, .055), .06); moss(mb, rng, polar(4.0, .16, .055), .05)
    for j in range(2):
        P = [V(polar(1.2 + j * 2.4 + i * .42, .17 - .055 * min(1, i / 4) + .004 * j, .0 + .052 * i)) for i in range(11)]; tube(mb, P, .005, "PAL_Bark", 4); [tuft_card(mb, rng, p + V((p.x, p.y, 0)).normalized() * .018, .085, "PAL_LeafBush", (V((p.x, p.y, 0)).normalized() + UP * .4), (.65, 1.1)) for p in P[1:] for _ in range(2)]
    for a in (.1, 1.7, 3.1, 4.7): tuft(mb, rng, polar(a, .24), .14, 3)
    return mb.build_object(name)


def dry_stone(name="SM_Build_fence_drystone"):
    """Trockenmauer, ein Meter: drei Lagen Bruchsteine mit versetzten Fugen, Fuellsteine, Deckplatten, Moos, Mauerpfeffer und Glockenblumen in den Ritzen."""
    mb = MeshBuilder(); rng = random.Random(81); mats = ROCKS
    mb.box((.985, .20, .86), (0, 0, .12), "PAL_FieldstoneDark", .004)                                             # dunkler Kern, damit man nicht durch die Fugen schaut
    z = -.28
    for row, (h, w, cuts) in enumerate(((.33, .40, (-.5, -.17, .20, .5)), (.20, .37, (-.5, -.30, .06, .32, .5)), (.18, .34, (-.5, -.12, .18, .5)), (.15, .32, (-.5, -.34, .0, .27, .5)))):
        for s in (-1, 1):
            q = [c if abs(c) == .5 else c * s + .04 * s for c in cuts]; q.sort()
            for a, b in zip(q, q[1:]): d = w / 2 + rng.uniform(-.012, .012); chip_stone(mb, rng, ((a + b) / 2, s * d / 2), (b - a - .004, d, h - .004), 3, mats, 0 if s < 0 else math.pi, taper=(.93, .985), keep=(.86, .97), flat_top=True, ground=None, sink=-(z))
        z += h
    x = -.5
    for k, L in enumerate((.36, .30, .34)): chip_stone(mb, rng, (x + L / 2, rng.uniform(-.012, .012)), (L - .008, .39, .072), 4, ROCKS, 0, taper=(.94, .99), keep=(.86, .97), flat_top=True, ground=None, sink=-z + .004); x += L
    for p, r in (((-.30, -.17, z + .058), .070), ((-.18, -.185, z + .050), .045), ((.33, .12, z + .062), .075), ((.10, -.19, .32), .035)): K.moss(mb, rng, p, r)
    for k in range(7): p = V((.22 + .05 * k % .3, -.185, .30 + .012 * k)); e = p + V((rng.uniform(-.03, .03), -.05, rng.uniform(-.01, .05))); tube(mb, [p, e], .002, "PAL_GrassDry", 3); blossom(mb, rng, e, V((0, -1, .6)), .017, "PAL_FlowerViolet", "PAL_FlowerWhite")
    for x, s in ((-.42, -1), (-.05, -1), (.31, -1), (.40, 1), (-.25, 1)): tuft(mb, rng, (x, s * .20, 0), .15, 3)
    return mb.build_object(name)


PATIO = [fire_bowl, hot_tub, swing_bench, swing_seat, rose_arch, wind_chime, chime, rain_barrel, bird_bath, dry_stone]
