"""Natur-Modelle fuer Waldboden und Lichtung (Farn, Blumen, Stumpf, Stamm, Pilze, Birke, Snag, Fern-Tanne, Kiefer, Eiche).
Jede Funktion gibt ein Objekt zurueck: Meter, Z-up, Front -Y, Pivot Boden-Mitte, nur PAL_*-Material.
Alle Inseln sind geschlossen (manifold) und flach schattiert. Bodenbewuchs wird tausendfach instanziert, darum
knappe Dreieckszahlen: keine gefasten Boxen, nur Kegel mit wenigen Segmenten, Lumps und eigene Keile.
Aufruf ueber tools/blender/export_nature.py."""
import math, random
import bmesh
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_style import _island, _fir_trunk, _axis, leaf_ball, leaf_pad, leaf_wedge, _pad
from assets_stone import moss_pad

UP = Vector((0, 0, 1))

# --- Helfer ----------------------------------------------------------------------------------
def _polys(mb, verts, faces, mat):
    """Eigene geschlossene Insel aus Punkten und Flaechen (Indizes), flach schattiert."""
    tb = bmesh.new(); vs = [tb.verts.new(Vector(v)) for v in verts]
    for f in faces: tb.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces)
    mb._commit(tb, mat, None, True)

def _stick(mb, p0, p1, r0, r1, mat, segs=4, jitter=0.0, rng=None, roll=0.0):
    """Kegelstumpf (oder Spitze bei r1=0) von p0 nach p1: Aeste, Staemme, Stiele."""
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    rot = UP.rotation_difference(d.normalized()).to_matrix() @ Matrix.Rotation(roll, 3, "Z")
    mb.cone(r0, r1, d.length, loc=p0, mat=mat, segs=segs, flat=True, rot=rot, jitter=jitter, rng=rng)

def _settle(ob, sink=0.0):
    """Schiebt das Netz so, dass die Unterkante bei z = -sink liegt (liegende Teile ruhen sicher auf dem Boden)."""
    dz = -sink - min(v.co.z for v in ob.data.vertices)
    for v in ob.data.vertices: v.co.z += dz
    return ob

def _arc(B, M, T, t):
    """Punkt auf der Parabel durch B (t=0), M (t=0.5) und T (t=1)."""
    C = 2 * M - (B + T) / 2
    return B * (1 - t) ** 2 + C * (2 * t * (1 - t)) + T * t ** 2

# Fiederpaare eines Wedels: (Beginn, Ende auf der Mittelrippe, Breite relativ). Jedes Paar beginnt schmal im breiten
# Ende des vorigen: so entsteht ein durchgehendes Blatt mit Saegezahn-Rand, am Ansatz schmal (Stiel), spitz am Ende.
PINNAE = ((0.00, 0.42, 0.62), (0.145, 0.565, 1.00), (0.29, 0.71, 0.95), (0.435, 0.855, 0.74), (0.58, 1.00, 0.46))

def _frond(mb, yaw, length, width, a, b, c, e, mat, under="PAL_PinNeedleLite", inner="PAL_PinNeedle", sweep=0.78, pinnae=None, foot=0.02):
    """Gefiederter Farnwedel (4 Dreiecke je Fiederpaar) entlang einer gebogenen Mittelrippe, zur Spitze hin schmaler.
    Jedes Paar ist ein flaches, geschlossenes Tetraeder: Rippe oben, die zwei Fiederspitzen stehen seitlich ab, zeigen
    nach vorn und haengen etwas. Oberseite `mat` (das erste Paar am Ansatz `inner`, dunkler: die Rosette ist innen
    dunkel), Unterseite `under`: so ist der Wedel von beiden Seiten da.
    a/b = Lage der Wedelmitte (aussen/hoch), c/e = Lage der Spitze, je in Wedellaengen. foot = Abstand des Ansatzes von der Mitte."""
    d = Vector((math.cos(yaw), math.sin(yaw), 0)); s = Vector((-d.y, d.x, 0)); L = length
    B = d * foot - UP * 0.01; M = d * (a * L) + UP * (b * L); T = d * (c * L) + UP * (e * L)
    prev = None
    for t0, t1, wf in (pinnae or PINNAE):
        p0 = _arc(B, M, T, t0); p1 = _arc(B, M, T, t1)
        if prev:                                                   # Ansatz 4 mm unter der Rippe des vorigen Paars: das neue
            q0, q1, qt0, qt1, qn = prev                            # Paar kommt unter dessen Flaeche hervor, nichts sticht durch
            p0 = q0.lerp(q1, (t0 - qt0) / (qt1 - qt0)) - qn * 0.004
        n = (p1 - p0).cross(s).normalized()                        # Oberseite des Wedels (bei steilen Wedeln zur Mitte hin)
        pm = p0.lerp(p1, sweep); w = width / 2 * wf; hang = n * (0.12 * w); top = mat if prev else inner
        _island(mb, [p0, p1, pm - s * w - hang, pm + s * w - hang],
                [((0, 1, 2), top), ((0, 3, 1), top), ((0, 2, 3), under), ((1, 3, 2), under)])
        prev = (p0, p1, t0, t1, n)

# --- Bodenbewuchs ----------------------------------------------------------------------------
# Kurzer Wedel (4 Fiederpaare, 16 Dreiecke) fuer die zweite Reihe einer Rosette
PINNAE_SHORT = ((0.00, 0.50, 0.66), (0.20, 0.70, 1.00), (0.42, 0.88, 0.80), (0.62, 1.00, 0.48))
# Schlanker Wedel fuer SM_Env_FernB: das erste Paar ist nur ein Stiel (16 % Breite), die Fiedern beginnen erst bei einem
# Sechstel der Laenge. Vorher war der Trichter am Ansatz breit und dunkel und wirkte in der Mitte klobig (Durchsicht 22.12.2026).
PINNAE_SLIM = ((0.00, 0.30, 0.16), (0.16, 0.50, 0.80), (0.33, 0.68, 1.00), (0.50, 0.85, 0.74), (0.66, 1.00, 0.42))

