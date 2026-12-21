"""Spielfigur: Waldbrand-Waechter (frei erfunden, keine bestehende Figur als Vorlage), 1.75 m mit Hut.
Stilisiert und flach schattiert, leicht gedrungen mit etwas grossem Kopf; Gesicht nur zwei Punkte als Augen.
Meter, Z-up, Front -Y, +X = linke Seite der Figur. Material nur PAL_* sowie PAINT_A (Feldhemd) und PAINT_B (Halstuch, Hutband):
so bekommen vier Spieler vier Farben (godot/src/Player/PlayerAvatar.cs, tuning.json -> player.avatar_colors).

KEINE Armature: neun starre Teile als eigene Meshes in EINER .glb, jedes mit dem Pivot am Gelenk. Das Spiel dreht die Knoten.
  SM_Char_Ranger (leerer Wurzelknoten, Pivot Boden-Mitte)
    Hips      Becken mit Guertel               Pivot Beckenmitte
      LegL / LegR   Bein mit Stiefel, ein Stueck    Pivot Hueftgelenk
      Torso     Hemd, Halstuch, Traggurte       Pivot Taille
        Head      Kopf mit Hals, Haar, Augen      Pivot Halsansatz
          Hat       Hut mit Krempe und Band         Pivot Krempenmitte
        ArmL / ArmR   Arm mit Hand, ein Stueck        Pivot Schulter
          HandL / HandR  leere Knoten = Griffpunkt in der Hand (dort haengt das Spiel das Werkzeug ein)
        Backpack  Rucksack mit Schlafrolle        Pivot oben am Ruecken
Gelenke: das bewegte Teil steckt im festen (Bein im Becken, Arm in der Schulter, Hals im Kragen), damit beim Schwingen
keine Luecke aufgeht. Alles liegt innerhalb der Spieler-Kapsel (Radius 0.35 m, Hoehe 1.8 m).
Aufruf ueber tools/blender/export_character.py."""
import math
import bpy
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_style import _island
from assets_camp import lathe, rod, gbox, _mat4, _rot

NAME = "SM_Char_Ranger"
SHIRT, ACCENT = "PAINT_A", "PAINT_B"
SKIN, HAIR, EYE = "PAL_Skin", "PAL_Bark", "PAL_WoodCharred"
PANTS, BELT, BUCKLE = "PAL_Canvas", "PAL_WoodDark", "PAL_Brass"
BOOT, SOLE, HAT = "PAL_Bark", "PAL_WoodCharred", "PAL_Dirt"
PACK, FLAP, STRAP, ROLL = "PAL_CrateOlive", "PAL_Rope", "PAL_WoodDark", "PAL_MetalRust"

# Gelenkpunkte (Pivots) in Figur-Koordinaten und der Knotenbaum
PIVOT = {"Hips": (0, 0, 0.78), "Torso": (0, 0, 0.845), "Head": (0, 0, 1.275), "Hat": (0, 0, 1.585),
         "ArmL": (0.238, 0, 1.20), "ArmR": (-0.238, 0, 1.20), "LegL": (0.096, 0, 0.75), "LegR": (-0.096, 0, 0.75),
         "Backpack": (0, 0.12, 1.20), "HandL": (0.282, -0.01, 0.70), "HandR": (-0.282, -0.01, 0.70)}
PARENT = {"Hips": None, "Torso": "Hips", "Head": "Torso", "Hat": "Head", "ArmL": "Torso", "ArmR": "Torso",
          "LegL": "Hips", "LegR": "Hips", "Backpack": "Torso", "HandL": "ArmL", "HandR": "ArmR"}
PARTS = ("Hips", "Torso", "Head", "Hat", "ArmL", "ArmR", "LegL", "LegR", "Backpack")      # Meshes
HEIGHT = 1.75

