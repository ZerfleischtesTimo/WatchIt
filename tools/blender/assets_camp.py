"""Lager-Requisiten und Sammelstellen (ersetzen die farbigen Platzhalter-Quader im Spiel).
Jede Funktion gibt ein Objekt zurueck. Konventionen wie stylekit: Meter, Z-up, Front -Y, Pivot Boden-Mitte
(Ausnahme SM_Prop_OilLantern: Pivot = Aufhaengepunkt oben Mitte). Nur Palettenmaterial PAL_*.
Gebautes ist kantig (Bretter, Latten, Blech als einzelne Teile), Gedrehtes, Stoff und Seil sind glatt (cozykit), Stein ist gebrochen, Laub sind
Zweig-Karten. Die Bausteine oben (lathe, rod, prism, gbox, lump, octa, limb) nutzen auch andere Dateien: Signaturen nicht aendern.
Aufruf ueber tools/blender/export_camp.py oder export_cozy.py."""
import math, random
import bmesh
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_stone import chip_stone, moss_pad, fit_size, ROCK_MATS
import cozykit as K
from cozykit import V, UP, polar, rx, ry, rz, at, plank, bit, stud, tube, turn, cyl, sheet, slab, spline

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
FRESH, DARK, OLD, RED = "PAL_WoodFresh", "PAL_WoodDark", "PAL_WoodWeathered", "PAL_WoodRed"
IRON, GREY, BRASS = "PAL_MetalDark", "PAL_MetalGrey", "PAL_Brass"

def oil_lantern(name="SM_Prop_OilLantern"):
    """Petrollampe (Sturmlaterne) zum Aufhaengen. Pivot = Scheitel des Drahtbuegels (z=0), Lampe haengt nach unten bis -0.32.
    Glaskoerper = eigenes Material PAL_Glass (das Spiel ersetzt ihn nachts durch Leuchtmaterial und sucht diesen Namen, nicht aendern)."""
    mb = MeshBuilder(); K.lantern(mb, -.32, 1.0, None, True, False, "PAL_EnamelRed", BRASS, .32, 18)
    return mb.build_object(name)

def field_cot(name="SM_Prop_FieldCot"):
    """Feldbett: Holzgestell mit drei Kreuzbein-Paaren, gespanntes Segeltuch (haengt durch, ist um die Holme genaeht), Kissen mit Karostoff, aufgeschlagener
    Schlafsack mit hellem Futter und Steppnaehten, zusammengerollte Decke am Fussende, daneben Stiefelsocken und ein Buch. 0.8 x 2.0 m, Laenge entlang Y
    (wie der Quader des Spiels), Kopf bei +Y. Pivot Boden-Mitte."""
    mb = MeshBuilder(); rng = random.Random(4); zt = .385; xr = .345; ztop = zt - .045
    for s in (-1, 1): mb.box((.045, 1.96, .045), loc=(s * xr, 0, zt - .0225), mat=FRESH, bevel=.006); [bit(mb, (.050, .030, .050), (s * xr, q * .975, zt - .0225), IRON) for q in (-1, 1)]
    for q in (-1, 1): plank(mb, (.72, .035, .045), (0, q * .955, zt - .025), FRESH)
    a = .030
    for yc in (-.76, 0, .76):
        for k, (xf, xt) in enumerate(((-.345, .315), (.345, -.315))):
            sec = [(xf - a, 0), (xf + a, 0), (xt + a, ztop), (xt - a, ztop)]; slab(mb, sec, .034, DARK, at((0, yc + (k - .5) * .037 + .017, 0), rx(90)), .003)
        stud(mb, (0, yc - .0365, ztop * .5), (0, -1, 0), .014, .006, GREY, 8); stud(mb, (0, yc + .0365, ztop * .5), (0, 1, 0), .014, .006, GREY, 8)
    def tuch(u, v):                                                                                              # Segeltuch, um die Holme geschlagen
        x = [-.372, -.374, -.340, -.18, 0, .18, .340, .374, .372][int(round(u * 8))]; y = -.93 + 1.86 * v; z = [zt - .050, zt - .012, zt + .008, zt - .008, zt - .016, zt - .008, zt + .008, zt - .012, zt - .050][int(round(u * 8))]
        return x, y, z + .004 * math.sin(v * 19) * (1 - abs(2 * u - 1))
    sheet(mb, tuch, 8, 12, .008, "PAL_Canvas", lambda i, j: "PAL_CanvasGreen" if j in (0, 11) else None)
    for s in (-1, 1):
        for k in range(7): y = -.78 + k * .26; stud(mb, (s * .377, y, zt - .034), (s, 0, 0), .008, .003, BRASS)
    z0 = zt + .004                                                                                               # Schlafsack: Wulst mit Quernaehten, oben links aufgeschlagen
    def bag(u, v):
        e = 2 * u - 1; y = -.90 + 1.36 * v; w = .325 - .05 * max(0, 1 - v * 3); q = .5 + .5 * abs(math.sin(v * math.pi * 9)) ** .5; hh = (.052 + .030 * q) * (1 - abs(e) ** 4) ** .5 * (1 - max(0, 1 - v * 9) ** 2 * .6)
        return e * w, y, z0 - .010 * (1 - e * e) + hh + .012 * K.wrinkle(e, y, 2, 3) * (1 - abs(e))
    sheet(mb, bag, 10, 27, .016, "PAL_WoolGreen", lambda i, j: "PAL_WoolOchre" if i == 7 else None)
    def flap(u, v): e = 2 * u - 1; p = V(bag(u, .82 + .17 * v)); y = p.y + .02 * e; return p.x * 1.03, y, p.z + .022 + .012 * math.sin(math.pi * v) + .006 * math.sin(u * 9)
    sheet(mb, flap, 10, 4, .016, "PAL_WoolRed", lambda i, j: "PAL_WoolCream" if j == 2 or i % 3 == 1 else None)
    K.cushion(mb, .50, .30, .13, "PAL_WoolCream", at((.01, .71, z0 + .050), rz(3) @ rx(4)), 10, 7, dent=.03, stripe=lambda i, j: "PAL_WoolBlue" if i in (2, 7) else None, piping="PAL_WoolBlue")
    yb = -.80; r = .070; M = at((0, yb, z0 + .072 + r), ry(90))                                                    # Deckenrolle mit Riemen
    pts = [((.012 + .0072 * k * .5) * math.cos(k * .62), (.012 + .0072 * k * .5) * math.sin(k * .62)) for k in range(17)]
    turn(mb, [(r * .93, -.265), (r, -.255), (r, -.20, "PAL_WoolCream"), (r, -.16, "PAL_WoolRed"), (r, .16, "PAL_WoolCream"), (r, .20, "PAL_WoolRed"), (r, .255), (r * .93, .265)], "PAL_WoolRed", M, 16, wob=.03, rng=rng)
    for q in (-1, 1): tube(mb, [M @ V((x, y, q * .267)) for x, y in pts], .0045, "PAL_WoolCream", 4)
    for x in (-.10, .10): K.ring(mb, [(r + .001, -.011), (r + .006, -.011), (r + .006, .011), (r + .001, .011)], "PAL_Leather", M @ at((0, 0, x)), 16); bit(mb, (.026, .006, .022), (x, yb - r - .006, z0 + .072 + r), BRASS)
    K.book(mb, (.22, .28, z0 + .098), (.12, .17, .022), "PAL_Leather", rz(24))
    ob = mb.build_object(name); return fit_size(ob, .80, 2.0, max(v.co.z for v in ob.data.vertices))

