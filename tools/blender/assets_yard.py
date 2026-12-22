"""Aussenteile rund um den Turm: Zaun, Gartentor, Wege, Laternenpfahl, Lichterketten-Mast mit Birne, Gartenbank, Picknicktisch.
Export: tools/blender/export_yard.py. Koerper im Spiel = `boxes` in data/buildparts.json bzw. furniture.json (Godot-Achsen; hier x = x, y = -z,
z = y, vorn = -Y). Pfosten und Fuesse reichen wie die Quader unter z = 0 (unebener Boden), Pivot sonst Boden-Mitte.
In Reihen (Zaun, Wege) laeuft alles ueber die Zellkante durch: Riegel enden genau bei +-0.5 mit periodischer Maserung (Kit wrap), der Kiesweg hat
am Rand ueberall dieselbe Hoehe und Farbe, seine Kiesel sind ueber den Rand hinweg verteilt."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_style import Kit
from assets_stone import chip_stone
import cozykit as K
from cozykit import V, UP, TAU, polar, rx, ry, rz, at, plank, bit, stud, tube, turn, cyl, sheet, slab, spline

FRESH, DARK, OLD, RED = "PAL_WoodFresh", "PAL_WoodDark", "PAL_WoodWeathered", "PAL_WoodRed"
IRON, GREY, BRASS, RUST = "PAL_MetalDark", "PAL_MetalGrey", "PAL_Brass", "PAL_MetalRust"
POST_FOOT = -.35                     # Pfosten von Zaun und Tor stecken so tief im Boden
RAIL_Z = (.42, .82)                  # Riegelmitten; Tor und Zaun passen zusammen
WHITE, GREEN = "#E9E2CF", "#6F8466"


def tuft(mb, rng, p, h=.13, n=3, w=.09, mat="PAL_GrassBlades"):
    """Grasbueschel aus n Karten, leicht nach aussen geneigt."""
    p = V(p); a = rng.uniform(0, TAU)
    for k in range(n):
        a += TAU / n * .5 + .5; d = polar(a); l = h * rng.uniform(.75, 1.15)
        mb.strip([p - UP * .02, p + UP * l * .55 + d * .012, p + UP * l + d * .045], (-d.y, d.x, 0), w, rng.randrange(4), mat, (.55, 1.1), (d * .4 + UP).normalized())


def pebble(mb, rng, c, r, h, mat, n=6, sink=.02):
    """Runder Kiesel: gewoelbter Kopf, Unterseite im Boden (geschlossen, 4 n - 2 Dreiecke). c = Mitte auf der Bodenflaeche."""
    a0 = rng.uniform(0, TAU); e = rng.uniform(.70, 1.0); ya = rng.uniform(0, TAU); ux, uy = V((math.cos(ya), math.sin(ya), 0)), V((-math.sin(ya), math.cos(ya), 0)); j = [rng.uniform(.88, 1.08) for _ in range(n)]
    tilt = V((rng.uniform(-.12, .12), rng.uniform(-.12, .12), 0))
    def ring(k, z): return [V(c) + ux * (math.cos(a0 + TAU * i / n) * r * k * j[i]) + uy * (math.sin(a0 + TAU * i / n) * r * k * j[i] * e) + UP * (z + (tilt.x * math.cos(a0 + TAU * i / n) + tilt.y * math.sin(a0 + TAU * i / n)) * r * (z > 0)) for i in range(n)]
    A, B = ring(1.0, -sink), ring(.74, h * .72); top = V(c) + UP * h + (ux * rng.uniform(-.2, .2) + uy * rng.uniform(-.2, .2)) * r
    mb.isle(A + B + [top], [(tuple(range(n))[::-1], mat, False)] + [((n + i, n + (i + 1) % n, 2 * n), mat, True) for i in range(n)] + [((i, (i + 1) % n, n + (i + 1) % n, n + i), mat, True) for i in range(n)], soft=False)


def moss(mb, rng, p, r, h=.5):
    """Flaches Moospolster: gewoelbt, Rand unregelmaessig, Unterseite knapp im Boden."""
    n = 9; j = [rng.uniform(.78, 1.12) for _ in range(n)]; a0 = rng.uniform(0, TAU); ring = lambda k, z: [V(p) + polar(a0 + TAU * i / n, r * k * j[i]) + UP * (z * rng.uniform(.85, 1.15)) for i in range(n)]
    from assets_stone import island
    vs = ring(1.25, -.015) + ring(1.15, r * h * .45) + ring(.65, r * h * .9) + [V(p) + UP * r * h]; m = "PAL_Moss"
    island(mb, vs, [(tuple(range(n))[::-1], m)] + [((q * n + i, q * n + (i + 1) % n, q * n + n + (i + 1) % n, q * n + n + i), m) for q in (0, 1) for i in range(n)] + [((2 * n + i, 2 * n + (i + 1) % n, 3 * n), m) for i in range(n)])


# ---------------------------------------------------------------------------------------------------------------- Zaun
def _post(mb, x, w, d, top, mat="PAINT_B", cap=True):
    """Zaunpfosten mit gefasten Kanten und Deckbrett samt Walmkopf gegen den Regen."""
    mb.plank((top - POST_FOOT, w, d), (x, 0, (top + POST_FOOT) / 2), mat, "post", edges="all", ch=.007)
    if cap:
        o = .010; mb.box((w + 2 * o, d + 2 * o, .016), (x, 0, top + .008), mat, .004)
        q = lambda k, z: [V((x + sx * (w / 2 + o - .006) * k, sy * (d / 2 + o - .006) * k, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        mb.loft([q(1, top + .015), q(.14, top + .044)], mat)


def _picket(mb, x, z0, z1, w, y=-.0255, t=.020, mat="PAINT_A", lean=0.0, tip=.045, blunt=0.0, nails=RAIL_Z, rng=None):
    """Zaunlatte mit Spitze, vorn auf die Riegel genagelt; blunt = abgebrochene Spitze."""
    c = .004; h = w / 2; R = Matrix.Rotation(lean, 3, "Y"); o = V((x, 0, z0)); L = z1 - z0
    def ring(yy, k): return [o + R @ V((px, yy, pz)) for px, pz in ((-h + k, 0), (h - k, 0), (h - k, L - tip - k * .4), (blunt * .4 + k * .0, L - blunt - k), (-blunt * .8, L - blunt * 1.25 - k), (-h + k, L - tip - k * .4))] if blunt else [o + R @ V((px, yy, pz)) for px, pz in ((-h + k, 0), (h - k, 0), (h - k, L - tip - k * .4), (0, L - k * 1.3), (-h + k, L - tip - k * .4))]
    mb.loft([ring(y, 0), ring(y - t + c, 0), ring(y - t, c)], mat)
    for z in nails: q = o + R @ V((0, y - t, z - z0)); [mb.nail(q + V((s * w * .22, 0, s * .014)), (0, -1, 0), .0055, .0025, IRON, 5) for s in (-1, 1)]


def fence_wood(name="SM_Build_fence_wood"):
    """Lattenzaun, ein Feld: Pfosten in der Mitte, zwei Riegel bis genau an die Zellkante, sechs Latten mit ungleicher Hoehe und Neigung (gleiche Teilung
    auch ueber den Stoss). Am Fuss ein paar Steine und Gras, am Riegel ein Drahtband."""
    mb = Kit(); rng = random.Random(4); K.paint(WHITE, GREEN); _post(mb, 0, .10, .10, 1.05)
    for i, z in enumerate(RAIL_Z): mb.plank((1.0, .10, .05), (0, 0, z), OLD, "wall", edges="all", ch=.006, group=f"@fence{i}", wrap=True)
    for x, z0, z1, w, lean, blunt in ((-.425, .130, .985, .078, .006, 0), (-.275, .115, 1.010, .082, -.010, 0), (-.125, .140, .990, .074, .004, 0),
                                      (.125, .125, 1.005, .080, -.005, 0), (.275, .135, .972, .076, .013, .016), (.425, .118, 1.000, .079, -.004, 0)):
        _picket(mb, x, z0, z1, w, lean=lean, blunt=blunt)
    for z in RAIL_Z:                                                                                             # Riegel mit Eisenwinkeln am Pfosten
        for s in (-1, 1): mb.box((.030, .003, .046), (s * .066, .0262, z), IRON, 0.0); mb.nail((s * .068, .0275, z + .012), (0, 1, 0), .005, .0025, GREY, 5); mb.nail((s * .068, .0275, z - .012), (0, 1, 0), .005, .0025, GREY, 5)
    for x, y, r, h in ((-.080, -.050, .045, .045), (.040, -.092, .052, .040), (.088, .030, .040, .050), (-.045, .088, .048, .038)): pebble(mb, rng, (x, y, 0), r, h, "PAL_Rock", 6, .05)
    for p in ((-.12, -.085, 0), (.125, -.045, 0), (.02, .11, 0), (-.36, -.01, 0), (.34, .02, 0)): tuft(mb, rng, p, .15, 2)
    return mb.build_object(name)


def fence_gate(name="SM_Build_fence_gate"):
    """Gartentor, feststehend: zwei Pfosten (hoeher als der Zaun) mit Angelkloben links, Schliessblech rechts, einem Hufeisen und einer kleinen Schelle."""
    mb = Kit(); rng = random.Random(8); K.paint(WHITE, GREEN)
    for s in (-1, 1): _post(mb, s * .46, .08, .10, 1.15)
    for z in RAIL_Z:                                                                                             # Angelkloben: Platte auf dem Pfosten, Dorn traegt das Band
        mb.box((.003, .040, .070), (-.4190, 0, z), IRON, 0.0); mb.rod((-.42, 0, z - .040), (-.42, 0, z - .026), .0085, None, IRON, 8)
    mb.box((.003, .050, .080), (.4190, 0, RAIL_Z[1] + .02), IRON, 0.0); mb.box((.010, .016, .050), (.4145, -.036, RAIL_Z[1] + .02), IRON, 0.0)
    c = V((-.46, -.052, .985)); mb.tube([c + V((math.sin(a) * .027, 0, -math.cos(a) * .034)) for a in [math.radians(38 + 284 * k / 9) + math.pi for k in range(10)]], .0065, RUST, 5)      # Hufeisen, Oeffnung oben
    for a in (75, 180, 285): mb.nail(c + V((math.sin(math.radians(a) + math.pi) * .027, -.006, -math.cos(math.radians(a) + math.pi) * .034)), (0, -1, 0), .004, .002, GREY, 5)
    b = V((.46, -.050, 1.05)); mb.tube([b, b + V((0, -.030, .012)), b + V((0, -.052, .002)), b + V((0, -.052, -.012))], .0045, IRON, 5)                                             # Schelle mit Zugband
    mb.lathe([(.030, -.066), (.026, -.050), (.019, -.030), (.012, -.018), (.004, -.012)], b + V((0, -.052, 0)), BRASS, 14); mb.rod(b + V((0, -.052, -.060)), b + V((0, -.052, -.074)), .006, None, IRON, 6)
    mb.tube([b + V((0, -.052, -.070)), b + V((.003, -.053, -.12)), b + V((-.002, -.052, -.17))], .0035, "PAL_WoolRed", 5); mb.lathe([(.004, -.20), (.011, -.195), (.009, -.175), (.004, -.168)], b + V((-.002, -.052, 0)), "PAL_WoolRed", 7)
    for x, y, r, h in ((-.40, -.085, .045, .04), (-.47, .092, .055, .045), (.41, -.080, .050, .045), (.47, .090, .045, .035)): pebble(mb, rng, (x, y, 0), r, h, "PAL_Rock", 6, .05)
    for p in ((-.47, -.09, 0), (.47, -.09, 0), (-.42, .10, 0), (.40, .08, 0)): tuft(mb, rng, p, .15, 2)
    return mb.build_object(name)


def fence_gate_leaf(name="SM_Build_fence_gate_Leaf"):
    """Fluegel des Gartentors, geschlossen, Ursprung = Angel (hinge_m: linke Pfostenkante am Boden, 3 cm hinter der Mitte, Fluegel nach +X): Rahmen aus zwei Stielen und zwei
    Riegeln, Strebe hinten, vorn fuenf Latten im Bogen, die mittlere mit ausgesaegtem Herz, Langbaender und Fallenriegel mit Ring."""
    mb = Kit(); K.paint(WHITE, GREEN); xm = .42
    for z in RAIL_Z: mb.plank((.654, .10, .05), (xm, 0, z), "PAINT_A", "wall", edges="all", ch=.005)
    for s, z1 in ((-1, .945), (1, .945)): mb.plank((z1 - .22, .08, .06), (xm + s * .36, 0, (z1 + .22) / 2), "PAINT_A", "post", edges="all", ch=.006); mb.box((.092, .072, .014), (xm + s * .36, 0, z1 + .007), "PAINT_B", .004)
    mb.stick((.105, .0355, .385), (.735, .0355, .790), .070, .020, "PAINT_A", (0, 1, 0), ch=.004)
    for z, x in ((RAIL_Z[0], .13), (RAIL_Z[1], .71)): mb.bolt((x, .045, z - .02), (0, 1, 0), .008, .006, IRON, washer=False)
    for x, w, z1 in ((.165, .088, .985), (.280, .090, 1.020), (.560, .090, 1.020), (.675, .088, .985)): _picket(mb, x, .245, z1, w, tip=.05)
    y0, y1, w, z0, z1, zh = -.0255, -.0455, .080, .245, 1.050, .930; hx, hz = .034, .036                           # Mittelbrett aus zwei Haelften, dazwischen das Herz
    heart = [(0, -1.0), (.55, -.35), (.98, .22), (.90, .68), (.55, .86), (.20, .74), (0, .42)]
    for s in (-1, 1):
        e = -.0004 * s; pts = [(e, z0), (s * w, z0), (s * w, z1 - .055), (e, z1)] + [(s * a * hx if a else e, zh - .045 + b * hz) for a, b in heart[::-1]]
        pts = [(xm + a, b) for a, b in pts]
        _solid(mb, pts, y1, y0, "PAINT_A")
        for z in RAIL_Z: mb.nail((xm + s * .045, y1, z), (0, -1, 0), .0055, .0025, IRON, 5)
    for z in RAIL_Z:                                                                                             # Langbaender: Rolle genau in der Angel (Hinterkante des Stiels, damit der offene Fluegel am Pfosten vorbeigeht), Zierband vorn
        mb.rod((0, .030, z - .024), (0, .030, z + .024), .0085, None, IRON, 8); mb.strap((.006, .0300, z), (.098, .0300, z), .042, .004, IRON, (0, 1, 0), 2, .006); mb.strap((.022, -.0300, z), (.110, -.0300, z), .042, .004, IRON, (0, -1, 0), 2, .006)
    zr = RAIL_Z[1] + .02; mb.box((.150, .008, .022), (.765, -.0345, zr), IRON, .002); mb.box((.012, .018, .036), (.745, -.0375, zr), GREY, 0.0); mb.box((.012, .018, .036), (.800, -.0375, zr), GREY, 0.0)
    mb.coil((.775, -.047, zr - .026), (0, -1, .15), .022, .0035, BRASS, 12, 5)
    ob = mb.build_object(name); ob.data.transform(Matrix.Translation((0, -.030, 0))); return ob                       # Angel liegt 3 cm hinter der Fluegelmitte (hinge_m)


def _solid(mb, pts, y0, y1, mat):
    """Konkaves Vieleck (x, z) als Brett von y0 bis y1; Deckflaechen werden sauber in Dreiecke zerlegt."""
    from mathutils.geometry import tessellate_polygon
    n = len(pts); tri = tessellate_polygon([[V((a, b, 0)) for a, b in pts]])
    vs = [V((a, y0, b)) for a, b in pts] + [V((a, y1, b)) for a, b in pts]
    mb.isle(vs, [(tuple(t), mat, False) for t in tri] + [(tuple(i + n for i in t[::-1]), mat, False) for t in tri] + [((i, (i + 1) % n, (i + 1) % n + n, i + n), mat, False) for i in range(n)])


# ---------------------------------------------------------------------------------------------------------------- Wege
def _flag(mb, rng, pts, top, bot=-.08, mat="PAL_Rock", rim="PAL_RockDark", tilt=(0, 0)):
    """Trittstein: gebrochenes Vieleck, Kante abgestossen, Oberflaeche in sich leicht uneben (Faecher um einen Punkt neben der Mitte)."""
    n = len(pts); cx, cy = sum(p[0] for p in pts) / n, sum(p[1] for p in pts) / n; z = lambda x, y: top + tilt[0] * (x - cx) + tilt[1] * (y - cy)
    ring = lambda k, dz: [V((cx + (x - cx) * k, cy + (y - cy) * k, z(x, y) + dz)) for x, y in pts]
    A = [V((cx + (x - cx) * .96, cy + (y - cy) * .96, bot)) for x, y in pts]; B = ring(1.0, -.016); C = ring(.955, -.003); D = [p + UP * rng.uniform(-.002, .003) for p in ring(.62, .001)]
    vs = A + B + C + D + [V((cx + rng.uniform(-.02, .02), cy + rng.uniform(-.02, .02), top + .001))]; fs = [(tuple(range(n))[::-1], rim, False)]
    for r, m in ((0, rim), (1, mat), (2, mat)): fs += [((r * n + i, r * n + (i + 1) % n, (r + 1) * n + (i + 1) % n, (r + 1) * n + i), m, r == 2) for i in range(n)]
    fs += [((3 * n + i, 3 * n + (i + 1) % n, 4 * n), mat, True) for i in range(n)]
    mb.isle(vs, fs)


def _blob(rng, c, w, d, n, jit=.10):
    """Unregelmaessiges Vieleck, das das Feld w x d fuellt."""
    a0 = rng.uniform(0, TAU); P = []
    for i in range(n):
        a = a0 + TAU * (i + rng.uniform(-.30, .30)) / n; k = 1 / max(abs(math.cos(a)) ** 4 + abs(math.sin(a)) ** 4, .3) ** (1 / 4) * rng.uniform(1 - jit, 1.0); P.append((math.cos(a) * k, math.sin(a) * k))
    lo = [min(p[i] for p in P) for i in (0, 1)]; hi = [max(p[i] for p in P) for i in (0, 1)]
    return [(c[0] + ((p[0] - lo[0]) / (hi[0] - lo[0]) - .5) * w, c[1] + ((p[1] - lo[1]) / (hi[1] - lo[1]) - .5) * d) for p in P]


def path_stones(name="SM_Build_path_stones"):
    """Drei Trittsteine (einer gesprungen) mit Moos in den Bruchkanten, Kieseln und Gras dazwischen."""
    mb = Kit(); rng = random.Random(23)
    a = _blob(rng, (-.24, .22), .42, .38, 7, .16); _flag(mb, rng, a, .034, tilt=(.02, -.01))
    b = _blob(rng, (-.16, -.28), .44, .34, 7, .16); _flag(mb, rng, b, .036, tilt=(-.015, .02))
    p, q, g = V((.10, .20)), V((.33, -.17)), .006; nrm = V((q.y - p.y, p.x - q.x)).normalized(); c = _blob(rng, (.22, .02), .40, .36, 8, .14)      # gesprungen: zwei Stuecke an derselben Linie
    for s, t in ((1, .030), (-1, .026)): _flag(mb, rng, _clip(c, p + nrm * s * g, nrm * s), t, tilt=(.012 * s, .01), mat="PAL_Ash")
    for x, y, r, h in ((.02, .30, .028, .018), (.06, .245, .020, .014), (-.02, -.045, .030, .020), (-.075, -.02, .020, .012), (.14, -.24, .032, .020), (.20, -.27, .020, .012), (-.40, -.05, .026, .016), (-.34, -.03, .018, .010), (.36, .27, .030, .018), (.12, -.40, .022, .014)):
        pebble(mb, rng, (x, y, 0), r, h, rng.choice(("PAL_Rock", "PAL_Ash", "PAL_RockDark")), 6)
    s0 = len(mb.bm.faces)
    for x, y, r in ((-.02, .10, .045), (-.36, .03, .040), (.055, -.13, .042), (.36, -.17, .038)): moss(mb, rng, (x, y, 0), r, .55)
    mb._tag(s0)
    for x, y, h in ((.01, .17, .10), (-.43, .02, .13), (.10, -.20, .12), (.40, .20, .13), (-.40, -.40, .10), (-.03, .40, .11), (.31, -.24, .09), (-.09, -.06, .08)): tuft(mb, rng, (x, y, 0), h, 2, .08)
    return mb.build_object(name)


def _clip(pts, p, n):
    """Konvexes Vieleck auf der Seite der Normalen n von Punkt p."""
    out = []; d = [(V(a) - p).dot(n) for a in pts]
    for i, a in enumerate(pts):
        j = (i + 1) % len(pts)
        if d[i] >= 0: out.append(a)
        if (d[i] >= 0) != (d[j] >= 0): t = d[i] / (d[i] - d[j]); out.append((a[0] + (pts[j][0] - a[0]) * t, a[1] + (pts[j][1] - a[1]) * t))
    return out


GRAVEL_EDGE = .012                   # Hoehe des Kieswegs an allen vier Zellkanten
GRAVEL_TONE = (.50, .76, 1.12)       # Erde auf Splitt-Grau gedaempft (Faktor auf die Vertexfarbe)
ROCK_CLEAN = ((0.480, 0.203), (0.562, 0.672), (0.586, 0.168), (0.797, 0.367), (0.820, 0.238), (0.750, 0.836), (0.961, 0.508), (0.328, 0.648))      # rissfreie Stellen in rock_albedo.png (UV)


def path_gravel(name="SM_Build_path_gravel"):
    """Kiesweg, eine Zelle: leicht gewoelbte Kiesflaeche (Rand rundum gleich hoch, Fels-Struktur mit Periode 1 m), darin einzelne Kiesel.
    Die Kiesel sind auf dem Torus verteilt: was ueber die Kante greift, hat in der Nachbarzelle seinen freien Platz."""
    mb = Kit(); rng = random.Random(31); n = 4; hump = lambda x, y: GRAVEL_EDGE + .014 * ((1 - (2 * x) ** 2) * (1 - (2 * y) ** 2)) ** .8
    top = [V((-.5 + i / n, -.5 + j / n, hump(-.5 + i / n, -.5 + j / n))) for j in range(n + 1) for i in range(n + 1)]; ix = lambda i, j: j * (n + 1) + i
    rim = [ix(i, 0) for i in range(n)] + [ix(n, j) for j in range(n)] + [ix(n - i, n) for i in range(n)] + [ix(0, n - j) for j in range(n)]; m = len(rim); N = len(top)
    vs = top + [V((top[i].x, top[i].y, -.09)) for i in rim]
    fs = [((ix(i, j), ix(i + 1, j), ix(i + 1, j + 1), ix(i, j + 1)), "PAL_Dirt", True) for i in range(n) for j in range(n)] + [((rim[k], N + k, N + (k + 1) % m, rim[(k + 1) % m]), "PAL_Dirt", False) for k in range(m)] + [(tuple(range(N, N + m)), "PAL_Dirt", False)]
    mb.isle(vs, fs, "@gravel", True); base = len(mb.bm.faces); P = []; tries = 0
    while len(P) < 78 and tries < 200000:                                                                         # gross zuerst, dann die Luecken
        tries += 1; r = (.068, .055, .043, .030)[0 if len(P) < 15 else 1 if len(P) < 37 else 2 if len(P) < 60 else 3] * rng.uniform(.90, 1.10); x, y = rng.uniform(-.5, .5), rng.uniform(-.5, .5)
        if max(abs(x), abs(y)) + r * 1.08 > .548: continue
        if any(math.hypot((x - a + .5) % 1 - .5, (y - b + .5) % 1 - .5) < (r + s) * .90 for a, b, s in P): continue
        P.append((x, y, r))
    for i, (x, y, r) in enumerate(P): pebble(mb, rng, (x, y, hump(x, y)), r, .007 + r * rng.uniform(.20, .32), ("PAL_Rock", "PAL_Ash", "PAL_RockDark", "PAL_Ash", "PAL_Rock")[i % 5], 5, .012)
    ob = mb.build_object(name); me = ob.data; col = me.color_attributes["Col"].data; uv = me.uv_layers["UVMap"].data; edge = []      # Rand rundum gleich hell, Struktur mit Periode 1 m: sonst sieht man das Raster
    for p in list(me.polygons)[:n * n]:
        for li in p.loop_indices: q = me.vertices[me.loops[li].vertex_index].co; uv[li].uv = (q.x * 2 + .13, q.y * 2 + .37)
    for p in list(me.polygons)[:n * n]: edge += [li for li in p.loop_indices if max(abs(me.vertices[me.loops[li].vertex_index].co[k]) for k in (0, 1)) > .499]
    for p in list(me.polygons)[:base]:
        for li in p.loop_indices: c = col[li].color; col[li].color = (*[min(1, a * b) for a, b in zip(c, GRAVEL_TONE)], 1)
    for start, stop, *_ in mb.spans[1:]:                                                                         # Kiesel: ruhige Stelle der Fels-Struktur, sonst laufen schwarze Risse quer
        u0, v0 = ROCK_CLEAN[start % len(ROCK_CLEAN)]; vs_ = [me.vertices[i].co for p in list(me.polygons)[start:stop] for i in p.vertices]; cx, cy = (sum(q[k] for q in vs_) / len(vs_) for k in (0, 1))
        for p in list(me.polygons)[start:stop]:
            for li in p.loop_indices: q = me.vertices[me.loops[li].vertex_index].co; uv[li].uv = (u0 + (q.x - cx) * .27, v0 + (q.y - cy) * .27)
    mean = [sum(col[li].color[k] for li in edge) / len(edge) for k in range(3)]
    for li in edge: col[li].color = (*mean, 1)
    return ob


# ---------------------------------------------------------------------------------------------------------------- Licht
def _footing(mb, rng, half=.16, top=.15, post=.06):
    """Fundament aus Bruchsteinen rund um den Pfosten, oben eben, reicht 0.25 m in den Boden; Moos und Gras am Fuss."""
    for i, (x, y, w, d, h) in enumerate(((-.085, -.105, .175, .115, .15), (.095, -.100, .150, .125, .115), (.110, .055, .115, .185, .15), (-.030, .110, .160, .105, .13), (-.115, .025, .095, .145, .11))):
        s0 = V((x, y)); chip_stone(mb, rng, (x, y), (w, d, h + .25), cuts=5, mats=("PAL_RockDark", "PAL_Rock", "PAL_Rock"), yaw=0, el=(.05, 1.0), keep=(.80, .97), taper=(.80, .96), dark=.25, ground=-.25)
    slab(mb, [(post + .02, -post - .02), (post + .02, post + .02), (-post - .02, post + .02), (-post - .02, -post - .02)], .33, "PAL_RockDark", at((0, 0, -.25)), .006)
    for x, y, r in ((-.14, -.03, .034), (.13, .135, .036)): moss(mb, rng, (x, y, 0), r, .5)
    for p in ((-.17, -.13, 0), (.17, -.10, 0), (.12, .17, 0), (-.16, .13, 0)): tuft(mb, rng, p, .16, 3)


def _blaze(mb, z, y, w):
    """Wegzeichen weiss-rot-weiss, auf den Pfosten gemalt."""
    for k, m in enumerate(("PAL_Enamel", "PAL_SignalRed", "PAL_Enamel")): bit(mb, (w, .002, .034), (0, y - .0006, z + (1 - k) * .034), m)


def lamp_post(name="SM_Furn_lamp_post"):
    """Laternenpfahl: Kantholzpfosten auf Bruchsteinen, Ausleger mit geschweifter Strebe und Eisenbaendern, daran eine vierseitige Laterne mit rotem
    Blechdach. Flamme genau auf light_m (0, 2.17, 0.4). Am Pfosten Wegzeichen, Seilrolle am Haken und Efeu, hinten eine Klampe."""
    mb = MeshBuilder(); rng = random.Random(14); K.paint(GREEN, WHITE); _footing(mb, rng); c = V((0, -.40, 0))
    mb.box((.12, .12, 2.60), (0, 0, 1.35), "PAINT_A", .008); mb.box((.150, .150, .020), (0, 0, 2.655), "PAINT_B", .006); turn(mb, [(.095, 0), (.012, .034)], "PAINT_B", at((0, 0, 2.664)), 4, phase=math.pi / 4, sharp=10)
    mb.box((.150, .150, .10), (0, 0, .235), "PAINT_B", .008); mb.box((.136, .136, .030), (0, 0, .300), "PAINT_B", .006)
    mb.box((.08, .44, .08), (0, -.275, 2.45), "PAINT_A", .007); mb.box((.092, .016, .092), (0, -.490, 2.45), "PAINT_B", .005)
    arc = [(-.060 - .30 * t, 2.02 + .39 * t ** .55 - .055 * math.sin(math.pi * t)) for t in [k / 7 for k in range(8)]]; low = [(y - .012 + .030 * math.sin(math.pi * k / 7) - .02, z - .052) for k, (y, z) in enumerate(arc)]
    for p, q, r, s in zip(arc, arc[1:], low, low[1:]): _hexa(mb, p, q, r, s, .025, "PAINT_B")
    for z in (2.39, 2.51): bit(mb, (.128, .128, .022), (0, 0, z), IRON); stud(mb, (.036, -.064, z), r=.007, h=.004, mat=GREY); stud(mb, (-.036, -.064, z), r=.007, h=.004, mat=GREY)
    # Laterne: haengt an Oese und Haken
    tube(mb, [c + UP * z for z in (2.415, 2.402)], .010, IRON, 8); K.ring(mb, [(.013, -.0035), (.020, -.0035), (.020, .0035), (.013, .0035)], IRON, at(c + UP * 2.392, rx(90)), 12)
    roof = [(.142, 2.318), (.142, 2.326), (.060, 2.366), (.046, 2.368), (.046, 2.380), (.054, 2.383), (.018, 2.394)]; k2 = math.sqrt(2) * .92
    turn(mb, [(r * k2, z) for r, z in roof], "PAL_EnamelRed", at(c), 4, phase=math.pi / 4, sharp=10)
    b = .083; bit(mb, (.166, .166, .006), c + UP * 2.316, IRON)
    mb.box((.200, .200, .014), c + UP * 2.037, "PAL_EnamelRed", .004); mb.box((.176, .176, .012), c + UP * 2.050, IRON, .003)
    for sx in (-1, 1):
        for sy in (-1, 1): bit(mb, (.014, .014, .260), c + V((sx * b, sy * b, 2.186)), IRON); turn(mb, [(.004, -.018), (.010, -.010), (.007, 0)], BRASS, at(c + V((sx * .08, sy * .08, 2.030))), 8)
    for s in (-1, 1):
        for z in (2.063, 2.306): bit(mb, (.152, .010, .012), c + V((0, s * b, z)), IRON); bit(mb, (.010, .152, .012), c + V((s * b, 0, z)), IRON)
        bit(mb, (.152, .003, .231), c + V((0, s * .0795, 2.1845)), "PAL_Glass"); bit(mb, (.003, .152, .231), c + V((s * .0795, 0, 2.1845)), "PAL_Glass")
        for q in (V((0, s * .0865, 2.245)), V((s * .0865, 0, 2.245))): bit(mb, (.152, .004, .006) if q.x == 0 else (.004, .152, .006), c + q, IRON)
    turn(mb, [(.052, 2.056), (.056, 2.062), (.056, 2.088), (.040, 2.100), (.022, 2.104), (.022, 2.118), (.026, 2.120), (.026, 2.126), (.010, 2.132)], BRASS, at(c), 16)
    turn(mb, [(0, 0), (.013, .010), (.019, .032), (.014, .058), (.006, .080), (0, .096)], "PAL_LampWarm", at(c + UP * 2.130), 10, sharp=None)
    # Pfosten: Wegzeichen, Seilrolle, Klampe
    _blaze(mb, 1.62, -.060, .070)
    s = V((.060, 0, 1.38)); tube(mb, [s, s + V((.050, 0, .006)), s + V((.060, 0, .026))], [.009, .008, .007], IRON, 7)
    for k in range(4): r = .078 + .006 * math.sin(k * 2.1); tube(mb, [s + V((.014 + .011 * k + .003 * math.sin(3 * a + k), math.sin(a) * r * .82, -.098 - .010 * (k % 2) + math.cos(a) * (r + .022))) for a in [TAU * i / 16 for i in range(16)]], .0068, "PAL_Rope", 5, closed=True)
    tube(mb, spline([s + V((.030, .030, -.185)), s + V((.045, .040, -.24)), s + V((.030, .034, -.31)), s + V((.036, .030, -.36))], 3), .0066, "PAL_Rope", 5)
    P = [polar(-2.6 + 1.15 * k, .083, .14 + .108 * k) for k in range(12)]                                          # Efeu windet sich hoch (auf der Kante enger am Holz)
    P = [V((max(-.074, min(.074, p.x * 1.25)), max(-.074, min(.074, p.y * 1.25)), p.z)) for p in P]; tube(mb, spline(P, 3), [.006 - .004 * i / 33 for i in range(34)], "PAL_Bark", 5)
    for i, p in enumerate(P[1:] + P[3:9]):
        o = V((p.x, p.y, 0)).normalized(); t = V((-o.y, o.x, 0)); sgn = 1 if i % 2 else -1
        mb.strip([p, p + o * .035 + t * sgn * .03 + UP * .02, p + o * .050 + t * sgn * .085 - UP * .035], (o * .3 + UP).normalized(), .095, i % 4, "PAL_LeafBush", (.65, 1.12), (o + UP * .4).normalized())
    return mb.build_object(name)


def _hexa(mb, p, q, r, s, hx, mat):
    """Kurzes Stueck einer geschweiften Strebe: Ecken (y, z) oben p -> q, unten r -> s, Dicke 2 hx."""
    from assets_stone import island
    vs = [(x, *e) for x in (-hx, hx) for e in (p, q, s, r)]
    island(mb, vs, [((0, 1, 2, 3), mat), ((7, 6, 5, 4), mat)] + [((i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4), mat) for i in range(4)])


BULB = [(0, -.119), (.020, -.113), (.033, -.092), (.0305, -.070), (.0165, -.050), (.0125, -.044)]


def _bulb(mb, M, segs=7):
    """Gluehbirne der Lichterkette: Klemme am Kabel, Fassung, warm leuchtendes Glas. Ursprung = Kabel."""
    turn(mb, [(.0135, -.046), (.0155, -.022), (.0070, -.012), (.0070, .006)], IRON, M, segs, sharp=50); turn(mb, BULB, "PAL_LampWarm", M, segs, sharp=None)


def string_bulb(name="SM_Prop_StringBulb"):
    """Einzelne Birne der Lichterkette, Pivot oben am Kabel."""
    mb = MeshBuilder(); _bulb(mb, Matrix(), 7); return mb.build_object(name)


def lamp_mast(name="SM_Furn_lamp_mast"):
    """Mast fuer Lichterketten: Pfosten auf Bruchsteinen, oben eine Eisenschelle mit rundum laufendem Ring auf 2.78 m (point_m: die Kette kann in jede
    Richtung abgehen), vier Birnen um light_m, gedrechselter Knauf. Das Kabel laeuft in Schellen hinunter zum Schaltkasten mit Regendach."""
    mb = MeshBuilder(); rng = random.Random(19); K.paint(WHITE, "#B4552F"); _footing(mb, rng, post=.05); zr = 2.78
    mb.box((.10, .10, 2.62), (0, 0, 1.46), "PAINT_A", .008); mb.box((.116, .116, .10), (0, 0, .235), "PAINT_B", .008)
    for z in (1.86, 2.02): mb.box((.1035, .1035, .06), (0, 0, z), "PAINT_B", .007)
    turn(mb, [(.048, 2.77), (.048, 2.862), (.036, 2.868), (.026, 2.876), (.026, 2.884), (.040, 2.894), (.046, 2.912), (.038, 2.932), (.020, 2.943), (0, 2.946)], "PAINT_B", None, 16)
    turn(mb, [(.054, 2.790), (.058, 2.793), (.058, 2.847), (.054, 2.850)], IRON, None, 16)
    K.ring(mb, [(.0800, zr - .006), (.0860, zr - .006), (.0860, zr + .006), (.0800, zr + .006)], IRON, None, 24)
    for k in range(4):
        a = math.pi / 4 + TAU * k / 4; tube(mb, [polar(a, .050, 2.825), polar(a, .076, 2.812), polar(a, .083, zr)], .0055, IRON, 6); turn(mb, [(.006, -.011), (.013, -.006), (.009, 0), (.013, .006), (.006, .011)], "PAL_Enamel", at(polar(a, .083, zr)), 9)
        p = polar(a + math.pi / 4, .083, zr - .004); _bulb(mb, at(p, rz(math.degrees(a)) @ rx(5)), 9)
    # Kabel, Schellen, Schaltkasten
    y = -.050; tube(mb, spline([(.030, -.086, zr - .006), (.034, -.080, 2.70), (.030, y - .005, 2.60), (.030, y - .005, 2.2), (.030, y - .005, 1.7), (.030, y - .005, 1.52)], 3), .0050, "PAL_Rubber", 6)
    for z in (2.52, 2.22, 1.72): bit(mb, (.030, .006, .012), (.030, y - .0085, z), GREY)
    mb.box((.150, .070, .200), (0, y - .035, 1.42), "PAINT_B", .006); mb.box((.126, .008, .150), (0, y - .073, 1.412), "PAINT_A", .003); K.hinge(mb, (-.062, y - .076, 1.455), None, .026, .030, IRON); K.hinge(mb, (-.062, y - .076, 1.370), None, .026, .030, IRON)
    mb.box((.190, .118, .014), (0, y - .050, 1.536), OLD, .004, rx(-13)); bit(mb, (.180, .012, .030), (0, y - .006, 1.545), OLD)
    turn(mb, [(.020, 0), (.020, .005), (.012, .008)], BRASS, at((.020, y - .077, 1.44), rx(90)), 14); tube(mb, [(.020, y - .083, 1.44), (.020, y - .104, 1.458)], .0045, IRON, 6); K.ball(mb, (.020, y - .108, 1.462), .009, "PAL_SignalRed", 10, 6)
    K.paper(mb, None, .050, .034, 0, "PAL_Paper", .0, 2, at((.020, y - .0772, 1.385), rx(90)))
    tube(mb, spline([(-.040, y - .035, 1.32), (-.044, y - .032, 1.24), (-.036, y - .008, 1.12), (-.036, y - .008, .70), (-.036, y - .010, .34), (-.05, y - .02, .20), (-.07, -.16, .10), (-.08, -.19, -.02)], 3), .0060, "PAL_Rubber", 6)
    for z in (1.05, .62): bit(mb, (.030, .008, .012), (-.036, y - .011, z), GREY)
    s = V((.050, 0, 1.05)); K.stud(mb, s, (1, 0, 0), .006, .030, IRON); _cable(mb, s + V((.004, 0, 0)))
    return mb.build_object(name)


def _cable(mb, p):
    """Ersatzkabel am Haken: drei Windungen, eine Birne schaut heraus (aus: dunkles Glas)."""
    for k in range(4): r = .052 + .005 * math.sin(k * 2.3); tube(mb, [p + V((.005 + .0075 * k, math.sin(a) * r * .85, -.054 - .006 * (k % 2) + math.cos(a) * (r + .010))) for a in [TAU * i / 14 for i in range(14)]], .0045, "PAL_EnamelGreen", 5, closed=True)
    q = p + V((.022, .012, -.112)); tube(mb, [q + UP * .02, q, q + V((.002, .002, -.030))], .0040, "PAL_EnamelGreen", 5); M = at(q + V((.002, .002, -.028)), rx(6))
    turn(mb, [(.0125, -.047), (.0155, -.044), (.0155, -.022), (.0070, -.012), (.0070, .006)], IRON, M, 8, sharp=50); turn(mb, BULB, "PAL_Glass", M, 9, sharp=None)


# ---------------------------------------------------------------------------------------------------------------- Sitzen
def bench_wood(name="SM_Furn_bench_wood"):
    """Gartenbank: zwei Wangen aus Pfosten, Traeger und Armlehne, vier Sitzlatten (Oberkante 0.45 m), Rueckenlehne aus drei Brettern mit Tannen-Ausschnitt,
    Wolldecke ueber der Lehne, Kissen in der Mitte, Emailtasse auf der Armlehne."""
    mb = MeshBuilder(); rng = random.Random(9); K.paint("#5F7F86", WHITE); zt = .45; xl = .62
    for s in (-1, 1):
        x = s * xl; mb.beam((x, -.195, -.30), (x, -.195, .655), .075, .060, mat="PAINT_B", bevel=.007, up=(0, 1, 0)); mb.beam((x, .200, -.30), (x, .200, .40), .075, .060, mat="PAINT_B", bevel=.007, up=(0, 1, 0)); mb.beam((x, .1985, .39), (x, .252, .905), .060, .044, mat="PAINT_B", bevel=.006, up=(0, 1, 0))
        plank(mb, (.050, .340, .070), (x, .002, .352), "PAINT_B", None); plank(mb, (.040, .340, .045), (x, .002, .13), "PAINT_B", None)
        plank(mb, (.092, .440, .026), (x + s * .008, -.020, .668), "PAINT_A", None, rx(-1.0), .007); stud(mb, (x, -.195, .682), UP, .008, .003)
        for y in (-.195, .200): stud(mb, (x + s * .0375, y, .352), (s, 0, 0), .010, .006, GREY); stud(mb, (x + s * .0375, y, .13), (s, 0, 0), .009, .005, GREY)
    plank(mb, (2 * xl - .04, .045, .055), (0, .02, .13), "PAINT_B", None)
    ys = (-.196, -.084, .028, .134)
    for i, (y, w) in enumerate(zip(ys, (.104, .106, .104, .094))):
        plank(mb, (1.50, w, .036), (0, y, zt - .018), (FRESH, FRESH, OLD, FRESH)[i], rng, bevel=.006, wild=.5)
        for s in (-1, 1): [stud(mb, (s * xl + .014 * t, y + .022 * t, zt), UP, .0055, .002) for t in (-1, 1)]
    lean = rx(-5.9); yb = lambda z: .1985 + (z - .39) * .1039 - .024
    for z, w, m in ((.602, .085, "PAINT_A"), (.715, .112, "PAINT_A"), (.835, .100, "PAINT_A")):
        plank(mb, (1.50 - .02 * (z < .7), .022, w), (0, yb(z) - .010, z), m, rng, lean, .006, .5)
        for s in (-1, 1): [stud(mb, (s * xl + .016 * t, yb(z) - .021 - t * .0022, z + .02 * t), (0, -1, 0), .0055, .002) for t in (-1, 1)]
    for x, k in ((-.405, .8), (-.345, 1.0), (-.285, .8)):                                                          # drei Tannen, hell aufgesetzt
        pts = [(-.004, -.034), (.004, -.034), (.004, -.022), (.022, -.022), (.010, -.002), (.017, -.002), (.007, .015), (.012, .015), (0, .036), (-.012, .015), (-.007, .015), (-.017, -.002), (-.010, -.002), (-.022, -.022), (-.004, -.022)]
        slab(mb, [(a * k, b * k) for a, b in pts], .004, "PAINT_B", at((x, yb(.715) - .0205, .715), lean @ rx(90)))
    # Decke ueber der Lehne, Kissen, Tasse
    zz = .891; f, h_ = yb(zz) - .030, yb(zz) + .030; prof = [(yb(.50) - .034, .50), (yb(.60) - .032, .60), (f, zz - .02), (f + .008, zz + .004), (h_ - .008, zz + .004), (h_, zz - .02), (yb(.62) + .034, .66)]
    K.throw(mb, .20, .60, prof, 12, 16, .010, "PAL_WoolRed", lambda i, j: "PAL_WoolCream" if i % 4 == 1 or j % 4 == 1 else None, 2.0, .003, .012)
    M = at((-.015, .058, zt + .008), rz(-5) @ rx(72)); K.cushion(mb, .34, .32, .105, "PAL_WoolOchre", M @ at((0, .150, 0)), 9, 7, .010, lambda i, j: "PAL_WoolCream" if i in (2, 6) else None, seed=3.0, piping="PAL_WoolCream")
    K.mug(mb, (-xl - .006, -.115, .6825), "PAL_EnamelBlue", "PAL_Enamel", 200, .036, .070)
    for p in ((-xl, -.27, 0), (xl + .02, .26, 0), (xl - .02, -.25, 0), (-xl + .02, .26, 0)): tuft(mb, rng, p, .13, 3)
    return mb.build_object(name)


def picnic_table(name="SM_Furn_picnic_table"):
    """Picknicktisch: fuenf Tischbretter, zwei Baenke auf durchgehenden Traegern, gespreizte Beine mit Bolzen, Streben. Karierter Laeufer mit haengenden Enden,
    Krug mit Wiesenblumen, zwei Emailbecher, Brot auf dem Brett, Schale mit Beeren."""
    mb = MeshBuilder(); rng = random.Random(27); K.paint("#7C5B45", WHITE); zt = .78; xl = .62
    for i, w in enumerate((.150, .146, .148, .144, .150)): y = -.304 + .152 * i; plank(mb, (1.80, w, .040), (0, y, zt - .020), (FRESH, FRESH, OLD, FRESH, FRESH)[i], rng, bevel=.006, wild=1.0); [stud(mb, (s * xl + .022 * t, y + .03 * t, zt), UP, .0065, .002, segs=5) for s in (-1, 1) for t in (-1, 1)]
    for s in (-1, 1):
        for i, y in enumerate((.545, .695)): plank(mb, (1.80, .146, .040), (0, s * y, .43), FRESH if (i + s) % 3 else OLD, rng, bevel=.006, wild=1.0); [stud(mb, (q * xl, s * y + .03 * q, .45), UP, .0065, .002, segs=5) for q in (-1, 1)]
    for s in (-1, 1):
        x = s * xl; plank(mb, (.075, .70, .050), (x, 0, .715), "PAINT_A", None, bevel=.007); plank(mb, (.045, 1.40, .080), (x + s * .0415, 0, .370), "PAINT_A", None, bevel=.007)
        for t in (-1, 1):
            mb.beam((x - s * .003, t * .285, -.30), (x - s * .003, t * .150, .690), .085, .044, mat="PAINT_A", bevel=.007, up=(1, 0, 0)); y = t * .1935
            for dz in (-.02, .02): cyl(mb, (x + s * .058, y + t * dz * .5, .37 + dz), (x + s * .070, y + t * dz * .5, .37 + dz), .010, None, IRON, 6, smooth=False)
            turn(mb, [(.013, 0), (.013, .004), (.008, .008)], IRON, at((x + s * .064, t * .66, .37), ry(90 * s)), 8)
        mb.beam((x - s * .030, 0, .395), (s * .11, 0, .690), .055, .040, mat="PAINT_A", bevel=.006); 
    plank(mb, (.34, .080, .040), (0, 0, .718), "PAINT_A", None, bevel=.006)
    # Laeufer: quer ueber den Tisch, Karo
    e = .396; prof = [(-e - .010, zt - .170), (-e - .008, zt - .082)] + [(-e + 2 * e * k / 9, zt + .006) for k in range(10)] + [(e + .008, zt - .082), (e + .010, zt - .170)]      # gleich lange Stuecke: Knick faellt genau auf die Tischkante
    K.throw(mb, -.30, .36, prof, 10, 13, .006, "PAL_WoolCream", lambda i, j: "PAL_WoolRed" if (i + j) % 2 == 0 else None, 1.0, .0012, .016)
    z = zt + .0105
    # Krug mit Blumen
    c = V((.06, .10, z)); turn(mb, [(0, 0), (.050, 0), (.055, .006), (.063, .050), (.060, .095), (.042, .140), (.040, .165), (.047, .182), (.043, .182), (.036, .165), (.036, .150), (0, .150)], "PAL_EnamelBlue", at(c), 14)
    turn(mb, [(.0475, .178), (.0495, .182), (.0475, .186), (.044, .184)], "PAL_Enamel", at(c), 14); tube(mb, [c + V(q) for q in spline([(-.040, 0, .160), (-.082, 0, .160), (-.090, 0, .110), (-.060, 0, .060)], 3)], .0060, "PAL_EnamelBlue", 7)
    for k in range(7):
        a = 2.4 * k; r = .030 + .012 * (k % 3); h = .25 + .035 * ((k * 5) % 4); p0 = c + polar(a, .010, .150); p1 = c + polar(a, .024, .205); p2 = c + polar(a, r * 2.2, h); tube(mb, [p0, p1, p2], .0022, "PAL_Leaf", 4); n = (polar(a, .6) + UP).normalized(); m = ("PAL_FlowerWhite", "PAL_FlowerYellow", "PAL_FlowerViolet")[k % 3]
        Mf = at(p2, n.to_track_quat("Z", "Y").to_matrix()); turn(mb, [(.003, -.003), (.022, .003), (.004, .005)], m, Mf, 8, sharp=None, wob=.22, rng=rng); K.ball(mb, p2 + n * .005, .0065, "PAL_FlowerYellow" if m != "PAL_FlowerYellow" else "PAL_Bark", 5, 3)
    for k in range(6): a = 1.05 * k + .4; d = polar(a); mb.strip([c + d * .020 + UP * .165, c + d * .055 + UP * .235, c + d * .115 + UP * .225], (-d.y, d.x, 0), .075, k % 4, "PAL_LeafBush", (.6, 1.1), (d + UP).normalized())
    K.mug(mb, (-.16, -.20, z), "PAL_Enamel", "PAL_EnamelRed", 215, segs=10); K.mug(mb, (.27, .23, z), "PAL_Enamel", "PAL_EnamelBlue", 40, segs=10)
    # Brot auf dem Brett mit Messer, Beerenschale
    B = at((-.62, -.03, zt), rz(14)); slab(mb, [(-.17, -.085), (.12, -.085), (.135, -.06), (.135, -.022), (.205, -.016), (.212, 0), (.205, .016), (.135, .022), (.135, .06), (.12, .085), (-.17, .085), (-.18, .07), (-.18, -.07)], .016, RED, B, .003)
    turn(mb, [(0, -.105), (.030, -.095), (.046, -.065), (.050, -.010), (.049, .050), (.047, .052, "PAL_Batter"), (0, .052)], "PAL_Crust", B @ at((-.050, .012, .052), ry(90)) @ Matrix.Diagonal((.86, 1, 1, 1)), 12, sharp=60)
    for k in range(3): bit(mb, (.009, .046, .006), (B @ V((-.120 + .040 * k, .012, (.0905, .0935, .0940)[k])))[:], "PAL_Batter", rz(14 + 24))
    turn(mb, [(0, -.006), (.045, -.006), (.049, 0), (.045, .006), (0, .006)], "PAL_Batter", B @ at((.046, .010, .0225), rx(3)) @ Matrix.Diagonal((.86, 1, 1, 1)), 14, sharp=60)
    slab(mb, [(-.10, -.010), (.04, -.012), (.062, 0), (.04, .006), (-.10, .006)], .002, "PAL_Steel", B @ at((.03, -.062, .0165)), 0.0); cyl(mb, B @ V((-.075, -.064, .022)), B @ V((-.165, -.064, .022)), .0075, None, DARK, 8)
    c = V((.60, .06, zt)); turn(mb, [(0, 0), (.045, 0), (.050, .008), (.090, .040), (.098, .056), (.094, .057), (.082, .042), (0, .038)], "PAL_EnamelGreen", at(c), 14)
    for k in range(10): r = .0215 * math.sqrt(k); K.ball(mb, c + polar(2.4 * k, r, .049 + .012 * (1 - r / .075)), .0135, ("PAL_SignalRed", "PAL_BerryBlue", "PAL_SignalRed")[k % 3], 6, 3)
    for q in (V((.47, -.10, zt + .011)), V((.50, -.135, zt + .011))): K.ball(mb, q, .0125, "PAL_SignalRed", 6, 3)
    for sx in (-1, 1):
        for sy in (-1, 1): tuft(mb, rng, (sx * xl, sy * .30, 0), .14, 3)
    return mb.build_object(name)


YARD = [fence_wood, fence_gate, fence_gate_leaf, path_stones, path_gravel, lamp_post, lamp_mast, string_bulb, bench_wood, picnic_table]
