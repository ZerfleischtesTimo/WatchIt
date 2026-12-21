"""Werkzeuge (data/equipment.json -> tools), Trag-Gegenstaende (data/materials.json -> materials, food), Rucksack und
Werkzeugstaender, Kochstelle (Dreibein, Grillrost). Jede Funktion gibt ein Objekt zurueck. Meter, Z-up, Front -Y, nur Palettenmaterial PAL_*.

Pivot:
- SM_Tool_*: Griffpunkt (dort packt die Hand zu) im Ursprung, Kopf nach +Z, Schneide bzw. Front nach -Y.
  Ausnahme SM_Tool_SpottingScope (stationaer, steht auf einem Dreibein): Pivot Boden-Mitte.
- SM_Item_*, SM_Prop_*: Boden-Mitte.

Kanten: alles flach schattiert. Stiele sind Mehrkant-Prismen (6 oder 8 Kanten), Metallkoepfe keilfoermige Huellen mit
klaren Flaechen, keine weichen Rundungen. Aufruf ueber tools/blender/export_tools.py."""
import math, random
import bmesh
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_camp import _rot, _mat4, _finish, lathe, rod, prism, gbox, lump, octa, YZ_ALONG_X
from assets_stone import chip_stone

TAU = math.tau
ALONG_NEG_Y = _rot("X", 90)    # lokale Z-Achse eines Drehkoerpers -> Welt -Y (nach vorn)
ALONG_POS_Y = _rot("X", -90)   # -> Welt +Y (zum Auge)
ALONG_X = _rot("Y", 90)        # -> Welt +X

# --- Bausteine --------------------------------------------------------------------------------------------------------
def hull(mb, pts, mat, M=None, ground=None):
    """Konvexe Huelle der Punkte als geschlossene, flach schattierte Insel (Keile, Klingen, Koepfe)."""
    tb = bmesh.new()
    bmesh.ops.convex_hull(tb, input=[tb.verts.new(p) for p in pts])
    loose = [v for v in tb.verts if not v.link_faces]
    if loose: bmesh.ops.delete(tb, geom=loose, context="VERTS")
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces)
    return _finish(mb, tb, mat, M, True, ground)

def section(xs, y, zs):
    """Rechteck-Querschnitt in einer Ebene y = const: 4 Punkte."""
    return [(x, y, z) for x in xs for z in zs]

def handle(mb, profile, flat_x=1.0, mat="PAL_WoodFresh", segs=8, loc=(0, 0, 0)):
    """Stiel als Mehrkant-Prisma entlang Z. profile = [(Radius in Y, z), ...]; flat_x staucht den Querschnitt in X
    (ovaler Axtstiel). Flaechen liegen in den Achsrichtungen (8 Kanten) bzw. vorn/hinten (6 Kanten)."""
    M = Matrix.Translation(Vector(loc)) @ Matrix.Diagonal((flat_x, 1.0, 1.0, 1.0))
    return lathe(mb, profile, segs, mat, M, phase=(math.pi / segs if segs % 4 == 0 else 0.0))

def wrap(mb, z0, z1, r, flat_x=1.0, n=3, mat="PAL_WoodDark", segs=8):
    """Griffwicklung (Lederband): n kantige Baender um den Stiel zwischen z0 und z1, dazwischen schmale Fugen, in denen das
    Holz sichtbar bleibt. r = Radius in Y, knapp ueber dem Stiel (liegt auf, D3)."""
    h = (z1 - z0) / (n + (n - 1) * 0.22)
    for k in range(n):
        za = z0 + k * h * 1.22
        handle(mb, [(r, za), (r, za + h)], flat_x, mat, segs)

def tube(mb, pts, r, mat, segs=4, ry=None, side=(1, 0, 0), closed=False):
    """Stab mit festem Querschnitt entlang eines Linienzugs, an den Knicken exakt auf Gehrung (eine geschlossene Insel).
    r = halbe Breite in Richtung side, ry = halbe Breite quer dazu (Vorgabe r). segs=4: Rechteckprofil, sonst Vieleck.
    closed=True: Ring (Schnur, Band), sonst mit Endflaechen."""
    P = [Vector(p) for p in pts]; n = len(P); ry = r if ry is None else ry
    def d(i): return (P[(i + 1) % n] - P[i]).normalized()
    side = Vector(side); d0 = d(0)
    if abs(side.dot(d0)) > 0.95: side = Vector((0, 1, 0)) if abs(d0.y) < 0.9 else Vector((0, 0, 1))
    u = (side - d0 * side.dot(d0)).normalized(); w = d0.cross(u)
    k = math.sqrt(2.0) if segs == 4 else 1.0; ph = math.pi / segs
    ring = [P[0] + u * (r * k * math.cos(ph + TAU * i / segs)) + w * (ry * k * math.sin(ph + TAU * i / segs)) for i in range(segs)]
    def onto(vs, along, p, normal):
        return [v + along * ((p - v).dot(normal) / along.dot(normal)) for v in vs]
    if closed: ring = onto(ring, d0, P[0], (d(n - 1) + d0).normalized())
    rings = [ring]
    for i in range(1, n):
        din = d(i - 1)
        normal = (din + d(i)).normalized() if (closed or i < n - 1) else din
        rings.append(onto(rings[-1], din, P[i], normal))
    tb = bmesh.new(); V = [[tb.verts.new(v) for v in rg] for rg in rings]
    pairs = list(zip(V, V[1:])) + ([(V[-1], V[0])] if closed else [])
    for a, b in pairs:
        for i in range(segs):
            j = (i + 1) % segs
            tb.faces.new((a[i], a[j], b[j], b[i]))
    if not closed:
        tb.faces.new(list(reversed(V[0]))); tb.faces.new(V[-1])
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces)
    return _finish(mb, tb, mat, None, True)

def hull2d(pts):
    """Konvexe Huelle in 2D (gegen den Uhrzeigersinn), ohne kollineare Punkte."""
    pts = sorted(set((round(a, 6), round(b, 6)) for a, b in pts))
    def half(seq):
        out = []
        for p in seq:
            while len(out) >= 2 and ((out[-1][0] - out[-2][0]) * (p[1] - out[-2][1]) - (out[-1][1] - out[-2][1]) * (p[0] - out[-2][0])) <= 1e-9:
                out.pop()
            out.append(p)
        return out[:-1]
    return half(pts) + half(pts[::-1])

def offset2d(poly, dist):
    """Konvexes Vieleck (gegen den Uhrzeigersinn) um dist nach aussen versetzen."""
    out = []; n = len(poly)
    for i in range(n):
        a, b, c = Vector(poly[i - 1]), Vector(poly[i]), Vector(poly[(i + 1) % n])
        n1 = Vector(((b - a).y, -(b - a).x)).normalized(); n2 = Vector(((c - b).y, -(c - b).x)).normalized()
        m = (n1 + n2).normalized()
        out.append(tuple(b + m * (dist / m.dot(n1))))
    return out

def lens(mb, M, r_out, length, mat, glass_inset=0.008, wall=0.005, r_back=None, segs=8):
    """Objektiv-/Lampenrohr entlang lokal Z mit echter Vertiefung vorn und Glasscheibe auf dem Grund der Vertiefung."""
    ph = math.pi / segs
    prof = [(r_back or r_out, 0.0), (r_out, length), (r_out - wall, length), (r_out - wall, length - glass_inset)]
    if r_back and r_back != r_out: prof.insert(1, (r_out, length * 0.35))
    lathe(mb, prof, segs, mat, M, phase=ph)
    lathe(mb, [(r_out - wall - 0.0006, length - glass_inset), (r_out - wall - 0.0006, length - glass_inset + 0.002)], segs, "PAL_Glass", M, phase=ph)

