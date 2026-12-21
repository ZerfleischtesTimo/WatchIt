"""Lager-Requisiten und Sammelstellen (ersetzen die farbigen Platzhalter-Quader im Spiel).
Jede Funktion gibt ein Objekt zurueck. Konventionen wie stylekit: Meter, Z-up, Front -Y, Pivot Boden-Mitte
(Ausnahme SM_Prop_OilLantern: Pivot = Aufhaengepunkt oben Mitte). Nur Palettenmaterial PAL_*.
Gebautes ist kantig (Bretter, Latten, Blech als einzelne Teile), nur Gewachsenes (Stein, Laub) ist facettiert-organisch.
Aufruf ueber tools/blender/export_camp.py."""
import math, random
import bmesh
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_stone import chip_stone, moss_pad, fit_size, ROCK_MATS
from assets_style import leaf_pad, leaf_wedge, _twig

TAU = math.tau

# --- Bausteine (ergaenzen MeshBuilder um Drehkoerper, Prismen und "auf den Boden setzen") ----------------------
def _rot(axis, deg):
    return Matrix.Rotation(math.radians(deg), 3, axis)

def _mat4(loc=(0, 0, 0), rot=None):
    return Matrix.Translation(Vector(loc)) @ (rot.to_4x4() if rot is not None else Matrix())

def _finish(mb, tb, mat, M=None, flat=True, ground=None):
    """Transformiert die Insel, setzt sie optional mit der Unterkante auf z=ground und haengt sie an.
    Rueckgabe (z_min, z_max) der fertigen Insel, damit das naechste Teil darauf liegen kann."""
    if M is not None:
        bmesh.ops.transform(tb, matrix=M, verts=tb.verts)
    if ground is not None:
        dz = ground - min(v.co.z for v in tb.verts)
        bmesh.ops.translate(tb, vec=Vector((0, 0, dz)), verts=tb.verts)
    zs = [v.co.z for v in tb.verts]
    mb._commit(tb, mat, None, flat)
    return min(zs), max(zs)

def lathe(mb, profile, segs=8, mat="PAL_MetalDark", M=None, flat=True, ground=None, jitter=0.0, rng=None, phase=0.0):
    """Geschlossener Drehkoerper um lokale Z-Achse. profile = [(radius, z), ...] von unten nach oben."""
    tb = bmesh.new(); rings = []
    for r, z in profile:
        rings.append([tb.verts.new((r * math.cos(phase + TAU * i / segs), r * math.sin(phase + TAU * i / segs), z))
                      for i in range(segs)])
    if jitter and rng:
        for v in tb.verts:
            f = 1 + rng.uniform(-jitter, jitter); v.co.x *= f; v.co.y *= f
    for a, b in zip(rings, rings[1:]):
        for i in range(segs):
            j = (i + 1) % segs
            tb.faces.new((a[i], a[j], b[j], b[i]))
    tb.faces.new(list(reversed(rings[0]))); tb.faces.new(rings[-1])
    return _finish(mb, tb, mat, M, flat, ground)

def rod(mb, p0, p1, r0, r1=None, segs=6, mat="PAL_Bark", ground=None, jitter=0.0, rng=None, phase=0.0):
    """Stab/Stamm/Rohr von p0 nach p1 (Radius r0 -> r1)."""
    p0, p1 = Vector(p0), Vector(p1); d = p1 - p0
    M = _mat4(p0, d.to_track_quat("Z", "Y").to_matrix())
    return lathe(mb, [(r0, 0.0), (r0 if r1 is None else r1, d.length)], segs, mat, M, True, ground, jitter, rng, phase)

def prism(mb, pts, length, mat, M=None, ground=None):
    """Vieleck pts (lokal XY, gegen den Uhrzeigersinn) entlang lokal Z extrudiert (-length/2 .. +length/2)."""
    tb = bmesh.new()
    lo = [tb.verts.new((x, y, -length / 2)) for x, y in pts]
    hi = [tb.verts.new((x, y, length / 2)) for x, y in pts]
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        tb.faces.new((lo[i], lo[j], hi[j], hi[i]))
    tb.faces.new(list(reversed(lo))); tb.faces.new(hi)
    return _finish(mb, tb, mat, M, True, ground)

# lokales (x, y, z) -> Welt (Y, Z, X): Querschnitt in der YZ-Ebene, Extrusion entlang X
YZ_ALONG_X = Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0)))

def gbox(mb, size, loc, mat, rot=None, ground=None):
    """Scharfkantiger Quader ohne Fase (kleine Teile, 12 Dreiecke), optional auf den Boden gesetzt."""
    tb = bmesh.new()
    bmesh.ops.create_cube(tb, size=1.0)
    bmesh.ops.scale(tb, vec=Vector(size), verts=tb.verts)
    return _finish(mb, tb, mat, _mat4(loc, rot), True, ground)

def lump(mb, radius, scale, loc, mat, rng, jitter=0.18, yaw=0.0, ground=None):
    """Facettierter Klumpen (Stein, Laubmasse), Unterseite abgeflacht. Rueckgabe: [(Flaechenmitte, Normale)] in Weltkoordinaten."""
    tb = bmesh.new()
    bmesh.ops.create_icosphere(tb, subdivisions=1, radius=radius)
    for v in tb.verts:
        d = v.co.normalized(); v.co += d * rng.uniform(-jitter, jitter) * radius
        v.co.x *= scale[0]; v.co.y *= scale[1]; v.co.z *= scale[2]
        if v.co.z < -radius * scale[2] * 0.55: v.co.z = -radius * scale[2] * 0.55
    bmesh.ops.transform(tb, matrix=_mat4(loc, _rot("Z", yaw)), verts=tb.verts)
    if ground is not None:
        dz = ground - min(v.co.z for v in tb.verts)
        bmesh.ops.translate(tb, vec=Vector((0, 0, dz)), verts=tb.verts)
    ctr = sum((v.co for v in tb.verts), Vector()) / len(tb.verts)
    faces = []
    for f in tb.faces:
        c = f.calc_center_median(); a, b, cc = [v.co for v in f.verts][:3]
        n = (b - a).cross(cc - a).normalized()
        if n.dot(c - ctr) < 0: n = -n
        faces.append((c.copy(), n))
    mb._commit(tb, mat, None, True)
    return faces

