"""Asset-Definitionen fuer die Stil-Szene (M2-Vorlauf). Jede Funktion gibt ein Objekt mit Pivot gemaess Konvention zurueck.
Aufruf ueber tools/blender/build_style_scene.py."""
import math, os, random, zlib
import bmesh
import surfacekit as surf
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_stone import chip_stone, moss_pad, fit_box
from assets_crate import supply_crate
from assets_vehicle import pickup

# Stil-Variante fuer Vegetation/Felsen: faceted (Standard) | smooth | puffy  (Umgebungsvariable SMSP_STYLE)
STYLE = os.environ.get("SMSP_STYLE", "faceted")

# --- Umgebung ------------------------------------------------------------------------------
def pine(name="SM_Env_PineA", seed=1, height=8.5, tiers=4):
    """Gestufte, facettierte Kiefer. Pivot Boden-Mitte."""
    rng = random.Random(seed); mb = MeshBuilder()
    trunk_h = height * 0.32
    if STYLE == "puffy":
        mb.cone(0.26, 0.16, trunk_h + 0.5, loc=(0, 0, 0), mat="PAL_Bark", segs=10)
        z = trunk_h * 0.8; r = height * 0.2
        shades = ["PAL_PinNeedleDark", "PAL_PinNeedle", "PAL_PinNeedle", "PAL_PinNeedleLite", "PAL_PinNeedleLite"]
        for i in range(tiers):
            hz = r * 0.55
            mb.lump(r, scale=(1, 1, 0.55), loc=(0, 0, z + hz * 0.5), mat=shades[min(i, 4)], subdiv=2, jitter=0.05, rng=rng, flat=False)
            z += hz * 1.05; r *= 0.78
        mb.lump(r * 0.9, scale=(1, 1, 1.2), loc=(0, 0, z + r * 0.6), mat=shades[-1], subdiv=2, jitter=0.04, rng=rng, flat=False)
        return mb.build_object(name)
    flat = STYLE == "faceted"; segs = 7 if flat else 14
    mb.cone(0.24, 0.13, trunk_h + 0.4, loc=(0, 0, 0), mat="PAL_Bark", segs=segs, flat=flat)
    z = trunk_h * 0.7; r = height * 0.24
    shades = ["PAL_PinNeedleDark", "PAL_PinNeedle", "PAL_PinNeedle", "PAL_PinNeedleLite"]
    for i in range(tiers):
        h = (height - z) * (0.55 if i < tiers - 1 else 1.0)
        top_r = 0.0 if i == tiers - 1 else r * 0.18
        rot = Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z")
        mb.cone(r, top_r, h, loc=(rng.uniform(-.05, .05), rng.uniform(-.05, .05), z), mat=shades[min(i, 3)],
                segs=segs, flat=flat, rot=rot, jitter=r * 0.06 if flat else 0.0, rng=rng)
        z += h * 0.55; r *= 0.74
    return mb.build_object(name)

# --- Tannen (SM_Env_FirA/B/C): freier Stamm, Krone aus haengenden, gezackten Astkragen --------------------
def _island(mb, verts, faces):
    """Eigene geschlossene Insel; faces = [(Indizes, Material)], flach schattiert, Material je Flaeche."""
    tb = bmesh.new(); vs = [tb.verts.new(Vector(v)) for v in verts]
    for idx, mat in faces:
        f = tb.faces.new([vs[i] for i in idx]); f.material_index = mb._mat_index(mat); f.smooth = False
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces)
    tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)

def _axis(pts, z):
    """Punkt auf der geknickten Stammachse in Hoehe z; pts = [(x, y, z), ...] aufsteigend."""
    for a, b in zip(pts[:-1], pts[1:]):
        if z <= b[2]:
            return Vector(a).lerp(Vector(b), max(0.0, (z - a[2]) / (b[2] - a[2])))
    return Vector(pts[-1])

def _fir_trunk(mb, rng, axis, rings, segs=7):
    """Stamm als eine Insel: Ringe [(z, r)] entlang der Achse, unterster Ring unregelmaessig (Wurzelanlauf), oben Spitze."""
    verts = []; faces = []; yaw = rng.uniform(0, math.tau)
    for j, (z, r) in enumerate(rings[:-1]):
        c = _axis(axis, z)
        for k in range(segs):
            a = yaw + k / segs * math.tau; rr = r * (rng.uniform(0.86, 1.22) if j == 0 else rng.uniform(0.95, 1.05))
            verts.append(c + Vector((math.cos(a) * rr, math.sin(a) * rr, 0)))
    verts.append(_axis(axis, rings[-1][0])); top = len(verts) - 1; nr = len(rings) - 1
    faces.append((list(range(segs))[::-1], "PAL_Bark"))
    for j in range(nr - 1):
        for k in range(segs):
            a, b = j * segs + k, j * segs + (k + 1) % segs
            faces.append(((a, b, b + segs), "PAL_Bark")); faces.append(((a, b + segs, a + segs), "PAL_Bark"))
    for k in range(segs):
        faces.append((((nr - 1) * segs + k, (nr - 1) * segs + (k + 1) % segs, top), "PAL_Bark"))
    _island(mb, verts, faces)

TRUNK_SINK = 0.18      # m: so tief reicht der Stammfuss der Tannen unter den Pivot (am Hang schwebt die Talseite sonst)
TRUNK_FLARE = (1.50, 1.36, 1.12)   # Wurzelanlauf: Stammradius im Boden, an der Bodenlinie, 0.22 m darueber (Vielfache des Radius ueber dem Anlauf)
ROOT_REACH = (0.26, 0.36)          # m: so weit reicht ein Wurzelruecken an der Bodenlinie ueber den Stammfuss hinaus (kurz und kraeftig)
TRUNK_STEP = 0.85                  # m: etwa so hoch ist ein Rindenfeld im kahlen Stamm
STUB_MAX = 0.30                    # m: laengster Aststummel, gemessen ab Stammoberflaeche

def _trunk_r(rings, z):
    """Stammradius in Hoehe z zwischen dem Ring ueber dem Anlauf und dem Kronenansatz (rings wie bei _bark_trunk)."""
    (_, _), (z1, r1), (z2, r2), _ = rings
    return r1 + (r2 - r1) * min(1.0, max(0.0, (z - z1) / (z2 - z1)))

def _bark_trunk(mb, rng, axis, rings, segs, crown_z, mat="PAL_Bark", roots=4):
    """Stamm mit Wurzelanlauf und kantiger Rinde, nur ein Material (Handtest 22.12.2026: die dunklen Borkenstreifen wirkten im
    Spiel als grosse schwarze Flaechen, die Wurzeln als lange, flache Zacken).
    rings = [(z Fuss, r Fuss), (z, r ueber dem Anlauf), (z, r am Kronenansatz), (z Spitze, 0)] wie bei _fir_trunk. Daraus:
    Wurzelanlauf = der Stammfuss selbst wird breiter (TRUNK_FLARE, Fussring TRUNK_SINK unter dem Boden), an `roots` Ecken leicht
    ausgestellt. Darueber alle TRUNK_STEP ein Ring im kahlen Stamm, jeder gegen den vorigen um eine halbe Feldbreite verdreht, etwas
    dicker oder duenner und versetzt: die Felder werden zu gegenlaeufigen Dreiecken, flaches Shading gliedert die Rinde ohne zweites Material.
    An jeder ausgestellten Ecke ein Wurzelruecken: Keil mit dreieckigem Querschnitt und Grat, der ROOT_REACH weit reicht und
    stumpf in den Boden abtaucht (Grundflaeche TRUNK_SINK unter dem Boden, darum an der Bodenlinie noch breit).
    Eine Insel fuer den Stamm, je eine je Wurzel (10 Dreiecke)."""
    (z0, r0), (z1, r1), (z2, r2), (zt, _) = rings; yaw = rng.uniform(0, math.tau); half = math.pi / segs
    lobes = sorted({round(i * segs / roots) % segs for i in range(roots)})
    sh = lambda f: Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0)) * (f * r1)
    R = lambda z: _trunk_r(rings, z); zl = z1 + 0.15; nm = max(2, round((z2 - zl) / TRUNK_STEP) - 1)
    # (z, Radius, Ausstellung der Wurzelecken, Verdrehung in halben Feldbreiten, Versatz)
    spec = [(-TRUNK_SINK, r1 * TRUNK_FLARE[0], 0.10, 0.0, None), (0.03, r1 * TRUNK_FLARE[1], 0.10, 0.0, None),
            (0.22, r1 * TRUNK_FLARE[2], 0.04, 0.15, None), (zl, r1, 0.0, -0.5, None)]
    for i in range(nm):                                                    # kahler Stamm: Ringe abwechselnd verdreht, dicker/duenner, versetzt
        z = zl + (z2 - zl) * (i + 1 + rng.uniform(-0.18, 0.18)) / (nm + 1)
        spec.append((z, R(z) * (1.07, 0.96)[i % 2], 0.0, (0.5, -0.5)[i % 2] + rng.uniform(-0.15, 0.15), sh(0.16)))
    spec.append((z2, r2, 0.0, (0.5, -0.5)[nm % 2], None))
    verts = []; ang = []; rad = []
    for j, (z, r, lobe, twist, off) in enumerate(spec):
        c = _axis(axis, max(z, axis[0][2])) + (off or Vector()); c.z = z; row = []; rr_row = []
        for k in range(segs):
            a = yaw + twist * half + k / segs * math.tau; rr = r * ((1 + lobe) if k in lobes else (1 - lobe * 0.3)) * rng.uniform(0.96, 1.05)
            verts.append(c + Vector((math.cos(a) * rr, math.sin(a) * rr, 0))); row.append(a); rr_row.append(rr)
        ang.append(row); rad.append(rr_row)
    verts.append(_axis(axis, zt)); top = len(verts) - 1; nr = len(spec)
    faces = [(list(range(segs))[::-1], mat)]
    for j in range(nr - 1):
        flip = spec[j + 1][3] < spec[j][3]                                  # Diagonale gegen die Verdrehung: kurze Kante, klare Facetten
        for k in range(segs):
            a, b = j * segs + k, j * segs + (k + 1) % segs
            if flip: faces.append(((a, b, a + segs), mat)); faces.append(((b, b + segs, a + segs), mat))
            else: faces.append(((a, b, b + segs), mat)); faces.append(((a, b + segs, a + segs), mat))
    for k in range(segs):
        faces.append((((nr - 1) * segs + k, (nr - 1) * segs + (k + 1) % segs, top), mat))
    _island(mb, verts, faces)
    P = lambda aa, r, z, lat=0.0: Vector((math.cos(aa) * r - math.sin(aa) * lat, math.sin(aa) * r + math.cos(aa) * lat, z))
    f = r1 / 0.25                                                          # Wurzeln wachsen mit dem Stamm
    for k in lobes:
        a = ang[1][k] + rng.uniform(-0.10, 0.10); rg = rad[1][k]; reach = rng.uniform(*ROOT_REACH) * (0.85 + 0.15 * f)
        h0 = rng.uniform(0.46, 0.62) * (0.8 + 0.2 * f); w0 = rng.uniform(0.17, 0.21) * f; w1 = w0 * rng.uniform(0.95, 1.1)
        rk = rg + reach * 0.62; hk = rng.uniform(0.15, 0.20); bend = rng.uniform(-0.05, 0.05); ri = r1 * 0.55
        v = [P(a, ri, h0), P(a, ri, -TRUNK_SINK, -w0), P(a, ri, -TRUNK_SINK, w0),                    # im Stamm: Grat, Grundflaeche links/rechts
             P(a, rk, hk, bend), P(a, rk, -TRUNK_SINK, bend - w1), P(a, rk, -TRUNK_SINK, bend + w1),   # Knie kurz vor dem Abtauchen
             P(a, rg + reach * 1.30, -TRUNK_SINK, bend * 2)]                                         # Nase unter dem Boden
        _island(mb, v, [((0, 2, 1), mat), ((0, 1, 4, 3), mat), ((0, 3, 5, 2), mat), ((1, 2, 5, 4), mat),
                        ((3, 4, 6), mat), ((3, 6, 5), mat), ((4, 5, 6), mat)])

def _stub(mb, rng, p, yaw, ln, r=0.07, mat="PAL_Bark", end=None, inner=0.0):
    """Toter Aststummel (14 Dreiecke): Dreikant mit Knick, beginnt in der Stammachse (inner = Stammradius dort), steigt leicht
    an und bricht nach `ln` ab der Stammoberflaeche stumpf ab. Kein eigenes Material fuer die Bruchflaeche: jede Flaeche mehr
    kostet bei 45 000 Tannen Zeichenaufrufe. Kein langer Dorn: ln hoechstens STUB_MAX."""
    p = Vector(p); d = Vector((math.cos(yaw), math.sin(yaw), 0)); s = Vector((-d.y, d.x, 0)); U = Vector((0, 0, 1))
    ln = min(ln, STUB_MAX); L = inner + ln; up = rng.uniform(0.22, 0.38)
    pts = [p, p + d * (inner + ln * 0.5) + U * (inner * 0.12 + ln * up * 0.35), p + d * L + U * (inner * 0.12 + ln * up) + s * (ln * rng.uniform(-0.15, 0.15))]
    rad = (r, r * 0.80, r * 0.52); verts = []; roll = rng.uniform(0, 2.0)
    for q, rr in zip(pts, rad):
        for k in range(3):
            a = roll + k * math.tau / 3
            verts.append(q + (s * math.cos(a) + U * math.sin(a)) * rr)
    faces = [((2, 1, 0), mat), ((6, 7, 8), end or mat)]
    for i in range(2):
        for k in range(3):
            a, b = i * 3 + k, i * 3 + (k + 1) % 3
            faces.append(((a, b, b + 3), mat)); faces.append(((a, b + 3, a + 3), mat))
    _island(mb, verts, faces)

def _fir_tier(mb, rng, c, apex, R, droop, n, top, accent=None, accent_p=0.0, shoulder=True, gap=None, tilt=0.0, ecc=0.0,
              ratio=(1.0, 0.74), notch=(0.56, 0.2), under="PAL_PinNeedleDark"):
    """Ein Astkragen: Spitze `apex` und Ansatz `c` auf der Stammachse, aussen n Zipfel (abwechselnd lang/kurz), die um
    `droop` unter den Ansatz haengen, dazwischen eingezogene, hoeher liegende Kerben. Oberseite `top` (einzelne Zipfel
    `accent`), Unterseite dunkel. gap = (Winkel, Breite): in diesem Sektor fehlen die Aeste fast ganz."""
    c, apex = Vector(c), Vector(apex); h = (apex - c).length; yaw = rng.uniform(0, math.tau); step = math.tau / n
    ta = rng.uniform(0, math.tau); rot = Matrix.Rotation(tilt, 3, Vector((math.cos(ta), math.sin(ta), 0)))
    ea = rng.uniform(0, math.tau); off = Vector((math.cos(ea), math.sin(ea), 0)) * ecc
    def cut(a):
        if gap is None: return 1.0
        d = abs((a - gap[0] + math.pi) % math.tau - math.pi)
        return 0.26 if d < gap[1] / 2 else 1.0
    def pt(a, r, z, o=1.0): return c + rot @ (Vector((math.cos(a) * r, math.sin(a) * r, z)) + off * o)
    S, T, N, lite = [], [], [], []
    for k in range(n):
        a = yaw + (k + rng.uniform(-0.13, 0.13)) * step; g = cut(a)
        f = ratio[k % 2] * rng.uniform(0.93, 1.07) * g
        T.append(pt(a, R * f, -droop * min(f, 1.05) - (0.0 if g == 1.0 else droop * 0.1)))
        an = yaw + (k + 0.5 + rng.uniform(-0.08, 0.08)) * step; gn = min(g, cut(an))
        N.append(pt(an, R * notch[0] * rng.uniform(0.92, 1.08) * gn, -droop * notch[1]))
        S.append(pt(a, R * 0.36 * rng.uniform(0.9, 1.1) * (0.6 + 0.4 * g), h * rng.uniform(0.27, 0.34), 0.5))
        lite.append(accent is not None and g == 1.0 and rng.random() < accent_p)
    verts = [apex, c]; faces = []
    if shoulder:
        verts += S + T + N; s0, t0, n0 = 2, 2 + n, 2 + 2 * n
        for k in range(n):
            k1 = (k + 1) % n
            faces.append(((0, s0 + k, s0 + k1), top))
            faces.append(((s0 + k, t0 + k, n0 + k), accent if lite[k] else top))
            faces.append(((s0 + k, n0 + k, s0 + k1), top))
            faces.append(((s0 + k1, n0 + k, t0 + k1), accent if lite[k1] else top))
    else:
        verts += T + N; t0, n0 = 2, 2 + n
        for k in range(n):
            k1 = (k + 1) % n
            faces.append(((0, t0 + k, n0 + k), accent if lite[k] else top)); faces.append(((0, n0 + k, t0 + k1), top))
    for k in range(n):
        faces.append(((1, n0 + k, t0 + k), under)); faces.append(((1, t0 + (k + 1) % n, n0 + k), under))
    _island(mb, verts, faces)

D_, M_, L_ = "PAL_PinNeedleDark", "PAL_PinNeedle", "PAL_PinNeedleLite"

def _bough(mb, rng, root, yaw, L, w, droop, top, tip, under=D_, detail=2, arch=0.17):
    """Ein Tannenast mit Nadelbehang als flache, geschlossene Insel: Ansatz `root` in der Stammachse, nach aussen breiter,
    First in der Mitte (Dachform), die Spitze haengt um droop * L. detail 2 (10 Dreiecke): zwei ungleiche Seitenzipfel, die
    tiefer haengen als der First; detail 1 (6 Dreiecke): Raute mit First. Oberseite `top`, die Flaechen zur Spitze hin `tip`
    (junge, helle Triebe), Unterseite `under` (dunkel: so liest sich der Ast von unten und im Kroneninneren schattig)."""
    root = Vector(root); d = Vector((math.cos(yaw), math.sin(yaw), 0)); s = Vector((-d.y, d.x, 0)); U = Vector((0, 0, 1))
    def P(t, lat=0.0, dz=0.0): return root + d * (L * t) + s * lat + U * (-droop * L * t ** 1.5 + dz)
    if detail >= 2:
        tl, tr = rng.uniform(0.54, 0.74), rng.uniform(0.54, 0.74); wl, wr = w * rng.uniform(0.40, 0.58), w * rng.uniform(0.40, 0.58)
        v = [P(0), P(0.42, 0, arch * L), P(1.0, rng.uniform(-0.10, 0.10) * w), P(0.2, 0.24 * w, -0.02 * L), P(0.2, -0.24 * w, -0.02 * L),
             P(tl, wl, -0.12 * L), P(tr, -wr, -0.12 * L)]
        f = [((0, 3, 1), top), ((0, 1, 4), top), ((3, 5, 1), top), ((1, 6, 4), top), ((5, 2, 1), tip), ((1, 2, 6), tip),
             ((0, 5, 3), under), ((0, 2, 5), under), ((0, 6, 2), under), ((0, 4, 6), under)]
    else:
        v = [P(0), P(0.45, 0, arch * L), P(1.0, rng.uniform(-0.08, 0.08) * w), P(rng.uniform(0.45, 0.6), 0.5 * w, -0.05 * L),
             P(rng.uniform(0.45, 0.6), -0.5 * w, -0.05 * L)]
        f = [((0, 3, 1), top), ((3, 2, 1), tip), ((0, 1, 4), top), ((1, 2, 4), tip), ((0, 2, 3), under), ((0, 4, 2), under)]
    _island(mb, v, f)

