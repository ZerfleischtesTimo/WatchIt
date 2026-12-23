"""Am Wasser: Bootssteg und Ruderboot (Weiher), Fischerhaeuschen (Ufer des Sees, nur aus der Ferne und durchs Fernglas).
Pivot = Wasserspiegel (z = 0), in XY die Mitte. Pfaehle reichen WATER_DEEP unter den Pivot. Aufruf ueber tools/blender/export_lake.py."""
import math, random
from stylekit import MeshBuilder
import cozykit as K
import assets_home as H
from cozykit import V, UP, TAU, rx, ry, rz, at, plank, bit, tube, turn, cyl, sheet, slab, spline

FRESH, DARK, OLD, RED, END = "PAL_WoodFresh", "PAL_WoodDark", "PAL_WoodWeathered", "PAL_WoodRed", "PAL_WoodEnd"
IRON, GREY, ROPE = "PAL_MetalDark", "PAL_MetalGrey", "PAL_Rope"
WATER_DEEP = 1.2
DECK = .55              # Oberkante der Bretter ueber dem Wasser


def _wrap(mb, x, y, z, r, n, rng):
    for k in range(n): turn(mb, [(r, -.010), (r + .011, 0), (r, .010)], ROPE, at((x, y, z + k * .019)), 12, wob=.02, rng=rng)


def _pile(mb, rng, x, y, top, r=.062, wrap=3):
    """Rammpfahl: laeuft leicht schief, gekappter Kopf, dunkler nasser Fuss, Seilwicklung unter den Brettern."""
    dx, dy = rng.uniform(-.03, .03), rng.uniform(-.03, .03)
    K.log(mb, (x, y, -WATER_DEEP), (x + dx, y + dy, top), r * 1.12, r, rng, OLD, segs=11, bend=.010)
    turn(mb, [(r * .98, 0), (r * .75, .018), (0, .022)], END, at((x + dx, y + dy, top - .002)), 11)
    turn(mb, [(r * 1.10, -.05), (r * 1.17, -.03), (r * 1.15, .07), (r * 1.06, .09)], "PAL_Moss", at((x, y, .0)), 11, wob=.05, rng=rng)
    if wrap: _wrap(mb, x + dx * .8, y + dy * .8, DECK - .145, r * 1.06, wrap, rng)
    return V((x + dx, y + dy, top))