def field_radio(name="SM_Prop_FieldRadio"):
    """Feldfunkgeraet auf Holztischchen: Kasten mit leuchtender Skala, Instrument, Lautsprecher, Knoepfen, Tragbuegel, Handhoerer mit Spiralkabel in der
    Gabel, Stabantenne mit Wimpel; unten Batteriekasten, Seilrolle und Funkbuch, vorn eine Tasse. Front -Y. Pivot Boden-Mitte."""
    import assets_furn as F
    mb = MeshBuilder(); rng = random.Random(14); th = .56; w, d = .54, .42
    for sx in (-1, 1):
        for sy in (-1, 1): mb.beam((sx * (w / 2 - .030), sy * (d / 2 - .030), 0), (sx * (w / 2 - .045), sy * (d / 2 - .045), th - .022), .038, .038, mat=DARK, bevel=.004, up=(0, 1, 0))
        bit(mb, (.018, d - .12, .055), (sx * (w / 2 - .045), 0, th - .050), DARK); bit(mb, (.020, d - .10, .028), (sx * (w / 2 - .034), 0, .13), DARK)
    for sy in (-1, 1): bit(mb, (w - .12, .018, .055), (0, sy * (d / 2 - .045), th - .050), DARK)
    F.top_boards(mb, w, d, th, .022, 4, rng, ends=False); [plank(mb, (w - .06, .082, .014), (0, y, .151), OLD, rng) for y in (-.13, -.043, .044, .131)]
    X, Y, W, D, H = -.03, .035, .36, .21, .25; z = th + .010; f = Y - D / 2 - .010
    mb.box((W, D, H), loc=(X, Y, z + H / 2), mat="PAL_RadioBody", bevel=.008); mb.box((W + .012, .012, H + .006), loc=(X, Y - D / 2 - .002, z + H / 2), mat=GREY, bevel=.004); bit(mb, (W - .010, .005, H - .018), (X, f + .001, z + H / 2), "PAL_RadioBody")
    for sx in (-1, 1): [turn(mb, [(.012, -.011), (.014, -.008), (.013, .001)], "PAL_Rubber", at((X + sx * .15, Y + q * .07, z)), 10) for q in (-1, 1)]; K.handle(mb, (X + sx * .168, f - .002, z + .06), (X + sx * .168, f - .002, z + .19), (0, -.024, 0), .004, GREY)
    bit(mb, (.186, .004, .056), (X - .048, f - .002, z + .196), IRON); bit(mb, (.176, .004, .046), (X - .048, f - .0035, z + .196), "PAL_LampWarm"); [bit(mb, (.0015, .001, .016 if k % 4 == 0 else .009), (X - .128 + k * .0133, f - .006, z + .206), IRON) for k in range(13)]; bit(mb, (.0026, .0014, .042), (X - .020, f - .0065, z + .196), "PAL_SignalRed")
    F._dial(mb, (X + .105, f, z + .196), .027, "PAL_Paper", 20); M = at((X - .095, f, z + .085), rx(90)); turn(mb, [(.055, 0), (.057, .004), (.049, .007), (.047, .003), (0, .003)], GREY, M, 20); [K.bit_m(mb, (2 * math.sqrt(.046 ** 2 - y * y), .005, .004), M @ at((0, y, .004)), IRON) for y in (-.033, -.022, -.011, 0, .011, .022, .033)]
    M = at((X + .012, f, z + .090), rx(90)); turn(mb, [(.034, 0), (.034, .003), (.027, .004), (.025, .020), (.022, .023), (0, .023)], IRON, M, 18); turn(mb, [(.004, 0), (.004, .010), (.0055, .013), (0, .015)], BRASS, M @ at((.014, .008, .022)), 8)
    for x, zz in ((.080, .112), (.130, .112), (.080, .062), (.130, .062)): F._knob(mb, (X + x, f, z + zz), .0135)
    turn(mb, [(.007, 0), (.007, .004), (.005, .008), (0, .009)], "PAL_SignalRed", at((X + .058, f, z + .150), rx(90)), 10); K.handle(mb, (X - .08, Y + .02, z + H), (X + .08, Y + .02, z + H), (0, 0, .030), .006, "PAL_Leather", False)
    hx = X + W / 2; [tube(mb, [(hx, Y + q, z + .150), (hx + .030, Y + q, z + .150), (hx + .040, Y + q, z + .170)], .004, GREY, 6) for q in (-.024, .024)]                # Handhoerer in der Gabel
    tube(mb, spline([(hx + .020, Y, z + .035), (hx + .034, Y, z + .075), (hx + .036, Y, z + .125), (hx + .034, Y, z + .180), (hx + .020, Y, z + .215)], 2), .0125, IRON, 9, side=(0, 1, 0))
    for q in (.030, .222): turn(mb, [(.021, 0), (.026, .004), (.026, .016), (.020, .021), (0, .021)], IRON, at((hx + .036, Y, z + q), ry(-90)), 14)
    c = [(hx + .030 + .010 * math.cos(k * 1.05), Y - .012 + .010 * math.sin(k * 1.05) - k * .0012, z + .022 - .012 * math.sin(math.pi * k / 40) + .0) for k in range(8)]; tube(mb, c + [V((hx + .004 - .001 * k, Y - .110 - .004 * k, th + .012 + .006 * math.sin(k * 1.6))) for k in range(6)] + [(X + .150, f - .010, z + .024), (X + .150, f, z + .026)], .0032, "PAL_Coffee", 5)
    ax, ay = X - .13, Y + .06; turn(mb, [(.017, 0), (.018, .008), (.009, .014), (.009, .030), (.005, .034)], BRASS, at((ax, ay, z + H)), 12)
    zz = z + H + .03; [tube(mb, [(ax - .02 * a, ay, zz + a * .44), (ax - .02 * e, ay, zz + e * .44)], r, GREY, 6) for a, e, r in ((0, .36, .0042), (.34, .70, .0032), (.68, 1, .0022))]; K.ball(mb, (ax - .02, ay, zz + .443), .006, "PAL_SignalRed", 8, 5)
    sheet(mb, lambda u, v: (ax - .018 + .115 * u, ay + .008 * math.sin(u * 5), zz + .40 - .035 * v * (1 - u) - .0175 * u - .006 * u * u), 5, 2, .0016, "PAL_WoolRed")
    b = .160; mb.box((.21, .15, .14), loc=(-.10, .02, b + .070), mat=IRON, bevel=.007); bit(mb, (.216, .156, .013), (-.10, .02, b + .120), "PAL_SignalRed"); [turn(mb, [(.010, 0), (.010, .009), (.005, .011), (.005, .019), (0, .020)], c, at((-.10 + s * .06, .02, b + .14)), 10) for s, c in ((-1, "PAL_Copper"), (1, GREY))]
    for s, c in ((-1, "PAL_SignalRed"), (1, "PAL_EnamelBlue")): tube(mb, spline([(-.10 + s * .06, .02, b + .157), (-.10 + s * .07, .06, b + .19), (-.13 + s * .03, .19, b + .21), (-.12 + s * .02, .222, .45), (-.10 + s * .02, .216, th + .035), (-.09 + s * .02, Y + D / 2, th + .06)], 3), .004, c, 5)
    K.coil(mb, (.125, .0, b), .070, .008, 4, rng=rng); K.mug(mb, (.215, -.135, th), "PAL_Enamel", "PAL_EnamelBlue", -30, .032, .066); K.book(mb, (-.15, -.150, th), (.13, .085, .014), "PAL_WoolRed", rz(6)); K.pencil(mb, (-.14, -.150, th + .014), 14, .12)
    return mb.build_object(name)