# --- Werkzeuge (Pivot = Griffpunkt) -----------------------------------------------------------------------------------
def axe(name="SM_Tool_Axe"):
    """Faellaxt, 0.73 m. Ovaler Stiel mit Knauf und Lederwicklung am Griff, Haus (Oese) als Block mit abgesetztem Nacken,
    Stielkopf steht oben vor und ist mit einem Stahlkeil verkeilt, Blatt keilfoermig mit Bart, blanke Schneide."""
    mb = MeshBuilder()
    handle(mb, [(0.027, -0.20), (0.025, -0.17), (0.019, -0.10), (0.020, 0.20), (0.022, 0.40), (0.022, 0.515)], 0.70)
    wrap(mb, -0.092, -0.004, 0.0212, 0.70)
    gbox(mb, (0.040, 0.053, 0.090), (0, -0.0035, 0.460), "PAL_MetalDark")                    # Haus (Oese)
    gbox(mb, (0.044, 0.012, 0.074), (0, 0.029, 0.460), "PAL_MetalGrey")                       # Nackenplatte (blank geschlagen)
    gbox(mb, (0.005, 0.036, 0.004), (0, 0.0, 0.517), "PAL_MetalGrey")                         # Keil im Stielkopf
    cheek = section((-0.020, 0.020), -0.030, (0.415, 0.505))
    mid = section((-0.005, 0.005), -0.098, (0.386, 0.524))
    hull(mb, cheek + mid, "PAL_MetalDark")                                                    # Blatt, nach vorn duenner, Bart
    hull(mb, mid + [(0, -0.120, 0.378), (0, -0.120, 0.532), (0, -0.127, 0.455)], "PAL_MetalGrey")   # geschliffene Schneide
    return mb.build_object(name)

def pickaxe(name="SM_Tool_Pickaxe"):
    """Spitzhacke (Kreuzpickel), 0.91 m, Kopf 0.53 m: Spitze nach vorn, Querschneide nach hinten. Stiel wird zum Kopf dicker."""
    mb = MeshBuilder()
    handle(mb, [(0.023, -0.27), (0.020, -0.24), (0.019, 0.0), (0.022, 0.45), (0.025, 0.58), (0.025, 0.638)], 0.75)
    wrap(mb, -0.115, -0.005, 0.0212, 0.75)
    gbox(mb, (0.058, 0.076, 0.012), (0, 0, 0.563), "PAL_MetalGrey")                           # Bund unter dem Auge
    gbox(mb, (0.052, 0.070, 0.062), (0, 0, 0.600), "PAL_MetalDark")                           # Auge
    a = section((-0.021, 0.021), -0.035, (0.577, 0.623)); b = section((-0.013, 0.013), -0.170, (0.572, 0.602))
    hull(mb, a + b, "PAL_MetalDark")
    hull(mb, b + section((-0.002, 0.002), -0.280, (0.543, 0.549)), "PAL_MetalGrey")           # Spitze
    c = section((-0.021, 0.021), 0.035, (0.577, 0.623)); e = section((-0.014, 0.014), 0.160, (0.574, 0.600))
    hull(mb, c + e, "PAL_MetalDark")
    hull(mb, e + section((-0.026, 0.026), 0.250, (0.551, 0.555)), "PAL_MetalGrey")            # Querschneide
    return mb.build_object(name)

def hammer(name="SM_Tool_Hammer"):
    """Klauenhammer, 0.33 m: Holzstiel, achtkantige Bahn nach vorn, gespaltene Klaue nach hinten."""
    mb = MeshBuilder(); zc = 0.200
    handle(mb, [(0.017, -0.11), (0.016, -0.09), (0.013, 0.0), (0.012, 0.12), (0.012, 0.222)], 0.75)
    wrap(mb, -0.082, -0.012, 0.0172, 0.75)
    gbox(mb, (0.004, 0.018, 0.003), (0, 0, 0.2232), "PAL_MetalGrey")                          # Keil im Stielkopf
    gbox(mb, (0.026, 0.032, 0.036), (0, 0, zc), "PAL_MetalDark")
    M = _mat4((0, 0, zc), ALONG_NEG_Y); ph = math.pi / 8
    lathe(mb, [(0.012, 0.016), (0.012, 0.040)], 8, "PAL_MetalDark", M, phase=ph)              # Hals
    lathe(mb, [(0.017, 0.040), (0.017, 0.056)], 8, "PAL_MetalGrey", M, phase=ph)              # Bahn (Schlagflaeche)
    for sx in (-1, 1):                                                                         # Klaue: zwei Zinken mit Spalt
        xs = (sx * 0.003, sx * 0.013)
        s0 = section(xs, 0.016, (zc - 0.016, zc + 0.016)); s1 = section(xs, 0.052, (zc - 0.024, zc - 0.002))
        hull(mb, s0 + s1, "PAL_MetalDark")
        hull(mb, s1 + section((sx * 0.004, sx * 0.011), 0.088, (zc - 0.044, zc - 0.040)), "PAL_MetalDark")
    return mb.build_object(name)

def saw_bow(name="SM_Tool_SawBow"):
    """Buegelsaege, 0.78 m: roter Rohrbuegel (Sechskant, auf Gehrung geknickt), Blatt mit groben Zaehnen nach vorn.
    Die Hand fasst das gerade Buegelstueck unten."""
    mb = MeshBuilder(); yb, yt, yv, z0, z1, teeth = -0.085, -0.120, -0.099, -0.085, 0.700, 12
    frame = [(-0.093, -0.060), (-0.020, -0.082), (0.0, -0.060), (0.0, 0.12), (0.125, 0.33), (0.150, 0.50), (0.105, 0.635), (-0.093, 0.682)]
    tube(mb, [(0, y, z) for y, z in frame], 0.012, "PAL_SignalRed", segs=6)
    pts = [(yb, z1), (yb, z0)]; pitch = (z1 - z0) / teeth
    for k in range(teeth):
        pts += [(yv, z0 + k * pitch), (yt, z0 + (k + 0.5) * pitch)]
    pts.append((yv, z1))
    prism(mb, pts, 0.003, "PAL_MetalGrey", _mat4((0, 0, 0), YZ_ALONG_X))
    return mb.build_object(name)

def binoculars(name, big=False, tube_mat="PAL_Brass", body_mat="PAL_WoodDark"):
    """Porro-Fernglas: Objektive weiter auseinander als die Okulare, Prismengehaeuse als Bloecke, Mittelachse mit Triebrad.
    Pivot = Mitte der Gehaeuse (dort greifen beide Haende), Objektive nach -Y."""
    mb = MeshBuilder()
    R, L = (0.031, 0.086) if big else (0.026, 0.066)
    hx, hz = (0.068, 0.054) if big else (0.064, 0.050)
    for sx in (-1, 1):
        gbox(mb, (hx, 0.052, hz), (sx * (0.014 + hx / 2), 0.014, 0), body_mat)               # Prismengehaeuse
        lens(mb, _mat4((sx * 0.052, -0.012, 0), ALONG_NEG_Y), R, L, tube_mat)
        lathe(mb, [(0.015, 0.0), (0.015, 0.020), (0.020, 0.025), (0.020, 0.040)], 6, "PAL_MetalDark",
              _mat4((sx * 0.034, 0.040, 0), ALONG_POS_Y))                                     # Okular mit Augenmuschel
    gbox(mb, (0.028, 0.030, 0.010), (0, 0.012, 0.008), body_mat)                              # Bruecke
    lathe(mb, [(0.008, 0.0), (0.008, 0.045)], 4, "PAL_MetalDark", _mat4((0, -0.018, 0.008), ALONG_POS_Y))   # Achse
    lathe(mb, [(0.013, 0.0), (0.013, 0.012)], 8, tube_mat, _mat4((0, 0.027, 0.008), ALONG_POS_Y), phase=math.pi / 8)   # Triebrad
    return mb.build_object(name)

def binoculars_old(name="SM_Tool_BinocularsOld"):
    """Abes altes Fernglas (4x): Messingrohre, Gehaeuse mit dunklem Leder."""
    return binoculars(name, False, "PAL_Brass", "PAL_WoodDark")

