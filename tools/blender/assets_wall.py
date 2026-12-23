"""Feldsteinwand, Fachwerkwand und die Ecken der Waende (23.12.2026). Die Haeute (stone, timber) liefern ganze Waende und Waende mit
Oeffnung (assets_build.py), Rahmen und Masse kommen von dort. Blender: Wand liegt in XZ, Aussenseite -Y, Zelle 1 m, Hoehe 2.4 m.
Aussen trifft Zelle auf Zelle: Das Bruchmuster der Steine ist auf 1 m periodisch, Balken und Riegel laufen durch, Pfosten stehen je
zur Haelfte beidseits der Zellkante. Gestrichen wird der Putz (PAINT_A), am Fachwerk auch das Holz (PAINT_B); Stein bleibt Stein.
Ecken (SM_Prop_Corner<Verkleidung>): Pivot = Eckpunkt unten, frei ist das Viertel +X / -Y. Die eine Wand laeuft nach -X (aussen -Y),
die andere nach +Y (aussen +X)."""
import math, random
from mathutils import Vector
import assets_style as A
from assets_style import Kit

H = 2.4
STONES = ("PAL_Fieldstone", "PAL_FieldstoneLight", "PAL_FieldstoneDark", "PAL_Fieldstone", "PAL_Rock", "PAL_FieldstoneLight")
WOOD, DARK, END = "PAL_WoodWeathered", "PAL_WoodDark", "PAL_WoodEnd"
OUT = .080                                    # so weit steht der hoechste Stein vor der Wandachse
RAIL = (.78, .89)                             # Brustriegel: Oberkante unter dem grossen Fenster


def rects(hole, x0=-.5, x1=.5, z0=0.0, z1=H):
    """Rechteck ohne Oeffnung: hoechstens vier Rechtecke (x0, x1, z0, z1)."""
    if not hole or x1 <= hole[0] or x0 >= hole[1] or z1 <= hole[2] or z0 >= hole[3]: return [(x0, x1, z0, z1)]
    a, b = max(x0, hole[0]), min(x1, hole[1]); out = [(x0, a, z0, z1), (b, x1, z0, z1), (a, b, z0, hole[2]), (a, b, hole[3], z1)]
    return [q for q in out if q[1] - q[0] > .006 and q[3] - q[2] > .006]


def _area(P): return abs(sum(P[i - 1][0] * p[1] - p[0] * P[i - 1][1] for i, p in enumerate(P))) / 2 if len(P) > 2 else 0.0


def _outside(P, hole):
    """Vieleck neben der Oeffnung: von den vier Seiten bleibt die mit dem groessten Rest."""
    if not hole: return P
    x0, x1, lo, hi = hole
    if max(p[0] for p in P) <= x0 or min(p[0] for p in P) >= x1 or max(p[1] for p in P) <= lo or min(p[1] for p in P) >= hi: return P
    return max((A._clip(P, f) for f in (lambda p: x0 - p[0], lambda p: p[0] - x1, lambda p: lo - p[1], lambda p: p[1] - hi)), key=_area)


def _field(seed, count, flat):
    """Steinmitten, auf 1 m in x periodisch, in z unten und oben frei; flat staucht den Abstand in z (liegende Steine)."""
    rng = random.Random(seed); pts = []; gap = .97 / math.sqrt(count / H * flat) * .86; tries = 0
    while len(pts) < count and tries < 40000:
        tries += 1; p = (rng.uniform(-.5, .5), rng.uniform(.03, H - .03)); need = gap * (1.12 if p[1] < .5 else 1.0) * (1 - tries / 90000)
        if all(min(math.hypot(p[0] - q[0] + i, (p[1] - q[1]) * flat) for i in (-1, 0, 1)) > need for q in pts): pts.append(p)
    return pts