def campfire(name="SM_Prop_Campfire", seed=21):
    """Feuerstelle ohne Flamme (die setzt das Spiel): Ring aus elf kantigen Bruchsteinen (innen verrusst), dazwischen kleine Keile, Aschebett mit Kohle, Scheite
    und Rundhoelzer sternfoermig (innen verkohlt), Spaene, ein frisches Scheit; auf einem flachen Stein eine Emailletasse. Pivot = Feuermitte."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 11; stone = ("PAL_RockDark", "PAL_Rock", "PAL_Rock"); flat = 8
    for i in range(n):
        a = TAU * i / n + rng.uniform(-.04, .04)
        if i == flat: chip_stone(mb, rng, polar(a, .440)[:2], (.235, .190, .100), cuts=4, yaw=a + math.pi / 2, mats=stone, keep=(.8, .95), dark=.3, flat_top=True); cup = polar(a, .440, .100)
        else: chip_stone(mb, rng, polar(a, .440)[:2], (rng.uniform(.205, .255), rng.uniform(.165, .205), rng.uniform(.115, .19)), cuts=7, yaw=a + math.pi / 2 + rng.uniform(-.25, .25), lean=(rng.uniform(-.12, .12), rng.uniform(-.08, .08)), mats=stone, keep=(.68, .92), dark=.35)
        b = a + TAU / n / 2; chip_stone(mb, rng, polar(b, .500)[:2], (.085, .070, rng.uniform(.04, .065)), cuts=4, mats=stone, dark=.4)
    K.mug(mb, cup, "PAL_Enamel", "PAL_EnamelBlue", 200, .034, .070)
    turn(mb, [(.365, 0), (.345, .012), (.27, .026), (.16, .040), (0, .046)], "PAL_Ash", None, 22, sharp=None, wob=.05, rng=rng)
    for k in range(16): a = 2.4 * k; r = .05 + .017 * k; chip_stone(mb, rng, polar(a, r)[:2], (rng.uniform(.030, .055), rng.uniform(.022, .038), rng.uniform(.024, .036)), cuts=2, mats=("PAL_WoodCharred",) * 3, dark=.2, ground=.046 - .10 * r - .004)
    for k, deg in enumerate((20, 92, 165, 238, 310)):                                                           # Scheite: aussen Rinde, innen verkohlt und duenn gebrannt
        a = math.radians(deg + rng.uniform(-7, 7)); d = polar(a); r0 = rng.uniform(.030, .042); z = .046 + r0; lift = .012 * (k % 2)
        tube(mb, [d * .325 + UP * z, d * .25 + UP * (z + .004), d * .165 + UP * (z + .010 + lift)], [r0, r0 * 1.02, r0 * .96], "PAL_Bark" if k != 2 else "PAL_BirchBark", 10, cap="PAL_WoodEnd")
        tube(mb, [d * .170 + UP * (z + .010 + lift), d * .125 + UP * (z + .012 + lift), d * .08 + UP * (z + .014 + lift), d * .035 + UP * (z + .014 + lift)], [r0 * .97, r0 * .86, r0 * .70, r0 * .38], "PAL_WoodCharred", 9)
    K.split(mb, (.045, -.030, .118), .34, .062, rz(76) @ ry(-4) @ rx(150), rng); K.split(mb, (-.075, .06, .110), .27, .050, rz(-22) @ ry(5) @ rx(30), rng)
    for k in range(7): a = .9 * k + .3; p = polar(a, .20 + .02 * (k % 3), .045); mb.beam(p, p + polar(a + 2.1 + .3 * k, .09, .012), .007, .005, mat=(FRESH, OLD)[k % 2], bevel=0)
    return fit_size(mb.build_object(name), 1.07, 1.04, .19)

def log_seat(name="SM_Prop_LogSeat", seed=8):
    """Stammabschnitt als Sitz: Rinde mit Wurzelanlauf, Jahrringe, Keilkerbe und Aststummel, Moos und kleine Baumpilze am Fuss, Farn dahinter; auf der
    Saegeflaeche ein gewobenes Kissen. Sitzhoehe 0.45 m (Oberkante Kissen)."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 20
    prof = [(.232, 0), (.212, .045), (.198, .11), (.191, .22), (.188, .33), (.190, .405), (.183, .420)]; mi = mb._mat_index("PAL_Bark"); me_ = mb._mat_index("PAL_WoodEnd"); ph = [rng.uniform(-1, 1) for _ in range(n)]
    def pt(k, r, z): a = TAU * k / n; root = max(0, math.cos(a * 5 + .6)) ** 2 * .038 * max(0, 1 - z / .17) ** 1.5; return polar(a, r + root + ph[k] * .0055 + .006 * math.sin(3 * a + 1), z)
    for part, end in ((prof[:4], False), (prof[3:], True)):                                                     # zwei Mantelstuecke (Rinde laeuft senkrecht), Stoss unter dem Seil
        tb = bmesh.new(); R = [[tb.verts.new(pt(k, r, z)) for k in range(n)] for r, z in part]
        for a, b in zip(R, R[1:]):
            for k in range(n): f = tb.faces.new((a[k], a[(k + 1) % n], b[(k + 1) % n], b[k])); f.smooth = True; f.material_index = mi
        tb.faces.new(R[0][::-1]).material_index = mi; tb.faces.new(R[-1]).material_index = me_ if end else mi; K.emit(mb, tb)
    for q in range(2): tube(mb, [pt(k, .199, .212 + .017 * q + .003 * math.sin(k)) for k in range(n)], .0095, "PAL_Rope", 7, closed=True)
    K.ball(mb, (-.02, -.206, .222), .019, "PAL_Rope", 8, 5); [tube(mb, spline([(-.02, -.208, .222), (-.02 + q * .035, -.222, .19), (-.02 + q * .042, -.215, .125)], 2), [.0085, .009, .009, .009, .011], "PAL_Rope", 6) for q in (-1, 1)]
    turn(mb, [(.166, .414), (.166, .4245)], "PAL_WoodEnd", None, 20, wob=.02, rng=rng)
    tube(mb, [(.155, .05, .25), (.205, .068, .275), (.246, .083, .315)], [.034, .029, .026], "PAL_Bark", 9, cap="PAL_WoodEnd")
    K.cushion(mb, .285, .275, .050, "PAL_WoolRed", at((.004, -.004, .4245), rz(14)), 9, 9, dent=.008, stripe=lambda i, j: "PAL_WoolCream" if i == 4 and j == 4 else "PAL_WoolOchre" if i == 4 or j == 4 else None, piping="PAL_WoolOchre")
    for a, z, r in ((3.6, .16, .036), (3.85, .115, .030), (3.35, .105, .026), (3.68, .215, .024)):                    # Baumpilze
        M = at(polar(a, .188 + (.012 if z < .12 else 0), z), rz(math.degrees(a)) @ ry(6)); turn(mb, [(0, -.012), (r * .7, -.006), (r, .0), (r * .92, .006, "PAL_Crust"), (r * .5, .012), (0, .013)], "PAL_WoolCream", M, 11, sharp=60)
    for a, z in ((.85, .06), (1.05, .02), (1.35, .05), (5.1, .02), (5.3, .07), (3.0, .02)): K.moss(mb, rng, polar(a, .232 - z * .25, z), rng.uniform(.030, .046), .7)
    for k in range(6): a = 1.7 + .32 * k; d = polar(a); c = d * .205; mb.strip([c, c + d * .035 + UP * .10, c + d * .075 + UP * .135, c + d * .115 + UP * .11], (-d.y, d.x, 0), .075, k % 4, "PAL_FernFrond", (.45, 1.15), (d + UP).normalized(), fold=.12)
    for k in range(5): a = 4.3 + .35 * k; d = polar(a); c = d * .215; mb.strip([c, c + d * .02 + UP * .06, c + d * .05 + UP * .105], (-d.y, d.x, 0), .075, k % 4, "PAL_GrassBlades", (.5, 1.1), (d + UP).normalized())
    return mb.build_object(name)