def binoculars_8x(name="SM_Tool_Binoculars8x"):
    """Dienstfernglas 8x: groessere Objektive, gruen lackiertes Gehaeuse, dunkle Rohre."""
    return binoculars(name, True, "PAL_MetalDark", "PAL_RadioBody")

def spotting_scope(name="SM_Tool_SpottingScope"):
    """Spektiv 20x auf Holz-Dreibein (stationaer, wird hingestellt). Pivot Boden-Mitte, Okular hinten auf 1.42 m."""
    mb = MeshBuilder(); zt = 1.30
    for ang in (90, 210, 330):
        a = math.radians(ang); c, s = math.cos(a), math.sin(a)
        top = [(c * 0.03 + dx, s * 0.03 + dy, zt) for dx in (-0.024, 0.024) for dy in (-0.024, 0.024)]
        foot = [(c * 0.46 + dx, s * 0.46 + dy, 0.0) for dx in (-0.017, 0.017) for dy in (-0.017, 0.017)]
        hull(mb, top + foot, "PAL_WoodFresh")
    gbox(mb, (0.11, 0.11, 0.07), (0, 0, zt + 0.015), "PAL_MetalDark")                         # Stativkopf, Beine stecken darin
    gbox(mb, (0.034, 0.10, 0.030), (0, 0, zt + 0.065), "PAL_MetalDark")                       # Schiene
    za = zt + 0.080 + 0.036 * math.cos(math.pi / 8)
    lens(mb, _mat4((0, 0.17, za), ALONG_NEG_Y), 0.052, 0.42, "PAL_RadioBody", r_back=0.036)
    lathe(mb, [(0.019, 0.0), (0.019, 0.05), (0.024, 0.056), (0.024, 0.075)], 6, "PAL_MetalDark", _mat4((0, 0.17, za), ALONG_POS_Y))
    tube(mb, [(0.03, 0.05, zt + 0.02), (0.05, 0.22, zt - 0.06), (0.05, 0.30, zt - 0.10)], 0.007, "PAL_MetalDark", segs=4)   # Schwenkgriff
    return mb.build_object(name)

def paint_brush(name="SM_Tool_PaintBrush"):
    """Flachpinsel, 0.29 m: flacher Holzgriff, Blechzwinge, Borsten mit hell eingetauchter Spitze. Breite Seite nach -Y."""
    mb = MeshBuilder()
    s0 = [(x, y, -0.090) for x in (-0.010, 0.010) for y in (-0.006, 0.006)]
    s1 = [(x, y, 0.030) for x in (-0.012, 0.012) for y in (-0.007, 0.007)]
    s2 = [(x, y, 0.095) for x in (-0.024, 0.024) for y in (-0.007, 0.007)]
    hull(mb, s0 + s1, "PAL_WoodFresh"); hull(mb, s1 + s2, "PAL_WoodFresh")
    gbox(mb, (0.054, 0.018, 0.036), (0, 0, 0.113), "PAL_MetalGrey")                           # Zwinge
    b0 = [(x, y, 0.131) for x in (-0.025, 0.025) for y in (-0.007, 0.007)]
    b1 = [(x, y, 0.180) for x in (-0.027, 0.027) for y in (-0.005, 0.005)]
    b2 = [(x, y, 0.200) for x in (-0.026, 0.026) for y in (-0.0015, 0.0015)]
    hull(mb, b0 + b1, "PAL_WoodDark"); hull(mb, b1 + b2, "PAL_CrateStencil")
    return mb.build_object(name)

def paint_roller(name="SM_Tool_PaintRoller"):
    """Farbroller, 0.31 m hoch, Walze 0.18 m quer: Holzgriff, gekroepfter Drahtbuegel, weisse Walze."""
    mb = MeshBuilder(); zr = 0.215
    handle(mb, [(0.018, -0.07), (0.017, -0.05), (0.014, 0.03), (0.011, 0.062)], 1.0)
    tube(mb, [(0, 0, 0.055), (0, 0, 0.112), (0.118, 0, 0.140), (0.118, 0, zr), (0.085, 0, zr)], 0.004, "PAL_MetalGrey", segs=4, side=(0, 1, 0))
    lathe(mb, [(0.027, 0.0), (0.027, 0.18)], 8, "PAL_CrateStencil", _mat4((-0.09, 0, zr), ALONG_X), phase=math.pi / 8)
    lathe(mb, [(0.012, 0.18), (0.012, 0.186)], 6, "PAL_MetalDark", _mat4((-0.09, 0, zr), ALONG_X))   # Lagerkappe am Buegel
    return mb.build_object(name)

def stencil_set(name="SM_Tool_StencilSet"):
    """Schablonenset: drei Blaetter 0.20 x 0.26 m in einer Klammer, das vordere mit echten Streifen-Ausschnitten."""
    mb = MeshBuilder(); t = 0.003; y = -0.003; zc = 0.085
    for sx in (-1, 1): gbox(mb, (0.025, t, 0.26), (sx * 0.0875, y, zc), "PAL_CrateStencil")
    for z in (zc + 0.1175, zc - 0.1175): gbox(mb, (0.15, t, 0.025), (0, y, z), "PAL_CrateStencil")
    for z in (zc - 0.055, zc, zc + 0.055): gbox(mb, (0.15, t, 0.024), (0, y, z), "PAL_CrateStencil")
    gbox(mb, (0.20, t, 0.26), (0.012, 0.0, zc + 0.008), "PAL_GrassDry")
    gbox(mb, (0.20, t, 0.26), (-0.010, 0.003, zc + 0.018), "PAL_Canvas")
    gbox(mb, (0.060, 0.016, 0.030), (0, 0, zc - 0.126), "PAL_MetalDark")                      # Klammer umgreift die Unterkanten
    return mb.build_object(name)

def fishing_rod(name="SM_Tool_Rod"):
    """Angelrute, 1.88 m: Korkgriff, Rolle unter dem Griff (nach -Y), verjuengte Rute mit Ringen an der Unterseite."""
    mb = MeshBuilder()
    handle(mb, [(0.016, -0.13), (0.017, -0.11), (0.0145, 0.0), (0.0155, 0.12), (0.011, 0.14)], 1.0, "PAL_Rope", segs=6)
    zs = [(0.0095, 0.135), (0.0050, 1.00), (0.0028, 1.75)]
    lathe(mb, zs, 6, "PAL_WoodDark")
    def rad(z):
        for (r0, z0), (r1, z1) in zip(zs, zs[1:]):
            if z <= z1: return r0 + (r1 - r0) * (z - z0) / (z1 - z0)
        return zs[-1][0]
    for z in (0.42, 0.80, 1.15, 1.47, 1.742):
        gbox(mb, (0.005, 0.014, 0.006), (0, -(rad(z) * 0.866 + 0.0068), z), "PAL_Brass")
    gbox(mb, (0.012, 0.020, 0.064), (0, -0.0225, -0.055), "PAL_MetalDark")                    # Rollenfuss
    lathe(mb, [(0.028, 0.0), (0.028, 0.022)], 8, "PAL_MetalGrey", _mat4((-0.011, -0.058, -0.055), ALONG_X), phase=math.pi / 8)
    gbox(mb, (0.004, 0.008, 0.032), (0.013, -0.058, -0.055), "PAL_MetalDark")                 # Kurbel
    gbox(mb, (0.012, 0.008, 0.008), (0.021, -0.058, -0.043), "PAL_Brass")
    return mb.build_object(name)

