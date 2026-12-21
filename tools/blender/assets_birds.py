"""Voegel als reine Deko (godot/src/World/Birds.cs): ein kleiner Singvogel und ein Greifvogel.
Jede Funktion gibt ein Objekt zurueck: Meter, Z-up, Front -Y (Schnabel), +X = linke Seite des Vogels, nur PAL_*-Material,
alle Inseln geschlossen und flach schattiert (facettiert, keine weichen Rundungen).

Kleiner Singvogel (frei erfunden, meisenartig: blaue Kappe und Ruecken, gelber Bauch, weisse Wangen), Laenge 15 cm:
  SM_Fauna_BirdPerch  sitzend, Fluegel angelegt. Pivot = Fuesse (Boden-Mitte).
  SM_Fauna_BirdBody   Flugkoerper ohne Fluegel, Beine angezogen. Pivot = Koerpermitte (zwischen den Fluegelansaetzen).
  SM_Fauna_BirdWing   ein Fluegel, Pivot = Ansatz, Spitze nach +X. Oben und unten gleich (spiegelsymmetrisch zu z = 0):
                      das Spiel dreht ihn fuer die rechte Seite um 180 Grad um die Laengsachse, statt ihn zu spiegeln.
                      Der Fluegelschlag ist eine Drehung um die Laengsachse (Y hier, Z in Godot), keine Armature.
Greifvogel (bussardartig), Spannweite 1.2 m:
  SM_Fauna_HawkGlide  starre Gleitpose mit leichter V-Stellung und gespreizten Handschwingen. Pivot = Koerpermitte.
                      Er kreist 80 bis 150 m hoch: gebaut ist nur, was von unten als Silhouette zaehlt.

Fluegel und Schwanz sind duenne, geschlossene Platten (mindestens 2 mm stark), keine Karten.
Aufruf ueber tools/blender/export_birds.py."""
import math
from mathutils import Vector
from stylekit import MeshBuilder
from assets_style import _island

X = Vector((1, 0, 0))
BLUE, YELLOW, WHITE, DARK = "PAL_BerryBlue", "PAL_FlowerYellow", "PAL_FlowerWhite", "PAL_MetalDark"
HAWK_TOP, HAWK_BELLY, HAWK_TIP, HAWK_TAIL = "PAL_WoodDark", "PAL_Canvas", "PAL_WoodCharred", "PAL_MetalRust"

# --- Bausteine -------------------------------------------------------------------------------
def loft(mb, rings, mat):
    """Geschlossene Insel aus Ringen gleicher Punktzahl (Reihenfolge je Ring gleich), beide Enden gedeckelt.
    mat(j, k) = Material der Flaeche zwischen Ring j und j+1 am Segment k (Punkt k bis k+1);
    mat(-1, 0) / mat(len-1, 0) = Deckel vorn / hinten."""
    n = len(rings[0]); verts = [p for r in rings for p in r]; faces = []
    for j in range(len(rings) - 1):
        for k in range(n):
            a, b = j * n + k, j * n + (k + 1) % n
            faces.append(((a, b, b + n, a + n), mat(j, k)))
    faces.append((tuple(reversed(range(n))), mat(-1, 0)))
    faces.append((tuple(range((len(rings) - 1) * n, len(rings) * n)), mat(len(rings) - 1, 0)))
    _island(mb, verts, faces)

def hexring(y, z, pitch, hw, hu, hd):
    """Sechseck quer zur Koerperachse. pitch = Neigung der Achse (Grad, Kopf nach oben), hw = halbe Breite,
    hu / hd = Hoehe ueber / unter der Mitte. Punkt 0 oben, dann ueber die rechte Seite (-X) nach unten."""
    p = math.radians(pitch); u = Vector((0, math.sin(p), math.cos(p))); c = Vector((0, y, z)); pts = []
    for k in range(6):
        a = math.radians(90 + 60 * k); s = math.sin(a)
        pts.append(c + X * (hw * math.cos(a)) + u * ((hu if s > 0 else hd) * s))
    return pts

