"""Unterwuchs-Modelle fuer den Waldboden: Jungtannen, Wiesenblumen, Reisig, bemooster Findling, Beerenstrauch (Dekor).
Sie fuellen die mittlere Hoehe zwischen Grasbuescheln/Farnen und den grossen Tannen und bringen Farbtupfer.
Jede Funktion gibt ein Objekt zurueck: Meter, Z-up, Front -Y, Pivot Boden-Mitte, nur PAL_*-Material, alle Inseln
geschlossen und flach schattiert. Die Modelle werden zu Hunderten als MultiMesh gestreut: knappe Dreieckszahlen
(siehe BUDGET) und hoechstens 3 Materialien je Modell.
SM_Env_MossRock reicht ROCK_SINK unter den Pivot, damit er am Hang nicht schwebt (Validator: Pivot-Art «sunk»).
Aufruf ueber tools/blender/export_under.py."""
import math, random
import bmesh
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_style import _island, _fir_tier, _bough, _slab, _pad, leaf_wedge, leaf_pad
from assets_nature import _stick, _polys
from assets_stone import chip_stone, moss_pad, fit_box

UP = Vector((0, 0, 1))
D_, M_, L_ = "PAL_PinNeedleDark", "PAL_PinNeedle", "PAL_PinNeedleLite"

# --- Jungtannen ------------------------------------------------------------------------------
# Je Variante: Hoehe, Versatz der Spitze, `crown` = (unterste Etage z, oberste Etage z, Anzahl Etagen), `radius` = (unten, oben),
# `boughs` = Aeste je Etage, `droop` = Haengen der Astspitzen in Astlaengen (unten, oben). Gleiche Aeste wie die grossen
# Tannen (assets_style._bough), aber bis fast zum Boden; der Wipfel ist ein gezackter Kragen (assets_style._fir_tier).
YOUNG_FIRS = {
    "A": dict(seed=7, height=1.6, lean=(0.03, -0.02), crown=(0.30, 1.00, 4), radius=(0.54, 0.30), boughs=5, droop=(0.50, 0.42)),
    "B": dict(seed=19, height=2.8, lean=(-0.05, 0.04), crown=(0.42, 1.90, 5), radius=(0.82, 0.55), boughs=6, droop=(0.52, 0.46)),
}

def young_fir(name="SM_Env_FirYoungA", variant="A"):
    """Jungtanne: Astetagen aus einzelnen haengenden Aesten wie bei SM_Env_FirA/B/C (ungleich lang, von Etage zu Etage
    versetzt, Unterseite dunkel, Spitzen hell), die unterste Etage haengt bis knapp ueber den Boden. Innen ein schlanker,
    dunkler Kegel als Koerper (Stamm und Schatten in einem, spart das vierte Material), oben ein gezackter Wipfelkragen.
    A ca. 1.6 m hoch und 1.0 m breit, B ca. 2.8 m und 1.6 m."""
    v = YOUNG_FIRS[variant]; rng = random.Random(v["seed"]); mb = MeshBuilder(); H = v["height"]
    lx, ly = v["lean"]
    def ax(z): return Vector((lx * z / H, ly * z / H, z))
    z0, z1, nw = v["crown"]; R0, R1 = v["radius"]; n = v["boughs"]
    _stick(mb, (0, 0, -0.04), ax(H * 0.9), 0.20 * R0, 0.03 * R0, D_, segs=4, roll=rng.uniform(0, 1.5))      # dunkler Koerper
    yaw0 = rng.uniform(0, math.tau); step = math.tau / n; dz = (z1 - z0) / (nw - 1)
    for i in range(nw):
        t = i / (nw - 1); z = z0 + (z1 - z0) * t; R = R0 + (R1 - R0) * t; yaw0 += step * 0.5 + rng.uniform(-0.2, 0.2)
        droop = v["droop"][0] + (v["droop"][1] - v["droop"][0]) * t
        for k in range(n):
            a = yaw0 + (k + rng.uniform(-0.18, 0.18)) * step; L = R * (1.0, 0.78)[k % 2] * rng.uniform(0.9, 1.1)
            _bough(mb, rng, ax(z + rng.uniform(-0.12, 0.12) * dz), a, L, 2 * L * 0.95 * math.tan(math.pi / n), droop * rng.uniform(0.85, 1.15),
                   M_, L_ if rng.random() < 0.3 + 0.4 * t else M_, detail=1, arch=0.2)
    zt = z1 + dz * 0.8                                                             # Wipfelkragen sitzt auf dem Koerper (Ansatz in dessen Achse)
    _fir_tier(mb, rng, ax(zt), ax(H), R1 * 0.8, R1 * 0.36, 4, L_, shoulder=False, ratio=(1.0, 0.72), notch=(0.5, 0.25))
    return mb.build_object(name)