def flashlight(name="SM_Tool_Flashlight"):
    """Winkel-Taschenlampe (Dienstlampe): Koerper senkrecht in der Faust, Lampenkopf oben, Glas nach vorn (-Y)."""
    mb = MeshBuilder()
    lathe(mb, [(0.023, -0.100), (0.023, -0.082), (0.0195, -0.079), (0.0195, 0.075)], 8, "PAL_CrateOlive", phase=math.pi / 8)
    mb.box((0.046, 0.050, 0.052), loc=(0, -0.002, 0.099), mat="PAL_CrateOlive", bevel=0.006)
    lens(mb, _mat4((0, -0.027, 0.099), ALONG_NEG_Y), 0.031, 0.030, "PAL_MetalDark", wall=0.0045, r_back=0.024)
    gbox(mb, (0.006, 0.012, 0.024), (0.021, 0, 0.030), "PAL_MetalDark")                       # Schalter
    for z in (-0.060, -0.044, -0.028):                                                         # Griffrippen
        lathe(mb, [(0.0212, z), (0.0212, z + 0.007)], 8, "PAL_MetalDark", phase=math.pi / 8)
    gbox(mb, (0.012, 0.003, 0.080), (0, 0.0195, 0.020), "PAL_MetalGrey")                      # Guertelclip
    return mb.build_object(name)

def handheld_radio(name="SM_Tool_HandheldRadio"):
    """Handfunkgeraet, 0.19 m + Antenne: Gehaeuse, Lautsprecher-Rippen, Skalenfeld, Sprechtaste links, Drehknopf, Stabantenne."""
    mb = MeshBuilder()
    mb.box((0.072, 0.040, 0.190), loc=(0, 0, 0.025), mat="PAL_RadioBody", bevel=0.006)
    for z in (0.052, 0.066, 0.080, 0.094):
        gbox(mb, (0.050, 0.003, 0.006), (0, -0.0215, z), "PAL_MetalDark")
    gbox(mb, (0.050, 0.002, 0.030), (0, -0.021, 0.010), "PAL_RadioFace")
    gbox(mb, (0.005, 0.018, 0.050), (-0.0385, 0, 0.045), "PAL_MetalDark")                     # Sprechtaste
    lathe(mb, [(0.011, 0.120), (0.011, 0.134)], 8, "PAL_MetalDark", _mat4((-0.018, 0, 0)), phase=math.pi / 8)
    lathe(mb, [(0.008, 0.120), (0.008, 0.136), (0.003, 0.136), (0.003, 0.360)], 4, "PAL_MetalGrey", _mat4((0.022, 0, 0)))
    gbox(mb, (0.009, 0.009, 0.009), (0.022, 0, 0.3645), "PAL_MetalDark")
    return mb.build_object(name)

def camera_photo(name="SM_Tool_CameraPhoto"):
    """Kleinbildkamera: belederter Koerper, Deck- und Bodenkappe aus Metall, Sucherprisma, Objektiv mit Vertiefung nach -Y."""
    mb = MeshBuilder()
    mb.box((0.140, 0.045, 0.075), loc=(0, 0, 0), mat="PAL_WoodDark", bevel=0.006)
    gbox(mb, (0.140, 0.045, 0.016), (0, 0, 0.0455), "PAL_MetalGrey")
    gbox(mb, (0.140, 0.045, 0.008), (0, 0, -0.0415), "PAL_MetalGrey")
    hull(mb, [(x, y, 0.0535) for x in (-0.026, 0.026) for y in (-0.021, 0.021)] +
             [(x, y, 0.074) for x in (-0.015, 0.015) for y in (-0.013, 0.013)], "PAL_MetalGrey")
    lens(mb, _mat4((-0.008, -0.0225, -0.002), ALONG_NEG_Y), 0.029, 0.042, "PAL_MetalDark", wall=0.006)
    lathe(mb, [(0.007, 0.0535), (0.007, 0.060)], 6, "PAL_Brass", _mat4((0.048, -0.004, 0)))  # Ausloeser
    lathe(mb, [(0.011, 0.0535), (0.011, 0.062)], 8, "PAL_MetalDark", _mat4((-0.050, 0, 0)), phase=math.pi / 8)   # Rueckspulknopf
    return mb.build_object(name)

# --- Trag-Gegenstaende (Pivot Boden-Mitte, je unter 200 Dreiecke) -----------------------------------------------------
def item_wood(name="SM_Item_Wood"):
    """Buendel aus drei Rundhoelzern (Rinde, helle Schnittflaechen), mit Schnur gebunden."""
    mb = MeshBuilder(); r = 0.05; a = r * math.cos(math.pi / 6); L = 0.40
    zc = 2 * a + r - 0.025 * math.tan(math.pi / 6)      # oberes Holz liegt mit der Kante nach unten auf den beiden unteren
    logs = [(-r, a, math.pi / 6, 0.012), (r, a, math.pi / 6, -0.010), (0.0, zc, 0.0, 0.0)]
    outline = []
    for y, z, ph, dx in logs:
        M = _mat4((dx - L / 2, y, z), ALONG_X)
        lathe(mb, [(r - 0.004, 0.0), (r - 0.004, L)], 6, "PAL_WoodFresh", M, phase=ph)
        lathe(mb, [(r, 0.008), (r, L - 0.008)], 6, "PAL_Bark", M, phase=ph)
        outline += [(y + r * math.sin(ph + TAU * i / 6), z - r * math.cos(ph + TAU * i / 6)) for i in range(6)]
    loop = offset2d(hull2d(outline), 0.003)
    tube(mb, [(0.02, y, z) for y, z in loop], 0.008, "PAL_Rope", segs=4, ry=0.003, closed=True)
    return mb.build_object(name)

def _strap_loop(mb, x, hy, z0, z1, mat="PAL_Rope", w=0.012, t=0.002):
    """Band um ein rechteckiges Buendel (Schleife in der YZ-Ebene bei x), liegt aussen auf."""
    tube(mb, [(x, -hy - t, z0 - t), (x, hy + t, z0 - t), (x, hy + t, z1 + t), (x, -hy - t, z1 + t)], w, mat, segs=4, ry=t, closed=True)

