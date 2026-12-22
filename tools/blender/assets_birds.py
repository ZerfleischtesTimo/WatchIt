"""Voegel als reine Deko (godot/src/World/Birds.cs): ein kleiner Singvogel und ein Greifvogel.
Jede Funktion gibt ein Objekt zurueck: Meter, Z-up, Front -Y (Schnabel), +X = linke Seite des Vogels, nur PAL_*-Material,
alle Inseln geschlossen. Koerper rund und glatt schattiert, Fluegel und Schwanz aus einzelnen Federn in Lagen (docs/art/stil_reich.md).

Kleiner Singvogel (frei erfunden, meisenartig: blaue Kappe und Ruecken, gelber Bauch, weisse Wangen), Laenge 15 cm:
  SM_Fauna_BirdPerch  sitzend, Fluegel angelegt. Pivot = Fuesse (Boden-Mitte).
  SM_Fauna_BirdBody   Flugkoerper ohne Fluegel, Beine angezogen. Pivot = Koerpermitte (zwischen den Fluegelansaetzen).
  SM_Fauna_BirdWing   ein Fluegel, Pivot = Ansatz, Spitze nach +X. Oben und unten gleich (spiegelsymmetrisch zu z = 0):
                      das Spiel dreht ihn fuer die rechte Seite um 180 Grad um die Laengsachse, statt ihn zu spiegeln.
                      Der Fluegelschlag ist eine Drehung um die Laengsachse (Y hier, Z in Godot), keine Armature.
Greifvogel (bussardartig), Spannweite 1.2 m:
  SM_Fauna_HawkGlide  starre Gleitpose mit leichter V-Stellung und gespreizten Handschwingen. Pivot = Koerpermitte.
                      Er kreist 80 bis 150 m hoch: gebaut ist nur, was von unten als Silhouette zaehlt.

Federn sind duenne, geschlossene Rautenprofile, keine Karten; benachbarte Federn sind abwechselnd dicker, damit nichts flimmert.
Aufruf ueber tools/blender/export_birds.py."""
import math
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_tools import TAU, spline, skin, turn, ball, sweep, facing, tree_of, patch, done

X, Y, Z = Vector((1, 0, 0)), Vector((0, 1, 0)), Vector((0, 0, 1))
BLUE, DEEP, YELLOW, WHITE, DARK, LEG = "PAL_BerryBlue", "PAL_BerryDark", "PAL_FlowerYellow", "PAL_FlowerWhite", "PAL_Rubber", "PAL_LeatherDark"
HAWK_TOP, HAWK_BELLY, HAWK_TIP, HAWK_TAIL, HAWK_MID = "PAL_LeatherDark", "PAL_Batter", "PAL_Rubber", "PAL_Crust", "PAL_Leather"

# --- Bausteine -------------------------------------------------------------------------------
def body(mb, secs, mat, n=14, sub=2, nose=None, tail=None):
    """Runder Koerper aus Querschnitten [(y, z, Neigung Grad, halbe Breite, Hoehe oben, Hoehe unten)] vom Kopf zum Schwanz.
    mat(t, w) = Material: t = Lage 0..1 entlang der Schnitte, w = Winkel 0 (oben) .. 180 (unten). nose / tail = Pole."""
    S = spline(secs, sub); rings = []
    for y, z, pitch, hw, hu, hd in S:
        p = math.radians(pitch); u = Vector((0, math.sin(p), math.cos(p))); c = Vector((0, y, z)); ring = []
        for i in range(n):
            a = TAU * i / n; k = math.cos(a); ring.append(c + X * (hw * math.sin(a)) + u * ((hu if k > 0 else hd) * k))
        rings.append(ring)
    a0 = 1 if nose else 0
    if nose: rings.insert(0, [Vector(nose)])
    if tail: rings.append([Vector(tail)])
    m = len(S) - 1
    skin(mb, rings, lambda j, k: mat(min(1, max(0, (j - a0 + .5) / m)), abs(((k + .5) / n * 360 + 180) % 360 - 180)), 75)

