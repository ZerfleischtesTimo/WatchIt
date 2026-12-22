"""Sammelstellen «Felsbrocken» und «liegender Stamm» sowie Ufer- und Waldboden-Dekor (Durchsicht 22.12.2026).
Anlass: Im Spiel sahen die abbaubaren Brocken und Staemme wie Deko aus (sie nutzten SM_Env_RockB und SM_Env_LogA).
  SM_Res_Boulder      Brocken mit heller Quarzader, frischen Bruchflaechen und losen Splittern am Fuss (Spitzhacke)
  SM_Res_FallenTree   umgestuerzter Stamm mit Wurzelteller, Axtkerbe, Spaenen, Aststummeln, gesaegtem Ende (Axt)
  SM_Env_ReedClump    grosse Schilfinsel aus drei Bueschen (Pivot = Wasserspiegel wie SM_Env_ReedsA/B)
  SM_Env_ShoreStonesA/B  flache, runde Kiesel in Gruppen (reichen PEBBLE_SINK unter den Pivot: Ufer und Hang)
  SM_Env_MushroomRing Hexenring aus kleinen hellen Pilzen
Jede Funktion gibt ein Objekt zurueck: Meter, Z-up, Front -Y, nur PAL_*-Material, alle Inseln geschlossen und flach
schattiert. Aufruf ueber tools/blender/export_deco.py."""
import math, random
from mathutils import Vector
from stylekit import MeshBuilder
from assets_style import _island
from assets_nature import _stick, _polys, _ring, _settle, _limb, _shroom, _leaf, X_, Y_
from assets_stone import chip_stone, moss_pad, fit_box
import assets_pond as AP

UP = Vector((0, 0, 1))

def _centre(ob):
    """Pivot in die Mitte der Ausdehnung (X, Y) legen."""
    vs = ob.data.vertices
    cx = (min(v.co.x for v in vs) + max(v.co.x for v in vs)) / 2; cy = (min(v.co.y for v in vs) + max(v.co.y for v in vs)) / 2
    for v in vs: v.co.x -= cx; v.co.y -= cy
    return ob

# --- Sammelstelle Felsbrocken ----------------------------------------------------------------
BOULDER_BOX = (-0.65, 0.65, -0.60, 0.60, 0.0, 0.90)      # Aussenmasse = Kollisionsquader in tuning.json (interact.node_placeholder.boulder)
ROCK = ("PAL_RockDark", "PAL_Rock", "PAL_Ash")
QUARTZ = ("PAL_Rope", "PAL_CrateStencil", "PAL_CrateStencil")

