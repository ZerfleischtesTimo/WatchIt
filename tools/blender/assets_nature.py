"""Natur-Modelle fuer Waldboden und Lichtung (Farn, Blumen, Stumpf, Stamm, Pilze, Birke, Snag, Fern-Tanne, Kiefer, Eiche).
Jede Funktion gibt ein Objekt zurueck: Meter, Z-up, Front -Y, Pivot Boden-Mitte, nur PAL_*-Material.
Alle Inseln sind geschlossen (manifold) und flach schattiert. Bodenbewuchs wird tausendfach instanziert, darum
knappe Dreieckszahlen: keine gefasten Boxen, nur Kegel mit wenigen Segmenten, Lumps und eigene Keile.
Aufruf ueber tools/blender/export_nature.py."""
import math, random
import bmesh
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_style import _island, _fir_trunk, _axis, leaf_ball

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
# Ende des vorigen: so entsteht ein durchgehendes Blatt mit Saegezahn-Rand, breit am Ansatz, spitz am Ende.
PINNAE = ((0.00, 0.30, 0.74), (0.17, 0.49, 1.00), (0.36, 0.67, 0.84), (0.54, 0.84, 0.62), (0.71, 1.00, 0.38))

def _frond(mb, yaw, length, width, a, b, c, e, mat):
    """Gefiederter Farnwedel (20 Dreiecke): 5 Fiederpaare entlang einer gebogenen Mittelrippe, zur Spitze hin
    schmaler. Jedes Paar ist ein flaches, geschlossenes Tetraeder: Rippe oben, die zwei Fiederspitzen stehen seitlich
    ab, zeigen nach vorn und haengen etwas (quer zur Rippe). Der gezackte Umriss macht den Farn lesbar. a/b = Lage der Wedelmitte (aussen/hoch), c/e = Lage der Spitze, je in Wedellaengen."""
    d = Vector((math.cos(yaw), math.sin(yaw), 0)); s = Vector((-d.y, d.x, 0)); L = length
    B = d * 0.03; M = d * (a * L) + UP * (b * L); T = d * (c * L) + UP * (e * L)
    prev = None
    for t0, t1, wf in PINNAE:
        p0 = _arc(B, M, T, t0); p1 = _arc(B, M, T, t1)
        if prev:                                                   # Ansatz 4 mm unter der Rippe des vorigen Paars: das neue
            q0, q1, qt0, qt1, qn = prev                            # Paar kommt unter dessen Flaeche hervor, nichts sticht durch
            p0 = q0.lerp(q1, (t0 - qt0) / (qt1 - qt0)) - qn * 0.004
        n = (p1 - p0).cross(s).normalized()                        # Oberseite des Wedels (bei steilen Wedeln zur Mitte hin)
        pm = p0.lerp(p1, 0.74); w = width / 2 * wf; hang = n * (0.30 * w)
        _polys(mb, [p0, p1, pm - s * w - hang, pm + s * w - hang], [(0, 1, 2), (0, 3, 1), (0, 2, 3), (1, 3, 2)], mat)
        prev = (p0, p1, t0, t1, n)