def feather(mb, p, d, L, w, t, mat, n=Z, tip=None, sag=0.0, under=None):
    """Eine Feder ab p in Richtung d: Rautenprofil, laeuft in eine runde Spitze aus. n = Flaechennormale, tip = Farbe der Spitze,
    sag = Durchhang der Spitze entlang -n, under = Farbe der Unterseite."""
    d = Vector(d).normalized(); n = Vector(n); n = (n - d * n.dot(d)).normalized(); s = n.cross(d); p = Vector(p); rows = []
    for f, k in ((0, .85), (.35, .97), (.70, 1.0), (.90, .72), (1.0, .18)):
        c = p + d * (L * f) - n * (sag * f * f); rows.append([c - s * (w * k / 2), c + n * (t * (.4 + .6 * k)), c + s * (w * k / 2), c - n * (t * (.4 + .6 * k))])
    skin(mb, rows, lambda j, k: tip if tip and j >= 2 else (under if under and k >= 2 else mat), 40)

def fan(mb, stations, w, t, mat, n=Z, tip=None, sag=0.0, under=None):
    """Federreihe: stations = [(Ansatz, Richtung, Laenge)]."""
    for i, (p, d, L) in enumerate(stations): feather(mb, p, d, L, w, t * (1.0 if i % 2 else 1.35), mat, n, tip, sag, under)

def eye(mb, p, r, side):
    """Dunkles Knopfauge mit Glanzpunkt."""
    p = Vector(p); ball(mb, r, p, DARK, 8, 5); ball(mb, r * .34, p + Vector((side * r * .72, -r * .45, r * .55)), WHITE, 5, 3)

def beak(mb, p, d, r, L, mat):
    """Kegelschnabel in zwei Haelften (Ober- und Unterschnabel)."""
    d = Vector(d).normalized(); M = facing(p, d); turn(mb, [(r, -r * .8), (r * .92, L * .25), (r * .45, L * .72), (0, L)], mat, 8, M, sy=.62, sharp=70)
    turn(mb, [(r * .8, -r * .8), (r * .72, L * .25), (0, L * .82)], mat, 8, facing(Vector(p) - Vector((0, 0, r * .42)), d), sy=.5, sharp=70)

lerp = lambda a, b, t: a + (b - a) * t

def _song(t, w):
    """Zeichnung des Singvogels: Kappe und Ruecken blau, Wange weiss, dunkler Augenstreif und Kehle, Bauch gelb."""
    if t < .36:
        if w < 52: return BLUE
        if w < 78: return DEEP if t > .04 else BLUE
        if w < 128: return WHITE
        return DEEP
    if t < .44: return DEEP if w > 118 else BLUE
    return BLUE if w < 58 else (WHITE if t > .86 else YELLOW)

# --- Kleiner Singvogel -----------------------------------------------------------------------
def bird_body(name="SM_Fauna_BirdBody"):
    """Flugkoerper des Singvogels, waagrecht gestreckt, Schnabelspitze y = -0.076, Schwanzende y = +0.092.
    Pivot = Koerpermitte; die Fluegel (SM_Fauna_BirdWing) setzt das Spiel bei x = +-0.019, z = +0.006 an."""
    mb = MeshBuilder()
    body(mb, [(-.062, .0045, 0, .0085, .0080, .0080), (-.053, .0055, 0, .0148, .0148, .0130), (-.041, .0055, 0, .0168, .0165, .0150), (-.028, .0035, 0, .0178, .0160, .0168), (-.010, .0005, 0, .0225, .0190, .0215),
              (.012, .0000, 0, .0220, .0185, .0210), (.034, .0015, 0, .0160, .0135, .0145), (.052, .0030, 0, .0085, .0070, .0070)], _song, nose=(0, -.0655, .004), tail=(0, .060, .0035))
    beak(mb, (0, -.0635, .0035), (0, -1, -.06), .0046, .0125, DARK)
    for sx in (-1, 1): eye(mb, (sx * .0142, -.0480, .0085), .0032, sx)
    fan(mb, [((x * .0040, .046, .0045 - abs(x) * .0004), (x * .115, 1, .03), .0460 - .0012 * abs(x)) for x in (-3, -2, -1, 0, 1, 2, 3)], .0098, .0008, BLUE, tip=DEEP)      # Schwanzfaecher
    fan(mb, [((x * .0050, .036, .0075), (x * .10, 1, -.05), .026) for x in (-1, 0, 1)], .0100, .0012, BLUE)                                                                  # Buerzel
    for sx in (-1, 1): ball(mb, .0042, (sx * .0075, .034, -.0105), LEG, 6, 4, (.8, 1.6, .7))                                                                                # angezogene Fuesse
    return done(mb, name)