def _fir_core(mb, rng, c, apex, r, hang, n=5, mat=D_):
    """Dunkler Kern einer Astetage: kleiner, haengender Kragen dicht am Stamm (n Ecken, 2 n Dreiecke). Er schliesst die Luecken
    zwischen den Astansaetzen, damit die Krone innen dunkel und nicht durchsichtig ist; der Stamm darueber bleibt frei."""
    c, apex = Vector(c), Vector(apex); yaw = rng.uniform(0, math.tau); verts = [apex, c]
    for k in range(n):
        a = yaw + (k + rng.uniform(-0.15, 0.15)) / n * math.tau; f = rng.uniform(0.85, 1.12)
        verts.append(c + Vector((math.cos(a) * r * f, math.sin(a) * r * f, -hang * f)))
    faces = [((0, 2 + k, 2 + (k + 1) % n), mat) for k in range(n)] + [((1, 2 + (k + 1) % n, 2 + k), mat) for k in range(n)]
    _island(mb, verts, faces)

# Tannen. Je Variante: Hoehe, Stammachse, Stammringe (z, r), Aststummel (z, Laenge ab Stammoberflaeche), Wurzelruecken und die Krone: `crown` = (unterste Etage z,
# oberste Etage z, Anzahl Etagen), `radius` = (groesster Radius, Radius der obersten Etage, Form-Exponent: > 1 schlank, < 1
# bauchig), `boughs` = Aeste je Etage (unten, oben), `droop` = Haengen der Astspitzen in Astlaengen (unten, oben),
# `fine` = so viele Etagen von unten bekommen Aeste mit Seitenzipfeln und einen dunklen Kern, `skip` = Anteil fehlender Aeste,
# `lop` = (Richtung rad, Staerke): auf dieser Seite sind die Aeste laenger (einseitig gewachsene Krone),
# `gap` = (Etagen, Richtung rad, Breite rad): in diesem Sektor fehlen die Aeste dieser Etagen ganz.
FIRS = {
    # A: hoher, schlanker Altbaum, Krone ab 3.9 m (Astspitzen bis etwa 3.2 m)
    "A": dict(seed=11, height=11.1, axis=[(0, 0, -0.05), (0, 0, 0.5), (0.07, 0.03, 3.9), (-0.08, 0.10, 11.1)],
              rings=[(-0.05, 0.33), (0.45, 0.25), (4.1, 0.19), (10.6, 0.0)], segs=7, stubs=[(1.25, 0.20), (2.0, 0.28), (2.7, 0.30), (3.3, 0.22)], roots=4, old_stubs=3,
              crown=(3.95, 9.5, 10), radius=(1.85, 0.62, 0.85), boughs=(7, 5), droop=(0.46, 0.30), fine=7, skip=0.08,
              lop=(0.6, 0.10), gap=None),
    # B: breiter, voller Baum, Krone ab 3.2 m (Astspitzen bis etwa 2.3 m)
    "B": dict(seed=23, height=14.0, axis=[(0, 0, -0.05), (0, 0, 0.5), (-0.04, 0.05, 3.2), (0.08, -0.06, 14.0)],
              rings=[(-0.05, 0.38), (0.5, 0.29), (3.5, 0.24), (13.4, 0.0)], segs=7, stubs=[(1.1, 0.22), (1.7, 0.30), (2.2, 0.20), (2.7, 0.28)], roots=4, old_stubs=4,
              crown=(3.25, 12.1, 11), radius=(3.30, 0.80, 0.85), boughs=(8, 5), droop=(0.42, 0.28), fine=8, skip=0.06,
              lop=(4.0, 0.08), gap=None),
    # C: juenger, schmal, schief, lueckige Krone (auf einer Seite fehlen zwei Etagen)
    "C": dict(seed=37, height=8.0, axis=[(0, 0, -0.05), (0, 0, 0.4), (0.12, 0.02, 2.4), (0.85, 0.14, 8.0)],
              rings=[(-0.05, 0.27), (0.4, 0.20), (2.6, 0.155), (7.7, 0.0)], segs=6, stubs=[(1.05, 0.18), (1.6, 0.28), (2.15, 0.22)], roots=3, old_stubs=2,
              crown=(2.6, 6.75, 8), radius=(1.50, 0.50, 0.9), boughs=(6, 5), droop=(0.48, 0.30), fine=5, skip=0.10,
              lop=(2.4, 0.16), gap=((2, 3), -0.9, 2.6)),
}

def fir_whorls(v):
    """Etagen einer Tanne aus der Variantenbeschreibung: [(z, Radius, Aeste, Haengen, Anteil t 0..1)], unten weit, oben eng."""
    z0, z1, nw = v["crown"]; R0, R1, p = v["radius"]; out = []
    for i in range(nw):
        t = i / (nw - 1); z = z0 + (z1 - z0) * (1.3 * t - 0.3 * t * t)                 # Abstand nimmt nach oben ab
        R = R1 + (R0 - R1) * (1 - t) ** p
        if i == 0: R *= 0.9                                                          # unterste Etage etwas kuerzer (abgestorbene Aeste)
        out.append((z, R, round(v["boughs"][0] + (v["boughs"][1] - v["boughs"][0]) * t), v["droop"][0] + (v["droop"][1] - v["droop"][0]) * t, t))
    return out

def fir(name="SM_Env_FirA", variant="A"):
    """Tanne mit sichtbarem Stamm: breiter Stammfuss mit kurzen Wurzelruecken, kantig verdrehte Rinde, tote Aststummel (_bark_trunk, _stub;
    der Stammfuss reicht TRUNK_SINK unter den Pivot), darueber Astetagen aus einzelnen, haengenden Aesten
    (_bough): ungleich lang, von Etage zu Etage versetzt, einzelne fehlen, dazwischen sieht man den Stamm. Unterseiten und
    Kern dunkel, Oberseiten mittel, Astspitzen und Wipfel hell. Varianten siehe FIRS. Pivot Boden-Mitte."""
    v = FIRS[variant]; rng = random.Random(v["seed"]); mb = MeshBuilder(); axis = v["axis"]
    for _ in range(1 + (len(v["rings"]) - 1) * v["segs"] + 1 + 2 * v["old_stubs"]): rng.random()   # Verbrauch wie der fruehere Stamm: die Krone bleibt gleich
    trng = random.Random(v["seed"] + 500)                                      # Stamm, Wurzeln und Stummel wuerfeln fuer sich
    _bark_trunk(mb, trng, axis, v["rings"], v["segs"], v["crown"][0], roots=v["roots"])
    yaw = trng.uniform(0, math.tau)
    for z, ln in v["stubs"]:                                                   # tote Aststummel im kahlen Stammbereich
        yaw += trng.uniform(1.7, 2.9)
        _stub(mb, trng, _axis(axis, z), yaw, ln, inner=_trunk_r(v["rings"], z))
    wh = fir_whorls(v); yaw0 = rng.uniform(0, math.tau); H = v["height"]
    for i, (z, R, n, droop, t) in enumerate(wh):
        last = i + 1 == len(wh); dz = (H - z) if last else (wh[i + 1][0] - z)
        step = math.tau / n; yaw0 += step * 0.5 + rng.uniform(-0.2, 0.2)
        if i >= v["fine"]:                                                          # Wipfel: dichte, gezackte Kragen bis zur Spitze
            _fir_tier(mb, rng, _axis(axis, z), _axis(axis, H if last else z + dz * 1.7), R, droop * R, n, L_ if last or t > 0.85 else M_,
                      L_, 0.5, shoulder=False, ratio=(1.0, 0.72), notch=(0.5, 0.25), tilt=rng.uniform(0.0, 0.08))
            continue
        _fir_core(mb, rng, _axis(axis, z - 0.05), _axis(axis, z + dz * 0.8), R * 0.42, R * 0.18)
        missing = rng.randrange(n) if rng.random() < v["skip"] * n else -1          # hoechstens ein fehlender Ast je Etage
        for k in range(n):
            a = yaw0 + (k + rng.uniform(-0.18, 0.18)) * step
            if k == missing: continue
            if v["gap"] and i in v["gap"][0] and abs((a - v["gap"][1] + math.pi) % math.tau - math.pi) < v["gap"][2] / 2: continue
            f = (1.0, 0.80)[k % 2] * rng.uniform(0.90, 1.10) * (1 + v["lop"][1] * math.cos(a - v["lop"][0]))
            L = R * f; w = 2 * L * 0.85 * math.tan(math.pi / n) * rng.uniform(0.85, 1.05)
            top = M_ if t > 0.12 or rng.random() < 0.4 else D_
            tip = L_ if rng.random() < 0.25 + 0.6 * t else M_ if top == M_ else D_
            _bough(mb, rng, _axis(axis, z + rng.uniform(-0.12, 0.12) * dz), a, L, w, droop * rng.uniform(0.85, 1.2), top, tip,
                   detail=2 if t < 0.5 else 1)
    return mb.build_object(name)

def _pad(mb, pts, mat, lift=0.045, sink=0.03, shrink=0.8, out=None, rng=None):
    """Flaches Polster (Moos) auf einer ebenen Flaeche: Oberseite eingezogen und um `lift` angehoben, Rand faellt schraeg ab,
    Unterseite steckt um `sink` im Traeger. Eine geschlossene Insel. out = Richtung, in die die Oberseite zeigen soll."""
    pts = [Vector(p) for p in pts]; n = len(pts); C = sum(pts, Vector()) / n; N = Vector()
    for i in range(n):
        p, q = pts[i], pts[(i + 1) % n]
        N += Vector(((p.y - q.y) * (p.z + q.z), (p.z - q.z) * (p.x + q.x), (p.x - q.x) * (p.y + q.y)))
    N.normalize()
    if out is not None and N.dot(Vector(out)) < 0: N = -N
    j = (lambda: rng.uniform(0.86, 1.08)) if rng else (lambda: 1.0)
    top = [C + (p - C) * shrink * j() + N * lift for p in pts]
    mid = [C + (p - C) * min(shrink + 0.16, 0.97) + N * (lift * 0.3) for p in pts]
    bot = [C + (p - C) * min(shrink + 0.16, 0.97) - N * sink for p in pts]
    faces = [(list(range(n)), mat), (list(range(2 * n, 3 * n))[::-1], mat)]
    for r in (0, 1):
        for k in range(n):
            a, b = r * n + k, r * n + (k + 1) % n
            faces.append(((a, b, b + n, a + n), mat))
    _island(mb, top + mid + bot, faces)

# Hoehenstufen eines Findlings: (Hoehe, Radius, Streuung) je Ring, in Anteilen. Unten am breitesten, Schulter = Fase der Oberkante.
BOULDER = ((0.0, 1.0, 0.10), (0.40, 0.96, 0.09), (0.82, 0.76, 0.08), (1.0, 0.56, 0.07))
BLOCK = ((0.0, 1.0, 0.12), (0.46, 0.97, 0.10), (0.86, 0.84, 0.07), (1.0, 0.66, 0.06))
PEBBLE = ((0.0, 1.0, 0.12), (0.62, 0.82, 0.10), (1.0, 0.46, 0.08))

def _boulder(mb, rng, c, rx, ry, h, n=7, levels=BOULDER, cuts=(), tilt=0.16, lean=(0.0, 0.0),
             mats=("PAL_RockDark", "PAL_Rock", "PAL_Ash")):
    """Facettierter Findling als eine geschlossene Insel: Ringe mit n Ecken, von Ring zu Ring um eine halbe Teilung
    versetzt (Dreiecksfacetten statt Drechselform), oben eine ebene, schraege Kappe. cuts = [(Richtung rad, Tiefe 0..1,
    Neigung rad)]: je eine ebene Bruchflaeche, die eine Seite abschlaegt. Material je Flaeche: mats = (Bruch und
    Unterseite, Flanke, Oberseite). Gibt die Ecken der Kappe zurueck (fuer ein Moospolster)."""
    c = Vector(c); tb = bmesh.new(); yaw = rng.uniform(0, math.tau)
    tx, ty = rng.uniform(-tilt, tilt), rng.uniform(-tilt, tilt); rings = []
    for j, (zf, rf, jit) in enumerate(levels):
        ring = []; last = j == len(levels) - 1
        for k in range(n):
            a = yaw + (k + 0.5 * (j % 2) + rng.uniform(-0.16, 0.16)) / n * math.tau; r = rf * (1 + rng.uniform(-jit, jit))
            x, y = math.cos(a) * rx * r, math.sin(a) * ry * r; z = h * zf
            if 0 < j and not last: z += h * rng.uniform(-0.06, 0.06)
            if last: z += tx * x + ty * y
            ring.append(tb.verts.new(c + Vector((x + lean[0] * zf, y + lean[1] * zf, z))))
        rings.append(ring)
    tb.faces.new(rings[0][::-1]); tb.faces.new(rings[-1])
    for j in range(len(rings) - 1):
        A, B = rings[j], rings[j + 1]
        for k in range(n):
            k1 = (k + 1) % n
            if j % 2 == 0: tb.faces.new((A[k], A[k1], B[k])); tb.faces.new((A[k1], B[k1], B[k]))
            else: tb.faces.new((A[k], A[k1], B[k1])); tb.faces.new((A[k], B[k1], B[k]))
    planes = []
    for ang, depth, slope in cuts:
        d = Vector((math.cos(ang), math.sin(ang), 0)); no = (d * math.cos(slope) + Vector((0, 0, math.sin(slope)))).normalized()
        co = c + Vector((d.x * rx, d.y * ry, 0)) * (1 - depth) + Vector((0, 0, h * 0.4))
        bmesh.ops.bisect_plane(tb, geom=list(tb.verts) + list(tb.edges) + list(tb.faces), dist=1e-5, plane_co=co, plane_no=no,
                               clear_outer=True)
        bmesh.ops.holes_fill(tb, edges=[e for e in tb.edges if len(e.link_faces) < 2], sides=0)
        planes.append((co, no))
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces); tb.normal_update()
    cap = max((f for f in tb.faces if f.normal.z > 0.7), key=lambda f: f.calc_center_median().z)
    cap_pts = [v.co.copy() for v in cap.verts]
    for f in tb.faces:
        broken = any(all(abs((v.co - co).dot(no)) < 1e-4 for v in f.verts) for co, no in planes)
        f.smooth = False
        f.material_index = mb._mat_index(mats[0] if broken or f.normal.z < -0.05 else mats[2] if f.normal.z > 0.5 else mats[1])
    tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)
    return cap_pts

# Felsen: Aussenmasse (min x, max x, min y, max y, Hoehe) wie die Modelle bis 21.12.2026. Die Felsen sind mit festen Lagen
# und Skalen gebacken, die Kollision rechnet mit der alten Huelle; der Neubau wird darum auf genau diese Masse gebracht.
ROCK_BOX = {"SM_Env_RockA": (-0.753, 0.951, -0.548, 0.566, 0.667), "SM_Env_RockB": (-1.346, 1.525, -1.120, 0.902, 1.152)}

def _slab(mb, rng, c, rx, ry, zb, zt, n=6, tilt=(0.0, 0.0), origin=(0.0, 0.0), flat_bottom=False, chamfer=0.16, under=0.0, jit=0.14,
          mats=("PAL_RockDark", "PAL_Rock", "PAL_Ash"), dark=0.34):
    """Kantige Gesteinsbank als eine geschlossene Insel: unregelmaessiges n-Eck als Prisma mit senkrechten Bruchflaechen und
    einer schmalen, schraegen Kante oben. zb / zt = Hoehe von Unter- und Oberflaeche am Schichtursprung `origin`; beide
    folgen der Schichtneigung `tilt` (dz/dx, dz/dy), so liegen gestapelte Baenke satt aufeinander. flat_bottom: Unterflaeche
    waagrecht (steht im Boden). under > 0: der Fuss ist um diesen Anteil eingezogen (Schattenfuge ueber der Bank darunter).
    Material: mats = (Bruch und Unterseite, Flanke, Oberseite); der Anteil `dark` der Flanken ist frischer, dunkler Bruch.
    Gibt die Ecken der Oberflaeche zurueck (fuer ein Moospolster)."""
    yaw = rng.uniform(0, math.tau); out = []
    for k in range(n):
        a = yaw + (k + rng.uniform(-0.24, 0.24)) / n * math.tau; r = 1 + rng.uniform(-jit, jit)
        out.append((c[0] + math.cos(a) * rx * r, c[1] + math.sin(a) * ry * r))
    cx = sum(x for x, _ in out) / n; cy = sum(y for _, y in out) / n
    def ring(f, z0, flat=False):
        pts = []
        for x, y in out:
            x, y = cx + (x - cx) * f, cy + (y - cy) * f
            pts.append(Vector((x, y, z0 + (0.0 if flat else tilt[0] * (x - origin[0]) + tilt[1] * (y - origin[1])))))
        return pts
    h = zt - zb; rings = [ring(1 - under, zb, flat_bottom)]
    if under > 0: rings.append(ring(1.0, zb + h * 0.28))
    rings += [ring(1.0, zt - h * chamfer * 1.2), ring(1 - chamfer, zt)]
    side = [mats[0] if rng.random() < dark else mats[1] for _ in range(n)]
    verts = [q for r in rings for q in r]; faces = [(list(range(n))[::-1], mats[0])]; nr = len(rings)
    for j in range(nr - 1):
        for k in range(n):
            a, b_ = j * n + k, j * n + (k + 1) % n
            faces.append(((a, b_, b_ + n, a + n), mats[1] if j == nr - 2 else mats[0] if (under > 0 and j == 0) else side[k]))
    faces.append((list(range((nr - 1) * n, nr * n)), mats[2]))
    _island(mb, verts, faces)
    return rings[-1]