def item_plank(name="SM_Item_Plank"):
    """Sechs Bretter 0.60 x 0.12 m in drei Lagen, zwei Baender."""
    mb = MeshBuilder(); th = 0.022
    for i, dx in enumerate((0.012, -0.015, -0.008, 0.016, 0.004, -0.012)):
        gbox(mb, (0.60, 0.12, th), (dx, (-0.061 if i % 2 == 0 else 0.061), th / 2 + (i // 2) * th), "PAL_WoodFresh")
    for x in (-0.17, 0.17): _strap_loop(mb, x, 0.121, 0.0, 3 * th)
    return mb.build_object(name)

def item_stone(name="SM_Item_Stone"):
    """Ein grosser und ein kleiner kantiger Bruchstein (assets_stone.chip_stone)."""
    mb = MeshBuilder(); rng = random.Random(7)
    chip_stone(mb, rng, (-0.045, 0.0), (0.225, 0.185, 0.14), cuts=6, yaw=0.35, lean=(0.08, -0.06), dark=0.25)
    chip_stone(mb, rng, (0.118, -0.035), (0.115, 0.095, 0.075), cuts=5, yaw=1.2, lean=(-0.1, 0.12), mats=("PAL_RockDark", "PAL_RockDark", "PAL_Rock"))
    return mb.build_object(name)

def item_scrap(name="SM_Item_Scrap"):
    """Altmetall: rostiges Winkelblech, Rohrstueck und ein Zahnrad, alles liegt auf dem Blech."""
    mb = MeshBuilder(); t = 0.006
    gbox(mb, (0.30, 0.22, t), (0, 0, t / 2), "PAL_MetalRust")
    gbox(mb, (t, 0.22, 0.11), (-0.147, 0, t + 0.055), "PAL_MetalRust")
    lathe(mb, [(0.021, 0.0), (0.021, 0.25)], 6, "PAL_MetalGrey", _mat4((-0.13, 0.065, t + 0.021 * math.cos(math.pi / 6)), ALONG_X), phase=math.pi / 6)
    cx, cy, R = 0.035, -0.040, 0.046
    lathe(mb, [(R, t), (R, t + 0.012), (0.018, t + 0.012), (0.018, t + 0.024)], 6, "PAL_MetalDark", _mat4((cx, cy, 0)), phase=math.pi / 6)
    ap = R * math.cos(math.pi / 6)
    for i in range(6):                                                                         # je ein Zahn auf jeder Flanke
        ang = TAU * i / 6; d = ap + 0.005
        gbox(mb, (0.014, 0.018, 0.012), (cx + math.cos(ang) * d, cy + math.sin(ang) * d, t + 0.006), "PAL_MetalDark", rot=_rot("Z", math.degrees(ang)))
    return mb.build_object(name)

def item_metal_sheet(name="SM_Item_MetalSheet"):
    """Zwei flache Bleche und obenauf ein Wellblech (echtes Zickzack-Profil)."""
    mb = MeshBuilder(); t = 0.005
    gbox(mb, (0.50, 0.35, t), (0, 0, t / 2), "PAL_MetalDark")
    gbox(mb, (0.50, 0.35, t), (0.01, 0.005, 1.5 * t), "PAL_MetalDark", rot=_rot("Z", 4))
    n = 14; w = 0.35; amp = 0.016; th = 0.004
    low = [(-w / 2 + i * w / n, (amp if i % 2 else 0.0)) for i in range(n + 1)]
    pts = low + [(y, z + th) for y, z in reversed(low)]
    prism(mb, pts, 0.50, "PAL_MetalGrey", _mat4((-0.005, 0, 2 * t), _rot("Z", -5) @ YZ_ALONG_X))
    return mb.build_object(name)

def item_small_parts(name="SM_Item_SmallParts"):
    """Offene Holzschachtel 0.20 x 0.14 m mit Muttern und Messingbuchsen auf einem Bett aus Kleinteilen."""
    mb = MeshBuilder(); W, D, H, t = 0.20, 0.14, 0.065, 0.010
    gbox(mb, (W - 2 * t, D - 2 * t, t), (0, 0, t / 2), "PAL_WoodFresh")
    for sy in (-1, 1): gbox(mb, (W, t, H), (0, sy * (D / 2 - t / 2), H / 2), "PAL_WoodFresh")
    for sx in (-1, 1): gbox(mb, (t, D - 2 * t, H), (sx * (W / 2 - t / 2), 0, H / 2), "PAL_WoodFresh")
    zb = t + 0.022
    gbox(mb, (W - 2 * t, D - 2 * t, 0.022), (0, 0, t + 0.011), "PAL_MetalDark")
    for x, y, ph in ((-0.055, 0.020, 0.2), (-0.020, -0.028, 0.9), (0.012, 0.030, 0.5)):
        lathe(mb, [(0.017, zb), (0.017, zb + 0.011)], 6, "PAL_MetalGrey", _mat4((x, y, 0)), phase=ph)
    for x, y in ((0.058, -0.022), (0.062, 0.028)):
        lathe(mb, [(0.012, zb), (0.012, zb + 0.030)], 6, "PAL_Brass", _mat4((x, y, 0)))
    return mb.build_object(name)

def item_glass(name="SM_Item_Glass"):
    """Glasscheibe 0.40 x 0.40 m im Transportrahmen aus Holz (Sockel, zwei Pfosten, Tragleiste)."""
    mb = MeshBuilder()
    gbox(mb, (0.46, 0.12, 0.03), (0, 0, 0.015), "PAL_WoodFresh")
    for sx in (-1, 1): gbox(mb, (0.03, 0.05, 0.40), (sx * 0.215, 0, 0.23), "PAL_WoodFresh")
    gbox(mb, (0.46, 0.05, 0.03), (0, 0, 0.445), "PAL_WoodFresh")
    gbox(mb, (0.40, 0.006, 0.40), (0, 0, 0.23), "PAL_Glass")
    return mb.build_object(name)

def item_paint(name="SM_Item_Paint"):
    """Farbdose mit Deckelfalz (echte Vertiefung), rotem Etikett und Drahtbuegel."""
    mb = MeshBuilder(); r, h = 0.055, 0.12; ph = math.pi / 8; ap = r * math.cos(ph)
    lathe(mb, [(r, 0.0), (r, h), (r - 0.006, h), (r - 0.006, h - 0.008)], 8, "PAL_MetalGrey", phase=ph)
    lathe(mb, [(r - 0.012, h - 0.008), (r - 0.012, h - 0.004)], 8, "PAL_MetalGrey", phase=ph)
    lathe(mb, [(r + 0.0008, 0.022), (r + 0.0008, 0.092)], 8, "PAL_SignalRed", phase=ph)
    for sx in (-1, 1): gbox(mb, (0.006, 0.012, 0.012), (sx * (ap + 0.003), 0, 0.105), "PAL_MetalDark")
    x0 = ap + 0.003
    tube(mb, [(x0, 0, 0.105), (x0 + 0.008, 0, 0.150), (0.030, 0, 0.178), (-0.030, 0, 0.178), (-x0 - 0.008, 0, 0.150), (-x0, 0, 0.105)],
         0.003, "PAL_MetalDark", segs=4, side=(0, 1, 0))
    return mb.build_object(name)

def item_cloth(name="SM_Item_Cloth"):
    """Drei gefaltete Stoffbahnen, kreuzweise verschnuert."""
    mb = MeshBuilder()
    gbox(mb, (0.30, 0.22, 0.035), (0, 0, 0.0175), "PAL_Canvas")
    gbox(mb, (0.29, 0.21, 0.030), (0.003, -0.002, 0.050), "PAL_SignalRed")
    gbox(mb, (0.30, 0.22, 0.030), (0, 0, 0.080), "PAL_CrateStencil")
    tube(mb, [(0.03, -0.112, -0.002), (0.03, 0.112, -0.002), (0.03, 0.112, 0.097), (0.03, -0.112, 0.097)], 0.004, "PAL_Rope", segs=4, ry=0.002, closed=True)
    tube(mb, [(-0.1525, -0.02, -0.0025), (0.1525, -0.02, -0.0025), (0.1525, -0.02, 0.0975), (-0.1525, -0.02, 0.0975)], 0.004, "PAL_Rope",
         segs=4, ry=0.0025, side=(0, 1, 0), closed=True)
    return mb.build_object(name)

def item_electronics(name="SM_Item_Electronics"):
    """Roehren-Baugruppe: Blechchassis, Trafo, zwei Roehren mit Sockel, Kondensator, Skala und Drehknopf vorn."""
    mb = MeshBuilder(); zt = 0.04
    gbox(mb, (0.18, 0.12, zt), (0, 0, zt / 2), "PAL_MetalGrey")
    gbox(mb, (0.055, 0.065, 0.050), (-0.050, 0.018, zt + 0.025), "PAL_MetalDark")
    for x in (0.022, 0.062):
        lathe(mb, [(0.015, zt), (0.015, zt + 0.010)], 6, "PAL_Brass", _mat4((x, 0.022, 0)))
        lathe(mb, [(0.012, zt + 0.010), (0.012, zt + 0.050), (0.005, zt + 0.062)], 6, "PAL_Glass", _mat4((x, 0.022, 0)))
    lathe(mb, [(0.012, zt), (0.012, zt + 0.034)], 6, "PAL_SignalRed", _mat4((0.045, -0.032, 0)))
    gbox(mb, (0.060, 0.002, 0.022), (0.035, -0.061, 0.020), "PAL_RadioFace")
    lathe(mb, [(0.012, 0.0), (0.012, 0.010)], 6, "PAL_MetalDark", _mat4((-0.050, -0.060, 0.020), ALONG_NEG_Y))
    return mb.build_object(name)

def item_fuel(name="SM_Item_Fuel"):
    """Benzinkanister 20 l: roter Blechkoerper mit Schulter, dreifacher Tragegriff, Verschluss."""
    mb = MeshBuilder(); zs = 0.36; zt = 0.40
    mb.box((0.34, 0.15, zs), loc=(0, 0, zs / 2), mat="PAL_SignalRed", bevel=0.008)
    hull(mb, [(x, y, zs) for x in (-0.162, 0.162) for y in (-0.067, 0.067)] + [(x, y, zt) for x in (-0.150, 0.150) for y in (-0.058, 0.058)], "PAL_SignalRed")
    for x in (-0.120, 0.040): gbox(mb, (0.012, 0.100, 0.045), (x, 0, zt + 0.0225), "PAL_SignalRed")
    for y in (-0.036, 0.0, 0.036): gbox(mb, (0.148, 0.016, 0.014), (-0.040, y, zt + 0.038), "PAL_SignalRed")
    lathe(mb, [(0.024, zt), (0.024, zt + 0.024), (0.029, zt + 0.024), (0.029, zt + 0.040)], 8, "PAL_MetalDark", _mat4((0.105, 0, 0)), phase=math.pi / 8)
    return mb.build_object(name)

def _basket(mb):
    """Spankorb mit Henkel. Rueckgabe: Hoehe des Innenbodens."""
    ph = math.pi / 8
    lathe(mb, [(0.075, 0.0), (0.095, 0.065), (0.087, 0.065), (0.070, 0.012)], 8, "PAL_Rope", phase=ph)
    x0 = 0.084
    tube(mb, [(x0, 0, 0.060), (x0, 0, 0.125), (0.045, 0, 0.165), (-0.045, 0, 0.165), (-x0, 0, 0.125), (-x0, 0, 0.060)],
         0.008, "PAL_WoodDark", segs=4, ry=0.003, side=(0, 1, 0))
    return 0.012

def item_berries(name="SM_Item_Berries"):
    """Koerbchen voll Heidelbeeren."""
    mb = MeshBuilder(); z0 = _basket(mb)
    lathe(mb, [(0.069, z0), (0.078, 0.046), (0.045, 0.060)], 8, "PAL_BerryBlue", phase=math.pi / 8)
    for x, y, z in ((0.0, 0.0, 0.070), (0.040, 0.030, 0.062), (-0.045, 0.020, 0.062), (-0.010, -0.048, 0.061), (0.045, -0.030, 0.062)):
        octa(mb, 0.015, (x, y, z), "PAL_BerryBlue")
    return mb.build_object(name)

def _mushroom(mb, x, y, z, h, tilt, yaw, cap="PAL_MushroomCap"):
    M = _mat4((x, y, z), _rot("Z", yaw) @ _rot("X", tilt))
    lathe(mb, [(0.010, 0.0), (0.008, h)], 4, "PAL_CrateStencil", M)
    lathe(mb, [(0.032, h - 0.003), (0.010, h + 0.017)], 5, cap, M)

def item_mushrooms(name="SM_Item_Mushrooms"):
    """Koerbchen mit drei Pilzen, die ueber den Rand schauen."""
    mb = MeshBuilder(); z0 = _basket(mb)
    _mushroom(mb, -0.028, 0.022, z0, 0.085, 8, 30)
    _mushroom(mb, 0.032, 0.010, z0, 0.070, -10, 100)
    _mushroom(mb, 0.000, -0.035, z0, 0.060, 12, 200)
    return mb.build_object(name)

def _fish(mb, body, fins, z0=0.0, s=1.0, x0=0.0):
    """Fisch auf der Seite liegend (Kopf bei -X), Koerper als kantige Huelle, Schwanz- und Rueckenflosse als Keile."""
    pts = []
    secs = [(-0.140, 0.004, 0.008), (-0.090, 0.030, 0.028), (-0.020, 0.042, 0.036), (0.060, 0.024, 0.022), (0.105, 0.008, 0.010)]
    for x, hy, t in secs:
        for sy in (-1, 1):
            pts += [(x, sy * hy, t * 0.5), (x, sy * hy * 0.5, t), (x, sy * hy * 0.5, 0.0)]
    M = _mat4((x0, 0, z0)) @ Matrix.Scale(s, 4)
    hull(mb, pts, body, M)
    hull(mb, [(0.100, sy * 0.007, z) for sy in (-1, 1) for z in (0.0, 0.009)] + [(0.160, sy * 0.046, z) for sy in (-1, 1) for z in (0.0, 0.004)] +
             [(0.140, 0.0, 0.0), (0.140, 0.0, 0.006)], fins, M)
    hull(mb, [(-0.055, 0.032, 0.012), (-0.055, 0.032, 0.021), (0.035, 0.026, 0.008), (0.035, 0.026, 0.016), (0.010, 0.064, 0.012), (0.010, 0.064, 0.016)], fins, M)
    octa(mb, 0.005 * s, (x0 - 0.108 * s, 0.006 * s, z0 + 0.019 * s), "PAL_MetalDark")

def item_fish_raw(name="SM_Item_FishRaw"):
    """Roher Fisch, 0.30 m, liegt auf der Seite."""
    mb = MeshBuilder(); _fish(mb, "PAL_MetalGrey", "PAL_RockDark", x0=-0.01)
    return mb.build_object(name)

def _plate(mb, sx=1.0):
    """Emailteller mit Rand (echte Vertiefung). Rueckgabe: Hoehe des Tellerbodens."""
    lathe(mb, [(0.070, 0.0), (0.110, 0.016), (0.100, 0.016), (0.066, 0.006)], 8, "PAL_CrateStencil",
          Matrix.Diagonal((sx, 1.0, 1.0, 1.0)), phase=math.pi / 8)
    return 0.006

def item_fish_cooked(name="SM_Item_FishCooked"):
    """Gebratener Fisch auf ovalem Emailteller, Zitronenschnitz."""
    mb = MeshBuilder(); z0 = _plate(mb, 1.5)
    _fish(mb, "PAL_MetalRust", "PAL_WoodCharred", z0=z0, s=0.60, x0=-0.005)
    hull(mb, [(0.050, -0.040, z0), (0.078, -0.030, z0), (0.060, -0.018, z0), (0.063, -0.029, z0 + 0.012)], "PAL_FlowerYellow")
    return mb.build_object(name)

def item_mushroom_pan(name="SM_Item_MushroomPan"):
    """Gusseiserne Pfanne mit Stiel und gebratenen Pilzen."""
    mb = MeshBuilder(); ph = math.pi / 8
    lathe(mb, [(0.090, 0.0), (0.110, 0.040), (0.103, 0.040), (0.088, 0.008)], 8, "PAL_MetalDark", phase=ph)
    ap = 0.110 * math.cos(ph)
    gbox(mb, (0.150, 0.028, 0.012), (ap - 0.004 + 0.075, 0, 0.034), "PAL_MetalDark")
    for x, y, yaw, cap in ((-0.040, 0.020, 10, "PAL_MushroomCap"), (0.030, 0.040, 80, "PAL_CrateStencil"), (0.040, -0.025, 150, "PAL_MushroomCap"),
                           (-0.020, -0.045, 220, "PAL_CrateStencil"), (0.0, 0.0, 300, "PAL_MushroomCap")):
        lathe(mb, [(0.024, 0.008), (0.009, 0.021)], 5, cap, _mat4((x, y, 0), _rot("Z", yaw)))
    return mb.build_object(name)

def item_ration(name="SM_Item_Ration"):
    """Rationspaket: olivgruener Karton mit Etikett, daneben eine Konservendose."""
    mb = MeshBuilder()
    mb.box((0.16, 0.11, 0.07), loc=(-0.035, 0, 0.035), mat="PAL_CrateOlive", bevel=0.005)
    gbox(mb, (0.10, 0.06, 0.002), (-0.035, 0, 0.071), "PAL_CrateStencil")
    ph = math.pi / 8
    lathe(mb, [(0.034, 0.0), (0.034, 0.048)], 8, "PAL_MetalGrey", _mat4((0.085, -0.010, 0)), phase=ph)
    lathe(mb, [(0.0346, 0.008), (0.0346, 0.040)], 8, "PAL_CrateOlive", _mat4((0.085, -0.010, 0)), phase=ph)
    return mb.build_object(name)

def item_pancakes(name="SM_Item_Pancakes"):
    """Drei Pfannkuchen auf dem Emailteller, ein Stueck Butter obenauf."""
    mb = MeshBuilder(); z = _plate(mb)
    for r, dx, ph in ((0.062, 0.0, 0.3), (0.060, 0.004, 0.0), (0.058, -0.003, 0.6)):
        lathe(mb, [(r, z), (r, z + 0.011)], 8, "PAL_WoodFresh", _mat4((dx, 0, 0)), phase=ph); z += 0.011
    gbox(mb, (0.022, 0.022, 0.008), (0.004, -0.004, z + 0.004), "PAL_FlowerYellow", rot=_rot("Z", 20))
    return mb.build_object(name)

# --- Rucksack und Werkzeugstaender ------------------------------------------------------------------------------------
def backpack(name="SM_Prop_Backpack"):
    """Segeltuch-Rucksack 0.36 x 0.25 x 0.46 m: nach oben schmaler Sack, Deckelklappe mit zwei Lederriemen und Schnallen,
    Vortasche, Tragriemen hinten, gerollte Decke unter Riemen obenauf. Front -Y."""
    mb = MeshBuilder(); yf = -0.070; yk = 0.070; zb = 0.34
    hull(mb, [(x, y, 0.0) for x in (-0.165, 0.165) for y in (yf, yk)] + [(x, y, 0.10) for x in (-0.170, 0.170) for y in (yf, yk)] +
             [(x, y, zb) for x in (-0.150, 0.150) for y in (yf, yk - 0.010)], "PAL_CrateOlive")
    # Deckel: Platte obenauf, vorn heruntergezogene Klappe
    gbox(mb, (0.32, yk - yf + 0.005, 0.022), (0, -0.0075, zb + 0.011), "PAL_Canvas")
    flap_y = yf - 0.015; zf = 0.215
    hull(mb, [(x, y, zb) for x in (-0.160, 0.160) for y in (flap_y, yf)] + [(x, y, zf + 0.03) for x in (-0.160, 0.160) for y in (flap_y, yf)] +
             [(x, y, zf) for x in (-0.115, 0.115) for y in (flap_y, yf)], "PAL_Canvas")
    # Vortasche unter der Klappe
    gbox(mb, (0.21, 0.036, 0.135), (0, yf - 0.018, 0.095), "PAL_CrateOlive")
    gbox(mb, (0.22, 0.042, 0.028), (0, yf - 0.021, 0.1625 + 0.014 - 0.004), "PAL_Canvas")     # Taschenklappe
    # Lederriemen: oben auf der Klappe, darunter auf dem Sack, Schnalle am Uebergang
    for sx in (-1, 1):
        x = sx * 0.125
        gbox(mb, (0.026, 0.004, zb - zf - 0.035), (x, flap_y - 0.002, (zb + zf + 0.035) / 2), "PAL_WoodDark")
        gbox(mb, (0.026, 0.004, 0.090), (x, yf - 0.002, zf + 0.035 - 0.045), "PAL_WoodDark")
        gbox(mb, (0.036, 0.021, 0.022), (x, yf - 0.0105, zf + 0.035 - 0.006), "PAL_Brass")
        # Tragriemen hinten: vom Deckelansatz im Bogen zur Unterkante
        tube(mb, [(sx * 0.080, yk - 0.018, zb - 0.01), (sx * 0.090, yk + 0.032, zb - 0.07), (sx * 0.110, yk + 0.040, 0.15), (sx * 0.130, yk - 0.008, 0.03)],
             0.020, "PAL_WoodDark", segs=4, ry=0.004)
    # Deckenrolle obenauf, zwei Riemen darum
    rr = 0.050; zr = zb + 0.022 + rr * math.cos(math.pi / 8)
    lathe(mb, [(rr, 0.0), (rr, 0.36)], 8, "PAL_SignalRed", _mat4((-0.18, -0.005, zr), ALONG_X), phase=math.pi / 8)
    for x in (-0.10, 0.10):
        lathe(mb, [(rr + 0.003, 0.0), (rr + 0.003, 0.024)], 8, "PAL_WoodDark", _mat4((x - 0.012, -0.005, zr), ALONG_X), phase=math.pi / 8)
    return mb.build_object(name)

def tool_rack(name="SM_Prop_ToolRack"):
    """Werkzeugstaender 1.2 m breit, 1.5 m hoch: zwei Pfosten auf Querfuessen mit Kopfbaendern, oben eine Leiste mit vier
    Zapfenpaaren (je ein Werkzeug haengt mit dem Kopf zwischen zwei Zapfen), unten eine Anschlagleiste fuer die Stiele. Front -Y."""
    mb = MeshBuilder(); px = 0.565; ph = 1.50; pw = 0.055
    for sx in (-1, 1):
        mb.box((0.07, 0.46, 0.05), loc=(sx * px, 0, 0.025), mat="PAL_WoodWeathered", bevel=0.006)             # Fuss
        mb.box((pw, pw, ph - 0.05), loc=(sx * px, 0, 0.05 + (ph - 0.05) / 2), mat="PAL_WoodWeathered", bevel=0.006)
        for sy in (-1, 1):                                                                                      # Streben, auf Gehrung
            sec = [(sy * 0.20, 0.05), (sy * 0.15, 0.05), (sy * pw / 2, 0.30), (sy * pw / 2, 0.40)]
            if sy < 0: sec = sec[::-1]
            prism(mb, sec, 0.04, "PAL_WoodDark", _mat4((sx * px, 0, 0), YZ_ALONG_X))
    yr = -pw / 2 - 0.011
    mb.box((1.20, 0.022, 0.12), loc=(0, yr, 1.36), mat="PAL_WoodFresh", bevel=0.006)                           # Zapfenleiste
    mb.box((1.20, 0.022, 0.09), loc=(0, yr, 0.42), mat="PAL_WoodFresh", bevel=0.006)                           # Anschlagleiste
    for i in range(4):
        xc = -0.39 + i * 0.26
        for dx in (-0.050, 0.050):
            mb.beam((xc + dx, yr + 0.004, 1.350), (xc + dx, yr - 0.011 - 0.125, 1.390), 0.030, 0.030, mat="PAL_WoodDark", bevel=0.0)
    return mb.build_object(name)

# --- Kochstelle am Lagerfeuer ------------------------------------------------------------------------------------------
def cook_tripod(name="SM_Prop_CookTripod"):
    """Dreibein ueber der Feuerstelle (SM_Prop_Campfire: Steinring bis ca. 0.58 m Radius): drei geschaelte Stangen, Fuesse auf
    0.68 m Radius (eine Stange hinten bei +Y, vorn offen), oben mit Seil gebunden, Kette, gusseiserner Topf mit Buegel und
    Eintopf. Hoehe 1.32 m, Topfboden 0.50 m ueber dem Boden (ueber Scheiten und Flammenfuss). Pivot Boden-Mitte = Feuermitte."""
    mb = MeshBuilder(); rf = 0.68; zc = 1.17; ph = math.pi / 8
    for k in range(3):
        a = math.radians(90 + 120 * k)
        foot = Vector((rf * math.cos(a), rf * math.sin(a), 0.0))
        cross = Vector((-math.sin(a) * 0.029, math.cos(a) * 0.029, zc))        # Stangen liegen oben nebeneinander, nicht ineinander
        rod(mb, foot, foot + (cross - foot) * 1.13, 0.029, 0.021, segs=6, mat="PAL_WoodWeathered", ground=0.0)
    lathe(mb, [(0.052, zc - 0.062), (0.067, zc - 0.045), (0.058, zc - 0.028), (0.067, zc - 0.010), (0.058, zc + 0.008), (0.067, zc + 0.026),
               (0.052, zc + 0.044)], 6, "PAL_Rope", phase=math.pi / 6)                                             # Bund: drei Seilwindungen
    zb = 0.50                                                                  # Topfboden
    z_bail = zb + 0.395                                                        # Scheitel des Buegels
    z = z_bail + 0.020; i = 0
    while z - 0.031 < zc - 0.050:                                              # Kette: Glieder abwechselnd um 90 Grad gedreht
        gbox(mb, (0.028, 0.008, 0.062), (0, 0, z), "PAL_MetalDark", rot=_rot("Z", 90 * (i % 2))); z += 0.050; i += 1
    # Topf: bauchig, Wulstrand, echte Vertiefung
    lathe(mb, [(0.085, 0.0), (0.135, 0.045), (0.150, 0.110), (0.135, 0.175), (0.148, 0.185), (0.148, 0.200), (0.128, 0.200), (0.120, 0.110)],
          8, "PAL_MetalDark", _mat4((0, 0, zb)), phase=ph)
    lathe(mb, [(0.1195, zb + 0.109), (0.1225, zb + 0.150)], 8, "PAL_MetalRust", phase=ph)                           # Eintopf
    for x, y, m in ((0.045, 0.030, "PAL_FlowerYellow"), (-0.050, 0.010, "PAL_MushroomCap"), (0.000, -0.055, "PAL_FlowerYellow")):
        gbox(mb, (0.034, 0.030, 0.020), (x, y, zb + 0.152), m, rot=_rot("Z", 40 * x * 100))
    xl = 0.146
    for sx in (-1, 1):
        gbox(mb, (0.022, 0.034, 0.030), (sx * xl, 0, zb + 0.180), "PAL_MetalDark")                                  # Oese am Rand
    tube(mb, [(xl, 0, zb + 0.190), (xl, 0, zb + 0.270), (0.085, 0, z_bail), (-0.085, 0, z_bail), (-xl, 0, zb + 0.270), (-xl, 0, zb + 0.190)],
         0.006, "PAL_MetalGrey", segs=4, side=(0, 1, 0))
    return mb.build_object(name)

def _field_stone(mb, x, y, r, h, rng, mat):
    """Kantiger Feldstein (Bruchstein) mit ebener Oberseite auf Hoehe h (traegt den Rost)."""
    chip_stone(mb, rng, (x, y), (r * 2.2, r * 1.75, h), cuts=8, mats=("PAL_RockDark", mat, "PAL_Rock"), el=(0.0, 0.85), keep=(0.72, 0.92),
               taper=(0.72, 0.95), flat_top=True, dark=0.2)

def grill_grate(name="SM_Prop_GrillGrate", seed=17):
    """Niedriger Grillrost (0.54 x 0.34 m, Oberkante 0.144 m) auf vier Feldsteinen, darunter Glut im Aschebett, darauf eine kleine
    gusseiserne Pfanne mit Pilzen (Stiel nach vorn links). Steht neben dem Feuer, Front -Y zeigt vom Feuer weg."""
    rng = random.Random(seed); mb = MeshBuilder(); h = 0.130; t = 0.014; zr = h + t / 2
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):
        _field_stone(mb, sx * 0.225, sy * 0.150, rng.uniform(0.072, 0.082), h, rng, "PAL_Rock" if i % 2 == 0 else "PAL_RockDark")
    lathe(mb, [(0.130, 0.0), (0.095, 0.022)], 7, "PAL_Ash", Matrix.Diagonal((1.35, 1.0, 1.0, 1.0)), jitter=0.06, rng=rng)
    for x, y, r in ((-0.05, 0.02, 0.026), (0.045, -0.025, 0.022), (0.065, 0.040, 0.019)):
        octa(mb, r, (x, y, 0.028), "PAL_Ember")
    yl = 0.163; xl = 0.270
    for sy in (-1, 1): gbox(mb, (2 * xl, t, t), (0, sy * yl, zr), "PAL_MetalDark")                    # Rahmen laengs
    for sx in (-1, 1): gbox(mb, (t, 2 * yl - t, t), (sx * (xl - t / 2), 0, zr), "PAL_MetalDark")     # Rahmen quer
    for i in range(7):                                                                                # Staebe
        gbox(mb, (0.009, 2 * yl - t, 0.009), (-0.195 + i * 0.065, 0, zr + 0.001), "PAL_MetalGrey")
    # Pfanne
    zp = h + t; R = _rot("Z", -125); P = Vector((-0.085, 0.010, zp)); pph = math.pi / 8
    lathe(mb, [(0.078, 0.0), (0.098, 0.034), (0.090, 0.034), (0.076, 0.008)], 8, "PAL_MetalDark", _mat4(P, R), phase=pph)
    ap = 0.098 * math.cos(pph)
    gbox(mb, (0.150, 0.026, 0.011), P + R @ Vector((ap - 0.004 + 0.075, 0, 0.0285)), "PAL_MetalDark", rot=R)
    for x, y, yaw, cap in ((-0.030, 0.022, 10, "PAL_MushroomCap"), (0.032, 0.020, 80, "PAL_CrateStencil"), (0.004, -0.034, 150, "PAL_MushroomCap")):
        lathe(mb, [(0.023, 0.008), (0.009, 0.021)], 5, cap, _mat4(P + Vector((x, y, 0)), _rot("Z", yaw)))
    return mb.build_object(name)

# (Funktion, Herkunft in den Daten)
MODELS = [
    (axe, "equipment.tools: axe"), (pickaxe, "equipment.tools: pickaxe"), (saw_bow, "equipment.tools: saw_bow"),
    (hammer, "equipment.tools: hammer"), (paint_brush, "equipment.tools: paint_brush"), (paint_roller, "equipment.tools: paint_roller"),
    (stencil_set, "equipment.tools: stencil_set"), (fishing_rod, "equipment.tools: rod"), (flashlight, "equipment.tools: flashlight"),
    (handheld_radio, "equipment.tools: handheld_radio"), (camera_photo, "equipment.tools: camera_photo"),
    (binoculars_old, "equipment.tools: binoculars_old"), (binoculars_8x, "equipment.tools: binoculars_8x"),
    (spotting_scope, "equipment.tools: spotting_scope"),
    (item_wood, "materials: wood"), (item_plank, "materials: plank"), (item_stone, "materials: stone"), (item_scrap, "materials: scrap"),
    (item_metal_sheet, "materials: metal_sheet"), (item_small_parts, "materials: small_parts"), (item_glass, "materials: glass"),
    (item_paint, "materials: paint"), (item_cloth, "materials: cloth"), (item_electronics, "materials: electronics"), (item_fuel, "materials: fuel"),
    (item_berries, "food: berries"), (item_mushrooms, "food: mushrooms"), (item_fish_raw, "food: fish_raw"), (item_fish_cooked, "food: fish_cooked"),
    (item_mushroom_pan, "food: mushroom_pan"), (item_ration, "food: ration"), (item_pancakes, "food: pancakes"),
    (backpack, "Requisit (upgrades: backpack_large)"), (tool_rack, "Requisit"),
    (cook_tripod, "Requisit (tuning: cook, Kochstelle am Lagerfeuer)"), (grill_grate, "Requisit (Kochstelle am Lagerfeuer)"),
]
ALL = [fn for fn, _ in MODELS]
# Werkzeuge mit Pivot Boden-Mitte statt Griffpunkt (stehen, werden nicht gehalten)
GROUND_PIVOT_TOOLS = ("SM_Tool_SpottingScope",)
# Pivot bewusst nicht in der Mitte der Bounding-Box: Dreibein steht mit dem Pivot auf der Feuermitte (Schwerpunkt der drei
# Fuesse); die Box eines Dreiecks liegt um ein Viertel des Fussradius daneben.
OFF_CENTRE_PIVOT = ("SM_Prop_CookTripod",)
