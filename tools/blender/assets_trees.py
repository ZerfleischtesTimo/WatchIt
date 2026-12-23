"""Baeume, Jungbaeume und Straeucher aus runden Staemmen und Zweig-Karten (tools/textures/gen_foliage.py). Pivot Boden-Mitte, Stammfuss
SINK unter dem Boden. Aufruf ueber export_trees.py. Je Baum zwei Materialien (Rinde, Zweige), damit der Wald wenig Zeichenaufrufe braucht.
Laub-Normalen zeigen von der Kronenmitte nach aussen: die Krone wird weich beleuchtet, nicht je Karte."""
import math, random
import bmesh
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
import surfacekit as surf
from assets_stone import island

SINK = 0.18; UP = Vector((0, 0, 1))
polar = lambda a, r=1.0, z=0.0: Vector((math.cos(a) * r, math.sin(a) * r, z))

def tube(mb, pts, radii, segs=8, mat="PAL_Bark", rng=None, rough=0.0, flare=None, cap=None):
    """Runder Stamm oder Ast entlang der Punkte (glatt schattiert, geschlossen; letzter Radius 0 = Spitze). rough = Unruhe des Umfangs,
    flare(j, winkel) = Zusatzfaktor je Ring (Wurzelanlauf), cap = Material der Schnittflaeche oben."""
    P = [Vector(p) for p in pts]; tb = bmesh.new(); rings = []; n = len(P); mi = mb._mat_index(mat); ci = mb._mat_index(cap) if cap else mi; wob = [1 + (rng.uniform(-rough, rough) if rng else 0) for _ in range(segs)]
    side = None
    for j, p in enumerate(P):
        d = (P[min(j + 1, n - 1)] - P[max(j - 1, 0)]).normalized(); side = (side - d * side.dot(d)).normalized() if side else (d.orthogonal().normalized() if abs(d.z) < .9 else (Vector((1, 0, 0)) - d * d.x).normalized())
        q = d.cross(side)
        if radii[j] <= 1e-4: rings.append([tb.verts.new(p)]); continue
        ring = []
        for k in range(segs):
            a = k / segs * math.tau; r = radii[j] * wob[k] * (1 + (rng.uniform(-rough, rough) * .5 if rng else 0)) * (flare(j, a) if flare else 1); ring.append(tb.verts.new(p + side * math.cos(a) * r + q * math.sin(a) * r))
        rings.append(ring)
    for a, b in zip(rings[:-1], rings[1:]):
        for k in range(segs):
            k1 = (k + 1) % segs; f = tb.faces.new((a[k], a[k1], b[0]) if len(b) == 1 else (a[k], a[k1], b[k1], b[k])); f.smooth = True; f.material_index = mi
    tb.faces.new(rings[0][::-1]).material_index = mi
    if len(rings[-1]) > 1: f = tb.faces.new(rings[-1]); f.material_index = ci
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces); tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)

def bend(pts, z):
    for a, b in zip(pts[:-1], pts[1:]):
        if z <= b[2]: return Vector(a).lerp(Vector(b), max(0.0, (z - a[2]) / (b[2] - a[2])))
    return Vector(pts[-1])

def trunk(mb, rng, axis, r, top, segs=10, mat="PAL_Bark", roots=5, reach=.42, steps=7):
    """Stamm mit Wurzelanlauf: am Boden rund `roots` Wurzelruecken, die nach 0.5 m im Stamm aufgehen."""
    ph = rng.uniform(0, math.tau); zs = [-SINK, 0.02, .16, .42, .9] + [.9 + (top - .9) * ((i + 1) / steps) ** .9 for i in range(steps)]
    f0 = {0: 1.0, 1: .80, 2: .42, 3: .13, 4: .03}; H = axis[-1][2]
    def fl(j, a): return 1 + f0.get(j, 0) * (.35 + reach / .42 * (.5 + .5 * math.cos((a - ph) * roots)) ** 1.6 * (1 + .3 * math.sin(a * 2 + ph)))
    rad = [r * max(0.0, 1 - max(z, 0) / H) ** .75 for z in zs]
    tube(mb, [bend(axis, max(z, 0)) + Vector((0, 0, min(z, 0))) for z in zs] + [Vector(axis[-1])], rad + [0.0], segs, mat, rng, .045, fl)
    return lambda z: r * max(0.0, 1 - max(z, 0) / H) ** .75