HEX_TOP, HEX_SIDE = (0, 5), (1, 4)     # Segmente des Sechsecks: oben, Seiten; der Rest ist unten

def rectring(c, across, hw, normal, ht):
    """Rechteck: Mitte c, halbe Breite hw entlang across, halbe Staerke ht entlang normal. Segment 0 = Oberseite, 2 = Unterseite."""
    c, a, n = Vector(c), Vector(across) * hw, Vector(normal) * ht
    return [c - a + n, c + a + n, c + a - n, c - a - n]

def plate_mat(top, bottom, edge=None):
    """Material einer Platte aus rectring: Oberseite, Unterseite, Kanten und Deckel."""
    edge = edge or top
    return lambda j, k: edge if j < 0 or k in (1, 3) else (top if k == 0 else bottom)

def wing_rings(stations, sx=1.0):
    """Fluegel-Ringe aus Stationen (x, Vorderkante y, Hinterkante y, halbe Staerke, z)."""
    return [rectring((sx * x, (lead + trail) / 2, z), (0, 1, 0), (trail - lead) / 2, (0, 0, 1), ht) for x, lead, trail, ht, z in stations]

def beak(mb, y, z, pitch, r, length, mat):
    """Kegelschnabel: Sechseck am Kopf, laeuft nach vorn spitz zu (Spitze 0.6 mm breit, damit die Insel geschlossen bleibt)."""
    p = math.radians(pitch); d = Vector((0, -math.cos(p), math.sin(p))) * length
    tip = Vector((0, y, z)) + d
    loft(mb, [hexring(tip.y, tip.z, pitch, 0.0006, 0.0006, 0.0006), hexring(y, z, pitch, r, r, r)], lambda j, k: mat)

def box_pts(c, sx, sy, sz):
    """Kleiner scharfkantiger Quader als zwei Ringe (Auge, Zehen)."""
    c = Vector(c)
    return [rectring(c - Vector((0, sy / 2, 0)), X, sx / 2, (0, 0, 1), sz / 2), rectring(c + Vector((0, sy / 2, 0)), X, sx / 2, (0, 0, 1), sz / 2)]

# --- Kleiner Singvogel -----------------------------------------------------------------------
def _songbird_mat(head_rings):
    """Kappe und Ruecken blau, Wangen weiss, Flanken und Bauch gelb. head_rings = so viele Ring-Abschnitte gehoeren zum Kopf."""
    def mat(j, k):
        if j < 0: return DARK                       # Deckel vorn (unter dem Schnabel verborgen)
        if k in HEX_TOP: return BLUE
        if j < head_rings: return WHITE if k in HEX_SIDE else YELLOW
        return YELLOW
    return mat

def bird_body(name="SM_Fauna_BirdBody"):
    """Flugkoerper des Singvogels, waagrecht gestreckt, Schnabelspitze y = -0.076, Schwanzende y = +0.092.
    Pivot = Koerpermitte; die Fluegel (SM_Fauna_BirdWing) setzt das Spiel bei x = +-0.019, z = +0.006 an."""
    mb = MeshBuilder()
    rings = [hexring(-0.060, 0.004, 0, 0.007, 0.007, 0.007), hexring(-0.048, 0.005, 0, 0.016, 0.016, 0.014),
             hexring(-0.030, 0.004, 0, 0.017, 0.016, 0.016), hexring(-0.010, 0.000, 0, 0.023, 0.020, 0.022),
             hexring(0.020, 0.000, 0, 0.021, 0.018, 0.020), hexring(0.045, 0.002, 0, 0.012, 0.010, 0.010),
             hexring(0.056, 0.003, 0, 0.006, 0.005, 0.005)]
    loft(mb, rings, _songbird_mat(2))
    beak(mb, -0.059, 0.004, 0, 0.0055, 0.017, DARK)
    for sx in (-1, 1):                                                   # Augen, halb in der Wange
        loft(mb, box_pts((sx * 0.0128, -0.044, 0.007), 0.003, 0.005, 0.005), lambda j, k: DARK)
    # Schwanz: Platte, faechert nach hinten auf
    loft(mb, [rectring((0, 0.050, 0.004), X, 0.007, (0, 0, 1), 0.0025), rectring((0, 0.092, 0.006), X, 0.019, (0, 0, 1), 0.0015)],
         plate_mat(BLUE, WHITE, BLUE))
    return mb.build_object(name)