def octa(mb, r, loc, mat):
    """Oktaeder (Beere), 8 Dreiecke."""
    tb = bmesh.new()
    px, nx = tb.verts.new((r, 0, 0)), tb.verts.new((-r, 0, 0))
    py, ny = tb.verts.new((0, r, 0)), tb.verts.new((0, -r, 0))
    pz, nz = tb.verts.new((0, 0, r)), tb.verts.new((0, 0, -r))
    for sx, vx in ((1, px), (-1, nx)):
        for sy, vy in ((1, py), (-1, ny)):
            for sz, vz in ((1, pz), (-1, nz)):
                tb.faces.new((vx, vy, vz) if sx * sy * sz > 0 else (vx, vz, vy))
    _finish(mb, tb, mat, _mat4(loc), True)

def limb(mb, pts, radii, segs=5, mat="PAL_Bark", cap=None, roll=0.0, ground=None):
    """Krummer Ast, Stamm oder Rohr als eine geschlossene Insel entlang eines Linienzugs (Ringe auf Gehrung). radii je Punkt;
    Radius 0 am Anfang oder Ende = Spitze. cap = Material der Stirnflaechen (helle Saegeflaeche, dunkles Rohrinneres).
    ground: Unterkante auf diese Hoehe setzen. Rueckgabe (z_min, z_max)."""
    P = [Vector(p) for p in pts]; n = len(P); tb = bmesh.new(); rings = []
    im = mb._mat_index(mat); ic = mb._mat_index(cap or mat)
    for i in range(n):
        d = (P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized(); u = d.cross(Vector((0, 0, 1)))
        u = u.normalized() if u.length > 1e-3 else Vector((1, 0, 0)); w = u.cross(d)
        if radii[i] <= 0: rings.append([tb.verts.new(P[i])]); continue
        rings.append([tb.verts.new(P[i] + (u * math.cos(roll + TAU * k / segs) + w * math.sin(roll + TAU * k / segs)) * radii[i]) for k in range(segs)])
    for a, b in zip(rings, rings[1:]):
        for k in range(segs):
            j = (k + 1) % segs
            f = tb.faces.new((a[k], a[j], b[0]) if len(b) == 1 else (a[0], b[j], b[k]) if len(a) == 1 else (a[k], a[j], b[j], b[k]))
            f.material_index = im
    for ring, rev in ((rings[0], True), (rings[-1], False)):
        if len(ring) > 1:
            f = tb.faces.new(ring[::-1] if rev else ring); f.material_index = ic
    for f in tb.faces: f.smooth = False
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces)
    if ground is not None:
        bmesh.ops.translate(tb, vec=Vector((0, 0, ground - min(v.co.z for v in tb.verts))), verts=tb.verts)
    zs = [v.co.z for v in tb.verts]
    tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)
    return min(zs), max(zs)

# --- Requisiten -----------------------------------------------------------------------------------------------
def oil_lantern(name="SM_Prop_OilLantern"):
    """Petrollampe (Sturmlaterne) zum Aufhaengen. Pivot = Scheitel des Drahtbuegels (z=0), Lampe haengt nach unten.
    Glaskoerper = eigenes Material PAL_Glass (eigene Surface, im Spiel durch Leuchtmaterial ersetzbar; das Spiel sucht
    diesen Namen, nicht aendern). Tank und Kappe Messing."""
    mb = MeshBuilder(); ph = 0.0   # Achteck mit Ecke auf der X-Achse: die Seitenrohre sitzen im Tank
    # Tank mit Schulter und Brennerhals (ein Drehkoerper)
    lathe(mb, [(0.070, -0.320), (0.070, -0.276), (0.058, -0.262), (0.034, -0.250), (0.034, -0.232)], 8, "PAL_Brass", phase=ph)
    gbox(mb, (0.010, 0.030, 0.010), (0, -0.046, -0.241), "PAL_MetalDark")            # Dochtschraube
    # Glaskoerper (bauchig), sitzt 2 mm im Brenner und in der Kappe
    lathe(mb, [(0.031, -0.234), (0.050, -0.196), (0.050, -0.172), (0.032, -0.128)], 8, "PAL_Glass", phase=ph)
    # Kappe mit Kamin und Deckel
    lathe(mb, [(0.036, -0.130), (0.043, -0.122), (0.026, -0.100), (0.026, -0.086), (0.040, -0.086), (0.040, -0.078)],
          8, "PAL_Brass", phase=ph)
    # Seitenrohre (Luftfuehrung) vom Tank zur Kappe
    for sx in (-1, 1):
        gbox(mb, (0.012, 0.012, 0.185), (sx * 0.072, 0, -0.2075), "PAL_MetalDark")
        mb.beam((sx * 0.072, 0, -0.118), (sx * 0.028, 0, -0.098), 0.012, 0.012, mat="PAL_MetalDark", bevel=0.0)
    # Drahtbuegel: von den Rohren hoch zum Aufhaengepunkt (0, 0, 0)
    pts = [(0.081, -0.135), (0.081, -0.070), (0.066, -0.034), (0.038, -0.011), (0.0, -0.0025)]
    for sx in (-1, 1):
        for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
            mb.beam((sx * x0, 0, z0), (sx * x1, 0, z1), 0.005, 0.005, mat="PAL_MetalDark", bevel=0.0)
    return mb.build_object(name)