def stone_face(mb, holes=(), count=66, seed=23):
    """Bruchsteine in Moertel: liegende, ungleiche Steine, jeder mit eigener Tiefe, Farbe und gebrochener Kante."""
    flat = 1.55; g = .0065; sites = _field(seed, count, flat); every = [(x + i, z, k) for k, (x, z) in enumerate(sites) for i in (-1, 0, 1)]; rng = random.Random(seed + 1)
    look = [(rng.choice(STONES), rng.uniform(.058, OUT), rng.uniform(.86, 1.10), (rng.uniform(-.05, .05), rng.uniform(-.07, .03))) for _ in sites]
    for x, z, k in every:
        P = [(x - .6, z - .5), (x + .6, z - .5), (x + .6, z + .5), (x - .6, z + .5)]
        for x2, z2, _ in every:
            dx, dz = x2 - x, (z2 - z) * flat; r = math.hypot(dx, dz)
            if r < 1e-6 or r > 1.3 or not P: continue
            P = A._clip(P, lambda p: r / 2 - g - ((p[0] - x) * dx + (p[1] - z) * flat * dz) / r)
        for f in (lambda p: .5 - p[0], lambda p: .5 + p[0], lambda p: H - .002 - p[1], lambda p: p[1]): P = A._clip(P, f) if len(P) > 2 else []
        for hole in holes: P = _outside(P, hole) if len(P) > 2 else []
        P = [p for n, p in enumerate(P) if math.hypot(p[0] - P[n - 1][0], p[1] - P[n - 1][1]) > .006]
        if len(P) < 3 or _area(P) < .0012: continue
        mat, out, tone, tilt = look[k]; m = (sum(p[0] for p in P) / len(P), sum(p[1] for p in P) / len(P))
        edge = lambda p: abs(abs(p[0]) - .5) < 1e-4
        def inn(p, by):
            d = Vector((m[0] - p[0], m[1] - p[1])); d = d.normalized() * min(by, d.length * .5); return (p[0] + (0 if edge(p) else d.x), p[1] + d.y)
        def y(p, dep): return -max(.048, dep + (0 if edge(p) else tilt[0] * (p[0] - m[0])) + tilt[1] * (p[1] - m[1]))
        mb.loft([[Vector((p[0], -.03, p[1])) for p in P], [Vector((p[0], y(p, out - .013), p[1])) for p in P], [Vector((q[0], y(p, out), q[1])) for p in P for q in (inn(p, .014),)]],
                mat, tone=tone, group=f"stein{k}", wrap=True)


def skin_stone(mb, hole=None):
    """Aussen Feldstein in Moertel, ueber der Oeffnung ein Balken als Sturz, innen glatter Putz (PAINT_A) mit Sockelbrett und Kopfleiste."""
    holes = []
    if hole:
        full = hole[0] <= -.499; a, b = (-.5, .5) if full else (max(hole[0] - .10, -.5), min(hole[1] + .10, .5)); zt = hole[3]; holes = [hole, (a - (.01 if full else 0), b + (.01 if full else 0), zt, zt + .135)]
        mb.plank((b - a, .13, .062), ((a + b) / 2, -.055, zt + .0665), DARK, "wall", ch=.007, group="@sturz" if full else None, wrap=full)
    stone_face(mb, holes)
    for x0, x1, z0, z1 in rects(hole): mb.poly([(x0, z0), (x1, z0), (x1, z1), (x0, z1)], -.049, .010, "PAL_Ash", "xz", group="@moertel", wrap=True)
    plaster(mb, hole, .010, .036); inside_rails(mb, hole, .036, .052)


CUTS_X = (-.5, -.425, -.30, 0.0, .30, .425, .5); CUTS_Z = (0.0, .125, .20, .45, .70, .775, .90, .98, 1.35, 1.85, 2.18, 2.265, H)
def plaster(mb, hole, y0, y1, wrap=True):
    """Putzflaeche als Netz: Ecken neben den Balken tragen deren Schatten, die Mitte des Felds bleibt hell."""
    for x0, x1, z0, z1 in rects(hole):
        xs = [x0] + [c for c in CUTS_X if x0 + .03 < c < x1 - .03] + [x1]; zs = [z0] + [c for c in CUTS_Z if z0 + .03 < c < z1 - .03] + [z1]; n, m = len(xs), len(zs)
        vs = [(x, y, z) for y in (y0, y1) for z in zs for x in xs]; v = lambda s, i, k: s * n * m + k * n + i; fs = []
        for i in range(n - 1):
            for k in range(m - 1):
                for s in (0, 1): fs.append(((v(s, i, k), v(s, i + 1, k), v(s, i + 1, k + 1), v(s, i, k + 1)), "PAINT_A", False))
        rim = [(i, 0) for i in range(n)] + [(n - 1, k) for k in range(1, m)] + [(i, m - 1) for i in range(n - 2, -1, -1)] + [(0, k) for k in range(m - 2, 0, -1)]
        for a, b in zip(rim, rim[1:] + rim[:1]): fs.append(((v(0, *a), v(0, *b), v(1, *b), v(1, *a)), "PAINT_A", False))
        mb.isle(vs, fs, group="@putz", wrap=wrap)


