"""Spielfigur: Waldbrand-Waechter (frei erfunden, keine bestehende Figur als Vorlage), 1.75 m mit Hut.
Stilisiert und rund (docs/art/stil_reich.md): glatt schattierte Koerperformen mit Falten, leicht gedrungen mit etwas grossem Kopf; Gesicht aus
einfachen Formen (dunkle ovale Augen mit Glanzpunkt, Brauen, runde Nase, Laecheln), geschlechtsneutral.
Meter, Z-up, Front -Y, +X = linke Seite der Figur. Material nur PAL_* sowie PAINT_A (Feldhemd) und PAINT_B (Halstuch, Hutband):
so bekommen vier Spieler vier Farben (godot/src/Player/PlayerAvatar.cs, tuning.json -> player.avatar_colors).

KEINE Armature: dreizehn starre Teile als eigene Meshes in EINER .glb, jedes mit dem Pivot am Gelenk. Das Spiel dreht die Knoten.
  SM_Char_Ranger (leerer Wurzelknoten, Pivot Boden-Mitte)
    Hips      Becken mit Guertel               Pivot Beckenmitte
      LegL / LegR   Oberschenkel                    Pivot Hueftgelenk
        ShinL / ShinR   Unterschenkel mit Stiefel       Pivot Knie
      Torso     Hemd, Weste, Halstuch, Traggurte Pivot Taille
        Head      Kopf mit Hals, Haar, Augen      Pivot Halsansatz
          Hat       Hut mit Krempe und Band         Pivot Krempenmitte
        ArmL / ArmR   Oberarm mit gekrempeltem Aermel Pivot Schulter
          ForearmL / ForearmR  Unterarm mit Hand          Pivot Ellbogen
            HandL / HandR  leere Knoten = Griffpunkt in der Hand (dort haengt das Spiel das Werkzeug ein)
        Backpack  Rucksack mit Schlafrolle        Pivot oben am Ruecken
Gelenke: Bein und Arm enden oben in einer Kugel um das Gelenk (im Schnitt quer zur Drehachse X ein Kreis) und stecken im Becken bzw.
in der Schulter; an Knie und Ellbogen haben beide Teile dieselbe Kugel um den Drehpunkt; der Hals steckt im Halstuch: beim Schwingen, auch im Sitzen, geht keine Luecke auf. Alles liegt innerhalb der Spieler-Kapsel (Radius 0.35 m, Hoehe 1.8 m).
Aufruf ueber tools/blender/export_character.py."""
import math, random
import bpy
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_tools import (TAU, spline, skin, oval, turn, bead, ball, sweep, rbox, plate, arc, rrect, circle, at, facing, rivet, tree_of, patch, strap, done, ring_band,
                          _rot, FACE_FRONT, FACE_BACK, ALONG_X, ALONG_NEG_X)

NAME = "SM_Char_Ranger"
SHIRT, ACCENT = "PAINT_A", "PAINT_B"
SKIN, HAIR, EYE, CHEEK = "PAL_Skin", "PAL_HairBrown", "PAL_Rubber", "PAL_Cheek"
PANTS, BELT, BUCKLE = "PAL_Trousers", "PAL_LeatherDark", "PAL_Brass"
BOOT, SOLE, SOCK, HAT = "PAL_Leather", "PAL_Rubber", "PAL_WoolCream", "PAL_Felt"
VEST, HEM = "PAL_Canvas", "PAL_Leather"
PACK, FLAP, STRAP, ROLL = "PAL_CanvasGreen", "PAL_Canvas", "PAL_LeatherDark", "PAL_WoolRed"
BUTTON = "PAL_CrateStencil"
X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))

# Gelenkpunkte (Pivots) in Figur-Koordinaten und der Knotenbaum
PIVOT = {"Hips": (0, 0, 0.78), "Torso": (0, 0, 0.845), "Head": (0, 0, 1.275), "Hat": (0, 0, 1.585),
         "ArmL": (0.238, 0, 1.20), "ArmR": (-0.238, 0, 1.20), "LegL": (0.096, 0, 0.75), "LegR": (-0.096, 0, 0.75),
         "ShinL": (0.096, 0, 0.455), "ShinR": (-0.096, 0, 0.455), "ForearmL": (0.271, 0, 0.972), "ForearmR": (-0.271, 0, 0.972),
         "Backpack": (0, 0.12, 1.20), "HandL": (0.282, -0.01, 0.70), "HandR": (-0.282, -0.01, 0.70)}
PARENT = {"Hips": None, "Torso": "Hips", "Head": "Torso", "Hat": "Head", "ArmL": "Torso", "ArmR": "Torso",
          "LegL": "Hips", "LegR": "Hips", "ShinL": "LegL", "ShinR": "LegR", "ForearmL": "ArmL", "ForearmR": "ArmR",
          "Backpack": "Torso", "HandL": "ForearmL", "HandR": "ForearmR"}
PARTS = ("Hips", "Torso", "Head", "Hat", "ArmL", "ArmR", "ForearmL", "ForearmR", "LegL", "LegR", "ShinL", "ShinR", "Backpack")      # Meshes
HEIGHT = 1.75

# --- Bausteine -------------------------------------------------------------------------------
def body(mb, secs, mat, n=24, sub=2, fold=None, top=None, bottom=None, sharp=60):
    """Koerperform aus Querschnitten [(z, Mitte x, Mitte y, Halbmass x, Halbmass y, Eckigkeit e)] von unten nach oben, weich verbunden.
    fold(a, z) = Versatz nach aussen in Metern (Falten; a = Winkel, 0 = +X, -90 Grad = vorn). top / bottom = z eines Pols statt Deckel."""
    rings = []
    for z, cx, cy, rx, ry, e in spline(secs, sub):
        q = oval((cx, cy, z), X, Y, rx, ry, n, max(e, 2.0))
        if fold:
            for i, p in enumerate(q):
                a = TAU * i / n; f = fold(a, z); p.x += math.cos(a) * f; p.y += math.sin(a) * f
        rings.append(q)
    if bottom is not None: rings.insert(0, [(secs[0][1], secs[0][2], bottom)])
    if top is not None: rings.append([(secs[-1][1], secs[-1][2], top)])
    skin(mb, rings, mat, sharp)

