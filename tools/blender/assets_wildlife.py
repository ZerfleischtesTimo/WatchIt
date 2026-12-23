"""Wildtiere als reine Deko (godot/src/World/Wildlife.cs): Reh (Bock mit Gehoern, Geiss ohne) und Feldhase;
dazu die Hennen des Huehnerstalls in drei Farben (SM_Fauna_Hen*: Body, Head, LegL, LegR; godot/src/World/Hens.cs).
Gliederfiguren wie die Spielfigur (assets_character.py): starre Teile in EINER .glb, jedes mit dem Pivot am Gelenk, das Spiel dreht die Knoten
um die Querachse X. Meter, Z-up, Front -Y, +X = linke Seite. Pivot der Figur: Boden, zwischen den Laeufen. Nur PAL_*-Material.

  SM_Fauna_Deer (leer)                       SM_Fauna_Hare (leer)
    Body      Rumpf mit Spiegel und Wedel      Body    Rumpf mit Blume
      Neck      Traeger (Hals)                   Head    Kopf mit Loeffeln
        Head      Kopf mit Lauschern             Front   beide Vorderlaeufe
          Antlers   Gehoern (nur Bock)           Hind    beide Hinterlaeufe
      LegFL/FR, LegBL/BR   Oberlaeufe
        ShinFL/FR, ShinBL/BR   Unterlaeufe mit Schalen
Aufruf ueber tools/blender/export_wildlife.py."""
import math
import bpy
from mathutils import Euler, Matrix, Vector
from stylekit import MeshBuilder
from assets_tools import ball, sweep, hull, done
from assets_birds import body, beak, eye, fan, feather
from cozykit import slab

COAT, PALE, DARK, HOOF, HORN, EYE, GLINT, PINK = "PAL_FurRed", "PAL_FurCream", "PAL_FurDark", "PAL_Rubber", "PAL_WoodDark", "PAL_Rubber", "PAL_FlowerWhite", "PAL_Cheek"
HARE = "PAL_FurGrey"
X = Vector((1, 0, 0))

DEER_PIVOT = {"Body": (0, 0, .58), "Neck": (0, -.262, .618), "Head": (0, -.445, .985), "Antlers": (0, -.475, 1.04)}
DEER_PARENT = {"Body": None, "Neck": "Body", "Head": "Neck", "Antlers": "Head"}
for _s, _x in (("L", 1), ("R", -1)):
    DEER_PIVOT |= {f"LegF{_s}": (_x * .072, -.225, .530), f"LegB{_s}": (_x * .078, .290, .560), f"ShinF{_s}": (_x * .064, -.235, .300), f"ShinB{_s}": (_x * .066, .385, .295)}
    DEER_PARENT |= {f"LegF{_s}": "Body", f"LegB{_s}": "Body", f"ShinF{_s}": f"LegF{_s}", f"ShinB{_s}": f"LegB{_s}"}
HARE_PIVOT = {"Body": (0, .02, .13), "Head": (0, -.115, .170), "Front": (0, -.085, .100), "Hind": (0, .085, .105)}
HARE_PARENT = {"Body": None, "Head": "Body", "Front": "Body", "Hind": "Body"}

# --- Reh -------------------------------------------------------------------------------------
def _deer_body(mb):
    body(mb, [(-.350, .610, -22, .055, .080, .085), (-.280, .600, -12, .094, .118, .130), (-.170, .594, -2, .110, .126, .146), (.050, .590, 0, .112, .116, .138), (.220, .602, 4, .114, .122, .112),
              (.340, .600, 14, .092, .104, .108), (.415, .580, 32, .046, .058, .062)],
         lambda t, w: PALE if t > .90 or (w > 142 and .22 < t < .80) else COAT, 20, 3, nose=(0, -.392, .605), tail=(0, .438, .565))
    sweep(mb, [(0, .405, .640, .016, .010), (0, .440, .612, .021, .013), (0, .452, .570, .018, .011), (0, .448, .540, .006, .005)], .01, PALE, 8, 2, side=X, sharp=80)      # Wedel

def _deer_neck(mb):
    # Ansatz als Kugel um das Gelenk (Halbmesser kleiner als der Rumpf): beim Aesen dreht sich nichts aus dem Ruecken heraus
    sweep(mb, [(0, -.216, .560, .030, .038), (0, -.236, .585, .060, .074), (0, -.262, .618, .072, .092), (0, -.306, .700, .060, .082), (0, -.365, .815, .047, .062), (0, -.415, .915, .041, .050), (0, -.450, .985, .038, .042), (0, -.462, 1.008, .022, .026)], .05, COAT, 16, 3, side=X, sharp=80)
    ball(mb, .030, (0, -.443, .868), PALE, 10, 6, (.85, .55, 1.25), sharp=80)                             # heller Kehlfleck