# --- Wiesenblumen ----------------------------------------------------------------------------
def _cup(mb, top, r, depth, sides, mat, yaw, tilt, dome=0.0):
    """Bluete als umgekehrte Pyramide: flache, leicht geneigte Oberseite (liest sich von oben als Farbtupfer)."""
    ring = []
    for k in range(sides):
        a = yaw + k / sides * math.tau; x, y = math.cos(a) * r, math.sin(a) * r
        ring.append(top + Vector((x, y, x * tilt[0] + y * tilt[1])))
    faces = [(0, 1 + k, 1 + (k + 1) % sides) for k in range(sides)]
    if dome:                                                                       # Mitte angehoben: kein flaches Plaettchen
        _polys(mb, [top - UP * depth] + ring + [top + UP * dome], faces + [(sides + 1, 1 + (k + 1) % sides, 1 + k) for k in range(sides)], mat)
    else:
        _polys(mb, [top - UP * depth] + ring, faces + [tuple(range(1, sides + 1))], mat)

def _spike(mb, top, r, h, mat, yaw, wide=0.68):
    """Bluetenkerze/Knopf als dreikantige Doppelpyramide (6 Dreiecke): breiteste Stelle im unteren Drittel."""
    mid = top - UP * (h * wide)
    ring = [mid + Vector((math.cos(yaw + k * math.tau / 3) * r, math.sin(yaw + k * math.tau / 3) * r, 0)) for k in range(3)]
    _polys(mb, [top - UP * h, top] + ring, [(0, 2 + (k + 1) % 3, 2 + k) for k in range(3)] + [(1, 2 + k, 2 + (k + 1) % 3) for k in range(3)], mat)