def dead_twigs(mb, rng, axis, rad, z0, z1, n, ln=(.35, .9), mat="PAL_Bark"):
    a = rng.uniform(0, math.tau)
    for i in range(n):
        z = z0 + (z1 - z0) * (i + rng.random()) / n; a += rng.uniform(1.6, 2.9); d = polar(a); L = rng.uniform(*ln); p = bend(axis, z) + d * rad(z) * .6
        tube(mb, [p, p + d * L * .55 + UP * L * rng.uniform(-.1, .12), p + d * L + UP * L * rng.uniform(-.28, .1)], [.024, .014, .0], 4, mat)

# hoehe, achse, stammradius, krone (z unten, oben), etagen, radius (unten, oben, form), aeste, haengen (unten, oben), luecken
FIRS = {"A": dict(seed=11, axis=[(0, 0, 0), (.07, .03, 3.9), (-.08, .10, 11.1)], r=.24, crown=(2.7, 10.35), whorls=21, R=(2.15, .50, .82), n=(7, 4), droop=(.42, .10), gap=.07, up=.10, twigs=9),
        "B": dict(seed=23, axis=[(0, 0, 0), (-.04, .05, 3.2), (.08, -.06, 14.0)], r=.30, crown=(2.0, 13.1), whorls=25, R=(3.10, .58, .84), n=(8, 4), droop=(.40, .08), gap=.05, up=.12, twigs=9),
        "C": dict(seed=37, axis=[(0, 0, 0), (.10, .02, 2.4), (.55, .10, 8.0)], r=.17, crown=(1.7, 7.4), whorls=16, R=(1.60, .42, .88), n=(6, 4), droop=(.48, .12), gap=.16, up=.10, twigs=8)}

def fir(name="SM_Env_FirA", variant="A", mat="PAL_FirBough", spec=None):
    """Tanne: Etagen haengender Aeste aus geknickten Zweig-Karten, unten alt, lang und dunkel, oben jung und hell. Duerre Aeste im kahlen Stamm."""
    v = spec or FIRS[variant]; rng = random.Random(v["seed"]); mb = MeshBuilder(); ax = v["axis"]; H = ax[-1][2]; z0, z1 = v["crown"]; R0, R1, p = v["R"]
    rad = trunk(mb, rng, ax, v["r"], H * .93, segs=10 if H > 5 else 7, roots=v.get("roots", 5))
    if v["twigs"]: dead_twigs(mb, rng, ax, rad, z0 * .42, z0 + 1.2, v["twigs"])
    yaw = rng.uniform(0, math.tau); W = v["whorls"]
    for i in range(W):
        t = i / (W - 1); z = z0 + (z1 - z0) * (1.22 * t - .22 * t * t); R = R1 + (R0 - R1) * (1 - t) ** p * (1 if i else .82); n = round(v["n"][0] + (v["n"][1] - v["n"][0]) * t); yaw += 2.4
        for k in range(n):
            if rng.random() < v["gap"]: continue
            a = yaw + (k + rng.uniform(-.22, .22)) / n * math.tau; L = R * rng.uniform(.80, 1.12); dr = (v["droop"][0] + (v["droop"][1] - v["droop"][0]) * t) * rng.uniform(.8, 1.25); d = polar(a); s = Vector((-d.y, d.x, 0)); s = (s + UP * rng.choice((-1, 1)) * rng.uniform(.10, .38 + .35 * t)).normalized()
            q = bend(ax, z + rng.uniform(-.10, .10) * (z1 - z0) / W * 2); rise = v["up"] * L * (.4 + t) + L * .55 * max(0.0, t - .45)
            pts = [q, q + d * L * .52 + UP * (rise - dr * L * .34), q + d * L - UP * (dr * L * .92 - rise)] if t < .82 else [q, q + d * L + UP * (rise * 1.2 - dr * L)]
            b = .74 + .30 * t + rng.uniform(-.07, .07); nrm = (d * .75 + UP * .85).normalized(); warm = rng.uniform(-.05, .07)
            mb.strip(pts, s, L * rng.uniform(1.0, 1.22) * (1 + .45 * max(0.0, t - .5)), rng.randrange(4), mat, (b * .40, b * 1.20), nrm, fold=.17, cols=((1 + warm, 1, 1 - warm),))
    tip = bend(ax, z1)                                                         # Wipfeltrieb: zwei gekreuzte Zweige nach oben
    for k in range(2): s = polar(yaw + k * math.pi / 2); mb.strip([tip - UP * .35, Vector(ax[-1]) + UP * H * .02], s, (H - z1) * 1.0, k, mat, (.8, 1.2), (UP + polar(yaw)).normalized())
    return mb.build_object(name)

