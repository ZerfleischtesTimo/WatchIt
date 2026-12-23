"""Satteldach aus Feldern (Bauteil roof_pitched): Bausteine je Dachfeld, die das Spiel nach den Nachbarfeldern zusammensetzt
(godot/src/Build/RoofForm.cs). Export: tools/blender/export_roof.py.

Ein Feld ist 1 x 1 m, die Dachflaeche steigt 0.5 m je Feld (eine Hoehenstufe) nach +Y. Pivot = Mitte des Felds auf der Ebene der Decke,
Wandkrone bei z = -0.10 wie bei allen Daechern (assets_build.py). In X (Traufrichtung) reiht sich jeder Baustein nahtlos: Schindeln am
Rand ragen hoechstens 5 cm ins Nachbarfeld, dort fehlt genau dieses Stueck.
  SlopeA/B  Schalung, Sparren, Schindeln         Ridge  Feld mit First in der Mitte (ungerade Breite)
  Eave      Ueberstand an der Traufe, Rinne      Cap    First auf der oberen Kante (gerade Breite)
  Verge*    Ueberstand am Giebel (R = +X, L = -X), jeweils fuer Slope, Eave, Ridge und Cap
  Gable0-2  Giebelwand unter der Schraege, 0.5 m hoeher je Stufe; GableTop0-2 unter dem First; Fill = 0.5 m Wand darunter
  Tie       Zangenbalken quer durch den offenen Dachraum
  Slope/Ridge + CutL, CutR, Notch, Tip, Back, Both   an der Kehle schraeg geschnitten (CUTS), wo ein Anbau in das groessere Dach laeuft
Giebelwaende stehen wie Waende: Aussenseite -Y, R = der Hang steigt nach +X, L = nach -X."""
import math, random
import bpy
from mathutils import Matrix, Vector
import assets_style as A
from assets_style import Kit
import build_shapes as S

WOOD, DARK, END, IRON, TIN = "PAL_WoodWeathered", "PAL_WoodDark", "PAL_WoodEnd", "PAL_MetalDark", "PAL_MetalGrey"
R = S.TUNING["roof"]; RISE, OVER, SIDE, Z0 = R["pitched_rise_m"], R["overhang_m"], R["verge_m"], R["pitched_base_m"]
LEN = math.hypot(1.0, RISE); EX = LEN / 5; OUT = OVER * LEN; CROWN = -.10; T = .05; TOP = Z0 + RISE; LAP = .05
under = lambda y: Z0 + RISE * (y + .5)
rz = lambda a: Matrix.Rotation(math.radians(a), 3, "Z")
CAPZ = .085 * LEN


# Kehlen: Grundriss, der stehen bleibt, als Vereinigung konvexer Stuecke; je Stueck Halbebenen (a, b): a * x + b * y >= 0
CUTS = {"CutL": [((-1, 1),)], "CutR": [((1, 1),)], "Notch": [((-1, 0), (-1, 1)), ((1, 0), (1, 1))], "Tip": [((-1, 1), (-1, -1))], "Both": [((1, -1), (1, 1)), ((-1, 1), (-1, -1))]}


class CutKit(Kit):
    """Kit, das jedes (konvexe) Teil an senkrechten Ebenen durch die Feldmitte abschneidet; Schnittflaechen sind geschlossen."""
    def __init__(self, cut=None): super().__init__(); self.cut = CUTS[cut] if cut else None

    def isle(self, verts, faces, *a, **k):
        if not self.cut: return super().isle(verts, faces, *a, **k)
        for region in self.cut:
            polys = [([Vector(verts[i]) for i in idx], mat, soft) for idx, mat, soft in faces]
            for p, q in region:
                side = lambda v, p=p, q=q: (p * v.x + q * v.y) / math.hypot(p, q); out = []; rim = []
                for pts, mat, soft in polys:
                    keep = []
                    for u, v in zip(pts, pts[1:] + pts[:1]):
                        du, dv = side(u), side(v)
                        if du >= -1e-6: keep.append(u)
                        if (du > 1e-6 and dv < -1e-6) or (du < -1e-6 and dv > 1e-6): c = u.lerp(v, du / (du - dv)); keep.append(c)
                    keep = [v for i, v in enumerate(keep) if (v - keep[i - 1]).length > 1e-5]
                    if len(keep) < 3: continue
                    out.append((keep, mat, soft)); rim += [v for v in keep if abs(side(v)) <= 2e-6]
                if len(out) == len(polys) and all(abs(side(v)) > 2e-6 or True for v in rim) and all(side(v) >= -1e-6 for pts, _, _ in polys for v in pts): continue
                one = []
                for v in rim:
                    if all((v - w).length > 1e-5 for w in one): one.append(v)
                if len(one) >= 3 and out:
                    m = sum(one, Vector()) / len(one); t = Vector((-q, p, 0)).normalized(); one.sort(key=lambda v: math.atan2(v.z - m.z, (v - m).dot(t))); out.append((one, WOOD, False))
                polys = out
                if not polys: break
            if len(polys) < 4: continue
            vs, fs = [], []
            for pts, mat, soft in polys:
                idx = []
                for v in pts:
                    j = next((i for i, w in enumerate(vs) if (v - w).length < 2e-5), None)
                    if j is None: vs.append(v); j = len(vs) - 1
                    if j not in idx: idx.append(j)
                if len(idx) > 2: fs.append((tuple(idx), mat, soft))
            super().isle(vs, fs, *a, **k)