def bird_wing(name="SM_Fauna_BirdWing"):
    """Ein Fluegel des Singvogels, 10.5 cm vom Ansatz (Pivot) bis zur Spitze in +X, Vorderkante bei -Y: Handschwingen, Armschwingen,
    zwei Lagen Decken mit weisser Binde. Jede Lage ist dicker als die darunter, alles symmetrisch zu z = 0 (siehe Modulkopf)."""
    mb = MeshBuilder()
    fan(mb, [((lerp(.050, .066, t), lerp(.002, -.014, t), 0), (lerp(.20, 1.0, t), lerp(1.0, .30, t), 0), lerp(.040, .0415, t)) for t in (0, .2, .4, .6, .8, 1)], .0125, .0007, DEEP)          # Handschwingen
    fan(mb, [((.004 + i * .0095, -.002, 0), (.06 + .02 * i, 1, 0), .036 + .0008 * i) for i in range(5)], .0135, .0007, BLUE, tip=DEEP)                                                       # Armschwingen
    fan(mb, [((.006 + i * .0100, -.016 + .0010 * max(0, i - 3), 0), (.10 + .06 * i, 1, 0), .0325 - .0008 * i) for i in range(6)], .0130, .0014, BLUE, tip=WHITE)                                                    # grosse Decken mit Binde
    fan(mb, [((.004 + i * .0122, (-.018, -.021, -.0235, -.0240, -.0215, -.0165)[i], 0), (.12 + .08 * i, 1, 0), .0245) for i in range(6)], .0145, .0021, BLUE)                                                                           # kleine Decken
    sweep(mb, [(-.004, -.012, 0, .0070, .0032), (.020, -.0215, 0, .0065, .0030), (.046, -.0245, 0, .0060, .0028), (.066, -.0180, 0, .0045, .0024), (.082, -.0080, 0, .0018, .0013)], .006, BLUE, 8, 2, side=(0, 1, 0), sharp=70)
    return done(mb, name)