def _deer_head(mb):
    body(mb, [(-.662, .944, 12, .0190, .0180, .0185), (-.640, .951, 12, .0250, .0250, .0235), (-.600, .963, 13, .0290, .0320, .0290), (-.555, .979, 14, .0360, .0410, .0370), (-.505, .996, 10, .0485, .0500, .0450),
              (-.460, 1.000, 2, .0460, .0480, .0430), (-.425, .996, 0, .0270, .0300, .0280)],
         lambda t, w: DARK if t < .10 and w < 120 else PALE if (t < .22 or (t < .62 and w > 125)) else DARK if t < .34 and w < 38 else COAT, 16, 3, nose=(0, -.672, .940), tail=(0, -.412, .994))
    for sx in (-1, 1):
        ball(mb, .0125, (sx * .0420, -.532, 1.0010), EYE, 10, 7, (.62, 1.05, 1.0)); ball(mb, .0030, (sx * .0495, -.5365, 1.0060), GLINT, 6, 4)
        ball(mb, .0040, (sx * .0100, -.6695, .9470), EYE, 6, 4)
        o = Vector((sx * .66, .10, .74)).normalized(); f = Vector((sx * -.35, -.92, .15)); f = (f - o * f.dot(o)).normalized(); s = o.cross(f); p0 = Vector((sx * .032, -.452, 1.032))
        ear = lambda d, k, w0: [(*(p0 + o * (L * .128) + f * (d - .010 * (1 - abs(2 * L - 1)))), w * k, th) for L, w, th in ((0, .011, .0080), (.22, .021, .0070), (.50, .0275, .0055), (.78, .0200, .0045), (1.0, .0040, .0025))]
        sweep(mb, ear(0, 1, 0), .01, COAT, 10, 2, side=s, sharp=80); sweep(mb, [(x, y, z, r, .0022) for x, y, z, r, _ in ear(.0055, .62, 0)][:-1], .01, PALE, 6, 2, side=s, sharp=80)      # Lauscher, innen hell

def _antlers(mb):
    for sx in (-1, 1):
        b = lambda x, y, z: (sx * x, y, z)
        sweep(mb, [(*b(.021, -.476, 1.030), .0100, .0100), (*b(.024, -.476, 1.052), .0118, .0118), (*b(.027, -.474, 1.066), .0085, .0085), (*b(.038, -.466, 1.120), .0078, .0078), (*b(.044, -.462, 1.175), .0062, .0062), (*b(.040, -.468, 1.235), .0016, .0016)], .008, HORN, 8, 2, sharp=60)
        sweep(mb, [(*b(.038, -.466, 1.122), .0060, .0060), (*b(.041, -.492, 1.146), .0046, .0046), (*b(.040, -.507, 1.176), .0012, .0012)], .005, HORN, 6, 2, sharp=60)
        sweep(mb, [(*b(.044, -.462, 1.172), .0052, .0052), (*b(.047, -.442, 1.196), .0036, .0036), (*b(.046, -.434, 1.216), .0010, .0010)], .004, HORN, 6, 2, sharp=60)

def _upper(mb, sx, hind):
    x = sx * (.078 if hind else .072)
    if hind: P = [(x * .92, .285, .640, .034, .070), (x, .290, .590, .046, .098), (x, .285, .520, .046, .088), (x * .95, .300, .440, .034, .056), (x * .88, .345, .360, .021, .031), (x * .85, .385, .300, .0165, .022), (x * .85, .392, .284, .010, .013)]
    else: P = [(x * .92, -.215, .610, .030, .052), (x, -.222, .560, .038, .062), (x * .98, -.228, .480, .033, .047), (x * .92, -.233, .390, .023, .029), (x * .89, -.235, .315, .0175, .020), (x * .89, -.235, .288, .010, .012)]
    sweep(mb, P, .03, COAT, 14, 3, side=X, sharp=80)