def valley(mb, a, b, beam=True):
    """Kehlblech und Kehlsparren von a nach b (Grundriss) auf dem grossen Dach."""
    p, q = (Vector((x, y, under(y))) for x, y in (a, b)); d = (q - p).normalized(); w = Vector((-d.y, d.x, 0)).normalized()
    if w.y < 0: w = -w
    # beide Flaechen steigen von der Kehle weg: quer zur Kehle je Meter um RISE / sqrt(2)
    g = RISE / math.sqrt(2)
    for s in (1, -1): o = w * (s * .075) + Vector((0, 0, .075 * g)); l = Vector((0, 0, .079)); t = Vector((0, 0, .004)); Kit.loft(mb, [[e + l, e + o + l, e + o + l + t, e + l + t] for e in (p, q)], TIN)
    if beam: Kit.isle(mb, [e + w * x + Vector((0, 0, z)) for e in (p, q) for x, z in ((-.03, -.17), (.03, -.17), (.03, .012), (-.03, .012))], [((0, 1, 2, 3), WOOD, False), ((4, 5, 6, 7), WOOD, False), *(((i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4), WOOD, False) for i in range(4))])


def plane(t=1, back=0.0):
    """Dachflaeche von vorn (t = 1) oder die gegenueberliegende (t = -1), `back` m vor der Feldkante beginnend."""
    return A.Slope((0, -t * (.5 + back), Z0 - back * RISE), (t, 0, 0), (0, t, RISE), LEN, lambda q: .5)


def shingles(mb, P, s0, s1, seed, variant=0, clip=None, lift=0.0, ex=EX, over=.045):
    """Reihen gespaltener Schindeln von s0 bis s1. Ohne clip periodisch in X: Die letzte Schindel jeder Reihe ragt um den Versatz der ersten hinaus."""
    n = max(1, round((s1 - s0) / ex))
    for r in range(n):
        fix = random.Random(seed * 131 + r); rng = random.Random(seed * 977 + r * 7 + variant); lo = s0 + r * ex - (over if r == 0 else 0); hi = min(s0 + (r + 1.42) * ex, s1 - .01)
        if clip: us = [clip[0]]; end = clip[1]
        else: us = [-.5 + fix.uniform(0, LAP)]; end = us[0] + 1.0
        cross = end - fix.uniform(.14, .24)
        while us[-1] < cross - .30: us.append(us[-1] + rng.uniform(.13, .29))
        if cross - us[-1] > .08: us.append(cross)
        us.append(end)
        for i, (a, b) in enumerate(zip(us, us[1:])):
            g = fix if i == len(us) - 2 else rng; d = g.uniform(-.016, .016) if r else g.uniform(-.004, .004); tw = g.uniform(.9, 1.25); up = lift + g.uniform(0, .004)
            q = [(a + .003, lo + d), (b - .003, lo + d + g.uniform(-.006, .006)), (b - .003, hi), (a + .003, hi)]
            k = lambda s: (s - lo) / (hi - lo); bot = lambda s: .032 + up + .018 * (1 - k(s)); cap = lambda s: bot(s) + .0155 * tw * (1 - k(s)) + .0035
            mb.loft([[P.at(x, y, bot(y)) for x, y in q], [P.at(x, y, cap(y)) for x, y in q]], "PAINT_A", tone=g.uniform(.80, 1.10))


def boards(mb, P, s0, s1, n, u0=-.5, u1=.5, tag="", wrap=True):
    """Schalung unter den Schindeln, dicht ueberlappt."""
    for i in range(n):
        a, b = s0 + (s1 - s0) * i / n - (.015 if i else 0), s0 + (s1 - s0) * (i + 1) / n; l = .003 * (i % 2)
        mb.loft([[P.at(u, s, z) for s, z in ((a, l), (b, l), (b, l + .024), (a, l + .024))] for u in (u0, u1)], WOOD, group=f"@schal{tag}{i}" if wrap else None, wrap=wrap)