# --- Sammelstellen --------------------------------------------------------------------------------------------
def _bough(mb, rng, p, d, L, w=.10, mat="PAL_FirBough", col=(.6, 1.1)):
    """Ein gruener Zweig: Stiel aus dem Haufen heraus, daran der Kartenstreifen, von p in Richtung d."""
    p, d = V(p), V(d).normalized(); s = V((-d.y, d.x, 0)); s = s.normalized() if s.length > .01 else V((1, 0, 0)); tube(mb, [p - d * .11 - UP * .03, p, p + d * L * .55 + UP * L * .05], [.0055, .0045, .0018], "PAL_Bark", 5)
    mb.strip([p, p + d * L * .5 + UP * L * .06, p + d * L - UP * L * .06], s, w, rng.randrange(4), mat, col, (d * .4 + UP).normalized(), fold=.08)

def branch_pile(name="SM_Res_BranchPile", seed=31):
    """Asthaufen: krumme Aeste in drei Lagen kreuz und quer, dicke Enden gesaegt oder abgebrochen, Birke dazwischen, feine Seitenzweige, noch gruene Tannenzweige
    und duerres Laub, Zapfen und Rindenstuecke am Boden."""
    rng = random.Random(seed); mb = MeshBuilder(); mats = ("PAL_Bark", OLD, "PAL_Bark", "PAL_BirchBark", DARK)
    def ast(a, b, r, m, k, twigs=2):
        a, b = V(a), V(b); d = b - a; s = V((-d.y, d.x, 0)).normalized(); w = rng.uniform(.012, .030) * rng.choice((-1, 1)); P = [a, a + d * .3 + s * w, a + d * .62 - s * w * .6 + UP * .006, b]; P = spline(P, 2)
        tube(mb, P, [r * (1 - .60 * i / (len(P) - 1)) * (1 + .10 * math.sin(i * 2.3 + k)) for i in range(len(P))], m, 8, cap="PAL_WoodEnd")
        for q in range(twigs):
            t = .42 + .26 * q; c = a + d * t + s * (w * .4); o = (s * rng.choice((-1, 1)) + d.normalized() * .9 + UP * rng.uniform(.15, .55)).normalized(); L = rng.uniform(.09, .16)
            tube(mb, [c, c + o * L * .5 + UP * .006, c + o * L + UP * rng.uniform(0, .03)], [r * .42, r * .30, r * .10], m, 5); tube(mb, [c + o * L * .5 + UP * .006, c + o * L * .75 + s * .03 + UP * .02], [r * .24, r * .06], m, 4)
    for i, y in enumerate((-.235, -.145, -.055, .035, .125, .215)): f = 1 if i % 2 else -1; r = rng.uniform(.026, .034); ast((-.42 * f, y + rng.uniform(-.02, .02), r), (.40 * f, y + rng.uniform(-.05, .05), r * .5), r, mats[i % 5], i, 1)
    for i, x in enumerate((-.27, -.10, .08, .26)): f = 1 if i % 2 else -1; r = rng.uniform(.022, .028); ast((x - .06 * f, -.27 * f, .068 + r), (x + .08 * f, .28 * f, .062 + r * .6), r, mats[(i + 2) % 5], i + 7)
    for i, (a, b) in enumerate((((-.40, -.14, .125), (.34, .12, .150)), ((-.30, .20, .130), (.36, -.16, .175)), ((.30, .02, .185), (-.34, .03, .185)))): ast(a, b, .024 - .002 * i, mats[(i + 3) % 5], i + 12, 3)
    for p, d, L in (((-.30, -.05, .16), (-1, -.35, .15), .17), ((-.26, .05, .20), (-.7, .8, .3), .18), ((.24, .06, .19), (1, .5, .2), .17), ((.22, -.10, .17), (.8, -.8, .15), .19), ((.0, -.20, .13), (.1, -1, .0), .16), ((-.05, .10, .19), (.3, 1, .15), .16), ((.05, -.02, .19), (.9, -.3, .25), .14)): _bough(mb, rng, p, d, L, .115)
    for k in range(8): a = 2.4 * k; _bough(mb, rng, polar(a, .19, .125 + .03 * (k % 2)), polar(a, 1, .10), .11, .085, "PAL_LeafAutumn", (.7, 1.1))
    import assets_furn as F
    F.pine_cone(mb, None, .9, at((-.10, -.315, .022), rz(20) @ rx(88)), RED); F.pine_cone(mb, None, .8, at((.30, -.27, .020), rz(-50) @ rx(88)), DARK)
    for x, y, a in ((.12, -.30, 20), (-.33, -.27, 70), (.40, .12, 110)): sheet(mb, lambda u, v: at((x, y, .006), rz(a)) @ V(((u - .5) * .09, (v - .5) * .045, .016 * (2 * v - 1) ** 2)), 2, 4, .005, "PAL_Bark")
    return fit_size(mb.build_object(name), .90, .66, .30)