def jetty(name="SM_Env_Jetty"):
    """Bootssteg: 3.6 m Laufsteg, am Kopf eine breitere Plattform mit Bank, Laterne, Rettungsring, Leiter ins Wasser, Kescher, Kiste.
    Kopf bei y = -2.4, Uferende bei y = +2.4, das im Hang verschwindet."""
    rng = random.Random(41); mb = MeshBuilder(); t = .036; y0, ym, y1 = -2.40, -1.02, 2.40
    # Laengsbalken und Querhoelzer
    for x in (-.40, .40): K.log(mb, (x, ym - .10, DECK - t - .062), (x + .01, y1 - .02, DECK - t - .066), .060, .056, rng, segs=9)
    for x in (-.92, -.05, .92): K.log(mb, (x, y0 + .03, DECK - t - .062), (x, ym + .06, DECK - t - .062), .058, .055, rng, segs=9)
    for y, w in ((y0 + .22, 1.10), (ym - .18, 1.10), (.55, .62), (1.80, .60)): K.log(mb, (-w, y, DECK - t - .175), (w, y + .02, DECK - t - .170), .058, .054, rng, segs=9)

    def boards(a, b, half, seed):
        r = random.Random(seed); y = a; i = 0
        while y < b - .04:
            w = min(r.uniform(.125, .175), b - y); m = FRESH if r.random() < .14 else DARK if r.random() < .28 else OLD; L = 2 * half + r.uniform(-.05, .05); x = r.uniform(-.02, .02)
            if r.random() < .10: L -= .16; x += .08 * r.choice((-1, 1))                       # abgebrochenes Ende
            plank(mb, (L, w - .013, t), (x, y + w / 2, DECK - t / 2 + r.uniform(-.0025, .0025)), m, r, rz(r.uniform(-1.1, 1.1)))
            for sx in (-1, 1): K.stud(mb, (sx * (half - .17) + r.uniform(-.012, .012), y + w / 2 + r.uniform(-.02, .02), DECK + .001), (0, 0, 1), .0065, .003, IRON)
            y += w; i += 1
    boards(y0, ym, 1.08, 5); boards(ym, y1, .56, 6)
    # Pfaehle: Kopf vier, Lauf vier; zwei ragen hoch
    for x, y, top in ((-1.13, y0 + .22, 1.02), (1.13, y0 + .22, .92), (-1.13, ym - .18, .80), (1.13, ym - .18, 2.28), (-.64, .55, .86), (.64, .57, .70), (-.62, 1.80, .72), (.62, 1.82, .80)): _pile(mb, rng, x, y, top)
    # Laternenmast (hoher Pfahl): Ausleger zur Plattform, Sturmlaterne
    p = V((1.13, ym - .18, 0)); K.log(mb, p + V((.14, 0, 2.12)), p + V((-.50, -.10, 2.16)), .027, .021, rng, segs=9); K.log(mb, p + V((-.02, 0, 1.70)), p + V((-.33, -.07, 2.13)), .019, .016, rng, segs=8); _wrap(mb, p.x, p.y, 2.09, .064, 4, rng)
    h = p + V((-.43, -.09, 2.14)); tube(mb, spline([h + UP * .02, h - UP * .045, h + V((0, -.020, -.070)), h + V((0, 0, -.092)), h + V((0, .018, -.074))], 3), .0045, IRON, 6); K.lantern(mb, 0, 1.12, at(h - UP * (.088 + .3585), rz(18)), body="PAL_WoolGreen")
    # Rettungsring am linken Kopfpfahl
    R = at((-1.13, y0 + .325, .74), rz(8) @ rx(90)); n = 32; mats = lambda k: "PAL_SignalRed" if (k // 4) % 2 else "PAL_Enamel"
    for k in range(n // 4):
        a = [TAU * (k * 4 + j) / n for j in range(5)]; tube(mb, [R @ V((math.cos(q) * .185, math.sin(q) * .185, 0)) for q in a], .046, mats(k * 4), 10)
    tube(mb, [R @ V((math.cos(TAU * k / 24) * (.243 + .018 * math.sin(k * math.pi / 3)), math.sin(TAU * k / 24) * (.243 + .018 * math.sin(k * math.pi / 3)), 0)) for k in range(24)], .006, ROPE, 5, closed=True)
    cyl(mb, (-1.13, y0 + .24, .925), (-1.13, y0 + .36, .932), .010, .008, IRON, 8)
    # Halbstamm-Bank quer am Kopf, Wolldecke, Thermosbecher
    by = ym - .30
    for x in (-.78, -.12): K.log(mb, (x, by, DECK), (x, by, DECK + .335), .105, .098, rng, segs=12)
    plank(mb, (1.12, .30, .062), (-.45, by, DECK + .366), RED, rng, bevel=.008); plank(mb, (1.12, .036, .11), (-.45, by + .155, DECK + .30), DARK, rng)
    K.throw(mb, -.92, -.58, [(by - .175, DECK + .20), (by - .163, DECK + .385), (by - .10, DECK + .404), (by + .10, DECK + .404), (by + .187, DECK + .385), (by + .20, DECK + .16)], 8, 12, .010, "PAL_WoolOchre", K.plaid(("PAL_WoolOchre", "PAL_WoolRed", "PAL_WoolCream"), 4, 1), 3.0)
    K.mug(mb, (-.08, by - .02, DECK + .397), "PAL_Enamel", "PAL_EnamelBlue", 30)
    # Leiter ins Wasser am linken Rand, Poller-Klampe, Tauring
    for y in (-1.92, -1.56): K.log(mb, (-1.17, y, -.85), (-1.15, y, DECK + .24), .024, .022, rng, FRESH, segs=8)
    for z in (-.55, -.25, .05, .33): cyl(mb, (-1.165, -1.93, z), (-1.165, -1.55, z), .017, .016, OLD, 8)
    for y in (-.45, .05): plank(mb, (.07, .20, .045), (.50, y + .02, DECK + .045), IRON, None); bit(mb, (.045, .07, .025), (.50, y + .02, DECK + .012), IRON)
    K.coil(mb, (-.30, -.30, DECK), .115, .010, 4, rng=rng); tube(mb, spline([(.50, -.40, DECK + .05), (.62, -.42, DECK - .02), (.82, -.46, .30), (1.18, -.52, .36)], 5), .009, ROPE, 6)
    # Kescher lehnt an der Bank, Fischkiste mit Netz
    a, b = V((-.02, by - .52, DECK + .012)), V((-.30, by - .155, DECK + 1.05)); cyl(mb, a, b, .013, .011, FRESH, 8); d = (b - a).normalized(); c = b + d * .17; s = d.cross(V((0, 1, 0))).normalized()
    hoop = [c + (d * math.cos(TAU * k / 18) + s * math.sin(TAU * k / 18) * .82) * .17 for k in range(18)]; tube(mb, hoop, .007, IRON, 6, closed=True); q = d.cross(s)
    for f, w in ((.10, .86), (.21, .62), (.30, .30)): tube(mb, [c + (o - c) * w - q * f - UP * f * .35 for o in hoop[::2]], .0032, "PAL_WoolGreen", 3, closed=True)
    for k in range(0, 18, 2): tube(mb, [hoop[k]] + [c + (hoop[k] - c) * w - q * f - UP * f * .35 for f, w in ((.10, .86), (.21, .62), (.30, .30))], .0032, "PAL_WoolGreen", 3)
    kx, ky = -.72, -2.10
    for sy in (-1, 1): [plank(mb, (.52, .018, .085), (kx, ky + sy * .165, DECK + .052 + j * .098), (FRESH, OLD)[(j + (sy > 0)) % 2], rng, bevel=.003) for j in range(2)]
    for sx in (-1, 1): [plank(mb, (.018, .33, .085), (kx + sx * .25, ky, DECK + .052 + j * .098), OLD, rng, bevel=.003) for j in range(2)]
    plank(mb, (.49, .31, .014), (kx, ky, DECK + .012), DARK, None, bevel=.002)
    for k in range(6): a = V((kx - .16 + .065 * k, ky + .05 * math.sin(k * 2.1), DECK + .14 + .012 * (k % 2))); f = rz(70 + 13 * (k % 3)); tube(mb, [a + f @ V(v) for v in ((-.13, 0, .01), (-.09, 0, .012), (-.01, 0, .018), (.07, 0, .012), (.11, 0, .010))], [.004, .021, .029, .012, .006], "PAL_FishSilver", 8, flat=.62, side=UP); slab(mb, [(.10, 0), (.150, .034), (.138, 0), (.150, -.034)], .005, "PAL_Steel", at(a + UP * .009, f))
    # Ufer: Steine und Farn neben dem Laufsteg
    for x, y, z, r in ((-.78, 1.55, .20, .17), (.80, 1.40, .16, .15), (.86, 1.80, .34, .19), (-.84, 2.02, .40, .20), (-.74, 1.14, .02, .13)): mb.lump(r, (1.15, 1, .72), (x, y, z), "PAL_Rock", 2, .16, rng)
    for x, y, z in ((-.80, 1.80, .42), (.84, 2.12, .50)): K.frond_plant(mb, rng, (x, y, z), 7, .36, .11, "PAL_FernFrond")
    return mb.build_object(name)


L, B = 1.42, .60        # Boot: halbe Laenge, groesste halbe Breite

def _hull(u, g, inset=0.0):
    """Bootsschale: u 0 (Heck) .. 1 (Bug), g 0 (Kiel) .. 1 (Dollbord), eine Seite."""
    x = -L + 2 * L * u; w = 1 - max(0.0, (u - .42) / .58) ** 2.3 - .42 * max(0.0, (.42 - u) / .42) ** 1.9; b = max(B * w - inset, .012)
    keel = -.13 + .17 * abs(2 * u - 1) ** 3.2 + (.10 * max(0.0, u - .8) / .2 if u > .8 else 0); rim = .33 + .07 * (2 * u - 1) ** 2 + .09 * u ** 4
    return V((x + .13 * g * max(0.0, u - .75) / .25 - .05 * g * (u < .02), b * (.10 + .90 * g ** .62), keel + inset * .8 + (rim - keel) * g ** 1.55))


def rowboat(name="SM_Env_Rowboat"):
    """Ruderboot in Klinkerbauweise (fuenf Plankengaenge je Seite): Spiegelheck, drei Duchten, Spanten, Riemen, Bodenbretter, Laterne am Bug,
    Eimer, Decke. Liegt 13 cm tief im Wasser. Bug zeigt nach +X."""
    rng = random.Random(42); mb = MeshBuilder(); N = 14
    cols = ("PAL_EnamelGreen", "PAL_EnamelGreen", "PAL_EnamelGreen", "PAL_EnamelGreen", "PAL_Enamel"); G = [0, .24, .46, .66, .84, 1.0]
    for sy in (-1, 1):
        F = lambda p: V((p.x, sy * p.y, p.z))
        for i in range(5):                                                     # jeder Gang steht unten ueber den naechsttieferen vor
            g0, g1 = G[i] - (.03 if i else 0), G[i + 1]; o = .011
            f = lambda u, v, g0=g0, g1=g1: F(_hull(u, g0 + (g1 - g0) * v) + V((0, o * (1 - v), -.004 * (1 - v))))
            sheet(mb, f if sy > 0 else (lambda u, v, f=f: f(u, 1 - v)), N, 1, .013, cols[i])
        for k in range(9): u = .07 + .105 * k; tube(mb, [F(_hull(u, g, .020)) for g in (0.02, .2, .45, .75, .97)], .011, FRESH, 5, flat=.8)                                                      # Spanten
        tube(mb, [F(_hull(k / N, 1.0) + V((0, .004, .006))) for k in range(N + 1)], .021, RED, 8, cap=END)                                                                                        # Dollbord
        a = F(_hull(.50, 1.0)); bit(mb, (.15, .045, .03), a + V((0, 0, .035)), DARK)
        for dx in (-.022, .022): cyl(mb, a + V((dx, 0, .045)), a + V((dx, 0, .125)), .008, .007, IRON, 8)                                                                                          # Dollen
    tr = [_hull(0, g) for g in (0, .12, .3, .5, .75, 1.0)]; out = [(p.y, p.z) for p in tr] + [(-p.y, p.z) for p in reversed(tr)]                                                                  # Spiegel
    slab(mb, out, .028, RED, at((-L - .018, 0, 0), rz(90) @ rx(90)))
    tube(mb, [_hull(k / 10, 0) * 1.0 + V((0, -_hull(k / 10, 0).y, -.016)) for k in range(11)] + [V((L + .10 * g, 0, _hull(1, g).z)) for g in (.3, .6, 1.0, 1.1)], .021, DARK, 7, cap=END)          # Kiel und Steven
    # Bodenbretter ueber dem Wasserspiegel, bis an die Schale zugeschnitten (sonst steht der Weiher sichtbar im Boot)
    zf = .050; wide = lambda u: _hull(u, max(0.0, (zf - _hull(u, 0).z) / (_hull(u, 1).z - _hull(u, 0).z)) ** (1 / 1.55), .012).y; us = [k / 60 for k in range(61) if _hull(k / 60, 0).z < zf - .01]; n = 7; top = max(wide(u) for u in us)
    for i in range(n):
        a, b = -top + 2 * top * i / n + .003, -top + 2 * top * (i + 1) / n - .003
        end = lambda y: [(_hull(u, .4).x) for u in us if wide(u) >= abs(y) * .985] or [0]
        ea, eb = end(a), end(b); slab(mb, [(min(ea), a), (max(ea), a), (max(eb), b), (min(eb), b)], .016, OLD if i % 3 else FRESH, at((0, 0, zf + .0015 * (i % 2))))
    for u, w, m in ((.12, .30, RED), (.47, .21, RED), (.76, .20, RED)):                                                                                                                             # Duchten
        p = _hull(u, .66, .022); plank(mb, (w, 2 * p.y, .026), (p.x, 0, p.z + .012), m, rng, bevel=.005); [bit(mb, (.030, .030, p.z - .0), (p.x, sy * p.y * .45, p.z * .5 - .02), DARK) for sy in (-1, 1)]
    for sy, dy in ((-1, 0), (1, .02)):                                                                                                                                                             # Riemen liegen laengs
        y = sy * .24; z = .245 + dy; cyl(mb, (-1.02, y * 1.1, z), (.72, y * .70, z + .06), .016, .019, FRESH, 9); cyl(mb, (.72, y * .70, z + .06), (.90, y * .64, z + .066), .013, .013, "PAL_Leather", 8)
        slab(mb, [(-.02, -.018), (-.16, -.060), (-.42, -.062), (-.46, 0), (-.42, .062), (-.16, .060), (-.02, .018)], .014, "PAL_WoolRed", at((-.99, y * 1.1, z - .008), rz(-sy * 2.6)))
    K.throw(mb, -1.22, -.92, [(-.20, .13), (-.19, .222), (-.08, .232), (.10, .232), (.18, .222), (.19, .12)], 7, 9, .010, "PAL_WoolBlue", K.plaid(("PAL_WoolBlue", "PAL_WoolCream"), 3, 1), 5.0)
    turn(mb, [(0, .004), (.074, .004), (.078, .0), (.082, .012), (.104, .17), (.108, .176), (.104, .182), (.098, .172), (.090, .10, "PAL_Glass"), (0, .10)], "PAL_EnamelBlue", at((.36, -.10, zf + .016)), 16)   # Schoepfeimer
    tube(mb, spline([(.258, -.10, .235), (.29, -.18, .305), (.36, -.215, .325), (.43, -.18, .305), (.462, -.10, .235)], 3), .0035, IRON, 5)
    K.lantern(mb, 0, .92, at((.99, .02, .245), rz(30)), bail_up=False, body="PAL_WoolRed")
    plank(mb, (.30, .30, .020), (1.03, 0, .232), OLD, rng, bevel=.003); K.coil(mb, (-.34, .02, zf + .017), .10, .009, 3, rng=rng)
    r = V((L + .125, 0, .40)); turn(mb, [(.024, -.004), (.030, 0), (.024, .004)], IRON, at(r + V((.018, 0, -.02)), rx(90)), 10); tube(mb, spline([r + V((.02, 0, -.04)), r + V((.10, .02, -.20)), r + V((.26, .05, -.33)), r + V((.46, .06, -.39))], 5), .009, ROPE, 6)
    ob = mb.build_object(name); vs = ob.data.vertices; mid = [(min(v.co[i] for v in vs) + max(v.co[i] for v in vs)) / 2 for i in (0, 1)]
    for v in vs: v.co.x -= mid[0]; v.co.y -= mid[1]
    return ob


def footbridge(name="SM_Env_Footbridge"):
    """Steg ueber den Bach: zwei leicht gewoelbte Baumstaemme, Bretter quer, auf einer Seite Birkengelaender, Auflager aus Feldstein.
    Laeuft in X, 5.2 m lang. Pivot = Wasserspiegel, das Ufer liegt 0.14 m hoeher."""
    rng = random.Random(44); mb = MeshBuilder(); hl = 2.6; t = .042; z = lambda x: .24 + .30 * (1 - (x / hl) ** 2)     # Oberkante der Bretter
    for y in (-.40, .40):
        n = 8; pts = [V((-hl + .06 + (2 * hl - .12) * k / n, y + .012 * math.sin(k * 1.7 + y), z(-hl + .06 + (2 * hl - .12) * k / n) - t - .095)) for k in range(n + 1)]
        tube(mb, pts, [.105 - .002 * k for k in range(n + 1)], "PAL_Bark", 12, cap=END)
    x = -hl
    while x < hl - .05:
        w = min(rng.uniform(.13, .19), hl - x); c = x + w / 2; m = FRESH if rng.random() < .16 else DARK if rng.random() < .3 else OLD
        plank(mb, (w - .014, 1.10 + rng.uniform(-.05, .05), t), (c, rng.uniform(-.02, .02), z(c) - t / 2 + rng.uniform(-.002, .002)), m, rng, ry(math.degrees(math.atan(.60 * c / hl ** 2))))
        for y in (-.40, .40): K.stud(mb, (c, y + rng.uniform(-.015, .015), z(c) + .001), (0, 0, 1), .0065, .003, IRON)
        x += w
    posts = (-2.05, -.70, .70, 2.05)
    for p in posts: K.log(mb, (p, .60, z(p) - .30), (p + rng.uniform(-.02, .02), .63, z(p) + .92), .040, .034, rng, "PAL_BirchBark", segs=10); _wrap(mb, p, .625, z(p) + .83, .040, 3, rng); cyl(mb, (p, .50, z(p) - .13), (p, .66, z(p) - .13), .010, .010, IRON, 8)
    rail = [V((-2.30 + 4.6 * k / 8, .575 + .008 * math.sin(k * 2.3), z(-2.30 + 4.6 * k / 8) + .87)) for k in range(9)]; tube(mb, rail, [.036 - .0012 * k for k in range(9)], "PAL_BirchBark", 10, cap=END)
    low = [V((-2.15 + 4.3 * k / 8, .580, z(-2.15 + 4.3 * k / 8) + .45)) for k in range(9)]; tube(mb, low, .022, "PAL_BirchBark", 8, cap=END)
    for sx in (-1, 1):
        for y, r in ((-.62, .20), (-.30, .23), (.10, .21), (.45, .24), (.78, .17)): mb.lump(r, (1.1, 1, .70), (sx * (hl - .20 + rng.uniform(-.08, .08)), y, -.02), rng.choice(("PAL_Fieldstone", "PAL_FieldstoneLight", "PAL_FieldstoneDark")), 2, .14, rng)
    K.lantern(mb, z(2.05) + .93 - .36 - .02, .95, at((2.05, .74, 0)), body="PAL_WoolOchre"); cyl(mb, (2.05, .63, z(2.05) + .92), (2.05, .76, z(2.05) + .92), .007, .006, IRON, 8)
    return mb.build_object(name)


def lake_hut(name="SM_Env_LakeHut"):
    """Fischerhaeuschen auf Pfaehlen am Seeufer: Stulpschalung in Ochsenblutrot, Schindeldach, Blechkamin, Veranda mit Steg, Bank, Netze, Reusen.
    Wird aus 400 m gesehen: grosse Formen zuerst. Front (Wasser) nach -Y, 5.2 m hoch."""
    rng = random.Random(43); mb = MeshBuilder(); W, D, F, HW = 2.1, 1.75, .95, 2.35; yb = 2.0     # halbe Breite, halbe Tiefe, Boden, Wandhoehe, Haus um y = yb
    for x in (-1.9, 0, 1.9):
        for y in (yb - D + .1, yb, yb + D - .1, -.75): K.log(mb, (x, y, -WATER_DEEP), (x, y, F - .10), .13, .11, rng, OLD, segs=9)
    for x in (-1.0, 1.0):
        for y in (-2.4, -4.2): K.log(mb, (x, y, -WATER_DEEP), (x, y, F + (.55 if y < -4 else -.15)), .11, .09, rng, OLD, segs=9)
    for y in (yb - D, yb, yb + D, -.75): K.log(mb, (-W - .15, y, F - .20), (W + .15, y, F - .19), .10, .09, rng, segs=8)
    y = -4.5; r = random.Random(4)
    while y < yb + D: w = r.uniform(.17, .24); half = W + .10 if y > -1.0 else 1.05; plank(mb, (2 * half + r.uniform(-.06, .06), w - .02, .05), (0, y + w / 2, F - .025), r.choice((OLD, OLD, DARK, FRESH)), r, bevel=0); y += w
    # Waende: waagrechte Bretter, Oeffnungen ausgespart
    def wall(M, half, openings, gable=0.0):
        n = 13; h = HW / n
        for i in range(n):
            z = F + (i + .5) * h; cuts = sorted((a, b) for a, b, lo, hi in openings if lo < z < hi); x = -half
            for a, b in cuts + [(half, half)]:
                if a - x > .05: bit(mb, (a - x, .05, h + .02), M @ V(((a + x) / 2, 0, z)), "PAL_WoolRed", M.to_3x3() @ rx(4).to_3x3())
                x = b
        if gable:
            k = 7
            for i in range(k): z = F + HW + (i + .5) * gable / k; w = half * (1 - (i + .35) / k); bit(mb, (2 * w, .05, gable / k + .02), M @ V((0, 0, z)), "PAL_WoolRed", M.to_3x3() @ rx(4).to_3x3())
    front = [(-1.45, -.45, F + .85, F + 1.80), (.35, 1.25, F, F + 2.0)]; G = 1.45
    wall(at((0, yb - D, 0)), W, front, G); wall(at((0, yb + D, 0), rz(180)), W, [], G)
    wall(at((-W, yb, 0), rz(-90)), D, [(-.45, .45, F + .85, F + 1.80)]); wall(at((W, yb, 0), rz(90)), D, [(-.45, .45, F + .85, F + 1.80)])
    for x in (-W, W):
        for y in (yb - D, yb + D): bit(mb, (.15, .15, HW + .05), (x, y, F + HW / 2), "PAL_Enamel")
    # Fenster (Glas PAL_LampWarm: abends hell), Laeden, Tuer
    def window(M):
        bit(mb, (.98, .03, .93), M @ V((0, .01, F + 1.325)), "PAL_LampWarm", M.to_3x3())
        for sx in (-1, 1): bit(mb, (.09, .09, 1.05), M @ V((sx * .50, -.03, F + 1.325)), "PAL_Enamel", M.to_3x3()); bit(mb, (.40, .045, 1.0), M @ V((sx * .77, -.05, F + 1.325)), "PAL_ShingleGreen", M.to_3x3())
        for z in (.82, 1.83): bit(mb, (1.12, .10, .09), M @ V((0, -.035, F + z)), "PAL_Enamel", M.to_3x3())
        bit(mb, (.045, .05, .95), M @ V((0, -.02, F + 1.325)), "PAL_Enamel", M.to_3x3()); bit(mb, (.95, .05, .045), M @ V((0, -.02, F + 1.325)), "PAL_Enamel", M.to_3x3())
    window(at((-.95, yb - D, 0))); window(at((-W, yb, 0), rz(-90))); window(at((W, yb, 0), rz(90)))
    for k in range(5): bit(mb, (.17, .05, 1.98), (.46 + .17 * k, yb - D, F + 1.0), "PAL_ShingleGreen")
    for x in (.30, 1.30): bit(mb, (.10, .10, 2.05), (x, yb - D - .02, F + 1.02), "PAL_Enamel")
    bit(mb, (1.12, .10, .10), (.80, yb - D - .02, F + 2.06), "PAL_Enamel"); K.knob(mb, (1.12, yb - D - .03, F + 1.0), r=.03)
    # Dach: Schindelreihen, vorne ueber die Veranda gezogen
    ya, yc = yb - D - .55, yb + D + .45; sl = math.atan2(G + .02, W); run = math.hypot(G, W) + .50; rows = 11
    for sx in (-1, 1):
        for i in range(rows):
            s = (i + .5) * run / rows; c = V((sx * s * math.cos(sl), 0, F + HW + G + .14 - s * math.sin(sl) + .012)); n = 12; w = (yc - ya) / n
            for k in range(n): m = rng.choice(("PAL_Shingle", "PAL_Shingle", "PAL_WoodDark", "PAL_ShingleGreen" if rng.random() < .25 else "PAL_Shingle")); bit(mb, (run / rows + .09, w - .015, .035), c + V((0, ya + (k + .5) * w + (.5 * w if i % 2 else 0) * .5, rng.uniform(0, .012))), m, ry(math.degrees(sl) * sx + 4 * sx))
        for y in (ya + .02, yc + .06): bit(mb, (run + .05, .06, .19), V((sx * run / 2 * math.cos(sl), y, F + HW + G + .02 - run / 2 * math.sin(sl))), "PAL_Enamel", ry(math.degrees(sl) * sx))
    K.log(mb, (0, ya - .08, F + HW + G + .16), (0, yc + .14, F + HW + G + .16), .075, .07, rng, segs=8)
    cyl(mb, (1.05, yb + .5, F + HW + .4), (1.05, yb + .5, F + HW + G + .95), .11, .11, "PAL_MetalRust", 12); turn(mb, [(.12, 0), (.24, .05), (.05, .17), (0, .18)], "PAL_MetalRust", at((1.05, yb + .5, F + HW + G + 1.0)), 12)
    # Veranda: Pfosten mit Vordach, Bank, Laterne; Reusen, Fass, Netz
    for x in (-W, -.05, W): K.log(mb, (x, -.80, F), (x, -.80, F + 2.12), .065, .055, rng, segs=9)
    K.log(mb, (-W - .2, -.80, F + 2.14), (W + .2, -.80, F + 2.14), .06, .055, rng, segs=8)
    for k in range(16): bit(mb, (.285, 1.32, .035), (-W - .02 + .283 * k, -.33, F + 2.36), "PAL_Shingle" if k % 3 else "PAL_WoodDark", rx(12))
    for x in (-1.75, -.65): bit(mb, (.10, .34, .42), (x, -.02, F + .21), DARK)
    bit(mb, (1.45, .40, .06), (-1.2, -.02, F + .45), FRESH); K.lantern(mb, 0, 1.6, at((-.05, -.62, F + 1.40)), body="PAL_WoolRed")
    for i, (x, y) in enumerate(((.80, -3.9), (.55, -3.3))): 
        for k in range(5): tube(mb, [V((x + .26 * math.cos(q), y - .32 + .16 * k, F + .27 + .26 * math.sin(q))) for q in [TAU * j / 12 for j in range(12)]], .016, FRESH, 5, closed=True)
        for j in range(8): q = TAU * j / 8; tube(mb, [V((x + .26 * math.cos(q), y - .33, F + .27 + .26 * math.sin(q))), V((x + .26 * math.cos(q), y + .33, F + .27 + .26 * math.sin(q)))], .010, ROPE, 4)
    turn(mb, [(0, 0), (.22, 0), (.27, .16), (.28, .38), (.27, .58), (.22, .74), (.20, .72), (0, .70)], RED, at((1.65, -.42, F)), 14)
    for z in (.14, .56): turn(mb, [(.265, z - .03), (.288, z), (.280, z + .03)], IRON, at((1.65, -.42, F)), 14)
    ob = mb.build_object(name); vs = ob.data.vertices; mid = [(min(v.co[i] for v in vs) + max(v.co[i] for v in vs)) / 2 for i in (0, 1)]
    for v in vs: v.co.x -= mid[0]; v.co.y -= mid[1]
    return ob


ALL = [jetty, rowboat, footbridge, lake_hut]
