"""Abes Pickup (SM_Veh_Pickup), ein erfundener Arbeitspickup der 60er. Exportiert ueber export_vehicle.py (und export_godot_assets.py).
Pivot Boden-Mitte, Front -Y, +X = Fahrerseite. Lack PAINT_A, Zierteile (Dach, Seitenband, Heckstange, Schrift) PAINT_B.
Karosserie als gewoelbte Schalen (Seitenwand mit Sicken, Radlauf aus dem Umriss geschnitten), echte Tuerfugen, offener Innenraum,
Ladeflaeche mit Brettern und Ladung. Formbausteine aus assets_tools.py."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder, hex_to_lin
from assets_tools import (TAU, skin, oval, turn, bead, ball, sweep, rbox, plate, arc, rrect, circle, at, facing, screw, rivet, text, tree_of, patch, done, gbox, ring_band, torus,
                          _rot, _board, FACE_FRONT, FACE_BACK, ALONG_X, ALONG_NEG_X, ALONG_NEG_Y)

A, B, DK, CR, ST, RB = "PAINT_A", "PAINT_B", "PAL_MetalDark", "PAL_Chrome", "PAL_Steel", "PAL_Rubber"
RUST, WOOD, LEA = "PAL_MetalRust", "PAL_WoodWeathered", "PAL_Leather"
AXLES = (-1.45, 1.35); R_WHEEL, X_WHEEL, R_ARCH = .36, .755, .445
Z_BELT = 1.10

# --- Karosserieform ---------------------------------------------------------------------------
def hood_z(y):
    """Hoehe der Haubenkante entlang der Laenge: fast eben, vorn weich abfallend."""
    t = max(0.0, (-1.55 - y) / .83); return 1.142 - .030 * t - .075 * t ** 7

def side_x(z, y):
    """Halbe Karosseriebreite: Bauch in der Mitte, Seitenband zwischen zwei Sicken, unten eingezogen, Bug gerundet."""
    x = .862 + .020 * math.sin(math.pi * min(1, max(0, (z - .42) / .74)))
    if .835 < z < .957: x -= .010
    if z > .957: x -= .034 * ((z - .957) / .15) ** 2
    if y < -2.10: x -= .095 * ((-2.10 - y) / .28) ** 2.2
    return x

def arch_cols(yc, y0, y1, extra=()):
    """Laengsstuetzstellen einer Seitenwand mit Radlauf: [(y, Unterkante z)]."""
    out = [(yc - R_ARCH * math.cos(math.radians(a)), R_WHEEL + R_ARCH * math.sin(math.radians(a))) for a in (12, 24, 40, 58, 74, 90, 106, 122, 140, 156, 168)]
    lo = out[0][0] - .003; hi = out[-1][0] + .003
    return [(y, .45) for y in (y0, *[e for e in extra if e < lo], lo)] + out + [(y, .45) for y in (hi, *[e for e in extra if e > hi], y1)]

def side_shell(mb, sx, cols, inner=.045, top=None, band=True):
    """Seitenwand als geschlossene Schale entlang Y. top(y) = zusaetzliche Punkte nach innen [(x, z)] vor der Oberkante."""
    zs = [Z_BELT, 1.075, 1.030, .961, .953, .840, .831, .700, .560, .45]; rings = []; nt = len(top(cols[0][0])) if top else 0
    for y, zb in cols:
        drop = hood_z(y) - hood_z(-1.0) if top else 0.0
        o = [(side_x(z, y), z + (drop if z > 1.0 else 0)) for z in zs]; m = len(o)
        o = [(x, max(z, zb + (m - 1 - i) * .002)) for i, (x, z) in enumerate(o)]
        ring = (top(y) if top else []) + o + [(o[-1][0] - .012, zb), (o[-1][0] - inner, zb + .012), (o[0][0] - inner, (o[0][1] - .040) if top else Z_BELT)]
        rings.append([(sx * x, y, z) for x, z in ring])
    return skin(mb, rings, (lambda j, k: B if band and nt + 3 <= k <= nt + 5 else A), 38)

def panel(mb, sx, outline, t, mat, p, n, holes=(), **kw):
    """Platte in Seitenansicht (y, z-Hoehe ab p) auf der Seite sx; fuer -X gespiegelt."""
    f = (lambda q: q) if sx > 0 else (lambda q: [(-a, b) for a, b in q][::-1])
    plate(mb, f(outline), t, mat, facing(p, n), holes=[f(h) for h in holes], **kw)

def wheel(mb, M, segs=20):
    """Rad entlang lokal Z (aussen = +Z): Reifen mit Laengsrillen und Stollen, Stahlfelge mit Loechern, Chromkappe, Radmuttern."""
    r = R_WHEEL
    tyre = [(.205, -.080), (.262, -.102), (.312, -.100), (.340, -.086), (.347, -.030), (.338, -.026), (.338, .026), (.347, .030), (.340, .086), (.312, .100), (.262, .102), (.216, .092), (.205, .060)]
    skin(mb, [[(a * math.cos(TAU * i / segs), a * math.sin(TAU * i / segs), b) for a, b in tyre] for i in range(segs)], RB, 50, closed=True, M=M)
    for i in range(16):                                                                             # Stollen, links und rechts versetzt
        for s in (-1, 1):
            Q = M @ _rot("Z", 360 / 16 * (i + (.5 if s > 0 else 0))).to_4x4() @ at((r - .014, 0, s * .062)); lug(mb, Q)
    ring_band(mb, .262, .0035, .022, .1005, "PAL_CrateStencil", M, segs)      # Weisswandstreifen
    turn(mb, [(.215, -.080), (.222, .088), (.214, .094), (.205, .086), (.196, .040), (.150, .030), (.110, .046), (.0, .046)], B, segs, M, sharp=34)
    for i in range(8): turn(mb, [(.0165, 0), (.0165, .0015), (0, .0015)], DK, 8, M @ _rot("Z", 45 * i + 10).to_4x4() @ at((.172, 0, .0365), _rot("Y", 12)))
    turn(mb, [(.098, .044), (.098, .056), (.088, .068), (.060, .076), (.030, .078), (.024, .084), (0, .086)], CR, 18, M, sharp=30)

def lug(mb, Q):
    """Ein Profilstollen: Keil ohne Unterseite im Reifen."""
    a, b = .0135, .031; skin(mb, [[(x, y * k, z * k) for y, z in ((-.027, -b), (.027, -b), (.027, b), (-.027, b))] for x, k in ((-a, 1.0), (a, .86))], RB, 20, M=Q)

def pickup(name="SM_Veh_Pickup"):
    mb = MeshBuilder(); rng = random.Random(6)
    # Fahrgestell: Laengs- und Quertraeger, Achsen mit Blattfedern, Differential, Auspuff
    for sx in (-1, 1):
        gbox(mb, (.075, 4.62, .13), (sx * .42, 0, .485), DK)
        for y in AXLES:
            for k in range(3): gbox(mb, (.055, .80 - .2 * k, .013), (sx * .53, y, .405 - .0135 * k), DK)
    for y in (-2.20, -.85, .45, 2.25): gbox(mb, (.84, .09, .10), (0, y, .49), DK)
    for y in AXLES: turn(mb, [(.042, -.70), (.042, .70)], DK, 10, at((0, y, R_WHEEL), ALONG_X))
    ball(mb, .125, (0, 1.35, R_WHEEL), DK, 12, 8, (1, .9, 1)); turn(mb, [(.034, 0), (.034, 2.55)], ST, 8, at((0, 1.28, .43), ALONG_NEG_Y))
    sweep(mb, [(-.30, -.70, .40), (-.30, .10, .37), (-.30, 1.00, .37), (-.60, 1.90, .40), (-.66, 2.40, .40)], .028, RUST, 8, 2); turn(mb, bead(.075, -.26, .26, .02), RUST, 12, at((-.30, .30, .37), ALONG_NEG_Y))
    for y in AXLES:
        for sx in (-1, 1): wheel(mb, at((sx * X_WHEEL, y, R_WHEEL), ALONG_X if sx > 0 else ALONG_NEG_X))

    # Seitenwaende: Kotfluegel, Tuer, Kabinenecke, Ladeflaeche; dazwischen offene Fugen
    gut = lambda y: [(.605, hood_z(y) - .045), (.612, hood_z(y) - .004), (.700, hood_z(y) + .002), (.790, hood_z(y) - .012)]
    for sx in (-1, 1):
        side_shell(mb, sx, arch_cols(-1.45, -2.380, -.884, (-2.345, -2.29, -2.21, -2.10, -.920)), top=gut)
        side_shell(mb, sx, [(-.876, .45), (-.840, .45), (.330, .45), (.366, .45)]); side_shell(mb, sx, [(.374, .45), (.474, .45)])
        side_shell(mb, sx, arch_cols(1.35, .505, 2.395, (.545, 2.36)), .085)
        gbox(mb, (.030, .10, .62), (sx * .800, -.880, .78), DK); gbox(mb, (.030, .10, .62), (sx * .800, .370, .78), DK); gbox(mb, (.030, .05, .60), (sx * .790, .490, .77), DK)      # dunkel hinter den Fugen
        gbox(mb, (.10, 1.30, .075), (sx * .800, -.21, .420), DK)                                   # Schweller mit Trittbrett
        for yc in AXLES:                                                                            # Radlaufwulst und Radkasten
            c, s = lambda a, r: yc - r * math.cos(math.radians(a)), lambda a, r: R_WHEEL + r * math.sin(math.radians(a)); An = [11, 24, 40, 58, 74, 90, 106, 122, 140, 156, 169]
            sweep(mb, [(sx * (side_x(s(a, R_ARCH), 0) - .003), c(a, R_ARCH), s(a, R_ARCH)) for a in An], .014, A, 6, 1, sharp=80)
            Ai = An[::2]; xi = .44 if yc < 0 else .585; skin(mb, [[(sx * x, c(a, r), s(a, r)) for x, r in ((xi, .432), (.845, .432), (.845, .441), (xi, .441))] for a in Ai], DK, 40)
            plate(mb, [(c(a, .441), s(a, .441)) for a in Ai], .012, DK, Matrix(((0, 0, 1, sx * xi), (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
        for z in (.957, .835):                                                                      # Chromleisten an den Sicken
            for y0, y1 in ((-2.22, -.892), (-.868, .358), (.512, 2.37)):
                sweep(mb, [(sx * (side_x(z + .006, y) + .001), y, z) for y in ((y0, -2.10, -1.9, y1) if y0 < -2 else (y0, y1))], .0065, CR, 4, 1, sharp=20)
    gbox(mb, (1.56, 1.22, .50), (0, -1.52, .82), DK)                                               # Motorraum (dunkel, gegen Durchblick)

    # Motorhaube mit Mittelsicke, vorn heruntergezogen; Windlauf mit Lueftungsschlitzen
    xs = [-.598, -.560, -.420, -.220, -.075, -.045, 0, .045, .075, .220, .420, .560, .598]; rows = []
    for y in (-2.392, -2.378, -2.34, -2.26, -2.10, -1.75, -1.35, -.945):
        crown = .046 * min(1, (y + 2.41) / .25); top = [(x, y - .030 * (1 - (x / .6) ** 2) * (y < -2.2), hood_z(y) + crown * (1 - (x / .6) ** 2) + (.012 if abs(x) < .06 else 0) * min(1, crown / .03)) for x in xs]
        rows.append(top + [(.590, y, hood_z(y) - .030), (-.590, y, hood_z(y) - .030)])
    skin(mb, rows, A, 34)
    rbox(mb, (1.50, .090, .050), (0, -.893, 1.137), A, .014, 1)
    for i in range(14): gbox(mb, (.055, .040, .004), ((i - 6.5) * .082, -.900, 1.1625), DK)
    turn(mb, [(.034, 0), (.034, .006), (.026, .011), (0, .012)], CR, 16, facing((0, -2.4060, 1.066), (0, -1, .35))); text(mb, "T", .034, facing((0, -2.4180, 1.070), (0, -1, .35)), B, .18, .003)
    sweep(mb, [(0, -2.37, 1.137, .010, .006), (0, -2.20, 1.196, .012, .014), (0, -2.02, 1.205, .006, .010), (0, -1.86, 1.199, .003, .004)], .01, CR, 6, 2, side=(1, 0, 0))      # Haubenfigur

    # Bug: Frontmaske mit Grill, runden Scheinwerfern, Blinkern, Stossstange, Kennzeichen
    F = at((0, -2.360, .800), FACE_FRONT); mask = [(-.770, -.170), (.770, -.170), (.785, -.120), (.785, .175), (.745, .222), (-.745, .222), (-.785, .175), (-.785, -.120)]
    plate(mb, mask, .045, A, F, holes=[rrect(.90, .250, .050, 3, 0, .030), circle(.615, .045, .118, 16), circle(-.615, .045, .118, 16)], ch=.007, sharp=30)
    gbox(mb, (1.52, .010, .36), (0, -2.352, .825), DK)
    for i in range(6): sweep(mb, [(x, -2.392 - .020 * (1 - (x / .45) ** 2), .725 + i * .0415) for x in (-.445, -.25, 0, .25, .445)], .0085, CR, 6, 1, ry=.006, side=(0, 0, 1))
    for x in (-.225, 0, .225): gbox(mb, (.014, .024, .245), (x, -2.383, .830), CR)
    sweep(mb, [(x, -2.408, .830 + z) for x, z in rrect(.915, .264, .055, 3)], .009, CR, 6, 1, closed=True)
    for sx in (-1, 1):
        L = at((sx * .615, -2.400, .845), ALONG_NEG_Y); turn(mb, [(.116, -.020), (.130, .004), (.128, .018), (.116, .026), (.106, .016), (.100, -.006)], CR, 22, L, sharp=50)
        turn(mb, [(.102, -.010), (.101, .004), (.088, .018), (.055, .029), (0, .034)], "PAL_RadioFace", 20, L, sharp=70)
        for k in (-2, -1, 0, 1, 2): gbox(mb, (.0030, .0030, .13 - abs(k) * .022), (sx * .615 + k * .030, -2.4325 + abs(k) * .0052, .845), "PAL_FlowerWhite")
        turn(mb, [(.034, 0), (.034, .010), (.026, .018), (0, .020)], "PAL_FlowerYellow", 12, at((sx * .615, -2.404, .672), ALONG_NEG_Y)); turn(mb, [(.034, 0), (.042, .002), (.042, .010), (.034, .012)], CR, 12, at((sx * .615, -2.404, .672), ALONG_NEG_Y))
    def bumper(y, s, mat, w):
        sec = [(-.075, 0), (-.060, .032), (-.020, .040), (0, .026), (.020, .040), (.060, .032), (.075, 0), (.050, -.012), (-.050, -.012)]
        skin(mb, [[(x, y + s * (d - back), .575 + z * h) for z, d in sec] for x, back, h in ((-w, .17, .70), (-w + .02, .10, .92), (-w + .10, .035, 1), (-.45, .006, 1), (0, 0, 1), (.45, .006, 1), (w - .10, .035, 1), (w - .02, .10, .92), (w, .17, .70))], mat, 45)
    bumper(-2.490, -1, CR, .950); bumper(2.480, 1, B, .940)
    for sx in (-1, 1):
        rbox(mb, (.060, .050, .165), (sx * .32, -2.520, .585), CR, .018, 2); gbox(mb, (.06, .16, .07), (sx * .42, -2.39, .55), DK); gbox(mb, (.06, .16, .07), (sx * .42, 2.38, .55), DK)
    for y, s, M in ((-2.531, -1, FACE_FRONT), (2.521, 1, FACE_BACK)):
        plate(mb, rrect(.300, .110, .010, 2), .004, "PAL_CrateStencil", at((0, y, .580), M)); text(mb, "KR 64", .054, at((0, y + s * .004, .580), M), "PAL_WoolBlue", .16, .0010)

    # Kabine: Boden, Rueckwand, Rahmen mit Scheiben, Dach
    gbox(mb, (1.60, 1.34, .040), (0, -.20, .490), DK); gbox(mb, (1.58, .035, .64), (0, -.850, .80), DK); gbox(mb, (1.66, .040, .640), (0, .452, .780), A)
    H = .545
    for sx in (-1, 1):
        n = Vector((sx * H, 0, .105)).normalized(); p = Vector((sx * .806, 0, 1.095)); h = H * 1.018
        out = [(-.845, 0), (.455, 0), (.405, h), (-.560, h)]; vent = [(-.735, .055), (-.520, .055), (-.520, h - .055), (-.545, h - .055)]; win = [(-.485, .055), (.300, .055), (.275, h - .055), (-.485, h - .055)]
        panel(mb, sx, out, .036, A, p, n, [vent, win], sharp=0); 
        for q in (vent, win): panel(mb, sx, q, .006, "PAL_Glass", p + n * .012, n); 
        f = [(p + n * .038 + Vector((0, a, 0)) + Vector((-sx * .105, 0, H)).normalized() * b) for a, b in win]; sweep(mb, f, .0075, RB, 4, 1, closed=True)
        g = [(p + n * .038 + Vector((0, a, 0)) + Vector((-sx * .105, 0, H)).normalized() * b) for a, b in vent]; sweep(mb, g, .0065, CR, 4, 1, closed=True)
        for y, yt, r in ((-.852, -.565, .036), (.448, .400, .036)): sweep(mb, [(sx * .808, y, 1.085), (sx * .704, yt, 1.640)], r, A, 10, 1, sharp=80)
        sweep(mb, [(sx * .752, -.60, 1.632), (sx * .772, -.30, 1.634), (sx * .772, .20, 1.634), (sx * .752, .44, 1.632)], .009, CR, 5, 1)       # Regenrinne
    for y0, y1, w0, w1, s, wn in ((-.868, -.578, .775, .675, -1, (.735, .640)), (.466, .416, .775, .675, 1, (.560, .540))):               # Front- und Heckscheibe
        p = Vector((0, y0, 1.115)); d = Vector((0, y1 - y0, .525)); h = d.length; n = Vector((0, s * d.z, -s * d.y)).normalized(); M = facing(p, n); M = Matrix.Translation(-n * .018) @ M
        lo, hi = (.045, h - .045) if s < 0 else (.075, h - .10); hole = [(-wn[0], lo), (wn[0], lo), (wn[1], hi), (-wn[1], hi)]
        plate(mb, [(-w0, 0), (w0, 0), (w1, h), (-w1, h)], .034, A, M, holes=[hole], sharp=0); plate(mb, hole, .006, "PAL_Glass", M, z0=.012)
        sweep(mb, [M @ Vector((a, b, .036)) for a, b in hole], .010, RB if s > 0 else CR, 4, 1, closed=True)
        if s < 0:                                                                                   # Scheibenwischer, Innenspiegel
            for x in (-.42, .18):
                turn(mb, [(.016, 0), (.016, .016), (.008, .022)], CR, 8, M @ at((x, .012, .034))); P = [M @ Vector(q) for q in ((x, .012, .052), (x + .14, .085, .052), (x + .30, .150, .046))]; sweep(mb, P, .0055, CR, 5, 1)
                a, b = M @ Vector((x + .10, .118, .043)), M @ Vector((x + .50, .176, .043)); sweep(mb, [a, b], .0065, RB, 4, 1)
            rbox(mb, (.22, .018, .058), M @ Vector((0, h - .10, -.040)), CR, .007, 1)
            for sx in (-1, 1): rbox(mb, (.50, .012, .13), M @ Vector((sx * .34, h - .085, -.025)), "PAL_Batter", .005, 1, _rot("X", 30))        # Sonnenblenden
    ring = lambda z, hx, hy, e=5.0: oval((0, -.076, z), (1, 0, 0), (0, 1, 0), hx, hy, 32, e)
    skin(mb, [ring(1.618, .745, .515), ring(1.632, .772, .552), ring(1.655, .778, .556), ring(1.690, .757, .532, 4.6), ring(1.718, .690, .470, 4.0), ring(1.738, .520, .340, 3.2), ring(1.747, .260, .170, 2.6)], B, 50)
    tr = tree_of(mb)                                                                                # fuenf Dachlichter, auf dem Blech
    for x in (-.30, -.15, 0, .15, .30):
        q, n, _, _ = tr.ray_cast(Vector((x, -.515, 2)), Vector((0, 0, -1))); L = facing(q - n * .004, n); turn(mb, [(.034, 0), (.034, .010), (.028, .013)], CR, 10, L, sx=1.25); turn(mb, [(.026, .010), (.022, .030), (.010, .038), (0, .039)], "PAL_FlowerYellow", 10, L, sx=1.25, sharp=60)

    # Innenraum: Sitzbank, Armaturenbrett, Lenkrad, Schalthebel, Karte und Decke
    rbox(mb, (1.36, .52, .16), (0, .10, .740), LEA, .040, 2); gbox(mb, (1.30, .46, .16), (0, .11, .590), DK); rbox(mb, (1.36, .13, .54), (0, .355, 1.055), LEA, .040, 2, _rot("X", -9))
    for i in range(9):
        x = (i - 4) * .145; sweep(mb, [(x, -.145, .765), (x, -.10, .8225), (x, .24, .8225)], .006, "PAL_LeatherDark", 4, 1); sweep(mb, [(x, .285, .88), (x, .258, 1.27)], .006, "PAL_LeatherDark", 4, 1)
    rbox(mb, (.42, .17, .30), (-.40, .345, 1.145), "PAL_WoolRed", .020, 1, _rot("X", -9)); rbox(mb, (.43, .175, .035), (-.40, .3425, 1.100), "PAL_WoolCream", .008, 1, _rot("X", -9))
    dash = [(-.835, .86), (-.700, .90), (-.660, 1.00), (-.680, 1.085), (-.720, 1.120), (-.840, 1.130)]; skin(mb, [[(x, y, z) for y, z in dash] for x in (-.765, .765)], A, 30); gbox(mb, (1.50, .10, .012), (0, -.765, 1.132), "PAL_LeatherDark")
    D = lambda x, z=1.043: facing((x, -.669, z), (0, .97, .20))
    for x, r in ((.46, .052), (.36, .036), (.28, .036)):
        turn(mb, [(r, -.004), (r, .010), (r * .86, .010), (r * .84, .004), (0, .004)], lambda j, k: CR if j < 3 else "PAL_RadioFace", 16, D(x)); plate(mb, [(-.0022, -.004), (.0022, -.004), (.0012, r * .72), (-.0012, r * .72)], .002, "PAL_SignalRed", D(x) @ _rot("Z", 50 if r > .04 else -30).to_4x4(), z0=.0045)
    plate(mb, rrect(.23, .062, .006, 2), .010, CR, D(0)); plate(mb, rrect(.12, .034, .003, 1), .003, "PAL_RadioFace", D(0), z0=.010)
    for x in (-.090, .090): turn(mb, [(.015, .010), (.013, .026), (0, .028)], "PAL_LeatherDark", 10, D(x))
    plate(mb, rrect(.36, .115, .008, 2), .006, A, D(-.42, 1.025)); turn(mb, [(.010, .006), (.010, .016), (0, .018)], CR, 8, D(-.42, 1.060))         # Handschuhfach
    C = at((.36, -.430, 1.120), _rot("X", -52)); torus(mb, .185, .0125, "PAL_LeatherDark", C, 26, 8); turn(mb, [(.052, -.030), (.052, -.012), (.036, .000), (0, .003)], CR, 14, C); turn(mb, [(.022, -.40), (.022, -.02)], DK, 8, C)
    for a in (90, 210, 330): sweep(mb, [C @ Vector((.04 * math.cos(math.radians(a)), .04 * math.sin(math.radians(a)), -.018)), C @ Vector((.182 * math.cos(math.radians(a)), .182 * math.sin(math.radians(a)), 0))], .010, CR, 4, 1, ry=.005)
    sweep(mb, [(.02, -.50, .50), (.03, -.42, .72), (.04, -.30, .92)], .010, CR, 6, 2); ball(mb, .026, (.04, -.295, .935), "PAL_LeatherDark", 8, 6)
    rbox(mb, (.24, .14, .008), (-.30, -.760, 1.144), "PAL_Paper", .002, 1, _rot("Z", 14)); gbox(mb, (.10, .10, .002), (-.27, -.755, 1.1490), "PAL_PinNeedleLite", rot=_rot("Z", 14))

    # Tuergriffe, Schloesser, Spiegel, Antenne, Tankdeckel, Beschriftung
    for sx in (-1, 1):
        x = side_x(1.03, 0); sweep(mb, [(sx * (x - .004), .105, 1.028), (sx * (x + .026), .125, 1.030), (sx * (x + .030), .200, 1.031), (sx * (x + .026), .275, 1.030), (sx * (x - .004), .295, 1.028)], .010, CR, 6, 2, ry=.007); turn(mb, [(.012, 0), (.011, .006), (0, .007)], CR, 8, facing((sx * (x - .001), .325, 1.028), (sx, 0, 0)))
        for y, z in ((-.70, 1.085), (-.62, 1.085)): sweep(mb, [(sx * .84, y, z), (sx * .925, -.690, 1.230)], .0060, CR, 5, 1)
        T = facing((sx * .930, -.690, 1.262), (sx * -.22, 1, 0)); turn(mb, [(.066, 0), (.070, -.004), (.068, -.020), (.040, -.036), (0, -.040)], CR, 18, T, sharp=50); turn(mb, [(.064, -.002), (.064, .002), (0, .002)], "PAL_Steel", 18, T)
        E = facing((sx * (side_x(.69, 0) + .0015), -.300, .690), (sx, 0, -.045)); pine = [(-.007, -.062), (.007, -.062), (.007, -.040), (.050, -.040), (.024, -.004), (.038, -.004), (.016, .030), (.026, .030), (0, .066), (-.026, .030), (-.016, .030), (-.038, -.004), (-.024, -.004), (-.050, -.040), (-.007, -.040)]
        turn(mb, [(.094, 0), (.094, .0015), (0, .0015)], B, 22, E); plate(mb, pine, .0015, A, E, z0=.0013); text(mb, "KETTLE RIDGE", .040, facing((sx * (side_x(.545, 0) - .002), -.250, .548), (sx, 0, -.10)), B, .16, .004)
    sweep(mb, [(-.72, -1.02, 1.14), (-.72, -.98, 1.45), (-.72, -.93, 1.74)], .0035, ST, 5, 1); turn(mb, [(.014, 1.128), (.014, 1.146), (.006, 1.158)], CR, 8, at((-.72, -1.02, 0)))
    turn(mb, [(.052, 0), (.052, .010), (.044, .016), (0, .018)], CR, 16, facing((side_x(.70, 0) - .001, .700, .700), (1, 0, 0)))

    # Ladeflaeche: Bretter mit Stahlleisten, Stirnwand, Radkaesten, Heckklappe mit Schriftzug und Ketten, Rueckleuchten
    for i in range(7): gbox(mb, (.208, 1.86, .026), ((i - 3) * .221, 1.435, .672), WOOD)
    for i in range(6): gbox(mb, (.016, 1.86, .006), ((i - 2.5) * .221, 1.435, .686), ST)
    gbox(mb, (1.56, 1.86, .030), (0, 1.435, .640), DK); gbox(mb, (1.62, .040, .46), (0, .528, .880), A)
    for sx in (-1, 1):
        rbox(mb, (.225, .950, .180), (sx * .6875, 1.35, .760), A, .030, 2)
        sweep(mb, [(sx * .800, .52, 1.100), (sx * .800, 2.385, 1.100)], .042, A, 8, 1, ry=.018, side=(1, 0, 0))       # Bordkante
        for y in (.62, 1.45, 2.28): gbox(mb, (.050, .038, .006), (sx * .800, y, 1.117), DK)                             # Rungentaschen
        L = at((sx * .815, 2.392, .895), FACE_BACK); turn(mb, [(.052, 0), (.054, .008), (.046, .014), (.040, .012)], CR, 16, L); turn(mb, [(.041, .008), (.036, .020), (0, .025)], "PAL_SignalRed", 14, L)
        turn(mb, [(.026, 0), (.024, .010), (0, .013)], "PAL_FlowerWhite", 10, at((sx * .815, 2.392, .790), FACE_BACK))
        for k in range(7): torus(mb, .013, .0036, ST, at((sx * (.742 - .004 * k), 2.300 + .006 * k, 1.050 - .028 * k), _rot("Z", 90 * (k % 2)) @ _rot("X", 90) @ _rot("Z", 90)), 6, 3, 1.5)
    G = at((0, 2.355, .880), FACE_BACK); plate(mb, rrect(1.500, .440, .020, 2), .044, A, G, ch=.006, sharp=30); plate(mb, rrect(1.34, .270, .030, 3), .006, A, G, holes=[rrect(1.31, .240, .022, 3)], z0=.043)
    text(mb, "TIMBER", .150, G @ at((0, 0, .043)), B, .17, .008); sweep(mb, [(-.07, 2.392, 1.065), (-.05, 2.420, 1.065), (.05, 2.420, 1.065), (.07, 2.392, 1.065)], .009, CR, 6, 1)

    # Ladung: zwei Lattenkisten, Reserverad, Seilrolle, Kanister, Schaufel, Plane
    zf = .690
    def crate(c, s, yaw, mark):
        w, d, h = s; Q = at(c, _rot("Z", yaw)); gq = lambda sz, p, m: rot_box(mb, sz, p, m, Q)
        gq((w - .05, d - .05, h - .03), (0, 0, h / 2), "PAL_WoodDark")
        for k in range(3):
            z = h * (k + .5) / 3
            for sy in (-1, 1): gq((w, .018, h / 3 - .012), (0, sy * (d / 2 - .009), z), "PAL_WoodFresh" if (k + sy) % 3 else WOOD)
            for sx in (-1, 1): gq((.018, d - .038, h / 3 - .012), (sx * (w / 2 - .009), 0, z), WOOD if k % 2 else "PAL_WoodFresh")
        for sx in (-1, 1):
            for sy in (-1, 1): gq((.045, .014, h), (sx * (w / 2 - .0225), sy * (d / 2 + .007), h / 2), "PAL_WoodFresh")
        for k in range(4): gq((w, d / 4 - .008, .018), (0, d * ((k + .5) / 4 - .5), h + .004), "PAL_WoodFresh" if k != 1 else WOOD)
        text(mb, mark, h * .26, Q @ at((0, -d / 2 - .0005, h * .50), FACE_FRONT), "PAL_PinNeedleDark", .15, .002)
    crate((.34, .92, zf), (.52, .42, .36), 3, "KR 12"); crate((.32, .93, zf + .377), (.40, .32, .24), -8, "FUNK")
    wheel(mb, at((-.28, 1.02, zf + .104)))
    for k in range(4): torus(mb, .165 - .012 * (k % 2), .0165, "PAL_Rope", at((-.27, 1.03, zf + .222 + .029 * k), _rot("X", 2 * (-1) ** k)), 16, 5)
    sweep(mb, [(-.42, 1.08, zf + .31), (-.47, 1.16, zf + .20), (-.44, 1.32, zf + .10), (-.38, 1.46, zf + .018), (-.22, 1.52, zf + .017)], .0155, "PAL_Rope", 6, 3)
    J = at((-.43, 1.98, zf), _rot("Z", 12)); rot_box(mb, (.34, .15, .38), (0, 0, .19), "PAL_SignalRed", J, .03); sweep(mb, [J @ Vector(q) for q in ((-.10, 0, .375), (-.09, 0, .425), (.06, 0, .425), (.07, 0, .375))], .011, "PAL_SignalRed", 6, 1); turn(mb, [(.030, .37), (.030, .42), (0, .425)], DK, 10, J @ at((.12, 0, 0)))
    for s in (-1, 1): rot_box(mb, (.27, .003, .016), (0, -.0762, .19), "PAL_SignalRed", J @ at((0, 0, .19)) @ _rot("Y", 45 * s).to_4x4() @ at((0, 0, -.19)))
    sweep(mb, [(.10, 2.12, zf + .085), (.62, 2.10, zf + .085)], .085, "PAL_Canvas", 14, 1, sharp=80)      # gerollte Plane
    for x in (.22, .50): turn(mb, bead(.089, -.012, .012, .002), "PAL_LeatherDark", 14, at((x, 2.115, zf + .085), ALONG_X))
    sweep(mb, [(.03, 1.28, zf + .028), (.03, 2.02, zf + .028)], .0165, "PAL_WoodFresh", 8, 1)
    skin(mb, [[(x, y * 1.0, zf + .016 + z) for x, z in ((.03 - w, .020), (.03, .002), (.03 + w, .020), (.03, .006))] for y, w in ((2.02, .085), (2.10, .105), (2.22, .100), (2.29, .040))], ST, 30)

    # Rost und Schmutz: an Radlaeufen, Schwellern, Tuerunterkanten und auf der Haube
    tr = tree_of(mb)
    def stain(p, d, w, h, mat, seed):                                                               # Rostfleck: waechst von der Unterkante bogenfoermig hoch, Rand unruhig
        q = random.Random(seed); f = [q.uniform(0, TAU) for _ in range(3)]
        edge = lambda s: (1.02 - abs(2 * s - 1) ** 3) * (.74 + .16 * math.sin(7 * s + f[0]) + .10 * math.sin(17 * s + f[1]))
        patch(mb, facing(p, d), 1, 1, mat, .0010, 9, 2, tree=tr, sink=.002, dist=.6, shape=lambda s, t: ((s - .5) * w, t * h * edge(s)))
    for i, (sx, y, z, w, h) in enumerate(((1, -1.915, .458, .14, .060), (1, -.945, .458, .10, .065), (1, .08, .458, .42, .050), (1, -.62, .458, .26, .040), (1, .82, .458, .13, .070), (1, 1.86, .458, .15, .065), (1, 2.24, .458, .22, .050), (1, 2.06, .962, .16, .030),
                                          (-1, -1.915, .458, .15, .065), (-1, -.20, .458, .56, .045), (-1, .81, .458, .15, .080), (-1, 1.87, .458, .16, .070), (-1, 2.22, .458, .20, .040), (-1, -1.14, .840, .15, .030), (-1, -.955, .458, .10, .060))):
        stain((sx * 1.2, y, z), (sx, 0, 0), w, h, RUST, 40 + 7 * i)
    ob = done(mb, name); lacquer(ob); return ob

COLORS = {A: "#5E8F86", B: "#EFE6CF"}      # Abes Lackierung (Vorgabe der Anmal-Slots, der Import uebernimmt sie): Seegruen und Creme
CLEAN = (.645, .205, .035)                    # sauberer Fleck (u, v, Kantenlaenge) in paint_albedo.png

def lacquer(ob):
    """Anmal-Slots auf Blech: Farbe setzen und die UVs auf einen sauberen Fleck der Lack-Textur zusammenziehen. Die Textur zeigt
    gestrichenes Holz mit Maserung und Abplatzern, das waere an einer Karosserie falsch; Abnutzung kommt hier aus Rostflecken."""
    me = ob.data; uv = me.uv_layers[0].data; idx = {i for i, m in enumerate(me.materials) if m.name.startswith("PAINT_")}
    for m in me.materials:
        if m.name in COLORS: c = hex_to_lin(COLORS[m.name]); m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*c, 1); m.diffuse_color = (*c, 1)
    loops = [l for p in me.polygons if p.material_index in idx for l in p.loop_indices]; us, vs = [uv[l].uv.x for l in loops], [uv[l].uv.y for l in loops]
    u0, v0, k = min(us), min(vs), CLEAN[2] / max(max(us) - min(us), max(vs) - min(vs))
    for l in loops: a = uv[l].uv; uv[l].uv = (CLEAN[0] + (a.x - u0) * k, CLEAN[1] + (a.y - v0) * k)

def rot_box(mb, size, p, mat, M, r=0.0):
    """Quader an p im System M (Vollmatrix)."""
    a, b, c = (s / 2 for s in size); k = max(r, 0)
    if k: q = rrect(size[0], size[1], k, 2); skin(mb, [[(x * f, y * f, p[2] + z) for x, y in [(u + p[0], v + p[1]) for u, v in q]] for z, f in ((-c, .94), (-c + k * .5, 1), (c - k * .5, 1), (c, .94))], mat, 40, M=M)
    else: skin(mb, [[(p[0] + x, p[1] + y, p[2] + z) for x, y in ((-a, -b), (a, -b), (a, b), (-a, b))] for z in (-c, c)], mat, 0, M=M)