bump = lambda v, c, w: math.exp(-((v - c) / w) ** 2)
wrap_a = lambda a, c: (a - math.radians(c) + math.pi) % TAU - math.pi            # Winkelabstand zu c Grad

def button(mb, tr, x, z, r=.0062, sy=-1, mat=BUTTON):
    p, n, _, _ = tr.ray_cast(Vector((x, sy * .5, z)), Vector((0, -sy, 0)))
    M = facing(p, n); turn(mb, [(r, -.001), (r, .0016), (r * .8, .0028), (r * .55, .0020), (0, .0020)], mat, 8, M)

# --- Teile (alle in Figur-Koordinaten gebaut, der Pivot wird am Schluss gesetzt) -----------------
def _hips(mb):
    fold = lambda a, z: .0030 * math.sin(7 * a + 1) * bump(z, .705, .03) - .006 * bump(wrap_a(a, -90), 0, .22) * bump(z, .69, .05)
    body(mb, [(.672, 0, 0, .128, .070, 2.4), (.690, 0, 0, .160, .098, 2.5), (.730, 0, .002, .178, .114, 2.5), (.775, 0, .003, .186, .118, 2.5), (.815, 0, .001, .183, .115, 2.5), (.850, 0, 0, .177, .111, 2.5)], PANTS, 20, 2, fold)
    tr = tree_of(mb)
    patch(mb, at((0, -.4, .765), FACE_FRONT), .030, .095, PANTS, .0022, 1, 4, tree=tr)            # Hosenlatz
    for sx in (-1, 1):
        patch(mb, at((sx * .095, .4, .755), FACE_BACK), .078, .072, PANTS, .0026, 4, 3, tree=tr, puff=.004)      # Gesaesstaschen
        patch(mb, at((sx * .095, .4, .786), FACE_BACK), .082, .020, PANTS, .0050, 4, 1, tree=tr); button(mb, tree_of(mb), sx * .095, .783, .0052, 1, BUCKLE)
        strap(mb, [((sx * .138, -.4, .806), (0, 1, 0)), ((sx * .156, -.4, .775), (0, 1, 0)), ((sx * .176, -.4, .742), (0, 1, 0))], .005, .0018, BELT, (.6, 0, .8), tr)       # Taschenpaspel
    ring = lambda k, z: oval((0, 0, z), X, Y, .1795 + k, .1135 + k, 22, 2.5)                       # Guertel
    skin(mb, [ring(-.004, .808), ring(.0050, .8085), ring(.0062, .812), ring(.0062, .845), ring(.0050, .8485), ring(-.004, .849)], BELT, 40)
    for a in (-125, -55, 20, 90, 160):                                                             # Schlaufen
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); q = min(oval((0, 0, .828), X, Y, .1865, .1205, 72, 2.5), key=lambda p: -(p.x * c + p.y * s) / p.xy.length)
        rbox(mb, (.012, .0050, .050), q, PANTS, .0015, 1, facing(q, (q.x * .42, q.y, 0)).to_3x3() @ _rot("X", -90))
    F = at((0, -.1195, .8285), FACE_FRONT); plate(mb, rrect(.058, .044, .008, 3), .0060, BUCKLE, F, holes=[rrect(.040, .027, .004, 2)], sharp=30); rbox(mb, (.030, .0040, .0050), (.006, -.1262, .8285), BUCKLE, .0012, 1)
    # Lederbeutel rechts, Schluessel links
    rbox(mb, (.052, .024, .058), (-.150, -.090, .800), "PAL_Leather", .009, 2, _rot("Z", -36)); rbox(mb, (.055, .028, .026), (-.1505, -.0905, .820), "PAL_Leather", .008, 2, _rot("Z", -36)); rivet(mb, facing((-.1592, -.1022, .813), (-.59, -.81, 0)), .0050, BUCKLE)

TORSO = [(.822, 0, 0, .156, .096, 2.5), (.848, 0, 0, .172, .110, 2.5), (.868, 0, 0, .186, .119, 2.5), (.900, 0, 0, .189, .120, 2.5), (.960, 0, 0, .183, .117, 2.5), (1.040, 0, -.001, .188, .120, 2.5),
         (1.115, 0, -.002, .200, .124, 2.5), (1.170, 0, 0, .211, .121, 2.4), (1.212, 0, .002, .206, .110, 2.2), (1.240, 0, .003, .178, .098, 2.1), (1.262, 0, .002, .128, .084, 2.0), (1.280, 0, 0, .078, .070, 2.0)]

def _vest(mb):
    """Offene Weste aus Segeltuch: Mantel um das Hemd mit Innenseite, vorn ein Spalt, der zum Hals hin aufgeht; Lederkante unten und an den Vorderkanten."""
    prof = spline(TORSO, 6); n = 30
    def ring(z, out, k=1.0):
        q = min(prof, key=lambda s: abs(s[0] - z)); g = 10 + 30 * max(0, (z - 1.10) / .15) ** 1.3 - 3 * bump(z, .90, .04)
        def pts(d):
            row = []
            for i in range(n + 1):
                a = math.radians(-90 + g + (360 - 2 * g) * i / n); c, s = math.cos(a), math.sin(a); e = 2 / q[5]
                w = d + (.0022 * math.sin(9 * a + 30 * z) * bump(z, .93, .05) + .0020 * math.sin(34 * z + 3 * a) * abs(c) if d > .002 else 0)
                row.append(Vector((math.copysign(abs(c) ** e, c) * (q[3] + w), q[2] + math.copysign(abs(s) ** e, s) * (q[4] + w), z)))
            return row
        return pts(out) + pts(-.004)[::-1]
    Zs = [(.862, .0085), (.868, .0135), (.884, .0140), (.888, .0105)] + [(z, .0105) for z in (.920, .960, 1.000, 1.040, 1.080, 1.115, 1.150, 1.180, 1.205, 1.225)] + [(1.240, .0085), (1.248, .004)]
    skin(mb, [ring(z, o) for z, o in Zs], lambda j, k: HEM if j < 3 or k in (0, n - 1) else VEST, 50)