def fern(name="SM_Env_FernA", seed=21, upright=False):
    """Farn als volle Rosette aus 9 gefiederten Wedeln in zwei Reihen (168 Dreiecke): 6 lange, gebogene Wedel verschiedener
    Laenge mit Saegezahn-Rand, deren Spitzen haengen, und 3 kurze dazwischen, die die Mitte fuellen (vorher sah man bei 6
    Wedeln von oben auf den kahlen Boden). Oberseiten Farngruen, am Ansatz dunkel, Unterseiten eine Stufe dunkler.
    A flach und breit (ca. 0.5 m hoch): aussen liegende Wedel, innen drei steile junge.
    B hoeher und aufrecht (ca. 0.8 m): aussen der Trichter aus schlanken Wedeln (PINNAE_SLIM, unten nur Stiel, Ansatz 5 cm
    neben der Mitte: die Mitte bleibt offen), darunter drei flach abstehende alte Wedel."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 6; y0 = rng.uniform(0, math.tau)
    for i in range(n):
        yaw = y0 + i / n * math.tau + rng.uniform(-0.2, 0.2); k = (1.0, 0.8)[i % 2] * rng.uniform(0.94, 1.06)
        if upright:
            L = 1.02 * k                                                    # Trichter: steil nach aussen, oben leicht ueberhaengend;
            _frond(mb, yaw, L, L * 0.21, rng.uniform(0.29, 0.35), rng.uniform(0.52, 0.60), rng.uniform(0.68, 0.80), rng.uniform(0.66, 0.76), "PAL_Fern",
                   pinnae=PINNAE_SLIM, foot=0.05)                           # schlank, unten nur Stiel: die Mitte bleibt offen
        else:
            L = 0.80 * k
            _frond(mb, yaw, L, L * 0.30, rng.uniform(0.40, 0.46), rng.uniform(0.44, 0.56), rng.uniform(0.90, 1.0), rng.uniform(0.05, 0.18), "PAL_Fern")
    for i in range(3):                                                      # zweite Reihe, auf Luecke zur ersten
        yaw = y0 + (i * 2 + 0.5) / n * math.tau + rng.uniform(-0.25, 0.25)
        if upright:
            L = 0.62 * rng.uniform(0.9, 1.1)                                # alte Wedel: flach, Spitze fast am Boden
            _frond(mb, yaw, L, L * 0.28, rng.uniform(0.42, 0.48), rng.uniform(0.34, 0.42), rng.uniform(0.92, 1.0), rng.uniform(0.04, 0.10), "PAL_Fern",
                   pinnae=PINNAE_SHORT, foot=0.06)
        else:
            L = 0.58 * rng.uniform(0.9, 1.1)                                # junge Wedel: steil, hell
            _frond(mb, yaw, L, L * 0.30, rng.uniform(0.20, 0.26), rng.uniform(0.50, 0.58), rng.uniform(0.52, 0.64), rng.uniform(0.74, 0.86), "PAL_Fern",
                   under="PAL_PinNeedleLite", inner="PAL_Fern", pinnae=PINNAE_SHORT)
    return mb.build_object(name)

# --- Blueten ---------------------------------------------------------------------------------
def _frame(normal):
    """Achsen einer Bluete: n = Blickrichtung der Bluete, u und v spannen den Bluetenteller auf."""
    n = Vector(normal).normalized(); u = n.cross(UP)
    u = u.normalized() if u.length > 1e-4 else Vector((1, 0, 0))
    return n, u, u.cross(n)

def _bloom(mb, c, r, petals, mat, eye_mat, normal=UP, cup=0.2, notch=0.45, wide=0.0, yaw=0.0, depth=0.4, eye=0.3, eye_h=0.25,
           under=None, rng=None):
    """Bluete mit einzelnen Blaettern statt eines Plaettchens. Mitte c, Radius r, Blickrichtung normal. Jedes Blatt ist
    dachfoermig gefaltet (First von der Mitte zur Blattspitze, die Raender fallen zur Kerbe zwischen zwei Blaettern ab) und um
    cup * r angehoben: cup > 0 = Schale, cup < 0 = haengend. wide = 0: spitzes Blatt (2 Dreiecke); wide > 0: breites Blatt mit
    zwei Ecken (3 Dreiecke, Mohn). notch = Radius der Kerbe in r. Die Unterseite laeuft im Kelch (depth * r unter der Mitte)
    zusammen: eine geschlossene Insel. Dazu die Mitte als kleine Doppelpyramide (eye = Radius in r, eye_h = Hoehe in r)."""
    c = Vector(c); n, u, v = _frame(normal); step = math.tau / petals; under = under or mat
    def P(a, rr, h): return c + (u * math.cos(a) + v * math.sin(a)) * (rr * r) + n * (h * r)
    verts = [c.copy(), c - n * (depth * r)]; rim = []
    for k in range(petals):
        a = yaw + k * step; j = rng.uniform(0.88, 1.10) if rng else 1.0
        tips = [P(a, j, cup * j)] if wide <= 0 else [P(a - wide * step / 2, j, cup * j), P(a + wide * step / 2, j, cup * j)]
        for t in tips: rim.append(len(verts)); verts.append(t)
        rim.append(len(verts)); verts.append(P(a + step / 2, notch, cup * notch * 0.45))
    faces = []; m = len(rim)
    for i in range(m):
        a, b = rim[i], rim[(i + 1) % m]
        faces.append(((0, a, b), mat)); faces.append(((1, b, a), under))
    _island(mb, verts, faces)
    if eye_mat is None: return
    e = 4; ring = [P(yaw + (i + 0.5) * math.tau / e, eye, max(cup, 0.0) * eye + 0.04) for i in range(e)]
    _island(mb, [c + n * (eye_h * r), c - n * (depth * 0.5 * r)] + ring,
            [((0, 2 + i, 2 + (i + 1) % e), eye_mat) for i in range(e)] + [((1, 2 + (i + 1) % e, 2 + i), eye_mat) for i in range(e)])

def _leaf(mb, base, d, L, w, mat, arch=0.32, tip_z=0.10):
    """Grundblatt (4 Dreiecke): Ansatz am Boden, breiteste Stelle bei 45 % und um arch * L angehoben, Spitze haengt."""
    base = Vector(base); s = Vector((-d.y, d.x, 0)); mid = base + d * (L * 0.45) + UP * (arch * L); tip = base + d * L + UP * (tip_z * L)
    _polys(mb, [base, mid - s * (w / 2), mid + s * (w / 2), tip], [(0, 1, 2), (1, 3, 2), (0, 3, 1), (0, 2, 3)], mat)

# Bluetenarten: Margerite (weiss, gelbe Mitte), Hahnenfuss (gelb), Mohn (rot, dunkle Mitte), Storchschnabel (violett, gelbe Mitte)
BLOOMS = {
    "daisy": dict(petals=6, mat="PAL_FlowerWhite", eye_mat="PAL_FlowerYellow", cup=0.10, notch=0.40, wide=0.0, depth=0.30, eye=0.36, eye_h=0.30),
    "butter": dict(petals=5, mat="PAL_FlowerYellow", eye_mat=None, cup=0.42, notch=0.52, wide=0.30, depth=0.45),
    "poppy": dict(petals=4, mat="PAL_SignalRed", eye_mat="PAL_WoodCharred", cup=0.50, notch=0.66, wide=0.55, depth=0.45, eye=0.27, eye_h=0.30),
    "violet": dict(petals=5, mat="PAL_FlowerViolet", eye_mat="PAL_FlowerYellow", cup=0.30, notch=0.50, wide=0.30, depth=0.50, eye=0.25, eye_h=0.34),
}

def flower_group(mb, rng, kinds, spread, heights, head_r, leaves=4, stem="PAL_Leaf", stem_r=0.012):
    """Blumengruppe: je Eintrag in kinds ein Staengel (Dreikant, 4 Dreiecke) mit einer Bluete aus BLOOMS, die erste steht in
    der Mitte und ist die hoechste, die uebrigen stehen im Kreis mit Radius spread und neigen sich nach aussen; jede Bluete
    schaut schraeg nach oben in eine andere Richtung. Am Fuss eine Blattrosette aus `leaves` Grundblaettern."""
    n = len(kinds); y0 = rng.uniform(0, math.tau)
    for i, kind in enumerate(kinds):
        a = y0 + i / n * math.tau + rng.uniform(-0.3, 0.3); d = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-d.y, d.x, 0))
        foot = d * (spread * (0.12 if i == 0 else rng.uniform(0.55, 1.0))) - UP * 0.006
        h = heights[1] * rng.uniform(0.94, 1.0) if i == 0 else rng.uniform(heights[0], heights[0] + (heights[1] - heights[0]) * 0.75)
        top = foot + d * (h * rng.uniform(0.06, 0.24)) + UP * h
        nrm = (UP + d * rng.uniform(0.2, 0.6) + s * rng.uniform(-0.25, 0.25)).normalized()
        B = BLOOMS[kind]; r = head_r * rng.uniform(0.86, 1.12)
        _stick(mb, foot, top - nrm * (B["depth"] * r * 0.6), stem_r, 0.0, stem, segs=3, roll=rng.uniform(0, 2.0))
        _bloom(mb, top, r, normal=nrm, yaw=rng.uniform(0, math.tau), rng=rng, **B)
    for i in range(leaves):
        a = y0 + 0.5 + i / leaves * math.tau + rng.uniform(-0.3, 0.3); d = Vector((math.cos(a), math.sin(a), 0))
        L = spread * rng.uniform(1.0, 1.45)
        _leaf(mb, d * 0.012 - UP * 0.006, d, L, L * rng.uniform(0.42, 0.55), "PAL_Leaf", arch=rng.uniform(0.25, 0.4))

def flower_patch(name="SM_Env_FlowerPatchA", seed=31, kinds=("daisy", "daisy", "daisy")):
    """Kleines Wiesenblumen-Bueschel (ca. 0.3 m hoch, 0.35 m breit): 3 bis 4 Staengel mit richtigen Blueten (einzelne, leicht
    gewoelbte Blaetter und farbige Mitte, siehe _bloom) und eine Blattrosette am Fuss. Vorher: umgekehrte Pyramiden, die im
    Spiel wie weisse Papier-Rauten aussahen (Durchsicht 22.12.2026)."""
    rng = random.Random(seed); mb = MeshBuilder()
    flower_group(mb, rng, kinds, spread=0.11, heights=(0.19, 0.31), head_r=0.05, leaves=3)
    return mb.build_object(name)

def _shroom(mb, rng, x, y, h, cr, cap_mat, n=5):
    """Ein Pilz (14 Dreiecke): Hut = flacher Fuenfkant-Kegel mit eingezogener, heller Unterseite, Stiel als Dreikant."""
    lean = Vector((rng.uniform(-0.02, 0.02), rng.uniform(-0.02, 0.02), 0)); foot = Vector((x, y, -0.004)); top = Vector((x, y, h)) + lean
    ch = cr * 0.5; yaw = rng.uniform(0, math.tau); tx, ty = rng.uniform(-0.3, 0.3), rng.uniform(-0.3, 0.3)
    rim = [top + Vector((math.cos(yaw + k / n * math.tau) * cr, math.sin(yaw + k / n * math.tau) * cr, 0)) * rng.uniform(0.9, 1.08) for k in range(n)]
    rim = [p + UP * (-ch + tx * (p.x - top.x) + ty * (p.y - top.y)) for p in rim]
    under = top - UP * (ch * 0.62)
    _island(mb, [top, under] + rim, [((0, 2 + k, 2 + (k + 1) % n), cap_mat) for k in range(n)] +
            [((1, 2 + (k + 1) % n, 2 + k), "PAL_CrateStencil") for k in range(n)])
    _stick(mb, foot, top - UP * (ch * 0.3), cr * 0.34, 0.0, "PAL_CrateStencil", segs=3, roll=rng.uniform(0, math.tau))

def mushrooms(name="SM_Env_MushroomsA", seed=41, cap_mat="PAL_MushroomCap"):
    """Pilzgruppe: 4 ungleich grosse Pilze (je 14 Dreiecke). Hut = flacher Fuenfkant-Kegel mit eingezogener, heller
    Unterseite (Lamellen), jeder Hut anders geneigt; Stiel als Dreikant, der im Hut endet. Groesster ca. 0.17 m."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 5
    for x, y, h, cr in ((0.0, 0.0, 0.165, 0.088), (0.125, 0.045, 0.105, 0.062), (-0.085, 0.10, 0.075, 0.05), (0.035, -0.115, 0.05, 0.042)):
        _shroom(mb, rng, x, y, h, cr, cap_mat, n)
    return mb.build_object(name)