def inside_rails(mb, hole, y0, y1):
    for z, h in ((.055, .11), (2.365, .07)):
        for a, b in ([(-.5, .5)] if not hole or z + h / 2 <= hole[2] or z - h / 2 >= hole[3] else [(-.5, hole[0]), (hole[1], .5)]):
            if b - a > .02: A.rail(mb, z, h, y0, y1, x0=a, x1=b)


def _beam(mb, x0, x1, z0, z1, ya, yb, wrap=False, tone=1.0, group=None):
    """Kantholz im Gefach: liegend oder stehend, Schauseite aussen (ya < yb) mit gebrochenen Kanten."""
    lying = x1 - x0 >= z1 - z0; L, W = (x1 - x0, z1 - z0) if lying else (z1 - z0, x1 - x0)
    lay = ("wall" if lying else "post") if ya + yb < 0 else ("walli" if lying else "posti")
    mb.plank((L, W, yb - ya), ((x0 + x1) / 2, (ya + yb) / 2, (z0 + z1) / 2), "PAINT_B", lay, ch=.006, wrap=wrap, tone=tone, group=group)


def skin_timber(mb, hole=None):
    """Fachwerk: Schwelle, Brustriegel, Raehm und Pfosten, unten ein Andreaskreuz, dazwischen Putz (PAINT_A); innen dasselbe Holz ohne Kreuz."""
    ya, yb = -.0445, -.016; W = .062; r0, r1 = RAIL; top = 2.27; door = hole is not None and hole[2] <= 0; full = hole is not None and hole[0] <= -.499
    plaster(mb, hole, -.028, .024, wrap=False)
    for a, b, side in ((ya, yb, -1), (.012, .042, 1)):
        cut = (lambda z0, z1: [(-.5, .5)] if not hole or z1 <= hole[2] + 1e-6 or z0 >= hole[3] - 1e-6 else [(-.5, hole[0]), (hole[1], .5)])
        head = (hole[3] if full else top, H)
        for z0, z1, g in ((0.0, .115, "@schwelle"), (r0, r1, "@riegel"), (*head, "@raehm")):
            for x0, x1 in cut(z0, z1):
                if door and z0 < 2.0: continue                                      # Riegel und Schwelle enden am Tuerpfosten (fuellt bis zur Zelle)
                if x1 - x0 > .02: _beam(mb, x0, x1, z0, z1, a, b, True, group=g)
        spans = [(.115, r0), (r1, head[0])] if not door else [(0.0, top)]
        for z0, z1 in spans:
            if full and z0 > .5: continue
            for s in (-1, 1):
                w = W if not door else .5 - hole[1]
                if w > .012: _beam(mb, *sorted((s * .5, s * (.5 - w))), z0, z1, a, b, tone=.96 if s < 0 else 1.03)
        if hole and not full:
            if not door:
                for s in (-1, 1): _beam(mb, *sorted((s * hole[1], s * (hole[1] + .055))), r1, top, a, b, tone=1.02)   # Stiele neben dem Fenster
                if hole[2] - r1 > .01: _beam(mb, hole[0], hole[1], r1, hole[2], a, b)
            _beam(mb, hole[0], hole[1], hole[3], hole[3] + .075, a, b, tone=.95)
        if side < 0 and not door:                                                   # Andreaskreuz, ueberblattet: eine Strebe ganz, die andere in zwei Haelften
            x, z0, z1, c = .5 - W, .115, r0, (0.0, (.115 + r0) / 2); d = Vector((2 * x, 0, z1 - z0)).normalized(); w = .07; e = w / 2 / d.x * 1.02
            y = (a + b) / 2; T = b - a; k = lambda p, q, **kw: mb.stick((p[0], y, p[1]), (q[0], y, q[1]), w, T, "PAINT_B", (0, -1, 0), ch=.005, edges="top", **kw)
            m = .024; k((-x + m, z0 + m * .72), (x - m, z1 - m * .72), tone=1.02)
            gap = w / 2 / math.sin(2 * math.atan2(z1 - z0, 2 * x)) ; u = Vector((-d.x, 0, d.z))
            for s in (-1, 1): k((c[0] + s * u.x * gap, c[1] + s * u.z * gap), (-s * (x - m), c[1] + s * (z1 - z0 - 2 * m * .72) / 2), tone=.95)
            for p in ((0.0, c[1]),): mb.nail((p[0], a, p[1]), (0, -1, 0), .012, .006, END, 7)
        if side < 0:
            for s in (-1, 1):
                for z in ((.058, (r0 + r1) / 2, (top + H) / 2) if not door else ((top + H) / 2,)):
                    if not (full and z > 1.5): mb.nail((s * (.5 - W / 2), a, z), (0, -1, 0), .011, .005, END, 7)