# --- Bodenbewuchs ----------------------------------------------------------------------------
def fern(name="SM_Env_FernA", seed=21, upright=False):
    """Farn aus 5 gefiederten Wedeln (100 Dreiecke). Flach und breit (A, ca. 0.45 m hoch) oder aufrecht (B, ca. 0.8 m)."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 5
    for i in range(n):
        yaw = i / n * math.tau + rng.uniform(-0.25, 0.25)
        mat = "PAL_Fern" if i % 2 else "PAL_PinNeedleLite"
        if upright:
            L = rng.uniform(0.82, 0.94)                                     # Fontaene: Mitte hoch, Spitze haengt ueber
            _frond(mb, yaw, L, L * 0.40, rng.uniform(0.20, 0.26), rng.uniform(0.78, 0.86), rng.uniform(0.60, 0.72), rng.uniform(0.52, 0.66), mat)
        else:
            L = rng.uniform(0.60, 0.78)
            _frond(mb, yaw, L, L * 0.46, 0.42, rng.uniform(0.50, 0.62), rng.uniform(0.92, 1.0), rng.uniform(0.22, 0.36), mat)
    return mb.build_object(name)

def flower_patch(name="SM_Env_FlowerPatchA", seed=31, count=5, head_sides=4, head_mat="PAL_FlowerWhite", leaves=2):
    """Wiesenblumen-Bueschel: duenne Dreikant-Stiele, Blueten als umgekehrte Pyramiden (flache Oberseite liest sich
    von oben als Farbtupfer), dazu ein paar Blattkeile. Ca. 0.3 m hoch. head_mat: ein Material oder mehrere im Wechsel."""
    rng = random.Random(seed); mb = MeshBuilder()
    head_mats = (head_mat,) if isinstance(head_mat, str) else tuple(head_mat)
    for i in range(count):
        ang = i / count * math.tau + rng.uniform(-0.4, 0.4); r = rng.uniform(0.03, 0.13) if i else 0.0
        h = rng.uniform(0.20, 0.34); lean = rng.uniform(0.02, 0.07)
        foot = Vector((math.cos(ang) * r, math.sin(ang) * r, 0))
        top = foot + Vector((math.cos(ang) * lean, math.sin(ang) * lean, h))
        hr = rng.uniform(0.034, 0.046); hd = hr * 1.1                      # Bluete: Radius, Tiefe
        _stick(mb, foot, top - UP * (hd * 0.25), 0.011, 0.0, "PAL_Grass", segs=3)
        a0 = rng.uniform(0, math.tau)
        ring = [top + Vector((math.cos(a0 + k / head_sides * math.tau) * hr, math.sin(a0 + k / head_sides * math.tau) * hr, 0))
                for k in range(head_sides)]
        verts = [top - UP * hd] + ring
        faces = [(0, 1 + k, 1 + (k + 1) % head_sides) for k in range(head_sides)] + [tuple(range(1, head_sides + 1))]
        _polys(mb, verts, faces, head_mats[i % len(head_mats)])
    for i in range(leaves):                                                # Blattkeile am Fuss (je 4 Dreiecke)
        ang = rng.uniform(0, math.tau); d = Vector((math.cos(ang), math.sin(ang), 0)); s = Vector((-d.y, d.x, 0))
        L = rng.uniform(0.13, 0.18)
        _polys(mb, [d * 0.01 - s * 0.03, d * 0.01 + s * 0.03, d * (L * 0.45) + UP * 0.075, d * L + UP * 0.02],
               [(0, 1, 2), (0, 2, 3), (2, 1, 3), (1, 0, 3)], "PAL_Leaf")
    return mb.build_object(name)

def mushrooms(name="SM_Env_MushroomsA", seed=41, cap_mat="PAL_MushroomCap"):
    """Pilzgruppe: 4 Pilze, Dreikant-Stiel und kantiger Hut (je 14 Dreiecke). Groesster ca. 0.17 m."""
    rng = random.Random(seed); mb = MeshBuilder()
    for x, y, h, cr in ((0.0, 0.0, 0.125, 0.085), (0.13, 0.05, 0.085, 0.06), (-0.09, 0.10, 0.065, 0.05), (0.03, -0.12, 0.045, 0.04)):
        lean = Vector((rng.uniform(-0.012, 0.012), rng.uniform(-0.012, 0.012), 0))
        foot = Vector((x, y, 0)); top = foot + lean + UP * h
        _stick(mb, foot, top, cr * 0.30, cr * 0.24, "PAL_CrateStencil", segs=3, roll=rng.uniform(0, math.tau))
        mb.cone(cr, 0.0, cr * 0.72, loc=top - UP * (cr * 0.14), mat=cap_mat, segs=4, flat=True,
                rot=Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z"))
    return mb.build_object(name)

# --- Totholz ---------------------------------------------------------------------------------
def stump(name="SM_Env_StumpA", seed=51):
    """Baumstumpf ca. 0.5 m: Rindenmantel, helle Schnittflaeche mit Rindenrand, Bruchleiste, 5 Wurzelkeile."""
    rng = random.Random(seed); mb = MeshBuilder(); segs = 9; h = 0.5
    mb.cone(0.37, 0.30, h, loc=(0, 0, 0), mat="PAL_Bark", segs=segs, flat=True, jitter=0.025, rng=rng)
    mb.cone(0.262, 0.255, 0.016, loc=(0, 0, h - 0.002), mat="PAL_WoodFresh", segs=segs, flat=True)   # Schnittflaeche
    # Bruchleiste (stehen gebliebenes Holz vom Faellen) am Rand der Schnittflaeche
    _polys(mb, [(-0.10, 0.20, h), (0.10, 0.20, h), (0.07, 0.245, h), (-0.07, 0.245, h), (-0.03, 0.225, h + 0.085), (0.05, 0.228, h + 0.06)],
           [(0, 1, 2, 3), (0, 4, 5, 1), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2)], "PAL_WoodFresh")
    for i in range(5):                                                    # Wurzelansaetze: Keile, Unterseite auf z=0
        a = i / 5 * math.tau + rng.uniform(-0.3, 0.3); w = rng.uniform(0.26, 0.34); reach = rng.uniform(0.54, 0.68)
        p = lambda ang, r, z: (math.cos(ang) * r, math.sin(ang) * r, z)
        _polys(mb, [p(a, 0.22, rng.uniform(0.26, 0.34)), p(a - w, 0.30, 0), p(a + w, 0.30, 0), p(a + rng.uniform(-0.1, 0.1), reach, 0)],
               [(0, 1, 2), (0, 3, 1), (0, 2, 3), (1, 3, 2)], "PAL_Bark")
    return mb.build_object(name)

def log(name="SM_Env_LogA", seed=61, length=3.0):
    """Liegender Stamm entlang X, ca. 3 m: Rindenmantel, helle Stirnflaechen, 3 Aststummel, Moospolster obenauf.
    Liegt leicht eingesunken (Unterkante -0.03 m), damit er auf unebenem Boden nicht schwebt."""
    rng = random.Random(seed); mb = MeshBuilder(); segs = 7; r0, r1 = 0.23, 0.17; hl = length / 2
    p0 = Vector((-hl, 0, r0)); p1 = Vector((hl, 0, r1)); ax = (p1 - p0).normalized()
    _stick(mb, p0, p1, r0, r1, "PAL_Bark", segs=segs, jitter=0.012, rng=rng)
    _stick(mb, p0 - ax * 0.014, p0 + ax * 0.004, r0 * 0.84, r0 * 0.84, "PAL_WoodFresh", segs=segs)     # Stirnflaechen
    _stick(mb, p1 - ax * 0.004, p1 + ax * 0.014, r1 * 0.84, r1 * 0.84, "PAL_WoodFresh", segs=segs)
    for t, ang, ln in ((0.30, 70, 0.20), (0.56, 125, 0.14), (0.78, 40, 0.26)):                        # Aststummel
        c = p0.lerp(p1, t); a = math.radians(ang); r = r0 + (r1 - r0) * t
        d = (Vector((0, math.cos(a), math.sin(a))) + ax * rng.uniform(0.25, 0.5)).normalized()
        _stick(mb, c, c + d * (r + ln), 0.075, 0.055, "PAL_Bark", segs=4, roll=rng.uniform(0, 1.5))
    c = p0.lerp(p1, 0.12)
    mb.lump(0.2, scale=(1.5, 0.8, 0.42), loc=(c.x, 0.03, c.z + r0 * 0.93), mat="PAL_Moss", subdiv=1, jitter=0.14, rng=rng)
    return _settle(mb.build_object(name), sink=0.03)

def snag(name="SM_Env_SnagA", seed=71, height=8.0):
    """Toter, kahler Stamm ca. 8 m: Rindenrest am Fuss, grauer, leicht schiefer Schaft, abgebrochene Spitze, Aststummel."""
    rng = random.Random(seed); mb = MeshBuilder()
    mb.cone(0.40, 0.30, 0.55, loc=(0, 0, 0), mat="PAL_Bark", segs=8, flat=True, jitter=0.03, rng=rng)
    base = Vector((0, 0, 0.3)); top = Vector((0.36, 0.10, height - 0.75)); rb, rt = 0.27, 0.10
    _stick(mb, base, top, rb, rt, "PAL_WoodWeathered", segs=7)
    ax = (top - base).normalized()
    _stick(mb, top - ax * 0.25 + Vector((0.035, 0.0, 0)), top + ax * 0.75 + Vector((0.05, 0.02, 0)), 0.06, 0.0,
           "PAL_WoodWeathered", segs=3)                                                                 # Bruchspitze
    stubs = ((0.36, 195, 1.5, 32), (0.50, 60, 0.9, 40), (0.62, 285, 1.1, 28), (0.75, 120, 0.7, 45), (0.86, 10, 0.55, 38))
    for i, (t, yaw, ln, pitch) in enumerate(stubs):
        c = base.lerp(top, t); y = math.radians(yaw); p = math.radians(pitch)
        d = Vector((math.cos(y) * math.cos(p), math.sin(y) * math.cos(p), math.sin(p)))
        tip = c + d * ln
        _stick(mb, c, tip, 0.08, 0.03, "PAL_WoodWeathered", segs=4, roll=rng.uniform(0, 1.5))
        if i == 0:                                                         # Gabel am laengsten Ast
            f = c + d * (ln * 0.55); y2 = y + 0.9
            _stick(mb, f, f + Vector((math.cos(y2) * 0.45, math.sin(y2) * 0.45, 0.4)), 0.036, 0.0, "PAL_WoodWeathered", segs=3)
    return mb.build_object(name)

# --- Baeume ----------------------------------------------------------------------------------
def birch(name="SM_Env_BirchA", seed=81):
    """Junge Birke ca. 7 m als heller Akzent: schlanker heller Stamm mit dunklen Rindenbaendern (folgen dem Stamm),
    zwei Aeste, kantige Krone aus 5 Lumps in hellem Birkengruen (oben) und Laubgruen (unten)."""
    rng = random.Random(seed); mb = MeshBuilder()
    base = Vector((0, 0, 0)); top = Vector((0.16, 0.06, 5.3)); rb, rt = 0.125, 0.05
    rad = lambda t: rb + (rt - rb) * t
    _stick(mb, base, top, rb, rt, "PAL_BirchBark", segs=6)
    for t in (0.07, 0.22, 0.36, 0.48):                                     # Rindenbaender, 4 mm vor der Oberflaeche
        w = 0.035 / (top - base).length
        _stick(mb, base.lerp(top, t - w), base.lerp(top, t + w), rad(t - w) + 0.004, rad(t + w) + 0.004, "PAL_WoodCharred", segs=6)
    crown = [((0.14, 0.05, 4.95), 1.15, (1.0, 1.0, 1.45), "PAL_LeafBirch"),
             ((-0.72, 0.28, 4.05), 0.85, (1.0, 1.0, 1.0), "PAL_Leaf"),
             ((0.80, -0.30, 4.35), 0.90, (1.0, 1.0, 1.0), "PAL_Leaf"),
             ((0.00, -0.62, 5.20), 0.80, (1.0, 1.0, 1.1), "PAL_LeafBirch"),
             ((0.22, 0.30, 6.05), 0.78, (1.0, 1.0, 1.15), "PAL_LeafBirch")]
    for c, r, sc, mat in crown:
        mb.lump(r, scale=sc, loc=c, mat=mat, subdiv=1, jitter=0.16, rng=rng)
    for t, ci in ((0.50, 1), (0.57, 2)):                                   # Aeste enden im Inneren ihres Lumps
        s = base.lerp(top, t)
        _stick(mb, s, Vector(crown[ci][0]) + UP * 0.05, 0.045, 0.022, "PAL_BirchBark", segs=4)
    return mb.build_object(name)

# Fern-Tanne: Etagen (Ansatz z, Radius, Haengen, Zipfel, Oberseite, Spitze z) fuer 11 m Hoehe. Zusammen mit dem Stamm 38 Dreiecke.
FAR_TIERS = ((3.3, 1.90, 0.75, 5, "PAL_PinNeedleDark", 6.7), (5.2, 1.50, 0.55, 5, "PAL_PinNeedle", 8.4),
             (6.9, 1.10, 0.42, 4, "PAL_PinNeedle", 9.7), (8.5, 0.62, 0.28, 3, "PAL_PinNeedleLite", 11.0))

def fir_far(name="SM_Env_FirFar", seed=91, height=11.0):
    """Sehr billige Fern-Tanne (38 Dreiecke) mit der Silhouette von SM_Env_FirA/B/C: kurzer, sichtbarer Dreikant-Stamm,
    darueber 4 schlanke, haengende Astkragen mit ungleich langen Zipfeln (jeder ragt ueber den darunter hinaus), unten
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

