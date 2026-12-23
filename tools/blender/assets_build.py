"""Modelle der setzbaren Bauteile (freies Bausystem, docs/plan_bausystem.md): SM_Build_<Id> je Bauteil aus
data/buildparts.json, dazu Zustands-Varianten SM_Build_<Id>_Broken / _Boarded. Export: tools/blender/export_build.py.

Jedes Modell sitzt im Quader, den das Spiel fuer das Bauteil rechnet (BuildShapes in godot/src/Build/BuildGrid.cs, gespiegelt
in build_shapes.py): gleicher Pivot, gleiche Ausrichtung. Blender: Wand liegt in XZ, Aussenseite -Y (Godot +Z), Treppe laeuft
nach +Y (Godot -Z), Tuerblatt steht offen nach +Y. Gebaut mit assets_style.Kit (docs/art/stil_reich.md): jedes Brett ein Teil,
Anmal-Slots PAINT_A (Flaeche) und PAINT_B (Rahmen, Leisten), Beschlaege und Konstruktion in Palettenfarben.
Nahtlos: Was von Zelle zu Zelle durchlaeuft (Schalung, Dielen, Staemme, Blech, Steinplatten), endet genau an der Zellkante und
traegt periodische Maserung (Kit wrap=True). Dicht (Befund 22.12.2026): keine Fuge geht durch die Wand, hinter jeder Fuge liegt
Taefer oder Feder. Bauteile, die das Spiel noch nicht setzen kann (Daecher, Technik, Leiter ...), stehen in PLANNED."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_stone import island
import assets_style as A
from assets_style import Kit
import build_shapes as S
import assets_wall as W_

CELL, WALL_H, WT, FT, RAIL_H, LEAF = S.CELL, S.WALL_H, S.WALL_T, S.FLOOR_T, S.RAIL_H, S.LEAF
assert abs(CELL - 1.0) < 1e-6 and abs(WT - 0.1) < 1e-6 and abs(FT - 0.1) < 1e-6 and abs(RAIL_H - 1.0) < 1e-6 and abs(WALL_H - 2.4) < 1e-6, \
    "assets_build.py ist fuer Zelle 1 m, Wand 2.4 x 0.1 m, Boden 0.1 m, Gelaender 1 m entworfen: bei anderem Tuning Entwurf anpassen"
WOOD, DARK, FRESH, END = "PAL_WoodWeathered", "PAL_WoodDark", "PAL_WoodFresh", "PAL_WoodEnd"
IRON, TIN, BRASS = "PAL_MetalDark", "PAL_MetalGrey", "PAL_Brass"
RZ90 = Matrix.Rotation(math.radians(90), 4, "Z")
rotx, roty, rotz = (lambda a, ax=ax: Matrix.Rotation(math.radians(a), 3, ax) for ax in "XYZ")


# --- Bausteine -------------------------------------------------------------------------------------------------------
def prism(mb, poly, a, b, mat, plane="xy"):
    """Konvexes Vieleck als kantiges Prisma (eine geschlossene Insel). plane 'xy': Ecken (x, y), von z=a bis z=b;
    'xz': Ecken (x, z), von y=a bis y=b; 'yz': Ecken (y, z), von x=a bis x=b. (Auch von assets_furn.py benutzt.)"""
    put = {"xy": lambda u, v, w: (u, v, w), "xz": lambda u, v, w: (u, w, v), "yz": lambda u, v, w: (w, u, v)}[plane]
    n = len(poly); verts = [put(u, v, a) for u, v in poly] + [put(u, v, b) for u, v in poly]
    faces = [(list(range(n)), mat), (list(range(n, 2 * n))[::-1], mat)]
    faces += [((k, (k + 1) % n, (k + 1) % n + n, k + n), mat) for k in range(n)]
    island(mb, verts, faces)


def moved(ob, matrix):
    """Wendet eine Matrix auf das Mesh an (Objekt bleibt im Ursprung, Transforms gelten als angewendet)."""
    ob.data.transform(matrix); ob.data.update()
    return ob


# --- Boeden (Pivot Oberkante Mitte, 1 x 1 x 0.1 m) --------------------------------------------------------------------
# Traglatten bei x = +-0.3: am Turm liegen sie damit neben den Traegern (y = Zelle -0.4 / -0.2 / 0 / +0.4), nichts durchdringt sich.
def floor_planks(name):
    """Dielenboden: sechs ungleich breite Dielen entlang X (PAINT_A), genagelt, darunter zwei Traglatten."""
    return A.deck_cell(name)


def floor_logs(name):
    """Rundholzboden: sieben Halbhoelzer entlang X, oben flach gebeilt, unten rund, Fugen mit Lehm, Holznaegel, zwei Lagerhoelzer."""
    mb = Kit(); n = 7; w = CELL / n; rng = random.Random(3)
    for i in range(n):
        y = -.5 + w * (i + .5); k = rng.uniform(.92, 1.0); d = -.0012 * (i % 3); h = w / 2 - .0015
        sec = [(-.054 * k, d), (.054 * k, d), (h, -.022), (h * .95, -.046), (.042, -.068), (0, -.077), (-.042, -.068), (-h * .95, -.046), (-h, -.022)]
        mb.loft([[Vector((x, y + a, b)) for a, b in sec] for x in (-.5, .5)], "PAINT_A", END, True, (0,), f"@halb{i}", True)
        for x in (-.3, .3): mb.rod((x, y, -.01), (x, y, d + .0012), .012, None, END, 8)
        if i: mb.box((.998, .032, .012), (0, y - w / 2, -.026), "PAL_Dirt", 0.0)
    for x in (-.3, .3): mb.plank((.96, .07, .045), (x, 0, -.0775), WOOD, "floory", edges="none", end=END)
    return mb.build_object(name)


def floor_grate(name):
    """Gitterrost: Rahmen aus Winkelstahl (PAINT_A), 14 Tragstaebe, verdrillte Querstaebe, Eckschrauben, zwei U-Traeger darunter."""
    mb = Kit()
    for s in (-1, 1):
        mb.box((.012, CELL, .05), (s * .494, 0, -.025), "PAINT_A", .003); mb.box((.035, .976, .008), (s * .4705, 0, -.046), "PAINT_A", 0.0)
        mb.box((.976, .012, .05), (0, s * .494, -.025), "PAINT_A", .003); mb.box((.906, .035, .008), (0, s * .4705, -.046), "PAINT_A", 0.0)
        for t in (-1, 1): mb.bolt((s * .462, t * .462, -.0105), (0, 0, 1), .011, .005, IRON, yaw=.4 * s); mb.box((.05, .05, .030), (s * .462, t * .462, -.0255), IRON, 0.0)
    for i in range(14): mb.box((.006, .976, .038), (-.4225 + i * .065, 0, -.0215), TIN, 0.0)
    for i in range(9):
        y = -.4 + i * .1; mb.box((.94, .007, .007), (0, y, -.006), IRON, 0.0, rot=rotx(45))
    for y in (-.4, .4):
        mb.box((CELL, .05, .006), (0, y, -.053), IRON, 0.0); mb.box((CELL, .05, .006), (0, y, -.097), IRON, 0.0); mb.box((CELL, .006, .038), (0, y, -.075), IRON, 0.0)
    return mb.build_object(name)


def floor_parquet(name):
    """Fischgratparkett: Staebe 35 x 9 cm unter 45 Grad (eine Richtung PAINT_A, die andere Naturholz), Fuge 2 mm auf dunkler Tragplatte.
    Das Muster ist auf 1 m periodisch und laeuft ueber Zellgrenzen durch."""
    mb = Kit(); L, w = math.sqrt(.5) / 2, math.sqrt(.5) / 8; c = math.sqrt(.5); g = .001
    mb.box((CELL, CELL, .026), (0, 0, -.033), DARK, 0.0)
    for k in range(-30, 31):
        for m in range(-4, 5):
            for d, (x, y, a, b) in enumerate(((k * w + 2 * L * m, k * w, L, w), (k * w + 2 * L * m, k * w + w, w, L))):
                R = [((u - v) * c, (u + v) * c) for u, v in ((x + g, y + g), (x + a - g, y + g), (x + a - g, y + b - g), (x + g, y + b - g))]
                cx, cy = sum(p[0] for p in R) / 4, sum(p[1] for p in R) / 4
                if abs(cx) > .9 or abs(cy) > .9: continue
                for f in (lambda p: .5 - p[0], lambda p: .5 + p[0], lambda p: .5 - p[1], lambda p: .5 + p[1]): R = A._clip(R, f) if len(R) > 2 else []
                area = abs(sum(R[i - 1][0] * R[i][1] - R[i][0] * R[i - 1][1] for i in range(len(R)))) / 2 if len(R) > 2 else 0
                R = [p for i, p in enumerate(R) if math.hypot(p[0] - R[i - 1][0], p[1] - R[i - 1][1]) > 1e-4]
                if area > 2e-5 and len(R) > 2: mb.poly(R, -.0205, 0.0, FRESH if d else "PAINT_A", "xy", group=f"stab{d}_{round(cx % 1, 2) % 1}_{round(cy % 1, 2) % 1}")
    for x in (-.3, .3): mb.plank((.9, .05, .054), (x, 0, -.073), WOOD, "floory", edges="none")
    return mb.build_object(name)


def floor_stone(name):
    """Steinplatten: zehn gebrochene Platten in ungleicher Form, Hoehe und Farbe im Moertelbett. Das Bruchmuster ist auf 1 m periodisch:
    Platten laufen ueber die Zellgrenze in die Nachbarzelle weiter."""
    mb = Kit(); rng = random.Random(12); g = .008; sites = []
    while len(sites) < 10:
        p = (rng.uniform(-.5, .5), rng.uniform(-.5, .5))
        if all(min(math.hypot(p[0] - q[0] + i, p[1] - q[1] + j) for i in (-1, 0, 1) for j in (-1, 0, 1)) > .23 for q in sites): sites.append(p)
    mb.box((CELL, CELL, FT - .013), (0, 0, -.013 - (FT - .013) / 2), "PAL_Ash", 0.0)
    every = [(q, i, j, k) for k, q in enumerate(sites) for i in (-1, 0, 1) for j in (-1, 0, 1)]
    for q, i, j, k in every:
        c = (q[0] + i, q[1] + j); P = [(c[0] - 1, c[1] - 1), (c[0] + 1, c[1] - 1), (c[0] + 1, c[1] + 1), (c[0] - 1, c[1] + 1)]
        for q2, a, b, _ in every + [((q[0], q[1]), a, b, k) for a in (-2, 2) for b in (-2, 0, 2)]:
            o = (q2[0] + a - c[0], q2[1] + b - c[1]); r = math.hypot(*o)
            if r < 1e-6 or not P: continue
            P = A._clip(P, lambda p: r / 2 - g - ((p[0] - c[0]) * o[0] + (p[1] - c[1]) * o[1]) / r)
        for f in (lambda p: .5 - p[0], lambda p: .5 + p[0], lambda p: .5 - p[1], lambda p: .5 + p[1]): P = A._clip(P, f) if len(P) > 2 else []
        P = [p for n, p in enumerate(P) if math.hypot(p[0] - P[n - 1][0], p[1] - P[n - 1][1]) > .004]
        if len(P) < 3: continue
        top = -.0025 * (k % 3); m = (sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P))
        def inn(p):                                              # Fase: Ecken am Zellrand wandern nur entlang des Rands
            d = Vector((m[0] - p[0], m[1] - p[1])); d = d.normalized() * .010; return (p[0] + (0 if abs(abs(p[0]) - .5) < 1e-4 else d.x), p[1] + (0 if abs(abs(p[1]) - .5) < 1e-4 else d.y))
        mb.loft([[Vector((*p, -.05)) for p in P], [Vector((*p, top - .006)) for p in P], [Vector((*inn(p), top)) for p in P]], ("PAL_Rock", "PAL_RockDark", "PAL_Rock", "PAL_Ash")[k % 4], group=f"platte{k}", wrap=True)
    return mb.build_object(name)


# --- Waende (Pivot Kantenmitte unten, 1 x 2.4 m, Aussenseite -Y) ------------------------------------------------------
def wall_planks(name):
    """Bretterwand: Stuelpschalung aussen, Taefer mit Sockel, Riegel und Kopfleiste innen (assets_style.wall_planks)."""
    return A.wall_planks(name)


def _logs(mb, hole=None):
    """Staemme der Blockwand; hole = (x0, x1, z0, z1): dort gekappt, angeschnittene Staemme laufen ueber und unter der Oeffnung flach durch."""
    rng = random.Random(9); n = 13; h = WALL_H / n; r = .1; yc = -.015; seg = 16
    for i in range(n):
        z = (i + .5) * h; jx = rng.uniform(-.2, .2); swell, sag = rng.uniform(.985, 1.03), rng.uniform(-.004, .003)
        def log(x0, x1, lo=0.0, hi=WALL_H):
            rings = []
            for x in [x0] + ([jx] if x0 + .05 < jx < x1 - .05 else []) + [x1]:
                k = max(0, 1 - abs(x - jx) / (.5 + abs(jx))) if x not in (-.5, .5) else 0; q = r * (1 + (swell - 1) * k)
                rings.append([Vector((x, min(yc + sag * k + math.cos(a) * q, .05), min(max(z + math.sin(a) * q, lo), hi))) for a in (math.tau * (s + .5) / seg for s in range(seg))])
            flat = [s for s in range(seg) if rings[0][s].y > .0499 and rings[0][(s + 1) % seg].y > .0499]
            keep = [s for s in range(seg) if not (s in flat and (s - 1) % seg in flat)]         # mittlere Punkte der ebenen Innenseite weglassen
            rings = [[q[s] for s in keep] for q in rings]; m = len(keep)
            flats = [s for s in range(m) if (rings[0][s].y > .0499 and rings[0][(s + 1) % m].y > .0499) or abs(rings[0][s].z - rings[0][(s + 1) % m].z) < 1e-6]
            mb.loft(rings, "PAINT_A", END, True, tuple(flats), f"@stamm{i}", True, (Vector((0, yc, z)), Vector((1, 0, 0)), r))
        if not hole or hole[2] >= z + r * .9 or hole[3] <= z - r * .9: log(-.5, .5)
        else:
            x0, x1, lo, hi = hole
            if lo > z - r + .025: log(-.5, .5, hi=lo) if x0 <= -.499 else log(x0, x1, hi=lo)
            if hi < z + r - .025: log(-.5, .5, lo=hi) if x0 <= -.499 else log(x0, x1, lo=hi)
            if x0 > -.499: log(-.5, x0); log(x1, .5)
        if i:
            zf = i * h
            for a, b in ([(-.5, .5)] if not hole or not hole[2] - .02 < zf < hole[3] + .02 else [(-.5, hole[0]), (hole[1], .5)]):
                if b - a < .01: continue
                mb.poly([(-.040, zf - .022), (-.066, zf - .016), (-.062, zf + .014), (-.040, zf + .020)], a, b, "PAL_Ash", "yz"); mb.poly([(.016, zf - .017), (.016, zf + .017), (.041, zf + .012), (.043, zf - .012)], a, b, "PAL_Ash", "yz")


def wall_logs(name):
    """Blockwand: 13 runde Staemme, laengs ausgekehlt ineinander gelegt, Fugen mit Lehm verstrichen, innen flach gebeilt (5 cm hinter der
    Achse wie jede Wand), Stirnholz an den Enden. Aussen steht die Rundung 6.5 cm vor den Quader."""
    mb = Kit(); _logs(mb)
    return mb.build_object(name)


def _minus(x0, x1, z0, z1, hole):
    """Rechteck ohne Oeffnung: hoechstens vier Rechtecke (links, rechts, unten, oben)."""
    if not hole or x1 <= hole[0] or x0 >= hole[1] or z1 <= hole[2] or z0 >= hole[3]: return [(x0, x1, z0, z1)]
    a, b = max(x0, hole[0]), min(x1, hole[1]); out = [(x0, a, z0, z1), (b, x1, z0, z1), (a, b, z0, hole[2]), (a, b, hole[3], z1)]
    return [q for q in out if q[1] - q[0] > .008 and q[3] - q[2] > .015]


def _shingles(mb, hole=None):
    """Zehn Reihen Schindeln im Verband, um die Oeffnung zugeschnitten."""
    rng = random.Random(7); n = 10; h = WALL_H / n
    for i in range(n):
        z0 = i * h; z1 = min(z0 + h * 1.28, WALL_H); xs = [-.5]
        while xs[-1] < .5 - .19: xs.append(xs[-1] + rng.uniform(.085, .165))
        xs.append(.5)
        for a, b in zip(xs[:-1], xs[1:]):
            a += .0015 if a > -.5 else 0; b -= .0015 if b < .5 else 0; d = rng.uniform(0, .014) if i else 0; e = rng.uniform(-.004, .004); t = rng.uniform(.009, .0125); tone = rng.uniform(.80, 1.10)
            yo = lambda z: -.0485 + (z - z0) / (h * 1.28) * .027
            for x0, x1, lo, hi in _minus(a, b, z0, z1, hole):
                e0, e1 = (max(0, d + e), max(0, d - e)) if lo == z0 else (0, 0); q = [(x0, lo + e0), (x1, lo + e1), (x1, hi), (x0, hi)]
                mb.loft([[Vector((x, yo(z) + (.0125 - t), z)) for x, z in q], [Vector((x, yo(z) + .0125 - .0085 * (z - z0) / (h * 1.28), z)) for x, z in q]], "PAINT_A", tone=tone)


def wall_shingles(name):
    """Schindelwand: zehn Reihen gespaltene Schindeln im Verband (jede ein Keil, ungleich breit und lang), innen Taefer wie die Bretterwand."""
    mb = Kit(); _shingles(mb); A.lining(mb, 0.0, WALL_H); y = A.Y_LIN + .024
    for z, hh, d in ((.055, .11, .02), (1.0, .07, .034), (2.365, .07, .026)): A.rail(mb, z, hh, y, y + d)
    return mb.build_object(name)


def corrugated(mb, P, w, l, waves, mat="PAINT_A", amp=.011, seg=6, t=.002, tone=1.0):
    """Wellblech: P(u, s, h) = Punkt der Flaeche (u quer zur Welle, s laengs, h Hoehe), Breite w, Laenge l; `waves` Wellen, seg Punkte je Welle."""
    n = waves * seg; f = lambda i: -math.cos(math.tau * i / seg) * amp
    ring = lambda s: [P(-w / 2 + w * i / n, s, f(i)) for i in range(n + 1)] + [P(-w / 2 + w * i / n, s, f(i) - t) for i in range(n, -1, -1)]
    a, b = ring(-l / 2), ring(l / 2); k = len(a); vs = a + b; fs = []
    for i in range(k): j = (i + 1) % k; fs.append(((i, j, k + j, k + i), mat, i not in (n, k - 1)))
    for o in (0, k):                                             # Stirnseiten als Vierecke statt eines Vielecks mit 100 Ecken
        for i in range(n): fs.append(((o + i, o + i + 1, o + k - 2 - i, o + k - 1 - i), mat, False))
    mb.isle(vs, fs, tone=tone, soft=1.95)


def wall_metal(name):
    """Blechwand: zwei ueberlappende Bahnen Wellblech (PAINT_A) mit Dichtschrauben auf dem Wellenberg; innen Holzstaender, drei Riegel und
    eine Strebe, das Blech bleibt sichtbar."""
    mb = Kit(); P = lambda y: (lambda u, s, h: Vector((u, y - h, s))); up = lambda y, c: (lambda u, s, h: Vector((u, y - h, c + s)))
    corrugated(mb, up(-.031, .615), CELL, 1.23, 9); corrugated(mb, up(-.0345, 1.785), CELL, 1.23, 9, tone=.96)
    for z, y in ((.12, -.043), (1.20, -.0465), (2.28, -.0465)):
        for k in range(0, 9, 2): mb.nail((-.5 + (k + .5) / 9, y, z), (0, -1, 0), .011, .005, TIN, 6)
    for z in (.05, 1.20, WALL_H - .05): mb.plank((CELL, .09, .068), (0, .012, z), WOOD, "walli", edges="top", group=f"riegel{z}", wrap=True)
    for x in (-.25, .25):
        for a, b in ((.095, 1.155), (1.245, WALL_H - .095)): mb.plank((b - a, .07, .06), (x, .010, (a + b) / 2), WOOD, "posti", edges="top")
    mb.stick((-.205, .012, .12), (.205, .012, 1.13), .07, .045, WOOD, (0, 1, 0), edges="top")
    for x in (-.25, .25): mb.strap((x, .046, 1.11), (x, .046, 1.29), .035, .003, IRON, (0, 1, 0), 2)
    return mb.build_object(name)


def wall_stone(name):
    """Feldsteinwand: Bruchsteine in Moertel, 2 bis 3 cm vor dem Quader, innen Putz mit Sockelbrett (assets_wall.skin_stone)."""
    mb = Kit(); W_.skin_stone(mb)
    return mb.build_object(name)


def wall_timber(name):
    """Fachwerkwand: Balken mit Andreaskreuz im Bruestungsfeld, dazwischen Putz (assets_wall.skin_timber)."""
    mb = Kit(); W_.skin_timber(mb)
    return mb.build_object(name)


def wall_half(name):
    """Bruestungswand 1.2 m: Schalung und Taefer wie die Bretterwand, breite Abdeckbohle mit Tropfkanten (PAINT_B), Leiste darunter."""
    mb = Kit(); h = S.wall_height(S.PARTS["wall_half"]); A.siding(mb, random.Random(4), 0.0, h - .034); A.lining(mb, 0.0, h - .034); y = A.Y_LIN + .024
    A.rail(mb, .055, .11, y, y + .02); A.rail(mb, h - .062, .056, y, y + .022)
    mb.poly([(-.05, h - .036), (-.044, h - .036), (-.042, h - .030), (.042, h - .030), (.044, h - .036), (.05, h - .036), (.05, h - .008), (.043, h), (-.043, h - .001), (-.05, h - .010)], -.5, .5, "PAINT_B", "yz", group="@kappe", wrap=True)
    for x in (-.3, .02, .34): mb.nail((x, 0, h - .001), (0, 0, 1), .007, .002, segs=4)
    return mb.build_object(name)


# Oeffnungen gibt es in jeder Verkleidung: Das Spiel waehlt das Modell nach den Nachbarwaenden (buildparts.json cladding, BuildRules.Cladding),
# SM_Build_<id> = Bretter, SM_Build_<id>_Logs / _Shingles / _Metal = passend zu Block-, Schindel- und Blechwand.
def _tin(mb, hole):
    """Wellblech um eine Oeffnung (Wellen laufen durch, Phase wie wall_metal), innen Staender, Riegel und Wechsel statt Taefer."""
    x0, x1, lo, hi = hole; pitch = 1 / 9
    def sheet(a, b, z0, z1, y, tone):
        if b - a < .02 or z1 - z0 < .02: return
        n = max(2, round((b - a) / pitch * 6)); P = [(a + (b - a) * i / n, y + math.cos(math.tau * (a + (b - a) * i / n + .5) / pitch) * .011) for i in range(n + 1)]
        ring = lambda z: [Vector((x, yy, z)) for x, yy in P] + [Vector((x, yy + .002, z)) for x, yy in reversed(P)]
        A_, B_ = ring(z0), ring(z1); k = len(A_); fs = [((i, (i + 1) % k, k + (i + 1) % k, k + i), "PAINT_A", i not in (n, k - 1)) for i in range(k)]
        for o in (0, k): fs += [((o + i, o + i + 1, o + k - 2 - i, o + k - 1 - i), "PAINT_A", False) for i in range(n)]
        mb.isle(A_ + B_, fs, tone=tone, soft=1.95)
    for z0, z1, y, tone, zs in ((0.0, 1.23, -.031, 1.0, (.12, 1.12)), (1.17, WALL_H, -.0345, .96, (1.30, 2.28))):
        for q in _minus(-.5, .5, z0, z1, hole): sheet(q[0], q[1], q[2], q[3], y, tone)
        for z in zs:
            for k in range(0, 9, 2):
                x = -.5 + (k + .5) / 9
                if not (x0 - .015 < x < x1 + .015 and lo - .015 < z < hi + .015): mb.nail((x, y - .012, z), (0, -1, 0), .011, .005, TIN, 6)
    for z in (.05, WALL_H - .05):
        for a, b in ([(-.5, .5)] if z < lo or z > hi else [(-.5, x0), (x1, .5)]): mb.plank((b - a, .09, .068), ((a + b) / 2, .012, z), WOOD, "walli", edges="top", group=f"riegel{z}", wrap=True)
    side = x0 > -.45
    if side:
        for s in (-1, 1): mb.plank((WALL_H - .19, .07, .06), (s * (x1 + .036), .010, WALL_H / 2), WOOD, "posti", edges="top")
    w = x1 - x0 - (0 if side else .002)
    for z, on in ((lo - .036, lo > .2), (hi + .036, hi < WALL_H - .2)):
        if on: mb.plank((w, .07, .06), (0, .010, z), WOOD, "walli", edges="top")
    for z0, z1, on in ((.095, lo - .072, lo > .3), (hi + .072, WALL_H - .095, hi < WALL_H - .25)):
        if on: [mb.plank((z1 - z0, .06, .05), (x, .006, (z0 + z1) / 2), WOOD, "posti", edges="top") for x in ((0,) if side else (-.25, .25))]


def _skin(mb, clad, rng, hole, inside):
    """Aussenhaut (und bei Block und Blech die Innenseite) einer Wand mit Oeffnung. inside() = Taefer samt Leisten der Bretterwand."""
    if clad == "logs": return _logs(mb, hole)
    if clad == "metal": return _tin(mb, hole)
    if clad == "stone": return W_.skin_stone(mb, hole)
    if clad == "timber": return W_.skin_timber(mb, hole)
    _shingles(mb, hole) if clad == "shingles" else A.siding(mb, rng, 0.0, WALL_H, hole=hole)
    inside()


DEEP = {"logs": 0.0, "stone": .030}               # tiefe Zarge: so viel weniger weit aussen als vor den runden Bohlen
def _deep_casing(mb, ow, oh, sill, f, full, door=False, less=0.0):
    """Zarge der Blockwand und der Steinwand: Bohlen durch die ganze Wandstaerke bis vor die Rundung, Wasserschenkel und Bank weiter aussen."""
    top = sill + oh; W = .5 if full else ow / 2 + f; ya, yb = -.128 + less, .056; c, d = (ya + yb) / 2, yb - ya; o = -.074 + less
    for z in ((top + f / 2,) if door else (sill - f / 2, top + f / 2)): mb.plank((2 * W, f, d), (0, c, z), "PAINT_B", "wall", edges="all", group="@band" if full else None, wrap=full)
    p = W - ow / 2
    for s in (-1, 1): mb.plank((oh, p, d), (s * (ow / 2 + p / 2), c, sill + oh / 2), "PAINT_B", "post", edges="all")
    hang = .5 if full else W + .04
    mb.poly([(-.040 + o, top + f), (-.040 + o, top + f + .03), (-.112 + o, top + f + .012), (-.112 + o, top + f - .006), (-.104 + o, top + f - .006), (-.1 + o, top + f)][::-1], -hang, hang, "PAINT_B", "yz", group="@drip", wrap=full)
    if door: return
    zs = sill - f + .012
    mb.poly([(-.040 + o, zs), (-.116 + o, zs - .012), (-.116 + o, zs - .032), (-.107 + o, zs - .036), (-.107 + o, zs - .027), (-.040 + o, zs - .025)][::-1], -hang, hang, "PAINT_B", "yz", group="@sill", wrap=full)
    mb.plank((2 * W if full else 2 * W + .06, .024, .026), (0, .063, sill - f - .012), "PAINT_B", "walli", ch=.005)


def wall_window_small(name, clad="planks"):
    """Wand mit kleiner Oeffnung (0.5 x 0.7 m, Bruestung 1.0 m): Schalung und Taefer, Rahmen mit Wasserschenkel, Fensterbank, innen Sims."""
    mb = Kit(); ow, oh, sill = S.OPENINGS["window_small"]; f = .06; top = sill + oh; W = ow / 2 + f; rng = random.Random(6); y = A.Y_LIN + .024
    def inside():
        A.lining(mb, 0.0, sill - f); A.lining(mb, top + f, WALL_H); A.lining(mb, sill - f, top + f, x1=-W); A.lining(mb, sill - f, top + f, x0=W)
        A.rail(mb, .055, .11, y, y + .02); A.rail(mb, 2.365, .07, y, y + .026)
        mb.plank((2 * W + .06, .024, .045), (0, .0275, sill - f - .012), "PAINT_B", "walli", ch=.005); mb.plank((2 * W, .06, .016), (0, y + .008, sill - f - .055), "PAINT_B", "walli")
    _skin(mb, clad, rng, (-W, W, sill - f, top + f), inside); _deep_casing(mb, ow, oh, sill, f, False, less=DEEP[clad]) if clad in DEEP else A.casing(mb, ow, oh, sill, f)
    return mb.build_object(name)


def wall_window_large(name, damaged=False, clad="planks"):
    """Wand mit grosser Oeffnung: als Bretterwand das Turm-Modul SM_Bld_WallWindowLarge unveraendert (Fensterband der Kabine)."""
    assert S.OPENINGS["window_large"] == (0.9, 1.2, 0.95), "Turm-Modul hat 0.9 x 1.2 m, Bruestung 0.95 m"
    if clad == "planks": return A.wall_window_large(name, damaged=damaged)
    mb = Kit(); ow, oh, sill = S.OPENINGS["window_large"]; f = .06; top = sill + oh; y = A.Y_LIN + .024
    def inside():
        A.lining(mb, 0.0, sill - f); A.lining(mb, top + f, WALL_H); A.rail(mb, .055, .11, y, y + .018); A.rail(mb, 2.36, .08, y, y + .018)
        A.rail(mb, sill - f - .012, .024, y, .058); A.rail(mb, sill - f - .055, .06, y, y + .014)
    _skin(mb, clad, random.Random(17), (-.5, .5, sill - f, top + f), inside); _deep_casing(mb, ow, oh, sill, f, True, less=DEEP[clad]) if clad in DEEP else A.casing(mb, ow, oh, sill, f, full=True)
    return mb.build_object(name)


def wall_door_frame(name, clad="planks"):
    """Wand mit Tuerrahmen (0.8 x 2.0 m): Zarge mit Anschlagfalz, Tuerschwelle, Schalung, Wasserschenkel ueber dem Sturz, Kloben und
    Schliessblech."""
    mb = Kit(); ow, oh, _ = S.OPENINGS["door"]; f = .05; W = ow / 2 + f; rng = random.Random(8); d = .045; y = A.Y_LIN + .024; logs = clad in DEEP
    def inside(): A.lining(mb, oh + f, WALL_H); A.lining(mb, 0.0, oh + f, x1=-W); A.lining(mb, 0.0, oh + f, x0=W); A.rail(mb, 2.365, .07, y, y + .026)
    _skin(mb, clad, rng, (-W, W, -1.0, oh + f), inside)
    if logs: _deep_casing(mb, ow, oh, 0.0, f, False, door=True, less=DEEP[clad])
    else:
        for sx in (-1, 1): mb.plank((oh, f, 2 * d), (sx * (ow / 2 + f / 2), 0, oh / 2), "PAINT_B", "post", edges="all")
        mb.plank((2 * W, f, 2 * d), (0, 0, oh + f / 2), "PAINT_B", "wall", edges="all")
        mb.poly([(-.047, oh + f), (-.047, oh + f + .025), (-.050, oh + f + .022), (-.050, oh + f - .004)], -W - .02, W + .02, "PAINT_B", "yz")
    ys = -.122 + DEEP[clad] if logs else -.05
    mb.poly([(ys, 0), (.05, 0), (.044, .013), (ys + .02, .015), (ys, .007)], -ow / 2, ow / 2, DARK, "yz"); mb.box((ow - .02, .012, .003), (0, .012, .0155), BRASS, 0.0)
    for z in (.3, 1.0, 1.7): mb.box((.003, .05, .09), (-ow / 2 + .001, .015, z), IRON, 0.0)
    mb.box((.003, .035, .14), (ow / 2 - .001, .0, 1.0), BRASS, 0.0)
    return mb.build_object(name)


def wall_panorama(name):
    """Panoramawand: niedriges Schalungsfeld, schlanker Rahmen mit Eisenwinkeln, eine grosse Scheibe, darueber ein schmales Kippfenster."""
    mb = Kit(); f = .05; base = .32; zt = 2.05; rng = random.Random(5); y = A.Y_LIN + .024
    A.siding(mb, rng, 0.0, base); A.lining(mb, 0.0, base); A.rail(mb, .055, .11, y, y + .02)
    for sx in (-1, 1): mb.plank((WALL_H - base, f, WT), (sx * (.5 - f / 2), 0, (WALL_H + base) / 2), "PAINT_B", "post", edges="all", ch=.007)
    for z, h in ((base + f / 2, f), (zt, .04), (WALL_H - f / 2, f)): mb.plank((CELL - 2 * f, h, WT if h == f else .07), (0, 0, z), "PAINT_B", "wall", edges="all", ch=.007)
    for a, b in ((base + f, zt - .02), (zt + .02, WALL_H - f)):
        mb.box((CELL - 2 * f, .006, b - a), (0, 0, (a + b) / 2), "PAL_Glass", 0.0); w = CELL - 2 * f; m = .014
        for z in (a + m / 2, b - m / 2): mb.plank((w, m, .032), (0, 0, z), "PAINT_B", "wall", edges="none")
        for sx in (-1, 1): mb.plank((b - a - 2 * m, m, .032), (sx * (w / 2 - m / 2), 0, (a + b) / 2), "PAINT_B", "post", edges="none")
    for x in (0.0,): mb.plank((WALL_H - f - zt - .02, .022, .03), (x, 0, (WALL_H - f + zt + .02) / 2), "PAINT_B", "post", edges="all", ch=.004)
    for sx in (-1, 1):
        for z, s in ((base + f / 2, 1), (WALL_H - f / 2, -1)): mb.box((.11, .003, .024), (sx * .435, -.0495, z), IRON, 0.0); mb.box((.024, .003, .11), (sx * .478, -.0495, z + s * .067), IRON, 0.0)
    mb.stick((.0, .034, zt - .004), (.0, .034, zt + .075), .016, .006, BRASS, (0, 1, 0), edges="none")
    return mb.build_object(name)


# --- Einsaetze (Pivot = Kantenmitte unten der Wand; Fenster sitzen auf Bruestungshoehe) -------------------------------
def window_single(name):
    """Einfachfenster fuer die kleine Oeffnung: Fluegel mit zwei mal zwei Feldern, Fischbaender, Reiber."""
    mb = Kit(); ow, oh, sill = S.OPENINGS["window_small"]; A.sash(mb, -ow / 2, ow / 2, sill, sill + oh, f=.042, nx=2, nz=2)
    A.window_hinges(mb, -ow / 2 + .010, (sill + .13, sill + oh - .13)); x, z = ow / 2 - .021, sill + oh * .5
    mb.rod((x, .017, z), (x, .034, z), .007, None, BRASS, 8); mb.stick((x, .035, z + .008), (x, .035, z - .055), .013, .007, BRASS, (0, 1, 0), edges="none")
    return mb.build_object(name)


def window_shutters(name):
    """Fensterladen (geschlossen) fuer die kleine Oeffnung: zwei Fluegel mit schraegen Lamellen (PAINT_A) im Rahmen (PAINT_B), Langbaender,
    Riegel; hinter den Lamellen eine duenne Fuellung (dicht)."""
    mb = Kit(); ow, oh, sill = S.OPENINGS["window_small"]; f = .036; d = .036; zc = sill + oh / 2
    for sx in (-1, 1):
        x0, x1 = sorted((sx * .0008, sx * ow / 2)); w = x1 - x0; xc = (x0 + x1) / 2
        for x in (x0 + f / 2, x1 - f / 2): mb.plank((oh, f, d), (x, 0, zc), "PAINT_B", "post", edges="all", ch=.004)
        for z, h in ((sill + .025, .05), (zc, .04), (sill + oh - .025, .05)): mb.plank((w - 2 * f, h, d), (xc, 0, z), "PAINT_B", "wall", edges="all", ch=.004)
        mb.box((w - 2 * f, .005, oh - .1), (xc, .010, zc), "PAINT_A", 0.0)
        for a, b in ((sill + .05, zc - .02), (zc + .02, sill + oh - .05)):
            n = 8
            for i in range(n): mb.box((w - 2 * f, .006, .042), (xc, -.004, a + (i + .5) * (b - a) / n), "PAINT_A", 0.0, rot=rotx(28))
        for z in (sill + .025, sill + oh - .025): mb.strap((sx * (ow / 2 - .004), -.018, z), (sx * (ow / 2 - .15), -.018, z), .022, .003, IRON, (0, -1, 0), 3, .0045)
    mb.plank((oh, .030, .007), (0, .0205, zc), "PAINT_B", "posti", ch=.003); mb.box((.10, .006, .02), (0, .026, zc), IRON, 0.0)      # Schlagleiste deckt den Spalt, Riegel darauf
    return mb.build_object(name)


def window_round(name):
    """Bullauge fuer die kleine Oeffnung: Blechplatte (PAINT_A) mit Randleiste, Messingring mit acht Schrauben, gewoelbter Glasrand, Knebel."""
    mb = Kit(); ow, oh, sill = S.OPENINGS["window_small"]; hx, hz = ow / 2, oh / 2; zc = sill + hz; n = 24; ro, ri = .222, .172
    A0 = [math.tau * k / n for k in range(n)]; ca = math.atan2(hz, hx); A0 = sorted(min((ca, math.pi - ca, math.pi + ca, math.tau - ca), key=lambda q: abs(q - a)) if min(abs(q - a) for q in (ca, math.pi - ca, math.pi + ca, math.tau - ca)) < math.pi / n else a for a in A0)
    def rect(a): c, s = math.cos(a), math.sin(a); t = min(hx / abs(c) if abs(c) > 1e-9 else 1e9, hz / abs(s) if abs(s) > 1e-9 else 1e9); return (c * t, zc + s * t)
    ring = lambda r: [(math.cos(a) * r, zc + math.sin(a) * r) for a in A0]; O, I, R = ring(ro - .012), ring(ri), [rect(a) for a in A0]; m = len(A0)
    vs = [Vector((x, y, z)) for q, y in ((O, -.008), (R, -.008), (R, .008), (O, .008)) for x, z in q]
    mb.isle(vs, [((r * m + k, r * m + (k + 1) % m, (r + 1) % 4 * m + (k + 1) % m, (r + 1) % 4 * m + k), "PAINT_A", False) for r in range(4) for k in range(m)])
    for z in (sill + .016, sill + oh - .016): mb.plank((ow, .032, .036), (0, 0, z), "PAINT_B", "wall", edges="all", ch=.004)
    for x in (-hx + .012, hx - .012): mb.plank((oh - .064, .024, .036), (x, 0, zc), "PAINT_B", "post", edges="all", ch=.004)
    prof = ((ro, -.008), (ro - .006, -.020), (ri + .012, -.026), (ri, -.018), (ri, .018), (ri + .012, .024), (ro - .006, .020), (ro, .008)); k8 = len(prof); vs = [Vector((math.cos(a) * r, y, zc + math.sin(a) * r)) for a in A0 for r, y in prof]
    mb.isle(vs, [((k * k8 + j, k * k8 + (j + 1) % k8, (k + 1) % m * k8 + (j + 1) % k8, (k + 1) % m * k8 + j), BRASS, True) for k in range(m) for j in range(k8)])
    mb.poly([(x * 1.01, zc + (z - zc) * 1.01) for x, z in I], -.003, .003, "PAL_Glass", "xz")
    for k in range(8): a = math.tau * (k + .5) / 8; mb.bolt((math.cos(a) * .198, -.0225, zc + math.sin(a) * .198), (0, -1, 0), .0085, .005, IRON, washer=False)
    mb.rod((.198, .02, zc), (.198, .036, zc), .008, None, IRON, 8); mb.box((.012, .008, .05), (.198, .037, zc), BRASS, 0.0)
    return mb.build_object(name)


def window_cross(name, broken=False):
    """Sprossenfenster fuer die grosse Oeffnung (2 x 3 Felder): assets_style.window_cross mit Pivot am Wandfuss."""
    return A.window_cross(name, broken, S.OPENINGS["window_large"][2])


def window_slide(name):
    """Schiebefenster fuer die grosse Oeffnung: zwei Fluegel hintereinander in Laufschienen, mittig ueberlappend, Griffmulden, Sperre."""
    mb = Kit(); ow, oh, sill = S.OPENINGS["window_large"]; tr = .016
    for z in (sill + tr / 2, sill + oh - tr / 2): mb.plank((ow, tr, LEAF), (0, 0, z), "PAINT_B", "wall", edges="all", ch=.004)
    for x0, x1, y in ((-ow / 2, .024, -.0095), (-.024, ow / 2, .0095)): A.sash(mb, x0, x1, sill + tr, sill + oh - tr, f=.034, d=.0185, y=y, nz=2, m=.016, iron=False)
    for x, y in ((-ow / 2 + .017, -.0195), (ow / 2 - .017, .0195)): mb.box((.016, .003, .13), (x, y, sill + oh * .48), BRASS, 0.0); mb.box((.009, .006, .10), (x, y + (.002 if y > 0 else -.002), sill + oh * .48), IRON, 0.0)
    mb.box((.05, .006, .016), (0, .021, sill + oh * .5 + .06), BRASS, 0.0)
    for s in (-1, 1): mb.box((ow - .01, .004, .005), (0, s * .012, sill + tr + .001), TIN, 0.0)
    return mb.build_object(name)


def window_boards_large(name):
    """Vernagelte Bretter vor der grossen Oeffnung (assets_style.window_boards, Pivot am Wandfuss)."""
    return A.window_boards(name, z0=S.OPENINGS["window_large"][2])


def window_boards_small(name):
    """Drei krumm genagelte Bretter vor der kleinen Oeffnung."""
    ow, oh, sill = S.OPENINGS["window_small"]
    return A.window_boards(name, ((oh * .16, 6, .13, "PAINT_A", 1.0), (oh * .48, -8, .15, WOOD, .95), (oh * .80, 4, .12, "PAINT_A", .98)), ow + .1, z0=sill, seed=5)


def _door_open(ob):
    """Tuerblatt aus der Schliesslage (x +-B/2, y -Blatt..0) um die linke Kante 90 Grad nach +Y aufdrehen: so steht der
    Quader des Spiels (Tueren sind dort noch nicht bedienbar und stehen offen)."""
    ow = S.OPENINGS["door"][0]
    return moved(ob, Matrix.Translation((-ow / 2, 0, 0)) @ RZ90 @ Matrix.Translation((ow / 2, 0, 0)))


def _leaf(mb, rng, z0, z1, widths=(.17, .15, .18, .14, .16), brace=True):
    """Tuerblatt-Feld: ungleich breite Bretter aussen (PAINT_A), innen zwei Querleisten und eine Strebe (PAINT_B), verdeckte Federn, Naegel."""
    ow = S.OPENINGS["door"][0]; k = ow / sum(widths); x = -ow / 2; h = z1 - z0; zc = (z0 + z1) / 2; off = min(.26, h * .2)
    for i, w in enumerate(widths):
        w *= k; mb.plank((h, w - .003, .023), (x + w / 2 + (-.0015 if i == 0 else .0015 if i == len(widths) - 1 else 0), -LEAF + .0125, zc), "PAINT_A", "post", ch=.005)
        if i: mb.plank((h, .014, .004), (x, -LEAF + .021, zc), DARK, "post", edges="none")
        for z in (z0 + off, z1 - off):
            for s in (-.25, .25): mb.nail((x + w / 2 + s * w, -LEAF + .001, z + s * .08), (0, -1, 0), .006, .002, segs=4)
        x += w
    for z in (z0 + off, z1 - off): mb.plank((ow - .05, .115, .016), (0, -.008, z), "PAINT_B", "walli", ch=.005)
    if brace: mb.stick((-ow / 2 + .075, -.0085, z0 + off + .07), (ow / 2 - .075, -.0085, z1 - off - .07), .10, .015, "PAINT_B", (0, 1, 0), ch=.005)


def _long_hinge(mb, z, L=.52):
    """Langband aussen: geschmiedetes Band, vorn verjuengt mit Spitze, Gewerbe, vier Schrauben."""
    x0 = -S.OPENINGS["door"][0] / 2; y = -LEAF - .001
    mb.poly([(x0 + .002, z - .024), (x0 + L * .8, z - .013), (x0 + L * .9, z - .022), (x0 + L, z), (x0 + L * .9, z + .022), (x0 + L * .8, z + .013), (x0 + .002, z + .024)], y - .005, y + .001, IRON, "xz")
    mb.rod((x0 + .008, y - .009, z - .034), (x0 + .008, y - .009, z + .034), .008, None, IRON, 8)
    for t in (.12, .34, .58, .78): mb.nail((x0 + L * t, y - .005, z), (0, -1, 0), .008, .004, TIN, 6)


def _latch(mb, z, x=None):
    """Falle mit Druecker aussen, Ring und Riegel innen."""
    x = S.OPENINGS["door"][0] / 2 - .055 if x is None else x; y = -LEAF
    mb.box((.045, .005, .20), (x, y - .002, z), IRON, 0.0); mb.tube([(x, y - .003, z + .06), (x, y - .035, z + .045), (x, y - .042, z), (x, y - .035, z - .045), (x, y - .003, z - .06)], .007, IRON, 6)
    for s in (-1, 1): mb.nail((x, y - .004, z + s * .085), (0, -1, 0), .006, .003, TIN, 6)
    mb.box((.05, .006, .09), (x, .002, z), IRON, 0.0); mb.rod((x, .004, z + .02), (x, .02, z + .02), .008, None, BRASS, 8); mb.coil((x, .018, z - .012), (0, 1, 0), .026, .0045, BRASS, 12, 5)
    mb.box((.14, .010, .022), (x - .035, .004, z - .12), IRON, 0.0); mb.box((.02, .016, .036), (x - .06, .006, z - .12), IRON, 0.0)


def door_plank(name):
    """Brettertuer: fuenf ungleiche Bretter, innen Z-Verstrebung, zwei Langbaender, Falle, Riegel. Steht offen (siehe _door_open)."""
    mb = Kit(); rng = random.Random(2); _, oh, _ = S.OPENINGS["door"]; _leaf(mb, rng, 0.0, oh)
    for z in (.4, oh - .4): _long_hinge(mb, z)
    _latch(mb, 1.02)
    return _door_open(mb.build_object(name))


def door_dutch(name):
    """Stalltuer: zwei Blaetter uebereinander, das untere mit Ablagebrett und Schieberiegel, vier Langbaender. Steht offen."""
    mb = Kit(); rng = random.Random(4); ow, oh, _ = S.OPENINGS["door"]; sp = oh / 2
    _leaf(mb, rng, 0.0, sp - .028, (.2, .17, .22, .19)); _leaf(mb, rng, sp + .006, oh, (.18, .21, .17, .2))
    mb.poly([(-LEAF, sp - .028), (0, sp - .028), (0, sp - .004), (-.004, sp), (-LEAF + .004, sp), (-LEAF, sp - .004)], -ow / 2, ow / 2, "PAINT_B", "yz")
    for z in (.2, sp - .23, sp + .2, oh - .2): _long_hinge(mb, z, .40)
    _latch(mb, sp - .16); mb.box((.04, .010, .16), (ow / 2 - .15, .004, sp), IRON, 0.0); mb.rod((ow / 2 - .15, .008, sp - .05), (ow / 2 - .15, .026, sp - .05), .007, None, BRASS, 8)
    return _door_open(mb.build_object(name))


def door_glass(name):
    """Glastuer: Rahmen mit Fuellung unten (abgeplattet), oben zwei mal drei Scheiben, Messingdruecker mit Schild, Trittblech. Steht offen."""
    mb = Kit(); ow, oh, _ = S.OPENINGS["door"]; st = .092; y = -LEAF / 2; iw = ow - 2 * st; m = .02; g0, g1 = .84, oh - st
    for sx in (-1, 1): mb.plank((oh, st, LEAF), (sx * (ow / 2 - st / 2), y, oh / 2), "PAINT_B", "post", edges="all", ch=.005)
    for z0, z1 in ((0.0, .20), (.75, g0), (g1, oh)): mb.plank((iw, z1 - z0, LEAF), (0, y, (z0 + z1) / 2), "PAINT_B", "wall", edges="all", ch=.005)
    mb.box((iw, .012, .55), (0, y, .475), "PAINT_A", 0.0)
    for s in (-1, 1): a, b = iw / 2 - .05, .225; mb.loft([[Vector((u, y + s * .006, .475 + v)) for u, v in ((-a, -b), (a, -b), (a, b), (-a, b))], [Vector((u, y + s * .015, .475 + v)) for u, v in ((-a + .03, -b + .03), (a - .03, -b + .03), (a - .03, b - .03), (-a + .03, b - .03))]], "PAINT_A")
    pw = (iw - m) / 2; ph = (g1 - g0 - 2 * m) / 3; mb.plank((g1 - g0, m, .028), (0, y, (g0 + g1) / 2), "PAINT_B", "post", edges="all", ch=.005)
    for sx in (-1, 1):
        for r in range(3):
            z = g0 + r * (ph + m); mb.box((pw, .005, ph), (sx * (pw / 2 + m / 2), y, z + ph / 2), "PAL_Glass", 0.0)
            if r: mb.plank((pw, m, .026), (sx * (pw / 2 + m / 2), y, z - m / 2), "PAINT_B", "wall", edges="all", ch=.005)
    for s, yy in ((-1, -LEAF), (1, 0.0)):
        x = ow / 2 - .046; mb.box((.042, .005, .19), (x, yy + s * .002, 1.02), BRASS, 0.0); mb.tube([(x, yy + s * .003, 1.05), (x, yy + s * .036, 1.05), (x - .012, yy + s * .042, 1.05), (x - .11, yy + s * .042, 1.046)], .008, BRASS, 8)
    mb.box((iw + .10, .003, .13), (0, -LEAF - .0008, .09), BRASS, 0.0)
    for z in (.22, 1.0, oh - .22): mb.rod((-ow / 2 + .006, .004, z - .045), (-ow / 2 + .006, .004, z + .045), .008, None, IRON, 8)
    return _door_open(mb.build_object(name))


# --- Treppen (Pivot Antritt Mitte, Lauf nach +Y) ----------------------------------------------------------------------
def stair_straight(name, broken=False):
    """Gerade Treppe 0.9 m breit, 3 m Lauf, 3 m Steigung: der Treppenlauf des Turms (assets_style.stair_flight), nach +Y gedreht."""
    return moved(A.stair_flight(name, broken), RZ90)


def stair_house(name):
    """Haustreppe: derselbe Lauf ueber 3 m, aber 2.5 m Steigung (Wand 2.4 m + Bodenstaerke), damit sie auf selbst gebauten Decken endet."""
    ob = moved(A.stair_flight(name, seed=8), RZ90); ob.data.transform(Matrix.Diagonal((1, 1, S.PARTS["stair_house"]["height_m"] / S.LEVEL_H, 1))); ob.data.update()
    return ob


def stair_ladder(name):
    """Anlegeleiter 3 m: zwei Rundholz-Holme, zwoelf eingelassene Sprossen mit Seilbund, oben 0.9 m Haltegriff, Eisenschuhe, zwei Wandhaken.
    Steht mit der Vorderseite (-Y) vor der Kante: Fuss 0.60 m davor, oben 0.31 m (Platz fuer den Dachvorsprung)."""
    mb = Kit(); rng = random.Random(3); P = lambda x, t: Vector((x, -.60 + .29 * t, 3.0 * t)); top = 3.9 / 3.0
    for sx in (-1, 1):
        mb.rod(P(sx * .30, 0.02), P(sx * .27, top - .01), .040, .032, WOOD, 12, END, mid=2, jit=.006, rng=rng); mb.rod(P(sx * .30, .004), P(sx * .299, .05), .045, .044, IRON, 12)
        a = P(sx * .273, .955); mb.tube([a + Vector((0, .02, 0)), (sx * .273, -.026, a.z), (sx * .273, -.016, a.z - .05)], .009, IRON, 6)
    for i in range(1, 13):
        t = i / 13 + .01; w = .30 - .03 * t / top; mb.rod(P(-w - .055, t), P(w + .055, t), .021, .021, FRESH if i == 7 else WOOD, 8, END)
        if i in (1, 4, 7, 10, 12):
            for sx in (-1, 1): mb.coil(P(sx * w, t - .012), P(0, 1) - P(0, 0), .046, .010, "PAL_Rope", 10, 5); mb.coil(P(sx * w, t + .010), P(0, 1) - P(0, 0), .045, .010, "PAL_Rope", 10, 5)
    return mb.build_object(name)


def _flight(mb, rng, O, sy, run, rise, n, w, wo=.05):
    """Treppenlauf aus Wangen und Bohlen: O = Antritt Mitte, sy = Laufrichtung +-Y, n Steigungen (n-1 Tritte), Breite w; Tritte in Falzleisten."""
    P = lambda x, v, z: Vector((O[0] + x, O[1] + sy * v, O[2] + z)); d, h = run / n, rise / n; hw = w / 2
    for sx in (-1, 1):
        ring = lambda x: [P(x, v, z) for v, z in ((0, 0), (.12, 0), (run, rise - .16), (run, rise), (run - .10, rise), (0, .16 + .06))]
        mb.loft([ring(sx * hw), ring(sx * (hw - wo))], WOOD)
        for t in (.2, .8): mb.bolt(P(sx * hw, run * t, rise * t + .02), (sx, 0, 0), .010, .004, IRON, washer=False)
    for i in range(1, n):
        z = i * h; v0, v1 = (i - 1) * d - (.02 if i > 1 else 0), i * d + .02
        mb.stick(P(-hw + wo + .001, (v0 + v1) / 2, z - .018), P(hw - wo - .001, (v0 + v1) / 2, z - .018), v1 - v0, .036, WOOD, (0, 0, 1), ch=.008, skew=.001, rng=rng)
        for sx in (-1, 1):
            mb.nail(P(sx * (hw - .11), (v0 + v1) / 2, z), (0, 0, 1), .007, .002, segs=4); mb.stick(P(sx * (hw - wo - .013), v0 + .02, z - .055), P(sx * (hw - wo - .013), v1 - .02, z - .055), .026, .036, WOOD, (0, 0, 1), edges="none")
    return P


def _hand(mb, a, b, w=.062, t=.042):
    """Handlauf von a nach b mit stark gebrochenen Oberkanten."""
    d = Vector(b) - Vector(a); f = Vector((0, 0, 1)) - d.normalized() * d.normalized().z; mb.stick(a, b, w, t, WOOD, f, edges="all", ch=.012)


def stair_switch(name):
    """Podesttreppe auf 2 x 2 Zellen: unterer Lauf nach +Y (x +-0.45), Podest auf 1.5 m, oberer Lauf zurueck (x 0.55 bis 1.45) auf 3 m.
    Pfosten bis zum Boden, Kopfbaender, Gelaender aussen und am Auge."""
    mb = Kit(); rng = random.Random(8); H = 3.0; m = 1.5; y1 = 1.3; w = .9
    _flight(mb, rng, (0, 0, 0), 1, y1, m, 7, w); _flight(mb, rng, (1.0, y1, m), -1, y1, m, 7, w)
    n = 5; bw = (2.0 - y1) / n
    for k in range(n): mb.plank((1.90, bw - .004, .036), (.5, y1 + bw * (k + .5), m - .018 - .0012 * (k % 2)), WOOD, "floor", ch=.006, skew=.003, rng=rng)
    for y in (y1 + .035, 1.955): mb.plank((1.90, .13, .055), (.5, y, m - .036 - .066), WOOD, "wall", edges="all", ch=.005)
    for x in (-.42, .5, 1.42): mb.plank((.58, .10, .05), (x, y1 + .35, m - .036 - .055), WOOD, "side", edges="none")
    for x in (-.40, 1.40):
        for y in (y1 + .10, 1.89):
            back = y > 1.5; zt = m + 1.0 if back else m - .17; mb.plank((zt, .085, .085), (x, y, zt / 2), WOOD, "post", edges="all", ch=.007); mb.poly([(x - .10, y - .10), (x + .10, y - .10), (x + .10, y + .10), (x - .10, y + .10)], 0.0, .035, "PAL_RockDark", "xy")
    for s, x in ((1, -.40), (-1, 1.40)): mb.stick((x + s * .045, 1.89, m - .62), (x + s * .52, 1.89, m - .175), .08, .05, WOOD, (0, 1, 0), edges="all"); mb.bolt((x + s * .09, 1.918, m - .57), (0, 1, 0), .010, .005, IRON)
    for z in (m + .50, m + .74): mb.plank((1.71, .085, .022), (.5, 1.945, z), WOOD, "walli", edges="all", ch=.004, skew=.004, rng=rng)
    _hand(mb, (-.45, 1.89, m + 1.02), (1.45, 1.89, m + 1.02))
    for x in (-.40, 1.40):                                                      # Podestseiten
        for z in (m + .50, m + .74): mb.plank((.55, .085, .022), (x + (-.0 if x < 0 else .0), 1.60, z), WOOD, "side", edges="all", ch=.004)
        mb.plank((m + 1.0 - (m - .036), .06, .06), (x, 1.32, (m + 1.0 + m - .036) / 2), WOOD, "post", edges="all"); _hand(mb, (x, 1.28, m + 1.02), (x, 1.86, m + 1.02))
    for x, sy, z0, ye in ((-.40, 1, 0.0, 0.0), (.40, 1, 0.0, 0.0), (.60, -1, m, y1), (1.40, -1, m, y1)):   # Laufgelaender je Wange
        q = lambda t, z: Vector((x, ye + sy * y1 * t, z0 + m * t + z))
        for t in (.09, .52) + ((.95,) if x in (.40, .60) else ()): mb.plank((.98, .05, .044), q(t, .08 + .49), WOOD, "post", edges="all", ch=.005)
        a, b = (.075, .96); _hand(mb, q(a, 1.075), q(b, 1.075)); mb.stick(q(a, .62), q(b, .62), .02, .08, WOOD, (0, -sy, 1), edges="all", ch=.004)
    return mb.build_object(name)


def stair_spiral(name):
    """Wendeltreppe auf 2 x 2 Zellen: Stahlsaeule in der Mitte (0.5 / 1.0), 15 Holztritte je 24 Grad auf Konsolen, Handlauf als Wendel mit
    Staeben. Antritt zeigt zum Pivot, Austritt nach einer Umdrehung 3 m hoeher."""
    mb = Kit(); rng = random.Random(5); C = Vector((.5, 1.0, 0)); R = .93; n = 15; h = 3.0 / n; da = math.tau / n; a0 = math.atan2(-1.0, -.5) - da / 2
    mb.lathe([(.17, 0), (.17, .012), (.075, .020)], C, IRON, 20); mb.rod(C + Vector((0, 0, .01)), C + Vector((0, 0, 3.98)), .057, None, "PAINT_A", 18); mb.lathe([(.062, 3.97), (.075, 3.99), (.06, 4.03), (.02, 4.05)], C, BRASS, 16)
    for k in range(4): a = math.tau * (k + .5) / 4; mb.bolt(C + Vector((math.cos(a) * .135, math.sin(a) * .135, .012)), (0, 0, 1), .011, .009, IRON, washer=False)
    at = lambda a, r, z: C + Vector((math.cos(a) * r, math.sin(a) * r, z)); rail = []
    for i in range(n):
        z = (i + 1) * h; a = a0 + i * da; b = a + da + .06; am = (a + b) / 2
        pts = [at(a, .064, 0), at(a, R, 0)] + [at(a + (b - a) * k / 3, R, 0) for k in (1, 2)] + [at(b, R, 0), at(b, .064, 0)]
        mb.poly([(p.x, p.y) for p in pts], z - .042, z, WOOD, "xy", tone=rng.uniform(.9, 1.06))
        mb.loft([[at(am, r, zz) + Vector((-math.sin(am), math.cos(am), 0)) * o for r, zz in ((.05, z - .043), (R - .07, z - .043), (R - .07, z - .058), (.05, z - .125))] for o in (-.004, .004)], "PAINT_A")
        mb.rod(C + Vector((0, 0, z - .135)), C + Vector((0, 0, z - .028)), .066, None, "PAINT_A", 16)
        q = at(a + .10, R - .035, 0); mb.rod(q + Vector((0, 0, z - .05)), q + Vector((0, 0, z + .93)), .010, None, IRON, 8); mb.lathe([(.022, z), (.018, z + .008), (.010, z + .012)], (q.x, q.y, 0), IRON, 8)
        for k in range(2): t = a + .10 + da * k / 2; rail.append(at(t, R - .035, z + .94 + h * k / 2))
    mb.tube(rail[:-1], .023, WOOD, 10); mb.lathe([(.006, -.03), (.032, -.012), (.032, .012), (.006, .03)], rail[0], BRASS, 12, (0, 0, 1))
    return mb.build_object(name)


# --- Gelaender (Pivot Kantenmitte unten, Pfosten auf dem Eckpunkt am -X-Ende) -----------------------------------------
def railing_wood(name):
    """Holzgelaender: das Turm-Modul (Pfosten mit Kappe, Handlauf, sieben Staketen)."""
    return A.railing_wood(name)


# Lage des haengenden Gelaenders der Ruine im eigenen Koordinatensystem: 0.35 m abgesackt und 25 Grad in der Gelaenderebene
# verdreht (das +X-Ende ist abgerissen und haengt). So sitzen RailHang1 und RailHang3 der Ruine; RailHang14 ist dort
# spiegelbildlich verdreht, RailHang27 nach innen gekippt: diese zwei weichen im aufgeteilten Turm sichtbar ab.
RAIL_HANG = Matrix.Translation((0, 0, -0.35)) @ Matrix.Rotation(math.radians(25), 4, "Y")


def railing_wood_broken(name):
    """Abgerissenes Gelaender: haengt 0.35 m tiefer und 25 Grad schief an der Balkonkante (Ruine)."""
    return moved(railing_wood(name), RAIL_HANG)


def _rail_post(mb, mat, h=RAIL_H, w=.085):
    mb.plank((h - .012, w, w), (-.5, 0, (h - .012) / 2), mat, "post", edges="all", ch=.007); q = w / 2 + .006
    mb.loft([[Vector((-.5 + sx * k, sy * k, z)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))] for k, z in ((q, h - .026), (q, h - .010), (q * .55, h))], mat)


def railing_rope(name):
    """Seilgelaender: Rundholzpfosten mit Kerbe und Seilwicklung, drei durchhaengende Taue bis zum Pfosten des Nachbarn."""
    mb = Kit(); rng = random.Random(6); h = RAIL_H; x = -.5
    mb.rod((x, 0, 0), (x, 0, h - .012), .040, .038, "PAINT_A", 14, END, mid=2, jit=.003, rng=rng); mb.lathe([(.038, h - .013), (.030, h)], (x, 0, 0), "PAINT_A", 14, end=END, soft=False)
    for z, sag, r in ((h - .10, .045, .014), (h * .60, .06, .012), (h * .28, .055, .012)):
        for k in (-1, 0, 1): mb.coil((x, 0, z + k * .020), (0, 0, 1), .0395, .0105, "PAL_Rope", 10, 4)
        mb.tube([(-.460 + .912 * t, 0, z - sag * 4 * t * (1 - t)) for t in (0, .125, .25, .375, .5, .625, .75, .875, 1)], r, "PAL_Rope", 7)
    mb.tube([(x + .038, -.012, h - .125), (x + .050, -.018, h - .20), (x + .047, -.020, h - .29)], [.009, .009, .012], "PAL_Rope", 5)
    return mb.build_object(name)


def railing_lattice(name):
    """Rautengelaender: Pfosten und Holme (PAINT_B), dazwischen zwei Lagen diagonaler Latten (PAINT_A) in Rahmenleisten, an den Kreuzungen
    genagelt."""
    mb = Kit(); h = RAIL_H; x0, x1, z0, z1 = -.4255, .427, .152, h - .118; _rail_post(mb, "PAINT_B")
    mb.plank((.91, .098, .032), (0, 0, h - .050), "PAINT_B", "floor", edges="all", ch=.008, group="@handrail", wrap=True); mb.plank((.91, .052, .052), (0, 0, h - .092), "PAINT_B", "wall", edges="all"); mb.plank((.91, .056, .06), (0, 0, .125), "PAINT_B", "wall", edges="all")
    for x in (-.441, .441): mb.plank((z1 - z0, .028, .044), (x, 0, (z0 + z1) / 2), "PAINT_B", "post", edges="all", ch=.004)
    step = (x1 - x0) / 4.5
    for s, y in ((1, -.0062), (-1, .0062)):
        for k in range(-8, 14):
            c = (z0 + z1) / 2 - s * (x0 + x1) / 2 + (k - 3) * step; W = .015 * math.sqrt(2)
            q = [(x0, s * x0 + c - W), (x1, s * x1 + c - W), (x1, s * x1 + c + W), (x0, s * x0 + c + W)]
            for f in (lambda p: p[1] - z0, lambda p: z1 - p[1]): q = A._clip(q, f) if len(q) > 2 else []
            if len(q) > 2 and max(p[0] for p in q) - min(p[0] for p in q) > .05: mb.poly(q, y - .006, y + .006, "PAINT_A", "xz")
    return mb.build_object(name)


def railing_metal(name):
    """Metallgelaender: Vierkantpfosten mit verschraubter Fussplatte und Kugel, Rohrhandlauf, zwei Flachstahlgurte, sieben Rundstaebe."""
    mb = Kit(); h = RAIL_H; x = -.5
    mb.box((.098, .098, .010), (x, 0, .005), IRON, 0.0); mb.box((.044, .044, h - .042), (x, 0, .008 + (h - .042) / 2), IRON, .004); mb.lathe([(.012, h - .036), (.022, h - .030), (.025, h - .018), (.018, h - .005), (.004, h)], (x, 0, 0), BRASS, 12)
    for sx in (-1, 1):
        for sy in (-1, 1): mb.bolt((x + sx * .036, sy * .036, .010), (0, 0, 1), .007, .006, TIN, washer=False)
    mb.rod((-.479, 0, h - .068), (.477, 0, h - .068), .021, None, "PAINT_A", 12)
    for z in (h - .16, .13): mb.box((.955, .034, .010), (0, 0, z), "PAINT_A", 0.0)
    for i in range(7): xx = -.39 + i * .13; mb.rod((xx, 0, .126), (xx, 0, h - .156), .0075, None, IRON, 8)
    for xx in (-.24, .24): mb.rod((xx, 0, h - .157), (xx, 0, h - .085), .008, None, IRON, 8)
    return mb.build_object(name)


# --- Daecher fuer Haeuser aus 3 x 3 Zellen (Pivot = Mitte der Decke, Wandkrone bei z = -0.10, Wand aussen 1.55 m, Traufe +-1.85 m) ---
# Masse wie im Spiel (BuildShapes.Extra.cs Roof): Traufe = Feld + build.roof.overhang_m, Hoehe = height_m, Dachhaut an der Traufe build.roof.eave_m.
E_, FO, FT_, CROWN = 1.5 + S.TUNING["roof"]["overhang_m"], 1.55, .10, -.10
RISE = {k: S.PARTS[k]["height_m"] for k in ("roof_pyramid", "roof_gable", "roof_corrugated")}
SEC = lambda s1, z1=-.004, d=.105: [(.035, z1), (.035, -.045), (.075, z1 - d + .010), (.14, z1 - d), (s1, z1 - d), (s1, z1)]


def _under(y, base, h): return base + h * (1 - abs(y) / E_)


def _ties(mb, z=-.02):
    """Zangen quer durch den offenen Dachraum, mit Bolzen an den Enden: darunter haengt nichts, sie geben dem Raum eine Decke zum Anschauen."""
    for x in (-.80, 0, .80):
        mb.plank((2 * (FO - FT_), .12, .09), (x, 0, z), WOOD, "side", edges="all", ch=.008, end=END)
        for s in (-1, 1): mb.bolt((x + .045, s * (FO - FT_ - .12), z), (1, 0, 0), .012, .008, IRON); mb.bolt((x - .045, s * (FO - FT_ - .12), z), (-1, 0, 0), .012, .008, IRON)


def roof_pyramid(name):
    """Zeltdach mit Schindeln, Bauweise wie das Turmdach (assets_style.roof_pyramid), in den Massen eines Hauses."""
    return A.roof_pyramid(name, pipe=False, size=(E_, RISE["roof_pyramid"], 8, FO, .05, CROWN))      # Das Ofenrohr kommt erst mit einem Ofen (SM_Prop_FlueCap)


def roof_gable(name):
    """Satteldach (First entlang X): Schalung und 9 Reihen Schindeln, Sparrenpaare, First- und Fusspfetten mit Stirnholz, Zangen, Giebel mit
    Deckelschalung, Rundfenster und Zierbrett, Ortgang- und Traufbretter (PAINT_B), Firstblech, Rinnen."""
    mb = Kit(); rng = random.Random(21); base, h = .12, RISE["roof_gable"]; sl = math.hypot(E_, h); up = Vector((0, 0, 1)); nb = 8
    P = [A.Slope((0, -s * E_, base), (s, 0, 0), (0, s * E_, h), sl, lambda q: E_ - .004) for s in (1, -1)]
    for S in P:
        for i in range(nb):
            s0, s1 = i * sl / nb - (.02 if i else 0), min((i + 1) * sl / nb + .02, sl - .004); l = .003 * (i % 2); c = (-1) ** i * .58
            for a, b, o in ((-E_, c + .005, 0), (c - .005, E_, .0015)): A._roof_board(mb, [S.at(a, s0, l + o), S.at(b, s0, l + o), S.at(b, s1, l + o), S.at(a, s1, l + o)], S.n, .024, WOOD)
        A.shakes(mb, rng, S, rows=9, width=.22, accent=(DARK, 0))
        for u in (-1.2, -.6, 0, .6, 1.2, -E_ + .032, E_ - .032): sec = SEC(sl - .075); mb.loft([[S.at(u + o, s, z) for s, z in sec] for o in (-.03, .03)], WOOD, tone=rng.uniform(.9, 1.05))
    mb.plank((2 * E_ + .10, .18, .07), (0, 0, base + h - .145), WOOD, "wall", edges="all", ch=.008, end=END); _ties(mb)
    # Giebelwaende: Bretter mit Deckleisten bis auf die Wandkrone, in der Mitte ein Rundfenster; Friese an den Traufseiten
    R0 = .24; zc = base + h * .40
    for sx in (-1, 1):
        a, b = sorted((sx * FO, sx * (FO - FT_))); m = 11; w = 2 * FO / m
        for i in range(m):
            y0, y1 = -FO + i * w, -FO + (i + 1) * w; mid = y0 < 0 < y1; zt = lambda y: _under(y, base, h) + .018
            pts = [(y0, CROWN), (y1, CROWN), (y1, zt(y1))] + ([(0, zt(0))] if mid else []) + [(y0, zt(y0))]; mb.poly(pts, a, b, "PAINT_A", "yz", tone=rng.uniform(.93, 1.05))
            if 0 < i and abs(y0) > R0 + .06: L = zt(y0) - .06 - CROWN; mb.plank((L, .042, .016), (sx * (FO + .007), y0, CROWN + L / 2 + .002), "PAINT_A", "sidep" if sx < 0 else "post", rot=None if sx < 0 else rotz(90), edges="top", tone=.96)
        mb.lathe([(R0 + .05, -.004), (R0 + .05, .036), (R0 + .03, .046), (R0 - .02, .046), (R0 - .02, -.004)], (sx * FO, 0, zc), "PAINT_B", 20, (sx, 0, 0)); mb.lathe([(R0 - .021, .0465), (R0 - .021, .050)], (sx * FO, 0, zc), "PAL_Glass", 20, (sx, 0, 0))
        for d in (Vector((0, 1, 0)), up): f = Vector((sx * (FO + .057), 0, zc)); mb.stick(f - d * (R0 - .01), f + d * (R0 - .01), .022, .016, "PAINT_B", (sx, 0, 0), edges="none")
        mb.plank((2 * FO + .04, .10, .034), (sx * (FO + .015), 0, CROWN + .045), "PAINT_B", "wall", rot=rotz(90 * sx), edges="all")
        # Ortgang: Bretter unter den Schindeln, Knotenbrett am First
        for S in P: t = 1 if S.ax.x * sx > 0 else -1; mb.stick(S.at(t * (E_ + .012), -.03, -.040), S.at(t * (E_ + .012), sl - .002, -.040), .16, .026, "PAINT_B", (sx, 0, 0), edges="all", ch=.006)
        x = sx * (E_ + .025); mb.poly([(-.12, base + h - .30), (0, base + h - .42), (.12, base + h - .30), (.12, base + h - .10), (0, base + h - .01), (-.12, base + h - .10)], *sorted((x, x + sx * .022)), "PAINT_B", "yz"); mb.bolt((x + sx * .022, 0, base + h - .2), (sx, 0, 0), .014, .008, IRON)
    zf = _under(FO - FT_, base, h) + .015
    for s in (-1, 1):
        for y, t in ((FO - .025, .05), (FO - .075, .05)): z = _under(y, base, h) + .010; mb.plank((2 * (FO - FT_), z - CROWN, t), (0, s * y, (z + CROWN) / 2), WOOD, "wall" if (s < 0) == (y > FO - .05) else "walli", edges="none")
        mb.plank((2 * (FO - FT_) - .01, .12, .10), (0, s * (FO - FT_ - .052), zf - .205), WOOD, "wall", edges="all", ch=.008, end=END)
    for s in (-1, 1):
        mb.plank((2 * E_, .11, .024), (0, s * (E_ + .012), base - .034), "PAINT_B", "wall" if s < 0 else "walli", edges="all"); g = Vector((0, s * (E_ + .087), base - .012)); A.gutter(mb, g - Vector((E_ + .04, 0, 0)), g + Vector((E_ + .04, 0, 0)), hooks=5)
    o = .085 / math.cos(math.atan2(h, E_)); A.hip_cap(mb, (-E_ - .03, 0, base + h + o), (E_ + .03, 0, base + h + o), P[0].n, P[1].n, w=.14, nails=8)
    return mb.build_object(name)


def roof_corrugated(name):
    """Wellblech-Pultdach (steigt nach +Y): zwei Reihen ueberlappender Tafeln (PAINT_A) auf Pfetten und Sparren, Dichtschrauben, Ortgangbleche,
    Rinne an der tiefen Seite, geschlossene Dreiecke aus Brettern, eine blanke Ersatztafel."""
    mb = Kit(); rng = random.Random(31); base, h = .12, RISE["roof_corrugated"]; L = math.hypot(2 * E_, h); S = A.Slope((0, -E_, base), (1, 0, 0), (0, 2 * E_, h), L, lambda q: E_); top = lambda y: base + h * (y + E_) / (2 * E_)
    for u in (-E_ + .05, -1.2, -.6, 0, .6, 1.2, E_ - .05): mb.loft([[S.at(u + o, s, z) for s, z in ((.04, 0), (.04, -.06), (.10, -.11), (L - .10, -.11), (L - .04, -.06), (L - .04, 0))] for o in (-.032, .032)], WOOD, tone=rng.uniform(.9, 1.05))
    n = 6; pur = [.10 + i * (L - .20) / (n - 1) for i in range(n)]; sheets, per = 4, 9
    for s in pur: mb.stick(S.at(-E_, s, .020), S.at(E_, s, .020), .07, .044, WOOD, S.n, edges="none", end=END)
    pitch = 2 * (E_ + .04) / (sheets * per); row = L / 2 + .10
    for j, c in enumerate((-.03 + row / 2, L + .05 - row / 2)):
        for k in range(sheets):
            last = k == sheets - 1; uc = -E_ - .04 + (k + .5) * per * pitch + (0 if last else pitch / 2); waves = per + (0 if last else 1); lift = .0545 + .0045 * j + .0022 * (k % 2)
            corrugated(mb, lambda u, s, f, uc=uc, c=c, lift=lift: S.at(uc + u, c + s, lift + f), waves * pitch, row, waves, TIN if (j, k) == (1, 2) else "PAINT_A", tone=rng.uniform(.93, 1.05))
            for s in pur:
                if abs(s - c) < row / 2 - .03 and not (j == 0 and s > L / 2 - .02):
                    for q in (1, 4, 7): mb.nail(S.at(-E_ - .04 + (k * per + q + .5) * pitch, s, lift + .0105), S.n, .013, .007, TIN, 5)
    # Waende unter dem Dach: Fries vorn und hinten, Seiten aus stehenden Brettern, alles bis auf die Wandkrone
    for s in (-1, 1): z = top(s * (FO - (FT_ if s > 0 else 0))); mb.plank((2 * (FO - FT_), z - CROWN, FT_), (0, s * (FO - FT_ / 2), (z + CROWN) / 2), WOOD, "wall" if s < 0 else "walli", edges="none")
    m = 11; w = 2 * FO / m
    for sx in (-1, 1):
        a, b = sorted((sx * FO, sx * (FO - FT_)))
        for i in range(m): y0, y1 = -FO + i * w, -FO + (i + 1) * w; mb.poly([(y0, CROWN), (y1, CROWN), (y1, top(y1) + .040), (y0, top(y0) + .040)], a, b, WOOD, "yz", tone=rng.uniform(.88, 1.06))
        for i in range(1, m): y = -FO + i * w; q = top(y) - .02 - CROWN; mb.plank((q, .04, .014), (sx * (FO + .006), y, CROWN + q / 2 + .002), WOOD, "wall", rot=rotz(90 * sx) @ roty(-90), edges="none")
        mb.stick(S.at(sx * (E_ + .012), -.02, -.040), S.at(sx * (E_ + .012), L + .02, -.040), .16, .026, "PAINT_B", (sx, 0, 0), edges="all", ch=.006); x = sx * (E_ + .028)
        mb.loft([[S.at(x, s, .078), S.at(x - sx * .14, s, .078), S.at(x - sx * .14, s, .081), S.at(x + sx * .003, s, .081), S.at(x + sx * .003, s, -.01), S.at(x, s, -.01)] for s in (-.05, L + .05)], TIN)
    mb.stick(S.at(-E_ - .02, 0, 0) + Vector((0, -.012, -.05)), S.at(E_ + .02, 0, 0) + Vector((0, -.012, -.05)), .13, .024, "PAINT_B", (0, -1, 0), edges="all"); mb.stick(S.at(-E_ - .02, L, 0) + Vector((0, .012, -.05)), S.at(E_ + .02, L, 0) + Vector((0, .012, -.05)), .16, .024, "PAINT_B", (0, 1, 0), edges="all")
    g = Vector((0, -E_ - .088, base - .005)); A.gutter(mb, g - Vector((E_ + .05, 0, 0)), g + Vector((E_ + .05, 0, 0)), hooks=5); _ties(mb, -.03)
    return mb.build_object(name)


def roof_deck(name):
    """Dachterrasse: begehbare Dielen (PAINT_A) auf Lagerhoelzern und dichter Schalung, darunter Balken von Wand zu Wand, rundum Stirnbrett
    (PAINT_B) mit Tropfblech und zwei Wasserspeier. Gelaender, Luke, Fahne setzt man selbst. Dielen-Oberkante z = 0 = Boden des Spiels."""
    mb = Kit(); rng = random.Random(41); D = 1.62; I = FO - FT_
    for x in (-1.2, -.72, -.24, .24, .72, 1.2): mb.plank((2 * I, .15, .09), (x, 0, -.187), WOOD, "side", edges="all", ch=.008, tone=rng.uniform(.88, 1.05))
    n = 12; w = 2 * I / n
    for i in range(n): mb.plank((2 * I, w + .006, .022), (0, -I + w * (i + .5), -.099 + .003 * (i % 2)), WOOD, "floor", edges="none", tone=rng.uniform(.85, 1.08))
    for x in (-1.44, -.96, -.48, 0, .48, .96, 1.44): mb.plank((2 * D - .06, .06, .040), (x, 0, -.0655), DARK, "floory", edges="none")
    n = 20; w = 2 * D / n
    for i in range(n):
        y = -D + w * (i + .5); cut = [-.96, -.48, 0, .48, .96][(i * 3) % 5]; o = -.0012 * (i % 3)
        for a, b in ((-D, cut), (cut, D)): mb.plank((b - a - .003, w - .006, .045), ((a + b) / 2, y, -.0225 + o), "PAINT_A", "floor", ch=.005, tone=rng.uniform(.92, 1.06))
        for q in (-1.44, -.48, .48, 1.44): mb.nail((q, y, o), (0, 0, 1), .007, .002, segs=4)
    for k in range(4):                                         # Stirnbretter bis unter die Wandkrone, Tropfblech auf der Kante, Leiste
        M = rotz(90 * k); q = lambda u, d, z, M=M: M @ Vector((u, -d, z)); L = D + (.026 if k % 2 == 0 else 0)
        mb.plank((2 * L, .165, .026), q(0, D + .013, -.0925), "PAINT_B", "wall", rot=M, edges="all"); mb.plank((2 * D, .03, .04), q(0, D - .022, -.160), "PAINT_B", "wall", rot=M, edges="none")
        mb.loft([[q(u, d, z) for d, z in ((D - .06, .001), (D + .028, .001), (D + .028, -.045), (D + .032, -.045), (D + .032, .005), (D - .06, .005))] for u in (-L - .004, L + .004)], TIN)
        for u in (-1.2, -.4, .4, 1.2): mb.nail(q(u, D + .026, -.12), M @ Vector((0, -1, 0)), .009, .004)
    for x in (-1.1, 1.1): mb.tube([(x, -D + .05, -.105), (x, -D - .10, -.112), (x, -D - .22, -.150)], .028, TIN, 10)
    return mb.build_object(name)


def roof_cell_flat(name):
    """Vordach-Zelle (faellt nach -Y): Wandleiste, zwei Sparren mit Kopfband, Schalung, vier Reihen Schindeln, Traufbrett, Rueckwand und Pfette bis auf die Wandkrone. In X nahtlos reihbar."""
    mb = Kit(); rng = random.Random(51); h = .30; L = math.hypot(1.0, h); S = A.Slope((0, -.5, .06), (1, 0, 0), (0, 1.0, h), L, lambda q: .496)
    mb.plank((1.0, .13, .05), (0, .475, .285), WOOD, "wall", edges="all", group="@ledger", wrap=True)
    for x in (-.3, .3): mb.loft([[S.at(x + o, s, z) for s, z in ((.03, 0), (.03, -.035), (.08, -.07), (L - .05, -.07), (L - .05, 0))] for o in (-.028, .028)], WOOD)
    for i in range(5): s0, s1 = i * L / 5 - (.015 if i else 0), min((i + 1) * L / 5 + .012, L); l = .002 * (i % 2); mb.loft([[S.at(u, s, z) for s, z in ((s0, l), (s1, l), (s1, l + .02), (s0, l + .02))] for u in (-.5, .5)], WOOD, group=f"@vordach{i}", wrap=True)
    A.shakes(mb, rng, S, rows=4, width=.17, over=.03, base=.024, accent=(DARK, 0)); mb.plank((1.0, .08, .022), (0, -.511, .062), "PAINT_B", "wall", edges="all", group="@trauf", wrap=True)
    # Bis auf die Wandkrone hinunter (10 cm unter der Ebene): hinten zwei Bretter, vorn die Pfette. So bleibt nirgends ein Spalt.
    for i, (z0, z1) in enumerate(((-.10, .075), (.079, .258))): mb.plank((1.0, z1 - z0, .032), (0, .478, (z0 + z1) / 2), WOOD, "wall", edges="all", group=f"@rueck{i}", wrap=True)
    mb.plank((1.0, .10, .09), (0, -.452, -.05), WOOD, "wall", edges="all", group="@pfette", wrap=True)
    for x in (-.3, .3): mb.box((.05, .07, .05), (x, -.452, .018), WOOD, .004)
    return mb.build_object(name)


def roof_patch(name):
    """Dachflicken 1.0 x 0.8 m (flach, Unterseite z = 0): Teerpappe, drei ungleiche Bretter (PAINT_A), eine Blechtafel, zwei Leisten, Naegel."""
    mb = Kit(); rng = random.Random(61); mb.box((.98, .78, .006), (0, 0, .003), "PAL_RockDark", 0.0)
    for y, w, L, a, m in ((-.27, .19, .96, 1.2, "PAINT_A"), (-.03, .21, .99, -1.4, FRESH), (.25, .20, .94, .9, "PAINT_A")): mb.plank((L, w, .024), (rng.uniform(-.004, .004), y, .018), m, "floor", rot=rotz(a), ch=.005, skew=.012, rng=rng)
    for x in (-.33, .30):
        mb.plank((.74, .065, .022), (x, 0, .041), WOOD, "floory", rot=rotz(2 if x < 0 else -1.5), skew=.006, rng=rng)
        for y in (-.31, -.23, -.07, .02, .21, .29): mb.nail((x + rng.uniform(-.012, .012), y, .052), (0, 0, 1), .009, .003)
    mb.box((.30, .27, .004), (.01, .05, .033), "PAL_MetalRust", 0.0, rot=rotz(6))
    for sx in (-1, 1):
        for sy in (-1, 1): mb.nail((.01 + sx * .125, .05 + sy * .11, .035), (0, 0, 1), .009, .003)
    return mb.build_object(name)


TRAP_RIM = .04      # Rahmenbreite der Falltuer (BuildShapes.Trapdoor: trap_rim_m / 2); Angel = Innenkante hinten, Oberkante


def door_trap(name):
    """Falltuer, Rahmen (Bodenzelle): vier Hoelzer (PAINT_B), innen unten eine Falzleiste als Auflage, hinten Angelplatten, vorn das Schliessblech.
    Die Klappe ist ein eigenes Modell (door_trap_leaf), das Spiel dreht sie um die Angel."""
    mb = Kit(); f = TRAP_RIM; i2 = .5 - f
    for s in (-1, 1):
        mb.plank((CELL, f, FT), (0, s * (.5 - f / 2), -FT / 2), "PAINT_B", "floor", ch=.004); mb.plank((2 * i2, f, FT), (s * (.5 - f / 2), 0, -FT / 2), "PAINT_B", "floory", ch=.004)
        mb.plank((2 * i2, .026, .022), (0, s * (i2 - .013), -.089), DARK, "floor", edges="none"); mb.plank((2 * i2 - .052, .026, .022), (s * (i2 - .013), 0, -.089), DARK, "floory", edges="none")
        for t in (-1, 1): mb.nail((s * (.5 - f / 2), t * (.5 - f / 2), 0), (0, 0, 1), .008, .003, IRON, 6)
    for x in (-.27, .27):
        mb.box((.09, .030, .003), (x, i2 + .022, .0010), IRON, 0.0)
        for s in (-1, 1): mb.nail((x + s * .030, i2 + .022, .0025), (0, 0, 1), .006, .003, TIN, 6)
    mb.box((.10, .028, .003), (0, -i2 - .018, .0010), IRON, 0.0); mb.box((.034, .012, .030), (0, -i2 + .004, -.052), IRON, 0.0)
    return mb.build_object(name)


def door_trap_leaf(name):
    """Klappe der Falltuer, geschlossen, Ursprung = Angel (Oberkante hinten, sie liegt nach -Y): fuenf Bohlen (PAINT_A) buendig mit dem Boden, darauf zwei
    Langbaender mit Rollen in der Angel, vorn versenkter Zugring; darunter zwei Querleisten mit Strebe und Naegeln (sieht man bei offener Klappe)."""
    mb = Kit(); rng = random.Random(12); L = CELL - 2 * TRAP_RIM; g = .003; w = (L - 2 * g) / 5; zb = -.044
    for k in range(5): mb.plank((L - 2 * g - (0, .004, .001, .005, .002)[k], w - .004, .042), (0, -g - w * (k + .5), -.023), "PAINT_A", "floor", ch=.005)
    for x in (-.27, .27):
        mb.plank((L - .075, .09, .027), (x, -L / 2, zb - .0135), WOOD, "floory", rot=roty(180), ch=.005)
        for k in range(5):
            for s in (-1, 1): mb.nail((x + s * .026, -g - w * (k + .5) + s * .03, zb - .027), (0, 0, -1), .006, .003, IRON, 5)
        mb.strap((x, -.004, -.0015), (x, -.62, -.0015), .042, .0045, IRON, (0, 0, 1), 5, .007)
        mb.rod((x - .032, 0, .002), (x + .032, 0, .002), .0075, None, IRON, 8)
    mb.stick((-.222, -.80, zb - .0125), (.222, -.12, zb - .0125), .075, .022, WOOD, (0, 0, -1), ch=.004)
    y = -L + .085; mb.box((.13, .10, .003), (0, y, -.0008), IRON, 0.0); mb.coil((0, y - .006, .0050), (0, 0, 1), .034, .0045, BRASS, 16, 6); mb.box((.024, .020, .009), (0, y + .030, .0040), IRON, 0.0)
    for sx in (-1, 1):
        for sy in (-1, 1): mb.nail((sx * .054, y + sy * .040, .0005), (0, 0, 1), .006, .003, TIN, 5)
    return mb.build_object(name)


# --- Technik und Schmuck aussen (Pivot auf der Wandflaeche y = 0, das Teil ragt nach -Y) ------------------------------
def _plate(mb, x, z, w, h, k=2, mat=IRON):
    mb.box((w, .008, h), (x, -.004, z), mat, 0.0)
    for i in range(k): mb.bolt((x, -.008, z + (i / (k - 1) - .5) * h * .76), (0, -1, 0), .010, .007, TIN, washer=False)


WALL_GAP = .06        # Anbauteile beginnen 6 cm vor der Wandachse: vor der 10-cm-Wand, Blockbohlen buendig
POST_T = .09; POST_FRONT = WALL_GAP + POST_T
SOLAR = "PAL_EnamelBlue"


def _wall_post(mb, h, lift):
    """Pfosten vor der Wand (Rueckseite y = +POST_T, Vorderseite y = 0), Fuss bei z = -lift, mit Eisenschuh. Traegt Glocke und Seilzug auch ueber einem Gelaender."""
    mb.plank((h - .02, .11, POST_T), (0, POST_T / 2, h / 2 + .01 - lift), WOOD, "post", edges="all", end=END)
    mb.box((.13, POST_T + .016, .012), (0, POST_T / 2, .006 - lift), IRON, 0.0)
    for sx in (-1, 1): mb.box((.008, .06, .16), (sx * .059, POST_T / 2, .092 - lift), IRON, 0.0); mb.bolt((sx * .063, POST_T / 2, .12 - lift), (sx, 0, 0), .011, .007, TIN, washer=False)


def util_pulley(name):
    """Seilzug: Kragarm 1.1 m aus Kantholz mit Strebe, eiserner Kloben mit Holzrolle, Tau mit Haken und Lastkorb aus Segeltuch, Klampe mit
    Restseil, alles an einem Pfosten vor der Wand. Pivot = Fuss der Wandkante."""
    mb = Kit(); y0 = -1.0; _wall_post(mb, 2.35, 2.20)
    mb.plank((.42, .16, .05), (0, -.025, -.10), WOOD, "post", edges="all"); mb.plank((1.10, .10, .10), (0, -.55, .05), WOOD, "side", edges="all", ch=.008, end=END); mb.stick((0, -.05, -.27), (0, -.70, .002), .08, .07, WOOD, (0, -.4, -1), edges="all", end=END)
    for z in (-.25, .06): mb.bolt((.045, -.05, z - .02), (0, -1, 0), .012, .008, IRON); mb.bolt((-.045, -.05, z - .02), (0, -1, 0), .012, .008, IRON)
    for sx in (-1, 1): mb.box((.005, .05, .22), (sx * .0525, y0, .0), IRON, 0.0); mb.box((.005, .045, .10), (sx * .036, y0, -.155), IRON, 0.0); mb.stick((sx * .0525, y0, -.108), (sx * .036, y0, -.112), .045, .006, IRON, (0, 0, 1), edges="none")
    mb.rod((-.062, y0, -.165), (.062, y0, -.165), .010, None, TIN, 8); prof = [(.05, -.026), (.074, -.024), (.060, -.008), (.060, .008), (.074, .024), (.05, .026)]; mb.lathe(prof, (0, y0, -.165), DARK, 18, (1, 0, 0), soft=False)
    zb = -1.18; r = .067; mb.tube([(0, y0 - r, zb + .16), (0, y0 - r, -.165)] + [(0, y0 - math.cos(a) * r, -.165 + math.sin(a) * r) for a in (.6, 1.2, math.pi / 2, 1.95, 2.55)] + [(0, y0 + r, -.165)] + [(0, y0 + r + (-.085 - y0 - r) * t, -.165 - .275 * t - 1.15 * t * (1 - t)) for t in (.12, .25, .4, .55, .7, .85, 1)], .012, "PAL_Rope", 7)
    mb.plank((.22, .06, .03), (0, -.015, -.44), WOOD, "post", edges="all"); mb.box((.16, .022, .024), (0, -.062, -.44), IRON, .004); mb.box((.03, .03, .024), (0, -.04, -.44), IRON, 0.0)
    for k in range(3): mb.coil((0, -.062 - .006 * k, -.47 - .012 * k), (0, -1, .05), .062 + .006 * k, .010, "PAL_Rope", 14, 5, 1.5)
    c = Vector((0, y0 - r, 0)); mb.lathe([(.006, .02), (.016, .035), (.016, .075), (.006, .09)], c + Vector((0, 0, zb + .13)), IRON, 10)
    mb.tube([c + Vector((0, 0, zb + .16)), c + Vector((0, 0, zb + .11)), c + Vector((.028, 0, zb + .085)), c + Vector((.028, 0, zb + .055)), c + Vector((0, 0, zb + .035)), c + Vector((-.026, 0, zb + .055))], .008, IRON, 6)
    n = 16; ring = lambda R, z, wob=0: [c + Vector((math.cos(math.tau * i / n) * R * (1 + wob * math.cos(i * 2.6)), math.sin(math.tau * i / n) * R * (1 + wob * math.sin(i * 1.9)), z)) for i in range(n)]
    mb.loft([ring(.13, zb - .56), ring(.17, zb - .53, .03), ring(.19, zb - .38, .03), ring(.18, zb - .22, .02), ring(.185, zb - .20), ring(.165, zb - .20), ring(.16, zb - .24)], "PAL_Canvas", "PAL_CrateStencil", True); mb.coil(c + Vector((0, 0, zb - .21)), (0, 0, 1), .184, .010, "PAL_Rope", 18, 5)
    for a in (.4, .4 + math.tau / 3, .4 + 2 * math.tau / 3): d = Vector((math.cos(a), math.sin(a), 0)); mb.tube([c + d * .181 + Vector((0, 0, zb - .205)), c + d * .09 + Vector((0, 0, zb - .06)), c + Vector((d.x * .008, d.y * .008, zb + .035))], .007, "PAL_Rope", 5)
    return moved(mb.build_object(name), Matrix.Translation((0, -POST_FRONT, 2.20)))


def util_lightning_rod(name):
    """Blitzableiter fuers Dach: 2.6 m Stange auf einer verschraubten Fussplatte mit drei Streben, Porzellankugel, Messingspitze mit Krone,
    Ableiter mit Klemme. Pivot = Fussplatte Mitte."""
    mb = Kit(); mb.box((.28, .28, .014), (0, 0, .007), IRON, .003); mb.lathe([(.055, .014), (.055, .030), (.032, .040), (.032, .110), (.020, .120)], (0, 0, 0), IRON, 14)
    for sx in (-1, 1):
        for sy in (-1, 1): mb.bolt((sx * .11, sy * .11, .014), (0, 0, 1), .012, .008, TIN)
    for k in range(3):
        d = Vector((math.cos(math.tau * k / 3 + .5), math.sin(math.tau * k / 3 + .5), 0)); mb.tube([d * .112 + Vector((0, 0, .012)), d * .085 + Vector((0, 0, .14)), d * .030 + Vector((0, 0, .46)), d * .016 + Vector((0, 0, .52))], .008, IRON, 6)
    mb.lathe([(.016, .47), (.030, .475), (.030, .525), (.016, .53)], (0, 0, 0), IRON, 12); mb.rod((0, 0, .10), (0, 0, 2.25), .018, .012, TIN, 10)
    mb.lathe([(.012, 1.60), (.045, 1.63), (.062, 1.675), (.045, 1.72), (.012, 1.75)], (0, 0, 0), "PAL_CrateStencil", 16); mb.lathe([(.013, 2.22), (.022, 2.24), (.022, 2.28), (.012, 2.30), (.010, 2.50), (.001, 2.60)], (0, 0, 0), BRASS, 10)
    for k in range(3): a = math.tau * k / 3 + .5; d = Vector((math.cos(a), math.sin(a), 0)); mb.tube([Vector((0, 0, 2.26)) + d * .015, Vector((0, 0, 2.29)) + d * .075, Vector((0, 0, 2.39)) + d * .105], [.007, .006, .0015], BRASS, 6)
    mb.lathe([(.014, .70), (.026, .705), (.026, .745), (.014, .75)], (0, 0, 0), BRASS, 10); mb.tube([(.024, 0, .725), (.05, .01, .66), (.055, .02, .30), (.075, .03, .06), (.10, .035, .022), (.135, .04, .022)], .006, "PAL_MetalRust", 6)
    return mb.build_object(name)


def util_bell(name):
    """Alarmglocke: geschwungener Schmiedearm, Messingglocke mit Wulst, Kloeppel, Zugseil mit Knoten und Holzgriff, an einem Pfosten vor der
    Wand. Pivot = Fuss der Wandkante."""
    mb = Kit(); y = -.30; _wall_post(mb, 2.10, 1.75); mb.plank((.42, .15, .03), (0, -.015, .02), WOOD, "post", edges="all"); mb.box((.06, .008, .32), (0, -.034, .02), IRON, 0.0)
    for z in (-.10, .14): mb.bolt((0, -.038, z), (0, -1, 0), .011, .007, TIN, washer=False)
    mb.tube([(0, -.036, .12), (0, -.14, .175), (0, -.25, .18), (0, -.34, .155), (0, -.37, .12)], [.013, .013, .012, .010, .006], IRON, 8); mb.tube([(0, -.036, -.08), (0, -.10, -.02), (0, -.16, .08), (0, -.20, .172)], .008, IRON, 6)
    mb.tube([(0, y, .172), (0, y, .10)], .008, IRON, 8); mb.lathe([(.012, .0), (.030, .008), (.030, .024), (.012, .034)], (0, y, .078), BRASS, 14)
    o = [(.115, -.150), (.122, -.140), (.104, -.115), (.082, -.060), (.074, -.010), (.066, .030), (.045, .062), (.018, .080)]; i = [(.012, .055), (.055, .020), (.064, -.060), (.092, -.125), (.103, -.150)]
    n = 20; pr = i + o; vs = [Vector((math.cos(math.tau * k / n) * r, y + math.sin(math.tau * k / n) * r, z)) for r, z in pr for k in range(n)]; m = len(pr)
    mb.isle(vs, [(tuple(range(n)), BRASS, False), (tuple(range((m - 1) * n, m * n)), BRASS, False)] + [((r * n + k, r * n + (k + 1) % n, r * n + n + (k + 1) % n, r * n + n + k), BRASS, r != len(i) - 1) for r in range(m - 1) for k in range(n)])
    mb.tube([(0, y, .056), (0, y, -.13)], .005, IRON, 6); mb.lathe([(.006, -.185), (.022, -.175), (.026, -.155), (.012, -.130)], (0, y, 0), IRON, 12)
    mb.tube([(0, y, -.18), (.004, y + .004, -.32), (-.003, y, -.50), (0, y, -.62)], .008, "PAL_Rope", 6); mb.lathe([(.008, -.40), (.017, -.385), (.008, -.37)], (0, y, 0), "PAL_Rope", 8); mb.lathe([(.010, -.74), (.020, -.72), (.017, -.67), (.020, -.63), (.010, -.61)], (0, y, 0), "PAL_SignalRed", 12)
    return moved(mb.build_object(name), Matrix.Translation((0, -POST_FRONT, 1.75)))


def util_solar_mount(name):
    """Solarhalterung: Gestell 35 Grad geneigt aus zwei Wandkonsolen, zwei Schienen mit Klemmen, Kabelrohr und Anschlusskasten. Darauf ein
    kleines Panel mit 4 x 4 Zellen. Steht frei auf Dach oder Boden. Pivot = Boden Mitte."""
    mb = Kit(); a = math.radians(35); top = Vector((0, -.07, .66)); d = Vector((0, -math.cos(a), -math.sin(a))); nr = Vector((0, -math.sin(a), math.cos(a))); L = .84
    for x in (-.36, .36):
        X = Vector((x, 0, 0)); _plate(mb, x, .36, .07, .72, 3); mb.stick(X + top, X + top + d * L, .04, .05, "PAINT_A", nr, edges="all", ch=.004); e = X + top + d * (L - .10)
        mb.stick(X + Vector((0, -.012, .06)), e - nr * .022, .035, .035, "PAINT_A", (0, 0, 1), edges="all", ch=.004); mb.box((.05, .06, .05), X + Vector((0, -.036, .645)), IRON, 0.0); mb.box((.05, .035, .05), X + Vector((0, -.024, .065)), IRON, 0.0); mb.rod(e - nr * .018 - Vector((.03, 0, 0)), e - nr * .018 + Vector((.03, 0, 0)), .009, None, TIN, 8)
    for t in (.16, .68):
        c = top + d * t + nr * .040; mb.stick(c - Vector((.50, 0, 0)), c + Vector((.50, 0, 0)), .045, .030, TIN, nr, edges="none")
        for x in (-.44, .44): mb.stick(c + Vector((x, 0, 0)) + nr * .015, c + Vector((x, 0, 0)) + nr * .055, .03, .008, IRON, (1, 0, 0), edges="none"); mb.stick(c + Vector((x, 0, 0)) + nr * .055 - d * .02, c + Vector((x, 0, 0)) + nr * .055 + d * .02, .03, .006, IRON, nr, edges="none")
    mb.box((.16, .07, .20), (0, -.035, .24), "PAINT_B", .005); mb.box((.10, .004, .06), (0, -.071, .28), "PAL_SignalRed", 0.0); mb.nail((0, -.0725, .20), (0, -1, 0), .008, .003, IRON, 6)
    mb.tube([(.03, -.035, .335), (.03, -.05, .42), (.05, -.12, .50), (.06, -.18, .555)], .009, IRON, 6); mb.tube([(-.03, -.025, .145), (-.03, -.020, .07), (-.03, -.018, .0)], .009, IRON, 6)
    mid = top + d * .42 + nr * .072; mb.stick(mid - d * .39, mid + d * .39, .84, .032, TIN, nr, edges="all", ch=.004)
    for i in range(4):
        for k in range(4): c = mid + Vector((-.300 + .200 * i, 0, 0)) + d * (-.279 + .186 * k) + nr * .0175; mb.stick(c - d * .088, c + d * .088, .188, .004, SOLAR, nr, edges="none")
    for x in (-.36, .36): mb.box((.10, .10, .012), (x, -.05, .006), IRON, 0.0)
    return moved(mb.build_object(name), Matrix.Translation((0, .385, 0)))


def util_flower_box(name):
    """Blumenkasten 0.9 m: Bretterkasten (PAINT_A) mit Leisten (PAINT_B) auf zwei Eisenkonsolen, Erde, Blattwerk und Bluehendes in drei Farben,
    haengende Ranken. Pivot = Fuss der Wandkante, der Kasten haengt auf Bruesthoehe."""
    mb = Kit(); rng = random.Random(77); y0, y1 = -.255, -.030; h = .20; yc = (y0 + y1) / 2
    for x in (-.30, .30): _plate(mb, x, -.09, .035, .20); mb.box((.03, .235, .008), (x, -.1215, -.004), IRON, 0.0); mb.tube([(x, -.008, -.17), (x, -.07, -.14), (x, -.16, -.06), (x, -.225, -.008)], .007, IRON, 6); mb.box((.03, .008, .05), (x, -.259, .017), IRON, 0.0)
    mb.box((.86, y1 - y0 - .03, .02), (0, yc, .012), WOOD, 0.0)
    for k in range(2):
        z = .003 + (k + .5) * (h - .004) / 2; q = (h - .004) / 2 - .003
        for y, l in ((y0 + .009, "wall"), (y1 - .009, "walli")): mb.plank((.90, q, .018), (0, y, z), "PAINT_A", l, edges="all", ch=.004)
        for s in (-1, 1): mb.plank((y1 - y0 - .036, q, .018), (s * .441, yc, z), "PAINT_A", "side", edges="all", ch=.004)
    for y in (y0 - .004, y1 + .004): mb.plank((.93, .024, .034), (0, y, h - .005), "PAINT_B", "wall", edges="all", ch=.004)
    for s in (-1, 1): mb.plank((h - .024, .05, .012), (s * .425, y0 - .006, h / 2 - .011), "PAINT_B", "post", ch=.004)
    mb.box((.862, y1 - y0 - .034, .05), (0, yc, h - .045), "PAL_Dirt", 0.0); zs = h - .02
    for i in range(46):
        b = Vector((rng.uniform(-.41, .41), rng.uniform(y0 + .04, y1 - .04), zs)); a = rng.uniform(0, math.tau); l = rng.uniform(.10, .19); A.leaf_wedge(mb, b, b + Vector((math.cos(a) * l * .55, math.sin(a) * l * .40, l)), .055, "PAL_Leaf" if i % 3 else "PAL_LeafBirch", "PAL_Leaf")
    for i in range(12):
        x = -.40 + i * .073 + rng.uniform(-.02, .02); b = Vector((x, y0 + .03, h + .015)); A.leaf_wedge(mb, b, b + Vector((rng.uniform(-.03, .03), -.075, -.02)), .05, "PAL_LeafBirch", "PAL_Leaf"); q = b + Vector((0, -.055, -.01)); A.leaf_wedge(mb, q, q + Vector((rng.uniform(-.04, .04), -.02, -rng.uniform(.08, .16))), .05, "PAL_Leaf", "PAL_Leaf")
    cols = ("PAL_SignalRed", "PAL_FlowerWhite", "PAL_FlowerYellow", "PAL_FlowerViolet")
    for i in range(22):
        c = Vector((-.40 + i * .038, rng.uniform(y0 + .03, y1 - .05), h + rng.uniform(.10, .19))); m = cols[(i * 7 + i // 3) % 4]; r = rng.uniform(.020, .028); mb.tube([(c.x, c.y, zs), c], .003, "PAL_Leaf", 3); t = rng.uniform(0, 1)
        n = Vector((rng.uniform(-.3, .3), -.6, .8)).normalized(); x, u, v = Kit.frame(n); P = [c + u * math.cos(t + math.tau * k / 10) * (r if k % 2 else r * .55) + v * math.sin(t + math.tau * k / 10) * (r if k % 2 else r * .55) + n * (.004 if k % 2 else 0) for k in range(10)]
        mb.isle(P + [c - n * .004, c + n * .003], [((k, (k + 1) % 10, 11), m, False) for k in range(10)] + [(((k + 1) % 10, k, 10), m, False) for k in range(10)]); mb.nail(c + n * .003, n, .007, .004, "PAL_FlowerYellow" if m != "PAL_FlowerYellow" else "PAL_Bark", 5)
    return moved(mb.build_object(name), Matrix.Translation((0, -WALL_GAP, .80)))


def util_balcony_cell(name):
    """Balkonzelle (Auskragung nach -Y, Wand bei y = +0.5): Dielen wie der Boden, darunter zwei Kragbalken mit profilierten Koepfen, Randbalken,
    Kopfbaender auf Wandstielen, Bolzen. In X nahtlos reihbar. Pivot Oberkante Mitte."""
    mb = Kit(); A.deck_boards(mb, battens=False); t = -.0465
    mb.plank((1.0, .12, .05), (0, .474, t - .06), WOOD, "wall", edges="none", group="@balkonwand", wrap=True); mb.plank((1.0, .10, .04), (0, -.478, t - .05), WOOD, "wall", edges="all", group="@balkonrand", wrap=True)
    for x in (-.3, .3):
        mb.loft([[Vector((x + o, y, z)) for y, z in ((-.457, t), (-.457, t - .08), (-.40, t - .13), (-.36, t - .14), (.448, t - .14), (.448, t))] for o in (-.04, .04)], WOOD); mb.plank((.62, .08, .06), (x, .468, t - .12 - .31), WOOD, "post", edges="all")
        mb.stick((x, .435, t - .66), (x, -.24, t - .142), .075, .07, WOOD, (0, -.7, -1), edges="all")
        mb.bolt((x, .438, t - .30), (0, -1, 0), .010, .006, IRON)
        for s in (-1, 1): mb.box((.004, .16, .06), (x + s * .042, -.17, t - .11), IRON, 0.0); mb.nail((x + s * .044, -.21, t - .11), (s, 0, 0), .009, .004, TIN, 6); mb.nail((x + s * .044, -.13, t - .11), (s, 0, 0), .009, .004, TIN, 6)
    return mb.build_object(name)


# --- Verzeichnis -----------------------------------------------------------------------------------------------------
PARTS = {f.__name__: f for f in (
    floor_planks, floor_logs, floor_grate, floor_parquet, floor_stone,
    wall_planks, wall_logs, wall_shingles, wall_metal, wall_stone, wall_timber, W_.wall_porch, W_.wall_porch_rail, wall_half, wall_window_small, wall_window_large, wall_door_frame, wall_panorama,
    door_plank, door_dutch, door_glass, window_shutters, window_single, window_round, window_cross, window_slide, window_boards_small, window_boards_large,
    stair_straight, stair_house, railing_wood, railing_rope, railing_lattice, railing_metal,
    # Modelle auf Vorrat: das Spiel setzt diese Slots noch nicht (tuning.build.place.slots / stair_parts, BuildShapes.Part)
    door_trap, stair_ladder, stair_switch, stair_spiral, roof_pyramid, roof_gable, roof_corrugated, roof_deck, roof_cell_flat, roof_patch,
    util_pulley, util_lightning_rod, util_bell, util_solar_mount, util_flower_box, util_balcony_cell)}
# Zustands-Varianten (Ruine): (Id, Zustand) -> Funktion
VARIANTS = {
    ("stair_straight", "Broken"): lambda n: stair_straight(n, broken=True),
    ("wall_window_large", "Broken"): lambda n: wall_window_large(n, damaged=True),
    ("window_cross", "Broken"): lambda n: window_cross(n, broken=True),
    ("window_cross", "Boarded"): window_boards_large,
    ("railing_wood", "Broken"): railing_wood_broken,
    ("door_trap", "Leaf"): door_trap_leaf,                                       # beweglicher Fluegel, Ursprung = Angel
}


for _pid, _fn in (("wall_window_small", wall_window_small), ("wall_window_large", wall_window_large), ("wall_door_frame", wall_door_frame)):
    for _clad in ("logs", "shingles", "metal", "stone", "timber"): VARIANTS[(_pid, _clad.capitalize())] = lambda n, fn=_fn, c=_clad: fn(n, clad=c)


def model_name(pid, state=""):
    return f"SM_Build_{pid}" + (f"_{state}" if state else "")