def rafters(mb, P, sec):
    for u in (-.25, .25): mb.loft([[P.at(u + o, s, z) for s, z in sec] for o in (-.03, .03)], WOOD)


def slope(name, variant=0, cut=None):
    mb = CutKit(cut); P = plane(); boards(mb, P, 0, LEN, 5); rafters(mb, P, [(0, -.002), (0, -.10), (LEN, -.10), (LEN, -.002)]); shingles(mb, P, 0, LEN, 3, variant); mb.cut = None
    if cut == "CutL": valley(mb, (-.5, -.5), (.5, .5))
    if cut == "CutR": valley(mb, (.5, -.5), (-.5, .5))
    if cut == "Notch": valley(mb, (-.5, -.5), (0, 0)); valley(mb, (.5, -.5), (0, 0))
    return mb.build_object(name)


def ridge(name, cut=None):
    mb = CutKit(cut); h = LEN / 2
    for t in (1, -1):
        P = plane(t); boards(mb, P, 0, h, 3, tag=str(t)); rafters(mb, P, [(0, -.002), (0, -.10), (h - .07, -.10), (h - .035, -.002)]); shingles(mb, P, 0, h, 3 if t > 0 else 4, 5)
    apex = Z0 + RISE / 2; mb.plank((1.0, .16, .07), (0, 0, apex - .135), WOOD, "wall", edges="all", ch=.008, end=END, group="@first", wrap=True)
    A.hip_cap(mb, (-.5, 0, apex + CAPZ), (.5, 0, apex + CAPZ), plane().n, plane(-1).n, w=.14, nails=4)
    return mb.build_object(name)


def valley_eave(name, x):
    """Kehlblech im Ueberstand, wo sich die Traufen von Haus und Anbau in der Innenecke treffen (x = -1: Ecke links unten)."""
    mb = Kit(); valley(mb, (x * (.5 + OVER), -.5 - OVER), (x * .5, -.5), beam=False); return mb.build_object(name)


def cap(name):
    mb = Kit(); mb.plank((1.0, .16, .07), (0, .5, TOP - .135), WOOD, "wall", edges="all", ch=.008, end=END, group="@first", wrap=True)
    A.hip_cap(mb, (-.5, .5, TOP + CAPZ), (.5, .5, TOP + CAPZ), plane().n, plane(-1).n, w=.14, nails=4)
    return mb.build_object(name)


def eave(name):
    """Ueberstand der Traufe: Schalung, Sparrenkoepfe, zwei Reihen Schindeln, Traufbrett, Rinne; darunter das Fussholz bis auf die Wandkrone."""
    mb = Kit(); P = plane(); boards(mb, P, -OUT, 0, 2, tag="t"); shingles(mb, P, -OUT, 0, 9, ex=OUT / 2)
    rafters(mb, P, [(-OUT + .02, -.002), (-OUT + .02, -.045), (-OUT + .07, -.09), (0, -.10), (0, -.002)])
    mb.poly([(-.5 - T, CROWN), (-.5 + T, CROWN), (-.5 + T, under(-.5 + T) - .002), (-.5 - T, under(-.5 - T) - .002)], -.5, .5, WOOD, "yz", group="@fuss", wrap=True)
    mb.plank((1.0, under(-.5 - T) - CROWN - .01, .016), (0, -.5 - T - .008, (under(-.5 - T) + CROWN) / 2 - .005), "PAINT_B", "wall", edges="all", group="@fries", wrap=True)
    y, z = -.5 - OVER, Z0 - OVER * RISE; mb.plank((1.0, .11, .024), (0, y - .012, z - .034), "PAINT_B", "wall", edges="all", group="@trauf", wrap=True)
    g = Vector((0, y - .087, z - .012)); A.gutter(mb, g - Vector((.5, 0, 0)), g + Vector((.5, 0, 0)), hooks=2)
    return mb.build_object(name)