def oak(name="SM_Env_OakA", seed=111):
    """Breiter Laubbaum ca. 9 m (Eiche): kurzer, dicker Stamm aus einem Stueck (Wurzelanlauf, bis 3 m senkrecht auf dem
    Pivot, laeuft als Leittrieb in die Krone aus) mit Wurzelkeilen, vier starke Aeste, ausladende Krone aus ungleich
    grossen, facettierten Laubballen in drei Lagen. Jeder Ballen unten dunkel und oben hell, die Kuppe am hellsten."""
    rng = random.Random(seed); mb = MeshBuilder()
    axis = [(0, 0, -0.02), (0, 0, 3.0), (0.10, 0.05, 6.4)]; fork = Vector((0, 0, 2.9))
    _fir_trunk(mb, rng, axis, [(-0.02, 0.56), (0.65, 0.42), (3.0, 0.34), (6.4, 0.0)], segs=7)
    for i in range(5):                                                    # Wurzelkeile, Unterseite auf z=0
        a = i / 5 * math.tau + rng.uniform(-0.3, 0.3); w = rng.uniform(0.30, 0.38); reach = rng.uniform(0.85, 1.05)
        p = lambda ang, r, z: (math.cos(ang) * r, math.sin(ang) * r, z)
        _polys(mb, [p(a, 0.34, rng.uniform(0.55, 0.75)), p(a - w, 0.44, 0), p(a + w, 0.44, 0), p(a + rng.uniform(-0.1, 0.1), reach, 0)],
               [(0, 1, 2), (0, 3, 1), (0, 2, 3), (1, 3, 2)], "PAL_Bark")
    low = ("PAL_PinNeedle", "PAL_PinNeedleLite", "PAL_Leaf"); mid = ("PAL_PinNeedleLite", "PAL_Leaf", "PAL_Moss")
    top = ("PAL_Leaf", "PAL_Leaf", "PAL_Moss")
    crown = [((0.00, 0.00, 6.50), 2.40, (1.15, 1.10, 0.80), mid),        # 0 Mitte
             ((2.70, 0.50, 5.10), 1.90, (1.15, 1.00, 0.70), low),        # 1
             ((-2.60, 1.00, 4.95), 2.00, (1.10, 1.00, 0.70), low),       # 2
             ((0.60, -2.50, 5.00), 1.80, (1.00, 1.05, 0.72), low),       # 3
             ((-1.00, 2.60, 5.30), 1.80, (1.05, 1.00, 0.72), low),       # 4
             ((-2.00, -1.90, 5.60), 1.45, (1.00, 1.00, 0.78), mid),      # 5
             ((2.00, 2.10, 5.80), 1.35, (1.00, 1.00, 0.78), mid),        # 6
             ((1.30, -0.60, 7.65), 1.50, (1.10, 1.00, 0.75), top),       # 7 Kuppe
             ((-1.20, 0.60, 7.55), 1.35, (1.10, 1.00, 0.78), top),       # 8 Kuppe
             ((3.75, -0.90, 4.50), 1.05, (1.10, 1.00, 0.75), low),       # 9 aeusserer Rand
             ((-3.65, -0.60, 4.40), 1.10, (1.10, 1.00, 0.75), low),      # 10 aeusserer Rand
             ((0.20, 1.30, 8.00), 0.95, (1.05, 1.00, 0.80), top),        # 11 kleine Kuppe
             ((-0.50, -3.50, 4.45), 0.85, (1.10, 1.00, 0.80), low)]      # 12 haengender Ballen vorn
    for c, r, sc, mats in crown:
        leaf_ball(mb, rng, c, r, scale=sc, mats=mats, jitter=0.22, cut=0.5)
    for ci in (1, 2, 3, 4):                                                            # Hauptaeste enden im Inneren ihres Ballens
        _stick(mb, fork, Vector(crown[ci][0]), 0.22, 0.10, "PAL_Bark", segs=5)
    for src, ci in ((1, 9), (2, 10), (3, 12)):                                         # Nebenaeste von Ballen zu Ballen
        _stick(mb, Vector(crown[src][0]), Vector(crown[ci][0]), 0.09, 0.05, "PAL_Bark", segs=3)
    return mb.build_object(name)