# --- Totholz ---------------------------------------------------------------------------------
def _ring(c, ax_u, ax_v, n, r, phase=0.0, rng=None, jit=0.0):
    """n Punkte auf einem Kreis um c in der Ebene (ax_u, ax_v); r = Zahl oder Funktion des Winkels."""
    out = []
    for k in range(n):
        a = phase + k / n * math.tau; rr = (r(a) if callable(r) else r) * (1 + (rng.uniform(-jit, jit) if rng else 0.0))
        out.append(Vector(c) + ax_u * (math.cos(a) * rr) + ax_v * (math.sin(a) * rr))
    return out

def _loft(rings, band_mats, skip=()):
    """Mantel ueber Ringe gleicher Eckenzahl -> (Punkte, Flaechen [(Indizes, Material)]); skip = {(Band, Feld)} bleibt offen."""
    n = len(rings[0]); verts = [v for r in rings for v in r]; faces = []
    for j in range(len(rings) - 1):
        for k in range(n):
            if (j, k) in skip: continue
            a, b = j * n + k, j * n + (k + 1) % n
            faces.append(((a, b, b + n, a + n), band_mats[j]))
    return verts, faces

X_, Y_ = Vector((1, 0, 0)), Vector((0, 1, 0))

def _moss_drape(mb, cols, top_normal, mat="PAL_Moss", lift=0.022, edge=0.007, core=0.07):
    """Moospolster, das ueber eine Kante laeuft: cols = je Spalte (Punkt auf der Oberseite, Punkt auf der Kante, Punkt auf halber
    Hoehe der Flanke, unterer Rand, Aussennormale der Flanke), alle auf der Oberflaeche des Traegers. Die Haut liegt am Rand nur
    `edge` ueber der Oberflaeche und in der Mitte `lift`; nach innen schliesst ein Faecher zu einem Punkt im Traeger (unsichtbar).
    Eine geschlossene Insel, 6 m + 2 (m + 3) Dreiecke bei m + 1 Spalten."""
    m = len(cols) - 1; grid = []; mean = Vector(); mn = Vector()
    for i, (A, B, D, C, Ns) in enumerate(cols):
        l = edge if i in (0, m) else lift; rim = (top_normal + Ns).normalized()
        grid += [A + top_normal * edge, B + rim * l, D + Ns * l, C + Ns * edge]; mean += (A + B + D + C) / 4; mn += Ns
    centre = mean / (m + 1) - (top_normal + mn.normalized()).normalized() * core; ci = len(grid)
    faces = [((i * 4 + r, i * 4 + r + 1, (i + 1) * 4 + r + 1, (i + 1) * 4 + r), mat) for i in range(m) for r in range(3)]
    loop = [i * 4 for i in range(m + 1)] + [m * 4 + r for r in (1, 2, 3)] + [i * 4 + 3 for i in range(m - 1, -1, -1)] + [2, 1]
    faces += [((loop[q], ci, loop[(q + 1) % len(loop)]), mat) for q in range(len(loop))]
    _island(mb, grid + [centre], faces)

ROOT_SINK = 0.055   # m: so tief tauchen Wurzelanlauf und Stammfuss von Strunk und Eiche unter den Pivot (Pivot-Pruefung erlaubt 0.07)