def rock(name="SM_Env_RockA", seed=3, size=1.4):
    """Felsen, Pivot Boden-Mitte: kantiges Bruchgestein statt Klumpen oder Plattenstapel (assets_stone.chip_stone). Ein
    Felskopf, der an einer schraegen Kluft in zwei Bloecke zerfallen ist: beide sind an derselben Ebene geschnitten und
    stehen mit schmaler, dunkler Fuge buendig nebeneinander (keine Durchdringung), jeder mit eigenen, verschieden geneigten
    Bruchflaechen und eigener Hoehe. Daneben liegen abgebrochene Truemmer. Flanken mittel, frischer Bruch dunkel, Koepfe hell.
    Variante A (size < 2) traegt Moos auf beiden Koepfen, B ist der grosse Block mit einer dritten, angelehnten Scholle.
    Aussenmasse siehe ROCK_BOX (die Felsen sind gebacken, die Kollision rechnet mit dieser Huelle)."""
    rng = random.Random(seed); mb = MeshBuilder(); V = Vector
    if size < 2.0:
        jn = V((0.93, 0.26, 0.26)).normalized(); jc = V((0.16, 0.0, 0.3)); gap = 0.014
        t1 = chip_stone(mb, rng, (-0.26, 0.03), (1.20, 1.02, 0.72), cuts=11, yaw=0.35, keep=(0.62, 0.86), lean=(0.10, -0.13), world_cuts=[(jc - jn * gap, jn)])
        t2 = chip_stone(mb, rng, (0.50, -0.04), (0.98, 0.84, 0.47), cuts=8, yaw=-0.5, lean=(-0.10, 0.20), world_cuts=[(jc + jn * gap, -jn)])
        chip_stone(mb, rng, (0.80, -0.76), (0.36, 0.26, 0.20), cuts=4, lean=(0.22, 0.10), dark=0.5)
        chip_stone(mb, rng, (-0.62, 0.70), (0.22, 0.17, 0.12), cuts=4, dark=0.5)
        if t1: moss_pad(mb, t1[0], lift=0.035, sink=0.02, shrink=0.82, rng=rng)
        if t2: moss_pad(mb, t2[0], lift=0.028, sink=0.015, shrink=0.72, rng=rng)
    else:
        jn = V((-0.90, 0.30, 0.30)).normalized(); jc = V((-0.25, 0.0, 0.5)); gap = 0.022
        kn = V((0.25, -0.93, 0.28)).normalized(); kc = V((0.3, -0.42, 0.4))
        chip_stone(mb, rng, (0.38, 0.12), (1.85, 1.55, 1.22), cuts=12, yaw=0.2, keep=(0.62, 0.86), lean=(-0.08, 0.10),
                   world_cuts=[(jc + jn * gap, jn), (kc - kn * gap, kn)])
        chip_stone(mb, rng, (-0.85, 0.05), (1.25, 1.35, 0.80), cuts=9, yaw=1.1, lean=(0.12, -0.22), world_cuts=[(jc - jn * gap, -jn)])
        chip_stone(mb, rng, (0.45, -0.95), (1.30, 0.80, 0.55), cuts=7, yaw=0.1, lean=(0.30, 0.05), world_cuts=[(kc + kn * gap, -kn)])
        chip_stone(mb, rng, (-0.95, -1.05), (0.42, 0.32, 0.26), cuts=5, lean=(0.15, 0.2), dark=0.5)
        chip_stone(mb, rng, (1.45, -0.85), (0.26, 0.2, 0.14), cuts=4, dark=0.5)
    ob = mb.build_object(name); s = size
    x0, x1, y0, y1, H = ROCK_BOX.get(name, (-s * 0.54, s * 0.68, -s * 0.39, s * 0.40, s * 0.48))
    return fit_box(ob, x0, x1, y0, y1, 0.0, H)

# --- Requisiten ------------------------------------------------------------------------------
# --- Turm-Bauteile ---------------------------------------------------------------------------
# Wandteile sind genau eine Zelle breit (Befund 22.12.2026: mit 0.998 m blieb zwischen zwei Wandteilen eine 2-mm-Fuge zum
# Himmel, ueber die ganze Wandhoehe). Stossen zwei Teile aneinander, beruehren sich nur die Stirnflaechen (gegenlaeufige
# Normalen, nie sichtbar): kein Flimmern. Die Fasen der Brettenden bilden am Stoss eine V-Fuge wie zwischen zwei Brettern.
WALL_W = 1.0
# Brettfugen gehen nicht durch die Wand (Befund 22.12.2026: 1.5-cm-Fugen der Bruestung zeigten von innen helle Striche).
# In jeder Fuge sitzt eine Feder (Nut und Feder): TONGUE_T stark, mittig in der Brettstaerke, greift TONGUE_LAP in beide
# Bretter. Die Fuge bleibt aussen und innen als echte Vertiefung (bei 5 cm Brettern 1.7 cm tief), Licht kommt nicht durch.
TONGUE_T = 0.016
TONGUE_LAP = 0.004

def board(mb, size, loc=(0, 0, 0), mat="PAINT_A", bevel=0.012):
    """Brett, Band oder Rahmenholz einer Wand (Wand in XZ, Dicke Y): wie MeshBuilder.box (Fase hoechstens CHAMFER_MAX), aber
    die vier Kanten quer durch die Wand (parallel zu Y) bleiben scharf. Grund (Befund 22.12.2026): Wo zwei gefaste Ecken
    zusammenstossen (Wandteil an Wandteil, Brett an Rahmen, Fluegel an Pfosten), schnitten diese Fasen ein kleines Dreieck
    quer durch die ganze Wand, durch das man den Himmel sah. Sichtbare Kanten (vorn, hinten) behalten ihre Fase."""
    tb = bmesh.new(); bmesh.ops.create_cube(tb, size=1.0); bmesh.ops.scale(tb, vec=Vector(size), verts=tb.verts)
    off = min(bevel, MeshBuilder.CHAMFER_MAX, min(size) * 0.45)
    edges = [e for e in tb.edges if abs((e.verts[1].co - e.verts[0].co).normalized().y) < 0.5]
    if off > 0:
        bmesh.ops.bevel(tb, geom=edges, offset=off, segments=1, profile=0.5, affect="EDGES", clamp_overlap=True)
    mb._commit(tb, mat, Matrix.Translation(Vector(loc)), True)

def tongue(mb, x0, x1, z0, z1, y=0.0, mat="PAINT_A", t=TONGUE_T):
    """Feder in einer waagrechten Brettfuge: Fuge von z0 (Oberkante Brett darunter) bis z1 (Unterkante Brett darueber),
    Laenge x0..x1, mittig bei y. Ohne Fase: liegt im Fugengrund, die Kanten sieht man nicht."""
    mb.box((x1 - x0, t, z1 - z0 + 2 * TONGUE_LAP), loc=((x0 + x1) / 2, y, (z0 + z1) / 2), mat=mat, bevel=0.0)

def tongue_v(mb, x0, x1, z0, z1, y=0.0, mat="PAINT_A", t=TONGUE_T):
    """Feder in einer senkrechten Brettfuge (x0..x1 = Fuge zwischen zwei Brettern, z0..z1 = Brettlaenge)."""
    mb.box((x1 - x0 + 2 * TONGUE_LAP, t, z1 - z0), loc=((x0 + x1) / 2, y, (z0 + z1) / 2), mat=mat, bevel=0.0)

# --- Baukasten fuer Turm und Bauteile (22.12.2026, docs/art/stil_reich.md) --------------------------------------------
KIT_TINT = {"wood": .15, "wood_old": .17, "paint": .085, "rock": .13, "shingle": .12, "metal": .06, "rust": .10, "soil": .06, "moss": .08}
KIT_TONE = {"rust": (.62, .66, .74), "moss": (.52, .50, .60)}      # Rost und Moos gedaempft (aussen, verwittert)

class Kit(MeshBuilder):
    """MeshBuilder fuer Gezimmertes: Bretter und Balken als Prismen mit gefasten Laengskanten (20 bis 28 statt 44 Dreiecke), runde
    Staemme, Rohre, Naegel, Bolzen, Schindeln. Jedes Teil merkt sich seine Flaechen (spans). Nach dem Bau (build_object):
    - Toenung je Teil, staerker als im Grundbaukasten; Teile mit gleicher `group` sind gleich getoent.
    - wrap=True: Maserung laeuft periodisch ueber 1 m in X. Gleiche Bauteile nebeneinander (Zelle an Zelle) zeigen damit ein
      durchlaufendes Brett statt einer Naht je Meter; gruppiert wird unabhaengig vom Modell («@...»), so passt auch die Schalung
      verschiedener Wandteile zusammen.
    - Rundholz: Maserung um die Achse abgewickelt."""
    LAY = {"floor": ((1, 0, 0), (0, 1, 0), (0, 0, 1)), "wall": ((1, 0, 0), (0, 0, 1), (0, -1, 0)), "walli": ((1, 0, 0), (0, 0, -1), (0, 1, 0)),
           "post": ((0, 0, 1), (-1, 0, 0), (0, -1, 0)), "posti": ((0, 0, 1), (1, 0, 0), (0, 1, 0)), "floory": ((0, 1, 0), (-1, 0, 0), (0, 0, 1)),
           "side": ((0, 1, 0), (0, 0, 1), (1, 0, 0)), "sidep": ((0, 0, 1), (0, 1, 0), (-1, 0, 0))}

    def __init__(self):
        super().__init__(); self.spans = []

    # Buchfuehrung
    def _tag(self, start, group=None, wrap=False, rod=None, tone=1.0, soft=False): self.spans.append((start, len(self.bm.faces), group, wrap, rod, tone, soft))
    def _commit(self, tb, mat, matrix=None, flat=False):
        s = len(self.bm.faces); super()._commit(tb, mat, matrix, flat); self._tag(s, tone=getattr(self, "_tone", 1.0))
    def isle(self, verts, faces, group=None, wrap=False, rod=None, tone=1.0, soft=False):
        """Eigene geschlossene Insel; faces = [(Indizes, Material, weich)]."""
        s = len(self.bm.faces); tb = bmesh.new(); vs = [tb.verts.new(Vector(v)) for v in verts]
        for idx, mat, smooth in faces:
            f = tb.faces.new([vs[i] for i in idx]); f.material_index = self._mat_index(mat); f.smooth = smooth
        bmesh.ops.recalc_face_normals(tb, faces=tb.faces); tb.to_mesh(self._tmp_me); tb.free(); self.bm.from_mesh(self._tmp_me)
        self._tag(s, group, wrap, rod, tone, soft)

    def loft(self, rings, mat, end=None, soft=False, flat_sides=(), group=None, wrap=False, rod=None, tone=1.0, even=0.0):
        """Koerper aus gleich langen Punktringen; Enden geschlossen (Material `end`), soft = Mantel weich, flat_sides = Seiten ohne Weichheit."""
        n = len(rings[0]); m = len(rings); vs = [p for r in rings for p in r]; end = end or mat
        fs = [(tuple(range(n)), end, False), (tuple(range((m - 1) * n, m * n))[::-1], end, False)]
        for r in range(m - 1):
            for i in range(n):
                j = (i + 1) % n; fs.append(((r * n + i, r * n + j, r * n + n + j, r * n + n + i), mat, soft and i not in flat_sides))
        self.isle(vs, fs, group, wrap, rod, tone, even or (rings[0][0] - rings[-1][0]).length > .4)

    # Holz
    def plank(self, size, loc=(0, 0, 0), mat="PAINT_A", lay="floor", rot=None, ch=.005, edges="top", skew=0.0, rng=None, end=None, group=None, wrap=False, tone=1.0):
        """Brett oder Balken als Prisma: size = (Laenge, Breite, Dicke), lay = Lage (floor: Breite Y, Oberseite +Z; wall: Breite Z,
        Schauseite -Y; walli: Schauseite +Y; post / posti: stehend, Schauseite -Y / +Y; floory: Laenge Y). rot = 3x3 um loc, nach lay.
        edges: top = nur die zwei Kanten der Schauseite gefast (20 Dreiecke), all = vier (28), none = keine (12). Die Hirnkanten bleiben
        scharf (stumpfe Stoesse sind dicht). skew: Enden bis so viel schraeg gesaegt, nie laenger als size."""
        L, W, T = size; a, b = W / 2, T / 2; c = min(ch, W * .3, T * .45)
        sec = {"none": [(-a, -b), (a, -b), (a, b), (-a, b)], "top": [(-a, -b), (a, -b), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c)],
               "all": [(-a, -b + c), (-a + c, -b), (a - c, -b), (a, -b + c), (a, b - c), (a - c, b), (-a + c, b), (-a, b - c)]}[edges]
        s0, s1 = ((rng or random).uniform(-skew, skew) if skew else 0.0 for _ in range(2)); x, y, z = (Vector(v) for v in self.LAY[lay])
        M = Matrix((x, y, z)).transposed(); M = rot @ M if rot is not None else M; o = Vector(loc)
        ring = lambda e, s: [o + M @ Vector((e * (L / 2 - abs(s) + s * w / a), w, t)) for w, t in sec]
        self.loft([ring(-1, s0), ring(1, s1)], mat, end, False, (), group, wrap, None, tone)

    def stick(self, p0, p1, W, T, mat="PAL_WoodWeathered", face=(0, 0, 1), **kw):
        """Brett von p0 nach p1 (Achse), Schauseite (Dicke T) moeglichst nach `face`, Breite W quer dazu."""
        p0, p1 = Vector(p0), Vector(p1); x = (p1 - p0).normalized(); t = Vector(face); t = (t - x * t.dot(x)).normalized(); w = t.cross(x)
        self.plank(((p1 - p0).length, W, T), (p0 + p1) / 2, mat, "floor", rot=Matrix((x, w, t)).transposed(), **kw)

    def poly(self, pts, a, b, mat, plane="xz", end=None, group=None, wrap=False, tone=1.0):
        """Vieleck als Prisma; plane xy: (x, y) von z=a bis b; xz: (x, z) von y=a bis b; yz: (y, z) von x=a bis b. `end` = Material der Deckflaechen."""
        put = {"xy": lambda u, v, w: Vector((u, v, w)), "xz": lambda u, v, w: Vector((u, w, v)), "yz": lambda u, v, w: Vector((w, u, v))}[plane]
        self.loft([[put(u, v, a) for u, v in pts], [put(u, v, b) for u, v in pts]], mat, end, False, (), group, wrap, None, tone)

    # Rundes
    @staticmethod
    def frame(d):
        x = Vector(d).normalized(); y = (Vector((0, 0, 1)) if abs(x.z) < .9 else Vector((0, 1, 0))).cross(x).normalized(); return x, y, x.cross(y)

    def rod(self, p0, p1, r0, r1=None, mat="PAL_WoodWeathered", segs=14, end=None, mid=0, jit=0.0, rng=None, group=None, wrap=False, tone=1.0, soft=True):
        """Rundholz oder Rohr von p0 nach p1, Enden `end` (Vorgabe: Mantelmaterial), mid = Zwischenringe, die um jit wandern (gewachsen)."""
        p0, p1 = Vector(p0), Vector(p1); r1 = r0 if r1 is None else r1; x, y, z = self.frame(p1 - p0); rings = []
        for k in range(mid + 2):
            t = k / (mid + 1); q = p0.lerp(p1, t); r = r0 + (r1 - r0) * t
            if 0 < k <= mid and jit: q = q + y * rng.uniform(-jit, jit) + z * rng.uniform(-jit, jit); r *= rng.uniform(.96, 1.05)
            rings.append([q + y * (math.cos(math.tau * i / segs) * r) + z * (math.sin(math.tau * i / segs) * r) for i in range(segs)])
        self.loft(rings, mat, end, soft, (), group, wrap, (p0, x, max(r0, r1)), tone)

    def tube(self, pts, r, mat="PAL_MetalDark", segs=6, tone=1.0, closed=False):
        """Draht, Seil, Rohr entlang eines Linienzugs (gleichbleibender Querschnitt, keine Verdrehung)."""
        pts = [Vector(p) for p in pts]; n = len(pts); rings = []; y = None
        for i, p in enumerate(pts):
            d = ((pts[(i + 1) % n] - pts[i - 1]) if closed else (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])).normalized()
            y = self.frame(d)[1] if y is None else (y - d * y.dot(d)).normalized(); z = d.cross(y)
            rr = r[i] if isinstance(r, (list, tuple)) else r
            rings.append([p + y * (math.cos(math.tau * k / segs) * rr) + z * (math.sin(math.tau * k / segs) * rr) for k in range(segs)])
        if not closed: self.loft(rings, mat, None, True, tone=tone); return
        vs = [p for q in rings for p in q]
        self.isle(vs, [((i * segs + k, i * segs + (k + 1) % segs, (i + 1) % n * segs + (k + 1) % segs, (i + 1) % n * segs + k), mat, True) for i in range(n) for k in range(segs)], tone=tone)

    def coil(self, c, normal, R, r, mat="PAL_Rope", segs=16, sides=5, squash=1.0):
        """Seilring: Mitte c, Normale, Radius R, Seildicke r; squash zieht ihn in Fallrichtung laenger."""
        x, y, z = self.frame(normal); c = Vector(c)
        self.tube([c + y * (math.cos(math.tau * i / segs) * R) + z * (math.sin(math.tau * i / segs) * R * squash) for i in range(segs)], r, mat, sides, closed=True)

    def lathe(self, prof, loc=(0, 0, 0), mat="PAL_MetalDark", segs=14, axis=(0, 0, 1), soft=True, end=None):
        """Drehkoerper: prof = [(Radius, Hoehe)] von unten nach oben, Enden geschlossen."""
        x, y, z = self.frame(axis); o = Vector(loc)
        self.loft([[o + x * h + y * (math.cos(math.tau * i / segs) * r) + z * (math.sin(math.tau * i / segs) * r) for i in range(segs)] for r, h in prof], mat, end, soft)

    # Beschlaege
    def nail(self, p, n=(0, -1, 0), r=.007, h=.0025, mat="PAL_MetalDark", segs=5):
        """Nagelkopf: flache Pyramide (8 Dreiecke), steckt 1 mm im Holz."""
        x, y, z = self.frame(n); p = Vector(p)
        vs = [p - x * .001 + y * (math.cos(math.tau * i / segs) * r) + z * (math.sin(math.tau * i / segs) * r) for i in range(segs)] + [p + x * h]
        self.isle(vs, [(tuple(range(segs)), mat, False)] + [((i, (i + 1) % segs, segs), mat, False) for i in range(segs)])

    def bolt(self, p, n=(0, -1, 0), r=.017, h=.013, mat="PAL_MetalDark", washer=True, yaw=0.0):
        """Sechskantkopf mit quadratischer Unterlagscheibe."""
        x, y, z = self.frame(n); p = Vector(p)
        ring = lambda R, k, o, a0: [p + x * o + y * (math.cos(math.tau * i / k + a0) * R) + z * (math.sin(math.tau * i / k + a0) * R) for i in range(k)]
        w = .005 if washer else 0.0
        if washer: self.loft([ring(r * 2.1, 4, -.001, yaw + math.pi / 4), ring(r * 2.1, 4, w, yaw + math.pi / 4)], mat)
        self.loft([ring(r, 6, w - .001, yaw), ring(r, 6, w + h, yaw)], mat)

    def strap(self, p0, p1, W, T=.004, mat="PAL_MetalDark", face=(0, -1, 0), bolts=0, r=.006):
        """Flacheisen von p0 nach p1 auf einer Flaeche (Normale face), mit `bolts` Nieten."""
        f = Vector(face).normalized(); p0, p1 = Vector(p0), Vector(p1); self.stick(p0 + f * T / 2, p1 + f * T / 2, W, T, mat, face, edges="none")
        for i in range(bolts): self.nail(p0.lerp(p1, (i + .5) / bolts) + f * T, f, r, .003, "PAL_MetalGrey" if mat == "PAL_MetalRust" else mat, 6)

    def stone(self, rng, c, size, mats=("PAL_RockDark", "PAL_Rock", "PAL_Rock"), group=None, **kw):
        s = len(self.bm.faces); tops = chip_stone(self, rng, c, size, mats=mats, **kw); self._tag(s, group); return tops

    def moss(self, pts, rng, lift=.02, sink=.012, shrink=.8, mat="PAL_Moss"):
        s = len(self.bm.faces); moss_pad(self, pts, mat, lift, sink, shrink, rng); self._tag(s)

    # Abschluss
    def build_object(self, name, collection=None):
        """Wie MeshBuilder.build_object; die Toenung je Teil kommt von hier (KIT_TINT), nicht aus surfacekit."""
        spans = self.spans; mats = list(self.mats); keep = dict(surf.TINT)
        for k in list(surf.SURF) + list(surf.TINT) + ["", None]: surf.TINT[k] = 0.0
        try: ob = super().build_object(name, collection)
        finally: surf.TINT.clear(); surf.TINT.update(keep)
        me = ob.data; uv = me.uv_layers["UVMap"].data; col = me.color_attributes["Col"].data; kind = [surf.surface_of(m) for m in mats]; V = me.vertices
        # Durchlaufende Bretter: Verschattung laengs X mitteln (sonst dunkle Hoefe an jedem Stoss, weil Farben nur an den Enden sitzen)
        mean = {}; key = lambda g, p, q: (g, round(q.y, 3), round(q.z, 3), round(p.normal.y, 1), round(p.normal.z, 1))
        for start, stop, group, wrap, rod, tone, long_ in spans:
            if not wrap: continue
            for i in range(start, stop):
                p = me.polygons[i]
                if abs(p.normal.x) < .7:
                    for li in p.loop_indices: m = mean.setdefault(key(group, p, V[me.loops[li].vertex_index].co), [0.0, 0]); m[0] += col[li].color[1]; m[1] += 1
        for start, stop, group, wrap, rod, tone, long_ in spans:
            rng = random.Random(zlib.crc32((str(group) if group and str(group).startswith("@") else f"{name}/{group or start}").encode()))
            tint, warm, ou, ov = rng.uniform(-1, 1), rng.uniform(-1, 1), rng.random(), rng.random()
            old = any(kind[me.polygons[i].material_index] == "wood_old" for i in range(start, stop))
            for i in range(start, stop):
                p = me.polygons[i]; s = kind[p.material_index] or ""; amp = KIT_TINT.get(s, .03); k = (1 + tint * amp) * tone; rgb = (k * (1 + warm * amp * .25), k, k * (1 - warm * amp * .35))
                if s in KIT_TONE: rgb = tuple(a * b for a, b in zip(rgb, KIT_TONE[s]))
                if s == "ends": rgb = (.25 * k, .29 * k, .36 * k) if old else (.8 * k, .8 * k, .8 * k)      # Stirnholz: vergraut an altem Holz
                n = p.normal; tile = surf.SURF.get(s, {}).get("tile_m", (1.0, 1.0)); ref = None; ax = rod[1] if rod else None; f = None
                if rod and s in surf.GRAIN and abs(n.dot(ax)) < .8: f = Kit.frame(ax)
                for li in p.loop_indices:
                    c = col[li].color; m = mean.get(key(group, p, V[me.loops[li].vertex_index].co)) if wrap and abs(n.x) < .7 else None
                    if m: c = (m[0] / m[1],) * 3
                    elif long_ > 1: c = (surf.BASE * (long_ - 1),) * 3               # gleichmaessig (Dachschalung: Ecken liegen unter dem Nachbarbrett)
                    elif long_: c = [surf.BASE * .42 + v * .58 for v in c[:3]]      # lange Teile haben nur an den Enden Ecken: dort oft verdeckt, sonst wird das ganze Holz schwarz
                    col[li].color = (min(1, c[0] * rgb[0]), min(1, c[1] * rgb[1]), min(1, c[2] * rgb[2]), 1)
                    q = V[me.loops[li].vertex_index].co
                    if f:
                        d = q - rod[0]; t = math.atan2(d.dot(f[2]), d.dot(f[1])) / math.tau
                        if ref is None: ref = t
                        t -= round(t - ref); uv[li].uv = (q.x + ou if wrap else d.dot(ax) / tile[0] + ou, t * max(1, round(math.tau * rod[2] / tile[1])) + ov)
                    elif wrap and s in surf.GRAIN and abs(n.x) < .7:
                        w = n.cross(Vector((1, 0, 0))).normalized(); uv[li].uv = (q.x + ou, q.dot(w) / tile[1] + ov)
                    elif wrap and s == "rock":
                        uv[li].uv = (q.x + ou, (q.y if abs(n.z) > .5 else q.z) + ov)
        return ob