# --- Bausteine -------------------------------------------------------------------------------
def _ring(z, w, d, cx=0.0, cy=0.0, corner=0.24):
    """Achteck = Rechteck w x d mit gebrochenen Ecken (corner = Anteil der kuerzeren Seite), in Hoehe z."""
    hw, hd = w / 2, d / 2; k = corner * min(w, d)
    return [Vector((cx + x, cy + y, z)) for x, y in ((hw, -hd + k), (hw, hd - k), (hw - k, hd), (-hw + k, hd),
                                                     (-hw, hd - k), (-hw, -hd + k), (-hw + k, -hd), (hw - k, -hd))]

def loft(mb, secs, mat, corner=0.24, M=None):
    """Geschlossene, flach schattierte Insel aus Achteck-Querschnitten. secs = [(z, w, d[, cx, cy])] von unten nach oben.
    M = optionale 4x4-Matrix (z. B. fuer liegende Teile)."""
    verts = []; n = 8
    for s in secs:
        z, w, d = s[:3]; cx, cy = (s[3], s[4]) if len(s) > 3 else (0.0, 0.0)
        verts += _ring(z, w, d, cx, cy, corner)
    if M is not None: verts = [M @ v for v in verts]
    faces = [(tuple(reversed(range(n))), mat)]
    for b in range(len(secs) - 1):
        for k in range(n):
            j = (k + 1) % n
            faces.append(((b * n + k, b * n + j, (b + 1) * n + j, (b + 1) * n + k), mat))
    faces.append((tuple(range((len(secs) - 1) * n, len(secs) * n)), mat))
    _island(mb, verts, faces)

# --- Teile (alle in Figur-Koordinaten gebaut, der Pivot wird am Schluss gesetzt) -----------------
def _hips(mb):
    loft(mb, [(0.69, 0.310, 0.200), (0.77, 0.370, 0.225), (0.84, 0.365, 0.222)], PANTS)
    loft(mb, [(0.805, 0.382, 0.238), (0.858, 0.378, 0.236)], BELT, corner=0.22)                 # Guertel, sitzt 6 mm auf
    gbox(mb, (0.056, 0.012, 0.046), (0, -0.122, 0.832), BUCKLE)                                 # Schnalle

def _half_depth(secs, z):
    """Halbe Tiefe eines Loft-Koerpers in Hoehe z (linear zwischen den Querschnitten)."""
    for a, b in zip(secs, secs[1:]):
        if a[0] <= z <= b[0]:
            k = (z - a[0]) / (b[0] - a[0]); return (a[2] + (b[2] - a[2]) * k) / 2
    return secs[-1][2] / 2

def _strap(mb, p0, p1, w, t):
    """Gurtstueck von p0 nach p1 (Mittellinie), Breite w entlang X, Staerke t quer dazu; 3 mm Ueberlappung an den Enden."""
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    x = Vector((1, 0, 0)); zax = d.normalized(); yax = zax.cross(x).normalized()
    gbox(mb, (w, t, d.length + 0.006), (p0 + p1) / 2, STRAP, Matrix((x, yax, zax)).transposed())