def _root_flare(mb, rng, a, r_in, h_in, r_foot, reach, w, h_knee, mat="PAL_Bark", sink=ROOT_SINK):
    """Kraeftiger, kurzer Wurzelanlauf (14 Dreiecke, eine geschlossene Insel) in Richtung a: Querschnitt ein Trapez (schmaler,
    flacher Ruecken oben, schraege Flanken, breiter Fuss `sink` unter dem Boden), so wirkt die Wurzel rund und massig statt
    wie ein Keil. Beginnt im Stamm (r_in, Ruecken auf h_in, tritt also erst weiter oben aus der Rinde), faellt bis zum Knie
    bei r_foot + reach * 0.5 auf h_knee und taucht danach steil ab: die Nase liegt reach * 1.05 ueber den
    Stammfuss r_foot hinaus unter dem Boden, man sieht nie ein spitzes Ende auf dem Boden (D5). w = halbe Fussbreite."""
    d = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-d.y, d.x, 0)); bend = rng.uniform(-0.25, 0.25) * w
    rk = r_foot + reach * rng.uniform(0.45, 0.55); w1 = w * rng.uniform(0.80, 0.90)
    def sec(r, h, hw, lat):
        c = d * r + s * lat
        return [c - s * hw - UP * sink, c - s * (hw * 0.5) + UP * h, c + s * (hw * 0.5) + UP * h, c + s * hw - UP * sink]
    v = sec(r_in, h_in, w, 0.0) + sec(rk, h_knee, w1, bend) + [d * (r_foot + reach * 1.05) + s * (bend * 2.0) - UP * sink]
    f = [(0, 1, 2, 3), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0), (4, 8, 5), (5, 8, 6), (6, 8, 7), (7, 8, 4)]
    _island(mb, v, [(q, mat) for q in f])

def stump(name="SM_Env_StumpA", seed=51):
    """Baumstrunk ca. 0.55 m: Rindenmantel mit Wurzelanlauf, fuenf kraeftige, kurze Wurzelanlaeufe (_root_flare), die aus der
    Rinde treten und steil in den Boden tauchen, schraege Saegeflaeche mit Rindenrand, hellem Splint und dunklerem Kern, an
    der hohen Kante die stehen gebliebene Bruchleiste. Moos laeuft an zwei Stellen von der Saegeflaeche ueber die Kante (_moss_drape)."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 9; ph = rng.uniform(0, math.tau)
    hd = Vector((0.25, 0.97, 0)).normalized()                                  # Richtung der hohen Kante (Bruchleiste)
    cut = lambda p: Vector((p.x, p.y, 0.46 + 0.16 * p.dot(hd)))                # schraege Saegeflaeche
    rings = [_ring((0, 0, -ROOT_SINK), X_, Y_, n, 0.40, ph, rng, 0.10), _ring((0, 0, 0.13), X_, Y_, n, 0.345, ph, rng, 0.05),
             _ring((0, 0, 0.30), X_, Y_, n, 0.31, ph, rng, 0.04)]
    top = _ring((0, 0, 0), X_, Y_, n, 0.295, ph, rng, 0.04)
    rings += [[cut(p) for p in top]] + [[cut(p * f) for p in top] for f in (0.88, 0.66, 0.46, 0.24)]   # Jahresringe: hell/dunkel im Wechsel
    verts, faces = _loft(rings, ["PAL_Bark", "PAL_Bark", "PAL_Bark", "PAL_Bark", "PAL_Rope", "PAL_WoodFresh", "PAL_Rope"])
    faces += [(list(range(n))[::-1], "PAL_Bark"), (list(range(7 * n, 8 * n)), "PAL_WoodFresh")]
    _island(mb, verts, faces)
    # Moos: zwei duenne Polster, die von der Saegeflaeche ueber die Kante die Rinde hinunterlaufen (in die Oberflaeche eingelassen,
    # Rand fast buendig; vorher sassen drei kantige Kissen wie aufgeklebt auf der Rinde).
    mrng = random.Random(seed + 7); Nt = Vector((-0.16 * hd.x, -0.16 * hd.y, 1)).normalized()
    near = lambda deg: min(range(n), key=lambda k: abs((math.atan2(top[k].y, top[k].x) - math.radians(deg) + math.pi) % math.tau - math.pi))
    for k0, m, deep in ((near(-95), 3, (0.30, 1.0, 0.55, 0.22)), (near(120), 2, (0.25, 0.80, 0.35))):
        cols = []
        for i in range(m + 1):
            k = (k0 + i) % n; B = rings[3][k]; low = rings[2][k]; d = deep[i] * mrng.uniform(0.9, 1.05)
            cols.append((cut(top[k] * mrng.uniform(0.62, 0.88)), B, B.lerp(low, d * 0.5), B.lerp(low, d), Vector((B.x, B.y, 0)).normalized()))
        _moss_drape(mb, cols, Nt)
    for i, da in enumerate((-0.42, -0.12, 0.2, 0.46)):                         # Bruchleiste: Splitter verschiedener Hoehe
        a = math.atan2(hd.y, hd.x) + da; d = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-d.y, d.x, 0))
        c = d * 0.205; hh = (0.05, 0.115, 0.075, 0.04)[i]
        pts = [cut(c - s * 0.06 - d * 0.03), cut(c + s * 0.06 - d * 0.03), cut(c + d * 0.045)]
        _polys(mb, [p - UP * 0.012 for p in pts] + [cut(c + d * 0.02 + s * rng.uniform(-0.03, 0.03)) + UP * hh],
               [(0, 1, 3), (1, 2, 3), (2, 0, 3), (0, 2, 1)], "PAL_WoodFresh")
    for a, reach, w in STUMP_ROOTS:                                            # Wurzelanlaeufe: treten bei etwa 0.25 m aus der Rinde
        _root_flare(mb, rng, a + rng.uniform(-0.12, 0.12), 0.20, rng.uniform(0.32, 0.38), 0.38, reach, w, rng.uniform(0.14, 0.18))
    return mb.build_object(name)

# Wurzelanlaeufe des Strunks: (Richtung rad, Reichweite ueber den Stammfuss hinaus m, halbe Fussbreite m)
STUMP_ROOTS = ((1.48, 0.26, 0.13), (4.63, 0.28, 0.14), (0.17, 0.23, 0.12), (2.62, 0.20, 0.12), (3.76, 0.22, 0.12))

def log(name="SM_Env_LogA", seed=61, length=3.0):
    """Liegender Stamm entlang X, ca. 3 m, liegt auf einer Mantelflaeche: dickes Ende schraeg gesaegt (Rindenrand, heller
    Splint, Kern), duennes Ende gesplittert abgebrochen, vier Aststummel mit heller Bruchflaeche, eine abgeplatzte,
    vertiefte Rindenstelle (graues Holz) und zwei Moosstreifen obenauf. Unterkante -0.03 m (ruht sicher auf dem Boden)."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 8; r0, r1 = 0.23, 0.17; hl = length / 2; ph = math.tau / 16
    ts = (0.0, 0.22, 0.46, 0.64, 1.0); rad = lambda t: r0 + (r1 - r0) * t
    cen = lambda t: Vector((-hl + length * t, (0.0, 0.025, -0.02, -0.015, 0.02)[min(range(5), key=lambda i: abs(ts[i] - t))], rad(t)))
    rings = [_ring(cen(t), Y_, UP, n, rad(t), ph, rng, 0.035) for t in ts]
    for p in rings[0]: p.x += (p.z - r0) * 0.22                               # schraeger Saegeschnitt am dicken Ende
    for k, p in enumerate(rings[-1]): p.x += rng.uniform(0.04, 0.13) if k % 2 else -rng.uniform(0.02, 0.10)   # Splitterkranz
    c0 = sum(rings[0], Vector()) / n; e1 = [c0 + (p - c0) * 0.86 for p in rings[0]]; e2 = [c0 + (p - c0) * 0.40 for p in rings[0]]
    pj, pk = 2, (0, 1)                                                         # abgeplatzte Rinde: Band 2, Felder 0 und 1 (vorn oben)
    verts, faces = _loft([e2, e1] + rings, ["PAL_Rope", "PAL_Bark"] + ["PAL_Bark"] * 4, skip={(pj + 2, k) for k in pk})
    faces.append((list(range(n))[::-1], "PAL_WoodFresh"))
    core = len(verts); verts.append(cen(1.0) - X_ * 0.10)                      # hohles Bruchende
    faces += [((6 * n + k, 6 * n + (k + 1) % n, core), "PAL_WoodFresh") for k in range(n)]
    A, B = rings[pj], rings[pj + 1]; loop = [A[0], A[1], A[2], B[2], B[1], B[0]]; li = [(pj + 2) * n + k for k in (0, 1, 2)] + [(pj + 3) * n + k for k in (2, 1, 0)]
    pc = sum(loop, Vector()) / 6; axis_pt = Vector((pc.x, cen(0.55).y, cen(0.55).z)); inw = (axis_pt - pc).normalized()
    i0 = len(verts); verts += [p + (pc - p) * 0.2 + inw * 0.022 for p in loop]
    faces += [((li[k], li[(k + 1) % 6], i0 + (k + 1) % 6, i0 + k), "PAL_Bark") for k in range(6)]
    faces += [((i0, i0 + 1, i0 + 4, i0 + 5), "PAL_WoodWeathered"), ((i0 + 1, i0 + 2, i0 + 3, i0 + 4), "PAL_WoodWeathered")]
    _island(mb, verts, faces)
    for t, ang, ln, rs in ((0.30, 68, 0.20, 0.058), (0.55, 128, 0.15, 0.05), (0.80, 42, 0.27, 0.05), (0.14, 150, 0.10, 0.065)):   # Aststummel
        c = cen(t); a = math.radians(ang); r = rad(t)
        d = (Vector((0, math.cos(a), math.sin(a))) + X_ * rng.uniform(0.2, 0.45)).normalized()
        u = d.cross(UP).normalized(); v = d.cross(u); end = c + d * (r + ln) + u * 0.0
        sv, sf = _loft([_ring(c, u, v, 5, rs * 1.45, 0.6), _ring(end, u, v + d * rng.uniform(-0.6, 0.6), 5, rs * 0.8, 0.6)], ["PAL_Bark"])
        _island(mb, sv, sf + [((0, 1, 2, 3, 4)[::-1], "PAL_Bark"), ((5, 6, 7, 8, 9), "PAL_WoodWeathered")])
    for j, k0, f0, f1 in ((0, 1, 0.12, 0.95), (3, 1, 0.20, 0.62)):               # Moosstreifen ueber der oberen Mantelflaeche
        A, B = rings[j], rings[j + 1]; rows = []
        for f, lift, wide in ((f0, 0.012, 0.25), ((f0 + f1) / 2, 0.034, 0.5), (f1, 0.012, 0.3)):
            q = [A[(k0 + i) % n].lerp(B[(k0 + i) % n], f) for i in (-1, 0, 1, 2)]; ax = cen(ts[j] + (ts[j + 1] - ts[j]) * f)
            cross = [q[1].lerp(q[0], wide), q[1], q[2], q[2].lerp(q[3], wide * rng.uniform(0.6, 1.3))]
            out = [Vector((0, p.y - ax.y, p.z - ax.z)).normalized() for p in cross]
            rows.append(([p + o * (lift * (1.0 if 0 < i < 3 else 0.45)) for i, (p, o) in enumerate(zip(cross, out))],
                         [p - o * 0.03 for p, o in zip(cross, out)]))
        mv = [p for top, _ in rows for p in top] + [p for _, bot in rows for p in bot]; mf = []; R, C = 3, 4; bo = R * C
        for r in range(R - 1):
            for c in range(C - 1):
                a = r * C + c; mf.append(((a, a + 1, a + C + 1, a + C), "PAL_Moss")); mf.append(((bo + a, bo + a + C, bo + a + C + 1, bo + a + 1), "PAL_Moss"))
        rim = [c for c in range(C)] + [r * C + C - 1 for r in range(1, R)] + [(R - 1) * C + c for c in range(C - 2, -1, -1)] + [r * C for r in range(R - 2, 0, -1)]
        for i in range(len(rim)):
            a, b = rim[i], rim[(i + 1) % len(rim)]; mf.append(((a, b, bo + b, bo + a), "PAL_Moss"))
        _island(mb, mv, mf)
    return _settle(mb.build_object(name), sink=0.03)