def flowers(name="SM_Env_FlowersA", seed=5, kind="A"):
    """Wiesenblumen-Gruppe, 6 Staengel (0.25 bis 0.45 m) auf ca. 0.6 m Flaeche, dazu 1 bis 2 Blattkeile; 70 bzw. 68 Dreiecke, 3 Materialien.
    A: weisse Vierkant-Blueten (Kelch mit angehobener Mitte) und gelbe Knoepfe. B: violette Bluetenkerzen und blaue Kelche.
    Groesser und lockerer als SM_Env_FlowerPatch*: Farbtupfer, die man auch aus 15 m noch sieht."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 6; y0 = rng.uniform(0, math.tau)
    for i in range(n):
        a = y0 + i / n * math.tau + rng.uniform(-0.3, 0.3); d = Vector((math.cos(a), math.sin(a), 0))
        inner = i % 3 == 0
        foot = d * (rng.uniform(0.03, 0.08) if inner else rng.uniform(0.13, 0.20)) - UP * 0.005
        h = rng.uniform(0.39, 0.45) if inner else rng.uniform(0.25, 0.36)
        top = foot + d * (rng.uniform(0.01, 0.04) if inner else rng.uniform(0.05, 0.10)) + UP * h
        yaw = rng.uniform(0, math.tau); tilt = (d.x * -0.45, d.y * -0.45)          # Teller neigen sich nach aussen
        first = i % 2 == 0
        if kind == "A":
            if first:
                _stick(mb, foot, top - UP * 0.012, 0.012, 0.0, "PAL_Leaf", segs=3)
                _cup(mb, top, rng.uniform(0.05, 0.058), 0.045, 4, "PAL_FlowerWhite", yaw, tilt, dome=0.022)
            else:
                _stick(mb, foot, top - UP * 0.05, 0.012, 0.0, "PAL_Leaf", segs=3)
                _spike(mb, top, rng.uniform(0.044, 0.052), 0.062, "PAL_FlowerYellow", yaw, wide=0.5)
        else:
            if first:
                hh = rng.uniform(0.15, 0.19)
                _stick(mb, foot, top - UP * (hh * 0.8), 0.012, 0.0, "PAL_Leaf", segs=3)
                _spike(mb, top, rng.uniform(0.04, 0.046), hh, "PAL_FlowerViolet", yaw)
            else:
                _stick(mb, foot, top - UP * 0.015, 0.012, 0.0, "PAL_Leaf", segs=3)
                _cup(mb, top, rng.uniform(0.045, 0.052), 0.06, 4, "PAL_BerryBlue", yaw, tilt)
    for i in range(1 if kind == "A" else 2):                                       # Blattkeile am Fuss (je 4 Dreiecke)
        a = y0 + 0.6 + i * 2.9 + rng.uniform(-0.3, 0.3); d = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-d.y, d.x, 0))
        L = rng.uniform(0.20, 0.25)
        _polys(mb, [d * 0.02 - s * 0.04 - UP * 0.005, d * 0.02 + s * 0.04 - UP * 0.005, d * (L * 0.45) + UP * 0.11, d * L + UP * 0.035],
               [(0, 1, 2), (0, 2, 3), (2, 1, 3), (1, 0, 3)], "PAL_Leaf")
    return mb.build_object(name)

# --- Reisig ----------------------------------------------------------------------------------
def _branch(mb, pts, radii, mat, roll=0.0):
    """Krummer Dreikant-Ast als eine Insel: Ringe an allen Punkten ausser dem letzten (Spitze). Eine Flaeche zeigt nach
    unten (der Ast liegt flach auf), Unterkante = Mitte - r/2, Oberkante = Mitte + r. 6 Dreiecke je Abschnitt + 4."""
    pts = [Vector(p) for p in pts]; n = len(pts); verts = []
    for i in range(n - 1):
        d = (pts[i + 1] - pts[i]).normalized()
        if i > 0: d = (d + (pts[i] - pts[i - 1]).normalized()).normalized()
        u = d.cross(UP).normalized(); v = u.cross(d)
        for k in range(3):
            a = roll + math.pi / 2 + k * math.tau / 3
            verts.append(pts[i] + (u * math.cos(a) + v * math.sin(a)) * radii[i])
    verts.append(pts[-1]); tip = len(verts) - 1
    faces = [((2, 1, 0), mat)]
    for i in range(n - 2):
        for k in range(3):
            a, b = i * 3 + k, i * 3 + (k + 1) % 3
            faces.append(((a, b, b + 3), mat)); faces.append(((a, b + 3, a + 3), mat))
    for k in range(3):
        faces.append((((n - 2) * 3 + k, (n - 2) * 3 + (k + 1) % 3, tip), mat))
    _island(mb, verts, faces)

def _spray(mb, base, d, L, w, mat, lift=0.035, z_tip=0.012):
    """Trockener Nadelzweig: schmaler, kantiger Keil (4 Dreiecke), Ansatz am Ast, Ruecken angehoben, Spitze am Boden."""
    base = Vector(base); s = Vector((-d.y, d.x, 0)); tip = Vector((base.x + d.x * L, base.y + d.y * L, z_tip))
    mid = base.lerp(tip, 0.42)
    _island(mb, [base, mid - s * (w / 2) + UP * 0.004, mid + s * (w / 2) + UP * (lift + 0.01), tip + UP * 0.0],
            [((0, 1, 2), mat), ((1, 3, 2), mat), ((0, 3, 1), mat), ((0, 2, 3), mat)])

def branch_pile(name="SM_Env_BranchPile"):
    """Reisig am Boden: 5 krumme Dreikant-Aeste (0.9 bis 1.6 m). Zwei liegen auf dem Boden, drei quer darueber (ein Ende am
    Boden, aufgelegt auf einem unteren Ast, Spitze frei). Dazu 4 Seitenzweige und 5 trockene, braune Nadelzweige; 86 Dreiecke.
    Ausdehnung ca. 1.6 x 1.5 m, hoechster Punkt ca. 0.33 m. Unterkante 4 mm im Boden, nichts schwebt."""
    mb = MeshBuilder(); B, W, N = "PAL_Bark", "PAL_WoodWeathered", "PAL_Dirt"
    def g(x, y, r): return (x, y, r * 0.5 - 0.004)                                 # Astmitte so, dass die Unterseite 4 mm im Boden liegt
    # Bodenaeste
    _branch(mb, [g(-0.76, -0.22, 0.060), g(0.0, -0.03, 0.048), (0.78, -0.27, 0.006)], (0.060, 0.048), B)
    _branch(mb, [g(0.60, 0.44, 0.052), g(0.05, 0.24, 0.040), (-0.62, 0.40, 0.006)], (0.052, 0.040), W)
    # Aufgelegte Aeste: Fuss am Boden, Knick liegt auf einem Bodenast (dessen Oberkante = 1.5 r), Spitze frei
    _branch(mb, [g(-0.52, 0.17, 0.044), (-0.20, -0.11, 0.094), (0.04, -0.63, 0.19)], (0.044, 0.032), W)
    _branch(mb, [g(0.78, 0.04, 0.044), (0.43, 0.385, 0.088), (0.20, 0.80, 0.17)], (0.044, 0.032), B)
    _branch(mb, [g(0.56, -0.60, 0.046), (0.33, -0.13, 0.092), (0.06, 0.52, 0.215)], (0.046, 0.034), B)
    # Seitenzweige (Ansatz im Ast, Spitze am Boden bzw. frei nach oben)
    _stick(mb, (-0.42, -0.13, 0.03), (-0.60, -0.46, 0.012), 0.026, 0.0, B, segs=3)
    _stick(mb, (-0.24, 0.31, 0.025), (-0.36, 0.66, 0.012), 0.024, 0.0, W, segs=3)
    _stick(mb, (-0.12, -0.25, 0.11), (0.05, -0.30, 0.33), 0.022, 0.0, W, segs=3)
    _stick(mb, (0.24, 0.08, 0.13), (0.02, 0.10, 0.31), 0.022, 0.0, B, segs=3)
    # Trockene Nadelzweige: an den Enden der Bodenaeste und an den Seitenzweigen
    for base, a, L, w in (((0.60, -0.215, 0.025), -0.45, 0.42, 0.17), ((-0.46, 0.36, 0.022), 2.85, 0.40, 0.16),
                          ((-0.54, -0.36, 0.02), 4.25, 0.34, 0.15), ((-0.32, 0.55, 0.02), 1.6, 0.34, 0.15),
                          ((-0.60, -0.18, 0.03), 2.6, 0.36, 0.16)):
        _spray(mb, base, Vector((math.cos(a), math.sin(a), 0)), L, w, N)
    ob = mb.build_object(name); vs = ob.data.vertices                             # Pivot in die Mitte der Ausdehnung
    cx = (min(v.co.x for v in vs) + max(v.co.x for v in vs)) / 2; cy = (min(v.co.y for v in vs) + max(v.co.y for v in vs)) / 2
    for v in vs: v.co.x -= cx; v.co.y -= cy
    return ob

# --- Bemooster Findling ----------------------------------------------------------------------
ROCK_SINK = 0.15       # m: so tief reicht der Findling unter den Pivot (Hanglage)

MOSS_ROCK_BOX = (-0.655, 0.655, -0.44, 0.44, -ROCK_SINK, 0.56)   # Aussenmasse wie das Modell bis 21.12.2026 (Streuung, Skalen in tuning.json)

def moss_rock(name="SM_Env_MossRock", seed=14):
    """Bemooster Findling, 1.31 x 0.88 m, 0.56 m ueber und ROCK_SINK unter dem Pivot (Hanglage): kantiges Bruchgestein
    (assets_stone.chip_stone), an einer schraegen Kluft in einen hohen und einen niedrigen Block zerfallen; beide sind an
    derselben Ebene geschnitten und stehen mit schmaler Fuge buendig nebeneinander. Flanken mittel, frischer Bruch dunkel.
    Moos als kantiges Polster auf beiden Koepfen. 3 Materialien."""
    rng = random.Random(seed); mb = MeshBuilder(); mats = ("PAL_RockDark", "PAL_Rock", "PAL_Rock"); g = -ROCK_SINK
    jn = Vector((0.90, -0.30, 0.32)).normalized(); jc = Vector((0.12, 0.0, 0.2)); gap = 0.012
    t1 = chip_stone(mb, rng, (-0.20, 0.02), (0.95, 0.86, 0.74), cuts=10, yaw=0.5, keep=(0.62, 0.86), lean=(0.08, -0.12), mats=mats, ground=g,
                    world_cuts=[(jc - jn * gap, jn)])
    t2 = chip_stone(mb, rng, (0.38, -0.02), (0.72, 0.70, 0.50), cuts=7, yaw=-0.3, lean=(-0.10, 0.18), mats=mats, ground=g,
                    world_cuts=[(jc + jn * gap, -jn)])
    if t1: moss_pad(mb, t1[0], lift=0.045, sink=0.02, shrink=0.86, rng=rng)
    if t2: moss_pad(mb, t2[0], lift=0.035, sink=0.015, shrink=0.78, rng=rng)
    return fit_box(mb.build_object(name), *MOSS_ROCK_BOX)

# --- Beerenstrauch (Dekor) -------------------------------------------------------------------
# Laubbueschel (kleine Schollen mit First): (x, y, z, Radius, Bauch bis zum Boden ja/nein). Eng gestellt: sie ueberlappen sich.
BERRY_PADS = ((0.00, 0.02, 0.30, 0.23, False), (-0.17, -0.07, 0.15, 0.20, True), (0.17, -0.03, 0.14, 0.20, True), (0.01, 0.13, 0.17, 0.18, True))
# Herausragende Blattbueschel: (Scholle, Richtung Grad, Steigung Grad, Ueberstand ueber den Schollenrand, Breite)
BERRY_LEAVES = ((0, 75, 58, 0.14, 0.15), (0, 205, 44, 0.12, 0.16), (0, 325, 46, 0.12, 0.15), (1, 185, 28, 0.12, 0.16),
                (2, 5, 28, 0.12, 0.16), (3, 100, 34, 0.11, 0.15))
# Beerentrauben: (Scholle, Richtung Grad, zweite kleine Beere daneben ja/nein): haengen aussen an der Flanke der Scholle
BERRY_BUNCHES = ((0, 268, True), (1, 228, True), (2, 55, False))
BERRY_SIZE = (0.92, 0.66, 0.52)   # Breite, Tiefe, Hoehe wie das Modell bis 21.12.2026 (Streuung und Skalen stehen in tuning.json)

def _bipyramid(mb, top, r, h, mat, yaw=0.0, wide=0.3):
    """Haengende Traube als dreikantige Doppelpyramide (6 Dreiecke): Aufhaengung `top`, Laenge h nach unten, breiteste
    Stelle bei `wide` der Laenge."""
    top = Vector(top); mid = top - UP * (h * wide)
    ring = [mid + Vector((math.cos(yaw + k * math.tau / 3) * r, math.sin(yaw + k * math.tau / 3) * r, 0)) for k in range(3)]
    _polys(mb, [top - UP * h, top] + ring, [(0, 2 + (k + 1) % 3, 2 + k) for k in range(3)] + [(1, 2 + k, 2 + (k + 1) % 3) for k in range(3)], mat)

def berry_bush(name="SM_Env_BerryBush", seed=9):
    """Beerenstrauch als Dekor (nicht die Sammelstelle SM_Res_BerryBush): niedriger, lockerer Strauch. Kern aus vier kleinen,
    gezackten, sich ueberlappenden Laubbuescheln (leaf_pad mit First) in zwei Hoehen, die unteren stehen mit dem Bauch im
    Boden; daraus ragen sechs kantige Blattbueschel (leaf_wedge) in verschiedene Richtungen und Hoehen und machen den Umriss
    unregelmaessig. Oberseiten hell, Flanken und Unterseiten Laubgruen. Drei blaue Beerentrauben auf drei Seiten: haengende
    Dreikant-Doppelpyramide, oben in der Flanke eines Bueschels verankert, bei zweien eine kleine zweite Beere daneben.
    Ca. 0.5 m hoch, 0.9 m breit; 90 Dreiecke, 3 Materialien."""
    rng = random.Random(seed); mb = MeshBuilder(); G, Lt, Bl = "PAL_Leaf", "PAL_LeafBirch", "PAL_BerryBlue"
    for x, y, z, r, grounded in BERRY_PADS:
        leaf_pad(mb, rng, (x, y, z), r, n=4, plateau=True, up=0.34, down=(z + 0.006) / r if grounded else 0.7, droop=0.20,
                 tilt=(math.atan2(y, x), 0.25 * min(math.hypot(x, y) / 0.25, 1.0)), squash=(1.15, 0.92), mats=(G, G, Lt), lim=0.72,
                 ratio=(1.0, 0.78), top_r=0.5, accent=0.2)
    for i, (pi, deg, pitch, L, w) in enumerate(BERRY_LEAVES):
        x, y, z, r, _ = BERRY_PADS[pi]; a = math.radians(deg); el = math.radians(pitch)
        d = Vector((math.cos(a) * math.cos(el), math.sin(a) * math.cos(el), math.sin(el)))
        base = Vector((x, y, z)) + Vector((d.x, d.y, 0)) * (r * 0.3)
        leaf_wedge(mb, base, base + d * (r * 0.7 + L), w, Lt if i % 3 else G, G, lift=0.3, at=0.68, skew=rng.uniform(-0.25, 0.25))
    for pi, deg, twin in BERRY_BUNCHES:
        x, y, z, r, _ = BERRY_PADS[pi]; a = math.radians(deg); yw = rng.uniform(0, 2.0)
        c = Vector((x + math.cos(a) * r * 0.80, y + math.sin(a) * r * 0.72, z + 0.03))
        _bipyramid(mb, c, 0.058, 0.15, Bl, yaw=yw)
        if twin:                                                               # kleine zweite Beere: Dreikant, Spitze nach unten
            q = c + Vector((-math.sin(a), math.cos(a), 0)) * 0.075 + UP * 0.012
            _polys(mb, [q - UP * 0.095] + [q + Vector((math.cos(yw + k * math.tau / 3) * 0.042, math.sin(yw + k * math.tau / 3) * 0.042, 0)) for k in range(3)],
                   [(0, 2, 1), (0, 3, 2), (0, 1, 3), (1, 2, 3)], Bl)
    ob = mb.build_object(name); vs = ob.data.vertices                          # Umriss auf das alte Mass bringen (Pivot bleibt)
    ext = [max(abs(v.co[k]) for v in vs) for k in (0, 1)]; top = max(v.co.z for v in vs)
    for v in vs:
        v.co.x *= BERRY_SIZE[0] / 2 / ext[0]; v.co.y *= BERRY_SIZE[1] / 2 / ext[1]
        if v.co.z > 0: v.co.z *= BERRY_SIZE[2] / top
    return ob

def make_all():
    """Alle Unterwuchs-Modelle in fester Reihenfolge (Name -> Objekt)."""
    obs = [young_fir("SM_Env_FirYoungA", "A"), young_fir("SM_Env_FirYoungB", "B"), flowers("SM_Env_FlowersA", seed=5, kind="A"),
           flowers("SM_Env_FlowersB", seed=8, kind="B"), branch_pile(), moss_rock(), berry_bush()]
    return {o.name: o for o in obs}

# Tri-Budgets (Obergrenzen); der Validator liest diese Tabelle als Text (validate_models.py, BUDGET_SOURCES)
BUDGET = {"SM_Env_FirYoungA": 150, "SM_Env_FirYoungB": 215, "SM_Env_FlowersA": 70, "SM_Env_FlowersB": 70, "SM_Env_BranchPile": 90,
          "SM_Env_MossRock": 200, "SM_Env_BerryBush": 90}
# Unterkante je Modell (min, max) fuer die Pruefung im Export: alles steht auf z = 0, nur der Findling reicht ROCK_SINK darunter
GROUND = {"SM_Env_MossRock": (-ROCK_SINK - 0.01, -ROCK_SINK + 0.03)}
MAX_MATERIALS = 3