def lumber_stack(name="SM_Res_LumberStack", seed=41):
    """Bretterstapel auf Lagerhoelzern: Lagen mit Stapelleisten, frische und graue Bretter verschieden lang, rot markierte Stirnseiten, zwei Zurrgurte aus Seil,
    obenauf ein schraeges Brett mit Zollstock, Zimmermannsbleistift und Spaenen; vorn zwei angelehnte Latten."""
    rng = random.Random(seed); mb = MeshBuilder(); z = .075; t = .026
    for sx in (-1, 0, 1): mb.box((.075, .60, .075), loc=(sx * .42, 0, .0375), mat=DARK, bevel=.006)
    for layer in range(8):
        if layer in (3, 6): [plank(mb, (.030, .58, .018), (sx * .42, 0, z + .009), OLD, rng) for sx in (-1, 0, 1)]; z += .018
        for k, y in enumerate((-.216, -.072, .072, .216)):
            if layer == 7 and k == 0: continue
            L = rng.uniform(1.10, 1.185); dx = rng.uniform(-1, 1) * (1.2 - L) / 2; m = OLD if (layer * 3 + k) % 5 == 1 else RED if (layer * 5 + k) % 11 == 4 else FRESH; mb.box((L, .136, t - .001), loc=(dx, y + rng.uniform(-.003, .003), z + t / 2), mat=m, bevel=.003, rot=rz(rng.uniform(-.35, .35)))
            for s in (-1, 1): bit(mb, (.0015, .130, t - .007), (dx + s * (L / 2 + .0004), y, z + t / 2), "PAL_WoodEnd" if (layer + k + s) % 4 else "PAL_SignalRed", rz(0))
        z += t
    for x in (-.27, .29):                                                                                       # Seile um den Stapel, vorn verknotet
        P = [(x, -.294, .080), (x, -.297, z - .05), (x, -.284, z + .004 - t), (x, -.13, z + .006), (x + .01, .10, z + .007), (x, .284, z + .004), (x, .297, z - .03), (x, .294, .080)]; tube(mb, P, .009, "PAL_Rope", 7)
        K.ball(mb, (x, -.302, .22), .020, "PAL_Rope", 8, 5); [tube(mb, spline([(x, -.306, .22), (x + s * .03, -.318, .20), (x + s * .035, -.312, .13)], 2), [.008, .0085, .0085, .009, .010], "PAL_Rope", 6) for s in (-1, 1)]
    mb.box((1.02, .145, t), loc=(.03, .02, z + .016 + t / 2), mat=FRESH, bevel=.003, rot=rz(12) @ ry(.6)); zt = z + .016 + t + .006
    a = V((-.10, -.03, zt)); Z = [(0, 0), (.16, .03), (.02, .075), (.19, .10)]                                        # Zollstock
    for k, ((x0, y0), (x1, y1)) in enumerate(zip(Z, Z[1:])): mb.beam(a + V((x0, y0 - .05, .001 * k)), a + V((x1, y1 - .05, .001 * k)), .015, .0035, mat="PAL_FlowerYellow", bevel=0); stud(mb, a + V((x1, y1 - .05, .002 + .001 * k)), (0, 0, 1), .005, .002, BRASS)
    K.pencil(mb, (.22, .10, zt), 40, .15, "PAL_SignalRed", .0045)
    for k in range(7): c = V((-.34 + .03 * k, -.10 - .012 * (k % 3), z + .012)); tube(mb, [c + V((.010 * math.cos(q * 1.1) + .004 * q, .003 * q, .010 * math.sin(q * 1.1))) for q in range(7)], .0032, "PAL_WoodEnd", 4, flat=.3, side=(0, 1, 0))
    return mb.build_object(name)

def loose_stones(name="SM_Res_LooseStones", seed=51):
    """Lose Lesesteine: gespaltener grosser Bruchstein mit Moos, darum mittlere und kleine kantige Steine, Kiesel, Grasbueschel und ein paar Bluemchen."""
    rng = random.Random(seed); mb = MeshBuilder(); jn = V((.85, .42, .30)).normalized(); jc = V((.035, .03, .08)); gap = .005
    chip_stone(mb, rng, (-.035, .035), (.21, .24, .19), cuts=10, yaw=.3, lean=(.08, -.06), world_cuts=[(jc - jn * gap, jn)], dark=.2); chip_stone(mb, rng, (.085, .02), (.16, .22, .15), cuts=9, yaw=.5, lean=(-.05, .14), world_cuts=[(jc + jn * gap, -jn)], dark=.2)
    for x, y, sz, m in ((.17, -.14, (.15, .11, .085), 0), (-.165, -.115, (.16, .12, .10), 1), (-.10, .185, (.13, .10, .075), 1), (.15, .165, (.11, .09, .07), 0), (.005, -.165, (.12, .09, .06), 0), (-.205, .055, (.08, .07, .055), 0)):
        chip_stone(mb, rng, (x, y), sz, cuts=8, lean=(rng.uniform(-.15, .15), rng.uniform(-.15, .15)), mats=("PAL_RockDark", "PAL_RockDark", "PAL_Rock") if m else ROCK_MATS, dark=.25)
    for k in range(12): a = 2.4 * k + .5; chip_stone(mb, rng, polar(a, .165 + .05 * (k % 2))[:2], (rng.uniform(.022, .045), rng.uniform(.020, .035), rng.uniform(.012, .024)), cuts=3, mats=ROCK_MATS)
    for q, r_ in (((-.075, .055, .150), .030), ((-.055, .085, .148), .024), ((-.10, -.045, .010), .035), ((.075, -.10, .008), .032), ((.02, .175, .008), .034)): K.moss(mb, rng, q, r_, .45)
    for k in range(13): a = 2.4 * k; c = polar(a, .13 + .055 * (k % 3) / 2); d = polar(a + rng.uniform(-.5, .5)); mb.strip([c, c + d * .012 + UP * .055, c + d * .045 + UP * .10], (-d.y, d.x, 0), .080, k % 4, "PAL_GrassBlades", (.45, 1.1), (d * .5 + UP).normalized())
    for x, y, h_ in ((-.13, -.19, .10), (.215, .02, .085), (-.235, -.04, .075)): tube(mb, [(x, y, 0), (x + .004, y, h_ * .6), (x + .010, y - .004, h_)], .0016, "PAL_Leaf", 4); turn(mb, [(0, .0), (.013, .003), (.014, .006), (.005, .005, "PAL_FlowerYellow"), (.004, .009), (0, .010)], "PAL_FlowerWhite", at((x + .010, y - .004, h_ - .003), rx(24)), 9)
    return fit_size(mb.build_object(name), .49, .44, .19)

