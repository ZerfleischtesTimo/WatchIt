"""Asset-Definitionen fuer die Stil-Szene (M2-Vorlauf). Jede Funktion gibt ein Objekt mit Pivot gemaess Konvention zurueck.
Aufruf ueber tools/blender/build_style_scene.py."""
import math, os, random
import bmesh
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_stone import chip_stone, moss_pad, fit_box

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
def supply_crate(name="SM_Prop_SupplyCrate"):
    """Lieferkiste der Forstzentrale (Oliv, Stencil-Band, Kufen). Pivot Boden-Mitte."""
    mb = MeshBuilder(); W, D, H = 0.9, 0.6, 0.52; skid = 0.07
    for x in (-0.3, 0.3):
        mb.box((0.1, D, skid), loc=(x, 0, skid / 2), mat="PAL_WoodDark", bevel=0.015)
    mb.box((W, D, H), loc=(0, 0, skid + H / 2), mat="PAL_CrateOlive", bevel=0.035, segments=2)
    # Band folgt der Oberflaeche ueber alle 4 Seiten (umlaufende Huelle, 4 mm Ueberstand)
    mb.box((W + 0.008, D + 0.008, 0.11), loc=(0, 0, skid + H * 0.62), mat="PAL_CrateStencil", bevel=0.035, segments=2)
    # Deckelkante (Lippe) + Eck-Beschlaege
    mb.box((W + 0.02, D + 0.02, 0.05), loc=(0, 0, skid + H - 0.025), mat="PAL_CrateOlive", bevel=0.02, segments=2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((0.07, 0.07, 0.09), loc=(sx * (W / 2 - 0.025), sy * (D / 2 - 0.025), skid + 0.045), mat="PAL_MetalDark", bevel=0.012)
    # Griffleisten seitlich
    for sx in (-1, 1):
        mb.box((0.04, 0.26, 0.05), loc=(sx * (W / 2 + 0.02), 0, skid + H * 0.4), mat="PAL_WoodDark", bevel=0.012)
    return mb.build_object(name)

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

def wall_planks(name="SM_Bld_WallPlanks"):
    """Bretterwand (Zellkante 1 m, H 2.4 m). Pivot = Kantenmitte unten, Wand liegt in XZ, Dicke +-Y. Bretter = PAINT_A,
    Fugen mit Feder (siehe TONGUE_T)."""
    mb = MeshBuilder(); n = 6; gap = 0.018; bh = (2.4 - gap * (n - 1)) / n
    for i in range(n):
        z = i * (bh + gap) + bh / 2
        board(mb, (WALL_W, 0.05, bh), loc=(0, 0, z), mat="PAINT_A", bevel=0.012)
        if i: tongue(mb, -WALL_W / 2, WALL_W / 2, z - bh / 2 - gap, z - bh / 2)
    return mb.build_object(name)

def wall_window_small(name="SM_Bld_WallWindowSmall"):
    """Wand mit kleiner Oeffnung (0.6 x 0.6 m, Unterkante 1.0 m). Bretter PAINT_A, Rahmen PAINT_B. Pivot Kantenmitte unten."""
    mb = MeshBuilder(); ow, ob, ot = 0.6, 1.0, 1.6; t = 0.05
    # Bretter unter, ueber und neben der Oeffnung (stossen an den Rahmen, keine Ueberlappung)
    mb.box((0.998, t, ob - 0.06), loc=(0, 0, (ob - 0.06) / 2), mat="PAINT_A", bevel=0.012)
    mb.box((0.998, t, 2.4 - ot - 0.06), loc=(0, 0, ot + 0.06 + (2.4 - ot - 0.06) / 2), mat="PAINT_A", bevel=0.012)
    side = (0.998 - ow - 0.12) / 2
    for sx in (-1, 1):
        mb.box((side, t, ot - ob + 0.12), loc=(sx * (ow / 2 + 0.06 + side / 2), 0, (ob + ot) / 2), mat="PAINT_A", bevel=0.012)
    # Rahmen (PAINT_B), 6 cm Profil, steht 2 cm vor
    for z in (ob - 0.03, ot + 0.03):
        mb.box((ow + 0.12, t + 0.04, 0.06), loc=(0, 0, z), mat="PAINT_B", bevel=0.012)
    for sx in (-1, 1):
        mb.box((0.06, t + 0.04, ot - ob), loc=(sx * (ow / 2 + 0.03), 0, (ob + ot) / 2), mat="PAINT_B", bevel=0.012)
    # Fensterbank
    mb.box((ow + 0.2, 0.14, 0.04), loc=(0, -0.05, ob - 0.08), mat="PAINT_B", bevel=0.012)
    return mb.build_object(name)

def window_single(name="SM_Bld_WindowSingle"):
    """Einsatz Einfachfenster fuer window_small (Fluegelrahmen PAINT_B + Glas + Sprosse). Pivot = Oeffnungsmitte unten."""
    mb = MeshBuilder(); ow, oh = 0.6, 0.6; f = 0.04
    for z in (f / 2, oh - f / 2):
        mb.box((ow, 0.04, f), loc=(0, 0, z), mat="PAINT_B", bevel=0.008)
    for sx in (-1, 1):
        mb.box((f, 0.04, oh - 2 * f), loc=(sx * (ow / 2 - f / 2), 0, oh / 2), mat="PAINT_B", bevel=0.008)
    mb.box((0.025, 0.03, oh - 2 * f), loc=(0, 0, oh / 2), mat="PAINT_B", bevel=0.006)
    for sx in (-1, 1):
        mb.box(((ow - 2 * f - 0.025) / 2, 0.008, oh - 2 * f), loc=(sx * ((ow - 2 * f - 0.025) / 4 + 0.0125), 0, oh / 2), mat="PAL_Glass", bevel=0.0)
    return mb.build_object(name)

def stair_flight(name="SM_Bld_StairFlight", broken=False, seed=5, missing=(3, 6, 7), tilted=(8,)):
    """Treppenlauf: Steigung 3.0 m auf 3.0 m Lauf, Breite 0.9 m, Lauf in +X. Pivot = unterer Antritt Mitte.
    broken: einzelne Stufen fehlen/haengen schief, ein Handlauf fehlt (Wangen intakt -> 'heruntergekommen')."""
    mb = MeshBuilder(); rise, run, w = 3.0, 3.0, 0.9; n = 11
    for sy in (-1, 1):
        mb.beam((0, sy * w / 2, 0.1), (run, sy * w / 2, rise + 0.1), 0.05, 0.26, mat="PAL_WoodWeathered")
    for i in range(n):
        x = (i + 0.5) * run / n; z = (i + 1) * rise / (n + 1)
        if broken and i in missing: continue
        rot = Matrix.Rotation(math.radians(-22), 3, "X") if broken and i in tilted else None
        mb.box((0.26, w - 0.06, 0.04), loc=(x, 0, z + 0.13 - (0.08 if rot else 0)), mat="PAL_WoodWeathered", bevel=0.01, rot=rot)
    for sy in (-1, 1):
        if broken and sy == 1: continue
        for k in range(3):
            x = 0.15 + k * (run - 0.3) / 2; z = 0.1 + x * rise / run
            mb.box((0.06, 0.06, 0.95), loc=(x, sy * (w / 2 + 0.06), z + 0.45), mat="PAL_WoodWeathered", bevel=0.012)
        mb.beam((0.15, sy * (w / 2 + 0.06), 1.05), (run - 0.15, sy * (w / 2 + 0.06), 1.05 + (run - 0.3) * rise / run), 0.06, 0.06, mat="PAL_WoodWeathered")
    return mb.build_object(name)

def deck_cell(name="SM_Bld_DeckCell", seed=2):
    """Bodenzelle 1x1 m, 4 Dielen. Pivot = Oberkante Mitte (Slot-Ursprung)."""
    mb = MeshBuilder(); n = 4; gap = 0.012; bw = (1.0 - gap * (n - 1)) / n
    for i in range(n):
        y = -0.5 + bw / 2 + i * (bw + gap)
        mb.box((0.998, bw, 0.045), loc=(0, y, -0.0225), mat="PAINT_A", bevel=0.01)
    return mb.build_object(name)

def tower_frame(name="SM_Bld_TowerFrame", restored=False, seed=11):
    """Turm-Kerngeruest. Ruine: 3 X-Streben fehlen, 3 von 6 Kabinen-Traegern gebrochen, 3 Pfosten intakt.
    Ausgebaut: alles komplett + Balkon-Auskragung (Traeger +-3.4 m) + Kopfbaender.
    Hoehen: Beine bis 8.56, Querhoelzer (entlang Y) 8.56-8.78 auf den Beinkoepfen, Traeger (entlang X) 8.78-9.00,
    Dielen 9.00-9.045. Pivot Boden-Mitte."""
    rng = random.Random(seed); mb = MeshBuilder()
    hb, ht, Ht = 3.0, 2.5, 9.0; post = 0.24
    hw = lambda z: hb + (ht - hb) * z / Ht
    LEG_TOP = 8.56
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((0.7, 0.7, 0.35), loc=(sx * hb, sy * hb, 0.175 - 0.05), mat="PAL_Rock", bevel=0.05, segments=2)
            mb.beam((sx * hb, sy * hb, 0.3), (sx * hw(LEG_TOP), sy * hw(LEG_TOP), LEG_TOP), post, post, mat="PAL_WoodWeathered", bevel=0.025)
    off = post / 2 + 0.03
    broken = set() if restored else {("y-", 2)}
    ENTRY = ("x-", 0); ENTRY_CLEAR = 2.0
    def side_pt(side, t, z, d):
        s = 1 if side[1] == "+" else -1; h = hw(z) + d
        return (s * h, t * hw(z), z) if side[0] == "x" else (t * hw(z), s * h, z)
    for lvl, (z0, z1) in enumerate(((0.6, 3.0), (3.0, 6.0), (6.0, 8.4))):
        for side in ("x+", "x-", "y+", "y-"):
            if lvl < 2:
                zg = z1 - 0.26
                mb.beam(side_pt(side, -0.96, zg, -(post / 2 + 0.04)), side_pt(side, 0.96, zg, -(post / 2 + 0.04)), 0.08, 0.16, mat="PAL_WoodWeathered")
            if (side, lvl) in broken:
                mb.beam(side_pt(side, -1, z0, off), side_pt(side, -0.25, z0 + (z1 - z0) * 0.38, off), 0.05, 0.18, mat="PAL_WoodWeathered")
                continue
            if (side, lvl) == ENTRY:
                # Einstieg zur Treppe (Antritt bei x = -1.5, Lauf nach +X): kein Kreuz, nur zwei Kopfbaender oben
                # in den Ecken. Lichte Hoehe am Bein 2.0 m, in der Mitte bis unter den Riegel frei.
                for s_ in (-1, 1):
                    mb.beam(side_pt(side, s_ * 1.0, ENTRY_CLEAR, off), side_pt(side, s_ * 0.62, z1 - 0.3, off), 0.05, 0.18, mat="PAL_WoodWeathered")
                continue
            mb.beam(side_pt(side, -1, z0, off), side_pt(side, 1, z1, off), 0.05, 0.18, mat="PAL_WoodWeathered")
            mb.beam(side_pt(side, 1, z0, off + 0.05), side_pt(side, -1, z1, off + 0.05), 0.05, 0.18, mat="PAL_WoodWeathered")
    for z, xs in ((3.0, 1), (6.0, -1)):
        hb2 = hw(z - 0.26) - post / 2 - 0.04
        for x in (1.7, 2.3):
            mb.beam((xs * x, -hb2, z - 0.09), (xs * x, hb2, z - 0.09), 0.14, 0.18, mat="PAL_WoodWeathered")
        for i in range(5):
            y = -1.0 + 0.2 + i * 0.4
            mb.box((0.9, 0.38, 0.045), loc=(xs * 1.95, y, z + 0.0225), mat="PAL_WoodWeathered", bevel=0.01)
    # Querhoelzer entlang Y auf den Beinkoepfen
    tx = hw(LEG_TOP); ext = 3.5
    for sx in (-1, 1):
        mb.beam((sx * tx, -ext, 8.67), (sx * tx, ext, 8.67), 0.26, 0.22, mat="PAL_WoodWeathered")
    # Traeger entlang X (liegen auf den Querhoelzern); Treppenloch bei y -1.25..0
    ys = [-3.4, -2.4, -1.6, 0.0, 0.8, 1.6, 2.4, 3.4]
    xext = 3.5
    for y in ys:
        if not restored and y == 0.8:   # durchgesackter Traeger (beschaedigt): liegt nur noch einseitig auf
            mb.beam((-xext, y, 8.89), (xext - 0.6, y, 8.89 - 0.18), 0.14, 0.22, mat="PAL_WoodWeathered")
        else:
            mb.beam((-xext, y, 8.89), (xext, y, 8.89), 0.14, 0.22, mat="PAL_WoodWeathered")
    if True:   # Kopfbaender unter der Auskragung
        for sx in (-1, 1):
            for y in (-2.4, 2.4):
                mb.beam((sx * hw(7.6) + sx * 0.14, y, 7.6), (sx * 3.3, y, 8.56), 0.12, 0.12, mat="PAL_WoodWeathered")
        for sy in (-1, 1):
            for x in (-tx, tx):
                mb.beam((x, sy * (hw(7.6) + 0.14), 7.6), (x, sy * 3.3, 8.56), 0.12, 0.12, mat="PAL_WoodWeathered")
    # Kabinenpfosten (stehen auf den Traegern y=+-2.4 bzw. y=0)
    posts = [(-2.4, -2.4), (0, -2.4), (2.4, -2.4), (2.4, 0), (2.4, 2.4), (0, 2.4), (-2.4, 2.4), (-2.4, 0)]
    for i, (x, y) in enumerate(posts):
        hgt = 2.445
        mb.box((0.14, 0.14, hgt), loc=(x, y, 9.0 + hgt / 2), mat="PAL_WoodWeathered", bevel=0.015)
    if True:   # Kopfschwelle rundum auf Pfosten (Auflager Dach). Innen wie bisher bei 2.32 m, aussen bis 2.525 m = Aussenseite
        # der Kabinenwaende (Waende 5 cm dick auf der Zellkante 2.5 m): so deckt sie die Wandkrone ganz. Vorher endete sie bei
        # 2.48 m, und zwischen den Fasen von Wandkrone und Schwelle blieb ein Haarspalt zum Himmel (Befund 22.12.2026).
        p_out, p_in = 2.525, 2.32; pw = p_out - p_in; pc = (p_out + p_in) / 2
        for sy in (-1, 1):
            mb.box((2 * p_out, pw, 0.14), loc=(0, sy * pc, 11.445 + 0.07), mat="PAL_WoodWeathered", bevel=0.015)
        for sx in (-1, 1):
            mb.box((pw, 2 * p_in, 0.14), loc=(sx * pc, 0, 11.445 + 0.07), mat="PAL_WoodWeathered", bevel=0.015)
    if True:   # Eckleisten der Kabine (Befund 22.12.2026): Die Kabinenwaende (5 cm, mittig auf der Zellkante 2.5 m) enden genau an
        # der Zellkante. An jeder Aussenecke fehlte darum ein Quadrat 2.5 x 2.5 cm ueber die ganze Wandhoehe, auf Hoehe der
        # Fensterrahmen (stehen 2 cm vor) sogar 4.5 x 4.5 cm: vom Balkon eine dunkle Kerbe in der Ecke. Die Leiste fuellt das
        # Quadrat ausserhalb beider Waende (2.5 .. 2.545 m): beruehrt die Wandenden nur flaechig, durchdringt kein Wandteil,
        # aussen buendig mit den Fensterrahmen. Steht auf dem Kabinenboden (9.045) und traegt die Kopfschwelle (11.445).
        # Teil des Kerns, weil kein einzelnes Wandteil weiss, dass es an einer Ecke steht.
        c0, cw, z0c, z1c = 2.5, 0.045, 9.045, 11.445
        for sx in (-1, 1):
            for sy in (-1, 1):
                mb.box((cw, cw, z1c - z0c), loc=(sx * (c0 + cw / 2), sy * (c0 + cw / 2), (z0c + z1c) / 2), mat="PAL_WoodWeathered", bevel=0.006)
    return mb.build_object(name)

def wall_window_large(name="SM_Bld_WallWindowLarge", damaged=False):
    """Wand mit grosser Oeffnung (Fensterband): Bruestung 0.95 m, Oeffnung 0.9 x 1.2 m, Sturz. damaged: ein Brett fehlt,
    eines haengt schief. Pivot Kantenmitte unten.
    Dicht (Befund 22.12.2026): Bretter, Baender und Sturz WALL_W breit (vorher 0.998 m, Fuge zum Nachbarn), Bruestungsfugen
    mit Feder (vorher 1.5 cm durch die ganze Wand), Rahmenpfosten 5 cm (vorher 4.5 cm: neben dem 0.9 m breiten Fluegel blieb
    je ein 4-mm-Schlitz ueber die ganze Fensterhoehe), Bretter und Rahmen mit board() (keine Fase quer durch die Wand).
    Die beschaedigte Variante hat ohnehin ein Loch und keine Federn."""
    mb = MeshBuilder(); t = 0.05; ob, ot = 0.95, 2.15; W = WALL_W; post = 0.05
    n = 3; gap = 0.015; bh = (ob - 0.06 - gap * (n - 1)) / n
    for i in range(n):
        if damaged and i == 1: continue
        if damaged and i == 0:
            mb.box((0.7, t, bh), loc=(-0.12, -0.01, bh / 2 + 0.06), mat="PAINT_A", bevel=0.01, rot=Matrix.Rotation(math.radians(9), 3, "Y")); continue
        board(mb, (W, t, bh), loc=(0, 0, i * (bh + gap) + bh / 2), mat="PAINT_A", bevel=0.01)
        if i and not damaged: tongue(mb, -W / 2, W / 2, i * (bh + gap) - gap, i * (bh + gap))
    board(mb, (W, t, 2.4 - ot - 0.06), loc=(0, 0, ot + 0.06 + (2.4 - ot - 0.06) / 2), mat="PAINT_A", bevel=0.01)
    board(mb, (W, t + 0.04, 0.06), loc=(0, 0, ob - 0.03), mat="PAINT_B", bevel=0.01)
    board(mb, (W, t + 0.04, 0.06), loc=(0, 0, ot + 0.03), mat="PAINT_B", bevel=0.01)
    for sx in (-1, 1):
        board(mb, (post, t + 0.04, ot - ob), loc=(sx * (W / 2 - post / 2), 0, (ob + ot) / 2), mat="PAINT_B", bevel=0.008)
    mb.box((1.0, 0.12, 0.035), loc=(0, -0.06, ob - 0.075), mat="PAINT_B", bevel=0.008)
    return mb.build_object(name)

def window_cross(name="SM_Bld_WindowCross", broken=False):
    """Sprossenfenster fuer window_large (0.906 x 1.2 m, 2x3 Felder). broken: nur 2 von 6 Scheiben. Pivot Oeffnungsmitte unten."""
    mb = MeshBuilder(); w, h, f, m = 0.9, 1.2, 0.035, 0.022
    for z in (f / 2, h - f / 2):
        mb.box((w, 0.035, f), loc=(0, 0, z), mat="PAINT_B", bevel=0.006)
    for x in (-w / 2 + f / 2, w / 2 - f / 2):
        mb.box((f, 0.035, h - 2 * f), loc=(x, 0, h / 2), mat="PAINT_B", bevel=0.006)
    mb.box((m, 0.03, h - 2 * f), loc=(0, 0, h / 2), mat="PAINT_B", bevel=0.005)
    pw = (w - 2 * f - m) / 2; ph = (h - 2 * f - 2 * m) / 3
    for z in (f + ph + m / 2, f + 2 * ph + 1.5 * m):
        for sx in (-1, 1):
            mb.box((pw, 0.03, m), loc=(sx * (pw / 2 + m / 2), 0, z), mat="PAINT_B", bevel=0.004)
    keep = {(0, 0), (1, 2)} if broken else None
    for r in range(3):
        for c, sx in enumerate((-1, 1)):
            if keep is not None and (c, r) not in keep: continue
            zc = f + ph / 2 + r * (ph + m)
            mb.box((pw, 0.006, ph), loc=(sx * (pw / 2 + m / 2), 0.012, zc), mat="PAL_Glass", bevel=0.0)
    return mb.build_object(name)

def window_boards(name="SM_Bld_WindowBoardsLarge"):
    """Vernagelte Bretter fuer window_large (3 schraege Bretter vor der Oeffnung). Pivot Oeffnungsmitte unten."""
    mb = MeshBuilder()
    for i, (z, a) in enumerate(((0.25, 8), (0.6, -6), (0.95, 5))):
        mb.box((1.04, 0.03, 0.2), loc=(0, -0.05, z), mat="PAINT_A", bevel=0.008, rot=Matrix.Rotation(math.radians(a), 3, "Y"))
    return mb.build_object(name)

def _roof_board(mb, quad, nrm, th, mat):
    """Dachbrett als flaches Prisma ohne Fase: quad = 4 Ecken der Unterseite (in der Dachflaeche), nrm = Flaechennormale
    nach aussen, th = Dicke. Fuer Bretter, deren Enden schraeg am Grat abgeschnitten sind (box() kann nur Quader)."""
    tb = bmesh.new()
    lo = [tb.verts.new(p) for p in quad]; hi = [tb.verts.new(p + nrm * th) for p in quad]
    for i in range(4):
        j = (i + 1) % 4; tb.faces.new((lo[i], lo[j], hi[j], hi[i]))
    tb.faces.new(list(reversed(lo))); tb.faces.new(hi)
    mb._commit(tb, mat, None, True)

def roof_pyramid(name="SM_Bld_RoofPyramid", holes=()):
    """Zeltdach aus Brett-Lagen (7 Lagen x 4 Seiten x 3 Segmente), Traufe +-3.3 m, Gratbalken, Stirnbrett, Kamin, Spitze,
    Fries auf der Kopfschwelle. holes: Liste (seite, lage, segment) fehlender Bretter (Dachloecher der Ruine).
    Pivot = Mitte auf Kopfschwellen-Oberkante.
    Dicht von innen (User-Befund 22.12.2026, Luecken zum Himmel an Graten und Traufe): Die Randbretter jeder Lage sind am
    Grat schraeg abgeschnitten und reichen bis an den Grat (vorher Rechteckbretter: an jedem Grat eine Saegezahnreihe offener
    Dreiecke). Die drei Bretter einer Lage stossen ohne Fuge (vorher 1 cm Schlitz durch das ganze Dach); Mittelbretter und
    jede zweite Lage liegen 1.5 bzw. 3 mm hoeher, damit sich ueberlappende Bretter nie in einer Ebene liegen (kein Flimmern).
    Der Fries schliesst den Spalt zwischen Kopfschwelle (Wandkrone + 0.14 m) und Dachunterseite (an der Wand 0.5 m hoeher)."""
    mb = MeshBuilder(); e, h, th, n = 3.3, 1.6, 0.05, 7
    up = Vector((0, 0, 1)); base = 0.12
    sides = [(Vector((0, -1, 0)), Vector((1, 0, 0))), (Vector((1, 0, 0)), Vector((0, 1, 0))),
             (Vector((0, 1, 0)), Vector((-1, 0, 0))), (Vector((-1, 0, 0)), Vector((0, -1, 0)))]
    slope = math.hypot(e, h); lap = 0.03                   # lap: Lagen ueberlappen je 3 cm (wie bisher wd = slope/n + 0.06)
    hip_over = 0.012; seam_lap = 0.005                     # Brettende 12 mm ueber den Grat, Mittelbrett 5 mm ueber die Randbretter
    half = lambda s: e * (1 - s / slope)                   # halbe Breite der Dachflaeche (Grat zu Grat) im Abstand s von der Traufe
    for si, (nrm, ax) in enumerate(sides):
        d = (-nrm * e + up * h).normalized(); zax = ax.cross(d)
        eave = nrm * e + up * base
        for ci in range(n):
            s0 = ci * slope / n - lap; s1 = min((ci + 1) * slope / n + lap, slope - 0.02)
            rm = e * (1 - (ci + 0.5) / n); m = rm / 3     # Stoss zwischen Rand- und Mittelbrett (wie bisher ein Drittel)
            hip0, hip1 = half(s0) + hip_over, half(s1) + hip_over
            if hip1 > m + 0.05:
                segs = [(0, (-hip0, -m + seam_lap), (-hip1, -m + seam_lap)),
                        (1, (-m - seam_lap, m + seam_lap), (-m - seam_lap, m + seam_lap)),
                        (2, (m - seam_lap, hip0), (m - seam_lap, hip1))]
            else:                                          # oberste Lage: zu schmal fuer drei Bretter, ein Brett bis an beide Grate
                segs = [(1, (-hip0, hip0), (-hip1, hip1))]
            for k, (a0, b0), (a1, b1) in segs:
                if (si, ci, k) in holes or (len(segs) == 1 and any((si, ci, kk) in holes for kk in range(3))): continue
                lift = zax * (0.003 * (ci % 2) + (0.0015 if k == 1 else 0.0))
                p = lambda s, u: eave + d * s + ax * u + lift
                _roof_board(mb, [p(s0, a0), p(s0, b0), p(s1, b1), p(s1, a1)], zax, th, "PAINT_A")
    # Fries: steht auf der Kopfschwelle (Oberkante = Pivot), aussen buendig mit Schwelle und Kabinenwand (2.525 m), und
    # reicht bis in die Dachbretter. Ohne ihn sah man von innen ueber der Kopfschwelle unter der Traufe hindurch in den Himmel.
    fr_out, fr_t = 2.525, 0.05; fr_in = fr_out - fr_t
    fr_top = base + h * (1 - fr_in / e) + 0.02             # 2 cm in die Bretter (Unterseite an der Innenkante + 2 cm)
    for nrm, ax in sides:
        along_x = abs(nrm.y) > 0.5                          # Laengsseiten bis an die Aussenkante, Querseiten stossen stumpf dazwischen
        L = 2 * fr_out if along_x else 2 * fr_in
        mb.box((L, fr_t, fr_top), loc=nrm * (fr_out - fr_t / 2) + up * (fr_top / 2), mat="PAL_WoodWeathered", bevel=0.008,
               rot=None if along_x else Matrix.Rotation(math.radians(90), 3, "Z"))
    for sx in (-1, 1):   # Gratbalken ueber den Stoessen, ueberall 6 cm ueber der Gratlinie (vorher oben nur 4.4 cm: die
        for sy in (-1, 1):   # Unterkante stach 6 mm unter den Grat und war von innen als heller Strich zu sehen)
            mb.beam((sx * e, sy * e, base + 0.06), (sx * 0.05, sy * 0.05, base + h * (1 - 0.05 / e) + 0.06), 0.12, 0.1, mat="PAINT_B")
    for nrm, ax in sides:   # Stirnbretter
        mb.box((2 * e + 0.1, 0.04, 0.14), loc=nrm * (e + 0.02) + up * (base - 0.02), mat="PAINT_B", bevel=0.01,
               rot=Matrix((ax, nrm.cross(-ax) * -1, up)).transposed() if False else (Matrix.Rotation(math.radians(90), 3, "Z") if abs(nrm.x) > 0.5 else None))
    for sx in (-1, 1):   # Sparren (sichtbar von unten)
        for sy in (-1, 1):
            mb.beam((sx * 2.4, sy * 2.4, 0.06), (sx * 0.1, sy * 0.1, base + h - 0.1), 0.1, 0.12, mat="PAL_WoodWeathered")
    mb.box((0.36, 0.36, 1.0), loc=(1.0, 0.8, base + h * 0.55 + 0.25), mat="PAL_MetalDark", bevel=0.03)
    mb.box((0.46, 0.46, 0.08), loc=(1.0, 0.8, base + h * 0.55 + 0.79), mat="PAL_MetalDark", bevel=0.02)
    mb.cone(0.05, 0.02, 0.9, loc=(0, 0, base + h - 0.05), mat="PAL_MetalDark", segs=8)
    mb.box((0.36, 0.05, 0.05), loc=(0, 0, base + h + 0.6), mat="PAL_MetalDark", bevel=0.01)
    return mb.build_object(name)

def antenna_mast(name="SM_Bld_AntennaMast"):
    """Funkantenne 4 m mit zwei Querstreben. Pivot Fuss-Mitte."""
    mb = MeshBuilder()
    mb.cone(0.04, 0.025, 4.0, loc=(0, 0, 0), mat="PAL_MetalGrey", segs=8)
    for z, L in ((3.2, 0.9), (3.7, 0.6)):
        mb.box((L, 0.03, 0.03), loc=(0, 0, z), mat="PAL_MetalGrey", bevel=0.005)
    return mb.build_object(name)

def railing_wood(name="SM_Bld_RailingWood"):
    """Staketengelaender 1 m (Pfosten am -X-Ende, Handlauf, Fussholz, 6 Staketen). Pivot Kantenmitte unten."""
    mb = MeshBuilder()
    mb.box((0.09, 0.09, 1.05), loc=(-0.5, 0, 0.525), mat="PAINT_B", bevel=0.012)
    mb.box((0.91, 0.1, 0.05), loc=(0.0, 0, 1.0), mat="PAINT_B", bevel=0.012)
    mb.box((0.91, 0.06, 0.05), loc=(0.0, 0, 0.12), mat="PAINT_B", bevel=0.01)
    for i in range(6):
        x = -0.375 + i * 0.15
        mb.box((0.035, 0.035, 0.83), loc=(x, 0, 0.145 + 0.415), mat="PAINT_A", bevel=0.006)
    return mb.build_object(name)

def utility_pole(name="SM_Env_UtilityPole"):
    """Holzmast 8 m mit Traverse und 2 Isolatoren. Pivot Boden-Mitte."""
    mb = MeshBuilder()
    mb.cone(0.16, 0.12, 8.0, loc=(0, 0, 0), mat="PAL_WoodDark", segs=10)
    mb.box((1.4, 0.1, 0.12), loc=(0, 0, 7.4), mat="PAL_WoodDark", bevel=0.015)
    for x in (-0.55, 0.55):
        mb.cone(0.05, 0.035, 0.14, loc=(x, 0, 7.46), mat="PAL_Glass", segs=8)
    return mb.build_object(name)

def pickup(name="SM_Veh_Pickup"):
    """Abes Pickup (Pivot Boden-Mitte, Front -Y). Lack PAINT_A, Zierteile PAINT_B, Reifen MetalDark."""
    mb = MeshBuilder(); W = 1.8
    for x in (-0.82, 0.82):
        for y in (-1.45, 1.35):
            mb.cone(0.36, 0.36, 0.26, loc=(x - 0.13 * (1 if x > 0 else -1) * 0 , y, 0.36), mat="PAL_MetalDark", segs=14,
                    rot=Matrix.Rotation(math.radians(90), 3, "Y"))
    mb.box((W - 0.1, 4.6, 0.12), loc=(0, -0.05, 0.55), mat="PAL_MetalDark", bevel=0.03)
    mb.box((W, 1.7, 0.55), loc=(0, -1.55, 0.95), mat="PAINT_A", bevel=0.12, segments=2)        # Motorhaube
    mb.box((W, 1.35, 1.1), loc=(0, -0.2, 1.2), mat="PAINT_A", bevel=0.12, segments=2)          # Kabine
    mb.box((W - 0.2, 0.06, 0.5), loc=(0, -0.9, 1.45), mat="PAL_Glass", bevel=0.02)             # Frontscheibe
    for sx in (-1, 1):
        mb.box((0.06, 0.95, 0.45), loc=(sx * (W / 2 + 0.005), -0.25, 1.45), mat="PAL_Glass", bevel=0.02)
        mb.box((0.08, 1.9, 0.5), loc=(sx * (W / 2 - 0.04), 1.4, 1.0), mat="PAINT_A", bevel=0.05)  # Ladeflaeche Seitenwand
    mb.box((W - 0.16, 1.9, 0.08), loc=(0, 1.4, 0.75), mat="PAL_WoodDark", bevel=0.02)          # Ladeboden
    mb.box((W, 0.08, 0.5), loc=(0, 2.33, 1.0), mat="PAINT_A", bevel=0.04)                     # Heckklappe
    mb.box((W + 0.1, 0.16, 0.18), loc=(0, -2.45, 0.68), mat="PAINT_B", bevel=0.05)             # Stossstange vorn
    mb.box((W + 0.1, 0.14, 0.16), loc=(0, 2.45, 0.68), mat="PAINT_B", bevel=0.05)
    for sx in (-1, 1):
        mb.cone(0.11, 0.11, 0.05, loc=(sx * 0.62, -2.42, 0.98), mat="PAL_RadioFace", segs=12, rot=Matrix.Rotation(math.radians(90), 3, "X"))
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
