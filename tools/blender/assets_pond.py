"""Weiher-Modelle: Schilf, Seerosen, Ufersteine und die Angelstelle (Sammelstelle am Steg).
Jede Funktion gibt ein Objekt zurueck: Meter, Z-up, Front -Y (zeigt aufs Wasser), nur PAL_*-Material, alle Inseln
geschlossen und flach schattiert.
**Pivot = Wasserspiegel (z = 0), Mitte.** Was im Wasser oder am schraegen Ufer steht (Schilf, Pfaehle, Astgabel, Steine),
reicht bis WATER_DEPTH unter den Pivot, damit am Hang nichts schwebt. Seerosen liegen 1 bis 2 cm ueber z = 0 (kein Flimmern
mit der Wasserflaeche). Der Validator kennt dafuer die Pivot-Art «water» (validate_models.py, PIVOT_MODE).
Aufruf ueber tools/blender/export_pond.py."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_style import _island
from assets_nature import _stick
from assets_camp import lathe, rod, gbox, lump, _mat4

UP = Vector((0, 0, 1))
WATER_DEPTH = 0.4      # m: so tief reichen Halme, Pfaehle und Steine unter den Wasserspiegel (Pivot)

# --- Schilf ----------------------------------------------------------------------------------
def _blade(mb, foot, d, h, w, lean, mat, wide_at=0.45, curve=0.5, top=None):
    """Lanzettliches Schilfblatt (4 Dreiecke): Fusspunkt unter Wasser, breiteste Stelle bei wide_at der Hoehe ueber
    Wasser, Spitze haengt um `lean` nach aussen (Richtung d). Die breiteste Stelle liegt um `curve` weniger weit aussen
    als die Gerade Fuss-Spitze: das Blatt ist dort geknickt und biegt sich nach aussen. top = eigene Spitze (Vector)."""
    s = Vector((-d.y, d.x, 0)); foot = Vector(foot)
    tip = Vector(top) if top is not None else foot + d * lean + UP * (h - foot.z)
    k = (wide_at * h - foot.z) / (tip.z - foot.z)                      # Anteil der Strecke Fuss-Spitze bis zur breiten Stelle
    mid = foot.lerp(tip, k) - d * (lean * curve * 0.5 + 0.012)
    _island(mb, [foot, mid - s * (w / 2), mid + s * (w / 2), tip],
            [((0, 1, 2), mat), ((1, 3, 2), mat), ((0, 3, 1), mat), ((0, 2, 3), mat)])
    return tip

def _bent_blade(mb, foot, d, h, w, lean, mat, hang_mat, rng):
    """Geknickter Halm (8 Dreiecke): steht bis zur Knickstelle, der Rest haengt nach aussen herunter."""
    s = Vector((-d.y, d.x, 0))
    brk = _blade(mb, foot, d, h, w, lean * 0.5, mat, wide_at=0.6, curve=0.3)
    L = h * rng.uniform(0.55, 0.75); side = s * rng.uniform(-0.12, 0.12)
    end = brk + d * (L * 0.85) + side - UP * (L * rng.uniform(0.35, 0.6))
    if end.z < 0.03: end.z = 0.03                                        # Spitze liegt auf dem Wasser, taucht nicht ab
    a = brk - d * 0.01 + UP * 0.004; m = a.lerp(end, 0.45) + UP * (L * 0.07)
    _island(mb, [a, m - s * (w * 0.42), m + s * (w * 0.42), end],
            [((0, 1, 2), hang_mat), ((1, 3, 2), hang_mat), ((0, 3, 1), hang_mat), ((0, 2, 3), hang_mat)])

def _cattail(mb, foot, d, h, lean, rng, stem_mat="PAL_GrassDry", head=0.24, r=0.036):
    """Rohrkolben: dreikantiger, spitzer Stiel (4 Dreiecke) mit braunem Vierkant-Kolben (12 Dreiecke) kurz unter der Spitze."""
    foot = Vector(foot); top = foot + d * lean + UP * (h - foot.z)
    _stick(mb, foot, top, 0.016, 0.0, stem_mat, segs=3, roll=rng.uniform(0, 2))
    k1 = (h - 0.10 - foot.z) / (h - foot.z); k0 = (h - 0.10 - head - foot.z) / (h - foot.z)
    _stick(mb, foot.lerp(top, k0), foot.lerp(top, k1), r, r * 0.82, "PAL_Bark", segs=4, roll=rng.uniform(0, 1.5))

def reeds(name="SM_Env_ReedsA", seed=11, low=False):
    """Schilf-/Rohrkolben-Bueschel. Pivot = Wasserspiegel Mitte, Halme reichen WATER_DEPTH darunter.
    A: dichtes Bueschel, 10 Blaetter (1.2 bis 1.6 m) und 3 Rohrkolben (bis 1.8 m), 88 Dreiecke.
    B (low=True): niedrig und locker (0.7 bis 1.1 m), 9 Blaetter (3 davon geknickt) und 2 Kolben, 80 Dreiecke."""
    rng = random.Random(seed); mb = MeshBuilder(); y0 = rng.uniform(0, math.tau)
    if not low:
        n = 10
        for i in range(n):
            a = y0 + i / n * math.tau + rng.uniform(-0.22, 0.22); d = Vector((math.cos(a), math.sin(a), 0))
            inner = i % 2 == 0
            h = rng.uniform(1.35, 1.58) if inner else rng.uniform(1.2, 1.4)
            foot = d * (rng.uniform(0.03, 0.09) if inner else rng.uniform(0.12, 0.2)) - UP * WATER_DEPTH
            lean = rng.uniform(0.10, 0.22) if inner else rng.uniform(0.28, 0.46)
            mat = ("PAL_Leaf", "PAL_Leaf", "PAL_Fern", "PAL_Leaf", "PAL_GrassDry")[i % 5]
            _blade(mb, foot, d, h, rng.uniform(0.075, 0.095), lean, mat, wide_at=rng.uniform(0.38, 0.5))
        for a, hh, lean in ((0.5, 1.79, 0.10), (2.7, 1.66, 0.20), (4.6, 1.50, 0.26)):          # Kolben ragen ueber die Blaetter
            a += y0; d = Vector((math.cos(a), math.sin(a), 0))
            _cattail(mb, d * 0.11 - UP * WATER_DEPTH, d, hh, lean, rng, head=0.27, r=0.042)
    else:
        n = 9
        for i in range(n):
            a = y0 + i / n * math.tau + rng.uniform(-0.25, 0.25); d = Vector((math.cos(a), math.sin(a), 0))
            foot = d * rng.uniform(0.10, 0.32) - UP * WATER_DEPTH
            mat = ("PAL_Leaf", "PAL_Leaf", "PAL_Fern", "PAL_Leaf")[i % 4]
            if i % 3 == 1:
                _bent_blade(mb, foot, d, rng.uniform(0.45, 0.62), rng.uniform(0.075, 0.09), rng.uniform(0.12, 0.2), mat, "PAL_GrassDry", rng)
            else:
                _blade(mb, foot, d, rng.uniform(0.7, 1.0), rng.uniform(0.07, 0.085), rng.uniform(0.2, 0.38), mat, wide_at=rng.uniform(0.38, 0.5))
        for a, hh in ((1.1, 1.09), (3.9, 0.90)):
            a += y0; d = Vector((math.cos(a), math.sin(a), 0))
            _cattail(mb, d * 0.08 - UP * WATER_DEPTH, d, hh, rng.uniform(0.05, 0.12), rng, head=0.19, r=0.034)
    return mb.build_object(name)

# --- Seerosen --------------------------------------------------------------------------------
def _lily(mb, c, r, n, notch, mat, z_top, rng, under="PAL_PinNeedle"):
    """Seerosenblatt: kantige Scheibe aus n Randstuecken mit Kerbe (Richtung notch) bis zur Blattmitte. Oberseite flach
    auf z_top, die Unterseite laeuft zur Mitte hin 1 cm tiefer zusammen (geschlossene Insel, 2n + 2 Dreiecke)."""
    gap = 0.42; cx, cy = c
    rim = []
    for i in range(n + 1):
        a = notch + gap / 2 + (math.tau - gap) * i / n
        rr = r * (rng.uniform(0.9, 1.06) if 0 < i < n else 1.0)
        rim.append(Vector((cx + rr * math.cos(a), cy + rr * math.sin(a), z_top)))
    ct = Vector((cx + 0.12 * r * math.cos(notch), cy + 0.12 * r * math.sin(notch), z_top))
    cb = Vector((ct.x, ct.y, z_top - 0.010))
    verts = [ct, cb] + rim; faces = []
    for i in range(n):
        faces.append(((0, 2 + i, 3 + i), mat)); faces.append(((1, 3 + i, 2 + i), under))
    faces += [((0, 1, 2), under), ((0, 2 + n, 1), under)]
    _island(mb, verts, faces)

def lily_pads(name="SM_Env_LilyPads", seed=5):
    """Seerosen: 5 kantige Blaetter mit Kerbe (Durchmesser 0.26 bis 0.5 m), eine helle Bluete und eine Knospe, 80 Dreiecke.
    Pivot = Wasserspiegel Mitte; Blaetter liegen 1.5 bis 2 cm ueber z = 0, damit nichts mit dem Wasser flimmert."""
    rng = random.Random(seed); mb = MeshBuilder()
    pads = (((0.0, 0.0), 0.25, 6, "PAL_Leaf"), ((0.47, 0.13), 0.19, 6, "PAL_Moss"), ((-0.44, 0.20), 0.21, 5, "PAL_Leaf"),
            ((0.12, -0.43), 0.16, 5, "PAL_Moss"), ((-0.31, -0.33), 0.13, 5, "PAL_Leaf"))
    for i, (c, r, n, mat) in enumerate(pads):
        _lily(mb, c, r, n, rng.uniform(0, math.tau), mat, 0.016 + 0.002 * (i % 3), rng)
    fx, fy = 0.02, 0.43                                                   # Bluete: zwei verdrehte Dreikant-Kelche = Stern
    def cup(x, y, r, z0, z1, yaw, mat, top=None):
        ring = [Vector((x + r * math.cos(yaw + k * math.tau / 3), y + r * math.sin(yaw + k * math.tau / 3), z1)) for k in range(3)]
        _island(mb, [Vector((x, y, z0))] + ring, [((0, 1 + (k + 1) % 3, 1 + k), mat) for k in range(3)] + [((1, 2, 3), top or mat)])
    cup(fx, fy, 0.125, 0.003, 0.055, 0.4, "PAL_FlowerWhite")
    cup(fx, fy, 0.115, 0.012, 0.085, 0.4 + math.pi / 3, "PAL_FlowerWhite")
    cup(fx, fy, 0.05, 0.135, 0.078, 0.4, "PAL_FlowerYellow")                 # gelbe Mitte, Spitze nach oben
    cup(0.36, -0.20, 0.034, 0.10, 0.004, 1.3, "PAL_FlowerWhite")             # kleine geschlossene Knospe zwischen den Blaettern
    return mb.build_object(name)

# --- Ufersteine ------------------------------------------------------------------------------
def _slab(mb, c, rx, ry, n, z_top, rng, yaw, shoulder=False, mat="PAL_Rock", moss=None, z_bot=-0.3):
    """Flacher, kantiger Stein: unregelmaessiges n-Eck, Seiten leicht nach aussen geneigt, Oberseite schief.
    shoulder=True: abgeschraegte Schulter (zweiter Ring) wie ein gebrochener Plattenrand. moss = Material der Oberseite."""
    cx, cy = c; tx, ty = rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2)
    ang = [yaw + (k + rng.uniform(-0.22, 0.22)) * math.tau / n for k in range(n)]
    rad = [rng.uniform(0.82, 1.12) for _ in range(n)]
    def ring(f, z, tilt=1.0):
        out = []
        for a, q in zip(ang, rad):
            x, y = rx * q * f * math.cos(a), ry * q * f * math.sin(a)
            xr, yr = x * math.cos(yaw) - y * math.sin(yaw), x * math.sin(yaw) + y * math.cos(yaw)
            out.append(Vector((cx + xr, cy + yr, z + (xr * tx + yr * ty) * tilt)))
        return out
    rings = [ring(1.3, z_bot, 0.0)]
    if shoulder: rings += [ring(1.0, z_top * 0.5), ring(0.66, z_top)]
    else: rings += [ring(0.8, z_top)]
    verts = [v for r in rings for v in r]; faces = [(tuple(reversed(range(n))), mat)]
    top = moss or mat
    for b in range(len(rings) - 1):
        for k in range(n):
            j = (k + 1) % n; m = top if (moss and shoulder and b == 1 and k % 3 != 0) else mat
            faces.append(((b * n + k, b * n + j, (b + 1) * n + j, (b + 1) * n + k), m))
    faces.append((tuple(range((len(rings) - 1) * n, len(rings) * n)), top))
    _island(mb, verts, faces)

def pond_stones(name="SM_Env_PondStones", seed=17):
    """Ufersteine: 6 flache, kantige Steine als lockere Reihe entlang X (ca. 2.0 m), der groesste mit Moos, 114 Dreiecke.
    Pivot = Wasserspiegel Mitte; die Steine reichen 0.3 m darunter (Uferboeschung)."""
    rng = random.Random(seed); mb = MeshBuilder()
    #        x      y      rx    ry    n  hoehe  schulter material        moos
    rows = ((-0.86, 0.05, 0.13, 0.17, 4, 0.07, False, "PAL_RockDark", None),
            (-0.54, -0.08, 0.17, 0.22, 5, 0.12, True, "PAL_Rock", None),
            (-0.13, 0.06, 0.22, 0.28, 6, 0.17, True, "PAL_Rock", "PAL_Moss"),
            (0.30, -0.05, 0.19, 0.18, 5, 0.09, False, "PAL_RockDark", None),
            (0.65, 0.10, 0.14, 0.20, 5, 0.13, False, "PAL_Rock", None),
            (0.89, -0.07, 0.10, 0.13, 4, 0.05, False, "PAL_RockDark", None))
    for x, y, rx, ry, n, h, sh, mat, moss in rows:
        _slab(mb, (x, y), rx, ry, n, h, rng, rng.uniform(0, math.tau), sh, mat, moss)
    return mb.build_object(name)

# --- Angelstelle -----------------------------------------------------------------------------
DECK_TOP = 0.25        # m ueber Wasser

def fishing_spot(name="SM_Res_FishingSpot", with_rod=True):
    """Angelstelle (Sammelstelle): kurzer Holzsteg aus 2 Bohlen (1.6 x 0.7 m, Oberkante 0.25 m ueber Wasser) auf einem Joch
    aus zwei Pfaehlen im Wasser und einer Schwelle am Ufer; vor dem Stegkopf eine Astgabel als Rutenhalter, auf dem Steg
    ein Blecheimer, im Wasser davor ein rot-weisser Schwimmer. with_rod: einfache Stockrute liegt in der Gabel, ein
    Stein beschwert ihr Ende (macht die Stelle aus der Ferne lesbar).
    Front -Y = Wasser. Pivot = Wasserspiegel, Mitte der Gesamtausdehnung: Stegkopf bei y = -0.35, Uferende bei y = +1.25.
    Pfaehle und Astgabel reichen WATER_DEPTH unter den Pivot."""
    rng = random.Random(23); mb = MeshBuilder()
    y_head, y_land = -0.35, 1.25; t = 0.05
    # Bohlen (gesaegt: flach, 8 mm Fase), leicht versetzt und verschieden lang
    mb.box((0.335, 1.60, t), loc=(-0.178, (y_head + y_land) / 2, DECK_TOP - t / 2), mat="PAL_WoodWeathered", bevel=0.008,
           rot=Matrix.Rotation(math.radians(0.8), 3, "Z"))
    mb.box((0.335, 1.56, t), loc=(0.178, (y_head + y_land) / 2 + 0.035, DECK_TOP - t / 2), mat="PAL_WoodFresh", bevel=0.008,
           rot=Matrix.Rotation(math.radians(-0.6), 3, "Z"))
    # Joch: zwei Pfaehle neben den Bohlen, Querholz landseitig an den Pfaehlen, traegt die Bohlen
    yp = y_head + 0.13
    for sx, top in ((-1, 0.43), (1, 0.37)):
        rod(mb, (sx * 0.425, yp, -WATER_DEPTH), (sx * 0.425 + sx * 0.012, yp + 0.01, top), 0.058, 0.05, segs=6, mat="PAL_WoodDark",
            jitter=0.06, rng=rng, phase=0.3)
    gbox(mb, (0.98, 0.08, 0.10), (0, yp + 0.085, DECK_TOP - t - 0.05), "PAL_WoodDark")
    gbox(mb, (0.86, 0.14, 0.30), (0, y_land - 0.13, DECK_TOP - t - 0.15), "PAL_WoodDark")          # Schwelle, halb im Uferboden
    # Blecheimer (innen wirklich hohl) mit herunterhaengendem Buegel
    bx, by = -0.17, 0.86
    lathe(mb, [(0.105, 0.0), (0.14, 0.26), (0.125, 0.26), (0.095, 0.03)], segs=8, mat="PAL_MetalGrey", M=_mat4((bx, by, DECK_TOP)))
    hz = DECK_TOP + 0.235; h = [(bx - 0.143, by, hz), (bx - 0.125, by - 0.155, hz - 0.125), (bx + 0.125, by - 0.155, hz - 0.125), (bx + 0.143, by, hz)]
    for a, b in zip(h, h[1:]): rod(mb, a, b, 0.009, segs=3, mat="PAL_MetalDark")
    # Astgabel vor dem Stegkopf, steckt im Weihergrund
    fx, fy, fz = 0.20, y_head - 0.27, 0.60
    rod(mb, (fx, fy, -WATER_DEPTH), (fx + 0.01, fy, fz), 0.032, 0.026, segs=5, mat="PAL_Bark", jitter=0.08, rng=rng)
    for sx in (-1, 1):
        rod(mb, (fx + 0.01, fy, fz - 0.03), (fx + 0.01 + sx * (0.13 + 0.02 * sx), fy, fz + 0.21 + 0.03 * sx), 0.022, 0.013, segs=4, mat="PAL_Bark")
    if with_rod:
        butt = Vector((fx + 0.01, 0.42, DECK_TOP + 0.014)); rest = Vector((fx + 0.01, fy, fz + 0.035))
        tip = butt + (rest - butt) * ((butt.y + 1.45) / (butt.y - rest.y))
        rod(mb, butt, tip, 0.016, 0.006, segs=4, mat="PAL_Rope")
        lump(mb, 0.075, (1.15, 0.9, 0.62), (fx + 0.015, 0.36, 0), "PAL_Rock", rng, jitter=0.16, yaw=25, ground=DECK_TOP)
    # Schwimmer im Wasser: unten weiss, oben rot, Stift
    sx_, sy_ = 0.08, -1.17
    lathe(mb, [(0.025, -0.075), (0.066, -0.012), (0.066, 0.035)], segs=6, mat="PAL_CrateStencil", M=_mat4((sx_, sy_, 0)))
    lathe(mb, [(0.066, 0.035), (0.052, 0.078), (0.02, 0.102)], segs=6, mat="PAL_SignalRed", M=_mat4((sx_, sy_, 0)))
    _stick(mb, (sx_, sy_, 0.10), (sx_ + 0.012, sy_, 0.21), 0.009, 0.0, "PAL_CrateStencil", segs=3)
    return mb.build_object(name)

def make_all():
    """Alle Weiher-Modelle in fester Reihenfolge (Name -> Objekt)."""
    obs = [reeds("SM_Env_ReedsA", seed=11, low=False), reeds("SM_Env_ReedsB", seed=12, low=True), lily_pads(), pond_stones(),
           fishing_spot()]
    return {o.name: o for o in obs}

# Tri-Budgets (Obergrenzen); der Validator liest diese Tabelle als Text (validate_models.py, BUDGET_SOURCES)
BUDGET = {"SM_Env_ReedsA": 90, "SM_Env_ReedsB": 90, "SM_Env_LilyPads": 80, "SM_Env_PondStones": 120, "SM_Res_FishingSpot": 400}