YOUNG = {"A": dict(seed=61, axis=[(0, 0, 0), (.02, 0, .8), (.03, .02, 1.6)], r=.035, crown=(.16, 1.42), whorls=8, R=(.52, .12, .85), n=(6, 4), droop=(.28, .0), gap=.05, up=.16, twigs=0, roots=3),
         "B": dict(seed=62, axis=[(0, 0, 0), (-.03, .02, 1.4), (.03, .0, 2.8)], r=.055, crown=(.24, 2.55), whorls=11, R=(.86, .15, .85), n=(7, 4), droop=(.32, .0), gap=.05, up=.15, twigs=0, roots=3)}

def fir_mid(name, variant, mat="PAL_FirBough"):
    """Mittlere Stufe (rund 60 bis 160 m): gleiche Form aus halb so vielen Etagen mit breiten, ungeknickten Zweigen, einfacher Stamm."""
    v = FIRS[variant]; rng = random.Random(v["seed"]); mb = MeshBuilder(); ax = v["axis"]; H = ax[-1][2]; z0, z1 = v["crown"]; R0, R1, p = v["R"]
    tube(mb, [Vector((0, 0, -SINK)), bend(ax, H * .35), Vector(ax[-1])], [v["r"] * 1.35, v["r"] * .75, 0.0], 5); W = round(v["whorls"] * .66); yaw = rng.uniform(0, math.tau)
    for i in range(W):
        t = i / (W - 1); z = z0 + (z1 - z0) * (1.22 * t - .22 * t * t); R = R1 + (R0 - R1) * (1 - t) ** p * (1 if i else .85); n = 6 if t < .5 else 5 if t < .8 else 4; yaw += 2.4; dr = v["droop"][0] + (v["droop"][1] - v["droop"][0]) * t
        for k in range(n):
            a = yaw + (k + rng.uniform(-.2, .2)) / n * math.tau; L = R * rng.uniform(.9, 1.15); d = polar(a); s = (Vector((-d.y, d.x, 0)) + UP * rng.choice((-1, 1)) * rng.uniform(.15, .45 + .35 * t)).normalized(); q = bend(ax, z + .25); b = .76 + .30 * t + rng.uniform(-.06, .06)
            mb.strip([q, q + d * L - UP * (dr * .95 - .6 * max(0.0, t - .45)) * L], s, L * (1.45 + .5 * t), rng.randrange(4), mat, (b * .5, b * 1.2), (d * .75 + UP * .85).normalized())
    tip = bend(ax, z1 - .2)
    for k in range(2): mb.strip([tip, Vector(ax[-1]) + UP * H * .02], polar(k * math.pi / 2), (H - z1) * 1.1, k, mat, (.8, 1.2), UP)
    return mb.build_object(name)

# Fernbild je Atlasfeld (render_treecards.py): Modellhoehe samt Wipfel; die Karte ist quadratisch, der Baum steht unten in der Mitte
CARDS = {"A": (0, 11.45), "B": (1, 14.45), "C": (2, 8.3)}
LEAF_CARD = (3, 8.5)                                                           # Birke im vierten Feld
CARD_LOW = .03                                                                 # Anteil der Kartenhoehe unter dem Boden

