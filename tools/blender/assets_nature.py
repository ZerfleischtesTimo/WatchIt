"""Natur-Kleinmodelle fuer Waldboden und Lichtung (Farn, Blumen, Stumpf, Stamm, Pilze, Birke, Snag, Fern-Tanne).
Jede Funktion gibt ein Objekt zurueck: Meter, Z-up, Front -Y, Pivot Boden-Mitte, nur PAL_*-Material.
Alle Inseln sind geschlossen (manifold) und flach schattiert. Bodenbewuchs wird tausendfach instanziert, darum
knappe Dreieckszahlen: keine gefasten Boxen, nur Kegel mit wenigen Segmenten, Lumps und eigene Keile.
Aufruf ueber tools/blender/export_nature.py."""
import math, random
import bmesh
from mathutils import Matrix, Vector
from stylekit import MeshBuilder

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

def _frond(mb, yaw, length, width, a, b, c, e, mat):
    """Farnwedel als geschlossener, flacher Keil mit Mittelrippe (10 Dreiecke): Ansatz am Boden, breiteste Stelle
    in der Mitte, Spitze. a/b = Lage der Mitte (aussen/hoch), c/e = Lage der Spitze, je in Wedellaengen."""
    d = Vector((math.cos(yaw), math.sin(yaw), 0)); s = Vector((-d.y, d.x, 0)); L = length
    B = d * 0.03; M = d * (a * L) + UP * (b * L); T = d * (c * L) + UP * (e * L)
    sag, ridge = 0.05 * L, 0.035 * L
    verts = [B - s * 0.018, B + s * 0.018, B + UP * 0.035,                                  # 0 L0, 1 R0, 2 S0
             M - s * (width / 2) - UP * sag, M + s * (width / 2) - UP * sag, M + UP * ridge,  # 3 L1, 4 R1, 5 S1
             T]                                                                              # 6
    faces = [(0, 1, 2), (0, 2, 5, 3), (2, 1, 4, 5), (1, 0, 3, 4), (3, 5, 6), (5, 4, 6), (4, 3, 6)]
    _polys(mb, verts, faces, mat)

# --- Bodenbewuchs ----------------------------------------------------------------------------
def fern(name="SM_Env_FernA", seed=21, upright=False):
    """Farn aus 5 Wedeln (50 Dreiecke). Flach und breit (A, ca. 0.5 m hoch) oder aufrecht (B, ca. 0.8 m)."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 5
    for i in range(n):
        yaw = i / n * math.tau + rng.uniform(-0.25, 0.25)
        mat = "PAL_Grass" if i % 2 else "PAL_PinNeedleLite"
        if upright:
            L = rng.uniform(0.82, 0.94)                                     # Fontaene: Mitte hoch, Spitze haengt ueber
            _frond(mb, yaw, L, L * 0.22, rng.uniform(0.20, 0.26), rng.uniform(0.78, 0.86), rng.uniform(0.60, 0.72), rng.uniform(0.52, 0.66), mat)
        else:
            L = rng.uniform(0.60, 0.78)
            _frond(mb, yaw, L, L * 0.28, 0.42, rng.uniform(0.50, 0.62), rng.uniform(0.92, 1.0), rng.uniform(0.22, 0.36), mat)
    return mb.build_object(name)

def flower_patch(name="SM_Env_FlowerPatchA", seed=31, count=5, head_sides=4, head_mat="PAL_CrateStencil", leaves=2):
    """Wiesenblumen-Bueschel: duenne Dreikant-Stiele, Blueten als umgekehrte Pyramiden (flache Oberseite liest sich
    von oben als Farbtupfer), dazu ein paar Blattkeile. Ca. 0.3 m hoch."""
    rng = random.Random(seed); mb = MeshBuilder()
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
        _polys(mb, verts, faces, head_mat)
    for i in range(leaves):                                                # Blattkeile am Fuss (je 4 Dreiecke)
        ang = rng.uniform(0, math.tau); d = Vector((math.cos(ang), math.sin(ang), 0)); s = Vector((-d.y, d.x, 0))
        L = rng.uniform(0.13, 0.18)
        _polys(mb, [d * 0.01 - s * 0.03, d * 0.01 + s * 0.03, d * (L * 0.45) + UP * 0.075, d * L + UP * 0.02],
               [(0, 1, 2), (0, 2, 3), (2, 1, 3), (1, 0, 3)], "PAL_PinNeedleLite")
    return mb.build_object(name)

def mushrooms(name="SM_Env_MushroomsA", seed=41, cap_mat="PAL_MetalRust"):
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
    mb.lump(0.2, scale=(1.5, 0.8, 0.42), loc=(c.x, 0.03, c.z + r0 * 0.93), mat="PAL_PinNeedleLite", subdiv=1, jitter=0.14, rng=rng)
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
    zwei Aeste, kantige Krone aus 5 Lumps in hellerem Gruen als die Tannen."""
    rng = random.Random(seed); mb = MeshBuilder()
    base = Vector((0, 0, 0)); top = Vector((0.16, 0.06, 5.3)); rb, rt = 0.125, 0.05
    rad = lambda t: rb + (rt - rb) * t
    _stick(mb, base, top, rb, rt, "PAL_CrateStencil", segs=6)
    for t in (0.07, 0.22, 0.36, 0.48):                                     # Rindenbaender, 4 mm vor der Oberflaeche
        w = 0.035 / (top - base).length
        _stick(mb, base.lerp(top, t - w), base.lerp(top, t + w), rad(t - w) + 0.004, rad(t + w) + 0.004, "PAL_WoodCharred", segs=6)
    crown = [((0.14, 0.05, 4.95), 1.15, (1.0, 1.0, 1.45), "PAL_Grass"),
             ((-0.72, 0.28, 4.05), 0.85, (1.0, 1.0, 1.0), "PAL_PinNeedleLite"),
             ((0.80, -0.30, 4.35), 0.90, (1.0, 1.0, 1.0), "PAL_PinNeedleLite"),
             ((0.00, -0.62, 5.20), 0.80, (1.0, 1.0, 1.1), "PAL_Grass"),
             ((0.22, 0.30, 6.05), 0.78, (1.0, 1.0, 1.15), "PAL_Grass")]
    for c, r, sc, mat in crown:
        mb.lump(r, scale=sc, loc=c, mat=mat, subdiv=1, jitter=0.16, rng=rng)
    for t, ci in ((0.50, 1), (0.57, 2)):                                   # Aeste enden im Inneren ihres Lumps
        s = base.lerp(top, t)
        _stick(mb, s, Vector(crown[ci][0]) + UP * 0.05, 0.045, 0.022, "PAL_CrateStencil", segs=4)
    return mb.build_object(name)