# --- Wandaufbau (gemeinsam fuer Turmkabine und Bauteile): aussen Stuelpschalung, innen Taefer --------------------------
def _rows(n=14, H=2.4, seed=41):
    rng = random.Random(seed); h = [rng.uniform(.88, 1.14) for _ in range(n)]; k = H / sum(h); z = 0.0; out = []
    for v in h: out.append((round(z, 4), round(z + v * k, 4))); z += v * k
    return out
SIDING = _rows()              # Brettreihen der Stuelpschalung (Unter-, Oberkante): in allen Wandteilen gleich, laeuft von Teil zu Teil durch
Y_OUT = -0.044                # Vorderkante der Schalung; das Brett lehnt oben 17 mm zurueck, das naechste greift 12 mm darueber
Y_LIN = -0.013                # Rueckseite der Schalung = Vorderseite des Taefers

def siding(mb, rng, z0, z1, hole=None, x0=-.5, x1=.5, mat="PAINT_A", skip=(), nails=True, joints=.55):
    """Stuelpschalung von z0 bis z1 mit Aussparung hole = (x0, x1, z0, z1). Reihen aus SIDING, je Reihe hoechstens ein Stoss."""
    for i, (a, b) in enumerate(SIDING):
        top = min(b + .012, z1); lo, hi = max(a, z0), min(b, z1)
        if hi - lo < .012 or i in skip: continue
        yo = lambda z: Y_OUT + .017 * (z - a) / (b - a)
        def piece(xa, xb, za, zb, foot):
            if zb - za < .008 or xb - xa < .008: return
            t = lambda z: .013 - .005 * (z - a) / (b - a); ya, yb = yo(za), yo(zb)
            sec = [(ya, za + .004), (ya + .004, za), (ya + t(za), za), (yb + t(zb), zb), (yb, zb)] if foot else [(ya, za), (ya + t(za), za), (yb + t(zb), zb), (yb, zb)]
            mb.poly(sec, xa, xb, mat, "yz", group=f"@siding{i}" if mat == "PAINT_A" else None, wrap=True)
            if nails and foot and xb - xa > .14:
                for x in ((xa + .035, xb - .035) if xb - xa < .75 else (xa + .06, (xa + xb) / 2 + rng.uniform(-.03, .03), xb - .06)): mb.nail((x, yo(za + .03), za + .03), (0, -1, .1), .0065, .0022, segs=4)
        cuts = [(x0, x1, lo, min(top, z1), abs(lo - a) < 1e-6 or lo == z0)]
        if hole and hole[2] < top and hole[3] > lo:
            hx0, hx1, h0, h1 = hole; cuts = []
            if h0 > lo: cuts.append((x0, x1, lo, h0, True))
            m0, m1 = max(lo, h0), min(top, h1); cuts += [(x0, hx0, m0, m1, h0 <= lo), (hx1, x1, m0, m1, h0 <= lo)]
            if h1 < top: cuts.append((x0, x1, h1, top, h1 <= lo))
        elif rng.random() < joints:
            j = rng.choice((-.34, -.21, -.08, .12, .24, .37)) + rng.uniform(-.02, .02)
            if x0 + .1 < j < x1 - .1: cuts = [(x0, j - .0015, *cuts[0][2:]), (j + .0015, x1, *cuts[0][2:])]
        for c in cuts: piece(*c)

LINING = (-.5, -.352, -.176, -.021, .148, .318, .5)   # Stoesse der Taeferbretter (ungleich breit); Nachbarteile schliessen bei +-0.5 an
def lining(mb, z0, z1, x0=-.5, x1=.5, y0=Y_LIN, t=.024, mat="PAINT_A", skip=()):
    """Taefer innen: stehende Bretter mit V-Fuge, satt gestossen (dicht)."""
    for i, (a, b) in enumerate(zip(LINING[:-1], LINING[1:])):
        a, b = max(a, x0), min(b, x1)
        if b - a > .012 and i not in skip: mb.plank((z1 - z0, b - a, t), ((a + b) / 2, y0 + t / 2, (z0 + z1) / 2), mat, "posti", ch=.005, group=f"@lining{i}")

def rail(mb, z, h, y0, y1, x0=-.5, x1=.5, mat="PAINT_B", ch=.006):
    """Waagrechter Riegel oder Sockel innen, laeuft von Teil zu Teil durch."""
    mb.plank((x1 - x0, h, y1 - y0), ((x0 + x1) / 2, (y0 + y1) / 2, z), mat, "walli", ch=ch, group="@rail", wrap=True)

def casing(mb, ow, oh, sill, f=.06, full=False, broken=False):
    """Fensterrahmen (PAINT_B) mit Falz, aussen Wasserschenkel ueber dem Sturz und Fensterbank mit Tropfkante, innen Sims mit Konsolen."""
    top = sill + oh; W = .5 if full else ow / 2 + f; d = .045
    for z in (sill - f / 2, top + f / 2): mb.plank((2 * W, f, 2 * d), (0, 0, z), "PAINT_B", "wall", edges="all", group="@band" if full else None, wrap=full)
    post = W - ow / 2
    for sx in (-1, 1): mb.plank((oh, post, 2 * d), (sx * (ow / 2 + post / 2), 0, sill + oh / 2), "PAINT_B", "post", edges="all")
    hang = .5 if full else W + .05
    mb.poly([(-.047, top + f), (-.047, top + f + .03), (-.112, top + f + .012), (-.112, top + f - .006), (-.104, top + f - .006), (-.1, top + f)][::-1], -hang, hang, "PAINT_B", "yz", group="@drip", wrap=full)
    zb = sill - f; zs = zb + .012                              # Bank: Gefaelle nach aussen, Nase, darunter Tropfkante
    if not broken: mb.poly([(-.03, zs), (-.116, zs - .012), (-.116, zs - .032), (-.107, zs - .036), (-.107, zs - .027), (-.03, zs - .025)][::-1], -hang, hang, "PAINT_B", "yz", group="@sill", wrap=full)
    for x in (-hang + .1, hang - .1): mb.poly([(-.045, zb - .1), (-.045, zb - .012), (-.092, zb - .014), (-.092, zb - .026)], x - .013, x + .013, "PAINT_B", "yz")

def sash(mb, x0, x1, z0, z1, f=.038, d=.036, y=0.0, nx=1, nz=1, keep=None, mat="PAINT_B", m=.02, glass_y=0.0, iron=True):
    """Fensterfluegel mit Falz: Rahmenhoelzer, Glasleisten, Sprossen, je Feld eine Scheibe; iron = Eckwinkel aussen. keep = Menge (Spalte,
    Zeile) der vorhandenen Scheiben, None = alle. -> Feldbreite, Feldhoehe"""
    w, h, xc, zc = x1 - x0, z1 - z0, (x0 + x1) / 2, (z0 + z1) / 2
    for z in (z0 + f / 2, z1 - f / 2): mb.plank((w, f, d), (xc, y, z), mat, "wall", edges="all", ch=.004)
    for x in (x0 + f / 2, x1 - f / 2): mb.plank((h - 2 * f, f, d), (x, y, zc), mat, "post", edges="all", ch=.004)
    pw = (w - 2 * f - m * (nx - 1)) / nx; ph = (h - 2 * f - m * (nz - 1)) / nz; b = .009
    for z in (z0 + f + b / 2, z1 - f - b / 2): mb.plank((w - 2 * f, b, d * .55), (xc, y, z), mat, "wall", edges="none")
    for x in (x0 + f + b / 2, x1 - f - b / 2): mb.plank((h - 2 * f - 2 * b, b, d * .55), (x, y, zc), mat, "post", edges="none")
    for c in range(1, nx): mb.plank((h - 2 * f, m, d * .8), (x0 + f + c * pw + (c - .5) * m, y, zc), mat, "post", edges="all", ch=.005)
    for r in range(1, nz):
        for c in range(nx): mb.plank((pw, m, d * .72), (x0 + f + c * (pw + m) + pw / 2, y, z0 + f + r * ph + (r - .5) * m), mat, "wall", edges="all", ch=.005)
    for r in range(nz):
        for c in range(nx):
            if keep is None or (c, r) in keep: mb.box((pw, .005, ph), (x0 + f + c * (pw + m) + pw / 2, y + glass_y, z0 + f + r * (ph + m) + ph / 2), "PAL_Glass", 0.0)
    if iron:
        q = f * .42; yo = y - d / 2
        for sx in (-1, 1):
            for sz in (-1, 1):
                cx, cz = xc + sx * (w / 2 - f / 2), zc + sz * (h / 2 - f / 2)
                mb.box((.075, .003, q), (cx - sx * (.0375 - q / 2), yo - .001, cz), "PAL_MetalDark", 0.0)
                mb.box((q, .003, .06), (cx, yo - .001, cz - sz * (.03 + q / 2)), "PAL_MetalDark", 0.0)
    return pw, ph

def shard(mb, pts, y=0.0):
    """Glasscherbe, die noch im Kitt steckt: (x, z)-Ecken."""
    mb.poly(pts, y - .0025, y + .0025, "PAL_Glass", "xz")

def window_hinges(mb, x, zs, side=1, y=-.018):
    """Fischbaender aussen: Gewerbe und zwei Lappen."""
    for z in zs:
        mb.rod((x, y - .008, z - .035), (x, y - .008, z + .035), .007, mat="PAL_MetalDark", segs=8)
        mb.box((.045, .004, .05), (x - side * .026, y - .001, z), "PAL_MetalDark", 0.0)

def wall_planks(name="SM_Bld_WallPlanks"):
    """Bretterwand (Zellkante 1 m, H 2.4 m). Pivot = Kantenmitte unten, Wand liegt in XZ, Dicke +-Y. Aussen Stuelpschalung, innen
    Taefer mit Sockel, Riegel und Kopfleiste."""
    mb = Kit(); siding(mb, random.Random(3), 0.0, 2.4); lining(mb, 0.0, 2.4)
    y = Y_LIN + .024
    for z, h, d in ((.055, .11, .02), (1.0, .07, .034), (2.365, .07, .026)): rail(mb, z, h, y, y + d)
    for x in LINING[1:-1]:
        for z in (.055, 1.0): mb.nail((x + .035, y + (.02 if z < .5 else .034), z), (0, 1, 0), .006, .002, segs=4)
    return mb.build_object(name)

def wall_window_large(name="SM_Bld_WallWindowLarge", damaged=False):
    """Wand mit grosser Oeffnung (Fensterband der Kabine): Bruestung 0.95 m, Oeffnung 0.9 x 1.2 m, Sturz. Aussen Stuelpschalung, Rahmen
    ueber die volle Zellbreite, Fensterbank mit Tropfkante, innen Taefer, Sockel und Sims. damaged: Schalung weggerissen, Taefer mit
    Loch, ein Flickbrett, Bank fehlt. Pivot Kantenmitte unten. Innen hoechstens 3 cm Tiefe vor dem Taefer (Kabinenpfosten)."""
    mb = Kit(); rng = random.Random(17); ow, oh, sill, f = .9, 1.2, .95, .06; top = sill + oh
    siding(mb, rng, 0.0, sill - f, skip={1, 3, 4} if damaged else ()); siding(mb, rng, top + f, 2.4)
    lining(mb, 0.0, sill - f, skip={2, 3} if damaged else ()); lining(mb, top + f, 2.4)
    casing(mb, ow, oh, sill, f, full=True, broken=damaged); y = Y_LIN + .024
    rail(mb, .055, .11, y, y + .018); rail(mb, 2.36, .08, y, y + .018)
    rail(mb, sill - f - .012, .024, y, .058); rail(mb, sill - f - .055, .06, y, y + .014)
    if damaged:
        turn = lambda a: Matrix.Rotation(math.radians(a), 3, "Y")
        mb.plank((.62, .15, .013), (-.13, -.034, .262), "PAINT_A", "wall", rot=turn(13), skew=.03, rng=rng)                      # haengendes Schalbrett
        mb.plank((.30, .16, .013), (.33, -.032, .555), "PAINT_A", "wall", rot=turn(-4), skew=.05, rng=rng)                       # abgebrochener Rest
        mb.plank((.93, .13, .02), (.0, -.05, .7), "PAL_WoodWeathered", "wall", rot=turn(-5), skew=.02, rng=rng, end="PAL_WoodEnd")   # Flickbrett
        for x, z in ((-.41, .66), (-.40, .71), (.41, .73), (.40, .78)): mb.nail((x, -.06, z), r=.008)
        mb.plank((.4, .165, .022), (-.02, .004, .2), "PAINT_A", "posti", rot=turn(4), skew=.05, rng=rng)                         # abgebrochenes Taeferbrett
        mb.plank((.55, .03, .06), (-.2, -.072, .845), "PAINT_B", "wall", rot=turn(7), skew=.015, rng=rng)                          # Rest der Fensterbank
    return mb.build_object(name)