def fir_far(name, variant):
    """Fern-Tanne: drei gekreuzte Karten mit dem Bild des vollen Modells (6 Dreiecke, ein Material). 46000 davon stehen im Hinterland."""
    cell, H = CARDS[variant]; mb = MeshBuilder(); S = H * 1.02; lo = -S * CARD_LOW; W = S * .50
    for k in range(3):
        d = polar(k * math.pi / 3 + .3); q = [d * -W * .5 + UP * lo, d * W * .5 + UP * lo, d * W * .5 + UP * (lo + S), d * -W * .5 + UP * (lo + S)]
        n = [(d * -.7 + UP * .75), (d * .7 + UP * .75), (d * .35 + UP), (d * -.35 + UP)]
        mb.card(q, [surf.cell_uv(cell, u, w) for u, w in ((.25, 0), (.75, 0), (.75, 1), (.25, 1))], "PAL_TreeCard", (1, 1, 1), n)
    return mb.build_object(name)

def birch_far(name):
    """Fern-Birke: Karten wie fir_far, ein Viertel groesser als das Nahmodell, sonst verschwindet sie zwischen den Tannen."""
    cell, H = LEAF_CARD; mb = MeshBuilder(); S = H * 1.02 * 1.25; lo = -S * CARD_LOW; W = S * .5
    for k in range(3):
        d = polar(k * math.pi / 3 + .3); q = [d * -W * .5 + UP * lo, d * W * .5 + UP * lo, d * W * .5 + UP * (lo + S), d * -W * .5 + UP * (lo + S)]
        mb.card(q, [surf.cell_uv(cell, u, w) for u, w in ((.25, 0), (.75, 0), (.75, 1), (.25, 1))], "PAL_TreeCardBirch", (1, 1, 1), [(d * -.7 + UP * .75), (d * .7 + UP * .75), (d * .35 + UP), (d * -.35 + UP)])
    return mb.build_object(name)

def tuft_card(mb, rng, c, size, mat, normal, bright, along=None, tilt=1.0):
    """Quadratische Laubkarte um c, quer zur Normale gekippt (tilt), Feld und Drehung zufaellig."""
    n = (Vector(normal).normalized() + Vector([rng.uniform(-1, 1) for _ in range(3)]) * .85 * tilt).normalized(); a = n.orthogonal().normalized(); b = n.cross(a)
    if along is None: th = rng.uniform(0, math.tau); u = a * math.cos(th) + b * math.sin(th)
    else: u = (Vector(along) - n * n.dot(Vector(along))).normalized()
    w = n.cross(u); h = size / 2; cell = rng.randrange(4); lo, hi = bright; warm = rng.uniform(-.06, .08); P = [c - u * h - w * h, c + u * h - w * h, c + u * h + w * h, c - u * h + w * h]
    f = rng.uniform(.93, 1.07); col = [tuple(f * (lo + (hi - lo) * max(0.0, min(1.0, .5 + .5 * (p - c).normalized().dot(Vector(normal).normalized() + UP * .4)))) * g for g in (1 + warm, 1, 1 - warm)) for p in P]
    mb.card(P, [surf.cell_uv(cell, x, y) for x, y in ((.02, .02), (.98, .02), (.98, .98), (.02, .98))], mat, col, [(Vector(normal).normalized() * 1.0 + (p - c) * .5 / size).normalized() for p in P])

def limb(mb, rng, a, d, L, r, segs=6, mat="PAL_Bark", rise=.35, k=4, end=.25):
    """Gebogener Ast ab a in Richtung d: steigt nach aussen an, verjuengt sich. Gibt die Punkte zurueck."""
    p = Vector(a); d = Vector(d).normalized(); pts = [p.copy()]
    for i in range(k): d = (d + UP * rise / k + Vector([rng.uniform(-1, 1) for _ in range(3)]) * .20).normalized(); p = p + d * L / k; pts.append(p.copy())
    tube(mb, pts, [r * (1 - (1 - end) * i / k) for i in range(k + 1)], segs, mat); return pts