def bird_wing(name="SM_Fauna_BirdWing"):
    """Ein Fluegel des Singvogels, 10.5 cm vom Ansatz (Pivot) bis zur Spitze in +X, Vorderkante bei -Y.
    Blau mit weisser Binde. Symmetrisch zu z = 0 (siehe Modulkopf)."""
    mb = MeshBuilder()
    st = [(0.000, -0.022, 0.030, 0.0030, 0), (0.045, -0.027, 0.036, 0.0025, 0), (0.060, -0.026, 0.035, 0.0022, 0),
          (0.105, 0.004, 0.020, 0.0012, 0)]
    loft(mb, wing_rings(st), lambda j, k: WHITE if j == 1 and k in (0, 2) else BLUE)
    return mb.build_object(name)

def bird_perch(name="SM_Fauna_BirdPerch"):
    """Sitzender Singvogel, 9 cm hoch: Koerper aufgerichtet (Achse 50 Grad), Kopf waagrecht, Schwanz schraeg nach hinten unten,
    Fluegel als Platten an den Flanken, zwei Beine mit Zehen. Pivot = Fuesse, Mitte der Standflaeche."""
    mb = MeshBuilder()
    rings = [hexring(-0.040, 0.078, 0, 0.007, 0.007, 0.007), hexring(-0.028, 0.078, 5, 0.016, 0.016, 0.014),
             hexring(-0.012, 0.070, 30, 0.017, 0.015, 0.016), hexring(0.000, 0.052, 50, 0.023, 0.021, 0.023),
             hexring(0.014, 0.036, 50, 0.021, 0.019, 0.020), hexring(0.030, 0.024, 40, 0.012, 0.010, 0.010),
             hexring(0.036, 0.019, 40, 0.006, 0.005, 0.005)]
    loft(mb, rings, _songbird_mat(2))
    beak(mb, -0.039, 0.078, -8, 0.0055, 0.017, DARK)
    for sx in (-1, 1):
        loft(mb, box_pts((sx * 0.0128, -0.029, 0.081), 0.003, 0.005, 0.005), lambda j, k: DARK)
    # Schwanz: 20 Grad nach unten, endet ueber der Standflaeche
    t = Vector((0, math.cos(math.radians(20)), -math.sin(math.radians(20)))); n = Vector((0, -t.z, t.y))
    s0 = Vector((0, 0.030, 0.025))
    loft(mb, [rectring(s0, X, 0.007, n, 0.0025), rectring(s0 + t * 0.044, X, 0.016, n, 0.0015)], plate_mat(BLUE, WHITE, BLUE))
    # Angelegte Fluegel: Platten an den Flanken, laufen ueber dem Buerzel zusammen
    d = (Vector((0, 0.040, 0.018)) - Vector((0, -0.008, 0.064))).normalized(); u = Vector((0, -d.z, d.y))
    for sx in (-1, 1):
        loft(mb, [rectring((sx * 0.0205, -0.008, 0.064), u, 0.011, X, 0.0025), rectring((sx * 0.0085, 0.040, 0.018), u, 0.004, X, 0.002)],
             lambda j, k: BLUE)
        # Bein (duenner Vierkant, leicht schraeg) und Zehenplatte
        loft(mb, [rectring((sx * 0.009, -0.002, 0.003), X, 0.0018, (0, 1, 0), 0.0018), rectring((sx * 0.008, 0.002, 0.028), X, 0.0018, (0, 1, 0), 0.0018)],
             lambda j, k: DARK)
        loft(mb, box_pts((sx * 0.009, -0.005, 0.0015), 0.007, 0.018, 0.003), lambda j, k: DARK)
    return mb.build_object(name)