def snag(name="SM_Env_SnagA", seed=71, height=8.0):
    """Toter, kahler Baum ca. 8 m: Stamm aus einem Stueck, in den unteren 3 m senkrecht auf dem Pivot, darueber leicht
    geknickt; am Fuss ein Rest Rinde mit ausgefranster, abgesetzter Kante, darueber graues Holz; oben gesplittert
    abgebrochen (ein langer Span), vier Aststummel, der laengste mit Gabel."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 7; ph = rng.uniform(0, math.tau); k_ = height / 8.0
    axis = [(0, 0, -0.03), (0, 0, 3.0 * k_), (0.22 * k_, 0.06 * k_, 5.6 * k_), (0.34 * k_, 0.16 * k_, 7.1 * k_)]
    at = lambda z: _axis(axis, z)
    rings = [_ring(at(-0.03), X_, Y_, n, 0.44, ph, rng, 0.14), _ring(at(0.5), X_, Y_, n, 0.31, ph, rng, 0.04)]
    edge = [1.3 + rng.uniform(-0.45, 0.5) for _ in range(n)]                    # ausgefranste Rindenkante
    for r in (0.295, 0.262):
        rings.append([p + UP * edge[k] for k, p in enumerate(_ring((0, 0, 0), X_, Y_, n, r, ph))])
    rings += [_ring(at(3.0 * k_), X_, Y_, n, 0.245, ph, rng, 0.03), _ring(at(5.6 * k_), X_, Y_, n, 0.20, ph, rng, 0.03)]
    crown = _ring(at(7.1 * k_), X_, Y_, n, 0.165, ph, rng, 0.05); spike = (0.0, 0.30, -0.12, 0.9, 0.5, -0.2, 0.12)
    rings.append([p + UP * (spike[k] * k_) + (at(7.1 * k_) - p) * (0.3 if spike[k] > 0.4 else 0.0) for k, p in enumerate(crown)])
    W = "PAL_WoodWeathered"; verts, faces = _loft(rings, ["PAL_Bark", "PAL_Bark", "PAL_Bark", W, W, W])
    core = len(verts); verts.append(at(7.1 * k_) - UP * 0.35); faces.append((list(range(n))[::-1], "PAL_Bark"))
    faces += [((6 * n + k, 6 * n + (k + 1) % n, core), "PAL_WoodDark") for k in range(n)]
    _island(mb, verts, faces)
    stubs = ((3.5, 195, 1.15, 28), (4.5, 20, 1.1, 35), (5.5, 290, 0.95, 22), (6.4, 110, 0.85, 42))
    for i, (z, yaw, ln, pitch) in enumerate(stubs):
        c = at(z * k_); y = math.radians(yaw); p = math.radians(pitch)
        d = Vector((math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p))); tip = c + d * (ln * k_)
        _stick(mb, c, tip, 0.10, 0.04, W, segs=4, roll=rng.uniform(0, 1.5))
        if i == 0:                                                         # Gabel am laengsten Ast
            f = c + d * (ln * 0.55); y2 = y + 0.9
            _stick(mb, f, f + Vector((math.cos(y2) * 0.5, math.sin(y2) * 0.5, 0.42)), 0.04, 0.0, W, segs=3)
    return mb.build_object(name)

# --- Baeume ----------------------------------------------------------------------------------
# Birke: Stammachse und Ringe (z, Radius), dunkle Rindenbaender (z von, z bis), Laubetagen (z, Abstand von der Achse, Anzahl,
# Radius der Schollen, Lage 0 = unten ... 2 = Kuppe).
BIRCH_AXIS = ((0, 0, -0.03), (0.03, -0.02, 1.7), (0.15, 0.04, 3.5), (0.07, 0.12, 5.1), (0.16, 0.10, 6.5))
BIRCH_RINGS = ((-0.03, 0.155), (0.45, 0.125), (1.7, 0.105), (3.5, 0.078), (5.1, 0.045))
BIRCH_BANDS = ((-0.03, 0.34), (0.86, 0.93), (1.30, 1.35), (2.05, 2.13), (2.72, 2.77), (3.9, 3.96))
BIRCH_TIERS = ((3.70, 0.98, 4, 0.80, 0), (4.70, 0.88, 4, 0.80, 1), (5.62, 0.55, 3, 0.70, 1), (6.70, 0.0, 1, 0.66, 2))

def birch(name="SM_Env_BirchA", seed=81):
    """Junge Birke ca. 6.8 m als heller Akzent: schlanker, leicht geschwungener heller Stamm aus einem Stueck mit dunklem
    Fuss und dunklen Rindenbaendern (liegen 6 mm auf der Stammflaeche), vier duenne, steil ansteigende Aeste. Lockere Krone aus
    12 kantigen Laubschollen (leaf_pad) in vier Etagen, von Etage zu Etage versetzt, nach aussen geneigt, oben helles
    Birkengruen, unten Laubgruen; dazwischen bleibt Luft und man sieht Stamm und Aeste. An den unteren Schollen haengen
    Zweigspitzen herab (Haengebirke)."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 5; ph = rng.uniform(0, math.tau); at = lambda z: _axis(BIRCH_AXIS, z)
    rings = [_ring(at(z), X_, Y_, n, r, ph, rng, 0.04 if i else 0.10) for i, (z, r) in enumerate(BIRCH_RINGS)]
    verts, faces = _loft(rings, ["PAL_BirchBark"] * (len(rings) - 1))
    tip = len(verts); verts.append(at(6.5)); k0 = (len(rings) - 1) * n
    faces += [(list(range(n))[::-1], "PAL_BirchBark")] + [((k0 + k, k0 + (k + 1) % n, tip), "PAL_BirchBark") for k in range(n)]
    _island(mb, verts, faces)
    def cut(z):                                                            # Stammquerschnitt in Hoehe z, 6 mm nach aussen gesetzt
        j = max(i for i, (rz, _) in enumerate(BIRCH_RINGS[:-1]) if rz <= z + 1e-6); f = (z - BIRCH_RINGS[j][0]) / (BIRCH_RINGS[j + 1][0] - BIRCH_RINGS[j][0])
        c = at(z); out = []
        for pa, pb in zip(rings[j], rings[j + 1]):
            q = pa.lerp(pb, f); o = Vector((q.x - c.x, q.y - c.y, 0)).normalized(); out.append(q + o * 0.006)
        return out
    for i, (za, zb) in enumerate(BIRCH_BANDS):                              # Rindenbaender: schief, ungleich breit
        A, B = cut(za), cut(zb); sl = rng.uniform(-0.03, 0.03)
        if i: A = [q + UP * (sl * math.cos(k * math.tau / n)) for k, q in enumerate(A)]; B = [q + UP * (sl * math.cos(k * math.tau / n)) for k, q in enumerate(B)]
        else: B = [q + UP * rng.uniform(-0.08, 0.14) for q in B]              # Fuss: ausgefranste Oberkante
        bv, bf = _loft([A, B], ["PAL_WoodCharred"])
        _island(mb, bv, bf + [(list(range(n))[::-1], "PAL_WoodCharred"), (list(range(n, 2 * n)), "PAL_WoodCharred")])
    shade = (("PAL_Leaf", "PAL_Leaf", "PAL_LeafBirch"), ("PAL_Leaf", "PAL_LeafBirch", "PAL_LeafBirch"), ("PAL_Leaf", "PAL_LeafBirch", "PAL_LeafBirch"))
    yaw = rng.uniform(0, math.tau); pads = []
    for z, off, cnt, R, layer in BIRCH_TIERS:
        yaw += math.pi / max(cnt, 1) + rng.uniform(-0.25, 0.25)
        for k in range(cnt):
            a = yaw + k * math.tau / cnt + rng.uniform(-0.2, 0.2); o = off * rng.uniform(0.85, 1.12); r = R * rng.uniform(0.9, 1.1)
            c = at(z) + Vector((math.cos(a) * o, math.sin(a) * o, rng.uniform(-0.22, 0.22) if cnt > 1 else 0.0))
            leaf_pad(mb, rng, c, r, n=6, plateau=True, up=rng.uniform(0.34, 0.42), down=rng.uniform(0.40, 0.50), droop=rng.uniform(0.26, 0.36),
                     tilt=(a, 0.30 * min(o / 0.9, 1.0)), squash=(rng.uniform(0.95, 1.1), rng.uniform(0.85, 1.0)), mats=shade[layer], lim=0.78,
                     ratio=(1.0, 0.62), top_r=rng.uniform(0.5, 0.62), accent=0.2)
            pads.append((c, r, a, layer))
    for i, (c, r, a, layer) in enumerate(pads):
        if layer == 0 or (layer == 1 and i % 2 == 0 and c.z < 5.2):          # Aeste: steil aus dem Stamm, enden im Inneren der Scholle
            _stick(mb, at(c.z - (1.25 if layer == 0 else 1.0)), c + UP * 0.04, 0.04, 0.02, "PAL_BirchBark", segs=3, roll=rng.uniform(0, 2.0))
        if layer == 0 or i % 3 == 0:                                         # haengende Zweigspitzen am Aussenrand
            d = Vector((math.cos(a + rng.uniform(-0.5, 0.5)), math.sin(a + rng.uniform(-0.5, 0.5)), 0))
            base = c + d * (r * 0.45) - UP * 0.02; ln = rng.uniform(0.55, 0.85)
            leaf_wedge(mb, base, base + d * (r * 0.42) - UP * ln, 0.30, "PAL_LeafBirch", "PAL_Leaf", lift=0.25, at=0.5, skew=rng.uniform(-0.2, 0.2))
    return mb.build_object(name)