def pine(name="SM_Env_PineA", seed=71):
    """Kiefer: hoher, kahler, roetlicher Stamm, wenige kraeftige Aeste, schirmartige Buesche aus Nadelquasten."""
    rng = random.Random(seed); mb = MeshBuilder(); ax = [(0, 0, 0), (.15, .05, 4), (-.12, .22, 8), (.10, .10, 11.4)]; rad = trunk(mb, rng, ax, .27, 10.6, 10, roots=5); dead_twigs(mb, rng, ax, rad, 2.0, 6.2, 9, (.4, 1.3)); yaw = 0.6
    ends = []
    for i in range(13):
        t = i / 12; z = 5.6 + 5.1 * t; yaw += 2.4 + rng.uniform(-.3, .3); L = (2.9 - 1.9 * t) * rng.uniform(.8, 1.12); d = polar(yaw) + UP * .15; P = limb(mb, rng, bend(ax, z), d, L, .075 - .035 * t, 5, rise=.55); ends += [(P[-1], 1.0), (P[-2], .85)] + ([(P[2], .7)] if L > 1.7 else [])
    ends.append((Vector(ax[-1]), .9))
    for c, f in ends:
        for k in range(8): v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), abs(rng.gauss(0, .75)))).normalized(); q = Vector(c) + Vector((v.x * .55, v.y * .55, v.z * .28)) * f; tuft_card(mb, rng, q, 1.35 * f, "PAL_PineTuft", (v + UP * .5).normalized(), (.55, 1.18), along=v, tilt=.8)
    return mb.build_object(name)

def broadleaf(name, seed, axis, r, mat, bark, limbs, size, blob, cards, bright=(.55, 1.2), segs=10, roots=6, reach=.5, twig=0):
    """Laubbaum: Stamm, `limbs` = [(z, Laenge, Steigung)] Hauptaeste mit je zwei Zweigen, an deren Enden Laubwolken aus Karten.
    size = Kartengroesse, blob = Halbachsen einer Wolke, cards = Karten je Wolke."""
    rng = random.Random(seed); mb = MeshBuilder(); H = axis[-1][2]; trunk(mb, rng, axis, r, H * .9, segs, bark, roots, reach); ends = [(Vector(axis[-1]), 1.0)]; yaw = rng.uniform(0, 6)
    for z, L, rise in limbs:
        yaw += 2.4 + rng.uniform(-.35, .35); P = limb(mb, rng, bend(axis, z), polar(yaw) + UP * rise, L, r * .38, 6, bark, .35); ends.append((P[-1], 1.0))
        for sd in (-1, 1): Q = limb(mb, rng, P[2], (P[3] - P[2]).normalized() + Vector((-(P[3] - P[2]).y, (P[3] - P[2]).x, 0)).normalized() * sd * .9, L * .5, r * .17, 4, bark, .3, 3); ends.append((Q[-1], .8))
    mid = sum((e[0] for e in ends), Vector()) / len(ends)
    for c, f in ends:
        for k in range(cards):
            v = Vector((rng.gauss(0, 1), rng.gauss(0, 1), rng.gauss(.15, 1))).normalized(); q = c + Vector((v.x * blob[0], v.y * blob[1], v.z * blob[2])) * f * rng.uniform(.75, 1.0); o = ((q - mid).normalized() * .7 + v * .6 + UP * .35).normalized(); low = max(0.0, min(1.0, .5 + .5 * o.z))
            tuft_card(mb, rng, q, size * f * rng.uniform(.80, 1.25), mat, o, (bright[0] * (.75 + .4 * low), bright[1] * (.75 + .3 * low)))
    return mb, rng

def oak(name="SM_Env_OakA"):
    """Knorrige Eiche: dicker Stamm mit weiten Aesten, geschlossene Krone aus Laubwolken, durch die Aeste sichtbar bleiben."""
    mb, rng = broadleaf(name, 41, [(0, 0, 0), (.12, .05, 1.6), (-.05, .15, 3.4), (.15, .1, 6.6)], .42, "PAL_LeafOak", "PAL_Bark", [(2.1, 3.0, .35), (2.5, 3.1, .45), (2.9, 2.8, .5), (3.4, 2.7, .7), (4.0, 2.4, .8), (4.6, 2.0, .9), (5.2, 1.6, 1.1)], 1.45, (1.15, 1.15, .8), 13)
    return mb.build_object(name)

def birch(name="SM_Env_BirchA"):
    """Birke: schlanker weisser Stamm mit dunklen Narben (Textur), feine Aeste, lichte, haengende Krone in hellem Gruengold."""
    mb, rng = broadleaf(name, 52, [(0, 0, 0), (.08, .02, 2.2), (.02, .14, 5), (.20, .1, 8.2)], .125, "PAL_LeafBirchCard", "PAL_BirchBark", [(2.5, 1.5, .8), (3.1, 1.6, .9), (3.7, 1.6, 1.0), (4.3, 1.5, 1.1), (4.9, 1.3, 1.2), (5.5, 1.15, 1.3), (6.2, .95, 1.4), (6.9, .7, 1.6)], .95, (.62, .62, .62), 7, (.7, 1.2), 8, 4, .3)
    return mb.build_object(name)