# --- Veranda ----------------------------------------------------------------------------------------------------------------------
def _porch(mb):
    """Offenes Feld: halbe Pfosten beidseits (mit dem Nachbarfeld ein ganzer), Rahmbalken mit Deckholz, geschwungene Kopfbaender."""
    import assets_build as AB
    W = .06; zb = 2.20
    for s in (-1, 1):
        x0, x1 = sorted((s * .5, s * (.5 - W)))
        mb.plank((zb, W, .096), ((x0 + x1) / 2, 0, zb / 2), "PAINT_B", "post", edges="all", ch=.008, tone=1.0)
        a0, a1 = sorted((s * .5, s * (.5 - W - .012))); mb.plank((.07, a1 - a0, .1), ((a0 + a1) / 2, 0, .035), WOOD, "post", edges="none")            # Fussholz
        n = 7; ox, oz, R, t = .5 - W, 1.66, .54, .036                                       # Kopfband: Viertelbogen vom Pfosten in den Balken
        mid = [(ox - .40 * (1 - math.cos(math.pi / 2 * k / n)), oz + R * math.sin(math.pi / 2 * k / n)) for k in range(n + 1)]
        for k in range(n):
            (ax, az), (bx, bz) = mid[k], mid[k + 1]; wide = lambda j: .040 + .022 * abs(j / n - .5) * 2
            def off(j):
                p, q = mid[max(j - 1, 0)], mid[min(j + 1, n)]; d = Vector((q[0] - p[0], q[1] - p[1])).normalized(); return Vector((-d.y, d.x)) * wide(j)
            u, v = off(k), off(k + 1); P = [(ax + u.x, az + u.y), (bx + v.x, bz + v.y), (bx - v.x, bz - v.y), (ax - u.x, az - u.y)]
            P = [(min(x, ox + .002), min(z, zb + .002)) for x, z in P]
            AB.prism(mb, [(s * x, z) for x, z in P], -.028, .028, "PAINT_B", "xz")
        for z in (1.70, 1.80): mb.bolt((s * (ox - .012), -.028, z), (0, -1, 0), .009, .006, washer=False)
        mb.nail((s * (.5 - W / 2), -.044, 2.30), (0, -1, 0), .012, .006, END, 7)
    mb.plank((1, .15, .088), (0, 0, zb + .075), "PAINT_B", "wall", edges="all", ch=.008, group="@rahm", wrap=True)
    mb.plank((1, .10, .05), (0, 0, H - .025), WOOD, "floor", edges="all", ch=.006, group="@deck", wrap=True)


def wall_porch(name="SM_Build_wall_porch"):
    """Verandafeld: Pfosten, Rahmbalken und Kopfbaender, frei zum Durchgehen."""
    mb = Kit(); _porch(mb)
    return mb.build_object(name)


def wall_porch_rail(name="SM_Build_wall_porch_rail"):
    """Verandafeld mit Bruestung aus ausgesaegten Brettern, wie an einer Berghuette."""
    mb = Kit(); _porch(mb); rng = random.Random(12); x = .44; n = 6; w = 2 * x / n
    mb.plank((2 * x, .098, .036), (0, 0, .932), "PAINT_B", "floor", edges="all", ch=.009); mb.plank((2 * x, .06, .04), (0, 0, .884), "PAINT_B", "wall", edges="all", ch=.005)
    mb.plank((2 * x, .08, .05), (0, 0, .13), "PAINT_B", "wall", edges="all", ch=.006)
    half = [(.166, .064), (.30, .064), (.345, .045), (.385, .064), (.47, .064), (.525, .030), (.58, .064), (.665, .064), (.705, .045), (.75, .064), (.856, .064)]
    for i in range(n):
        c = -x + w * (i + .5); P = [(c + h, z) for z, h in half] + [(c - h, z) for z, h in reversed(half)]
        mb.poly(P, -.013, .011, "PAINT_A", "xz", tone=rng.uniform(.93, 1.05))
    return mb.build_object(name)