# Fern-Tanne: Etagen (Ansatz z, Radius, Haengen, Zipfel, Oberseite, Spitze z) fuer 11 m Hoehe. Zusammen mit dem Stamm 50 Dreiecke.
# Fuenf gezackte Kragen, Krone ab etwa 3 m wie SM_Env_FirA, Farben wie die nahen Tannen: Oberseiten mittel, Wipfel hell.
FAR_TIERS = ((3.5, 1.85, 0.80, 5, "PAL_PinNeedle", 6.0), (4.9, 1.70, 0.66, 5, "PAL_PinNeedle", 7.3), (6.3, 1.38, 0.52, 5, "PAL_PinNeedle", 8.5),
             (7.7, 1.02, 0.40, 4, "PAL_PinNeedle", 9.7), (8.9, 0.68, 0.28, 4, "PAL_PinNeedleLite", 11.0))

def fir_far(name="SM_Env_FirFar", seed=91, height=11.0):
    """Sehr billige Fern-Tanne (50 Dreiecke) mit der Silhouette von SM_Env_FirA/B/C: kurzer, sichtbarer Dreikant-Stamm,
    darueber 5 schlanke, haengende Astkragen mit ungleich langen Zipfeln (jeder ragt ueber den darunter hinaus), unten
    dunkel, Spitze hell. Unterseiten dunkel wie bei den nahen Tannen."""
    rng = random.Random(seed); mb = MeshBuilder(); k = height / 11.0
    mb.cone(0.25 * k, 0.0, 4.6 * k, loc=(0, 0, 0), mat="PAL_Bark", segs=3, flat=True)
    for zc, R, droop, n, mat, za in FAR_TIERS:
        yaw = rng.uniform(0, math.tau); off = Vector((rng.uniform(-0.09, 0.09), rng.uniform(-0.09, 0.09), 0)) * k
        c = Vector((0, 0, zc * k)) + off; verts = [Vector((0, 0, za * k)) + off * 0.4, c]
        for i in range(n):
            a = yaw + (i + rng.uniform(-0.15, 0.15)) / n * math.tau; f = (1.0, 0.74)[i % 2] * rng.uniform(0.94, 1.06)
            verts.append(c + Vector((math.cos(a) * R * f, math.sin(a) * R * f, -droop * f)) * k)
        faces = [((0, 2 + i, 2 + (i + 1) % n), mat) for i in range(n)]
        faces += [((1, 2 + (i + 1) % n, 2 + i), "PAL_PinNeedleDark") for i in range(n)]
        _island(mb, verts, faces)
    return mb.build_object(name)