def window_cross(name="SM_Bld_WindowCross", broken=False, z0=0.0):
    """Sprossenfenster fuer window_large (0.9 x 1.2 m, 2 x 3 Felder), Baender, Reiber aus Messing. broken: zwei ganze Scheiben, Scherben im
    Kitt, eine Sprosse gebrochen. Pivot Oeffnungsmitte unten (z0 = Bruestung, wenn der Pivot am Wandfuss liegt)."""
    mb = Kit(); w, h, f, m = .9, 1.2, .038, .02
    pw, ph = sash(mb, -w / 2, w / 2, z0, z0 + h, f, nx=2, nz=3, keep={(0, 0), (1, 2)} if broken else None, m=m)
    window_hinges(mb, -w / 2 + .010, (z0 + .22, z0 + h - .22))
    mb.box((.022, .006, .07), (w / 2 - f / 2, .02, z0 + h * .5), "PAL_Brass", 0.0); mb.rod((w / 2 - f / 2, .021, z0 + h * .5), (w / 2 - f / 2, .036, z0 + h * .5), .007, mat="PAL_Brass", segs=8)
    mb.stick((w / 2 - f / 2, .037, z0 + h * .5 + .008), (w / 2 - f / 2, .037, z0 + h * .5 - .06), .013, .007, "PAL_Brass", (0, 1, 0), edges="none")
    if broken:
        x0, za = m / 2 + .001, z0 + f; shard(mb, [(x0, za), (x0 + pw * .6, za), (x0 + pw * .22, za + ph * .2), (x0, za + ph * .55)])
        x1, zb = -m / 2 - .001, z0 + f + 3 * ph + 2 * m; shard(mb, [(x1, zb), (x1, zb - ph * .7), (x1 - pw * .16, zb - ph * .25), (x1 - pw * .5, zb)])
        x2, zc = w / 2 - f - .001, z0 + f + ph + m; shard(mb, [(x2, zc), (x2, zc + ph * .8), (x2 - pw * .14, zc + ph * .3), (x2 - pw * .55, zc)])
    return mb.build_object(name)

BOARDS_LARGE = ((.17, 7, .17, "PAINT_A", 1.0), (.42, -3, .14, "PAL_WoodWeathered", .94), (.66, -8, .18, "PAINT_A", .98), (.98, 5, .16, "PAINT_A", .9))
def window_boards(name="SM_Bld_WindowBoardsLarge", spec=BOARDS_LARGE, L=.97, y=-.047, z0=0.0, seed=8):
    """Vernagelte Bretter vor einer Oeffnung: ungleich breit und lang, eines verwittert, krumm genagelt. Liegen aussen auf dem Rahmen."""
    mb = Kit(); rng = random.Random(seed)
    for i, (z, a, h, mat, k) in enumerate(spec):
        R = Matrix.Rotation(math.radians(a), 3, "Y"); l = L * k; o = Vector(((L - l) / 2 * (1 if i % 2 else -1), y - .012 - .0005 * i, z0 + z))
        mb.plank((l, h, .022), o, mat, "wall", rot=R, skew=.018, rng=rng, ch=.004)
        for sx in (-1, 1):
            for dz in (-.28, .26): p = o + R @ Vector((sx * (l / 2 - .032 - rng.uniform(0, .012)), -.011, dz * h)); mb.nail(p, (0, -1, 0), .008, .003)
    if len(spec) > 3: mb.stick(Vector((-.36, y - .036, z0 + .08)), Vector((-.30, y - .036, z0 + 1.08)), .11, .02, "PAL_WoodWeathered", (0, -1, 0), skew=.02, rng=rng)
    return mb.build_object(name)

def deck_boards(mb, seed=2, battens=True):
    """Bodenzelle 1 x 1 m: sechs ungleich breite Dielen entlang X (Fuge 5 mm), Stoesse ueber den Traglatten (x = +-0.3), genagelt, darunter
    zwei Latten bis -0.1 m. Dielen laufen von Zelle zu Zelle durch. Pivot = Oberkante Mitte (Slot-Ursprung)."""
    rng = random.Random(seed); w = [.148, .182, .160, .176, .142, .162]; gap = .005; k = (1 - gap * 6) / sum(w); y = -.5 + gap / 2; t = .043
    joint = [None, .3, None, -.3, .3, None]
    for i, bw in enumerate(w):
        bw *= k; yc = y + bw / 2; y += bw + gap; dz = -.0012 * (i % 3); xs = [-.499, .499] if joint[i] is None else [-.499, joint[i] - .0015, joint[i] + .0015, .499]
        for a, b in zip(xs[0::2], xs[1::2]): mb.plank((b - a, bw, t), ((a + b) / 2, yc, dz - .0225), "PAINT_A", "floor", ch=.0045, group=f"@deck{i}", wrap=True)
        for x in (-.3, .3):
            off = (-.013, .013) if joint[i] == x else (0.0,)
            for o in off:
                for s in (-.3, .3): mb.nail((x + o + rng.uniform(-.004, .004), yc + s * bw, dz - .001), (0, 0, 1), .0065, .0018, segs=4)
        mb.box((.998, .030 if i < 5 else .0145, .006), (0, y - gap / 2 if i < 5 else .49275, -.040), "PAL_WoodDark", 0.0)      # Feder unter der Fuge: kein Durchblick
    mb.box((.998, .0145, .006), (0, -.49275, -.040), "PAL_WoodDark", 0.0)
    if battens:
        for x in (-.3, .3): mb.plank((.9, .05, .055), (x, 0, -.0725), "PAL_WoodWeathered", "floory", edges="none", skew=.006, rng=rng)

def deck_cell(name="SM_Bld_DeckCell", seed=2, battens=True):
    """Bodenzelle als eigenes Modell (siehe deck_boards)."""
    mb = Kit(); deck_boards(mb, seed, battens); return mb.build_object(name)

WELL_PIVOT = (0, -.515, 9.045)   # Mitte des Treppenlochs auf den Dielen, relativ zum Turmfuss


def stair_well(name="SM_Bld_StairWell", restored=False, seed=23):
    """Einfassung des Treppenlochs in der Kabine, eigener Knoten im Turmkern: verschwindet, sobald jemand das Loch mit Boeden schliesst
    (World/TowerCollision.StairWell). Der dritte Lauf (y -1.10 .. -0.20) braucht nur die Haelfte bis zum Mittelbalken. Daneben liegt ein
    Dielenstreifen (y -0.07 .. 0.5), rundum steht ein Gelaender; offen ist nur der Austritt bei x = +1.5. In der Ruine fehlen Dielen und
    Latten. Gebaut in Turmkoordinaten, Pivot = Mitte des Lochs auf den Dielen (WELL_PIVOT)."""
    mb = Kit(); rng = random.Random(seed); ruin = not restored; W = "PAL_WoodWeathered"; E = "PAL_WoodEnd"; IRON = "PAL_MetalRust" if ruin else "PAL_MetalDark"
    D = "PAINT_A"                                                                                          # wie die Dielen der Huelle
    mb.stick((-1.69, .452, 8.955), (1.69, .452, 8.955), .088, .06, W, (0, 1, 0), edges="none", end=E)
    x = -1.5; k = 0
    while x < 1.499:
        bw = min(rng.uniform(.14, .20), 1.5 - x); bw = 1.5 - x if 1.5 - x - bw < .09 else bw
        if not (ruin and k in (3, 4, 9, 13)):
            mb.plank((.568, bw - .005, .044), (x + bw / 2, .2145, 9.0225 - .0010 * (k % 2)), D, "floory", ch=.005, skew=.002, rng=rng, end=D)
            for y in (0, .44):
                for s in (-.27, .27): mb.nail((x + bw / 2 + s * bw, y, 9.0445 - .0010 * (k % 2)), (0, 0, 1), .007, .0015, segs=4)
        x += bw; k += 1
    xl, xr, ys_, yn, zt = -1.465, 1.462, -1.465, -.103, 9.98; R = W
    for x, y, d in ((xl, ys_, (0, -1, 0)), (0, ys_, (0, -1, 0)), (xr, ys_, (0, -1, 0)), (xl, yn, (0, 1, 0)), (0, yn, (0, 1, 0)), (xr, yn, (0, 1, 0))):
        if ruin and (x, y) in ((0, ys_), (0, yn)): continue
        mb.plank((zt - 8.80, .064, .062), (x, y, (zt + 8.80) / 2), R, "post", edges="all", ch=.005, end=E); f = Vector(d)
        if y == ys_: mb.box((.064, .034, .15), (x, ys_ - .031 - .017, 8.885), W, 0.0)                    # Futterholz zum Traeger
        for z in (8.84, 8.93): mb.bolt((x, y - f.y * .031, z), (0, -f.y, 0), .010, .007, IRON, washer=False)
    rail = lambda a, b, z, h, th, n: mb.stick((*a, z), (*b, z), h, th, R, n, edges="all", ch=.005, end=E, skew=.004, rng=rng)
    for z, h, th in ((zt + .0225, .045, .085), (9.60, .085, .024), (9.30, .085, .024)):
        top = z > zt; o = 0 if top else .043
        if not (ruin and z < 9.5): rail((xl - (.045 if top else .03), ys_ + o), (xr + .035, ys_ + o), z, h, th, (0, 1, 0))
        if not (ruin and not top): rail((xl - (.045 if top else .03), yn - o), (xr + .035, yn - o), z, h, th, (0, 1, 0))
        if not (ruin and z > 9.5 and not top): rail((xl + o, ys_ + .0435 + (.012 if not top else 0)), (xl + o, yn - .0435 - (.012 if not top else 0)), z, h, th, (1, 0, 0))
    ob = mb.build_object(name); ob.data.transform(Matrix.Translation(-Vector(WELL_PIVOT))); return ob


def stair_flight(name="SM_Bld_StairFlight", broken=False, seed=5, missing=(3, 6, 7), tilted=(8,)):
    """Treppenlauf: 3.0 m Steigung auf 3.0 m Lauf in +X, 12 Steigungen (11 Tritte, der zwoelfte ist der obere Boden), 0.9 m ueber alles.
    Gestemmte Wangen mit Auflageleisten, je Tritt zwei Bretter, Pfosten mit Schlossschrauben, Handlauf und Knieleiste. Pivot = Antritt Mitte.
    broken: Tritte fehlen oder haengen, ein Handlauf fehlt, ein Flickbrett (Wangen intakt)."""
    mb = Kit(); rng = random.Random(seed); run = rise = 3.0; n = 12; d = run / n; W = "PAL_WoodWeathered"; yo, sw = .442, .052
    for sy in (-1, 1):
        a, b = sorted((sy * (yo - sw), sy * yo)); mb.poly([(0, 0), (.10, 0), (run, rise - .10), (run, rise), (run - .30, rise), (0, .30)], a, b, W, group=f"wange{sy}")
        for u in (.32, 1.06, 1.94, 2.68): mb.bolt((u, sy * yo, u + .11), (0, sy, 0), .010, .004, washer=False)
    for i in range(1, n):
        z = i * d
        if broken and i in missing:
            for sy in (-1, 1): mb.nail((i * d - d / 2, sy * (yo - sw), z - .05), (0, -sy, 0), .006)
            continue
        bad = broken and i in tilted; R = Matrix.Rotation(math.radians(-22), 3, "X") if bad else None; drop = .08 if bad else 0.0
        a = max(0.0, (i - 1) * d - .022); e = i * d; m = a + (e - a) * rng.uniform(.47, .55)
        for q, (xa, xb) in enumerate(((a, m - .003), (m + .003, e - .004))):
            if broken and i in (2, 10) and q == 1 and name.endswith("B"): continue
            mb.plank((2 * (yo - sw) - .003, xb - xa, .036), ((xa + xb) / 2, 0, z - .018 - .0012 * q - drop), W, "floory", rot=R, ch=.007 if q else .009, skew=.002, rng=rng, edges="top")
            if not bad:
                for sy in (-1, 1): mb.nail(((xa + xb) / 2, sy * .35, z - .0012 * q), (0, 0, 1), .007, .002, segs=4)
        for sy in (-1, 1):
            if not (bad and sy > 0): mb.plank((d - .035, .038, .026), (e - d / 2, sy * (yo - sw - .013), z - .056), W, "floor", edges="none", tone=.85)
    for sy in (-1, 1):
        if broken and sy == 1:
            mb.plank((.42, .06, .046), (.15, sy * .419, .15 + .19 + .21), W, "post", edges="all", skew=.03, rng=rng, end="PAL_WoodEnd"); continue      # abgebrochener Pfosten
        y = sy * .417
        for k, u in enumerate((.09, 1.03, 1.97, run - .09)):
            th = .062 if k in (0, 3) else .046; z0 = u + .06; z1 = u + 1.17 + (.045 if k in (0, 3) else -.02)
            mb.plank((z1 - z0, th, .046), (u, y, (z0 + z1) / 2), W, "post", edges="all", ch=.005)
            if k in (0, 3): mb.plank((th + .018, .062, .016), (u, y, z1 + .008), W, "floor", ch=.006)
            for z in (u + .15, u + .235): mb.bolt((u, sy * .4405, z), (0, sy, 0), .008, .004, washer=False)
        mb.stick((.118, y, 1.118 + .055), (run - .118, y, run - .118 + 1.055), .062, .042, W, (-1, 0, 1), edges="all", ch=.012, group=f"lauf{sy}")
        mb.stick((.118, y, .118 + .62), (run - .118, y, run - .118 + .62), .02, .085, W, (-1, 0, 1), edges="all", ch=.004)
    if broken: mb.stick((d * 5 - .15, -.32, d * 5 + .001), (d * 5 + .06, .30, d * 5 + .012), .13, .02, "PAL_WoodFresh", (0, 0, 1), skew=.01, rng=rng)
    return mb.build_object(name)

def railing_wood(name="SM_Bld_RailingWood"):
    """Staketengelaender 1 x 1.0 m: Pfosten mit Kappe am -X-Ende (auf dem Zellen-Eckpunkt), Handlauf mit Unterzug, Fussholz, sieben Staketen,
    Schlossschrauben. Pivot Kantenmitte unten."""
    mb = Kit(); rng = random.Random(4); H = 1.0; x0, x1 = -.455, .455
    mb.plank((H - .03, .085, .085), (-.5, 0, (H - .03) / 2), "PAINT_B", "post", edges="all", ch=.007)
    c = H - .03; q = .045; mb.isle([(-.5 + sx * q, sy * q, z) for z in (c, c + .012) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] + [(-.5, 0, H)],
            [((3, 2, 1, 0), "PAINT_B", False)] + [((i, (i + 1) % 4, 4 + (i + 1) % 4, 4 + i), "PAINT_B", False) for i in range(4)] + [((4 + i, 4 + (i + 1) % 4, 8), "PAINT_B", False) for i in range(4)])
    mb.plank((.91, .098, .032), (0, 0, H - .045), "PAINT_B", "floor", edges="all", ch=.008, group="@handrail", wrap=True)
    mb.plank((.91, .05, .034), (0, 0, H - .096), "PAINT_B", "wall", edges="all", ch=.004)
    mb.plank((.91, .07, .046), (0, 0, .125), "PAINT_B", "wall", edges="all", ch=.006)
    for i in range(7): mb.plank((H - .28, .046 if i % 2 else .040, .021), (-.39 + i * .13, 0, .16 + (H - .28) / 2), "PAINT_A", "post", edges="all", ch=.004, tone=rng.uniform(.93, 1.04))
    for z in (.125, H - .096): mb.bolt((-.5, -.0425, z), (0, -1, 0), .009, .005, washer=False)
    return mb.build_object(name)

def _foundation(mb, rng, x, y, ruin):
    """Fundament eines Beins: Bruchsteine im Moertelbett, darauf ein Lagerstein; Oberkante 0.36 m, Unterkante -0.05 m."""
    mb.lathe([(.30, -.05), (.29, .10), (.22, .17)], (x, y, 0), "PAL_Ash", 9, soft=False)
    a0 = rng.uniform(0, 1); n = 6
    for k in range(n):
        a = a0 + math.tau * k / n; s = rng.uniform(.22, .28); r = .265
        tops = mb.stone(rng, (x + math.cos(a) * r, y + math.sin(a) * r), (s, .19, rng.uniform(.17, .25)), cuts=4, yaw=a + math.pi / 2 + rng.uniform(-.2, .2), ground=-.05, taper=(.75, .95))
        if ruin and k in (1, 4) and tops: mb.moss(tops[0], rng, lift=.014)
    tops = mb.stone(rng, (x, y), (.50, .47, .21), cuts=3, yaw=rng.uniform(-.2, .2), ground=.15, flat_top=True, taper=(.88, .96), el=(0, .25), keep=(.84, .95), mats=("PAL_RockDark", "PAL_Rock", "PAL_Ash"))
    if not ruin: mb.stone(rng, (x + .42 * (1 if x > 0 else -1), y + .1), (.18, .13, .09), cuts=4, ground=-.03)