def scrap_pile(name="SM_Res_ScrapPile"):
    """Schrotthaufen, von vorn (-Y) gelesen: hinten Wellblech, davor das liegende Fass mit Sicken und Resten blauer Farbe, rechts ein Speichenrad mit Reifen, links
    vorn Dosen und eine Feder, rechts ein Rohrbogen mit Flansch, dazwischen Zahnraeder, Muttern und Kabel."""
    mb = MeshBuilder(); rng = random.Random(77); r = .135; R = r + .006; cx = -.13; M = at((cx, .02, R), ry(90) @ rz(20))
    turn(mb, [(r - .014, -.196), (r - .012, -.204), (R - .001, -.204), (R - .001, -.196), (r, -.190), (r, -.078), (R, -.070), (R, -.056), (r, -.048), (r, .048, "PAL_EnamelBlue"), (R, .056), (R, .070), (r, .078), (r, .150, "PAL_MetalRust"), (r, .190), (R - .001, .196), (R - .001, .204), (r - .012, .204), (r - .014, .196), (0, .196)][::1], "PAL_MetalRust", M, 22)
    cyl(mb, M @ V((.06, .03, -.200)), M @ V((.06, .03, -.186)), .018, None, IRON, 8); cyl(mb, M @ V((-.07, -.02, .190)), M @ V((-.07, -.02, .206)), .018, None, IRON, 8)
    a = math.radians(60); u = V((0, -math.cos(a), math.sin(a))); x_ = V((1, 0, 0)); nn = u.cross(x_); w, h = .56, .46; o = V((-.13, .305, .012)); nz = 28          # Wellblech
    sheet(mb, lambda p, q: o + x_ * ((p - .5) * w) + u * (h * q - (.035 if p > .82 and q > .8 else 0)) + nn * (.011 * math.sin(p * nz / 4 * TAU) + .012 * math.sin(q * 3) * p), nz, 3, .004, GREY, lambda i, j: "PAL_MetalRust" if (j == 0 or (i in (3, 4, 5, 18, 19) and j == 1) or i > 25) else None, sharp=None)
    b = math.radians(66); Rw = .165; n2 = V((0, -math.sin(b), math.cos(b))); u2 = V((0, math.cos(b), math.sin(b))); c = V((.115, -.225, .014)) + u2 * Rw; W = at(c, n2.to_track_quat("Z", "Y").to_matrix())      # Rad
    K.ring(mb, [(.118, -.020), (.140, -.028), (.158, -.022), (.165, -.010), (.165, .010), (.158, .022), (.140, .028), (.118, .020)], "PAL_Rubber", W, 26, 50); [K.bit_m(mb, (.008, .014, .040), W @ (rz(360 * k / 20).to_4x4()) @ at((.1635, 0, 0)), "PAL_Rubber") for k in range(20)]
    K.ring(mb, [(.106, -.018), (.119, -.022), (.119, .022), (.106, .018)], GREY, W, 24); turn(mb, [(.018, -.030), (.022, -.026), (.022, .026), (.018, .030), (.008, .036), (0, .036)], "PAL_MetalRust", W, 12); [tube(mb, [W @ polar(TAU * k / 9, .018, .012 * (-1) ** k), W @ polar(TAU * k / 9 + .25, .110, 0)], .0036, GREY, 5) for k in range(9)]
    px = .335; tube(mb, spline([(px, -.27, .034), (px - .004, .02, .034), (px - .008, .18, .036), (px - .010, .245, .075), (px - .010, .255, .19)], 3), .026, "PAL_MetalRust", 12, cap="PAL_Coffee"); K.ring(mb, [(.024, -.008), (.045, -.008), (.045, .008), (.024, .008)], GREY, at((px - .010, .2555, .185)), 14); [stud(mb, V((px - .010, .2555, .193)) + polar(k * TAU / 5, .036), (0, 0, 1), .006, .005, IRON) for k in range(5)]
    def gear(M, r, n, m, t=.016):
        P = [polar(TAU * (k + f) / n, rr)[:2] for k in range(n) for f, rr in ((.0, r * .84), (.14, r), (.40, r), (.54, r * .84))]; slab(mb, P, t, m, M, .0015); turn(mb, [(r * .36, t - .002), (r * .36, t + .008), (r * .17, t + .008), (r * .17, t + .002, "PAL_Coffee"), (0, t + .002)], m, M, 12)
    gear(at((.215, .115, .0)), .078, 14, IRON); gear(at((.255, -.02, .0), rz(8)), .046, 10, BRASS, .012); gear(at((.02, .06, 2 * R - .004), rx(6) @ ry(-4)), .050, 11, "PAL_MetalRust", .012)
    K.tin(mb, (-.29, -.225, 0), .048, .115, "PAL_MetalRust", "PAL_EnamelGreen", True); M = at((-.150, -.255, .040), rz(24) @ rx(90)); turn(mb, [(.038, -.05), (.041, -.047), (.038, -.043), (.038, -.040, "PAL_EnamelRed"), (.038, .035), (.038, .043, GREY), (.041, .047), (.038, .05), (.034, .048), (.034, -.02), (0, -.02)], GREY, M, 14)
    tube(mb, [V((-.365, -.08, .012)) + V((.024 * math.cos(k * .9), .0045 * k * .55 + .0, .024 + .024 * math.sin(k * .9))) for k in range(46)], .0050, GREY, 5)              # Feder
    for x, y, q in ((-.05, -.30, 10), (.02, -.335, 34), (.27, -.24, 5), (-.23, -.32, 50)): K.ring(mb, [(.008, 0), (.016, 0), (.016, .010), (.008, .010)], (BRASS, GREY, IRON, GREY)[int(q) % 4], at((x, y, 0), rz(q)), 6, 20)
    tube(mb, spline([(-.05, .10, 2 * R + .002), (-.10, -.05, 2 * R - .015), (-.12, -.125, .17), (-.10, -.15, .06), (-.02, -.20, .008), (.02, -.29, .007), (-.06, -.33, .007)], 4), .0065, "PAL_EnamelRed", 6, cap="PAL_Copper")
    for k in range(6): a_ = 2.1 + k * .5; d = polar(a_); c = d * .33 + V((-.02, 0, 0)); mb.strip([c, c + d * .01 + UP * .06, c + d * .04 + UP * .11], (-d.y, d.x, 0), .085, k % 4, "PAL_GrassBlades", (.5, 1.1), (d * .5 + UP).normalized())
    return mb.build_object(name)

