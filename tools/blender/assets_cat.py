"""Huettenkatze (godot/src/World/Cats.cs, gehoert zum Katzenkorb) in zwei Fellfarben, je drei Haltungen, und der Korb dazu.
Starre Teile wie bei den Wildtieren (assets_wildlife.py): jedes Mesh hat seinen Ursprung am Gelenk, das Spiel dreht die Knoten. Front -Y.

  SM_Fauna_Cat<Farbe>       gehen:   Body > Head, Tail, LegFL/FR/BL/BR
  SM_Fauna_Cat<Farbe>Sit    sitzen:  Body > Head, Tail
  SM_Fauna_Cat<Farbe>Sleep  schlafen (eingerollt): Body > Head
  SM_Furn_cat_basket        Weidenkorb mit Kissen, Wollknaeuel, Napf"""
import math, random
from mathutils import Vector
from stylekit import MeshBuilder
from assets_tools import ball, sweep, hull
from assets_birds import body
import cozykit as K
from cozykit import V, at, rx, ry, rz, turn, tube, spline

PALE, WHITE, EYE, GLINT, PINK = "PAL_FurCream", "PAL_Paper", "PAL_Rubber", "PAL_FlowerWhite", "PAL_Cheek"
X = Vector((1, 0, 0)); TAU = math.tau
PIVOT = {"Body": (0, 0, .24), "Head": (0, -.196, .296), "Tail": (0, .200, .250), "LegFL": (.030, -.150, .215), "LegFR": (-.030, -.150, .215), "LegBL": (.034, .148, .215), "LegBR": (-.034, .148, .215)}
SIT_PIVOT = {"Body": (0, .02, 0), "Head": (0, -.060, .318), "Tail": (.02, .110, .030)}
SLEEP_PIVOT = {"Body": (0, 0, 0), "Head": (-.052, -.088, .058)}
PARENT = {k: None if k == "Body" else "Body" for k in PIVOT}