def field_cot(name="SM_Prop_FieldCot"):
    """Feldbett: Holzgestell mit drei kraeftigen Kreuzbein-Paaren, gespanntes Segeltuch (haengt leicht durch), Kissen,
    gerollte Wolldecke am Fussende. Laenge entlang X (Kopf bei -X). Pivot Boden-Mitte."""
    mb = MeshBuilder(); wood = "PAL_WoodFresh"
    rail_top, rail_h, rail_y = 0.38, 0.05, 0.3275
    for sy in (-1, 1):   # Laengsholme
        mb.box((1.82, 0.045, rail_h), loc=(0, sy * rail_y, rail_top - rail_h / 2), mat=wood, bevel=0.006)
    for sx in (-1, 1):   # Spannhoelzer an Kopf- und Fussende (stumpf vor Holmen und Tuch)
        mb.box((0.04, 0.70, 0.04), loc=(sx * 0.93, 0, rail_top - rail_h / 2), mat=wood, bevel=0.006)
    # Kreuzbeine: kraeftige Kanthoelzer 50 x 85 mm (dunkler als die Holme, damit das Gestell als Bock liest), unten und
    # oben waagrecht abgelaengt, je Paar nebeneinander mit Bolzen. Aussenkante oben buendig mit Holm und Tuch.
    a, ztop, lt = 0.045, rail_top - rail_h, 0.05
    for xc in (-0.74, 0.0, 0.74):
        for k, (yf, yt) in enumerate(((-0.285, 0.305), (0.285, -0.305))):
            sec = [(yf - a, 0.0), (yf + a, 0.0), (yt + a, ztop), (yt - a, ztop)]
            if yt < yf: sec = sec[::-1]
            prism(mb, sec, lt, "PAL_WoodDark", _mat4((xc + (k - 0.5) * (lt + 0.003), 0, 0), YZ_ALONG_X))
        gbox(mb, (2 * lt + 0.027, 0.022, 0.022), (xc, 0.0, ztop * 0.5 - 0.005), "PAL_MetalDark")
    # Segeltuch: liegt auf den Holmen auf, haengt in der Mitte 2 cm durch
    t = 0.012; sag = 0.020; e = rail_top
    sec = [(-0.35, e), (-0.30, e), (0.0, e - sag), (0.30, e), (0.35, e),
           (0.35, e + t), (0.30, e + t), (0.0, e + t - sag), (-0.30, e + t), (-0.35, e + t)]
    prism(mb, sec, 1.82, "PAL_Canvas", _mat4((0, 0, 0), YZ_ALONG_X))
    # Kissen (gefaltetes Tuch) am Kopfende
    mb.box((0.26, 0.44, 0.07), loc=(-0.72, 0.01, e + t - 0.006 + 0.035), mat="PAL_CrateStencil", bevel=0.008, rot=_rot("Z", 4))
    # Wolldecke, gerollt, mit zwei hellen Streifen
    r = 0.07; zc = e + t - sag * (1 - 0.25 / 0.30) + r
    rod(mb, (0.70, -0.25, zc), (0.70, 0.25, zc), r, segs=10, mat="PAL_SignalRed")
    for y in (-0.15, 0.15):
        rod(mb, (0.70, y - 0.02, zc), (0.70, y + 0.02, zc), r + 0.004, segs=10, mat="PAL_CrateStencil")
    return mb.build_object(name)

def field_radio(name="SM_Prop_FieldRadio"):
    """Feldfunkgeraet auf Holztischchen: Kasten mit Skala, Zeiger, Kontrolllampe, drei Knoepfen, Tragbuegel,
    Handhoerer seitlich eingehaengt, Stabantenne. Front -Y. Pivot Boden-Mitte."""
    mb = MeshBuilder(); th = 0.56
    # Tischchen: 4 Beine, Zargen, Platte aus 3 Brettern
    for sx in (-1, 1):
        for sy in (-1, 1):
            gbox(mb, (0.04, 0.04, th - 0.02), (sx * 0.21, sy * 0.16, (th - 0.02) / 2), "PAL_WoodDark")
        gbox(mb, (0.02, 0.28, 0.06), (sx * 0.21, 0, th - 0.05), "PAL_WoodDark")
    for sy in (-1, 1):
        gbox(mb, (0.38, 0.02, 0.06), (0, sy * 0.16, th - 0.05), "PAL_WoodDark")
    for y in (-0.135, 0.0, 0.135):
        mb.box((0.50, 0.13, 0.02), loc=(0, y, th - 0.01), mat="PAL_WoodWeathered", bevel=0.004)
    # Kasten
    cx, cy, W, D, H = -0.03, 0.02, 0.36, 0.20, 0.25; fy = cy - D / 2
    mb.box((W, D, H), loc=(cx, cy, th + H / 2), mat="PAL_RadioBody", bevel=0.008)
    gbox(mb, (0.31, 0.006, 0.085), (cx, fy - 0.003, th + 0.185), "PAL_RadioFace")              # Frontblende
    gbox(mb, (0.19, 0.004, 0.032), (cx - 0.045, fy - 0.008, th + 0.19), "PAL_MetalDark")         # Skalenfenster
    gbox(mb, (0.006, 0.004, 0.032), (cx - 0.02, fy - 0.012, th + 0.19), "PAL_SignalRed")         # Zeiger
    gbox(mb, (0.024, 0.006, 0.024), (cx + 0.115, fy - 0.009, th + 0.19), "PAL_SignalRed")        # Kontrolllampe
    for dx in (-0.11, 0.0, 0.11):                                                              # Knoepfe
        rod(mb, (cx + dx, fy + 0.002, th + 0.07), (cx + dx, fy - 0.022, th + 0.07), 0.02, 0.017, segs=6, mat="PAL_MetalDark")
    for dx in (-0.07, 0.07):                                                                   # Tragbuegel
        gbox(mb, (0.015, 0.015, 0.03), (cx + dx, cy, th + H + 0.015), "PAL_MetalDark")
    gbox(mb, (0.17, 0.015, 0.012), (cx, cy, th + H + 0.036), "PAL_MetalDark")
    # Handhoerer: haengt an der rechten Kastenseite (Kapseln liegen am Kasten an)
    hx = cx + W / 2
    gbox(mb, (0.03, 0.035, 0.17), (hx + 0.04, cy, th + 0.125), "PAL_MetalDark")
    for z in (th + 0.06, th + 0.19):
        gbox(mb, (0.055, 0.05, 0.04), (hx + 0.0275, cy, z), "PAL_MetalDark")
    # Stabantenne mit Sockel hinten links
    ax, ay = cx - 0.14, cy + 0.06
    gbox(mb, (0.03, 0.03, 0.02), (ax, ay, th + H + 0.01), "PAL_MetalDark")
    rod(mb, (ax, ay, th + H + 0.02), (ax - 0.02, ay + 0.01, th + H + 0.47), 0.006, 0.003, segs=4, mat="PAL_MetalGrey")
    return mb.build_object(name)

