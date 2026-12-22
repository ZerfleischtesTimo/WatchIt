"""Vorratskiste (SM_Prop_SupplyCrate). Exportiert ueber export_godot_assets.py oder export_cozy.py."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
import cozykit as K
from cozykit import V, UP, polar, rx, ry, rz, at, plank, bit, stud, tube, turn, cyl, slab, spline

def supply_crate(name="SM_Prop_SupplyCrate"):
    """Lieferkiste der Forstzentrale (0.98 x 0.6 x 0.59 m): olive Bretter mit Eckleisten auf Kufen, Schablonen-Band mit Tanne und Strichen, Deckel mit Scharnieren und
    Ueberfallen, Seilgriffe, Blechecken; obenauf ein Lieferschein mit Bleistift. Pivot Boden-Mitte."""
    mb = MeshBuilder(); rng = random.Random(8); W, D, H, sk = .90, .58, .52, .06; T = sk + H; G = "PAL_CrateOlive"; S = "PAL_CrateStencil"; IRON, GREY, DARK = "PAL_MetalDark", "PAL_MetalGrey", "PAL_WoodDark"; Z = T - .075
    for x in (-.32, .32): mb.box((.10, D, sk), loc=(x, 0, sk / 2), mat=DARK, bevel=.006)
    bit(mb, (W - .06, D - .06, Z - sk), (0, 0, (Z + sk) / 2), DARK); bh = (Z - sk - .010) / 3
    for i in range(3):
        z = sk + bh / 2 + i * (bh + .005)
        for s in (-1, 1): plank(mb, (W, .022, bh), (0, s * (D / 2 - .011), z), G, rng, wild=.4); plank(mb, (.022, D - .046, bh), (s * (W / 2 - .011), 0, z), G, rng, wild=.4)
    for sy in (-1, 1): plank(mb, (W + .012, .020, .058), (0, sy * (D / 2 - .004), Z + .033), G)                    # Deckel: Rahmen und Bretter
    for sx in (-1, 1): plank(mb, (.020, D - .030, .058), (sx * (W / 2 - .004), 0, Z + .033), G)
    for k in range(5): plank(mb, (W + .008, (D + .006) / 5 - .004, .018), (0, -(D + .006) / 2 + (D + .006) / 5 * (k + .5), T - .009), G, rng, wild=.3)
    for sx in (-1, 1):
        for sy in (-1, 1):
            for z in (sk + .035, Z - .038): bit(mb, (.075, .004, .062), (sx * (W / 2 - .035), sy * (D / 2 + .002), z), IRON); bit(mb, (.004, .075, .062), (sx * (W / 2 + .002), sy * (D / 2 - .035), z), IRON); [stud(mb, (sx * (W / 2 - q), sy * (D / 2 + .004), z), (0, sy, 0), .006, .003, GREY) for q in (.018, .055)]; stud(mb, (sx * (W / 2 + .004), sy * (D / 2 - .050), z), (sx, 0, 0), .006, .003, GREY)
        x = sx * (W / 2 + .001); zh = sk + H * .50; bit(mb, (.012, .24, .045), (x + sx * .005, 0, zh + .03), DARK); tube(mb, spline([(x + sx * .008, -.090, zh + .03), (x + sx * .024, -.092, zh + .015), (x + sx * .029, -.060, zh - .050), (x + sx * .029, .060, zh - .050), (x + sx * .024, .092, zh + .015), (x + sx * .008, .090, zh + .03)], 3), .010, "PAL_Rope", 8); [K.ball(mb, (x + sx * .014, q * .090, zh + .032), .016, "PAL_Rope", 8, 5) for q in (-1, 1)]
    Y = -D / 2; zb = sk + bh * 1.5 + .005
    for s in (-1, 1): bit(mb, (.27, .0016, .010), (s * .225, Y - .0004, zb + .045), S); bit(mb, (.27, .0016, .010), (s * .225, Y - .0004, zb - .045), S); [bit(mb, (w, .0016, .022), (s * x, Y - .0004, zb + dz), S) for w, x, dz in ((.10, .165, .012), (.07, .265, .012), (.05, .150, -.020), (.12, .250, -.020))]
    K.ring(mb, [(.058, 0), (.066, 0), (.066, .0018), (.058, .0018)], S, at((0, Y + .0004, zb), rx(90)), 24); [slab(mb, [(-.034 + .007 * k, -.032 + .022 * k), (.034 - .007 * k, -.032 + .022 * k), (0, .010 + .016 * k)], .0018, S, at((0, Y + .0004, zb), rx(90))) for k in range(3)]
    for x in (-.27, .27):                                                                                       # Ueberfallen vorn, Scharniere hinten
        bit(mb, (.045, .007, .075), (x, Y - .0095, Z + .010), "PAL_Brass"); bit(mb, (.055, .009, .032), (x, Y - .004, Z - .040), IRON); tube(mb, [(x - .015, Y - .008, Z - .028), (x - .015, Y - .020, Z - .032), (x + .015, Y - .020, Z - .032), (x + .015, Y - .008, Z - .028)], .004, GREY, 6); K.hinge(mb, (x, D / 2 + .006, Z), rz(180), .07, .08)
    K.paper(mb, (.17, -.06, T), .15, .20, 12, "PAL_Paper", .02, 5); K.pencil(mb, (.27, -.03, T), 70, .14)
    tube(mb, spline([(-.26, .10, T + .009), (-.20, .16, T + .009), (-.12, .10, T + .009), (-.17, .02, T + .009), (-.25, .06, T + .012)], 3), .007, "PAL_Rope", 6)
    return mb.build_object(name)