def _torso(mb):
    def fold(a, z):
        front = bump(wrap_a(a, -90), 0, .9); side = abs(math.cos(a))
        return .0042 * math.sin(11 * a + .6) * bump(z, .872, .028) + .0030 * math.sin(38 * z + 4 * a) * side * bump(z, 1.02, .10) + .0035 * math.sin(30 * z - 9 * abs(wrap_a(a, -90))) * front * bump(z, .95, .06)
    body(mb, TORSO, SHIRT, 24, 2, fold)
    tr = tree_of(mb); F = lambda x, z, r=0: at((x, -.5, z), FACE_FRONT @ _rot("Z", r))
    patch(mb, F(0, 1.045), .028, .395, SHIRT, .0026, 1, 9, tree=tr)                              # Knopfleiste
    t2 = tree_of(mb)
    for z in (.895, .965, 1.035, 1.105): button(mb, t2, 0, z)
    _vest(mb); tr = tree_of(mb)
    for sx in (-1, 1):                                                                              # Taschen der Weste: oben mit Klappe, unten mit Lederkante
        patch(mb, F(sx * .084, .925), .066, .066, VEST, .0030, 4, 4, tree=tr, puff=.0060); patch(mb, F(sx * .084, .954), .070, .010, HEM, .0055, 4, 1, tree=tr)
        patch(mb, F(sx * .077, 1.080), 1, 1, VEST, .0026, 4, 4, tree=tr, puff=.0050, shape=lambda s, t: ((s - .5) * .062, -.034 + .064 * t - (.006 * (1 - abs(2 * s - 1)) if t < .05 else 0)))
        patch(mb, F(sx * .077, 1.117), 1, 1, VEST, .0062, 4, 2, tree=tr, sink=.0, shape=lambda s, t: ((s - .5) * .067, .011 - (1 - t) * (.018 + .009 * (1 - abs(2 * s - 1)))))
        button(mb, tree_of(mb), sx * .077, 1.107, .0050, -1, BUCKLE)
    p, n, _, _ = tr.ray_cast(Vector((.090, -.5, 1.152)), Y)                                        # Stern-Abzeichen links
    M = facing(p + n * .001, n); turn(mb, [(.0145, 0), (.0145, .0022), (.0125, .0034), (0, .0034)], BUCKLE, 14, M); star = [(.0118 * (1 if i % 2 == 0 else .45) * math.sin(math.pi * i / 5), .0118 * (1 if i % 2 == 0 else .45) * math.cos(math.pi * i / 5)) for i in range(10)]
    plate(mb, star, .0016, "PAL_Steel", M, z0=.0032)
    # Traggurte des Rucksacks: liegen auf Brust, Schulter und Ruecken
    tr = tree_of(mb)
    for sx in (-1, 1):
        x = sx * .128; R = [((sx * .150, -.5, .915), Y), ((sx * .142, -.5, .960), Y), ((sx * .134, -.5, 1.02), Y), ((x, -.5, 1.09), Y), ((x, -.5, 1.145), Y), ((x, -.5, 1.185), Y), ((x, -.45, 1.42), (0, .87, -.5)), ((x, -.40, 1.56), (0, .72, -.69)), ((x, -.05, 1.6), -Z), ((x, .02, 1.6), -Z), ((x, .06, 1.6), -Z), ((x, .30, 1.56), (0, -.60, -.8)), ((x, .40, 1.44), (0, -.80, -.6)), ((x, .48, 1.27), (0, -.96, -.28)), ((x, .5, 1.17), -Y), ((x, .5, 1.08), -Y), ((x, .5, .98), -Y)]
        strap(mb, R, .040, .0085, STRAP, X, tr); t3 = tree_of(mb)
        p, n, _, _ = t3.ray_cast(Vector((sx * .137, -.5, 1.00)), Y); plate(mb, rrect(.050, .026, .004, 2), .0035, BUCKLE, facing(p, n), holes=[rrect(.036, .013, .002, 1)])
        strap(mb, [((sx * .139, -.5, .992), Y), ((sx * .143, -.5, .960), Y), ((sx * .147, -.5, .935), Y)], .024, .0030, "PAL_Leather", X, t3)
    # Kragen: umgelegt, vorn offen mit zwei Spitzen
    rows = []; m = 14
    for i in range(m + 1):
        a = math.radians(90 + (i / m - .5) * 2 * 152); f = abs(i / m - .5) * 2; tip = max(0, (f - .72) / .28); c, s = math.cos(a), math.sin(a)
        r1x, r1y = .084, .076; r2 = .024 + .010 * f; zt = 1.306 - .020 * f * f; zb = 1.264 - .012 * f - .034 * tip ** 1.4; o = -.012 * tip
        P = lambda rx, ry, z, d=0: Vector((c * rx, s * ry + o + d, z))
        rows.append([P(r1x - .006, r1y - .006, zt - .004), P(r1x, r1y, zt + .002), P(r1x + .008, r1y + .008, zt - .002), P(r1x + r2, r1y + r2 * .9, zb), P(r1x + r2 - .007, r1y + r2 * .9 - .006, zb - .002), P(r1x + .001, r1y + .001, zt - .010)])
    skin(mb, rows, SHIRT, 50)
    # Halstuch: Wulst im Kragen, Knoten und zwei Zipfel
    sweep(mb, [((.0720 + .003 * math.sin(3 * a)) * math.cos(a), (.0660) * math.sin(a) - .004 * (math.sin(a) < -.5), 1.292 - .016 * max(0, -math.sin(a)) + .002 * math.sin(5 * a)) for a in [TAU * i / 16 for i in range(16)]], .0165, ACCENT, 8, 1, ry=.0195, closed=True, sharp=80, side=(0, 0, 1))
    tr = tree_of(mb); ball(mb, .0190, (0, -.0960, 1.258), ACCENT, 10, 6, (1.05, .85, .95), sharp=80)
    for sx, L, w in ((-1, .086, .050), (1, .074, .046)):
        patch(mb, F(sx * .014, 1.250, sx * 17), 1, 1, ACCENT, .0055, 4, 5, tree=tr, sink=.001, puff=.0035, shape=lambda s, t, L=L, w=w: ((s - .5) * w * (.35 + .9 * (1 - t) if t > .25 else (.35 + .675) * (t / .25 * .8 + .2)), -L * (1 - t)))