# --- Greifvogel ------------------------------------------------------------------------------
def hawk_glide(name="SM_Fauna_HawkGlide"):
    """Greifvogel in starrer Gleitpose: Spannweite 1.2 m, Laenge 0.56 m, Fluegel in flachem V (Spitzen 6.5 cm hoeher),
    je vier gespreizte Handschwingen, gefaecherter Schwanz. Oben dunkelbraun, unten hell mit dunklen Fluegelspitzen
    (so liest man ihn gegen den Himmel). Pivot = Koerpermitte."""
    mb = MeshBuilder()
    rings = [hexring(-0.225, 0.006, 0, 0.012, 0.012, 0.012), hexring(-0.200, 0.008, 0, 0.034, 0.034, 0.028),
             hexring(-0.120, 0.004, 0, 0.050, 0.044, 0.048), hexring(0.000, 0.000, 0, 0.060, 0.048, 0.055),
             hexring(0.120, 0.002, 0, 0.040, 0.030, 0.034), hexring(0.185, 0.004, 0, 0.020, 0.012, 0.012)]
    loft(mb, rings, lambda j, k: YELLOW if j < 0 else (HAWK_TOP if k in HEX_TOP or (j < 1) else HAWK_BELLY))
    beak(mb, -0.222, 0.004, -25, 0.010, 0.030, YELLOW)
    # Schwanz: Faecher, oben rostrot, unten hell
    loft(mb, [rectring((0, 0.150, 0.006), X, 0.030, (0, 0, 1), 0.006), rectring((0, 0.255, 0.008), X, 0.085, (0, 0, 1), 0.004),
              rectring((0, 0.305, 0.008), X, 0.105, (0, 0, 1), 0.003)], plate_mat(HAWK_TAIL, HAWK_BELLY, HAWK_TAIL))
    st = [(0.040, -0.085, 0.075, 0.012, 0.004), (0.180, -0.118, 0.105, 0.011, 0.018), (0.380, -0.112, 0.096, 0.009, 0.038),
          (0.500, -0.086, 0.072, 0.007, 0.050)]
    for sx in (-1, 1):
        loft(mb, wing_rings(st, sx), plate_mat(HAWK_TOP, HAWK_BELLY, HAWK_TOP))
        # Handschwingen: vier Platten, nach hinten gefaechert; ihr Ansatz steckt im Fluegelende
        for i in range(4):
            y0 = -0.066 + i * 0.040; y1 = y0 + 0.010 + i * 0.024; reach = 0.105 - i * 0.012
            loft(mb, [rectring((sx * 0.490, y0, 0.049), (0, 1, 0), 0.016, (0, 0, 1), 0.004),
                      rectring((sx * (0.495 + reach), y1, 0.062), (0, 1, 0), 0.011, (0, 0, 1), 0.002)], lambda j, k: HAWK_TIP)
    return mb.build_object(name)

def make_all():
    """Alle Vogel-Modelle in fester Reihenfolge (Name -> Objekt)."""
    obs = [bird_perch(), bird_body(), bird_wing(), hawk_glide()]
    return {o.name: o for o in obs}

# Tri-Budgets (Obergrenzen); der Validator liest diese Tabelle als Text (validate_models.py, BUDGET_SOURCES)
BUDGET = {"SM_Fauna_BirdPerch": 260, "SM_Fauna_BirdBody": 160, "SM_Fauna_BirdWing": 40, "SM_Fauna_HawkGlide": 260}