def _torso(mb):
    # Hemd: Taille steckt im Guertel, breite Schultern, oben Kragenansatz
    body = [(0.830, 0.355, 0.215), (1.000, 0.385, 0.235), (1.190, 0.440, 0.245), (1.250, 0.415, 0.225), (1.278, 0.220, 0.170)]
    loft(mb, body, SHIRT)
    front = lambda z: -_half_depth(body, z)
    # Brusttasche (rechts) mit Klappe und Abzeichen (links): flache Teile, sitzen 2 mm im Hemd
    gbox(mb, (0.074, 0.012, 0.066), (-0.040, front(1.100) - 0.004, 1.100), SHIRT)
    gbox(mb, (0.080, 0.014, 0.022), (-0.040, front(1.138) - 0.005, 1.138), SHIRT)
    gbox(mb, (0.038, 0.010, 0.048), (0.044, front(1.120) - 0.003, 1.120), BUCKLE)
    # Traggurte des Rucksacks: folgen Brust, Schulter und Ruecken (an den Knicken ueberlappt)
    for sx in (-1, 1):
        x = sx * 0.122; w = 0.046; t = 0.012; off = t / 2 - 0.002
        for z0, z1 in ((0.92, 1.19), (1.19, 1.257)):
            _strap(mb, (x, front(z0) - off, z0), (x, front(z1) - off, z1), w, t)                # Brust
            zb = max(z0, 0.98)                                                                  # hinten endet der Gurt am Sack
            _strap(mb, (x, -front(zb) + off, zb), (x, -front(z1) + off, z1), w, t)              # Ruecken
        _strap(mb, (x, front(1.257) - off, 1.273), (x, -front(1.257) + off, 1.273), w, t)       # ueber die Schulter
    # Halstuch: Wulst um den Hals und Zipfel auf der Brust
    loft(mb, [(1.258, 0.228, 0.196), (1.292, 0.182, 0.170), (1.312, 0.146, 0.146)], ACCENT, corner=0.26)
    yk = front(1.22) - 0.008
    _island(mb, [Vector((-0.080, yk + 0.012, 1.272)), Vector((0.080, yk + 0.012, 1.272)), Vector((0, yk - 0.004, 1.150)),
                 Vector((0, yk + 0.024, 1.245))],
            [((0, 2, 1), ACCENT), ((0, 1, 3), ACCENT), ((1, 2, 3), ACCENT), ((2, 0, 3), ACCENT)])

def _head(mb):
    loft(mb, [(1.230, 0.115, 0.110), (1.330, 0.115, 0.110)], SKIN, corner=0.28)                 # Hals, steckt im Halstuch
    # Schaedel: oben eingezogen, damit er ganz in der Hutkrone verschwindet
    loft(mb, [(1.292, 0.170, 0.165), (1.330, 0.260, 0.235), (1.400, 0.310, 0.275), (1.555, 0.310, 0.275), (1.600, 0.230, 0.210)], SKIN, corner=0.20)
    for sx in (-1, 1):
        gbox(mb, (0.036, 0.012, 0.052), (sx * 0.066, -0.1385, 1.445), EYE)                      # Augen: zwei Punkte
        gbox(mb, (0.024, 0.046, 0.066), (sx * 0.160, -0.038, 1.438), SKIN)                       # Ohren
    # Haar: Kappe am Hinterkopf und an den Schlaefen, schaut unter der Krempe hervor
    loft(mb, [(1.370, 0.290, 0.130, 0, 0.082), (1.400, 0.326, 0.165, 0, 0.065), (1.590, 0.326, 0.165, 0, 0.065)], HAIR, corner=0.2)

def _hat(mb):
    z = PIVOT["Hat"][2]; tilt = _mat4((0, 0, z), _rot("X", 4.0))                                # Krempe vorn leicht gesenkt
    lathe(mb, [(0.280, -0.010), (0.286, 0.000), (0.280, 0.008)], segs=12, mat=HAT, M=tilt, phase=math.pi / 12)
    lathe(mb, [(0.145, -0.004), (0.138, 0.085), (0.112, 0.140), (0.045, 0.160)], segs=8, mat=HAT, M=tilt, phase=math.pi / 8)
    lathe(mb, [(0.152, 0.004), (0.148, 0.046)], segs=8, mat=ACCENT, M=tilt, phase=math.pi / 8)   # Hutband

def _arm(mb, sx):
    c = lambda z: sx * (0.262 + (1.20 - z) * 0.040)                                             # Arm steht leicht ab
    sec = lambda z, w, d: (z, w, d, c(z), 0.0)
    loft(mb, [sec(0.970, 0.108, 0.118), sec(1.190, 0.120, 0.130), sec(1.228, 0.108, 0.118), sec(1.247, 0.066, 0.076)], SHIRT)  # Aermel mit Schulterkappe
    loft(mb, [sec(0.948, 0.120, 0.130), sec(0.992, 0.120, 0.130)], SHIRT)                       # aufgekrempelt
    loft(mb, [sec(0.760, 0.080, 0.088), sec(0.955, 0.092, 0.102)], SKIN)                        # Unterarm
    loft(mb, [sec(0.655, 0.066, 0.090), sec(0.700, 0.090, 0.112), sec(0.768, 0.084, 0.100)], SKIN)  # Hand (Faeustling)