def _lower(mb, sx, hind):
    x, y, z = sx * (.066 if hind else .064), .385 if hind else -.235, .295 if hind else .300; k = 1.06 if hind else 1
    sweep(mb, [(x, y, z + .015, .010, .012), (x, y, z, .0172 * k, .0200 * k), (x, y + .003, z - .050, .0130 * k, .0155 * k), (x, y + .002, .150, .0108, .0128), (x, y, .085, .0112, .0132), (x, y - .002, .062, .0150, .0170), (x, y - .010, .040, .0125, .0140), (x, y - .016, .028, .0110, .0120)],
          .012, lambda j, k: COAT, 10, 3, side=X, sharp=80)
    for s in (-1, 1):                                                                                     # zwei Schalen, Afterklauen
        c = x + s * .0082
        hull(mb, [(c - .0072, y - .046, 0), (c + .0072, y - .046, 0), (c - .0078, y + .008, 0), (c + .0078, y + .008, 0), (c - .0055, y - .036, .016), (c + .0055, y - .036, .016), (c - .0070, y + .004, .036), (c + .0070, y + .004, .036), (c - .0060, y - .022, .036), (c + .0060, y - .022, .036)], HOOF)
        ball(mb, .0050, (x + s * .0085, y + .0145, .058), HOOF, 6, 4)

# --- Hase ------------------------------------------------------------------------------------
def _hare_body(mb):
    body(mb, [(-.130, .146, -26, .034, .040, .040), (-.090, .130, -16, .052, .056, .058), (-.030, .122, -8, .062, .066, .066), (.040, .128, 2, .072, .080, .072), (.105, .118, 18, .066, .074, .064), (.155, .098, 36, .036, .044, .038)],
         lambda t, w: PALE if w > 138 else HARE, 18, 3, nose=(0, -.154, .152), tail=(0, .174, .088))
    ball(mb, .024, (0, .172, .108), PALE, 10, 6, (.85, .75, 1.0), sharp=80)                                 # Blume

def _hare_head(mb):
    body(mb, [(-.208, .176, 8, .0170, .0150, .0150), (-.192, .181, 10, .0270, .0250, .0235), (-.165, .188, 10, .0350, .0340, .0320), (-.130, .189, 2, .0365, .0360, .0350), (-.100, .181, -8, .0270, .0280, .0290)],
         lambda t, w: PALE if t < .28 and w > 70 or w > 135 else HARE, 14, 3, nose=(0, -.216, .174), tail=(0, -.084, .175))
    ball(mb, .0042, (0, -.2155, .1785), PINK, 6, 4)
    for sx in (-1, 1):
        ball(mb, .0082, (sx * .0315, -.176, .1970), EYE, 8, 6, (.6, 1, 1)); ball(mb, .0020, (sx * .0365, -.1785, .2000), GLINT, 6, 4)
        e = lambda d, k, w0=.010: [(sx * (.014 + .016 * L), -.128 + .062 * L + d - .010 * (1 - abs(2 * L - 1)), .216 + .096 * L, w * k, th) for L, w, th in ((0, w0, .0070), (.25, .0145, .0060), (.55, .0165, .0050), (.82, .0125, .0040), (1.0, .0035, .0022))]
        sweep(mb, e(0, 1), .01, lambda j, k: DARK if j > 6 else HARE, 8, 2, side=X, sharp=80); sweep(mb, [(x, y, z, r, .0018) for x, y, z, r, _ in e(-.0050, .6)][:-1], .01, PINK, 6, 2, side=X, sharp=80)

def _hare_front(mb):
    for sx in (-1, 1): sweep(mb, [(sx * .028, -.078, .130, .014, .020), (sx * .031, -.086, .095, .0175, .0220), (sx * .029, -.096, .055, .0120, .0140), (sx * .028, -.100, .022, .0110, .0125), (sx * .028, -.114, .011, .0125, .0110), (sx * .028, -.134, .009, .0075, .0070)], .01, HARE, 10, 2, side=X, sharp=80)

def _hare_hind(mb):
    for sx in (-1, 1):
        ball(mb, .055, (sx * .046, .090, .095), HARE, 14, 8, (.55, .95, 1.05), sharp=80)
        sweep(mb, [(sx * .055, .118, .050, .014, .018), (sx * .056, .112, .022, .0180, .0180), (sx * .056, .070, .015, .0180, .0150), (sx * .055, .015, .013, .0180, .0130), (sx * .054, -.014, .010, .0095, .0080)], .01, HARE, 10, 2, side=X, sharp=80)