def res_boulder(name="SM_Res_Boulder", seed=5):
    """Abbaubarer Felsbrocken, 1.3 x 1.2 x 0.9 m. Unterschied zum Dekor-Felsen SM_Env_RockA/B: ein gedrungener Brocken, den
    zwei helle Quarzadern schraeg durchziehen (jede Ader ist eine eigene Gesteinsscheibe zwischen zwei Bloecken, alle an
    denselben Ebenen geschnitten: nichts durchdringt sich); der Teil rechts der grossen Ader ist an ihr verrutscht
    (Bruchkante). Rechts lehnt ein niedriger Block mit duenner Ader, am Fuss liegen lose Splitter, zwei davon aus Quarz.
    Front -Y: die Adern laufen ueber die Vorderseite und den Kopf."""
    mb = MeshBuilder(); V = Vector; g = 0.004
    jn = V((0.80, 0.25, 0.52)).normalized(); jc = V((-0.02, 0.0, 0.40)); t1 = 0.06        # Ader 1: schraeg durch den Brocken
    kn = V((-0.34, 0.80, 0.50)).normalized(); kc = V((-0.40, 0.14, 0.36)); t2 = 0.04      # Ader 2: quer durch den grossen Teil
    mn = V((0.95, 0.12, 0.28)).normalized(); mc = V((0.24, 0.0, 0.3))                     # Kluft zum niedrigen Block rechts
    slide = jn.cross(V((0, 0, 1))).normalized() * 0.07                                    # der rechte Teil ist an Ader 1 waagrecht verrutscht
    def part(mats, cuts, dark, slip=None):
        # Jeder Teil ist derselbe Rohbrocken (gleicher Startwert), nur an anderen Ebenen beschnitten: die Teile schliessen
        # buendig aneinander, die Adern liegen in der Oberflaeche und stehen nicht vor.
        chip_stone(mb, random.Random(seed), (-0.16, 0.0), (1.12, 1.16, 0.95), cuts=16, yaw=0.3, keep=(0.58, 0.86), taper=(0.5, 0.85), lean=(0.04, -0.06),
                   mats=mats, dark=dark, world_cuts=cuts + [(mc - mn * 0.01, mn)], slip=slip)
    part(ROCK, [(jc - jn * (t1 / 2 + g), jn), (kc - kn * (t2 / 2 + g), kn)], 0.22)                      # vorn links
    part(ROCK, [(jc - jn * (t1 / 2 + g), jn), (kc + kn * (t2 / 2 + g), -kn)], 0.22)                     # hinten links
    part(QUARTZ, [(jc - jn * (t1 / 2 + g), jn), (kc - kn * (t2 / 2), -kn), (kc + kn * (t2 / 2), kn)], 0.0)   # Ader 2
    part(ROCK, [(jc + jn * (t1 / 2 + g), -jn)], 0.3, slip=slide)                                        # rechts oben, verrutscht
    part(QUARTZ, [(jc + jn * (t1 / 2), jn), (jc - jn * (t1 / 2), -jn)], 0.0)                            # Ader 1
    # niedriger Block rechts, an der Kluft angelehnt, mit eigener duenner Ader
    pn = V((0.15, 0.85, 0.5)).normalized(); pc = V((0.45, -0.05, 0.25)); t3 = 0.035
    def low(mats, cuts, dark):
        chip_stone(mb, random.Random(seed + 7), (0.50, -0.04), (0.62, 0.86, 0.56), cuts=9, yaw=-0.5, keep=(0.6, 0.88), lean=(-0.06, 0.16), mats=mats,
                   dark=dark, world_cuts=cuts + [(mc + mn * 0.01, -mn)])
    low(ROCK, [(pc - pn * (t3 / 2 + g), pn)], 0.3); low(ROCK, [(pc + pn * (t3 / 2 + g), -pn)], 0.3)
    low(QUARTZ, [(pc + pn * (t3 / 2), pn), (pc - pn * (t3 / 2), -pn)], 0.0)
    rng = random.Random(seed + 1)
    # lose Stuecke am Fuss: zwei Quarzsplitter, vier graue Brocken
    for x, y, sz, mats in ((0.34, -0.72, (0.30, 0.22, 0.17), ROCK), (0.02, -0.76, (0.16, 0.12, 0.10), QUARTZ), (-0.52, -0.70, (0.22, 0.17, 0.13), ROCK),
                           (0.80, -0.56, (0.13, 0.11, 0.08), QUARTZ), (-0.80, 0.44, (0.18, 0.14, 0.11), ROCK), (-0.24, -0.76, (0.12, 0.10, 0.07), ROCK)):
        chip_stone(mb, rng, (x, y), sz, cuts=4, lean=(rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2)), mats=mats, dark=0.4 if mats is ROCK else 0.0)
    return fit_box(mb.build_object(name), *BOULDER_BOX)