FACE = spline([(1.288, -.030, .040, .040), (1.302, -.024, .076, .074), (1.330, -.014, .108, .101), (1.368, -.007, .127, .118), (1.410, -.002, .1365, .1275), (1.455, 0, .1410, .1320), (1.505, .002, .1405, .1325), (1.552, .003, .1320, .1260), (1.585, .003, .1100, .1070), (1.600, .003, .0760, .0760)], 2)

def _head(mb):
    n = 24
    turn(mb, [(.050, 1.220), (.056, 1.245), (.0565, 1.275), (.056, 1.310), (.058, 1.345)], SKIN, 16, sy=1.0)       # Hals, steckt im Halstuch
    def cheeks(p, z):                                                                               # Wangen und Kinn etwas voller, Augenhoehlen flacher
        a = math.atan2(p.y, p.x); f = .0045 * bump(z, 1.375, .03) * (bump(wrap_a(a, -50), 0, .35) + bump(wrap_a(a, -130), 0, .35)) + .0050 * bump(z, 1.315, .016) * bump(wrap_a(a, -90), 0, .35) - .0035 * bump(z, 1.452, .022) * (bump(wrap_a(a, -62), 0, .22) + bump(wrap_a(a, -118), 0, .22))
        p.x += math.cos(a) * f; p.y += math.sin(a) * f; return p
    rings = [[(0, -.032, 1.2815)]] + [[cheeks(p, z) for p in oval((0, cy, z), X, Y, rx, ry, n, 2.15)] for z, cy, rx, ry in FACE] + [[(0, .003, 1.606)]]
    skin(mb, rings, SKIN, 80)
    tr = tree_of(mb); F = lambda x, z, r=0: at((x, -.5, z), FACE_FRONT @ _rot("Z", r))
    disc = lambda x, z, rx, rz, mat, lift, nn=4, r=0, puff=0.0: patch(mb, F(x, z, r), 1, 1, mat, lift, nn, nn, tree=tr, sink=.001, puff=puff, blend=.8,
        shape=lambda s, t: ((lambda u, v: (u * math.sqrt(1 - v * v / 2) * rx, v * math.sqrt(1 - u * u / 2) * rz))(2 * s - 1, 2 * t - 1)))
    for sx in (-1, 1):
        disc(sx * .052, 1.4500, .0165, .0215, EYE, .0016, puff=.0035)                                # Auge: dunkles Oval, Glanzpunkt, Lidstrich
        disc(sx * .052 + .0055, 1.4580, .0050, .0060, "PAL_FlowerWhite", .0062, 3); disc(sx * .052 - .0060, 1.4420, .0024, .0028, "PAL_FlowerWhite", .0050, 2)
        patch(mb, F(sx * .056, 1.4895, -sx * 7), 1, 1, HAIR, .0042, 6, 2, tree=tr, sink=.001, puff=.0030, shape=lambda s, t, sx=sx: ((s - .5) * .048, (t - .5) * (.0125 - .0060 * abs(s - (.35 if sx > 0 else .65))) + .0065 * (1 - (2 * s - 1) ** 2)))    # Braue
        disc(sx * .079, 1.3985, .0190, .0140, CHEEK, .0006, 4)                                       # Wangenroete
        ball(mb, .027, (sx * .1420, .006, 1.436), SKIN, 10, 6, (.42, .72, 1.12), _rot("Z", sx * 18)); ball(mb, .017, (sx * .1505, .000, 1.437), CHEEK, 8, 5, (.30, .68, 1.10), _rot("Z", sx * 18))
    ball(mb, .0205, (0, -.1370, 1.4180), SKIN, 12, 6, (.98, .92, .86), sharp=90)                     # Nase: Kuppe, Fluegel, Ruecken
    for sx in (-1, 1): ball(mb, .0100, (sx * .0165, -.1320, 1.4135), SKIN, 8, 5, sharp=90)
    sweep(mb, [(0, -.1260, 1.4700, .0070, .0050), (0, -.1330, 1.4480, .0085, .0080), (0, -.1400, 1.4260, .0120, .0110)], .008, SKIN, 8, 3, side=(1, 0, 0), sharp=90)
    patch(mb, F(0, 1.3660), 1, 1, EYE, .0010, 8, 1, tree=tr, sink=.001, shape=lambda s, t: ((s - .5) * .062, .0120 * (2 * s - 1) ** 2 + (t - .5) * (.0052 * (1 - (2 * s - 1) ** 4) + .0012)))      # Laecheln
    patch(mb, F(0, 1.3530), 1, 1, CHEEK, .0012, 4, 2, tree=tr, sink=.001, puff=.0014, shape=lambda s, t: ((s - .5) * .026, (t - .5) * .0065 * (1.1 - (2 * s - 1) ** 2)))           # Unterlippe
    # Haar: Schale um den Hinterkopf, tritt am Haaransatz aus der Haut, dazu Straehnen
    def hair(p, z, cy):
        a = math.atan2(p.y - cy, p.x); back = (math.sin(a) + .02 + .50 * max(0, min(1, (z - 1.385) / .16)) - .10 * bump(z, 1.352, .02)) / .40; k = max(-1, min(1, back)); f = .0165 * k + .0030 * math.sin(15 * a) * (k > .3) - .010 * bump(z, 1.352, .012)
        return Vector((p.x + math.cos(a) * f, p.y + math.sin(a) * f, z - .012 * max(0, k) * bump(z, 1.352, .02) + .003 * math.sin(15 * a) * bump(z, 1.352, .02)))
    skin(mb, [[hair(p, z, cy) for p in oval((0, cy, z), X, Y, rx, ry, 26, 2.15)] for z, cy, rx, ry in FACE if 1.345 < z < 1.597], HAIR, 70)
    for a, L, w in ((-8, .064, .015), (-22, .048, .012), (188, .064, .015), (202, .048, .012), (40, .034, .017), (62, .036, .018), (84, .032, .018), (106, .036, .018), (128, .033, .018), (148, .036, .016)):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); front = a < 20 or a > 160; z0 = 1.500 if front else 1.385; o = lambda z, d: Vector((c * (.141 + d), s * (.133 + d) + .002, z))
        sweep(mb, [(*o(z0, .010 if front else .011), w * .8, .008), (*o(z0 - L * .5, .009 if front else .008), w, .0085), (*o(z0 - L * .85, .004 if front else .001), w * .62, .006), (*(o(z0 - L, .003 if front else .004) + Vector((0, -.010 if front else 0, 0))), w * .12, .0015)], .01, HAIR, 5, 1, side=(-s, c, 0), sharp=80)
    for x, L, r in ((-.066, .034, 16), (-.034, .040, 10), (.004, .034, -8), (.040, .040, -14), (.074, .032, -20)):                                                         # Stirnfransen unter der Krempe
        patch(mb, F(x, 1.548, r), 1, 1, HAIR, .0040, 3, 4, tree=tr, sink=.002, puff=.0050, shape=lambda s, t, L=L: ((s - .5) * .042 * (.16 + .84 * t ** .6) + .006 * (1 - t), -L * (1 - t)))