def junk_crate(name="SM_Res_JunkCrate"):
    """Alte Holzkiste aus einzelnen Brettern (vorn fehlt das oberste), Eckleisten, Naegel, Schablonenschrift, Seilgriffe, angelehnter Deckel; darin Kram zum Wuehlen: altes
    Radio, Wecker, Schraubenglas, Kabelrolle, gerollte Karte, Gluehbirne, Schraubenschluessel, Dose."""
    mb = MeshBuilder(); rng = random.Random(12); ox = -.07; W, D, t, bh, gap = .60, .50, .020, .110, .012; H = 3 * bh + 2 * gap; X = V((ox, 0, 0))
    for k in range(4): plank(mb, (W - 2 * t, (D - 2 * t) / 4 - .004, t), (ox, -(D - 2 * t) / 2 + (D - 2 * t) / 4 * (k + .5), t / 2 + .004), OLD, rng)
    for i in range(3):
        z = bh / 2 + i * (bh + gap); m = (OLD, OLD, FRESH)[i]
        for sx in (-1, 1): plank(mb, (t, D, bh), (ox + sx * (W / 2 - t / 2), 0, z), OLD if (i + sx) % 3 else RED, rng, wild=1.4)
        plank(mb, (W - 2 * t, t, bh), (ox, D / 2 - t / 2, z), m, rng)
        if i < 2: plank(mb, (W - 2 * t, t, bh), (ox, -(D / 2 - t / 2), z), m if i else RED, rng, wild=1.4)
        for sx in (-1, 1):
            for sy in (-1, 1): [stud(mb, (ox + sx * (W / 2), sy * (D / 2 - .035), z + q), (sx, 0, 0), .005, .002, "PAL_MetalRust") for q in (-.03, .03)]; (i < 2 or sy > 0) and [stud(mb, (ox + sx * (W / 2 - .038), sy * D / 2, z + q), (0, sy, 0), .005, .002, "PAL_MetalRust") for q in (-.03, .03)]
    for sx in (-1, 1):
        for sy in (-1, 1): bit(mb, (.032, .032, H - .02), (ox + sx * (W / 2 - t - .016), sy * (D / 2 - t - .016), .02 + (H - .02) / 2), DARK)
    for x, w_ in ((-.13, .07), (-.045, .05), (.03, .06), (.115, .07)): bit(mb, (w_, .002, .040), (ox + x, -D / 2 - .001, bh + gap + bh / 2), "PAL_CrateStencil")
    for q in (-1, 1): bit(mb, (.32, .002, .006), (ox, -D / 2 - .001, bh + gap + bh / 2 + q * .033), "PAL_CrateStencil")
    xl = ox - W / 2; tube(mb, spline([(xl + .002, -.075, H - .045), (xl - .020, -.075, H - .05), (xl - .030, -.05, H - .115), (xl - .030, .05, H - .115), (xl - .020, .075, H - .05), (xl + .002, .075, H - .045)], 3), .009, "PAL_Rope", 7); [K.ball(mb, (xl - .012, q * .075, H - .045), .016, "PAL_Rope", 8, 5) for q in (-1, 1)]
    a = math.radians(72); u = V((-math.cos(a), 0, math.sin(a))); yv = V((0, 1, 0)); n = u.cross(yv); lt = .018; base = V((ox + W / 2 + (lt / 2 + H * math.cos(a)) / math.sin(a) + .004, 0, (lt / 2) * math.cos(a))); R = Matrix((u, yv, n)).transposed()    # Deckel
    for k in (-1, 0, 1): plank(mb, (.50 - .02 * (k == 1), .155, lt), base + u * .25 + yv * (k * .165), (OLD, FRESH, OLD)[k + 1], None, rot=R)
    for s in (.10, .40): plank(mb, (.045, .47, .020), base + u * s + n * (lt / 2 + .010), DARK, None, rot=R); [stud(mb, base + u * s + n * (lt / 2 + .020) + yv * y, n, .006, .003, "PAL_MetalRust") for y in (-.165, 0, .165)]
    import assets_furn as F
    M = at((ox + .115, .085, .215), rz(-9) @ rx(-9)); mb.box((.27, .13, .18), loc=M @ V((0, 0, 0)), mat=RED, bevel=.008, rot=M.to_3x3()); K.bit_m(mb, (.245, .006, .155), M @ at((0, -.065, 0)), "PAL_RadioFace"); G = M @ at((-.055, -.068, 0), rx(90)); turn(mb, [(.052, 0), (.054, .004), (.046, .006), (0, .004)], BRASS, G, 18); [K.bit_m(mb, (.004, 2 * math.sqrt(.045 ** 2 - x * x), .003), G @ at((x, 0, .005)), IRON) for x in (-.03, -.015, 0, .015, .03)]      # Radio
    G = M @ at((.065, -.068, .025), rx(90)); turn(mb, [(.036, 0), (.036, .003), (.032, .005), (.031, .003, "PAL_Paper"), (0, .003)], BRASS, G, 16); K.bit_m(mb, (.003, .028, .002), G @ at((.006, .008, .004), rz(-35)), "PAL_SignalRed"); [turn(mb, [(.012, 0), (.011, .012), (0, .013)], "PAL_Coffee", M @ at((.045 + .04 * k, -.068, -.045), rx(90)), 10) for k in range(2)]
    c = V((ox - .155, -.11, .285)); M = at(c, rz(14) @ rx(4)); bz = .245; turn(mb, [(0, -.026), (.050, -.026), (.056, -.020), (.056, .020), (.052, .025), (.048, .022), (.047, .019, "PAL_Paper"), (0, .019)], "PAL_EnamelBlue", M @ at((0, 0, 0), rx(90)), 22)    # Wecker
    for s in (-1, 1): turn(mb, [(0, .020), (.013, .017), (.021, .008), (.022, .0), (0, .001)][::-1], BRASS, M @ at((s * .030, 0, .052), ry(s * 28)), 12); tube(mb, [M @ V((s * .028, 0, -.046)), M @ V((s * .040, 0, -.066))], [.006, .004], BRASS, 6)
    tube(mb, [M @ V((-.018, 0, .068)), M @ V((-.014, 0, .092)), M @ V((.014, 0, .092)), M @ V((.018, 0, .068))], .0028, BRASS, 5); [K.bit_m(mb, (.0045, .0016, L), M @ at((0, -.0205, 0), ry(g)) @ at((0, 0, L / 2)), IRON) for g, L in ((-55, .024), (50, .035))]; [K.bit_m(mb, (.003, .001, .008), M @ at((0, -.0198, 0), ry(30 * k)) @ at((0, 0, .040)), IRON) for k in range(12)]
    mb.box((.17, .15, .20), loc=(ox - .16, -.12, .12), mat="PAL_MetalRust", bevel=.004); bit(mb, (.176, .156, .012), (ox - .16, -.12, .200), "PAL_CrateOlive"); mb.box((.24, .20, .10), loc=(ox + .13, .10, .074), mat="PAL_CrateOlive", bevel=.004); mb.box((.20, .16, .16), loc=(ox + .12, -.13, .104), mat="PAL_Leather", bevel=.006)
    K.jar(mb, (ox + .175, -.155, .184), .038, .095, "PAL_MetalGrey", level=.6, label=True); K.coil(mb, (ox + .075, -.105, .184), .038, .0055, 4, "PAL_Copper", seg=14, tail=False)
    P0, P1 = V((ox - .20, .06, .03)), V((ox - .235, .185, .50)); cyl(mb, P0, P1, .024, None, "PAL_Paper", 14, "PAL_WoodWeathered"); q = P0.lerp(P1, .72); K.ring(mb, [(.0245, -.008), (.0275, -.008), (.0275, .008), (.0245, .008)], "PAL_WoolRed", at(q, (P1 - P0).to_track_quat("Z", "Y").to_matrix()), 14)
    P0, P1 = V((ox - .09, .12, .03)), V((ox - .06, .200, .46)); cyl(mb, P0, P1, .012, None, FRESH, 8); turn(mb, [(.013, -.01), (.020, 0), (.045, .016), (.052, .05), (.046, .055), (.040, .03), (0, .018)], "PAL_EnamelRed", at(P1, (P1 - P0).to_track_quat("Z", "Y").to_matrix()), 16)          # Kelle/Trichter am Stiel
    S = at((ox + .02, -.19, .24), ry(-28) @ rx(-14)); slab(mb, [(-.010, -.10), (.010, -.10), (.009, .06), (.026, .085), (.022, .115), (.010, .120), (.010, .092), (-.010, .092), (-.010, .120), (-.022, .115), (-.026, .085), (-.009, .06)], .007, GREY, S @ at((0, 0, 0), rx(90)), .0015)
    return mb.build_object(name)

RES_BERRY_SIZE = (0.99, 0.80, 0.71)   # Breite, Tiefe, Hoehe (Interaktions-Quader in tuning.json)