def tower_frame(name="SM_Bld_TowerFrame", restored=False, seed=11):
    """Turm-Kerngeruest aus Rundholzbeinen und gesaegten Hoelzern. Ruine: Strebe y- oben gebrochen, ein Kabinentraeger durchgesackt, Moos,
    Flickhoelzer, Seilbandage. Ausgebaut: alles heil, dazu Seilrolle, Laterne, Erdungsdraht.
    Achsen und Hoehen (Kollision, data/tower_parts.json): Beine +-3.0 (Fuss) nach +-2.5 (9 m), Beine bis 8.56, Querhoelzer entlang Y
    8.56-8.78 auf den Beinkoepfen, Traeger entlang X 8.78-9.00, Dielen 9.00-9.045, Podeste 3.045 / 6.045 (x +-1.5..2.4, y -1..1).
    Im Laufweg (x -1.6..2.5, y -1.15..1.15) steht nur, was die Podeste traegt. Pivot Boden-Mitte."""
    rng = random.Random(seed); mb = Kit(); ruin = not restored; W = "PAL_WoodWeathered"; E = "PAL_WoodEnd"; IRON = "PAL_MetalRust" if ruin else "PAL_MetalDark"
    hb, ht, Ht = 3.0, 2.5, 9.0; hw = lambda z: hb + (ht - hb) * z / Ht; LEG_TOP = 8.56; post = .24; rad = lambda z: .148 - .026 * z / LEG_TOP
    leg = lambda sx, sy, z: Vector((sx * hw(z), sy * hw(z), z))
    for sx in (-1, 1):
        for sy in (-1, 1):
            _foundation(mb, rng, sx * hb, sy * hb, ruin)
            zs = 4.62 if sx * sy > 0 else 5.0                                                  # Stoss: zwei Stammlaengen, mit Laschen verbolzt
            mb.rod(leg(sx, sy, .33), leg(sx, sy, zs), rad(0), rad(zs) + .003, W, 16, E, mid=3, jit=.007, rng=rng)
            mb.rod(leg(sx, sy, zs), leg(sx, sy, LEG_TOP), rad(zs), rad(LEG_TOP), W, 16, E, mid=2, jit=.006, rng=rng)
            up = (leg(sx, sy, 1) - leg(sx, sy, 0)).normalized()
            for nx, ny in ((-sx, 0), (0, -sy)):                                                # innenliegende Stahllaschen am Stoss
                n = Vector((nx, ny, 0)); c = leg(sx, sy, zs) + n * (rad(zs) - .002)
                mb.strap(c - up * .3, c + up * .3, .085, .010, IRON, n)
                for t in (-.24, -.1, .1, .24): mb.bolt(c + up * t + n * .010, n, .014, .011, IRON, washer=False)
            for nx, ny in ((sx, 0), (0, sy), (-sx, 0), (0, -sy)):                                  # Stuetzenschuh: vier Winkel auf dem Lagerstein
                n = Vector((nx, ny, 0)); c = leg(sx, sy, .40) + n * (rad(0) - .004)
                mb.strap(c - up * .05, c + up * .2, .075, .008, IRON, n); mb.bolt(c + up * .13 + n * .008, n, .014, .011, IRON, washer=False)
                q = leg(sx, sy, .365) + n * (rad(0) + .035); mb.box((.09 if nx else .075, .075 if nx else .09, .010), q, IRON, 0.0)
            for z in (3.0, 6.0, LEG_TOP - .1):                                                    # Spannringe gegen Risse
                mb.rod(leg(sx, sy, z - .025), leg(sx, sy, z + .025), rad(z) + .008, None, IRON, 16)
    off = post / 2 + .03; broken = set() if restored else {("y-", 2)}; ENTRY = ("x-", 0); ENTRY_CLEAR = 2.0
    def side_pt(side, t, z, d):
        s = 1 if side[1] == "+" else -1; h = hw(z) + d
        return Vector((s * h, t * hw(z), z) if side[0] == "x" else (t * hw(z), s * h, z))
    def out(side): s = 1 if side[1] == "+" else -1; return Vector((s, 0, .0555)) if side[0] == "x" else Vector((0, s, .0555))
    def brace(side, a, b, d, reach=.10, ends=(True, True), mat=W, th=.05, wd=.18):
        """Diagonalbohle auf der Aussenseite: Koepfe stehen ueber das Bein vor, je Ende zwei Bolzen."""
        n = out(side).normalized(); p, q = side_pt(side, *a, d), side_pt(side, *b, d); u = (q - p).normalized()
        P, Q = p - u * (reach if ends[0] else 0), q + u * (reach if ends[1] else 0)
        mb.stick(P, Q, wd, th, mat, n, edges="all", ch=.007, skew=.02, rng=rng, end=E); w = n.cross(u)
        for e, c, s in ((ends[0], p, 1), (ends[1], q, -1)):
            if e:
                for k in (-1, 1): mb.bolt(c + n * (th / 2) + u * (s * (.02 + .05 * k)) + w * (.045 * k), n, .017, .014, IRON)
    def gusset(side, t, z, d, r=.17):
        """Knotenblech ueber der Kreuzung zweier Streben: achteckig, vier Bolzen."""
        n = out(side).normalized(); c = side_pt(side, t, z, d); x, y, k = Kit.frame(n); R = [c + y * (math.cos(math.tau * (i + .5) / 8) * r) + k * (math.sin(math.tau * (i + .5) / 8) * r) for i in range(8)]
        mb.loft([R, [p + n * .008 for p in R]], IRON)
        for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)): mb.bolt(c + y * (.1 * a) + k * (.1 * b) + n * .008, n, .014, .011, IRON, washer=False)
    for lvl, (z0, z1) in enumerate(((.6, 3.0), (3.0, 6.0), (6.0, 8.4))):
        for side in ("x+", "x-", "y+", "y-"):
            n = out(side); n.z = 0
            if lvl < 2:                                                                          # Riegel innen an den Beinen, mit Eisenwinkeln
                zg = z1 - .26; a, b = side_pt(side, -.965, zg, -(post / 2 + .04)), side_pt(side, .965, zg, -(post / 2 + .04))
                mb.stick(a, b, .165, .08, W, n, edges="all", ch=.007, end=E, skew=.01, rng=rng)
                for e, s in ((a, 1), (b, -1)):
                    u = (b - a).normalized() * s
                    for k in (.09, .2): mb.bolt(e + u * k - n * .04 + Vector((0, 0, .03 if k < .1 else -.03)), -n, .015, .012, IRON)
            if (side, lvl) in broken:                                                              # abgebrochene Strebe, Rest der zweiten haengt am Bolzen
                brace(side, (-1, z0), (-.25, z0 + (z1 - z0) * .38), off, ends=(True, False))
                p = side_pt(side, 1, z1 - .1, off); mb.stick(p + Vector((.05, 0, .1)), p + Vector((-.18, -.02, -1.15)), .18, .05, W, n, edges="all", skew=.06, rng=rng, end=E); mb.bolt(p + n * .025, n, .017, .014, IRON)
                continue
            if (side, lvl) == ENTRY:
                # Einstieg zur Treppe (Antritt bei x = -1.5, Lauf nach +X): kein Kreuz, nur zwei Kopfbaender oben in den Ecken. Lichte
                # Hoehe am Bein 2.0 m, in der Mitte bis unter den Riegel frei.
                for s_ in (-1, 1): brace(side, (s_ * 1.0, ENTRY_CLEAR), (s_ * .62, z1 - .3), off, reach=.04)
                continue
            brace(side, (-1, z0), (1, z1), off); brace(side, (1, z0), (-1, z1), off + .05)
            t = (hw(z0) - hw(z1)) / (hw(z0) + hw(z1)); gusset(side, 0, z0 + (z1 - z0) * hw(z0) / (hw(z0) + hw(z1)), off + .076)
    # Schild am Riegel ueber dem Einstieg: Bohle mit drei geschnitzten Tannen
    c = side_pt("x-", 0, 2.77, -(post / 2)) + Vector((-.028, 0, 0)); tilt = Matrix.Rotation(math.radians(4 if ruin else 0), 3, "X")
    mb.plank((1.24, .30, .035), c, "PAL_WoodDark", "side", rot=tilt @ Matrix.Rotation(math.pi, 3, "Z"), edges="all", ch=.008, skew=.012, rng=rng, end=E)
    cream = "PAL_CrateStencil"
    for k, (dy, s) in enumerate(((-.36, .8), (0, 1.0), (.38, .72))):
        for j in range(3):
            hh = (.10 - .012 * j) * s; ww = (.085 - .022 * j) * s; zb = (-.085 + .058 * j) * s
            tri = [c + tilt @ Vector((x, dy + u, zb + v)) for x in (-.0165, -.0225) for u, v in ((-ww, 0), (ww, 0), (0, hh))]
            mb.isle([p + Vector((-.0012 * j, 0, 0)) for p in tri], [((0, 1, 2), cream, False), ((5, 4, 3), cream, False)] + [((i, (i + 1) % 3, 3 + (i + 1) % 3, 3 + i), cream, False) for i in range(3)])
    for dy in (-.56, .56): mb.bolt(c + tilt @ Vector((-.0175, dy, 0)), (-1, 0, 0), .012, .008, IRON)
    # Podeste: zwei Unterzuege zwischen den Riegeln, Querlatten, ungleiche Bohlen; aussen ein Gelaender auf dem Riegel
    for z, xs in ((3.0, 1), (6.0, -1)):
        hb2 = hw(z - .26) - post / 2 - .04
        for x in (1.62, 2.30):
            mb.stick((xs * x, -hb2, z - .09), (xs * x, hb2, z - .09), .18, .12, W, (1, 0, 0), edges="all", ch=.007, end=E)
            for sy in (-1, 1): mb.box((.15, .10, .012), (xs * x, sy * (hb2 - .09), z - .186), IRON, 0.0); mb.strap((xs * x + .062, sy * (hb2 - .09), z - .18), (xs * x + .062, sy * (hb2 - .09), z - .03), .07, .006, IRON, (1, 0, 0), 2)
        for y in (-1.6, 1.6): mb.stick((xs * 1.68, y, z - .1), (xs * 2.24, y, z - .1), .13, .06, W, (0, 1, 0), end=E)
        y = -1.0; k = 0
        while y < .999:
            bw = min(rng.uniform(.15, .235), 1.0 - y); bw = 1.0 - y if 1.0 - y - bw < .1 else bw; o = rng.uniform(0, .018)
            mb.plank((.9 - o, bw - .006, .044), (xs * (1.95 - o / 2), y + bw / 2, z + .023 - .0012 * (k % 2)), W, "floor", ch=.006, skew=.004, rng=rng, end=E)
            for x in (1.62, 2.30):
                for s in (-.28, .28): mb.nail((xs * x, y + bw / 2 + s * bw, z + .0445 - .0012 * (k % 2)), (0, 0, 1), .009, .002, segs=4)
            y += bw; k += 1
        # Absturzsicherung hinter den Bohlen, aussen am Riegel: Innenseite mindestens 2.62 m, die Laufwege (Kapsel bis 2.55 m) bleiben frei
        zr = z - .18; gx = hw(z - .26) - post / 2; xr = max(gx + .035, 2.66)
        for y in (-1.25, 0, 1.25):
            mb.plank((1.24, .075, .07), (xs * xr, y, zr + .54), W, "sidep", edges="all", ch=.006, end=E); mb.bolt((xs * (xr + .035), y, zr - .02), (xs, 0, 0), .013, .009, IRON)
            if xr - .035 - gx > .004: mb.box((xr - .035 - gx, .07, .12), (xs * (gx + (xr - .035 - gx) / 2), y, z - .26), W, 0.0)
        for zz, h in ((zr + 1.08, .11), (zr + .66, .10)): mb.plank((2.75, h, .035), (xs * (xr + .0525), 0, zz), W, "side", edges="all", ch=.006, skew=.02, rng=rng, end=E)
    # Querhoelzer entlang Y auf den Beinkoepfen, Traeger entlang X darueber, Wechsel dazwischen
    tx = hw(LEG_TOP); ext = 3.5
    for sx in (-1, 1):
        mb.plank((2 * ext, .26, .22), (sx * tx, 0, 8.67), W, "floory", edges="all", ch=.008, end=E)
        for y in (-3.42, 3.42): mb.strap((sx * tx - .11, y, 8.782), (sx * tx + .11, y, 8.782), .04, .004, IRON, (0, 0, 1))
        for sy in (-1, 1):                                                                        # Kopfplatte und Klauen am Bein
            for nx in (-1, 1):
                p = Vector((sx * tx + nx * .131, sy * tx, 8.62)); mb.strap(p + Vector((0, 0, -.22)), p + Vector((0, 0, .12)), .10, .009, IRON, (nx, 0, 0))
                for dz in (.05, -.14): mb.bolt(p + Vector((nx * .009, 0, dz)), (nx, 0, 0), .015, .012, IRON, washer=False)
    ys = [-3.4, -2.4, -1.6, 0.0, .8, 1.6, 2.4, 3.4]
    for y in ys:
        sag = .18 if ruin and y == .8 else 0.0                                                   # durchgesackter Traeger: liegt nur noch einseitig auf
        x1 = ext - (.6 if sag else 0.0)
        mb.stick((-ext, y, 8.89), (x1, y, 8.89 - sag), .22, .14, W, (0, 1, 0), edges="all", ch=.008, end=E, skew=0 if not sag else .03, rng=rng)
        if not sag:
            for sx in (-1, 1):
                p = Vector((sx * tx, y - .0705, 8.80)); mb.strap(p + Vector((0, 0, -.10)), p + Vector((0, 0, .10)), .06, .005, IRON, (0, -1, 0), 2)      # Sparrennagel-Laschen
    for a, b in zip(ys[:-1], ys[1:]):                                                                # Wechsel (Aussteifung) zwischen den Traegern
        if b - a > 1.2: xsb = (-1.72, 1.72)                                                       # am Treppenloch: Lochrand
        elif abs(a) < 1.7 and abs(b) < 1.7: xsb = (-1.72, 1.72, 2.95) if not ruin else (-2.95,)
        else: xsb = (-2.95, -.9, .9, 2.95)
        for x in xsb: mb.stick((x, a + .071, 8.90), (x, b - .071, 8.90), .16, .055, W, (1, 0, 0), edges="none")
    if ruin:                                                                                          # aufgedoppelter Traeger (Flickstelle) und Stuetzholz
        mb.stick((-2.2, .905, 8.86), (1.2, .905, 8.80), .17, .05, "PAL_WoodFresh", (0, 1, 0), edges="all", end=E, skew=.02, rng=rng)
        for x in (-2.0, -1.0, 0, 1.0): mb.bolt((x, .931, 8.856 - (x + 2.2) * .0176), (0, 1, 0), .014, .011, "PAL_MetalDark")
    for sx in (-1, 1):                                                                                 # Kopfbaender unter der Auskragung
        for y in (-2.4, 2.4):
            a, b = Vector((sx * (hw(7.6) + .12), y, 7.6)), Vector((sx * 3.3, y, 8.79)); mb.stick(a, b, .12, .12, W, (0, 1, 0), edges="all", ch=.007, end=E)
            for sy in (-1, 1): mb.bolt(a.lerp(b, .12) + Vector((0, sy * .06, 0)), (0, sy, 0), .015, .011, IRON); mb.bolt(a.lerp(b, .93) + Vector((0, sy * .06, 0)), (0, sy, 0), .015, .011, IRON)
    for sy in (-1, 1):
        for x in (-tx, tx):
            a, b = Vector((x, sy * (hw(7.6) + .12), 7.6)), Vector((x, sy * 3.3, 8.57)); mb.stick(a, b, .12, .12, W, (1, 0, 0), edges="all", ch=.007, end=E)
            for s in (-1, 1): mb.bolt(a.lerp(b, .12) + Vector((s * .06, 0, 0)), (s, 0, 0), .015, .011, IRON); mb.bolt(a.lerp(b, .93) + Vector((s * .06, 0, 0)), (s, 0, 0), .015, .011, IRON)
    # Kabinenpfosten auf den Traegern (y = +-2.4 bzw. 0), mit Fusswinkel und Kopfbolzen
    for x, y in ((-2.4, -2.4), (0, -2.4), (2.4, -2.4), (2.4, 0), (2.4, 2.4), (0, 2.4), (-2.4, 2.4), (-2.4, 0)):
        mb.plank((2.445, .14, .14), (x, y, 9.0 + 2.445 / 2), W, "post", edges="all", ch=.008)
    # Kopfschwelle rundum auf Pfosten (Auflager Dach). Innen bei 2.32 m, aussen bis 2.525 m = Aussenseite der Kabinenwaende: so deckt sie die
    # Wandkrone ganz (Befund 22.12.2026: bei 2.48 m blieb ein Haarspalt zum Himmel). Laengs durchlaufend, quer stumpf dazwischen, verlascht.
    p_out, p_in = 2.525, 2.32; pw = p_out - p_in; pc = (p_out + p_in) / 2
    for sy in (-1, 1): mb.plank((2 * p_out, pw, .14), (0, sy * pc, 11.515), W, "floor", edges="all", ch=.008, end=E)
    for sx in (-1, 1):
        mb.plank((2 * p_in, pw, .14), (sx * pc, 0, 11.515), W, "floory", edges="all", ch=.008)
        for sy in (-1, 1): mb.strap((sx * (p_in - .002), sy * 2.06, 11.49), (sx * (p_in - .002), sy * 2.31, 11.49), .05, .005, IRON, (-sx, 0, 0), 3)
    # Eckleisten der Kabine (Befund 22.12.2026): Die Waende (5 cm, mittig auf der Zellkante 2.5 m) enden genau an der Zellkante. An jeder
    # Aussenecke fehlte ein Quadrat; die Leiste fuellt es (2.5 .. 2.545 m), beruehrt die Wandenden nur flaechig, aussen buendig mit den
    # Fensterrahmen. Steht auf dem Kabinenboden (9.045) und traegt die Kopfschwelle (11.445). Teil des Kerns, weil kein Wandteil weiss,
    # dass es an einer Ecke steht.
    for sx in (-1, 1):
        for sy in (-1, 1): mb.plank((2.4, .045, .045), (sx * 2.5225, sy * 2.5225, 10.245), W, "post", edges="all", ch=.005)
    # Kleinzeug am Geruest: Erdungsdraht, Seilrolle am Zapfen, Laterne am Kopfband
    l = lambda z, r=0.0: leg(1, 1, z) + Vector((1, 1, 0)).normalized() * (rad(z) + r)
    if restored:                                              # Fallrohr vom Rinnenablauf zur Kabinenecke, endet gerade ueber dem Umgang (Laufweg bleibt frei)
        T, k = 11.585, 2.60; e = 3.355; pipe = [(e, e, T + .085), (e, e, T - .02), (k + .12, k + .12, T - .22), (k, k, T - .34), (k, k, T - 2.30)]
        mb.tube(pipe, .034, "PAL_MetalGrey", 10)
        for z in (T - .6, T - 1.75): mb.rod((k, k, z - .015), (k, k, z + .015), .041, None, "PAL_MetalDark", 10); mb.box((.05, .02, .02), (k - .04, k - .04, z), "PAL_MetalDark", 0.0, rot=Matrix.Rotation(math.radians(45), 3, "Z"))
        mb.tube([l(z, .010) for z in (.05, 1.5, 3.2, 5.0, 6.8, 8.4)], .006, "PAL_Brass", 5)
        for z in (.8, 2.2, 3.7, 5.6, 7.4): mb.box((.028, .028, .016), l(z, .006), IRON, 0.0, rot=Matrix.Rotation(math.radians(45), 3, "Z"))
    p = leg(1, -1, 1.62) + Vector((0, -rad(1.6), 0)); mb.rod(p + Vector((0, .02, 0)), p + Vector((0, -.17, .035)), .016, .014, "PAL_WoodDark", 8, E)
    if restored:
        for k in range(4): mb.coil(p + Vector((.006 * (k % 2), -.045 - .026 * k, -.17 - .012 * (k % 3))), (.05 * (k - 1), 1, .04), .145 + .006 * (k % 2), .0125, squash=1.25)
        mb.coil(p + Vector((0, -.09, -.20)), (0, 0, 1), .06, .012, segs=10)
        q = Vector((-tx, -3.02, 8.02)); mb.tube([q, q + Vector((0, 0, -.16))], .004, IRON, 5); g = q + Vector((0, 0, -.44))
        mb.lathe([(.055, 0), (.075, .012), (.075, .04), (.05, .055)], g, "PAL_SignalRed", 12); mb.lathe([(.045, .055), (.06, .10), (.06, .15), (.042, .19)], g, "PAL_LampWarm", 12); mb.lathe([(.05, .19), (.07, .20), (.04, .245), (.02, .28)], g, "PAL_SignalRed", 12)
    else:                                                                                             # Ruine: Flickholz, Seilbandage, Moos
        mb.tube([l(z, o) for z, o in ((8.3, .01), (7.0, .02), (5.8, .06), (4.9, .16), (4.3, .13), (4.1, .2))], .006, "PAL_MetalRust", 5)
        for k in range(6): mb.rod(leg(1, 1, 1.35 + .034 * k), leg(1, 1, 1.35 + .034 * (k + 1) - .002), rad(1.4) + .016 + .003 * (k % 2), None, "PAL_Rope", 14)
        c = leg(1, -1, 2.0); n = Vector((1, -1, 0)).normalized()
        mb.stick(c + n * (rad(2) + .012) + Vector((0, 0, -.5)), c + n * (rad(2) + .012) + Vector((.02, 0, .45)), .13, .03, "PAL_WoodFresh", n, edges="all", skew=.02, rng=rng, end=E)
        for dz in (-.4, -.33, .3, .37): mb.nail(c + n * (rad(2) + .027) + Vector((0, 0, dz)), n, .009, .003)
        for x, y, z, s in ((1.9, .72, 3.0445, .17), (2.2, -.8, 3.0445, .13), (-1.75, .85, 6.0445, .15), (-2.2, -.5, 6.0445, .12)):
            mb.moss([(x + math.cos(a) * s * rng.uniform(.7, 1.1), y + math.sin(a) * s * rng.uniform(.6, 1), z) for a in (0, 1, 2, 3, 4.1, 5.2)], rng, lift=.012, sink=.004)
        for x, y in ((-3.3, -3.4), (3.2, 2.4), (-tx, 3.3), (2.9, -2.4)):
            z = 8.782 if x == -tx else 9.002; mb.moss([(x + math.cos(a) * .15, y + math.sin(a) * .06, z) for a in (0, 1, 2, 3, 4.1, 5.2)], rng, lift=.014, sink=.004)
    return mb.build_object(name)