def _hat(mb):
    z = PIVOT["Hat"][2]; tilt = at((0, .002, z - .020), _rot("X", 4.0)); n = 28
    def brim(r, h):                                                                                 # Krempe: seitlich hochgeschwungen, vorn und hinten gesenkt
        q = []
        for i in range(n):
            a = TAU * i / n; k = max(0, (r - .15) / .136); q.append((r * math.cos(a), r * math.sin(a) * .985, h + k ** 1.6 * (.034 * math.cos(a) ** 2 - .016 * math.sin(a) ** 2) + .0025 * k * math.sin(5 * a)))
        return q
    skin(mb, [brim(.120, -.006), brim(.170, -.007), brim(.220, -.007), brim(.262, -.006), brim(.274, -.0052), brim(.2850, 0), brim(.274, .0040), brim(.262, .0030), brim(.220, .0025), brim(.170, .003), brim(.120, .004)], lambda j, k: BELT if j in (4, 5) else HAT, 60, M=tilt)     # Lederkante aussen
    def crown(r, h, dent):                                                                          # Krone mit drei Kniffen und Laengsfalte
        q = []
        for i in range(n):
            a = TAU * i / n; f = 1 - dent * (.15 * bump(wrap_a(a, -48), 0, .34) + .15 * bump(wrap_a(a, -132), 0, .34) - .03 * bump(wrap_a(a, -90), 0, .3)); y = r * math.sin(a) * f * 1.04
            q.append((r * math.cos(a) * f, y, h - (.012 * dent * (y / .12) if h > .1 else 0)))
        return q
    C = [(.1455, -.004, 0), (.1455, .020, 0), (.1435, .048, .1), (.1385, .080, .45), (.1310, .122, .85), (.1190, .150, 1), (.1010, .1665, 1), (.0800, .1700, .9), (.0550, .1610, .5), (.0280, .1550, .2)]
    skin(mb, [crown(*c) for c in C] + [[(0, 0, .1535)]], HAT, 60, M=tilt)
    ring = lambda k, h: [(x * k, y * k, h) for x, y, _ in crown(.1455, h, 0)]
    skin(mb, [ring(1.0, .0035), ring(1.028, .0045), ring(1.032, .012), ring(1.026, .034), ring(1.022, .0415), ring(.99, .0425)], ACCENT, 50, M=tilt)     # Hutband
    T = tilt @ at((.148, -.020, .024), _rot("Z", 6) @ _rot("Y", 90)); plate(mb, rrect(.026, .030, .003, 2), .0060, ACCENT, T, sharp=30)                    # Schlaufe am Band
    # Feder im Band
    f0 = Vector((.151, -.006, .012)); d = Vector((.10, .42, .90)).normalized(); L = .110; side = Vector((0, .9, -.42)).normalized(); up = d.cross(side); rows = []
    for t, w in ((0, .0022), (.18, .0030), (.24, .0100), (.45, .0145), (.70, .0135), (.88, .0085), (1.0, .0010)):
        c = f0 + d * (L * t) + X * (.012 * t * t) + side * (.014 * t * t); rows.append([c - side * w, c + up * .0014, c + side * w, c - up * .0014])
    skin(mb, rows, lambda j, k: "PAL_FlowerWhite" if j < 4 else EYE, 40, M=tilt)

ARM_X = lambda sx, z: sx * (.262 + (1.20 - z) * .040)

def joint(z0, x, rx, r, k, up, y=0):
    """Halbkugel um ein Gelenk als Querschnitte: up = nach oben (Anfang des unteren Teils), sonst nach unten. k = Anteil (der verdeckte Teil etwas kleiner)."""
    q = [(z0 + (1 if up else -1) * r * k * t, x, y, rx * k * math.sqrt(1 - t * t), r * k * math.sqrt(1 - t * t), 2.0) for t in (.30, .58, .80, .94)]
    return q if up else q[::-1]

def _arm(mb, sx):
    c = lambda z: ARM_X(sx, z); E = PIVOT["ForearmL"][2]
    fold = lambda a, z: .0026 * math.sin(60 * z + 2 * a) * bump(z, 1.075, .03) + .0024 * math.sin(60 * z - 3 * a) * bump(z, 1.14, .03)
    # Aermel: oben Kugel um das Gelenk (Kreis im YZ-Schnitt um z = 1.20), schmaler als die Schulter, damit sie weich auslaeuft
    S = [(1.030, c(1.03), 0, .0480, .0530, 2.0), (1.050, c(1.05), 0, .0510, .0565, 2.0), (1.100, c(1.10), 0, .0530, .0590, 2.0), (1.155, sx * .2550, 0, .0560, .0605, 2.0), (1.200, sx * .2420, 0, .0560, .0590, 2.0),
         (1.226, sx * .2260, 0, .0500, .0510, 2.0), (1.243, sx * .2110, 0, .0370, .0370, 2.0), (1.252, sx * .2020, 0, .0190, .0190, 2.0)]
    body(mb, S, SHIRT, 16, 2, fold, top=1.255, sharp=70)
    for z0, k in ((1.012, .0035), (1.027, .0060)):                                                   # zweimal umgeschlagen
        q = lambda d, z: oval((c(z), 0, z), X, Y, .0490 + d, .0545 + d, 16)
        skin(mb, [q(-.010, z0), q(k - .003, z0 - .001), q(k, z0 + .005), q(k + .0008, z0 + .014), q(k - .002, z0 + .021), q(-.006, z0 + .023)], SHIRT, 60)
    body(mb, joint(E, c(E), .0405, .0445, .96, False) + [(E, c(E), 0, .0390, .0428, 2), (1.045, c(1.045), 0, .0415, .0465, 2)], SKIN, 14, 1, bottom=E - .0445 * .96)