def bird_perch(name="SM_Fauna_BirdPerch"):
    """Sitzender Singvogel, 9 cm hoch: runder Koerper aufgerichtet (Achse 50 Grad), Schwanz schraeg nach hinten unten, angelegte Fluegel
    aus Decken und Schwingen, Beine mit Zehen und Krallen. Pivot = Fuesse, Mitte der Standflaeche."""
    mb = MeshBuilder()
    body(mb, [(-.0420, .0765, 0, .0085, .0080, .0080), (-.0340, .0775, 2, .0148, .0140, .0130), (-.0230, .0765, 12, .0168, .0155, .0152), (-.0120, .0700, 30, .0180, .0160, .0172), (-.0010, .0550, 48, .0232, .0205, .0232),
              (.0110, .0400, 50, .0225, .0195, .0215), (.0235, .0290, 44, .0155, .0135, .0145), (.0350, .0215, 38, .0080, .0070, .0070)], _song, nose=(0, -.0455, .0755), tail=(0, .041, .0175))
    beak(mb, (0, -.0435, .0755), (0, -1, -.10), .0046, .0125, DARK)
    for sx in (-1, 1): eye(mb, (sx * .0143, -.0300, .0805), .0032, sx)
    t = Vector((0, math.cos(math.radians(22)), -math.sin(math.radians(22)))); n = Vector((0, -t.z, t.y))
    fan(mb, [(Vector((x * .0026, .029, .0265)) - n * abs(x) * .0004, t + X * (x * .045), .0480 - .0010 * abs(x)) for x in (-3, -2, -1, 0, 1, 2, 3)], .0082, .0008, BLUE, n, DEEP)
    a, b = Vector((0, -.012, .0665)), Vector((0, .036, .0235)); d = (b - a).normalized(); u = Vector((0, -d.z, d.y)); size = (b - a).length      # Fluegel: Achse a -> b, u = Ruecken
    tr = tree_of(mb)
    for sx in (-1, 1):
        for i in range(4):                                                                              # Handschwingen: frei, laufen ueber dem Buerzel auf den Schwanz
            p = a + d * (size * .60) + u * (.0085 - .0042 * i) + X * (sx * (.0165 - .0006 * i)); q = b + d * (.0130 - .0022 * i) + u * (.0065 - .0022 * i) + X * (sx * .0062); feather(mb, p, q - p, (q - p).length, .0062, .0012 + .0003 * (i % 2), DEEP, X * (sx * .55) + u)
        M = Matrix((d, u, X * sx)).transposed().to_4x4(); M.translation = a + X * (sx * .06)
        def lay(f0, h0, f1, h1, w, lift, mat, tip=None):                                                # Feder, die dem Koerper folgt
            def shp(s, t, a0=0.0, a1=1.0):
                f = a0 + (a1 - a0) * s; k = (.80 + .20 * min(1, f * 3)) * math.sqrt(max(.05, 1 - max(0, (f - .62) / .38) ** 2)); return (size * (f0 + (f1 - f0) * f), h0 + (h1 - h0) * f + (t - .5) * w * k)
            for a0, a1, m in (((0, .70, mat), (.70, 1.0, tip)) if tip else ((0, 1.0, mat),)): patch(mb, M, 1, 1, m, lift, 4 if a1 - a0 > .5 else 2, 2, tree=tr, sink=.0008, dist=.12, sharp=70, shape=lambda s, t, a0=a0, a1=a1: shp(s, t, a0, a1) if sx > 0 else shp(s, 1 - t, a0, a1))
        for i in range(4): lay(.34, .0098 - .0054 * i, .98 - .05 * i, .0062 - .0040 * i, .0074, .0013 + .0003 * (i % 2), BLUE, DEEP)                                               # Armschwingen
        for i in range(4): lay(.12, .0112 - .0064 * i, .64 - .03 * i, .0098 - .0056 * i, .0084, .0023 + .0003 * (i % 2), BLUE, WHITE)                                               # grosse Decken mit Binde
        for i in range(3): lay(-.06 + .02 * abs(i - 1), .0088 - .0072 * i, .40 - .02 * i, .0092 - .0074 * i, .0104, .0032 + .0004 * (i % 2), BLUE)                                   # Schulterdecken
        foot = Vector((sx * .0092, -.001, .0030)); ball(mb, .0068, (sx * .0085, .004, .0290), YELLOW, 8, 5, (1, 1, 1.25))
        sweep(mb, [(sx * .0085, .0035, .0270), (sx * .0088, .0030, .0140), foot], .0014, LEG, 6, 1)
        for ang, L in ((-28, .0125), (0, .0140), (28, .0125), (180, .0095)):                             # drei Zehen vorn, eine hinten
            c, s = math.sin(math.radians(ang)), -math.cos(math.radians(ang)); sweep(mb, [foot, foot + Vector((c * L * .6, s * L * .6, -.0014)), foot + Vector((c * L, s * L, -.0026))], .0012, LEG, 5, 1, ry=.0010)
    ob = done(mb, name); lo = min(v.co.z for v in ob.data.vertices)
    for v in ob.data.vertices: v.co.z -= lo
    return ob