# --- Dach -------------------------------------------------------------------------------------------------------------
def _clip(poly, f):
    """Schneidet ein konvexes Vieleck auf f(p) >= 0 zu (Sutherland-Hodgman)."""
    out = []
    for i, p in enumerate(poly):
        q = poly[(i + 1) % len(poly)]; a, b = f(p), f(q)
        if a >= 0: out.append(p)
        if (a >= 0) != (b >= 0): t = a / (a - b); out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
    return out

class Slope:
    """Dachflaeche: o = Traufmitte, ax = Traufrichtung, d = Falllinie nach oben, n = Normale; half(s) = halbe Breite im Abstand s von der Traufe."""
    def __init__(self, o, ax, d, length, half):
        self.o, self.ax, self.d, self.len, self.half = Vector(o), Vector(ax).normalized(), Vector(d).normalized(), length, half; self.n = self.ax.cross(self.d)
    def at(self, u, s, h=0.0): return self.o + self.ax * u + self.d * s + self.n * h
    def rot(self, turn=0.0): return Matrix((self.ax, self.d, self.n)).transposed() @ Matrix.Rotation(turn, 3, "Z")

def shakes(mb, rng, S, rows=14, width=.235, mat="PAINT_A", gone=lambda u, s: False, ruin=False, base=.032, over=.045, accent=("PAL_WoodDark", .10)):
    """Schindeldach: gespaltene Bretter in Reihen, jede Schindel ein Keil (unten dick, oben duenn), ungleich breit und lang, im Verband
    versetzt, am Grat schraeg geschnitten. gone(u, s) = Schindel fehlt."""
    ex = S.len / rows; L = ex * 1.42
    for r in range(rows):
        s0 = r * ex - (over if r == 0 else 0); s1 = min(r * ex + L, S.len - .01); H = S.half(max(s0, 0)); u = -H - rng.uniform(.0, .16)
        while u < H:
            w = width * rng.uniform(.62, 1.35); a, b = u + .003, u + w - .003; u += w; drop = rng.uniform(-.016, .016) if r else rng.uniform(-.004, .004)
            q = _clip(_clip([(a, s0 + drop), (b, s0 + drop + rng.uniform(-.006, .006)), (b, s1), (a, s1)], lambda p: S.half(p[1]) + .004 - p[0]), lambda p: S.half(p[1]) + .004 + p[0])
            if len(q) < 3: continue
            cu, cs = sum(p[0] for p in q) / len(q), sum(p[1] for p in q) / len(q)
            if gone(cu, s0 + .08) or (ruin and rng.random() < .035): continue
            tw = rng.uniform(.9, 1.25); lift = rng.uniform(0, .004); m = mat
            if rng.random() < accent[1]: m = accent[0]
            turn = 0.0
            if ruin and rng.random() < .10: turn = rng.uniform(-.09, .09); lift += .006
            k = lambda s: (s - s0) / (s1 - s0); lo = lambda s: base + lift + .018 * (1 - k(s)); hi = lambda s: lo(s) + (.0155 * tw) * (1 - k(s)) + .0035
            if turn: q = [(cu + (x - cu) * math.cos(turn) - (y - s1) * math.sin(turn), s1 + (y - s1) * math.cos(turn) + (x - cu) * math.sin(turn)) for x, y in q]
            mb.loft([[S.at(x, y, lo(y)) for x, y in q], [S.at(x, y, hi(y)) for x, y in q]], m, tone=rng.uniform(.80, 1.10) * (.80 if m != mat else 1))

def _roof_board(mb, quad, nrm, th, mat, tone=1.0):
    """Dachbrett als flaches Prisma ohne Fase: quad = 4 Ecken der Unterseite, nrm = Flaechennormale nach aussen, th = Dicke."""
    mb.loft([list(quad), [p + nrm * th for p in quad]], mat, tone=tone, even=1.62)

def gutter(mb, a, b, r=.055, mat="PAL_MetalGrey", hooks=6, up=(0, 0, 1)):
    """Halbrunde Dachrinne von a nach b (Mitte Oberkante), mit Rinnenhaken und Endboeden."""
    a, b = Vector(a), Vector(b); x = (b - a).normalized(); u = Vector(up); y = u.cross(x).normalized(); t = .004; n = 8
    prof = [(math.cos(math.pi * (1 + i / n)) * r, math.sin(math.pi * (1 + i / n)) * r) for i in range(n + 1)] + [(math.cos(math.pi * (2 - i / n)) * (r - t), math.sin(math.pi * (2 - i / n)) * (r - t)) for i in range(n + 1)]
    mb.loft([[p + y * c + u * s for c, s in prof] for p in (a, b)], mat, None, True, (n, 2 * n + 1))
    for p, s in ((a, 1), (b, -1)): mb.loft([[p + x * (s * o) + y * (math.cos(math.pi * (1 + i / n)) * r) + u * (math.sin(math.pi * (1 + i / n)) * r) for i in range(n + 1)] for o in (-.004, .0)], mat)
    for i in range(hooks):
        p = a.lerp(b, (i + .5) / hooks); mb.tube([p + y * (math.cos(math.pi * (1 + k / 6)) * (r + .004)) + u * (math.sin(math.pi * (1 + k / 6)) * (r + .004)) for k in range(7)], .005, "PAL_MetalDark", 4)

def stove_pipe(mb, x, y, z0, z1, roof_z, slope_n=(0, 0, 1), rust=False):
    """Ofenrohr mit Dachkragen, Muffen und Regenhut auf drei Buegeln."""
    m = "PAL_MetalRust" if rust else "PAL_MetalDark"; mb.rod((x, y, z0), (x, y, z1), .088, None, m, 18)
    mb.lathe([(.20, -.02), (.19, .012), (.10, .10), (.094, .19)], (x, y, roof_z), "PAL_MetalGrey", 18, slope_n)
    zz = [z1 - .02, (roof_z + z1) / 2 + .08]
    for z in zz: mb.lathe([(.089, z - .02), (.098, z - .014), (.098, z + .014), (.089, z + .02)], (x, y, 0), m, 18)
    for k in range(3): a = math.tau * k / 3; mb.box((.006, .02, .17), (x + math.cos(a) * .092, y + math.sin(a) * .092, z1 + .07), "PAL_MetalDark", 0.0, rot=Matrix.Rotation(a, 3, "Z"))
    mb.lathe([(.165, z1 + .13), (.168, z1 + .138), (.06, z1 + .20), (.012, z1 + .215)], (x, y, 0), m, 18)

def hip_cap(mb, p0, p1, n0, n1, w=.13, t=.006, mat="PAL_MetalGrey", nails=5):
    """Gefalztes Grat- oder Firstblech: zwei Schenkel entlang p0-p1, Wulst auf dem Falz. n0 / n1 = Normalen der beiden Dachflaechen."""
    p0, p1 = Vector(p0), Vector(p1); x = (p1 - p0).normalized()
    for n, o in ((Vector(n0), Vector(n1)), (Vector(n1), Vector(n0))):
        n = n.normalized(); s = x.cross(n); s = -s if s.dot(o) > 0 else s
        mb.loft([[p, p + s * w, p + s * w + n * t, p + n * t] for p in (p0, p1)], mat)
        for i in range(nails): mb.nail(p0.lerp(p1, (i + .5) / nails) + s * (w * .72) + n * t, n, .009, .004, "PAL_MetalDark", 5)
    m = (Vector(n0) + Vector(n1)).normalized(); mb.rod(p0 + m * .006, p1 + m * .006, .016, None, mat, 8)

def roof_pyramid(name="SM_Bld_RoofPyramid", holes=(), pipe=True, size=(3.3, 1.6, 14, 2.525, .05, 0.0)):
    """Zeltdach: Schalung (14 Brettlagen je Seite), darauf 14 Reihen gespaltene Schindeln (PAINT_A), Sparren mit Koepfen unter dem Ueberstand,
    Gratbleche, Traufbrett (PAINT_B), Dachrinne mit Ablaufstutzen, Ofenrohr, Spitze mit Blitzableiter; Fries auf der Kopfschwelle. Traufe +-3.3 m.
    holes: Liste (seite, lage 0..6, segment 0..2) fehlender Stellen (Ruine: dazu lose Schindeln, Moos, haengende Rinne, Blechflicken).
    size = Traufe, Hoehe, Brettlagen, Wandflucht aussen, Dicke und Unterkante des Frieses (Turm; kleine Haeuser: assets_build.roof_pyramid).
    Pivot = Mitte auf Kopfschwellen-Oberkante.
    Dicht von innen (User-Befund 22.12.2026): Schalbretter sind am Grat schraeg geschnitten und reichen darueber, die drei Bretter einer Lage
    ueberlappen sich um 5 mm auf verschiedener Hoehe, der Fries schliesst den Spalt zwischen Kopfschwelle und Dachunterseite."""
    ruin = bool(holes); rng = random.Random(77 if ruin else 76); mb = Kit(); (e, h, n, fo, ft, fz), th = size, .024; W = "PAL_WoodWeathered"; IRON = "PAL_MetalRust" if ruin else "PAL_MetalDark"
    TIN = "PAL_MetalRust" if ruin else "PAL_MetalGrey"
    up = Vector((0, 0, 1)); base = .12; slope = math.hypot(e, h); lap = .02; half = lambda s: e * (1 - s / slope)
    sides = [(Vector((0, -1, 0)), Vector((1, 0, 0))), (Vector((1, 0, 0)), Vector((0, 1, 0))), (Vector((0, 1, 0)), Vector((-1, 0, 0))), (Vector((-1, 0, 0)), Vector((0, -1, 0)))]
    P = [Slope(nrm * e + up * base, ax, -nrm * e + up * h, slope, half) for nrm, ax in sides]
    def gone(si):
        def f(u, s):
            c = int(s / slope * 7); m = e * (1 - (c + .5) / 7) / 3
            return (si, c, 0 if u < -m else 2 if u > m else 1) in holes
        return f
    for si, S in enumerate(P):
        nrm, ax = sides[si]
        for ci in range(n):
            s0, s1 = ci * slope / n - lap, min((ci + 1) * slope / n + lap, slope - .02); c7 = ci // 2; m = e * (1 - (c7 + .5) / (n / 2)) / 3; h0, h1 = half(s0) + .012, half(s1) + .012
            segs = [(0, (-h0, -m + .005), (-h1, -m + .005)), (1, (-m - .005, m + .005), (-m - .005, m + .005)), (2, (m - .005, h0), (m - .005, h1))] if h1 > m + .05 else [(1, (-h0, h0), (-h1, h1))]
            for k, (a0, b0), (a1, b1) in segs:
                if (si, c7, k) in holes or (len(segs) == 1 and any((si, c7, kk) in holes for kk in range(3))): continue
                l = .003 * (ci % 2) + (.0015 if k == 1 else 0.0)
                _roof_board(mb, [S.at(a0, s0, l), S.at(b0, s0, l), S.at(b1, s1, l), S.at(a1, s1, l)], S.n, th, W)
        shakes(mb, rng, S, rows=n, gone=gone(si), ruin=ruin)
        # Sparren: sichtbar in der Kabine und als profilierte Koepfe unter dem Ueberstand
        for k in range(-5, 6):
            u = k * .58; s1 = min(slope * (1 - abs(u) / e) - .07, slope - .10)
            if s1 < .35: continue
            w = .03; z1 = -.004
            sec = [(.035, z1), (.035, -.045), (.075, -.095), (.14, -.105), (s1, -.105), (s1, z1)]
            mb.loft([[S.at(u + o, s, z) for s, z in sec] for o in (-w, w)], W, tone=rng.uniform(.9, 1.05))
    # Fries auf der Kopfschwelle: aussen buendig mit der Kabinenwand (2.525 m), reicht 2 cm in die Schalung
    fi = fo - ft; ft_ = base + h * (1 - (fi if h / e < .6 else fo - ft / 2) / e) + .018
    for nrm, ax in sides:
        lx = abs(nrm.y) > .5; mb.plank((2 * fo if lx else 2 * fi, ft_ - fz, ft), nrm * (fo - ft / 2) + up * ((ft_ + fz) / 2), W, "wall", rot=None if lx else Matrix.Rotation(math.radians(90), 3, "Z"), edges="none")
    # Gratsparren innen, Gratbleche aussen
    for i, (sx, sy) in enumerate(((1, -1), (1, 1), (-1, 1), (-1, -1))):
        mb.stick((sx * (e - .1), sy * (e - .1), base - .02), (sx * .06, sy * .06, base + h - .10), .14, .08, W, (sx, -sy, 0), edges="all", end="PAL_WoodEnd")
        a, b = P[i], P[(i + 1) % 4]; o = .080
        q0, q1 = Vector((sx * (e + .03), sy * (e + .03), base - .015 + o * 1.12)), Vector((sx * .03, sy * .03, base + h * (1 - .03 / e) + o * 1.12))
        if not (ruin and i == 2): hip_cap(mb, q0, q1, a.n, b.n, mat=TIN)
        else: hip_cap(mb, q0.lerp(q1, .38), q1, a.n, b.n, mat=TIN, nails=3)
    # Traufbrett und Rinne
    for i, (nrm, ax) in enumerate(sides):
        R = Matrix.Rotation(math.radians(90 * i), 3, "Z"); c = nrm * (e + .012) + up * (base - .030)
        if ruin and i == 1: mb.plank((3.9, .10, .024), c - ax * 1.35, "PAINT_B", "wall", rot=R, edges="all", skew=.03, rng=rng); mb.plank((2.1, .10, .024), c + ax * 1.75 - up * .05, "PAINT_B", "wall", rot=R @ Matrix.Rotation(.05, 3, "Y"), edges="all", skew=.05, rng=rng)
        else: mb.plank((2 * e + .048 if i % 2 == 0 else 2 * e, .10, .024), c, "PAINT_B", "wall", rot=R, edges="all")
        g = nrm * (e + .024 + .062) + up * (base - .012)
        if not ruin: gutter(mb, g - ax * (e + .085), g + ax * (e + .085), mat=TIN)
        elif i == 0: gutter(mb, g - ax * 3.2, g + ax * .9 - up * .05, mat=TIN, hooks=4)
        elif i == 3: gutter(mb, g - ax * 1.1 - up * .09 + nrm * .05, g + ax * 3.1, mat=TIN, hooks=3)
    if not ruin: mb.lathe([(.040, -.030), (.062, .02), (.062, .045)], (e + .055, e + .055, base - .02), TIN, 12)      # Ablaufstutzen; das Fallrohr haengt am Geruest (tower_frame)
    # Ofenrohr (gleiche Lage wie der fruehere Kamin), Spitze mit Kugel und Fangstange, Laufrost
    x, y = 1.0, .8; rz = base + h * (1 - 1.0 / e) + .05
    if pipe: stove_pipe(mb, x, y, rz - .10, base + h * .55 + .80, rz, P[1].n, ruin)
    if pipe and not ruin:
        for a, b in ((1.95, .35), (1.45, 1.60)): mb.tube([(x, y, base + h * .55 + .55), (a, b, base + h * (1 - max(a, b) / e) + .06)], .004, IRON, 4)
    t = base + h; mb.lathe([(.15, t - .055), (.14, t + .04), (.05, t + .10), (.035, t + .16)], (0, 0, 0), TIN, 14)
    mb.lathe([(.012, t + .15), (.05, t + .185), (.062, t + .22), (.05, t + .255), (.012, t + .29)], (0, 0, 0), "PAL_Brass", 14); mb.rod((0, 0, t + .27), (.0 if not ruin else .10, 0, t + .85), .011, .004, IRON, 8)
    if ruin:                                                  # Flicken aus Blech, Moospolster, Ast auf dem Dach
        for si, u, s, w, l, tr in ((0, -1.45, 1.05, .8, .62, .06), (2, .8, .55, .9, .55, -.05), (3, -.3, 1.0, .7, .6, .03)):
            S = P[si]; R = S.rot(tr); mb.box((w, l, .006), S.at(u, s, .088), "PAL_MetalRust", 0.0, rot=R)
            for a in (-1, 0, 1):
                for b in (-1, 1): mb.nail(S.at(u, s, .091) + R @ Vector((a * (w / 2 - .05), b * (l / 2 - .04), 0)), S.n, .011, .004)
        for si, u, s, r in ((0, 1.7, .55, .22), (0, 1.2, .82, .16), (1, -1.6, .55, .25), (1, -.4, 1.15, .17), (2, -1.9, .5, .24), (2, -1.35, .83, .18), (3, 1.55, .54, .23), (3, 1.0, 1.4, .15), (2, -.2, 2.0, .16)):
            S = P[si]; mb.moss([S.at(u + math.cos(a) * r * rng.uniform(.7, 1.15), s + math.sin(a) * r * .62 * rng.uniform(.7, 1.1), .074) for a in (0, .9, 1.8, 2.6, 3.6, 4.5, 5.4)], rng, lift=.022, sink=.02)
        S = P[0]; mb.tube([S.at(-.6, .5, .10), S.at(-.1, .66, .12), S.at(.5, .7, .11), S.at(1.0, .95, .13)], [.022, .019, .014, .006], "PAL_Bark", 6); mb.tube([S.at(.1, .68, .12), S.at(.35, .95, .15), S.at(.42, 1.2, .16)], [.012, .009, .004], "PAL_Bark", 5)
    return mb.build_object(name)