def _forearm(mb, sx):
    c = lambda z: ARM_X(sx, z); E = PIVOT["ForearmL"][2]
    body(mb, [(.742, c(.742), -.001, .0265, .0325, 2.2), (.775, c(.775), 0, .0280, .0345, 2.2), (.830, c(.83), 0, .0345, .0405, 2), (.890, c(.89), .001, .0410, .0465, 2), (.935, c(.935), 0, .0412, .0458, 2), (E, c(E), 0, .0405, .0445, 2)]
         + joint(E, c(E), .0405, .0445, 1, True), SKIN, 14, 1, top=E + .0445)
    # Hand: lockere Faust um den Griffpunkt (Griffachse laeuft vorn-hinten)
    h = lambda x, y, z: (sx * x, y, z)
    body(mb, [(.688, sx * .2955, -.003, .0130, .0400, 2.6), (.705, sx * .2950, -.004, .0170, .0440, 2.6), (.730, sx * .2905, -.004, .0190, .0430, 2.5), (.755, sx * .2835, -.002, .0215, .0360, 2.3), (.775, c(.775), 0, .0250, .0320, 2.2)], SKIN, 12, 1)
    for y, L, r in ((-.0355, .95, .0100), (-.0125, 1.08, .0106), (.0105, 1.0, .0102), (.0315, .82, .0090)):
        sweep(mb, [(*h(.2965, y * .95, .700), r, r), (*h(.2990, y, .700 - .034 * L), r * 1.04, r * 1.04), (*h(.2860, y, .700 - .054 * L), r, r), (*h(.2690, y, .700 - .048 * L), r * .95, r * .95), (*h(.2620, y, .700 - .036 * L), r * .55, r * .55)], r, SKIN, 6, 1, side=(0, 1, 0), sharp=80)
    sweep(mb, [(*h(.2880, -.0260, .742), .0125, .0125), (*h(.2760, -.0480, .722), .0120, .0120), (*h(.2660, -.0560, .698), .0108, .0108), (*h(.2640, -.0520, .680), .0060, .0060)], .012, SKIN, 6, 2, sharp=80)
    if sx > 0:                                                                                      # Armbanduhr links
        q = lambda d, z: oval((c(.79), 0, z), X, Y, .0302 + d, .0368 + d, 16)
        skin(mb, [q(-.002, .784), q(.0026, .785), q(.0026, .800), q(-.002, .801)], "PAL_Leather", 40); W = at((c(.79) + .0315, 0, .7925), ALONG_X); turn(mb, [(.0140, 0), (.0150, .003), (.0130, .0055), (.0118, .0050), (0, .0050)], lambda j, k: BUCKLE if j < 3 else BUTTON, 14, W)
        plate(mb, [(-.001, -.001), (.001, -.001), (.001, .008), (-.001, .008)], .0008, EYE, W, z0=.0049); plate(mb, [(-.001, -.001), (.001, -.001), (.001, .006), (-.001, .006)], .0008, EYE, W @ _rot("Z", 110).to_4x4(), z0=.0050)

def _leg(mb, sx):
    x = sx * .096; K = PIVOT["ShinL"][2]
    fold = lambda a, z: .0026 * math.sin(50 * z + 2 * a) * bump(z, .50, .035) + .0024 * math.sin(40 * z - 2 * a) * bump(z, .66, .05)
    # Oberschenkel: oben Kugel um das Hueftgelenk (Kreis im YZ-Schnitt um z = 0.75), unten um das Knie
    body(mb, joint(K, x, .0725, .0830, .97, False) + [(K, x, 0, .0703, .0805, 2), (.500, x, -.001, .0745, .0845, 2), (.560, x, -.001, .0775, .0880, 2), (.640, x, 0, .0820, .0935, 2.1), (.710, x, 0, .0835, .0955, 2.1),
              (.750, x, 0, .0825, .0970, 2.0), (.790, x * .98, 0, .0740, .0884, 2), (.820, x * .95, 0, .0560, .0671, 2), (.840, x * .93, 0, .0300, .0356, 2)], PANTS, 18, 2, fold, top=.847, bottom=K - .0830 * .97, sharp=70)
    tr = tree_of(mb)
    patch(mb, at((sx * .5, .0, .600), _rot("Z", sx * 90) @ _rot("X", 90)), .070, .080, PANTS, .0030, 4, 3, tree=tr, puff=.0045); patch(mb, at((sx * .5, .0, .640), _rot("Z", sx * 90) @ _rot("X", 90)), .075, .022, PANTS, .0062, 4, 1, tree=tr)    # Beintasche