def cat(coat, stripe, iris):
    """Teile der drei Haltungen einer Katze; coat = Fell, stripe = Streifen, iris = Augen."""
    def tabby(t0=0.0, step=4, low=128):                                                  # Streifen quer ueber den Ruecken, unten hell
        return lambda t, w: PALE if w > low + 16 else stripe if w < low - 14 and int((t + t0) * 22) % step == 0 else coat

    def head(mb, o, shut=False):
        """Kopf um das Gelenk o; Gesicht schaut nach -Y."""
        ox, oy, oz = o; P = lambda x, y, z: (ox + x, oy + y, oz + z)
        ball(mb, .054, P(0, -.030, .024), lambda j, k: stripe if j >= 8 and k % 4 == 0 else coat, 20, 12, (1.04, .94, .88), sharp=80)
        for sx in (-1, 1):
            ball(mb, .026, P(sx * .026, -.046, .008), coat, 12, 8, (1.0, .92, .84), sharp=80)                     # Backen
            ball(mb, .0165, P(sx * .0105, -.076, .0075), WHITE, 12, 8, (1.0, .84, .80), sharp=80)                  # Schnauze
            b = [P(sx * .012, -.024, .062), P(sx * .046, -.018, .040), P(sx * .030, -.006, .052), P(sx * .030, -.034, .050)]
            hull(mb, b + [P(sx * .0405, -.022, .092), P(sx * .0365, -.020, .093)], coat)                          # Ohren mit Rueckseite
            hull(mb, [P(sx * .019, -.0315, .060), P(sx * .040, -.0290, .049), P(sx * .0290, -.0365, .054), P(sx * .0372, -.0262, .082), P(sx * .0300, -.0265, .058)], PINK)
            if shut: sweep(mb, [(*P(sx * .0120, -.0795, .0290), .0016, .0016), (*P(sx * .0215, -.0770, .0250), .0020, .0020), (*P(sx * .0320, -.0690, .0300), .0012, .0012)], .001, EYE, 6, 3, sharp=80)
            else:
                e = P(sx * .0215, -.0665, .0300); ball(mb, .0125, e, iris, 12, 8, (1.0, .72, 1.0), sharp=80)
                ball(mb, .0085, (e[0] + sx * .0022, e[1] - .0045, e[2]), EYE, 10, 7, (.52, .72, 1.12), sharp=80); ball(mb, .0024, (e[0] + sx * .0050, e[1] - .0098, e[2] + .0045), GLINT, 6, 4)
            for k in range(3): tube(mb, [P(sx * .015, -.082, .0085 - .003 * k), P(sx * .040, -.080, .0100 - .006 * k), P(sx * .066, -.066, .0070 - .010 * k)], [.0007, .0006, .0003], PALE, 4)
        ball(mb, .0125, P(0, -.074, -.004), WHITE, 10, 6, (1.0, .8, .62), sharp=80)                                # Kinn
        hull(mb, [P(-.0070, -.0885, .0165), P(.0070, -.0885, .0165), P(0, -.0920, .0085), P(-.0050, -.0800, .0170), P(.0050, -.0800, .0170), P(0, -.0800, .0070)], PINK)
        for x in (-.013, 0, .013): sweep(mb, [(*P(x * .75, -.0730, .054), .0018, .0022), (*P(x, -.0600, .0640), .0030, .0030), (*P(x * 1.1, -.0440, .0700), .0015, .0022)], .002, stripe, 6, 2, side=X, sharp=80)   # Stirnzeichnung

    def paw(x, y, z=.012): return [(x, y, z, .0160, .0130), (x, y - .022, z - .001, .0150, .0112), (x, y - .034, z - .003, .0090, .0070)]
    toes = lambda n: (lambda j, k: PALE if j >= n else coat)

    def trunk(mb):
        body(mb, [(-.188, .262, -34, .034, .042, .050), (-.145, .250, -18, .050, .054, .070), (-.070, .242, -3, .056, .056, .076), (.030, .244, 0, .058, .056, .068), (.125, .247, 8, .058, .058, .066), (.182, .238, 28, .043, .046, .052)],
             tabby(), 20, 4, nose=(0, -.214, .275), tail=(0, .212, .236))
        sweep(mb, [(0, -.150, .262, .042, .050), (0, -.182, .284, .038, .043), (0, -.208, .306, .036, .038), (0, -.222, .318, .030, .030)], .03, lambda j, k: coat, 16, 3, side=X, sharp=80)
        ball(mb, .030, (0, -.186, .240), PALE, 14, 8, (.92, .62, 1.30), sharp=80)                                  # heller Latz

    def tail(mb): n = 14; sweep(mb, [(0, .185, .246, .0170, .0170), (0, .225, .262, .0155, .0155), (0, .268, .300, .0150, .0150), (0, .288, .360, .0148, .0148), (0, .280, .420, .0145, .0145), (0, .290, .470, .0130, .0130), (0, .306, .492, .0060, .0060)], .015, lambda j, k: PALE if j > 20 else stripe if j % 4 == 1 else coat, n, 4, side=X, sharp=80)

    def front(mb, sx): x = sx * .031; sweep(mb, [(x * .85, -.146, .240, .020, .030), (x, -.150, .185, .0205, .0270), (x, -.148, .120, .0155, .0185), (x, -.150, .060, .0135, .0145), (x, -.153, .024, .0145, .0140), *paw(x, -.162)], .01, toes(13), 12, 3, side=X, sharp=80)

    def back(mb, sx):
        x = sx * .036; ball(mb, .050, (x, .138, .206), coat, 14, 9, (.62, 1.0, 1.10), sharp=80)
        sweep(mb, [(x, .132, .180, .023, .038), (x * 1.05, .142, .135, .0195, .0270), (x * 1.05, .172, .090, .0135, .0165), (x * 1.05, .176, .045, .0125, .0135), (x * 1.05, .166, .018, .0140, .0140), *paw(x * 1.05, .148)], .01, toes(13), 12, 3, side=X, sharp=80)

    def sit(mb):
        sweep(mb, [(0, .100, .040, .046, .036), (0, .080, .075, .070, .062), (0, .045, .130, .071, .072), (0, .005, .195, .060, .062), (0, -.030, .250, .047, .049), (0, -.052, .290, .038, .040), (0, -.062, .322, .032, .032)], .05, lambda j, k: stripe if j % 5 == 2 and j < 22 and not 6 <= k <= 14 else coat, 20, 4, side=X, sharp=80)
        ball(mb, .038, (0, -.052, .220), PALE, 14, 9, (.86, .62, 1.55), sharp=80)
        for sx in (-1, 1):
            ball(mb, .056, (sx * .050, .030, .062), coat, 16, 10, (.66, 1.20, 1.02), sharp=80)
            sweep(mb, [(sx * .060, .040, .016, .015, .015), (sx * .061, -.010, .014, .0165, .0140), *paw(sx * .061, -.040)], .01, toes(3), 12, 3, side=X, sharp=80)
            sweep(mb, [(sx * .025, -.030, .205, .020, .026), (sx * .027, -.052, .140, .0165, .0200), (sx * .026, -.062, .070, .0140, .0150), (sx * .025, -.066, .026, .0145, .0145), *paw(sx * .025, -.076)], .01, toes(10), 12, 3, side=X, sharp=80)

    def sit_tail(mb): sweep(mb, [(.010, .100, .030, .016, .016), (.050, .118, .020, .0155, .0155), (.096, .085, .0165, .0150, .0150), (.110, .025, .0155, .0145, .0145), (.098, -.040, .0150, .0140, .0140), (.066, -.088, .0145, .0130, .0130), (.030, -.108, .0120, .0070, .0070)], .015, lambda j, k: PALE if j > 19 else stripe if j % 4 == 1 else coat, 12, 4, sharp=80)

    def curl(mb):
        """Eingerollt: der Rumpf liegt als offener Ring, der Schwanz schliesst ihn vorn."""
        R = .078; ring = lambda a, r, z, hw, hh: (r * math.cos(math.radians(a)), r * math.sin(math.radians(a)), z, hh, hw)   # sweep: erst senkrecht (side), dann quer
        sweep(mb, [ring(-62, R, .040, .034, .034), ring(-40, R, .054, .060, .052), ring(0, R, .060, .070, .060), ring(50, R * 1.02, .062, .072, .062), ring(100, R * 1.02, .061, .070, .061), ring(150, R, .058, .064, .057), ring(195, R * .98, .054, .052, .050), ring(222, R * 1.05, .054, .040, .042)], .05,
              lambda j, k: stripe if j in (9, 13, 17, 18, 25) and 2 <= k <= (7 if j % 2 else 5) else PALE if 12 <= k <= 14 and j > 20 else coat, 20, 4, side=(0, 0, 1), sharp=80)
        ball(mb, .066, (.004, .004, .046), coat, 16, 9, (1.0, 1.0, .74), sharp=80)
        sweep(mb, [ring(-28, .100, .046, .020, .020), ring(-38, .128, .034, .0185, .0185), ring(-58, .143, .021, .0170, .0170), ring(-85, .142, .019, .0160, .0160), ring(-108, .146, .018, .0155, .0155), ring(-130, .150, .017, .0140, .0140), ring(-146, .148, .016, .0070, .0070)], .015, lambda j, k: PALE if j > 19 else stripe if j % 4 == 1 else coat, 12, 4, sharp=80)
        for a, z in ((-104, .020), (-92, .022)): sweep(mb, [ring(a + 34, .098, z + .012, .013, .013), ring(a + 14, .112, z, .0135, .0125), ring(a, .116, z - .002, .0150, .0120), ring(a - 10, .116, z - .004, .0080, .0070)], .01, toes(4), 10, 3, sharp=80)

    H, SH, LH = PIVOT["Head"], SIT_PIVOT["Head"], SLEEP_PIVOT["Head"]
    return ({"Body": trunk, "Head": lambda mb: head(mb, H), "Tail": tail, "LegFL": lambda mb: front(mb, 1), "LegFR": lambda mb: front(mb, -1), "LegBL": lambda mb: back(mb, 1), "LegBR": lambda mb: back(mb, -1)},
            {"Body": sit, "Head": lambda mb: head(mb, SH), "Tail": sit_tail}, {"Body": curl, "Head": lambda mb: head(mb, LH, True)})