# --- Henne (World/Hens.cs, gehoert zum Huehnerstall) ------------------------------------------
HEN_PIVOT = {"Body": (0, .005, .205), "Head": (0, -.082, .262), "LegL": (.034, .012, .150), "LegR": (-.034, .012, .150)}
HEN_PARENT = {"Body": None, "Head": "Body", "LegL": "Body", "LegR": "Body"}
def _hen(coat, tip, neck, tail):
    """Henne aus Rumpf mit Fluegeln und Schwanzfaecher, Hals mit Kragenfedern, Kamm und Kehllappen, zwei Staendern mit drei Zehen."""
    def rump(mb):
        body(mb, [(-.118, .238, -38, .040, .046, .044), (-.092, .226, -26, .062, .062, .070), (-.045, .212, -10, .079, .068, .084), (.010, .208, 0, .083, .066, .084), (.062, .220, 14, .069, .062, .070), (.104, .246, 34, .045, .050, .050), (.128, .272, 50, .026, .034, .032)],
             lambda t, w: coat, 18, 3, nose=(0, -.150, .252), tail=(0, .146, .288))
        ball(mb, .054, (0, .072, .190), coat, 14, 8, (1.05, 1.05, .82), sharp=80)                           # Flaum hinter den Staendern
        for sx in (-1, 1):
            ball(mb, .030, (sx * .038, .010, .152), coat, 10, 6, (.95, 1.15, 1.0), sharp=80)                # Hosen
            sweep(mb, [(sx * .058, -.078, .238, .006, .010), (sx * .077, -.050, .232, .012, .036), (sx * .086, .000, .222, .013, .046), (sx * .079, .055, .222, .010, .036), (sx * .062, .104, .232, .006, .018), (sx * .050, .128, .238, .003, .005)], .01, coat, 12, 3, side=X, sharp=80)   # Fluegel
            fan(mb, [((sx * (.0885 - .0040 * k), -.012 + .021 * k, .236 - .013 * k), (sx * -.16, 1, .10 + .05 * k), .092 - .006 * k) for k in range(4)], .030, .0032, tail, (sx, 0, .15), tip)
        fan(mb, [((x * .010, .112, .272), (x * .16, .72, 1.0 - .10 * abs(x)), .118 - .012 * abs(x)) for x in (-2.4, 2.4, -1.5, 1.5, -.6, .6, 0)], .036, .0036, tail, (1, 0, 0))
    def head(mb):
        sweep(mb, [(0, -.056, .226, .034, .040), (0, -.074, .250, .046, .050), (0, -.096, .290, .036, .038), (0, -.112, .330, .026, .028), (0, -.119, .358, .022, .024), (0, -.122, .372, .012, .014)], .03, lambda j, k: neck if j > 2 else coat, 14, 3, side=X, sharp=80)
        for r, z, y, n, L in ((.043, .286, -.092, 11, .050), (.033, .318, -.106, 9, .044)):                 # Kragen: zwei Reihen spitzer Federn
            for k in range(n): a = 2 * math.pi * k / n; d = Vector((math.sin(a), -math.cos(a), 0)); feather(mb, Vector((0, y, z)) + d * (r - .008), d * .52 + Vector((0, .25, -1)), L * (.72 if d.y < -.4 else 1), .021, .0030, neck, d, tip if tip else None)
        ball(mb, .0255, (0, -.128, .372), neck, 14, 9, (.86, 1.12, 1.0), sharp=80)
        beak(mb, (0, -.153, .368), (0, -1, -.28), .0085, .024, "PAL_FlowerYellow")
        comb = [(-.150, .386), (-.158, .402), (-.148, .400), (-.142, .416), (-.132, .404), (-.122, .420), (-.114, .405), (-.102, .414), (-.100, .398), (-.092, .390), (-.110, .384)]
        slab(mb, [(-y, z) for y, z in comb], .0065, "PAL_SignalRed", Matrix(((0, 0, 1, -.00325), (-1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 0, 1))))
        for sx in (-1, 1):
            eye(mb, (sx * .0195, -.136, .377), .0045, sx); ball(mb, .0100, (sx * .0175, -.133, .374), "PAL_SignalRed", 10, 6, (.42, 1.1, 1.0), sharp=80)
            sweep(mb, [(sx * .006, -.150, .358, .0030, .0040), (sx * .0072, -.150, .346, .0040, .0080), (sx * .0070, -.149, .336, .0028, .0050)], .003, "PAL_SignalRed", 8, 2, side=X, sharp=80)
    def leg(mb, sx):
        x = sx * .034
        sweep(mb, [(x, .010, .160, .016, .020), (x, .012, .125, .0135, .0165), (x, .018, .098, .0080, .0095), (x, .020, .086, .0058, .0062)], .01, coat, 10, 2, side=X, sharp=80)
        sweep(mb, [(x, .020, .092, .0052, .0056), (x, .014, .050, .0045, .0052), (x, .008, .014, .0055, .0060), (x, .006, .006, .0048, .0052)], .005, "PAL_FlowerYellow", 8, 2, side=X, sharp=80)
        for a, L in ((-28, .046), (0, .054), (28, .046), (180, .026)):
            d = Vector((math.sin(math.radians(a)), -math.cos(math.radians(a)), 0)); p = Vector((x, .006, .0062))
            sweep(mb, [(*p, .0045, .0045), (*(p + d * L * .55 + Vector((0, 0, .0010))), .0040, .0038), (*(p + d * L * .85), .0036, .0032), (*(p + d * L + Vector((0, 0, -.0040))), .0010, .0010)], .004, "PAL_FlowerYellow", 6, 1, sharp=80)
    return {"Body": rump, "Head": head, "LegL": lambda mb: leg(mb, 1), "LegR": lambda mb: leg(mb, -1)}