def _shin(mb, sx):
    x = sx * .096; K = PIVOT["ShinL"][2]
    fold = lambda a, z: .0038 * math.sin(58 * z + 1.5 * math.sin(a)) * bump(z, .305, .035) + .0018 * math.sin(50 * z + 2 * a) * bump(z, .40, .03)
    body(mb, [(.262, x, 0, .0600, .0660, 2), (.278, x, 0, .0720, .0795, 2), (.320, x, .002, .0695, .0780, 2), (.390, x, .003, .0690, .0790, 2), (K, x, 0, .0725, .0830, 2)] + joint(K, x, .0725, .0830, 1, True), PANTS, 18, 2, fold, top=K + .0830, sharp=70)
    patch(mb, at((x, -.5, .428), FACE_FRONT), .074, .064, PANTS, .0030, 4, 4, tree=tree_of(mb), puff=.0012)     # Knieflicken mit Naht
    # Socke und Stiefel
    sock = lambda d, z: oval((x, 0, z), X, Y, .0655 + d, .0735 + d, 16)
    skin(mb, [sock(-.012, .262), sock(.0015, .263), sock(.0052, .270), sock(.0045, .281), sock(-.004, .286), sock(-.014, .284)], SOCK, 60)
    body(mb, [(.100, x, .006, .0590, .0730, 2.2), (.140, x, .004, .0600, .0740, 2.2), (.190, x, .001, .0620, .0720, 2.1), (.240, x, 0, .0660, .0740, 2), (.262, x, 0, .0690, .0770, 2), (.2690, x, 0, .0665, .0745, 2)], BOOT, 16, 1)
    foot = spline([(.0960, .026, .040, .090), (.0880, .050, .034, .128), (.0550, .0635, .032, .152), (.0050, .0660, .032, .162), (-.0450, .0650, .032, .146), (-.0950, .0690, .032, .118), (-.1400, .0705, .032, .103), (-.1750, .0610, .034, .092), (-.1980, .0380, .038, .076)], 1)
    tilt = lambda y: sx * -.004 * max(0, -y / .2)
    skin(mb, [oval((x + tilt(y), y, (a + b) / 2), X, Z, w, (b - a) / 2, 14, 2.5) for y, w, a, b in foot], lambda j, k: "PAL_LeatherDark" if j >= 6 else BOOT, 60)
    half = [(y, w) for y, w, _, _ in spline([(.1010, .0250, 0, 0), (.0920, .0530, 0, 0), (.0500, .0680, 0, 0), (0, .0670, 0, 0), (-.0500, .0670, 0, 0), (-.1000, .0740, 0, 0), (-.1450, .0745, 0, 0), (-.1830, .0620, 0, 0), (-.2060, .0330, 0, 0)], 2)]
    out = [(x + w + tilt(y), y) for y, w in half] + [(x - w + tilt(y), y) for y, w in reversed(half)]
    plate(mb, out, .022, SOLE, ch=.003, sharp=40, z0=.017); plate(mb, out, .0060, "PAL_Batter", at((0, 0, 0)), sharp=40, z0=.0385)      # Laufsohle, Rahmennaht
    for y0, y1 in ((.094, .036), (-.040, -.066), (-.074, -.100), (-.108, -.134), (-.142, -.168)):                                       # Absatz und Stollen
        w = min(.060, .064 if y1 > -.15 else .052); mb.box((2 * w, y0 - y1, .018), loc=(x + tilt((y0 + y1) / 2), (y0 + y1) / 2, .009), mat=SOLE, bevel=0)
    tr = tree_of(mb)                                                                                 # Zunge, Schnuerung ueber Kreuz, Schleife
    L = [(-.0890, .118), (-.0700, .137), (-.0560, .158), (-.0560, .182), (-.0580, .206), (-.0600, .230), (-.0620, .250)]
    pt = lambda i, s, d=.0035: (lambda h: h[0] + h[1] * d)(tr.ray_cast(Vector((x + s * (.021 - .001 * i), L[i][0] - .30 * .75, L[i][1] + .30 * (.66 if i < 2 else .28))), Vector((0, .75, -(.66 if i < 2 else .28))).normalized()))
    for i in range(len(L)):
        if pt(i, 1) is None: continue
        for s in (-1, 1):
            p = pt(i, s, .0005); rivet(mb, facing(p, (s * .4, -1, .3)), .0042, BUCKLE, 6)
            if i < len(L) - 1: sweep(mb, [pt(i, s), pt(i, s * .05, .0062).lerp(pt(i + 1, -s * .05, .0062), .5), pt(i + 1, -s)], .0024, SOCK, 3, 1)
    e = pt(len(L) - 1, 0, .004)
    for s in (-1, 1): sweep(mb, [e, e + Vector((s * .020, -.008, .006)), e + Vector((s * .030, -.008, -.010)), e + Vector((s * .012, -.005, -.006)), e], .0024, SOCK, 3, 1)
    patch(mb, at((x, .5, .205), FACE_BACK), .020, .110, "PAL_LeatherDark", .0028, 2, 4, tree=tr)         # Fersenriemen