D_, M_, L_ = "PAL_PinNeedleDark", "PAL_PinNeedle", "PAL_PinNeedleLite"

def pine(name="SM_Env_PineA", seed=101):
    """Kiefer ca. 12 m: hoher, kahler Stamm aus einem Stueck (Wurzelanlauf, bis 3 m senkrecht auf dem Pivot, darueber
    leicht geknickt, verjuengt bis in die Krone), zwei tote Aststummel, oben eine Schirmkrone aus flachen, facettierten
    Nadelpolstern in drei Lagen: abgesetzte Polster auf Seitenaesten, Schirmrand, Kuppe. Jedes Polster unten dunkel und
    oben hell, die Kuppe am hellsten. Gruentoene wie SM_Env_FirA."""
    rng = random.Random(seed); mb = MeshBuilder()
    axis = [(0, 0, -0.03), (0, 0, 3.0), (0.22, 0.08, 6.2), (-0.10, 0.18, 11.0)]
    _fir_trunk(mb, rng, axis, [(-0.03, 0.44), (0.6, 0.29), (3.0, 0.25), (6.2, 0.20), (9.3, 0.13), (11.0, 0.0)], segs=7)
    at = lambda z: _axis(axis, z)
    for z, yaw, ln in ((4.3, 200, 0.75), (6.6, 40, 0.6)):                                                 # tote Aststummel
        y = math.radians(yaw)
        _stick(mb, at(z), at(z) + Vector((math.cos(y) * ln, math.sin(y) * ln, ln * 0.35)), 0.055, 0.0, "PAL_Bark", segs=3)
    low, mid, top = (D_, D_, M_), (D_, M_, L_), (M_, M_, L_)
    crown = [((-0.10, 0.18, 10.70), 2.00, (1.30, 1.15, 0.56), mid),      # 0 Schirm
             ((1.90, -0.60, 10.00), 1.45, (1.20, 1.00, 0.58), low),      # 1 Schirmrand
             ((-2.00, -0.90, 10.05), 1.40, (1.15, 1.00, 0.58), low),     # 2 Schirmrand
             ((-0.90, 1.90, 10.25), 1.35, (1.10, 1.10, 0.58), mid),      # 3 hinten
             ((0.50, 0.20, 11.45), 1.25, (1.20, 1.00, 0.50), top),       # 4 Kuppe
             ((-1.10, -0.30, 11.20), 1.00, (1.10, 1.00, 0.55), top),     # 5 Kuppe
             ((2.60, 1.10, 8.60), 1.00, (1.20, 1.00, 0.60), low),        # 6 abgesetztes Polster
             ((-2.50, 1.00, 8.95), 0.90, (1.15, 1.00, 0.60), low),       # 7 abgesetztes Polster
             ((0.60, -2.30, 9.10), 0.85, (1.10, 1.15, 0.60), low)]       # 8 abgesetztes Polster
    for c, r, sc, mats in crown:
        leaf_ball(mb, rng, c, r, scale=sc, mats=mats, jitter=0.2, cut=0.5)
    for z, ci in ((7.3, 6), (7.8, 7), (7.5, 8), (8.5, 1), (8.8, 2)):                    # Aeste enden im Inneren ihres Polsters
        _stick(mb, at(z), Vector(crown[ci][0]), 0.085, 0.04, "PAL_Bark", segs=5)
    return mb.build_object(name)

def _limb(mb, pts, radii, segs=4, mat="PAL_Bark", roll=0.0):
    """Knorriger Ast als eine Insel: ein Ring (segs Ecken) je Punkt, Knicke entstehen aus den Punkten. Ist der letzte Radius 0,
    endet der Ast in einer Spitze, sonst stumpf mit Deckel (gehoert ins Innere einer Laubscholle)."""
    pts = [Vector(p) for p in pts]; n = len(pts); blunt = radii[-1] > 0; nr = n if blunt else n - 1; verts = []
    for i in range(nr):
        d = (pts[min(i + 1, n - 1)] - pts[min(i, n - 2)]).normalized()
        if 0 < i < n - 1: d = (d + (pts[i] - pts[i - 1]).normalized()).normalized()
        u = d.cross(UP); u = u.normalized() if u.length > 1e-4 else X_.copy(); v = u.cross(d)
        for k in range(segs):
            a = roll + k * math.tau / segs
            verts.append(pts[i] + (u * math.cos(a) + v * math.sin(a)) * radii[i])
    faces = [(tuple(range(segs))[::-1], mat)]
    for i in range(nr - 1):
        for k in range(segs):
            a, b = i * segs + k, i * segs + (k + 1) % segs
            faces.append(((a, b, b + segs), mat)); faces.append(((a, b + segs, a + segs), mat))
    if blunt: faces.append((tuple(range((nr - 1) * segs, nr * segs)), mat))
    else:
        verts.append(pts[-1]); tip = len(verts) - 1
        for k in range(segs):
            faces.append((((nr - 1) * segs + k, (nr - 1) * segs + (k + 1) % segs, tip), mat))
    _island(mb, verts, faces)

# Eiche (Durchsicht 22.12.2026: die Krone wirkte wie ein Haufen gleich grosser Kugeln). Jetzt ein lesbares Geruest: der Stamm
# gabelt sich bei etwa 2 m in zwei kraeftige Hauptaeste (Y-Gabel) und einen duenneren, schiefen Leittrieb; jeder Hauptast
# gabelt sich am Knick noch einmal. Hauptaeste: (Ansatz im Stamm, Knick, Ende in einer Laubmasse), Radien dazu.
OAK_LIMBS = ((((0.00, 0.00, 1.80), (1.05, -0.45, 3.30), (2.55, -0.75, 4.55)), (0.31, 0.22, 0.12)),
             (((0.00, 0.00, 1.90), (-0.95, 0.55, 3.40), (-2.45, 1.05, 4.65)), (0.31, 0.22, 0.12)),
             (((0.00, 0.00, 2.05), (0.30, 0.30, 4.10), (0.10, 0.50, 6.60)), (0.24, 0.17, 0.09)))