def bush(name="SM_Env_BushA", seed=81, mat="PAL_LeafBush", R=(.72, .60, .62), n=104, size=.32, berries=None, lobes=6, shoots=9, extra=None):
    """Strauch: mehrere Laubballen verschieden hoch mit dunklen Luecken dazwischen, darueber hinaus junge Triebe mit einzelnen
    Blaettern; unten dunkel, oben licht; optional Beeren aussen im Laub."""
    rng = random.Random(seed); mb = MeshBuilder()
    ball = [(Vector((rng.uniform(-.08, .08), rng.uniform(-.08, .08), R[2] * .66)), .60)]
    for i in range(lobes - 1): a = i / (lobes - 1) * math.tau + rng.uniform(-.35, .35); f = rng.uniform(.38, .56); ball.append((Vector((math.cos(a) * R[0] * (1 - f) * 1.05, math.sin(a) * R[1] * (1 - f) * 1.05, R[2] * rng.uniform(.34, .62))), f))
    for c, f in ball: tube(mb, [Vector((c.x * .15, c.y * .15, -.05)), Vector((c.x * .55, c.y * .55, c.z * .55)), c], [.017, .012, .004], 4)
    w = [f * f for _, f in ball]
    for i in range(n):
        c, f = ball[i % len(ball)] if i < n * .5 else rng.choices(ball, w)[0]; z = rng.uniform(-.45, 1); a = i * 2.4 + rng.uniform(-.3, .3); h = math.sqrt(max(0.0, 1 - z * z)); v = Vector((math.cos(a) * h, math.sin(a) * h, z))
        q = c + Vector((v.x * R[0], v.y * R[1], v.z * R[2] * .82)) * f * rng.uniform(.74, 1.0); q.z = max(q.z, size * .30)
        b = (.40 + .75 * max(0.0, min(1.0, q.z / R[2]))) * (.80 + .28 * max(0, z)); tuft_card(mb, rng, q, size * rng.uniform(.75, 1.25), mat, (v + UP * .5).normalized(), (b * .66, b * 1.14))
        if berries and rng.random() < berries[1]:
            for _ in range(3): mb.cone(berries[2], berries[2] * .45, berries[2] * 1.7, loc=tuple(q + v * size * .06 + Vector([rng.uniform(-.05, .05) for _ in range(3)])), mat=berries[0], segs=5)
    for i in range(shoots):
        c, f = ball[i % len(ball)]; d = (polar(i * 2.4 + rng.uniform(-.4, .4)) * rng.uniform(.3, 1.0) + UP * rng.uniform(.7, 1.3)).normalized(); a = c + Vector((d.x * R[0], d.y * R[1], d.z * R[2])) * f * .7; L = rng.uniform(.22, .36); P = limb(mb, rng, a, d, L, .006, 3, "PAL_Bark", -.35, 3, .4)
        for k, p in enumerate(P[1:]): tuft_card(mb, rng, p, size * (.62 - .12 * k), mat, (d + UP).normalized(), (.80, 1.30))
    if extra: extra(mb, rng, ball)
    return mb.build_object(name)

def blossom(mb, rng, p, n, r, petal, heart):
    """Offene Wildrosenbluete: fuenf runde Blaetter als flache, geschlossene Schale, gelbe Mitte."""
    n = Vector(n).normalized(); u = n.orthogonal().normalized(); w = n.cross(u); a0 = rng.uniform(0, 7); rim = []
    for i in range(15): a = a0 + i * math.tau / 15; k, z = ((r * .62, .10), (r, .26), (r, .26))[i % 3]; rim.append(p + (u * math.cos(a) + w * math.sin(a)) * k + n * r * z)
    island(mb, rim + [p + n * r * .02, p - n * r * .14], [((i, (i + 1) % 15, 15), petal) for i in range(15)] + [(((i + 1) % 15, i, 16), petal) for i in range(15)])
    c = [p + (u * math.cos(b) + w * math.sin(b)) * r * .26 + n * r * .07 for b in [i * math.tau / 5 for i in range(5)]]; island(mb, c + [p + n * r * .26, p - n * r * .04], [((i, (i + 1) % 5, 5), heart) for i in range(5)] + [(((i + 1) % 5, i, 6), heart) for i in range(5)])