def campfire(name="SM_Prop_Campfire", seed=21):
    """Feuerstelle ohne Flamme (die setzt das Spiel): Ring aus neun kantigen Bruchsteinen (ca. 1.1 m), Aschebett, drei
    Scheite sternfoermig zur Mitte (aussen Rinde mit heller Saegeflaeche, innen verkohlt und duenner gebrannt), quer darauf
    ein frisches Spaltscheit, Kohlestuecke in der Asche. Pivot Boden-Mitte = Feuermitte."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 9; stone = ("PAL_RockDark", "PAL_Rock", "PAL_Rock")
    for i in range(n):
        a = TAU * i / n + rng.uniform(-0.05, 0.05)
        chip_stone(mb, rng, (0.445 * math.cos(a), 0.445 * math.sin(a)), (rng.uniform(0.25, 0.30), rng.uniform(0.17, 0.215), rng.uniform(0.12, 0.19)),
                   cuts=4, yaw=a + math.pi / 2 + rng.uniform(-0.25, 0.25), lean=(rng.uniform(-0.12, 0.12), rng.uniform(-0.08, 0.08)),
                   mats=stone, keep=(0.7, 0.92), dark=0.35)
    lathe(mb, [(0.36, 0.0), (0.30, 0.03)], 9, "PAL_Ash", jitter=0.05, rng=rng)             # Aschebett
    top = 0.0
    for deg in (18, 142, 258):                                                                 # Scheite zeigen zur Mitte
        a = math.radians(deg + rng.uniform(-8, 8)); d = Vector((math.cos(a), math.sin(a), 0)); zc = 0.03 + 0.047
        limb(mb, [d * 0.305 + Vector((0, 0, zc)), d * 0.17 + Vector((0, 0, zc))], (0.052, 0.050), 6, "PAL_Bark", cap="PAL_WoodFresh", roll=0.5)
        _, hi = limb(mb, [d * 0.18 + Vector((0, 0, zc)), d * 0.11 + Vector((0, 0, zc - 0.004)), d * 0.055 + Vector((0, 0, zc - 0.012))],
                     (0.047, 0.041, 0.028), 6, "PAL_WoodCharred", roll=0.5)
        top = max(top, hi)
    tri = [(-0.05, 0.0), (0.05, 0.0), (0.005, 0.075)]                                         # frisches Spaltscheit (Dreikant) quer obenauf
    prism(mb, tri, 0.40, "PAL_WoodFresh", _mat4((0.03, -0.02, 0.3), _rot("Z", 78) @ YZ_ALONG_X), ground=top - 0.006)
    for x, y, r in ((-0.20, 0.12, 0.022), (0.17, 0.19, 0.018), (0.05, -0.22, 0.02), (-0.14, -0.14, 0.015)):   # Kohlestuecke
        octa(mb, r, (x, y, 0.03 + r * 0.45), "PAL_WoodCharred")
    return fit_size(mb.build_object(name), 1.07, 1.04, 0.19)

def log_seat(name="SM_Prop_LogSeat", seed=8):
    """Stammabschnitt als Sitz (0.45 m hoch): kantige Rinde mit Wurzelanlauf und drei Wurzelrippen (Dreikant, zum Boden
    breiter), Saegeflaeche mit hellem Splint und dunklerem Kern (zwei Stufen), Aststummel mit heller Schnittflaeche."""
    rng = random.Random(seed); mb = MeshBuilder()
    lathe(mb, [(0.215, 0.0), (0.198, 0.07), (0.188, 0.20), (0.186, 0.44)], 9, "PAL_Bark", jitter=0.035, rng=rng)
    lathe(mb, [(0.166, 0.436), (0.166, 0.447)], 9, "PAL_WoodFresh", phase=0.2)
    lathe(mb, [(0.082, 0.444), (0.078, 0.450)], 7, "PAL_WoodWeathered", _mat4((0.012, -0.008, 0)))
    for deg, out in ((35, 0.245), (160, 0.235), (275, 0.24)):                                  # Wurzelansaetze
        a = math.radians(deg); d = Vector((math.cos(a), math.sin(a), 0))
        limb(mb, [d * 0.165 + Vector((0, 0, 0.21)), d * 0.192 + Vector((0, 0, 0.10)), d * (out - 0.012) + Vector((0, 0, 0.012))], (0.03, 0.05, 0.062), 3,
             "PAL_Bark", roll=math.pi / 2, ground=None)
    limb(mb, [(0.15, 0.05, 0.25), (0.243, 0.083, 0.305)], (0.032, 0.027), 5, "PAL_Bark", cap="PAL_WoodFresh")     # Aststummel
    return mb.build_object(name)

# --- Sammelstellen --------------------------------------------------------------------------------------------
def branch_pile(name="SM_Res_BranchPile", seed=31):
    """Asthaufen: vier krumme Aeste am Boden (dickes Ende abgebrochen bzw. gesaegt: helle Stirnflaeche), drei schraeg
    darueber, Astgabeln, an zwei Zweigen haengt noch duerres Laub."""
    rng = random.Random(seed); mb = MeshBuilder()
    mats = ["PAL_Bark", "PAL_WoodDark", "PAL_Bark", "PAL_WoodWeathered"]; caps = ["PAL_WoodFresh", "PAL_WoodWeathered", None, "PAL_WoodFresh"]
    top = 0.0
    for i, y in enumerate((-0.20, -0.07, 0.06, 0.19)):
        x0 = -0.42 + rng.uniform(0, 0.08); x1 = 0.36 + rng.uniform(0, 0.08); dy = rng.uniform(-0.04, 0.04)
        if i % 2: x0, x1 = x1, x0
        r0 = rng.uniform(0.028, 0.034); xm = (x0 + x1) / 2 + rng.uniform(-0.08, 0.08); bend = rng.choice((-1, 1)) * rng.uniform(0.018, 0.03)
        _, hi = limb(mb, [(x0, y - dy, r0), (xm, y + bend, r0 * 0.8), (x1, y + dy, 0.016)], (r0, r0 * 0.8, 0.015), 5, mats[i], cap=caps[i],
                     roll=math.pi / 2 + math.pi / 5, ground=0.0)
        top = max(top, hi)
        if i in (0, 3):   # Astgabel am Boden
            s = 1 if i == 3 else -1; bx = x0 + (x1 - x0) * 0.6; sg = 1 if x1 > x0 else -1
            limb(mb, [(bx, y + s * 0.01, 0.022), (bx + 0.07 * sg, y + s * 0.075, 0.016), (bx + 0.13 * sg, y + s * 0.13, 0.012)], (0.013, 0.010, 0.0), 4, mats[i])
    # obere Lage: jeder Ast liegt mit einem Ende auf der unteren Lage und steigt ueber die vorherigen hinweg
    z2 = top - 0.010; r0 = 0.026
    ups = (((-0.33, -0.25, 0.0), (0.30, 0.22, 0.0)), ((-0.25, 0.26, 0.003), (0.36, -0.20, 0.093)),
           ((0.02, -0.28, 0.003), (-0.10, 0.27, 0.183)))
    for i, (p0, p1) in enumerate(ups):
        a = Vector((p0[0], p0[1], z2 + r0 + p0[2])); b = Vector((p1[0], p1[1], z2 + r0 + p1[2]))
        limb(mb, [a, b], (r0, 0.015), 5, mats[(i + 1) % 4], cap=caps[(i + 2) % 4], roll=rng.uniform(0, 1))
    a = Vector(ups[2][0]); b = Vector(ups[2][1]); up = Vector((0, 0, z2 + r0))
    q = a + (b - a) * 0.7 + up
    limb(mb, [q, q + Vector((-0.07, -0.04, 0.04)), q + Vector((-0.13, -0.05, 0.10))], (0.012, 0.009, 0.0), 4, mats[3])       # Gabel am obersten Ast
    for base, tip, w in ((q + Vector((-0.07, -0.04, 0.04)), q + Vector((-0.17, -0.12, 0.03)), 0.07),
                         (q + Vector((-0.12, -0.05, 0.09)), q + Vector((-0.21, 0.0, 0.11)), 0.06)):                           # duerres Laub
        leaf_wedge(mb, base, tip, w, "PAL_GrassDry", "PAL_Dirt", lift=0.25)
    a = Vector(ups[1][0]); b = Vector(ups[1][1]); q = a + (b - a) * 0.8 + up
    limb(mb, [q, q + Vector((0.05, 0.06, 0.03)), q + Vector((0.06, 0.12, 0.085))], (0.011, 0.008, 0.0), 4, mats[0])
    leaf_wedge(mb, q + Vector((0.05, 0.06, 0.03)), q + Vector((0.13, 0.10, 0.02)), 0.06, "PAL_GrassDry", "PAL_Dirt", lift=0.25)
    return mb.build_object(name)

def lumber_stack(name="SM_Res_LumberStack", seed=41):
    """Bretterstapel: zwei Lagerhoelzer, fuenf Lagen zu drei Brettern (25 mm), Stapelleisten, ein loses Brett schraeg obenauf."""
    rng = random.Random(seed); mb = MeshBuilder()
    for sx in (-1, 1):
        gbox(mb, (0.07, 0.62, 0.07), (sx * 0.38, 0, 0.035), "PAL_WoodDark")
    z = 0.07; bt = 0.025
    for layer in range(5):
        if layer in (2, 4):
            for sx in (-1, 1):
                gbox(mb, (0.03, 0.60, 0.02), (sx * 0.38, 0, z + 0.01), "PAL_WoodDark")
            z += 0.02
        for k, y in enumerate((-0.20, 0.0, 0.20)):
            L = rng.uniform(1.13, 1.19); dx = rng.uniform(-1, 1) * (1.2 - L) / 2
            mat = "PAL_WoodWeathered" if (layer * 3 + k) % 4 == 1 else "PAL_WoodFresh"
            gbox(mb, (L, 0.19, bt), (dx, y, z + bt / 2), mat, rot=_rot("Z", rng.uniform(-0.3, 0.3)))
        z += bt
    gbox(mb, (1.05, 0.17, bt), (0.03, 0.0, z + bt / 2), "PAL_WoodFresh", rot=_rot("Z", 13))
    return mb.build_object(name)

def loose_stones(name="SM_Res_LooseStones", seed=51):
    """Lose Lesesteine: kantige Bruchsteine (assets_stone.chip_stone). Ein grosser, der an einer Kluft in zwei Haelften
    zersprungen ist (schmale, dunkle Fuge), darum vier kleinere; alle stehen mit ebener Standflaeche im Boden."""
    rng = random.Random(seed); mb = MeshBuilder(); V = Vector
    jn = V((0.85, 0.42, 0.30)).normalized(); jc = V((0.035, 0.03, 0.08)); gap = 0.005
    chip_stone(mb, rng, (-0.035, 0.035), (0.21, 0.24, 0.19), cuts=6, yaw=0.3, lean=(0.08, -0.06), world_cuts=[(jc - jn * gap, jn)], dark=0.2)
    chip_stone(mb, rng, (0.085, 0.02), (0.16, 0.22, 0.15), cuts=5, yaw=0.5, lean=(-0.05, 0.14), world_cuts=[(jc + jn * gap, -jn)], dark=0.2)
    for x, y, sz, m in ((0.17, -0.14, (0.15, 0.11, 0.085), 0), (-0.165, -0.115, (0.16, 0.12, 0.10), 1), (-0.10, 0.185, (0.13, 0.10, 0.075), 1),
                        (0.15, 0.165, (0.11, 0.09, 0.07), 0)):
        chip_stone(mb, rng, (x, y), sz, cuts=5, lean=(rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15)),
                   mats=("PAL_RockDark", "PAL_RockDark", "PAL_Rock") if m else ROCK_MATS, dark=0.25)
    return fit_size(mb.build_object(name), 0.49, 0.44, 0.19)

def scrap_pile(name="SM_Res_ScrapPile"):
    """Schrotthaufen, von vorn (-Y) gelesen: hinten ein Wellblech als Rueckwand, davor das liegende Fass (eingezogene Deckel,
    Spund, zwei Reifen), rechts vorn lehnt ein Rad am Fass, davor links eine Buechse, rechts ein Rohr mit Bogen, dazwischen
    liegt ein Zahnrad."""
    mb = MeshBuilder(); ox = -0.04
    r = 0.14; hoop = 0.008; drum_x = ox - 0.105
    Md = _mat4((drum_x, 0, 0), _rot("Y", 90)); rl = r - 0.016
    lo, hi = lathe(mb, [(rl, -0.186), (rl, -0.20), (r, -0.20), (r, 0.20), (rl, 0.20), (rl, 0.186)], 8, "PAL_MetalRust", Md, ground=hoop, phase=TAU / 16)
    zc = (lo + hi) / 2; rf = (hi - lo) / 2 + hoop   # Auflage fuer Blech und Rad = Reifen (Radius ueber die Flaechen)
    for hz in (-0.12, 0.12):                          # Fassreifen, stehen 8 mm vor und tragen das Fass am Boden
        lathe(mb, [(r + hoop / math.cos(TAU / 16), hz - 0.012), (r + hoop / math.cos(TAU / 16), hz + 0.012)], 8, "PAL_MetalDark",
              Matrix.Translation(Vector((0, 0, zc))) @ Md, phase=TAU / 16)
    rod(mb, (drum_x - 0.188, 0.05, zc + 0.055), (drum_x - 0.172, 0.05, zc + 0.055), 0.016, segs=6, mat="PAL_MetalDark")   # Spund im linken Deckel
    # Wellblech: Zickzack-Querschnitt, lehnt mit 58 Grad hinten (+Y) an den Fassreifen und ueberragt das Fass
    a = math.radians(58); amp = 0.012; t = 0.006; w = 0.50; h = 0.40; nz = 6
    up = [(-w / 2 + w * i / nz, (amp if i % 2 else -amp)) for i in range(nz + 1)]
    sec = [(x, y - t / 2) for x, y in up] + [(x, y + t / 2) for x, y in reversed(up)]
    yb = (rf + amp + t / 2 + zc * math.cos(a)) / math.sin(a)
    u = Vector((0, -math.cos(a), math.sin(a))); x_ax = Vector((1, 0, 0)); nrm = u.cross(x_ax)
    R = Matrix((x_ax, nrm, u)).transposed()
    c = Vector((ox - 0.07, yb, 0)) + u * (h / 2)
    prism(mb, sec, h, "PAL_MetalGrey", _mat4(c, R), ground=0.0)
    # Rad: Reifen mit gefaster Laufflaeche, Stahlfelge, Nabe; lehnt mit 65 Grad vorn (-Y) am rechten Fassreifen
    b = math.radians(65); R_w = 0.17; wt = 0.06
    yb2 = -(rf + wt / 2 + 0.006 + zc * math.cos(b)) / math.sin(b)   # Felge steht 6 mm vor
    u2 = Vector((0, math.cos(b), math.sin(b))); n2 = Vector((0, -math.sin(b), math.cos(b)))   # Achse zeigt vom Fass weg
    cw = Vector((ox + 0.14, yb2, 0)) + u2 * R_w
    Mw = _mat4(cw, n2.to_track_quat("Z", "Y").to_matrix())
    Mw = Matrix.Translation(Vector((0, 0, (wt / 2) * math.cos(b) - 0.004))) @ Mw   # Reifenkante steht am Boden
    lathe(mb, [(R_w - 0.016, -wt / 2), (R_w, -wt / 2 + 0.014), (R_w, wt / 2 - 0.014), (R_w - 0.016, wt / 2)], 10, "PAL_MetalDark", Mw)
    lathe(mb, [(0.108, -wt / 2 - 0.006), (0.108, wt / 2 + 0.006)], 10, "PAL_MetalGrey", Mw)
    lathe(mb, [(0.036, -wt / 2 - 0.018), (0.036, wt / 2 + 0.018)], 6, "PAL_MetalRust", Mw)
    # Rohr mit Bogen rechts: liegt am Boden, das hintere Ende steht hoch (dunkle Stirnflaechen = hohl)
    px = ox + 0.38
    limb(mb, [(px, -0.29, 0.03), (px - 0.008, 0.19, 0.03), (px - 0.012, 0.262, 0.055), (px - 0.012, 0.272, 0.17)], (0.03, 0.03, 0.03, 0.03), 6,
         "PAL_MetalGrey", cap="PAL_MetalDark", roll=math.pi / 6, ground=0.0)
    # Zahnrad liegt zwischen Fass und Rohr
    gx, gy, Rg = ox + 0.225, 0.13, 0.066
    lathe(mb, [(Rg, 0.0), (Rg, 0.016), (0.024, 0.016), (0.024, 0.03)], 6, "PAL_MetalDark", _mat4((gx, gy, 0)), phase=TAU / 12)
    for i in range(6):
        ang = TAU * i / 6; dd = Rg * math.cos(TAU / 12) + 0.007
        gbox(mb, (0.018, 0.022, 0.016), (gx + math.cos(ang) * dd, gy + math.sin(ang) * dd, 0.008), "PAL_MetalDark", rot=_rot("Z", math.degrees(ang)))
    # Buechse links vorn
    lathe(mb, [(0.05, 0.0), (0.05, 0.12)], 6, "PAL_MetalRust", _mat4((ox - 0.24, -0.25, 0)))
    return mb.build_object(name)

def junk_crate(name="SM_Res_JunkCrate"):
    """Alte Holzkiste aus einzelnen Brettern (vorn fehlt das oberste Brett), Eckleisten innen, Deckel seitlich angelehnt,
    Kram darin (Buechse, Blechkasten, Stange)."""
    mb = MeshBuilder(); ox = -0.07
    W, D, t, bh, gap = 0.60, 0.50, 0.02, 0.11, 0.015
    wood = "PAL_WoodWeathered"
    gbox(mb, (W - 2 * t, D - 2 * t, t), (ox, 0, t / 2), wood)                               # Boden
    zs = [bh / 2 + i * (bh + gap) for i in range(3)]; Ht = zs[-1] + bh / 2
    for i, z in enumerate(zs):
        for sx in (-1, 1):
            gbox(mb, (t, D, bh), (ox + sx * (W / 2 - t / 2), 0, z), wood)
        gbox(mb, (W - 2 * t, t, bh), (ox, D / 2 - t / 2, z), wood)
        if i < 2:
            gbox(mb, (W - 2 * t, t, bh), (ox, -(D / 2 - t / 2), z), wood)
    for sx in (-1, 1):                                                                         # Eckleisten innen
        for sy in (-1, 1):
            gbox(mb, (0.03, 0.03, Ht - t), (ox + sx * (W / 2 - t - 0.015), sy * (D / 2 - t - 0.015), t + (Ht - t) / 2), "PAL_WoodDark")
    # Deckel: 3 Bretter + 2 Querleisten, lehnt mit 72 Grad an der rechten Oberkante
    a = math.radians(72); lt = 0.018; Ll = 0.50
    u = Vector((-math.cos(a), 0, math.sin(a))); yv = Vector((0, 1, 0)); n = u.cross(yv)       # n zeigt von der Kiste weg
    corner = Vector((ox + W / 2, 0, Ht))
    xb = corner.x + (lt / 2 + Ht * math.cos(a)) / math.sin(a)
    base = Vector((xb, 0, (lt / 2) * math.cos(a)))
    R = Matrix((u, yv, n)).transposed()
    for k in (-1, 0, 1):
        gbox(mb, (Ll, 0.155, lt), base + u * (Ll / 2) + yv * (k * 0.165), wood, rot=R)
    for s in (0.11, 0.39):
        gbox(mb, (0.04, 0.46, 0.02), base + u * s + n * (lt / 2 + 0.01), "PAL_WoodDark", rot=R)
    # Kram in der Kiste
    lathe(mb, [(0.05, 0.0), (0.05, 0.12)], 6, "PAL_MetalGrey", _mat4((ox - 0.12, -0.08, t)))
    gbox(mb, (0.14, 0.11, 0.15), (ox + 0.10, -0.10, t + 0.075), "PAL_MetalRust", rot=_rot("Z", 14))
    rod(mb, (ox, 0.10, t + 0.012), (ox - 0.331, 0.225, 0.461), 0.014, segs=4, mat="PAL_MetalRust")   # liegt auf der Ecke hinten links auf
    return mb.build_object(name)

# Laubschollen des Beerenstrauchs in drei Etagen: (x, y, z, Radius, Etage 0 = unten/dunkel ... 2 = oben/hell)
RES_BERRY_PADS = ((0.29, 0.04, 0.22, 0.25, 0), (-0.28, 0.09, 0.23, 0.25, 0), (-0.04, -0.25, 0.20, 0.23, 0), (0.07, 0.27, 0.22, 0.22, 0),
                  (0.15, 0.03, 0.42, 0.23, 1), (-0.17, 0.02, 0.43, 0.22, 1), (0.00, -0.15, 0.39, 0.19, 1), (-0.02, 0.19, 0.41, 0.17, 1),
                  (0.01, 0.02, 0.60, 0.20, 2))
# Beerentrauben: (Scholle, Richtung Grad): haengen aussen unter dem Rand der Scholle
RES_BERRY_BUNCHES = ((0, 310), (0, 40), (1, 215), (1, 150), (2, 240), (2, 300), (3, 85), (6, 268), (8, 275))
# Kahle Triebe mit Blattpaar, die aus dem Umriss ragen: (Richtung rad, Auslage, Hoehe)
RES_BERRY_SHOOTS = ((0.9, 0.36, 0.70), (2.5, 0.42, 0.56), (4.1, 0.40, 0.50), (5.6, 0.44, 0.52))
RES_BERRY_SIZE = (0.99, 0.80, 0.71)   # Breite, Tiefe, Hoehe wie das Modell bis 21.12.2026 (Interaktions-Quader in tuning.json)

def berry_bush(name="SM_Res_BerryBush", seed=61):
    """Beerenstrauch (Sammelstelle): Laubstrauch in drei Etagen aus neun kantigen, gezackten Laubschollen (assets_style.leaf_pad)
    auf sichtbaren Aestchen aus einem Stock, Unterseiten dunkel, Oberseiten hell; vier kahle Triebe mit Blattpaar ragen aus
    dem Umriss. Neun Trauben roter Beeren (je drei kantige Beeren) haengen an kurzen Stielen aussen unter den
    Schollenraendern, vor allem vorn (nichts schwebt)."""
    rng = random.Random(seed); mb = MeshBuilder(); dark, mid, lite, red = "PAL_PinNeedle", "PAL_Leaf", "PAL_LeafBirch", "PAL_SignalRed"
    for x, y, z, r, tier in RES_BERRY_PADS:
        a = math.atan2(y, x); out = math.hypot(x, y)
        foot = Vector((math.cos(a) * 0.04, math.sin(a) * 0.04, -0.005)) if out > 0.1 else Vector((0, 0, -0.005))
        _twig(mb, foot, (x, y, z + 0.02), 0.028, 0.0)
        leaf_pad(mb, rng, (x, y, z), r, n=6, plateau=True, up=0.30, down=0.32, droop=0.20,
                 tilt=(a, 0.08 + 0.24 * min(out / 0.3, 1.0)), squash=(rng.uniform(1.0, 1.15), rng.uniform(0.85, 1.0)),
                 mats=(dark, mid, mid) if tier == 0 else (dark, mid, lite), lim=0.84, top_r=0.56, accent=0.15 if tier else 0.0)
    for a, ln, up in RES_BERRY_SHOOTS:
        d = Vector((math.cos(a), math.sin(a), 0)); tip = d * ln + Vector((0, 0, up)); s = Vector((-d.y, d.x, 0))
        _twig(mb, (0, 0, -0.005), tip, 0.02, 0.0)
        for sg, t in ((1, 0.80), (-1, 0.93)):
            b = tip * t; e = b + d * 0.12 + s * (sg * 0.09) + Vector((0, 0, 0.04))
            leaf_wedge(mb, b - Vector((0, 0, 0.01)), e, 0.10, lite, dark)
    for pi, deg in RES_BERRY_BUNCHES:
        x, y, z, r, _ = RES_BERRY_PADS[pi]; a = math.radians(deg); d = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-d.y, d.x, 0))
        c = Vector((x, y, z)) + d * (r * 0.86) - Vector((0, 0, 0.075 + 0.02 * rng.random()))
        _twig(mb, (x + d.x * r * 0.35, y + d.y * r * 0.35, z + 0.01), c + Vector((0, 0, 0.012)), 0.009, 0.004)        # Stiel aus der Scholle zur Traube
        for off, rr in ((Vector((0, 0, 0)), 0.034), (s * 0.044 - Vector((0, 0, 0.03)), 0.03), (d * 0.012 - s * 0.032 - Vector((0, 0, 0.06)), 0.027)):
            octa(mb, rr, c + off, red)
    return fit_size(mb.build_object(name), *RES_BERRY_SIZE)

def mushroom_spot(name="SM_Res_MushroomSpot", seed=71):
    """Pilzstelle: morsches, krummes Stammstueck mit hellem Bruchende und Moospolster, davor fuenf Pilze in verschiedenen
    Groessen: heller Stiel (die grossen mit Manschette), gewoelbter rotbrauner Hut mit heller Unterseite (Lamellen)."""
    rng = random.Random(seed); mb = MeshBuilder()
    limb(mb, [(-0.19, 0.085, 0.06), (-0.06, 0.115, 0.06), (0.07, 0.108, 0.058), (0.18, 0.125, 0.055)], (0.060, 0.056, 0.058, 0.048), 7, "PAL_Bark",
         cap="PAL_WoodWeathered", roll=0.3, ground=0.0)
    moss_pad(mb, [(-0.13, 0.065, 0.108), (-0.01, 0.075, 0.108), (0.0, 0.135, 0.104), (-0.12, 0.125, 0.104)], lift=0.012, sink=0.012, shrink=0.86, rng=rng)
    for i, (x, y, h, rc) in enumerate(((-0.10, -0.05, 0.11, 0.05), (-0.01, -0.12, 0.075, 0.036), (0.09, -0.04, 0.14, 0.06),
                                      (0.15, -0.13, 0.06, 0.03), (-0.15, -0.14, 0.05, 0.028))):
        rs = rc * 0.34; zc = h * 0.72
        M = _mat4((x, y, -0.004), _rot("Z", rng.uniform(0, 360)) @ _rot("X", rng.uniform(3, 10)))
        lathe(mb, [(rs * 1.3, 0.0), (rs, h * 0.35), (rs * 0.92, zc + 0.004)], 5, "PAL_CrateStencil", M)                # Stiel
        if rc > 0.045: lathe(mb, [(rs * 1.7, zc - rc * 0.42), (rs * 1.05, zc - rc * 0.26)], 5, "PAL_CrateStencil", M)  # Manschette
        if rc > 0.032: lathe(mb, [(rc * 0.55, zc - 0.004), (rc * 0.9, zc)], 6, "PAL_CrateStencil", M)                # Lamellen (helle Unterseite)
        lathe(mb, [(rc, zc), (rc * 0.86, zc + rc * 0.34), (rc * 0.30, zc + rc * 0.68)], 6, "PAL_MushroomCap", M)
    return mb.build_object(name)

ALL = [oil_lantern, field_cot, field_radio, campfire, log_seat, branch_pile, lumber_stack, loose_stones, scrap_pile,
       junk_crate, berry_bush, mushroom_spot]