def _verge(mb, P, s0, s1, x, tag, rows=EX, lo=0.0):
    """Streifen am Giebel auf der Flaeche P: x = +1 / -1 = Seite entlang P.ax; Schalung, Schindeln, Ortgangbrett, Querhoelzer. lo = Brett beginnt so viel tiefer."""
    a, b = sorted((x * .5, x * (.5 + SIDE))); n = max(2, round((s1 - s0) / .22)); boards(mb, P, s0, s1, n, a, b, tag, wrap=False)
    a, b = (.5 - .001, .5 + SIDE + .014) if x > 0 else (-.5 - SIDE - .014, -.5 + LAP); shingles(mb, P, s0, s1, 17 if x > 0 else 18, clip=(a, b), lift=-.004, ex=rows)
    face = P.ax * x; u = x * (.5 + SIDE + .012); mb.stick(P.at(u, s0 - lo, -.040), P.at(u, s1, -.040), .16, .026, "PAINT_B", face, edges="all", ch=.006)
    for s in (s0 + (s1 - s0) * .5,): mb.stick(P.at(x * (.5 + T), s, -.034), P.at(x * (.5 + SIDE - .002), s, -.034), .07, .06, WOOD, P.n, edges="none", end=END)


def _knot(mb, x, y, z):
    """Zierbrett, wo sich die Ortgangbretter am First treffen; z = Firsthoehe der Schalung."""
    a = x * (.5 + SIDE + .025); mb.poly([(y - .12, z - .27), (y, z - .39), (y + .12, z - .27), (y + .12, z - .06), (y, z), (y - .12, z - .06)], *sorted((a, a + x * .022)), "PAINT_B", "yz"); mb.bolt((a + x * .022, y, z - .18), (x, 0, 0), .014, .008, IRON)


def verge(name, x):
    mb = Kit(); _verge(mb, plane(), 0, LEN, x, "v"); return mb.build_object(name)


def eave_verge(name, x):
    mb = Kit(); P = plane(); _verge(mb, P, -OUT, 0, x, "e", OUT / 2, .03); y, z = -.5 - OVER, Z0 - OVER * RISE; a, b = sorted((x * .5, x * (.5 + SIDE))); w = b - a
    mb.plank((w, .11, .024), ((a + b) / 2, y - .012, z - .034), "PAINT_B", "wall", edges="all"); g0, g1 = sorted((x * .5, x * (.5 + SIDE + .05))); A.gutter(mb, (g0, y - .087, z - .012), (g1, y - .087, z - .012), hooks=1)
    return mb.build_object(name)


def ridge_verge(name):
    """Giebelueberstand am Firstfeld, Seite +X (die andere Seite ist derselbe Baustein, um 180 Grad gedreht)."""
    mb = Kit(); apex = Z0 + RISE / 2
    for t in (1, -1): _verge(mb, plane(t), 0, LEN / 2, t, f"r{t}")
    A.hip_cap(mb, (.5, 0, apex + CAPZ), (.5 + SIDE + .04, 0, apex + CAPZ), plane().n, plane(-1).n, w=.14, nails=1); mb.plank((SIDE, .16, .07), (.5 + SIDE / 2, 0, apex - .135), WOOD, "wall", edges="all", ch=.008, end=END); _knot(mb, 1, 0, apex)
    return mb.build_object(name)


def cap_verge(name, x):
    mb = Kit(); a, b = sorted((x * .5, x * (.5 + SIDE + .04))); A.hip_cap(mb, (a, .5, TOP + CAPZ), (b, .5, TOP + CAPZ), plane().n, plane(-1).n, w=.14, nails=1)
    mb.plank((SIDE, .16, .07), (x * (.5 + SIDE / 2), .5, TOP - .135), WOOD, "wall", edges="all", ch=.008, end=END); _knot(mb, x, .5, TOP)
    return mb.build_object(name)