# --- Sammelstelle liegender Stamm ------------------------------------------------------------
def res_fallen_tree(name="SM_Res_FallenTree", seed=7):
    """Abbaubarer, umgestuerzter Stamm entlang X, ca. 2.4 x 0.75 x 0.62 m. Unterschied zum Dekor-Stamm SM_Env_LogA: links der
    hochgeklappte Wurzelteller (Erdscheibe mit sechs abgerissenen Wurzeln), in der Mitte eine helle Axtkerbe als sauberes V mit
    Spaenen am Boden, rechts das sauber gesaegte Ende mit Jahresringen (Rinde, Splint, Kern), drei Aststummel mit heller
    Bruchflaeche, ein Moospolster. Rinde in Feldern heller und dunkler. Unterkante 3 cm im Boden."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 8; ph = math.tau / 16; B, Bd, F = "PAL_Bark", "PAL_WoodDark", "PAL_WoodFresh"
    # Stationen: x, Radius, y-Versatz. Die Achse liegt auf Hoehe des Radius (der Stamm ruht auf dem Mantel).
    st = [(-0.92, 0.275, 0.0), (-0.62, 0.215, 0.015), (-0.12, 0.20, -0.01), (0.06, 0.20, -0.012), (0.27, 0.198, -0.01), (0.35, 0.197, -0.008),
          (0.80, 0.18, 0.012), (1.30, 0.165, 0.0)]
    KERF = 4                                                                    # Station mit dem Kerbengrund
    cen = lambda i: Vector((st[i][0], st[i][2], st[i][1]))
    rings = [_ring(cen(i), Y_, UP, n, st[i][1], ph, rng, 0.03) for i in range(len(st))]
    # Axtkerbe als sauberes V quer zum Stamm: zwei ebene Schnittflaechen treffen sich im Kerbengrund (Sehne durch den Ring KERF,
    # rund 45 % tief). Von oben gesehen ist die Kerbe eine Linse: ihre Ecken (K0, K3) liegen auf dem Mantel, die oberen Ecken
    # der Nachbarringe (1, 2) bilden den Rand. Flache Seite links (Hieb von schraeg oben), steile Seite rechts.
    KR = rings[KERF]; cK = cen(KERF)
    for k, deg in ((0, 6.0), (3, 174.0)):
        rr = (KR[k] - cK).length; KR[k] = cK + Y_ * (math.cos(math.radians(deg)) * rr) + UP * (math.sin(math.radians(deg)) * rr)
    for k in (1, 2): KR[k].z = KR[0].z + (KR[3].z - KR[0].z) * (KR[k].y - KR[0].y) / (KR[3].y - KR[0].y)
    for p in rings[-1]: p.x += (p.z - st[-1][1]) * 0.12                          # leicht schraeger Saegeschnitt
    verts = [p for r in rings for p in r]; faces = []
    krng = random.Random(seed + 3)                                              # Rindenfelder um die Kerbe wuerfeln fuer sich (Rest bleibt wie zuvor)
    for j in range(len(rings) - 1):
        for k in range(n):
            a, b = j * n + k, j * n + (k + 1) % n; c, d = b + n, a + n          # Feld a, b (Ring j), c, d (Ring j + 1)
            bark = lambda: Bd if (krng if j in (KERF - 1, KERF) and k in (7, 0, 1, 2, 3) else rng).random() < 0.22 else B
            if j == KERF - 1 and k == 0: faces += [((a, b, d), bark()), ((b, c, d), F)]
            elif j == KERF - 1 and k == 2: faces += [((a, c, d), F), ((a, b, c), bark())]
            elif j == KERF and k == 0: faces += [((a, b, c), F), ((a, c, d), bark())]
            elif j == KERF and k == 2: faces += [((a, b, d), F), ((b, c, d), bark())]
            elif j in (KERF - 1, KERF) and k == 1: faces.append(((a, b, c, d), F))
            else: faces.append(((a, b, c, d), bark()))
    # gesaegtes Ende: Rindenrand, Splint, Kern
    last = (len(rings) - 1) * n; c1 = sum(rings[-1], Vector()) / n; i0 = len(verts)
    verts += [c1 + (p - c1) * 0.86 for p in rings[-1]] + [c1 + (p - c1) * 0.52 for p in rings[-1]] + [c1 + (p - c1) * 0.22 for p in rings[-1]]
    for r, (base, mat) in enumerate(((last, B), (i0, "PAL_Rope"), (i0 + n, F))):
        nxt = i0 + r * n
        for k in range(n): faces.append(((base + k, base + (k + 1) % n, nxt + (k + 1) % n, nxt + k), mat))
    faces.append((list(range(i0 + 2 * n, i0 + 3 * n)), "PAL_Rope"))
    faces.append((list(range(n))[::-1], "PAL_Dirt"))                           # Wurzelende (steckt im Wurzelteller)
    _island(mb, verts, faces)
    # Wurzelteller: Erdscheibe quer zum Stamm, unten am Boden gekappt
    c0 = cen(0); pr = lambda a: 0.36 * (1 + 0.16 * math.sin(a * 3 + 1.0) + rng.uniform(-0.06, 0.06))
    pa = _ring(c0 + X_ * 0.03, Y_, UP, 7, pr, 0.2); pb = [c0 - X_ * 0.10 + (p - c0 - X_ * 0.03) * 0.86 + X_ * rng.uniform(-0.02, 0.02) for p in pa]
    for p in pa + pb: p.z = max(p.z, -0.03)
    pv = pa + pb; pf = [(list(range(7))[::-1], "PAL_Dirt"), (list(range(7, 14)), "PAL_Dirt")]
    pf += [((k, (k + 1) % 7, 7 + (k + 1) % 7, 7 + k), "PAL_Dirt") for k in range(7)]
    _island(mb, pv, pf)
    for deg, ln, r0 in ((75, 0.50, 0.075), (128, 0.44, 0.06), (25, 0.46, 0.065), (178, 0.42, 0.06), (-22, 0.36, 0.055), (232, 0.30, 0.05), (300, 0.28, 0.05)):
        a = math.radians(deg + rng.uniform(-8, 8)); rad = Y_ * math.cos(a) + UP * math.sin(a)   # Wurzeln ragen aus der Scheibe, nach hinten gebogen
        p0 = c0 - X_ * 0.02 + rad * 0.10; p1 = c0 - X_ * 0.17 + rad * (ln * 0.62); p2 = c0 - X_ * rng.uniform(0.12, 0.30) + rad * ln + UP * rng.uniform(-0.05, 0.05)
        for p in (p1, p2): p.z = max(p.z, 0.03)
        _limb(mb, [p0, p1, p2], (r0, r0 * 0.7, r0 * 0.34), segs=4, mat=B if deg % 2 else Bd, roll=rng.uniform(0, 1.5))
    # Aststummel mit heller Bruchflaeche
    for i, ang, ln, rs in ((2, 62, 0.22, 0.05), (6, 118, 0.30, 0.045), (6, 35, 0.14, 0.04)):
        c = cen(i) + X_ * (0.12 if i == 6 else -0.2); a = math.radians(ang)
        d = (Y_ * math.cos(a) + UP * math.sin(a) + X_ * rng.uniform(0.2, 0.4)).normalized()
        _limb(mb, [c, c + d * (st[i][1] + ln * 0.5), c + d * (st[i][1] + ln) + UP * rng.uniform(-0.03, 0.04)], (rs * 1.5, rs, rs * 0.75), segs=4, mat=B, roll=0.4)
    # Spaene unter der Kerbe (liegen am Boden)
    for x, y, L, yaw in ((0.20, -0.33, 0.10, 0.5), (0.36, -0.30, 0.08, 2.1), (0.10, 0.31, 0.09, 4.0), (0.30, 0.34, 0.07, 1.2), (0.44, -0.36, 0.06, 3.0)):
        d = Vector((math.cos(yaw), math.sin(yaw), 0)); s = Vector((-d.y, d.x, 0)); c = Vector((x, y, 0.0))
        _polys(mb, [c - d * L / 2 - s * (L * 0.3), c + d * L / 2 - s * (L * 0.2), c + s * (L * 0.35), c + UP * 0.03 + d * (L * 0.1)],
               [(0, 2, 1), (0, 1, 3), (1, 2, 3), (2, 0, 3)], F)
    # Moos auf dem Ruecken beim Wurzelende
    kt = max(range(n), key=lambda k: rings[1][k].z + rings[1][(k + 1) % n].z)
    moss_pad(mb, [rings[1][kt], rings[1][(kt + 1) % n], rings[2][(kt + 1) % n], rings[2][kt]], lift=0.018, sink=0.02, shrink=0.86, rng=rng)
    return _centre(_settle(mb.build_object(name), sink=0.03))

# --- Schilfinsel -----------------------------------------------------------------------------
def reed_clump(name="SM_Env_ReedClump", seed=31):
    """Grosse Schilfinsel, ca. 1.5 m breit und bis 1.9 m hoch: drei Buesche verschiedener Hoehe (hoch, mittel, niedrig mit
    geknickten Halmen), zusammen 20 Blaetter und 5 Rohrkolben. Fuellt das Ufer mit weniger Instanzen als SM_Env_ReedsA/B.
    Pivot = Wasserspiegel Mitte, die Halme reichen AP.WATER_DEPTH darunter."""
    rng = random.Random(seed); mb = MeshBuilder(); D = AP.WATER_DEPTH
    for cx, cy, n, hlo, hhi, tails, bent in ((0.0, 0.10, 8, 1.35, 1.75, ((0.6, 1.92), (3.4, 1.70)), 0), (0.50, -0.14, 6, 1.0, 1.35, ((1.9, 1.48), (5.0, 1.30)), 1),
                                             (-0.46, -0.18, 6, 0.6, 0.95, ((4.2, 1.05),), 2)):
        y0 = rng.uniform(0, math.tau); c = Vector((cx, cy, 0))
        for i in range(n):
            a = y0 + i / n * math.tau + rng.uniform(-0.25, 0.25); d = Vector((math.cos(a), math.sin(a), 0))
            foot = c + d * rng.uniform(0.04, 0.2) - UP * D; mat = ("PAL_Leaf", "PAL_Fern", "PAL_Leaf", "PAL_GrassDry")[i % 4]
            if i < bent:
                AP._bent_blade(mb, foot, d, rng.uniform(0.45, 0.6), rng.uniform(0.075, 0.09), rng.uniform(0.12, 0.2), mat, "PAL_GrassDry", rng)
            else:
                AP._blade(mb, foot, d, rng.uniform(hlo, hhi), rng.uniform(0.075, 0.095), rng.uniform(0.14, 0.42), mat, wide_at=rng.uniform(0.38, 0.5))
        for a, hh in tails:
            d = Vector((math.cos(a), math.sin(a), 0))
            AP._cattail(mb, c + d * 0.09 - UP * D, d, hh, rng.uniform(0.06, 0.2), rng, head=0.25, r=0.04)
    return _centre(mb.build_object(name))

# --- Kiesel ----------------------------------------------------------------------------------
PEBBLE_SINK = 0.12     # m: so tief reichen die Kiesel unter den Pivot (Uferboeschung, Hang)
GREY, DARK, WARM, PALE = ("PAL_RockDark", "PAL_Rock", "PAL_Ash"), ("PAL_RockDark", "PAL_RockDark", "PAL_Rock"), \
                         ("PAL_WoodDark", "PAL_WoodWeathered", "PAL_Rope"), ("PAL_Rock", "PAL_Ash", "PAL_CrateStencil")

def _pebble(mb, rng, x, y, rx, ry, h, mats=GREY, n=6, yaw=None):
    """Flacher, rund geschliffener Kiesel als eine Insel: Fuss PEBBLE_SINK im Boden, breiteste Stelle bei einem Drittel der
    Hoehe, darueber eine eingezogene Schulter und eine flach gewoelbte Kuppe (leicht geneigt). mats = (Fuss, Flanke, Kuppe).
    Rueckgabe: Punkte der Schulter (fuer ein Moospolster)."""
    yaw = rng.uniform(0, math.tau) if yaw is None else yaw; c = Vector((x, y, 0)); tx, ty = rng.uniform(-0.12, 0.12), rng.uniform(-0.12, 0.12)
    jit = [rng.uniform(0.9, 1.1) for _ in range(n)]
    def row(f, z, tilt=0.0):
        out = []
        for k in range(n):
            a = k / n * math.tau; px, py = math.cos(a) * rx * f * jit[k], math.sin(a) * ry * f * jit[k]
            q = Vector((px * math.cos(yaw) - py * math.sin(yaw), px * math.sin(yaw) + py * math.cos(yaw), 0))
            out.append(c + q + UP * (z + tilt * (q.x * tx + q.y * ty)))
        return out
    rows = [row(0.86, -PEBBLE_SINK), row(1.0, h * 0.34, 0.5), row(0.62, h * 0.86, 1.0)]
    verts = [p for r in rows for p in r] + [c + UP * h]; top = len(verts) - 1; faces = [(list(range(n))[::-1], mats[0])]
    for j, m in ((0, mats[1]), (1, mats[2])):
        for k in range(n):
            a, b = j * n + k, j * n + (k + 1) % n
            faces.append(((a, b, b + n, a + n), mats[0] if (j == 0 and k % 3 == 0) else m))
    faces += [((2 * n + k, 2 * n + (k + 1) % n, top), mats[2]) for k in range(n)]
    _island(mb, verts, faces)
    return rows[2]

def shore_stones(name="SM_Env_ShoreStonesA", variant="A", seed=3):
    """Kiesel-Gruppe fuers Ufer: flache, rund geschliffene Steine statt der kantigen Bruchsteine (SM_Env_PondStones).
    A: lockerer Bogen aus 7 Kieseln (0.14 bis 0.5 m), ca. 1.3 x 0.9 m, der groesste mit Moos.
    B: 4 grosse, flache Trittsteine und 2 kleine, ca. 1.0 x 0.8 m.
    Graue, dunkle, warmbraune und ein heller Kiesel gemischt. Pivot Boden-Mitte, Steine reichen PEBBLE_SINK darunter."""
    rng = random.Random(seed); mb = MeshBuilder()
    if variant == "A":
        rows = ((-0.02, 0.04, 0.26, 0.20, 0.15, GREY, 6, True), (0.36, 0.18, 0.17, 0.13, 0.10, WARM, 6, False), (-0.40, 0.12, 0.19, 0.14, 0.09, DARK, 6, False),
                (0.20, -0.26, 0.13, 0.10, 0.07, PALE, 5, False), (-0.24, -0.27, 0.11, 0.085, 0.06, GREY, 5, False), (0.58, -0.08, 0.09, 0.07, 0.05, DARK, 5, False),
                (-0.60, -0.12, 0.08, 0.065, 0.045, WARM, 5, False))
    else:
        rows = ((-0.20, 0.10, 0.27, 0.21, 0.10, DARK, 6, False), (0.25, 0.14, 0.22, 0.17, 0.12, GREY, 6, True), (0.06, -0.24, 0.20, 0.15, 0.08, WARM, 6, False),
                (-0.34, -0.22, 0.13, 0.10, 0.07, PALE, 5, False), (0.42, -0.17, 0.09, 0.07, 0.05, GREY, 5, False), (-0.02, 0.33, 0.075, 0.06, 0.04, DARK, 5, False))
    for x, y, rx, ry, h, mats, n, moss in rows:
        sh = _pebble(mb, rng, x, y, rx, ry, h, mats, n)
        if moss: moss_pad(mb, sh[:3] + [Vector((x, y, h))], lift=0.022, sink=0.012, shrink=0.9, rng=rng)
    return _centre(mb.build_object(name))

# --- Hexenring -------------------------------------------------------------------------------
def mushroom_ring(name="SM_Env_MushroomRing", seed=17):
    """Hexenring: 9 kleine, helle Pilze (Hut 6 bis 11 cm, bis 12 cm hoch) auf einem unregelmaessigen Kreis von ca. 0.9 m,
    mit einer Luecke; zwei stehen als Paar. Hueten hellbraun mit heller Unterseite: liest sich neben den roten
    SM_Env_MushroomsA als eigene Art."""
    rng = random.Random(seed); mb = MeshBuilder(); R = 0.42; y0 = rng.uniform(0, math.tau); k = 0
    for i in range(10):
        if i == 6: continue                                                    # Luecke im Ring
        a = y0 + i / 10 * math.tau + rng.uniform(-0.12, 0.12); r = R * rng.uniform(0.9, 1.1); big = i % 3 == 0
        h = rng.uniform(0.09, 0.12) if big else rng.uniform(0.05, 0.08); cr = rng.uniform(0.046, 0.056) if big else rng.uniform(0.03, 0.04)
        _shroom(mb, rng, math.cos(a) * r, math.sin(a) * r, h, cr, "PAL_Rope" if k % 4 else "PAL_WoodWeathered"); k += 1
        if i == 2: _shroom(mb, rng, math.cos(a + 0.2) * (r - 0.07), math.sin(a + 0.2) * (r - 0.07), 0.045, 0.028, "PAL_Rope")
    return _centre(mb.build_object(name))

BUILD = {"SM_Res_Boulder": res_boulder, "SM_Res_FallenTree": res_fallen_tree, "SM_Env_ReedClump": reed_clump,
         "SM_Env_ShoreStonesA": lambda: shore_stones("SM_Env_ShoreStonesA", "A", seed=3),
         "SM_Env_ShoreStonesB": lambda: shore_stones("SM_Env_ShoreStonesB", "B", seed=9), "SM_Env_MushroomRing": mushroom_ring}

# Tri-Budgets (Obergrenzen); der Validator liest diese Tabelle als Text (validate_models.py, BUDGET_SOURCES)
BUDGET = {"SM_Res_Boulder": 640, "SM_Res_FallenTree": 520, "SM_Env_ReedClump": 200, "SM_Env_ShoreStonesA": 260, "SM_Env_ShoreStonesB": 230,
          "SM_Env_MushroomRing": 150}
# Unterkante je Modell (min, max) fuer die Pruefung im Export
GROUND = {"SM_Env_ReedClump": (-AP.WATER_DEPTH - 0.01, 0.03), "SM_Env_ShoreStonesA": (-PEBBLE_SINK - 0.01, 0.0),
          "SM_Env_ShoreStonesB": (-PEBBLE_SINK - 0.01, 0.0)}