def rose_bush(name="SM_Env_BushRose", seed=88):
    """Wilde Rose: Laubballen, darueber lange ueberhaengende Ruten mit Blaettern, offene rosa Blueten auf der Lichtseite."""
    R = (.62, .56, .72)
    def bloom(mb, rng, ball):
        for i in range(8):
            c, f = ball[i % len(ball)]; d = polar(i * 2.4 + rng.uniform(-.3, .3)); e = rng.uniform(1.0, 1.35); L = rng.uniform(.75, 1.05); p = c + UP * R[2] * f * .3; pts = [p]
            for k in range(5): p = p + (d * math.cos(e) + UP * math.sin(e)) * L / 5; p.z = max(p.z, .10); pts.append(p); e -= rng.uniform(.38, .58)
            tube(mb, pts, [.010, .008, .007, .006, .005, .003], 4, "PAL_Bark")
            for k in range(2, 6):
                side = Vector((-d.y, d.x, 0)) * (1 if k % 2 else -1); tuft_card(mb, rng, pts[k] + side * .05, .22, "PAL_LeafBush", (UP + d * .5 + side * .4).normalized(), (.70, 1.25))
                if rng.random() < .55: o = (UP + d * .6 - side * .4).normalized(); blossom(mb, rng, pts[k] - side * .03 + o * .05, o, rng.uniform(.045, .058), "PAL_FlowerRose", "PAL_FlowerYellow")
        for i in range(28):
            c, f = ball[i % len(ball)]; z = rng.uniform(.05, .9); a = i * 2.4 + rng.uniform(-.3, .3); h = math.sqrt(1 - z * z); v = Vector((math.cos(a) * h, math.sin(a) * h, z)); q = c + Vector((v.x * R[0], v.y * R[1], v.z * R[2] * .82)) * f * 1.04; o = (v + UP * .5).normalized(); blossom(mb, rng, q + o * .03, o, rng.uniform(.046, .062), "PAL_FlowerRose", "PAL_FlowerYellow")
    return bush(name, seed, "PAL_LeafBush", R, 92, .29, None, 5, 3, bloom)

def fern_plant(name="SM_Env_FernA", seed=91, n=11, L=.72):
    """Farn: Trichter aus gebogenen Wedeln, innen junge steile, aussen alte ueberhaengende."""
    rng = random.Random(seed); mb = MeshBuilder()
    for i in range(n):
        t = i / (n - 1); a = i * 2.4 + rng.uniform(-.2, .2); d = polar(a); s = Vector((-d.y, d.x, rng.uniform(-.12, .12))); l = L * rng.uniform(.8, 1.1) * (1 - .25 * t); e = 1.05 * (.55 + .5 * t); p = Vector((0, 0, -.02)) + d * .02; pts = [p]
        for k in range(4): p = p + (d * math.cos(e) + UP * math.sin(e)) * l / 4; pts.append(p); e -= .62 - .25 * t
        b = rng.uniform(.8, 1.08); mb.strip(pts, s, l * .50, rng.randrange(4), "PAL_FernFrond", (b * .45, b * 1.22), (d * .35 + UP).normalized(), fold=.10)
    return mb.build_object(name)

def grass_tuft(name="SM_Env_GrassTuft", seed=95, n=5, H=.52, mat="PAL_GrassBlades"):
    rng = random.Random(seed); mb = MeshBuilder()
    for i in range(n): a = i / n * math.pi + rng.uniform(-.2, .2); d = polar(a + math.pi / 2, .07 * (i % 2 * 2 - 1)); h = H * rng.uniform(.8, 1.1); mb.strip([d * .4 - UP * .03, d + UP * h * .55, d * 2.6 + UP * h], polar(a), h * 1.05, i % 4, mat, (.42, 1.2), UP)
    return mb.build_object(name)