# --- Greifvogel ------------------------------------------------------------------------------
def hawk_glide(name="SM_Fauna_HawkGlide"):
    """Greifvogel in starrer Gleitpose: Spannweite 1.2 m, Laenge 0.56 m, Fluegel in flachem V, je sieben gespreizte Handschwingen,
    Armschwingen und Decken als Federreihen, gefaecherter Schwanz mit dunkler Endbinde. Oben dunkelbraun, unten hell mit dunklen
    Fluegelspitzen (so liest man ihn gegen den Himmel). Pivot = Koerpermitte."""
    mb = MeshBuilder()
    def coat(t, w): return HAWK_TOP if w < 62 or t < .10 else (HAWK_MID if t < .42 and w > 75 else HAWK_BELLY)
    body(mb, [(-.222, .008, 0, .022, .022, .018), (-.200, .010, 0, .036, .034, .030), (-.165, .008, 0, .040, .037, .037), (-.115, .003, 0, .053, .044, .050), (-.030, .000, 0, .062, .048, .056),
              (.060, .001, 0, .052, .040, .046), (.140, .004, 0, .033, .024, .026), (.195, .006, 0, .018, .012, .012)], coat, 14, 2, nose=(0, -.234, .006), tail=(0, .215, .006))
    turn(mb, [(.012, -.012), (.0125, .004), (.010, .016), (.004, .028), (0, .030)], YELLOW, 8, facing((0, -.226, .005), (0, -1, -.35)), sharp=70); ball(mb, .006, (0, -.250, -.006), HAWK_TIP, 6, 4, (.7, .8, 1.3))
    for sx in (-1, 1): eye(mb, (sx * .0315, -.206, .018), .0065, sx); ball(mb, .015, (sx * .024, .100, -.036), YELLOW, 7, 5, (.8, 2.0, .7))
    fan(mb, [((x * .009, .150, .006 - abs(x) * .0008), (x * .125, 1, .01), .158 - .004 * abs(x)) for x in (-4, -3, -2, -1, 0, 1, 2, 3, 4)], .044, .0026, HAWK_TAIL, tip=HAWK_TOP)
    def zz(x): return .004 + .10 * (max(0, x - .04)) ** 1.05
    for sx in (-1, 1):
        nz = Vector((-sx * .10, 0, 1)); P = lambda x, y, dz=0: Vector((sx * x, y, zz(x) + dz))
        fan(mb, [(P(.470 + .002 * i, -.085 + .020 * i), (sx * lerp(1.0, .52, i / 6), lerp(-.10, 1.0, i / 6), lerp(.16, .06, i / 6)), (.118, .138, .146, .146, .140, .130, .122)[i]) for i in range(7)], .031, .0024, HAWK_MID, nz, HAWK_TIP)
        lead = lambda x: -.058 - .30 * min(x, .12) * .9 - (.10 * min(max(0, x - .12), .20)) + .10 * max(0, x - .36)
        fan(mb, [(P(.050 + .044 * i, -.030), (sx * (.03 + .035 * i), 1, .02), .138 + .0035 * (i % 3) - .0016 * i) for i in range(10)], .058, .0024, HAWK_MID, nz, HAWK_TOP, under=HAWK_BELLY)     # Armschwingen
        fan(mb, [(P(.050 + .056 * i, lead(.050 + .056 * i)), (sx * (.04 + .04 * i), 1, .02), .138 - .004 * i) for i in range(8)], .072, .0062, HAWK_TOP, nz, HAWK_MID, under=HAWK_BELLY)           # Decken
        A = [(.020, -.058, .034, .014), (.120, -.088, .032, .013), (.240, -.106, .029, .012), (.350, -.112, .026, .011), (.440, -.104, .022, .009), (.500, -.085, .012, .006)]
        rows = []
        for x, y, w, t in spline(A, 2): c = P(x, y); rows.append([c + Vector((0, w * math.cos(TAU * k / 10), t * math.sin(TAU * k / 10))) for k in range(10)])
        skin(mb, rows, lambda j, k: HAWK_TOP if k < 5 else HAWK_BELLY, 75)
    return done(mb, name)

def make_all():
    """Alle Vogel-Modelle in fester Reihenfolge (Name -> Objekt)."""
    obs = [bird_perch(), bird_body(), bird_wing(), hawk_glide()]
    return {o.name: o for o in obs}

# Tri-Budgets (Obergrenzen); der Validator liest diese Tabelle als Text (validate_models.py, BUDGET_SOURCES)
BUDGET = {"SM_Fauna_BirdPerch": 3600, "SM_Fauna_BirdBody": 1150, "SM_Fauna_BirdWing": 1000, "SM_Fauna_HawkGlide": 3500}