def _face(ob, x):
    """Giebelwand (Ebene x = 0, Hang steigt nach +Y) wie eine Wand hinstellen: Aussenseite -Y, der Hang steigt nach x."""
    M = Matrix(((0, x, 0, 0), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))) if x > 0 else Matrix(((0, -1, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))
    ob.data.transform(M); ob.data.update(); return ob


def _wall(mb, zt, z0, breaks=(), sill=True, hole=None):
    """Giebelwand in der Ebene x = 0, 10 cm dick: stehende Bretter (PAINT_A) mit Deckleisten auf beiden Seiten. zt(y) = Oberkante, breaks = Knick."""
    rng = random.Random(77); m = 4; ys = sorted(set([-.5 + i / m for i in range(m + 1)] + list(breaks)))
    for a, b in zip(ys, ys[1:]): mb.poly([(a, z0), (b, z0), (b, zt(b) + .018), (a, zt(a) + .018)], -T, T, "PAINT_A", "yz", tone=rng.uniform(.93, 1.05))
    for i in range(m + 1):
        y = min(max(-.5 + i / m, -.5 + .021), .5 - .021); h = zt(y) - .02 - z0
        if h < .06 or (hole and abs(y) < hole + .07): continue
        for x in (-1, 1): mb.poly([(y - .021, z0 + .002), (y + .021, z0 + .002), (y + .021, z0 + h), (y - .021, z0 + h)], *sorted((x * T, x * (T + .014))), "PAINT_A", "yz", tone=.96)
    if sill:
        for x in (-1, 1): mb.plank((1.0, .09, .024), (x * (T + .012), 0, z0 + .045), "PAINT_B", "wall", rot=rz(90 * x), edges="all")


def gable(name, k, x):
    mb = Kit(); _wall(mb, under, CROWN - RISE * k); return _face(mb.build_object(name), x)


def gable_top(name, k):
    """Unter dem First; ab einer Stufe Hoehe mit Rundfenster."""
    mb = Kit(); up = lambda y: Z0 + RISE * (.5 - abs(y)); r = .17; _wall(mb, up, CROWN - RISE * k, (0,), hole=r if k else None)
    if k:
        zc = -.10
        for x in (-1, 1):
            mb.lathe([(r + .045, -.004), (r + .045, .028), (r + .028, .036), (r - .018, .036), (r - .018, -.004)], (x * T, 0, zc), "PAINT_B", 20, (x, 0, 0)); mb.lathe([(r - .019, .0365), (r - .019, .040)], (x * T, 0, zc), "PAL_Glass", 20, (x, 0, 0))
            f = Vector((x * (T + .047), 0, zc))
            for d in (Vector((0, 1, 0)), Vector((0, 0, 1))): mb.stick(f - d * (r - .01), f + d * (r - .01), .020, .014, "PAINT_B", (x, 0, 0), edges="none")
    return _face(mb.build_object(name), 1)


def fill(name):
    mb = Kit(); _wall(mb, lambda y: CROWN + RISE - .018, CROWN); return _face(mb.build_object(name), 1)


def tie(name):
    mb = Kit(); mb.plank((1.0, .11, .09), (0, 0, -.02), WOOD, "side", edges="all", ch=.008, end=END, group="@zange", wrap=True)
    return mb.build_object(name)


def whole(name):
    """Ein einzelnes Feld als fertiges kleines Dach (Icon und Rueckfall): First, beide Traufen, beide Giebel."""
    turn = Matrix.Rotation(math.pi, 4, "Z"); at = lambda x: Matrix.Translation((x, 0, 0)); one = Matrix.Identity(4)
    obs = []; quarter = lambda s: Matrix.Rotation(s * math.pi / 2, 4, "Z")
    for fn, M in ((ridge, one), (eave, one), (eave, turn), (ridge_verge, one), (ridge_verge, turn), *((lambda n, x=x: eave_verge(n, x), m) for x in (1, -1) for m in (one, turn)), *((lambda n: gable_top(n, 0), at(x) @ quarter(1 if x > 0 else -1)) for x in (-.5, .5))):
        ob = fn(f"_{name}{len(obs)}"); ob.data.transform(M); obs.append(ob)
    for o in bpy.context.scene.objects: o.select_set(o in obs)
    bpy.context.view_layer.objects.active = obs[0]; bpy.ops.object.join(); ob = obs[0]; ob.name = name; ob.data.name = name
    return ob


ROOF = {"SM_Build_roof_pitched": whole}
for _n, _f in (("SlopeA", lambda n: slope(n, 0)), ("SlopeB", lambda n: slope(n, 1)), ("Ridge", ridge), *((f"Slope{c}", lambda n, c=c: slope(n, 0, c)) for c in ("CutL", "CutR", "Notch")), *((f"Ridge{c}", lambda n, c=c: ridge(n, c)) for c in ("Notch", "Tip", "Both")), ("Cap", cap), ("ValleyEaveL", lambda n: valley_eave(n, -1)), ("ValleyEaveR", lambda n: valley_eave(n, 1)), ("Eave", eave), ("RidgeVerge", ridge_verge), ("GableFill", fill), ("Tie", tie),
               *((f"Verge{s}", lambda n, x=x: verge(n, x)) for s, x in (("R", 1), ("L", -1))), *((f"EaveVerge{s}", lambda n, x=x: eave_verge(n, x)) for s, x in (("R", 1), ("L", -1))),
               *((f"CapVerge{s}", lambda n, x=x: cap_verge(n, x)) for s, x in (("R", 1), ("L", -1))),
               *((f"Gable{k}{s}", lambda n, k=k, x=x: gable(n, k, x)) for k in range(3) for s, x in (("R", 1), ("L", -1))), *((f"GableTop{k}", lambda n, k=k: gable_top(n, k)) for k in range(3))): ROOF[f"SM_Bld_Pitch{_n}"] = _f