def fir_far(name="SM_Env_FirFar", seed=91, height=11.0):
    """Sehr billige Fern-Tanne (34 Dreiecke): Dreikant-Stamm und 3 gestapelte Sechskant-Kegel, Gruentoene wie SM_Env_FirA."""
    rng = random.Random(seed); mb = MeshBuilder()
    mb.cone(0.26, 0.0, height * 0.36, loc=(0, 0, 0), mat="PAL_Bark", segs=3, flat=True)
    z = height * 0.2; r = height * 0.235
    for i, (mat, frac) in enumerate((("PAL_PinNeedleDark", 0.58), ("PAL_PinNeedle", 0.64), ("PAL_PinNeedleLite", 1.0))):
        h = (height - z) * frac
        mb.cone(r, 0.0, h, loc=(0, 0, z), mat=mat, segs=6, flat=True, rot=Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z"))
        z += h * 0.52; r *= 0.74
    return mb.build_object(name)

def make_all():
    """Alle Natur-Kleinmodelle in fester Reihenfolge (Name -> Objekt)."""
    obs = [fern("SM_Env_FernA", seed=21, upright=False), fern("SM_Env_FernB", seed=22, upright=True),
           flower_patch("SM_Env_FlowerPatchA", seed=31, count=5, head_sides=4, head_mat="PAL_CrateStencil", leaves=2),
           flower_patch("SM_Env_FlowerPatchB", seed=32, count=7, head_sides=3, head_mat="PAL_SignalRed", leaves=0),
           stump(), log(), mushrooms(), birch(), snag(), fir_far()]
    return {o.name: o for o in obs}

# Tri-Budgets (Obergrenzen) fuer die Pruefung im Export-Skript
BUDGET = {"SM_Env_FernA": 60, "SM_Env_FernB": 60, "SM_Env_FlowerPatchA": 60, "SM_Env_FlowerPatchB": 60,
          "SM_Env_MushroomsA": 60, "SM_Env_StumpA": 200, "SM_Env_LogA": 200, "SM_Env_BirchA": 400, "SM_Env_SnagA": 400,
          "SM_Env_FirFar": 40}