def berry_bush(name="SM_Res_BerryBush", seed=61):
    """Beerenstrauch (Sammelstelle): verzweigte Triebe aus einem Stock, dichtes Laub aus Zweig-Karten in vier Kraenzen (innen dunkel, aussen hell), rote Beeren in
    haengenden Trauben rundum, vor allem vorn; am Fuss Gras, Moos und zwei heruntergefallene Beeren."""
    rng = random.Random(seed); mb = MeshBuilder(); C = V((0, 0, .20))
    for k in range(9):
        a = 2.4 * k; d = polar(a); L = rng.uniform(.30, .40); h_ = rng.uniform(.38, .60); tube(mb, spline([d * .03, d * L * .35 + UP * h_ * .5, d * L * .8 + UP * h_], 2), [.014, .012, .009, .007, .004], "PAL_Bark", 6)
    for r, z, n, L, w, col, el in ((.13, .10, 12, .30, .20, (.42, .85), .25), (.15, .24, 14, .30, .20, (.48, 1.0), .40), (.19, .20, 11, .23, .20, (.45, .95), .72), (.03, .16, 9, .27, .22, (.30, .62), 1.10), (.12, .35, 13, .27, .20, (.55, 1.12), .70), (.05, .33, 9, .26, .21, (.45, .95), 1.25), (.04, .46, 9, .23, .18, (.7, 1.25), 1.0)):
        for k in range(n):
            a = TAU * k / n + r * 9 + rng.uniform(-.12, .12); d = polar(a); e = el + rng.uniform(-.15, .15); l = L * rng.uniform(.85, 1.15); p = d * r + UP * z; v = d * math.cos(e) + UP * math.sin(e); s = V((-d.y, d.x, 0)) + UP * rng.uniform(-.35, .35)
            q = [p, p + v * l * .5 + UP * .015, p + v * l - UP * .035]; mb.strip(q, s, w, rng.randrange(4), "PAL_LeafBush", tuple(c * rng.uniform(.92, 1.08) for c in col), (q[2] - C).normalized(), fold=.10)
    for k, (deg, z, r) in enumerate(((258, .20, .385), (285, .33, .37), (232, .36, .36), (310, .19, .40), (205, .22, .43), (330, .36, .39), (270, .48, .27), (180, .38, .40), (20, .22, .44), (55, .38, .34), (100, .22, .36), (140, .34, .36), (300, .52, .22), (225, .53, .22), (70, .53, .20), (246, .10, .38))):
        a = math.radians(deg); d = polar(a); c = V((d.x * r * .93, d.y * r * .86, z)); tube(mb, [c - d * .14 + UP * .035, c - d * .04 + UP * .055, c + UP * .012], .0026, "PAL_Leaf", 4)
        for j in range(4): q = c + V((rng.uniform(-.016, .016), rng.uniform(-.016, .016), -.015 * j + .006)) + polar(a + 2.1 * j, .012); K.ball(mb, q, rng.uniform(.0145, .0180), "PAL_SignalRed" if j != 3 else "PAL_EnamelRed", 7, 4)
    for x, y in ((.10, -.36), (-.17, -.35), (.29, -.27)): K.ball(mb, (x, y, .014), .015, "PAL_SignalRed", 7, 4)
    for k in range(12): a = TAU * k / 12 + .2; d = polar(a); c = d * .27; mb.strip([c, c + d * .02 + UP * .07, c + d * .07 + UP * .12], (-d.y, d.x, 0), .10, k % 4, "PAL_GrassBlades", (.45, 1.05), (d * .5 + UP).normalized())
    moss_pad(mb, [(-.10, -.12, .004), (.09, -.13, .004), (.11, .09, .004), (-.09, .11, .004)], lift=.03, sink=.004, shrink=.75, rng=rng)
    return fit_size(mb.build_object(name), *RES_BERRY_SIZE)

def mushroom_spot(name="SM_Res_MushroomSpot", seed=71):
    """Pilzstelle: moosiges Stueck Totholz, daran und davor Steinpilze in allen Groessen (gewoelbter Hut, heller Schwamm, bauchiger Stiel), kleine Pfifferlinge, Farnwedel,
    Gras und Herbstlaub."""
    rng = random.Random(seed); mb = MeshBuilder()
    K.log(mb, (-.195, .080, .052), (.185, .115, .048), .056, .047, rng, segs=14, wob=.07, bend=.012); tube(mb, [(.05, .10, .08), (.075, .085, .125), (.105, .080, .150)], [.018, .014, .010], "PAL_Bark", 7, cap="PAL_WoodEnd")
    [K.moss(mb, rng, q, r_, .5) for q, r_ in (((-.12, .085, .098), .030), ((-.075, .08, .098), .032), ((-.03, .09, .098), .026), ((.12, .11, .088), .022))]; [K.moss(mb, rng, (x, y, .002), r_, .20) for x, y, r_ in ((-.08, -.02, .055), (.02, -.05, .060), (.09, .01, .050), (-.02, -.11, .045), (.10, -.09, .045))]
    def pilz(x, y, z, h, r, tilt, cap="PAL_MushroomCap", seg=16):
        M = at((x, y, z), rz(rng.uniform(0, 360)) @ rx(tilt)); zc = h * .70; rs = r * .36
        turn(mb, [(rs * .9, -.004), (rs * 1.25, h * .10), (rs * 1.12, h * .30), (rs * .86, h * .55), (rs * .92, zc + .003)], "PAL_CrateStencil", M, 11, sharp=None, wob=.04, rng=rng)
        turn(mb, [(rs * .8, zc - .001), (r * .70, zc - .004), (r * .94, zc + r * .06), (r, zc + r * .16, cap), (r * .97, zc + r * .30), (r * .80, zc + r * .52), (r * .48, zc + r * .68), (0, zc + r * .74)], "PAL_FlowerYellow", M, seg, sharp=70, wob=.025, rng=rng)
    pilz(.075, -.035, 0, .125, .062, 5); pilz(-.085, -.045, 0, .100, .050, 8); pilz(-.005, -.115, 0, .070, .036, 6, "PAL_Crust"); pilz(.150, -.115, 0, .055, .028, 9); pilz(-.150, -.125, 0, .046, .024, 7, "PAL_Crust"); pilz(-.030, -.045, 0, .050, .021, 10); pilz(-.075, .085, .100, .055, .027, 12)
    for x, y, h_ in ((.135, .015, .050), (.158, .000, .040), (.120, -.005, .034), (.165, .028, .030)): M = at((x, y, 0), rz(77 * x * 100) @ rx(9)); turn(mb, [(.004, 0), (.0045, h_ * .5), (.010, h_ * .82), (.018, h_), (.0165, h_ + .001), (.006, h_ * .84), (0, h_ * .8)], "PAL_FlowerYellow", M, 10, sharp=80, wob=.10, rng=rng)
    for k in range(6): a = .5 + .42 * k; d = polar(a); c = V((-.02 + .05 * (k - 2.5), .135, .01)); mb.strip([c, c + d * .03 + UP * .085, c + d * .075 + UP * .125, c + d * .125 + UP * .105], (-d.y, d.x, 0), .075, k % 4, "PAL_FernFrond", (.45, 1.15), (d + UP).normalized(), fold=.12)
    for k in range(7): a = 2.4 * k; d = polar(a); c = polar(a, .15) + V((0, -.02, 0)); mb.strip([c, c + d * .010 + UP * .045, c + d * .035 + UP * .080], (-d.y, d.x, 0), .065, k % 4, "PAL_GrassBlades", (.45, 1.05), (d * .5 + UP).normalized())
    for x, y, g in ((.05, -.165, 20), (-.10, -.175, 80), (.19, -.06, 140), (-.19, -.03, 200)): d = polar(math.radians(g)); c = V((x, y, .004)); mb.strip([c - d * .025, c + UP * .006, c + d * .03 + UP * .003], (-d.y, d.x, 0), .045, k % 4, "PAL_LeafAutumn", (.85, 1.1), UP)
    return mb.build_object(name)

ALL = [oil_lantern, field_cot, field_radio, campfire, log_seat, branch_pile, lumber_stack, loose_stones, scrap_pile,
       junk_crate, berry_bush, mushroom_spot]