HENS = {"SM_Fauna_HenBrown": _hen("PAL_FurRed", "PAL_Batter", "PAL_Crust", "PAL_FurDark"), "SM_Fauna_HenWhite": _hen("PAL_FurCream", "PAL_FurDark", "PAL_FlowerWhite", "PAL_Rubber"),
        "SM_Fauna_HenDark": _hen("PAL_FurDark", "PAL_Batter", "PAL_Crust", "PAL_Rubber")}

DEER = {"Body": _deer_body, "Neck": _deer_neck, "Head": _deer_head, "Antlers": _antlers}
for _s, _x in (("L", 1), ("R", -1)):
    for _k, _h in (("F", False), ("B", True)):
        DEER[f"Leg{_k}{_s}"] = lambda mb, sx=_x, h=_h: _upper(mb, sx, h); DEER[f"Shin{_k}{_s}"] = lambda mb, sx=_x, h=_h: _lower(mb, sx, h)
HARES = {"Body": _hare_body, "Head": _hare_head, "Front": _hare_front, "Hind": _hare_hind}
import assets_cat                                                                                          # Huettenkatze: eigene Datei, gleicher Export
MODELS = {"SM_Fauna_Deer": (DEER, DEER_PIVOT, DEER_PARENT), "SM_Fauna_Hare": (HARES, HARE_PIVOT, HARE_PARENT), **{k: (v, HEN_PIVOT, HEN_PARENT) for k, v in HENS.items()}, **assets_cat.MODELS}
BUDGET = {"SM_Fauna_Deer": 9000, "SM_Fauna_Hare": 4000, "SM_Fauna_HenBrown": 5500, "SM_Fauna_HenWhite": 5500, "SM_Fauna_HenDark": 5500,
          "SM_Fauna_CatGinger": 7500, "SM_Fauna_CatGrey": 7500, "SM_Fauna_CatGingerSit": 6800, "SM_Fauna_CatGreySit": 6800, "SM_Fauna_CatGingerSleep": 5000, "SM_Fauna_CatGreySleep": 5000}   # nur ausgeschriebene Werte: der Validator liest das ohne Blender

def build(name):
    """Baut ein Tier. Rueckgabe: (Wurzelknoten, {Knotenname: Objekt}). Jedes Mesh hat seinen Ursprung am Gelenk."""
    parts, pivot, parent = MODELS[name]; coll = bpy.context.scene.collection
    root = bpy.data.objects.new(name, None); coll.objects.link(root); nodes = {}
    for part, make in parts.items():
        mb = MeshBuilder(); make(mb); ob = done(mb, part); ob.data.name = f"{name}_{part}"
        ob.data.transform(Euler([math.radians(a) for a in assets_cat.TURN.get(name, {}).get(part, (0, 0, 0))]).to_matrix().to_4x4() @ Matrix.Translation(-Vector(pivot[part]))); nodes[part] = ob
    for part, ob in nodes.items():
        up = parent[part]; ob.parent = nodes[up] if up else root
        ob.location = Vector(pivot[part]) - (Vector(pivot[up]) if up else Vector((0, 0, 0)))
    bpy.context.view_layer.update()
    return root, nodes