# --- Ecken --------------------------------------------------------------------------------------------------------------------------
def corner_logs(name="SM_Prop_CornerLogs"):
    """Blockhaus-Ecke: Die Staemme beider Waende laufen abwechselnd ueber die Ecke hinaus (Verkaemmung), Stirnholz am Ende."""
    mb = Kit(); rng = random.Random(31); n = 13; h = H / n; r = .098; yc = -.015
    for i in range(n):
        z = (i + .5) * h; L = .235 + rng.uniform(-.02, .02); q = r * rng.uniform(.985, 1.02); seg = 14; lo, hi = max(z - q, 0.0), min(z + q, H - .002)
        def ring(e, k=1.0): return [(e, math.cos(a) * q * k, min(max(z + math.sin(a) * q * k, lo), hi)) for a in (math.tau * (s + .5) / seg for s in range(seg))]
        turn = (lambda p: Vector((p[0], yc + p[1], p[2]))) if i % 2 == 0 else (lambda p: Vector((-yc + p[1], -p[0], p[2])))
        ax = Vector((1, 0, 0)) if i % 2 == 0 else Vector((0, -1, 0)); c = turn((0, 0, z))
        mb.loft([[turn(p) for p in ring(0.0)], [turn(p) for p in ring(L - .010)], [turn(p) for p in ring(L, .93)]], "PAINT_A", END, True, (), None, False, (c, ax, q), rng.uniform(.95, 1.05))
    return mb.build_object(name)


def corner_stone(name="SM_Prop_CornerStone"):
    """Eckquader: grosse behauene Steine, abwechselnd lang in die eine und in die andere Wand, 1 bis 2 cm vor dem Mauerwerk."""
    mb = Kit(); rng = random.Random(37); z = 0.0; i = 0; rows = [.29, .24, .27, .22, .26, .23, .25, .21, .23, .20]; f = H / sum(rows)
    for hh in rows:
        hh *= f; long_, short = rng.uniform(.27, .33), rng.uniform(.15, .19); a, b = (long_, short) if i % 2 == 0 else (short, long_); o = OUT + rng.uniform(.010, .020)
        z0, z1 = z + .0035, z + hh - .0035; mat = rng.choice(("PAL_FieldstoneLight", "PAL_Fieldstone", "PAL_FieldstoneLight", "PAL_FieldstoneDark")); tone = rng.uniform(.92, 1.08)
        # Grundriss L-foermig als zwei Klinker: Schenkel an der Wand nach -X, Schenkel an der Wand nach +Y; Ecke gehoert dem ersten
        def block(x0, x1, y0, y1, c=.013):
            R = lambda k, z_: [Vector((x0 + (k if x0 > -.05 or k else 0), y0 + k, z_)), Vector((x1 - k, y0 + k, z_)), Vector((x1 - k, y1 - k, z_)), Vector((x0 + k, y1 - k, z_))]
            mb.loft([R(c, z0), R(0, z0 + c), R(0, z1 - c), R(c, z1)], mat, tone=tone, group=f"quader{i}")
        if i % 2 == 0: block(-a, o, -o, -.045); block(.045, o, -.045 + .0002, b)
        else: block(.045, o, -o, b); block(-a, .045 - .0002, -o, -.045)
        z += hh; i += 1
    mb.box((.05, .05, H - .01), (.024, -.024, H / 2 - .003), "PAL_Ash", 0.0)
    return mb.build_object(name)


def corner_timber(name="SM_Prop_CornerTimber"):
    """Eckpfosten: fuellt die Kerbe, buendig mit den Pfosten beider Waende."""
    mb = Kit(); w = .048; c = .007
    mb.poly([(0, 0), (0, -w), (w - c, -w), (w, -w + c), (w, 0)], 0.0, H - .004, "PAINT_B", "xy", end=END)
    return mb.build_object(name)


CORNERS = [corner_logs, corner_stone, corner_timber]