def make_all():
    """Alle Natur-Kleinmodelle in fester Reihenfolge (Name -> Objekt)."""
    obs = [fern("SM_Env_FernA", seed=21, upright=False), fern("SM_Env_FernB", seed=22, upright=True),
           flower_patch("SM_Env_FlowerPatchA", seed=31, count=5, head_sides=4, head_mat="PAL_FlowerWhite", leaves=2),
           flower_patch("SM_Env_FlowerPatchB", seed=32, count=7, head_sides=3, head_mat="PAL_SignalRed", leaves=0),
           flower_patch("SM_Env_FlowerPatchC", seed=33, count=5, head_sides=4, head_mat=("PAL_FlowerYellow", "PAL_FlowerViolet"), leaves=2),
           stump(), log(), mushrooms(), birch(), snag(), fir_far(), pine(), oak()]
    return {o.name: o for o in obs}

# Tri-Budgets (Obergrenzen) fuer die Pruefung im Export-Skript
BUDGET = {"SM_Env_FernA": 110, "SM_Env_FernB": 110, "SM_Env_FlowerPatchA": 60, "SM_Env_FlowerPatchB": 60, "SM_Env_FlowerPatchC": 59,
          "SM_Env_MushroomsA": 60, "SM_Env_StumpA": 200, "SM_Env_LogA": 200, "SM_Env_BirchA": 400, "SM_Env_SnagA": 400,
          "SM_Env_FirFar": 40, "SM_Env_PineA": 399, "SM_Env_OakA": 449}