def _backpack(mb):
    cy = .205; rng = random.Random(3)
    fold = lambda a, z: .0035 * math.sin(5 * a + 40 * z) * bump(z, .95, .05) + .0030 * math.sin(7 * a - 30 * z) * bump(z, 1.12, .05)
    body(mb, [(.900, 0, cy, .128, .068, 3.4), (.915, 0, cy, .146, .084, 3.4), (.970, 0, cy, .154, .091, 3.4), (1.070, 0, cy, .152, .090, 3.4), (1.150, 0, cy - .002, .146, .084, 3.2), (1.205, 0, cy - .006, .132, .072, 3.0), (1.222, 0, cy - .006, .110, .056, 2.8)], PACK, 22, 1, fold)
    # Deckel mit umlaufender Schuerze
    lid = lambda d, z, k=1.0: [Vector((p.x, p.y, p.z - .050 * max(0, (p.y - cy) / .09) ** 2 * (1 if z < 1.2 else .2))) for p in oval((0, cy + .001, z), X, Y, (.150 + d) * k, (.089 + d) * k, 22, 3.3)]
    skin(mb, [lid(-.008, 1.166), lid(.0045, 1.164), lid(.0050, 1.186), lid(-.0010, 1.212), lid(0, 1.232, .90), lid(0, 1.242, .68), lid(0, 1.245, .35)], FLAP, 60)
    tr = tree_of(mb); B = lambda x, z, r=0: at((x, .6, z), FACE_BACK @ _rot("Z", r))
    patch(mb, B(0, 1.005), 1, 1, PACK, .0060, 6, 4, tree=tr, puff=.0200, shape=lambda s, t: ((s - .5) * .170, (t - .5) * .118)); t2 = tree_of(mb)     # Aussentasche
    patch(mb, B(0, 1.052), 1, 1, FLAP, .0100, 6, 3, tree=t2, shape=lambda s, t: ((s - .5) * .178, .016 - (1 - t) * (.036 + .010 * (1 - abs(2 * s - 1))))); t3 = tree_of(mb); p, nn, _, _ = t3.ray_cast(Vector((0, .6, 1.026)), -Y); rivet(mb, facing(p, nn), .0070, BUCKLE, 10)
    for sx in (-1, 1):                                                                               # Deckelriemen mit Schnallen
        strap(mb, [((sx * .088, cy, 1.6), -Z), ((sx * .088, cy + .045, 1.6), -Z), ((sx * .088, .5, 1.275), (0, -.80, -.24)), ((sx * .088, .6, 1.170), -Y), ((sx * .088, .6, 1.130), -Y), ((sx * .088, .6, 1.080), -Y)], .021, .0038, STRAP, X, t3)
        t4 = tree_of(mb); p, nn, _, _ = t4.ray_cast(Vector((sx * .088, .6, 1.118)), -Y); plate(mb, rrect(.032, .026, .004, 2), .0032, BUCKLE, facing(p, nn), holes=[rrect(.020, .014, .002, 1)])
        S = at((sx * .6, cy, .990), _rot("Z", sx * 90) @ _rot("X", 90))                                 # Seitentaschen
        patch(mb, S, .096, .120, PACK, .0100, 4, 4, tree=tr, puff=.0140); patch(mb, at((sx * .6, cy, 1.048), _rot("Z", sx * 90) @ _rot("X", 90)), .102, .030, FLAP, .0190, 4, 1, tree=tr)
    sweep(mb, [(-.028, cy - .055, 1.236), (-.022, cy - .062, 1.262), (.022, cy - .062, 1.262), (.028, cy - .055, 1.236)], .0060, STRAP, 6, 3, ry=.004)      # Haltegriff
    # Schlafrolle unter dem Sack: gerollte Decke mit Schnecke an den Enden, zwei Riemen
    zr, rr = .854, .0560; M = at((-.180, cy, zr), ALONG_X)
    turn(mb, [(rr * .90, 0), (rr, .008), (rr * 1.01, .060), (rr * .955, .085), (rr * 1.01, .115), (rr, .180), (rr * 1.01, .245), (rr * .955, .275), (rr * 1.01, .300), (rr, .352), (rr * .90, .360)], ROLL, 18, M, sharp=60)
    for sx in (-1, 1):
        sp = [(sx * .1805, cy + (.008 + .0052 * i / 2) * math.cos(i * .9), zr + (.008 + .0052 * i / 2) * math.sin(i * .9)) for i in range(16)]; sweep(mb, sp, .0022, "PAL_WoolCream", 3, 2)
        turn(mb, bead(rr * .955 + .0045, -.012, .012, .0015), STRAP, 18, at((sx * .0955, cy, zr), ALONG_X)); plate(mb, rrect(.030, .024, .004, 2), .0034, BUCKLE, at((sx * .0955, cy + rr + .0008, zr), FACE_BACK), holes=[rrect(.018, .012, .002, 1)])
    # Emailbecher am Riemen links
    C = at((.158, cy + .052, 1.062), _rot("Z", 25) @ _rot("X", 8)); turn(mb, [(.0200, -.040), (.0225, -.038), (.0235, -.004), (.0248, -.002), (.0240, 0), (.0215, -.003), (.0205, -.030)], lambda j, k: "PAL_EnamelBlue" if j in (2, 3) else "PAL_FlowerWhite", 14, C)

def even_skin(ob):
    """Haut, Wangen und Haar auf einen kleinen Fleck der Textur zusammenziehen: sonst zeichnen sich im Gesicht die UV-Inseln als Kacheln ab."""
    me = ob.data; uv = me.uv_layers[0].data; idx = {i for i, m in enumerate(me.materials) if m.name in (SKIN, CHEEK, HAIR, EYE)}
    loops = [l for p in me.polygons if p.material_index in idx for l in p.loop_indices]
    if not loops: return
    us, vs = [uv[l].uv.x for l in loops], [uv[l].uv.y for l in loops]; k = .02 / max(max(us) - min(us), max(vs) - min(vs))
    u0, v0 = min(us), min(vs)
    for l in loops: a = uv[l].uv; uv[l].uv = (.5 + (a.x - u0) * k, .5 + (a.y - v0) * k)

BUILD = {"Hips": _hips, "Torso": _torso, "Head": _head, "Hat": _hat, "ArmL": lambda mb: _arm(mb, 1), "ArmR": lambda mb: _arm(mb, -1),
         "ForearmL": lambda mb: _forearm(mb, 1), "ForearmR": lambda mb: _forearm(mb, -1),
         "LegL": lambda mb: _leg(mb, 1), "LegR": lambda mb: _leg(mb, -1), "ShinL": lambda mb: _shin(mb, 1), "ShinR": lambda mb: _shin(mb, -1), "Backpack": _backpack}

def ranger(name=NAME):
    """Baut die Figur. Rueckgabe: (Wurzelknoten, {Knotenname: Objekt}). Jedes Mesh hat seinen Ursprung am Gelenk."""
    coll = bpy.context.scene.collection
    root = bpy.data.objects.new(name, None); coll.objects.link(root)
    nodes = {}
    for part in PIVOT:
        if part in BUILD:
            mb = MeshBuilder(); BUILD[part](mb)
            ob = done(mb, part); even_skin(ob); ob.data.name = f"{name}_{part}"
            ob.data.transform(Matrix.Translation(-Vector(PIVOT[part])))
        else:
            ob = bpy.data.objects.new(part, None); coll.objects.link(ob); ob.empty_display_size = 0.05
        nodes[part] = ob
    for part, ob in nodes.items():
        parent = PARENT[part]
        ob.parent = nodes[parent] if parent else root
        ob.location = Vector(PIVOT[part]) - (Vector(PIVOT[parent]) if parent else Vector((0, 0, 0)))
    bpy.context.view_layer.update()
    return root, nodes

# Tri-Budget (Obergrenze); der Validator liest diese Tabelle als Text (validate_models.py, BUDGET_SOURCES)
BUDGET = {"SM_Char_Ranger": 28000}   # ueber dem Richtwert 9000 aus stil_reich.md: hoechstens vier Figuren im Bild, eine davon oft nah