def antenna_mast(name="SM_Bld_AntennaMast", fallen=False):
    """Funkantenne 4 m: Gittermast-Fuss, Rohr, zwei Dipole mit Isolatoren, Kabel, drei Abspannseile mit Spannschloessern (Anker auf dem Dach des
    Turms, Lage siehe build_style_scene.tower). fallen: geknickt, Seile gerissen. Pivot Fuss-Mitte."""
    mb = Kit(); G = "PAL_MetalRust" if fallen else "PAL_MetalGrey"; D = "PAL_MetalDark"
    bend = lambda z: Vector((max(0.0, z - 2.3) * (.13 if fallen else 0), 0, z))
    mb.box((.22, .22, .012), (0, 0, .006), D, 0.0)
    for a in range(4): mb.bolt((.08 * (1 if a % 2 else -1), .08 * (1 if a // 2 else -1), .012), (0, 0, 1), .012, .010, D)
    mb.rod(bend(.01), bend(1.6), .036, .034, G, 12); mb.rod(bend(1.55), bend(2.3), .028, .027, G, 12); mb.rod(bend(2.3), bend(4.0), .024, .016, G, 12)
    for z in (1.58, 2.3): mb.rod(bend(z - .035), bend(z + .035), .043 if z < 2 else .036, None, D, 12)
    for z, L in ((3.2, .9), (3.7, .6)):
        c = bend(z); mb.box((.07, .05, .07), c, D, 0.004); mb.rod(c - Vector((L / 2, 0, 0)), c + Vector((L / 2, 0, 0)), .011, None, G, 8)
        for sx in (-1, 1): mb.rod(c + Vector((sx * .07, 0, 0)), c + Vector((sx * .13, 0, 0)), .019, None, "PAL_CrateStencil", 8); mb.lathe([(.006, -.012), (.016, 0), (.006, .012)], c + Vector((sx * L / 2, 0, 0)), D, 8, (1, 0, 0))
    mb.tube([bend(z) + Vector((.034 if z < 1.6 else .028, .012, 0)) for z in (.06, .8, 1.5, 2.3, 3.16)], .006, D, 5)
    for z in (.5, 1.1, 1.9, 2.7): mb.rod(bend(z - .008), bend(z + .008), .044 if z < 1.6 else .038, None, D, 8)
    if not fallen:
        for x, y, z in ((.85, -.85, 0.75), (.85, .55, 0.10), (-.55, -.85, 0.10)):
            t, a = Vector((0, 0, 2.52)), Vector((x, y, z)); u = (t - a).normalized(); mb.tube([t, a + u * .22], .0045, D, 4)
            mb.rod(a + u * .06, a + u * .20, .011, None, "PAL_Brass", 6); mb.tube([a, a + u * .07], .005, D, 4); mb.lathe([(.028, -.03), (.024, .012), (.01, .03)], a, D, 8)
        mb.rod((0, 0, 2.49), (0, 0, 2.55), .04, None, D, 10)
    else:
        mb.tube([bend(2.45), bend(2.1) + Vector((-.10, .06, 0)), bend(1.5) + Vector((-.14, .16, 0)), bend(1.2) + Vector((-.06, .30, 0))], .0045, D, 4)
    return mb.build_object(name)

def utility_pole(name="SM_Env_UtilityPole"):
    """Holzmast 8 m: geteerter Stamm, zwei Traversen mit Streben, Glasisolatoren, Steigeisen, Blechnummer, Erdungsdraht. Pivot Boden-Mitte.
    Isolatoren aussen bei x = +-0.55, Hoehe 7.46 (dort haengt das Kabel)."""
    mb = Kit(); rng = random.Random(6); D = "PAL_WoodDark"; I = "PAL_MetalDark"
    mb.rod((0, 0, -.05), (0, 0, 7.95), .165, .115, D, 16, "PAL_WoodEnd", mid=4, jit=.012, rng=rng); mb.lathe([(.13, 7.93), (.135, 7.95), (.02, 8.02)], (0, 0, 0), "PAL_MetalGrey", 12)
    for z, L, xs in ((7.40, 1.42, (-.55, -.2, .2, .55)), (6.85, 1.0, (-.38, .38))):
        mb.plank((L, .115, .085), (0, -.145, z), D, "wall", edges="all", ch=.007, skew=.006, rng=rng, end="PAL_WoodEnd"); mb.bolt((0, -.1875, z), (0, -1, 0), .016, .014, I)
        for sx in (-1, 1): mb.strap((sx * L * .34, -.1885, z - .02), (sx * .03, -.1885 + .06, z - .42), .035, .006, I, (0, -1, 0)); mb.bolt((sx * L * .34, -.194, z - .02), (0, -1, 0), .010, .008, I, washer=False)
        for x in xs:
            mb.rod((x, -.145, z + .05), (x, -.145, z + .13), .010, None, I, 6); mb.lathe([(.040, z + .085), (.046, z + .10), (.030, z + .125), (.040, z + .145), (.030, z + .165), (.034, z + .19), (.012, z + .21)], (x, -.145, 0), "PAL_Glass", 12)
    for k in range(9):
        z = 2.6 + k * .42; a = (.35 if k % 2 else math.pi - .35); r = .165 - .05 * z / 8; c, s = math.cos(a), math.sin(a)
        mb.tube([(c * (r - .02), s * (r - .02), z), (c * (r + .13), s * (r + .13), z), (c * (r + .135), s * (r + .135), z + .03)], .009, I, 5)
    mb.tube([(.0, -(.163 - .05 * z / 8), z) for z in (0, 2, 4, 6, 7.2)], .006, "PAL_MetalGrey", 4)
    mb.box((.11, .004, .15), (.02, -.158, 1.75), "PAL_MetalGrey", 0.0); mb.box((.08, .003, .028), (.02, -.1615, 1.78), "PAL_SignalRed", 0.0); mb.box((.05, .003, .018), (.02, -.1615, 1.725), I, 0.0)
    for x in (-.02, .06): mb.nail((x, -.16, 1.75 + (.06 if x > 0 else -.06)), (0, -1, 0), .006, .003)
    return mb.build_object(name)

def leaf_ball(mb, rng, loc, r, scale=(1, 1, 1), mats=("PAL_PinNeedleDark", "PAL_PinNeedle", "PAL_PinNeedleLite"), jitter=0.2,
              cut=0.5, lims=(-0.3, 0.42), squash=None, smooth=False):
    """Facettierter Blattballen (20 Dreiecke, eine geschlossene Insel): Ikosaeder, zufaellig gedreht und verbeult, Unterseite
    bei -cut * Hoehe flach gekappt. Material je Flaeche nach Neigung: mats = (Unterseite, Flanke, Oberseite); lims = Grenzen
    der Normalen-Z dafuer. So liest sich jeder Ballen von oben hell und von unten dunkel. squash = (x, y, z) verzerrt den
    Ikosaeder vor dem Drehen, damit er nicht als regelmaessiger Wuerfel-Koerper lesbar bleibt. smooth = weich schattiert
    (organisch, Strauch)."""
    tb = bmesh.new(); bmesh.ops.create_icosphere(tb, subdivisions=1, radius=1.0)
    rot = Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z") @ Matrix.Rotation(rng.uniform(0, math.pi), 3, "X") @ \
          Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z")
    zc = -cut * r * scale[2]
    for v in tb.verts:
        q = Vector((v.co.x * squash[0], v.co.y * squash[1], v.co.z * squash[2])) if squash else v.co
        p = (rot @ q) * (r * (1 + rng.uniform(-jitter, jitter)))
        p = Vector((p.x * scale[0], p.y * scale[1], p.z * scale[2]))
        if p.z < zc: p.z = zc * rng.uniform(0.92, 1.08); p.x *= 0.85; p.y *= 0.85
        v.co = p + Vector(loc)
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces); tb.normal_update()
    for f in tb.faces:
        f.smooth = smooth
        f.material_index = mb._mat_index(mats[0] if f.normal.z < lims[0] else mats[2] if f.normal.z > lims[1] else mats[1])
    tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)

def leaf_pad(mb, rng, loc, R, n=6, plateau=True, up=0.30, down=0.36, droop=0.18, tilt=None, squash=(1.0, 1.0),
             mats=("PAL_PinNeedle", "PAL_PinNeedleLite", "PAL_Leaf"), lim=0.8, ratio=(1.0, 0.66), top_r=0.6, accent=0.0):
    """Kantige Laubscholle (eine geschlossene Insel): gezackter Rand aus n Ecken (abwechselnd lange, haengende Zipfel und
    eingezogene Kerben), Unterseite als Faecher auf einen tiefen Mittelpunkt (Bauch). Oberseite bei plateau und geradem n:
    flache Kuppe aus n/2 Ecken (n = 6: Dreieck, 16 Dreiecke; n = 4: First, 10 Dreiecke) mit steilen Flanken zum Rand, sonst
    Faecher auf eine Spitze (2 n Dreiecke). Masse in Radien R: up = Hoehe der Kuppe, down = Tiefe des Bauchs, droop = Haengen
    der Zipfel, top_r = Groesse der Kuppe. tilt = (Richtung rad, Winkel rad): die Scholle neigt sich in diese Richtung.
    mats = (Unterseite, Flanke, Oberseite); Oberseite = Kuppe und Flaechen mit Normalen-Z ueber lim, dazu zufaellig der
    Anteil `accent` der Flanken (bricht die Flaeche auf)."""
    step = math.tau / n; yaw = rng.uniform(0, math.tau); rim = []
    for k in range(n):
        a = yaw + (k + rng.uniform(-0.16, 0.16)) * step; f = ratio[k % 2] * rng.uniform(0.9, 1.1)
        rim.append(Vector((math.cos(a) * R * f * squash[0], math.sin(a) * R * f * squash[1], -droop * R * f * (1.0 if k % 2 == 0 else 0.4))))
    bot = Vector((rng.uniform(-0.1, 0.1) * R, rng.uniform(-0.1, 0.1) * R, -down * R))
    if plateau:
        assert n % 2 == 0
        tops = [Vector((rim[2 * j].x * top_r * rng.uniform(0.8, 1.15), rim[2 * j].y * top_r * rng.uniform(0.8, 1.15), up * R * rng.uniform(0.75, 1.1)))
                for j in range(n // 2)]
    else:
        tops = [Vector((rng.uniform(-0.22, 0.22) * R, rng.uniform(-0.22, 0.22) * R, up * R))]
    rot = Matrix()
    if tilt:
        rot = Matrix.Rotation(tilt[1], 4, Vector((-math.sin(tilt[0]), math.cos(tilt[0]), 0)))
    tb = bmesh.new(); mk = lambda p: tb.verts.new(rot @ p + Vector(loc))
    vr = [mk(p) for p in rim]; vb = mk(bot); vt = [mk(p) for p in tops]
    under = [tb.faces.new((vb, vr[(k + 1) % n], vr[k])) for k in range(n)]; crown = []
    if plateau:
        m = n // 2
        if m > 2: crown.append(tb.faces.new(vt))
        for j in range(m):
            j1 = (j + 1) % m
            tb.faces.new((vt[j], vr[2 * j], vr[2 * j + 1])); tb.faces.new((vt[j], vr[2 * j + 1], vt[j1]))
            tb.faces.new((vt[j1], vr[2 * j + 1], vr[(2 * j + 2) % n]))
    else:
        for k in range(n): tb.faces.new((vt[0], vr[k], vr[(k + 1) % n]))
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces); tb.normal_update()
    iu, ifl, it = (mb._mat_index(m_) for m_ in mats)
    for f in tb.faces:
        f.smooth = False
        f.material_index = iu if f in under else it if (f in crown or f.normal.z > lim or rng.random() < accent) else ifl
    tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)

def leaf_wedge(mb, base, tip, width, top, under, lift=0.22, at=0.45, skew=0.0):
    """Kantiges Blatt bzw. Blattbueschel als flacher, geschlossener Vierflaechner (4 Dreiecke): Rippe von base nach tip,
    die zwei Seitenecken bei `at` der Laenge stehen um width/2 ab (skew verschiebt sie zur Seite) und haengen um
    lift * width unter der Rippe. Die zwei Flaechen an der Rippe bekommen `top`, die zwei unteren `under`."""
    base, tip = Vector(base), Vector(tip); d = (tip - base).normalized(); s = d.cross(Vector((0, 0, 1)))
    s = s.normalized() if s.length > 1e-4 else Vector((1, 0, 0)); nrm = s.cross(d).normalized()
    mid = base.lerp(tip, at) - nrm * (lift * width)
    a = mid - s * (width / 2 * (1 + skew)); b = mid + s * (width / 2 * (1 - skew))
    _island(mb, [base, tip, a, b], [((0, 2, 1), top), ((0, 1, 3), top), ((0, 3, 2), under), ((1, 2, 3), under)])

def _twig(mb, p0, p1, r0, r1, segs=3):
    """Aestchen als Kegelstumpf (oder Spitze bei r1 = 0) von p0 nach p1, Rinde, flach schattiert."""
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    mb.cone(r0, r1, d.length, loc=p0, mat="PAL_Bark", segs=segs, flat=True, rot=Vector((0, 0, 1)).rotation_difference(d.normalized()).to_matrix())

# Blattballen des Strauchs, bewusst ungleich gross: unterer Kranz (Bauch im Boden), Mitte, Kuppe.
# (x, y, Hoehe der Mitte m oder None = auf dem Boden, Radius m, Etage 0 = unten/dunkel ... 2 = oben/hell)
BUSH_BALLS = ((0.53, 0.08, None, 0.25, 0), (0.24, -0.31, None, 0.23, 0), (-0.20, -0.33, None, 0.25, 0), (-0.54, -0.04, None, 0.24, 0),
              (-0.30, 0.31, None, 0.22, 0), (0.17, 0.34, None, 0.23, 0),
              (0.22, -0.04, 0.32, 0.26, 1), (-0.25, 0.02, 0.33, 0.27, 1), (0.00, -0.20, 0.27, 0.20, 1), (0.03, 0.21, 0.30, 0.21, 1),
              (0.07, 0.00, 0.47, 0.19, 2), (-0.32, -0.10, 0.43, 0.14, 2))
# Kahle Triebe, die aus dem Umriss ragen, mit zwei kantigen Blaettern am Ende: (Richtung rad, Auslage, Hoehe)
BUSH_SHOOTS = ((1.30, 0.30, 0.62), (3.75, 0.78, 0.36), (5.80, 0.74, 0.40))
BUSH_SIZE = (1.58, 1.07, 0.62)   # Breite, Tiefe, Hoehe wie das Modell bis 21.12.2026: die Buesche sind mit festen Lagen und Skalen gebacken

def bush(name="SM_Env_BushA", seed=4):
    """Laubstrauch als Kuppel aus 12 ungleich grossen, verbeulten und weich schattierten Blattballen (leaf_ball, je 20
    Dreiecke) in drei Etagen; der untere Kranz steckt mit dem Bauch im Boden. Weiche Ballen verschiedener Groesse geben
    einen unregelmaessigen, organischen Umriss (vorher 12 flache, gezackte Laubschollen auf Aestchen, Durchsicht 22.12.2026:
    aus der Naehe kantig und klobig). Drei duenne Triebe mit je zwei kantigen Blaettern ragen aus dem Umriss. Unterseiten
    dunkel, Oberseiten hell (2 Gruentoene + Rinde = 3 Materialien). Pivot Boden-Mitte."""
    rng = random.Random(seed); mb = MeshBuilder(); dark, lite = "PAL_PinNeedle", "PAL_Fern"
    for x, y, z, r, tier in BUSH_BALLS:
        r *= rng.uniform(0.92, 1.08); sc = (rng.uniform(1.05, 1.22), rng.uniform(0.95, 1.08), rng.uniform(0.80, 0.92))
        if z is None: z = r * sc[2] * 0.42                                     # unterer Kranz: Kappe 0.08 r unter dem Boden
        leaf_ball(mb, rng, (x, y, z), r, scale=sc, mats=(dark, dark if tier == 0 else lite, lite), jitter=0.16, cut=0.5,
                  lims=(-0.25, 0.30 if tier == 0 else 0.10), smooth=True)
    for a, ln, up in BUSH_SHOOTS:
        d = Vector((math.cos(a), math.sin(a), 0)); tip = d * ln + Vector((0, 0, up)); s = Vector((-d.y, d.x, 0))
        _twig(mb, (0, 0, -0.005), tip, 0.020, 0.0)
        for sg, t in ((1, 0.80), (-1, 0.93)):
            b = tip * t; e = b + d * 0.12 + s * (sg * 0.09) + Vector((0, 0, 0.05))
            leaf_wedge(mb, b - Vector((0, 0, 0.01)), e, 0.10, lite, dark)
    ob = mb.build_object(name); vs = ob.data.vertices                          # Umriss auf das alte Mass bringen (Pivot bleibt)
    ext = [max(abs(v.co[k]) for v in vs) for k in (0, 1)]; top = max(v.co.z for v in vs)
    for v in vs:
        v.co.x *= BUSH_SIZE[0] / 2 / ext[0]; v.co.y *= BUSH_SIZE[1] / 2 / ext[1]
        if v.co.z > 0: v.co.z *= BUSH_SIZE[2] / top
    return ob

GRASS_SIZE = (0.33, 0.36, 0.55)   # Breite, Tiefe, Hoehe wie das Modell bis 21.12.2026 (gebacken und tausendfach gestreut)

def grass_tuft(name="SM_Env_GrassTuft", seed=6):
    """Grasbueschel: 13 schmale Halme verschiedener Laenge, faecherfoermig aus einem engen Fuss. Jeder Halm hat zwei Abschnitte
    (Knick nach aussen, Spitze haengt ueber) und ist ein flacher, geschlossener Vierflaechner (4 Dreiecke). Pivot Boden-Mitte."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 13; up = Vector((0, 0, 1))
    for i in range(n):
        inner = i % 3 == 0                                                    # jeder dritte Halm steht steil in der Mitte
        a = i / n * math.tau + rng.uniform(-0.25, 0.25); d = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-d.y, d.x, 0))
        h = rng.uniform(0.44, 0.58) if inner else rng.uniform(0.20, 0.44)
        foot = d * (rng.uniform(0.0, 0.025) if inner else rng.uniform(0.03, 0.07)); w = rng.uniform(0.017, 0.024)
        l1, l2 = (rng.uniform(0.04, 0.10), rng.uniform(0.22, 0.36)) if inner else (rng.uniform(0.16, 0.26), rng.uniform(0.55, 0.85))
        knee = foot + d * (l1 * h) + up * (h * 0.60) + s * rng.uniform(-0.012, 0.012)
        tip = foot + d * (l2 * h) + up * (h * rng.uniform(0.88, 1.0)) + s * rng.uniform(-0.03, 0.03)
        base = foot - up * 0.006
        mat = "PAL_Grass" if i % 4 else "PAL_GrassDry"
        _island(mb, [base - s * w, base + s * w, knee, tip], [((0, 1, 2), mat), ((0, 2, 3), mat), ((1, 3, 2), mat), ((0, 3, 1), mat)])
    ob = mb.build_object(name); vs = ob.data.vertices                          # Umriss auf das alte Mass bringen (Pivot bleibt)
    ext = [max(abs(v.co[k]) for v in vs) for k in (0, 1)]; top = max(v.co.z for v in vs)
    for v in vs:
        v.co.x *= GRASS_SIZE[0] / 2 / ext[0]; v.co.y *= GRASS_SIZE[1] / 2 / ext[1]
        if v.co.z > 0: v.co.z *= GRASS_SIZE[2] / top
    return ob