# Nebenaeste: (Ansatz auf einem Knick, Ende in einer Laubmasse). Zwei je Hauptast-Knick, zwei aus dem Leittrieb.
OAK_TWIGS = (((1.05, -0.45, 3.30), (0.75, -2.55, 4.75)), ((1.05, -0.45, 3.30), (2.40, 1.35, 5.15)),
             ((-0.95, 0.55, 3.40), (-0.90, 2.70, 4.95)), ((-0.95, 0.55, 3.40), (-2.40, -1.55, 4.90)),
             ((0.30, 0.30, 4.10), (1.65, -1.10, 6.25)), ((0.30, 0.30, 4.10), (-1.55, 1.15, 6.35)))
# Laubmassen in drei Lagen, bewusst ungleich gross: eine breite Kuppe, zwei Schultern, darunter ein Kranz aus zwei grossen
# und vier kleineren Massen mit Luecken dazwischen (dort sieht man die Aeste). (x, y, z, Radius, Ecken, Lage 0 = unten ... 2 = Kuppe)
OAK_MASSES = ((0.10, 0.45, 6.85, 3.00, 8, 2),
              (1.75, -1.15, 6.25, 2.10, 6, 1), (-1.65, 1.20, 6.35, 2.20, 6, 1),
              (2.65, -0.75, 4.75, 2.20, 8, 0), (-2.55, 1.05, 4.85, 2.10, 8, 0),
              (0.75, -2.65, 4.90, 1.65, 6, 0), (-0.90, 2.80, 5.05, 1.55, 6, 0), (2.50, 1.45, 5.25, 1.30, 6, 0), (-2.50, -1.65, 5.00, 1.25, 6, 0))
# Kleine Bueschel (First statt Kuppe) brechen den Umriss: am Rand ueber die Massen hinaus und als Hoecker auf der Kuppe.
OAK_TUFTS = ((3.95, -1.30, 4.55, 0.75, 0), (-3.75, 1.45, 4.65, 0.70, 0), (1.25, -3.65, 4.65, 0.65, 0),
             (-0.30, 1.75, 7.75, 0.90, 2), (1.35, 0.00, 7.55, 0.80, 2))
OAK_ROOTS = 4
OAK_DOME = ((0.40, 0.58), (0.46, 0.52), (0.50, 0.50))   # je Lage: Hoehe der Kuppe und Groesse des Plateaus (in Radien, leaf_pad up / top_r)

def oak(name="SM_Env_OakA", seed=111):
    """Breiter Laubbaum ca. 8.5 m (Eiche): kurzer, kraeftiger Stamm mit vier Wurzelanlaeufen (_root_flare, tauchen in den
    Boden), der sich bei etwa 2 m sichtbar gabelt: zwei dicke, geknickte Hauptaeste und ein duennerer, schiefer Leittrieb,
    an den Knicken je zwei Nebenaeste. Krone aus ungleich grossen, kantigen Laubmassen (leaf_pad) in drei Lagen: eine breite,
    flache Kuppe, zwei Schultern, darunter ein Kranz aus grossen und kleinen Massen mit Luecken, durch die man Gabeln und Aeste
    sieht; kleine Bueschel brechen den Umriss. Unten dunkel, oben hell, die Kuppe am hellsten."""
    rng = random.Random(seed); mb = MeshBuilder()
    axis = [(0, 0, -ROOT_SINK), (0, 0, 1.9), (0.08, 0.04, 2.6)]
    _fir_trunk(mb, rng, axis, [(-ROOT_SINK, 0.56), (0.6, 0.42), (1.9, 0.37), (2.6, 0.0)], segs=7)
    y0 = rng.uniform(0, math.tau)
    for i in range(OAK_ROOTS):                                            # Wurzelanlaeufe: treten bei etwa 0.6 m aus der Rinde
        _root_flare(mb, rng, y0 + (i + rng.uniform(-0.15, 0.15)) / OAK_ROOTS * math.tau, 0.28, rng.uniform(0.80, 0.95), 0.50,
                    rng.uniform(0.38, 0.48), rng.uniform(0.22, 0.26), rng.uniform(0.22, 0.28))
    for pts, radii in OAK_LIMBS:
        _limb(mb, pts, radii, segs=4, roll=rng.uniform(0, 1.5))
    for p0, p1 in OAK_TWIGS:
        _stick(mb, p0, p1, 0.12, 0.06, "PAL_Bark", segs=3, roll=rng.uniform(0, 2.0))
    shade = (("PAL_PinNeedle", "PAL_PinNeedleLite", "PAL_Leaf"), ("PAL_PinNeedle", "PAL_Leaf", "PAL_Moss"), ("PAL_PinNeedleLite", "PAL_Leaf", "PAL_Moss"))
    for x, y, z, r, n, layer in OAK_MASSES:
        out = math.hypot(x, y)
        up, top_r = OAK_DOME[layer]                                       # Kuppe hoch gewoelbt, unten flachere Polster
        leaf_pad(mb, rng, (x, y, z), r, n=n, plateau=True, up=up * rng.uniform(0.92, 1.08), down=rng.uniform(0.32, 0.40), droop=rng.uniform(0.18, 0.28),
                 tilt=(math.atan2(y, x), 0.05 + 0.20 * min(out / 3.0, 1.0)), squash=(rng.uniform(0.95, 1.15), rng.uniform(0.85, 1.05)),
                 mats=shade[layer], lim=0.80, ratio=(1.0, 0.62), top_r=top_r * rng.uniform(0.9, 1.1), accent=0.25)
    for x, y, z, r, layer in OAK_TUFTS:
        leaf_pad(mb, rng, (x, y, z), r, n=4, plateau=True, up=rng.uniform(0.36, 0.46), down=0.40, droop=0.18,
                 tilt=(math.atan2(y, x), 0.20), mats=shade[layer], lim=0.80, ratio=(1.0, 0.8), top_r=0.5, accent=0.25)
    return mb.build_object(name)

def make_all():
    """Alle Natur-Kleinmodelle in fester Reihenfolge (Name -> Objekt)."""
    obs = [fern("SM_Env_FernA", seed=21, upright=False), fern("SM_Env_FernB", seed=22, upright=True),
           flower_patch("SM_Env_FlowerPatchA", seed=31, kinds=("daisy", "daisy", "butter", "daisy")),
           flower_patch("SM_Env_FlowerPatchB", seed=32, kinds=("poppy", "poppy", "poppy")),
           flower_patch("SM_Env_FlowerPatchC", seed=33, kinds=("violet", "butter", "violet")),
           stump(), log(), mushrooms(), birch(), snag(), fir_far(), pine(), oak()]
    return {o.name: o for o in obs}

# Tri-Budgets (Obergrenzen) fuer die Pruefung im Export-Skript
BUDGET = {"SM_Env_FernA": 170, "SM_Env_FernB": 170, "SM_Env_FlowerPatchA": 160, "SM_Env_FlowerPatchB": 130, "SM_Env_FlowerPatchC": 160,
          "SM_Env_MushroomsA": 60, "SM_Env_StumpA": 300, "SM_Env_LogA": 280, "SM_Env_BirchA": 460, "SM_Env_SnagA": 400,
          "SM_Env_FirFar": 60, "SM_Env_PineA": 399, "SM_Env_OakA": 449}