def _leg(mb, sx):
    x = sx * 0.096; sec = lambda z, w, d, cy=0.0: (z, w, d, x, cy)
    loft(mb, [sec(0.250, 0.140, 0.155), sec(0.480, 0.155, 0.170), sec(0.720, 0.172, 0.190), sec(0.800, 0.165, 0.180)], PANTS)
    loft(mb, [sec(0.120, 0.156, 0.166), sec(0.285, 0.162, 0.176)], BOOT)                        # Schaft, Hose steckt drin
    loft(mb, [sec(0.040, 0.150, 0.300, -0.055), sec(0.105, 0.150, 0.290, -0.053), sec(0.150, 0.142, 0.180, 0.000)], BOOT)
    loft(mb, [sec(0.000, 0.156, 0.305, -0.055), sec(0.046, 0.160, 0.310, -0.055)], SOLE, corner=0.2)

def _backpack(mb):
    cy = 0.205; sec = lambda z, w, d: (z, w, d, 0.0, cy)
    loft(mb, [sec(0.900, 0.300, 0.170), sec(0.930, 0.320, 0.190), sec(1.170, 0.320, 0.190), sec(1.225, 0.290, 0.160)], PACK, corner=0.2)
    loft(mb, [(1.135, 0.330, 0.100, 0, cy + 0.050), (1.230, 0.330, 0.200, 0, cy), (1.252, 0.280, 0.150, 0, cy)], FLAP, corner=0.2)  # Deckel
    yb = cy + 0.095
    gbox(mb, (0.180, 0.030, 0.120), (0, yb + 0.011, 0.995), PACK)                               # Aussentasche
    gbox(mb, (0.188, 0.034, 0.026), (0, yb + 0.011, 1.060), FLAP)
    for sx in (-1, 1):
        gbox(mb, (0.024, 0.010, 0.085), (sx * 0.085, yb + 0.009, 1.105), STRAP)                 # Deckelriemen
    # Wolldecke als Rolle unter dem Sack, mit zwei Riemen angeschnallt (sitzt 12 mm im Sackboden)
    zr, rr = 0.854, 0.058
    rod(mb, (-0.185, cy, zr), (0.185, cy, zr), rr, segs=8, mat=ROLL, phase=math.pi / 8)
    for sx in (-1, 1):
        rod(mb, (sx * 0.100 - 0.014, cy, zr), (sx * 0.100 + 0.014, cy, zr), rr + 0.006, segs=8, mat=STRAP, phase=math.pi / 8)

BUILD = {"Hips": _hips, "Torso": _torso, "Head": _head, "Hat": _hat, "ArmL": lambda mb: _arm(mb, 1), "ArmR": lambda mb: _arm(mb, -1),
         "LegL": lambda mb: _leg(mb, 1), "LegR": lambda mb: _leg(mb, -1), "Backpack": _backpack}

def ranger(name=NAME):
    """Baut die Figur. Rueckgabe: (Wurzelknoten, {Knotenname: Objekt}). Jedes Mesh hat seinen Ursprung am Gelenk."""
    coll = bpy.context.scene.collection
    root = bpy.data.objects.new(name, None); coll.objects.link(root)
    nodes = {}
    for part in PIVOT:
        if part in BUILD:
            mb = MeshBuilder(); BUILD[part](mb)
            ob = mb.build_object(part); ob.data.name = f"{name}_{part}"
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
BUDGET = {"SM_Char_Ranger": 2000}
