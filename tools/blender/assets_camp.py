"""Lager-Requisiten und Sammelstellen (ersetzen die farbigen Platzhalter-Quader im Spiel).
Jede Funktion gibt ein Objekt zurueck. Konventionen wie stylekit: Meter, Z-up, Front -Y, Pivot Boden-Mitte
(Ausnahme SM_Prop_OilLantern: Pivot = Aufhaengepunkt oben Mitte). Nur Palettenmaterial PAL_*.
Gebautes ist kantig (Bretter, Latten, Blech als einzelne Teile), nur Gewachsenes (Stein, Laub) ist facettiert-organisch.
Aufruf ueber tools/blender/export_camp.py."""
import math, random
import bmesh
from mathutils import Matrix, Vector
from stylekit import MeshBuilder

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
    """Feuerstelle ohne Flamme: Steinring (ca. 1.1 m), Aschebett, zwei verkohlte Scheite, darauf quer ein
    verkohltes Scheit und ein frisches Spaltscheit. Pivot Boden-Mitte."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 10
    for i in range(n):
        a = TAU * i / n + rng.uniform(-0.06, 0.06); r = rng.uniform(0.095, 0.125)
        lump(mb, r, (1.2, 0.9, rng.uniform(0.6, 0.8)), (0.445 * math.cos(a), 0.445 * math.sin(a), 0),
             "PAL_Rock", rng, jitter=0.16, yaw=math.degrees(a) + 90, ground=0.0)
    lathe(mb, [(0.37, 0.0), (0.31, 0.03)], 9, "PAL_Ash", jitter=0.05, rng=rng)             # Aschebett
    top = 0.0
    for (p0, p1) in (((-0.21, -0.11), (0.20, -0.13)), ((-0.19, 0.13), (0.21, 0.10))):          # untere Lage
        _, hi = rod(mb, (*p0, 0.1), (*p1, 0.1), 0.05, 0.045, segs=6, mat="PAL_WoodCharred", ground=0.03)
        top = max(top, hi)
    rod(mb, (-0.07, -0.25, 0.3), (-0.05, 0.24, 0.3), 0.045, 0.04, segs=6, mat="PAL_WoodCharred", ground=top - 0.004)
    # frisches Spaltscheit (Dreikant) quer auf der unteren Lage
    tri = [(-0.05, 0.0), (0.05, 0.0), (0.005, 0.075)]
    prism(mb, tri, 0.42, "PAL_WoodFresh", _mat4((0.10, 0.0, 0.3), _rot("Z", 96) @ YZ_ALONG_X), ground=top - 0.004)
    return mb.build_object(name)

def log_seat(name="SM_Prop_LogSeat", seed=8):
    """Stammabschnitt als Sitz (0.45 m hoch): Rinde mit Wurzelanlauf, helle Schnittflaeche, Aststummel."""
    rng = random.Random(seed); mb = MeshBuilder()
    lathe(mb, [(0.23, 0.0), (0.20, 0.08), (0.19, 0.44)], 9, "PAL_Bark", jitter=0.03, rng=rng)
    lathe(mb, [(0.165, 0.436), (0.165, 0.45)], 9, "PAL_WoodFresh")
    rod(mb, (0.15, 0.05, 0.24), (0.265, 0.09, 0.31), 0.032, 0.026, segs=5, mat="PAL_Bark")
    return mb.build_object(name)

# --- Sammelstellen --------------------------------------------------------------------------------------------
def branch_pile(name="SM_Res_BranchPile", seed=31):
    """Asthaufen: vier Aeste am Boden, drei schraeg darueber, einer angelehnt, mit Astgabeln."""
    rng = random.Random(seed); mb = MeshBuilder()
    mats = ["PAL_Bark", "PAL_WoodDark", "PAL_Bark", "PAL_WoodWeathered"]
    top = 0.0
    for i, y in enumerate((-0.20, -0.07, 0.06, 0.19)):
        x0 = -0.42 + rng.uniform(0, 0.08); x1 = 0.36 + rng.uniform(0, 0.08); dy = rng.uniform(-0.04, 0.04)
        if i % 2: x0, x1 = x1, x0
        r0 = rng.uniform(0.028, 0.034)
        _, hi = rod(mb, (x0, y - dy, r0), (x1, y + dy, 0.018), r0, 0.016, segs=5, mat=mats[i], ground=0.0, phase=rng.uniform(0, 1))
        top = max(top, hi)
        if i in (0, 3):   # Astgabel
            s = 1 if i == 3 else -1; bx = x0 + (x1 - x0) * 0.55
            rod(mb, (bx, y, 0.03), (bx + 0.12 * (1 if x1 > x0 else -1), y + s * 0.13, 0.06), 0.013, 0.008, segs=4, mat=mats[i])
    # obere Lage: jeder Ast liegt mit einem Ende auf der unteren Lage und steigt ueber die vorherigen hinweg
    z2 = top - 0.012; r0 = 0.027
    ups = (((-0.33, -0.25, 0.0), (0.30, 0.22, 0.0)), ((-0.25, 0.26, 0.003), (0.36, -0.20, 0.093)),
           ((0.02, -0.28, 0.003), (-0.10, 0.27, 0.183)))
    for i, (p0, p1) in enumerate(ups):
        rod(mb, (p0[0], p0[1], z2 + r0 + p0[2]), (p1[0], p1[1], z2 + r0 + p1[2]), r0, 0.016, segs=5, mat=mats[(i + 1) % 4],
            phase=rng.uniform(0, 1))
    q = Vector(ups[2][0]) + (Vector(ups[2][1]) - Vector(ups[2][0])) * 0.7 + Vector((0, 0, z2 + r0))
    rod(mb, q, q + Vector((-0.13, -0.06, 0.09)), 0.012, 0.007, segs=4, mat=mats[3])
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
    """Lose Lesesteine: ein grosser, vier kleinere, alle liegen am Boden."""
    rng = random.Random(seed); mb = MeshBuilder()
    for i, (x, y, r, sz) in enumerate(((0.0, 0.03, 0.15, 0.8), (0.17, -0.11, 0.08, 0.75), (-0.16, -0.09, 0.09, 0.7),
                                       (-0.07, 0.18, 0.075, 0.7), (0.15, 0.14, 0.06, 0.8))):
        lump(mb, r, (1.1, 0.9, sz), (x, y, 0), "PAL_RockDark" if i in (1, 3) else "PAL_Rock", rng, jitter=0.2,
             yaw=rng.uniform(0, 180), ground=0.0)
    return mb.build_object(name)

def scrap_pile(name="SM_Res_ScrapPile"):
    """Schrotthaufen, von vorn (-Y) gelesen: hinten ein Wellblech als Rueckwand, davor das liegende Fass mit zwei
    Reifen (links frei sichtbar), rechts vorn lehnt ein Rad am Fass, davor links eine Buechse, rechts ein Rohr mit Bogen."""
    mb = MeshBuilder(); ox = -0.04
    r = 0.14; hoop = 0.008; drum_x = ox - 0.105
    Md = _mat4((drum_x, 0, 0), _rot("Y", 90))
    lo, hi = lathe(mb, [(r, -0.20), (r, 0.20)], 8, "PAL_MetalRust", Md, ground=hoop, phase=TAU / 16)
    zc = (lo + hi) / 2; rf = (hi - lo) / 2 + hoop   # Auflage fuer Blech und Rad = Reifen (Radius ueber die Flaechen)
    for hz in (-0.12, 0.12):                          # Fassreifen, stehen 8 mm vor und tragen das Fass am Boden
        lathe(mb, [(r + hoop / math.cos(TAU / 16), hz - 0.012), (r + hoop / math.cos(TAU / 16), hz + 0.012)], 8, "PAL_MetalDark",
              Matrix.Translation(Vector((0, 0, zc))) @ Md, phase=TAU / 16)
    # Wellblech: Zickzack-Querschnitt, lehnt mit 58 Grad hinten (+Y) an den Fassreifen und ueberragt das Fass
    a = math.radians(58); amp = 0.012; t = 0.006; w = 0.50; h = 0.40; nz = 6
    up = [(-w / 2 + w * i / nz, (amp if i % 2 else -amp)) for i in range(nz + 1)]
    sec = [(x, y - t / 2) for x, y in up] + [(x, y + t / 2) for x, y in reversed(up)]
    yb = (rf + amp + t / 2 + zc * math.cos(a)) / math.sin(a)
    u = Vector((0, -math.cos(a), math.sin(a))); x_ax = Vector((1, 0, 0)); nrm = u.cross(x_ax)
    R = Matrix((x_ax, nrm, u)).transposed()
    c = Vector((ox - 0.07, yb, 0)) + u * (h / 2)
    prism(mb, sec, h, "PAL_MetalGrey", _mat4(c, R), ground=0.0)
    # Rad: Reifen, Felge, Nabe; lehnt mit 65 Grad vorn (-Y) am rechten Fassreifen, Felge zeigt zum Betrachter
    b = math.radians(65); R_w = 0.17; wt = 0.06
    yb2 = -(rf + wt / 2 + 0.006 + zc * math.cos(b)) / math.sin(b)   # Felge steht 6 mm vor
    u2 = Vector((0, math.cos(b), math.sin(b))); n2 = Vector((0, -math.sin(b), math.cos(b)))   # Achse zeigt vom Fass weg
    cw = Vector((ox + 0.14, yb2, 0)) + u2 * R_w
    Mw = _mat4(cw, n2.to_track_quat("Z", "Y").to_matrix())
    Mw = Matrix.Translation(Vector((0, 0, (wt / 2) * math.cos(b) - 0.004))) @ Mw   # Reifenkante steht am Boden
    lathe(mb, [(R_w, -wt / 2), (R_w, wt / 2)], 10, "PAL_MetalDark", Mw)
    lathe(mb, [(0.105, -wt / 2 - 0.006), (0.105, wt / 2 + 0.006)], 10, "PAL_MetalRust", Mw)
    lathe(mb, [(0.03, -wt / 2 - 0.02), (0.03, wt / 2 + 0.02)], 6, "PAL_MetalDark", Mw)
    # Rohr mit Bogen rechts, liegt am Boden
    px = ox + 0.38
    rod(mb, (px + 0.0, -0.29, 0.03), (px - 0.01, 0.28, 0.03), 0.03, segs=6, mat="PAL_MetalGrey", ground=0.0)
    rod(mb, (px - 0.01, 0.265, 0.01), (px - 0.01, 0.265, 0.17), 0.03, segs=6, mat="PAL_MetalGrey")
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

def berry_bush(name="SM_Res_BerryBush", seed=61, berries=20):
    """Beerenstrauch: fuenf facettierte Laubmassen, rote Beeren sitzen auf den Flaechen (halb eingebettet)."""
    rng = random.Random(seed); mb = MeshBuilder()
    parts = [((0.0, 0.05), 0.33, (1.1, 1.0, 1.3), "PAL_Leaf"), ((0.27, 0.12), 0.24, (1.0, 1.0, 1.0), "PAL_LeafBirch"),
             ((-0.26, 0.10), 0.25, (1.0, 1.0, 1.1), "PAL_PinNeedleLite"), ((0.10, -0.24), 0.22, (1.1, 0.9, 0.95), "PAL_LeafBirch"),
             ((-0.16, -0.20), 0.19, (1.0, 1.0, 0.9), "PAL_Leaf")]
    cand = []
    for pi, ((x, y), r, sc, mat) in enumerate(parts):
        for c, n in lump(mb, r, sc, (x, y, 0), mat, rng, jitter=0.14, yaw=rng.uniform(0, 90), ground=0.0):
            cand.append((pi, c, n))
    def inside_other(pi, p):
        for qi, ((x, y), r, sc, _) in enumerate(parts):
            if qi == pi: continue
            zc = 0.55 * r * sc[2]
            d = Vector(((p.x - x) / (r * sc[0]), (p.y - y) / (r * sc[1]), (p.z - zc) / (r * sc[2])))
            if d.length < 1.03: return True
        return False
    ok = [(c, n) for pi, c, n in cand if n.z > -0.3 and c.z > 0.08 and not inside_other(pi, c)]
    rng.shuffle(ok); placed = []
    for c, n in ok:
        if len(placed) >= berries: break
        if any((c - q).length < 0.10 for q in placed): continue
        placed.append(c); octa(mb, 0.038, c + n * 0.012, "PAL_SignalRed")
    return mb.build_object(name)

def mushroom_spot(name="SM_Res_MushroomSpot", seed=71):
    """Pilzstelle: morsches Stammstueck, davor fuenf Pilze (heller Stiel, rotbrauner Hut) in verschiedenen Groessen."""
    rng = random.Random(seed); mb = MeshBuilder()
    rod(mb, (-0.19, 0.09, 0.06), (0.18, 0.12, 0.06), 0.058, 0.05, segs=6, mat="PAL_Bark", ground=0.0, jitter=0.06, rng=rng)
    for x, y, h, rc in ((-0.10, -0.05, 0.11, 0.05), (-0.01, -0.12, 0.075, 0.036), (0.09, -0.04, 0.14, 0.06),
                        (0.15, -0.13, 0.06, 0.03), (-0.15, -0.14, 0.05, 0.028)):
        rs = rc * 0.36
        M = _mat4((x, y, -0.004), _rot("Z", rng.uniform(0, 360)) @ _rot("X", rng.uniform(3, 10)))
        lathe(mb, [(rs * 1.25, 0.0), (rs, h * 0.78)], 5, "PAL_CrateStencil", M)
        lathe(mb, [(rc, h * 0.72), (rc * 0.82, h * 0.72 + rc * 0.42), (rc * 0.28, h * 0.72 + rc * 0.72)], 6, "PAL_MushroomCap", M)
    return mb.build_object(name)

ALL = [oil_lantern, field_cot, field_radio, campfire, log_seat, branch_pile, lumber_stack, loose_stones, scrap_pile,
       junk_crate, berry_bush, mushroom_spot]