MODELS = {}
for _n, _c in (("Ginger", cat("PAL_FurGinger", "PAL_FurRust", "PAL_FlowerYellow")), ("Grey", cat("PAL_FurSlate", "PAL_FurSoot", "PAL_LeafBirch"))):
    MODELS |= {f"SM_Fauna_Cat{_n}": (_c[0], PIVOT, PARENT), f"SM_Fauna_Cat{_n}Sit": (_c[1], SIT_PIVOT, {k: PARENT[k] for k in SIT_PIVOT}), f"SM_Fauna_Cat{_n}Sleep": (_c[2], SLEEP_PIVOT, {k: PARENT[k] for k in SLEEP_PIVOT})}
TURN = {f"SM_Fauna_Cat{_n}Sleep": {"Head": (12, 30, 38)} for _n in ("Ginger", "Grey")}   # Kopf liegt zur Seite (Grad um X, Y, Z)


def cat_basket(name="SM_Furn_cat_basket"):
    """Ovaler Weidenkorb: geflochtene Reihen um Staken, dicker Zopfrand, vorn tiefer zum Einsteigen; gemustertes Kissen, Wollknaeuel mit Faden, Napf mit Milch,
    Stoffmaus und ein Namensschild an der Schnur."""
    mb = MeshBuilder(); rng = random.Random(77); A, B, c = .300, .235, V((-.05, .02, 0)); n = 44
    P = lambda a, r, z: c + V((A * r * math.cos(a), B * r * math.sin(a), z))
    low = lambda a: 1 - .52 * max(0.0, math.cos(a + TAU / 4)) ** 3                                             # vorn (-Y) niedriger
    turn(mb, [(0, .004), (.90, .004), (.94, .012), (.90, .022), (0, .022)], "PAL_WoodDark", at(c) @ K.Matrix.Diagonal((A, B, 1, 1)), 36)
    rows = 8
    for r in range(rows):                                                                                       # Weidenruten vor und hinter den Staken
        f = r / (rows - 1); pts = [P(TAU * k / n, .95 + .10 * f + (.022 if (k + r) % 2 else -.022), .018 + .128 * f * low(TAU * k / n)) for k in range(n)]
        sweep(mb, [(*p, .0082, .0092) for p in pts], .008, "PAL_Rope" if r % 3 else "PAL_WoodFresh", 6, 1, side=(0, 0, 1), closed=True)
    for w in range(2):                                                                                          # Zopfrand
        pts = [P(TAU * k / 88, 1.055 + .030 * math.cos(TAU * k / 8 + w * math.pi), .150 * low(TAU * k / 88) + .008 + .009 * math.sin(TAU * k / 8 + w * math.pi)) for k in range(88)]
        sweep(mb, [(*p, .0115, .0115) for p in pts], .011, "PAL_Rope", 7, 1, side=(0, 0, 1), closed=True)
    turn(mb, [(0, .024, "PAL_WoolCream"), (.70, .024), (.88, .040, "PAL_WoolRed"), (.89, .058, "PAL_WoolCream"), (.84, .070, "PAL_WoolRed"), (.74, .079, "PAL_WoolCream"), (.66, .080, "PAL_WoolRed"), (.40, .072), (0, .066)], "PAL_WoolCream", at(c) @ K.Matrix.Diagonal((A, B, 1, 1)), 36, sharp=80)   # Kissen, eingelegen
    w = V((.262, -.175, .036)); ball(mb, .036, w, "PAL_WoolBlue", 16, 10, sharp=80)                             # Wollknaeuel mit gewickeltem Garn
    for k in range(7):
        ax = V((rng.uniform(-1, 1), rng.uniform(-1, 1), rng.uniform(-1, 1))).normalized(); u = ax.orthogonal().normalized(); v = ax.cross(u)
        sweep(mb, [(*(w + (u * math.cos(TAU * q / 16) + v * math.sin(TAU * q / 16)) * .0355 + ax * .006 * (k % 3 - 1)), .0028, .0028) for q in range(16)], .003, "PAL_WoolBlue", 5, 1, closed=True)
    tube(mb, spline([w + V((-.030, -.006, -.026)), (.200, -.215, .003), (.140, -.200, .003), (.110, -.225, .003), (.060, -.215, .003)], 4), .0026, "PAL_WoolBlue", 5)
    b = at((.285, .075, 0)); turn(mb, [(0, 0), (.052, 0), (.058, .006), (.060, .034), (.054, .036), (.048, .012), (0, .010)], "PAL_EnamelRed", b, 22); turn(mb, [(0, .024), (.0515, .024), (.0515, .026), (0, .0265)], "PAL_FlowerWhite", b, 22)
    m = V((-.045, -.040, .092)); ball(mb, .020, m, "PAL_WoolCream", 12, 7, (1.5, .9, .8), sharp=80); [ball(mb, .008, m + V((-.024, s * .010, .010)), "PAL_WoolRed", 8, 5, (.4, 1, 1), sharp=80) for s in (-1, 1)]; tube(mb, spline([m + V((.028, 0, 0)), m + V((.055, .012, -.006)), m + V((.080, -.004, -.002))], 3), .0022, "PAL_WoolRed", 5)
    M = at((-.050, -.262, .040), rx(8)); mb_tag = [(-.045, -.016), (.045, -.016), (.050, 0), (.045, .016), (-.045, .016)]; K.slab(mb, mb_tag, .006, "PAL_WoodFresh", M @ at((0, 0, 0), rx(90)), .0015)
    for sx in (-1, 1): tube(mb, [(-.050 + sx * .034, -.258, .052), (-.050 + sx * .040, -.232, .080)], .0018, "PAL_Rope", 4)
    from assets_furn import _fit
    return _fit(mb.build_object(name), "cat_basket")
