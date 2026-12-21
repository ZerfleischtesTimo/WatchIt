"""Unterwuchs-Modelle fuer den Waldboden: Jungtannen, Wiesenblumen, Reisig, bemooster Findling, Beerenstrauch (Dekor).
Sie fuellen die mittlere Hoehe zwischen Grasbuescheln/Farnen und den grossen Tannen und bringen Farbtupfer.
Jede Funktion gibt ein Objekt zurueck: Meter, Z-up, Front -Y, Pivot Boden-Mitte, nur PAL_*-Material, alle Inseln
geschlossen und flach schattiert. Die Modelle werden zu Hunderten als MultiMesh gestreut: knappe Dreieckszahlen
(siehe BUDGET) und hoechstens 3 Materialien je Modell.
SM_Env_MossRock reicht ROCK_SINK unter den Pivot, damit er am Hang nicht schwebt (Validator: Pivot-Art «sunk»).
Aufruf ueber tools/blender/export_under.py."""
import math, random
import bmesh
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_style import _island, _fir_tier
from assets_nature import _stick, _polys

UP = Vector((0, 0, 1))
D_, M_, L_ = "PAL_PinNeedleDark", "PAL_PinNeedle", "PAL_PinNeedleLite"

# --- Jungtannen ------------------------------------------------------------------------------
# Je Variante: Hoehe, Etagen (Ansatz z, Radius, Haengen, Zipfel, Oberseite, Akzent, Akzent-Anteil, Schulter), Spitze (Ansatz z,
# Radius), Versatz der Spitze. Gleiche Astkragen wie die grossen Tannen (assets_style._fir_tier), aber bis fast zum Boden.
YOUNG_FIRS = {
    "A": dict(seed=7, height=1.6, lean=(0.03, -0.02),
              tiers=[(0.33, 0.50, 0.22, 5, M_, L_, 0.35, True), (0.74, 0.37, 0.19, 5, M_, L_, 0.5, False)], tip=(1.20, 0.15)),
    "B": dict(seed=19, height=2.8, lean=(-0.05, 0.04),
              tiers=[(0.44, 0.84, 0.32, 6, M_, D_, 0.35, True), (1.08, 0.64, 0.29, 6, M_, L_, 0.35, True),
                     (1.68, 0.44, 0.22, 5, M_, L_, 0.5, False)], tip=(2.18, 0.22)),
}

def young_fir(name="SM_Env_FirYoungA", variant="A"):
    """Jungtanne: Astkragen wie bei SM_Env_FirA/B/C (haengende, gezackte Zipfel, Unterseite dunkel), aber die unterste
    Etage haengt bis etwa 12 cm ueber den Boden; der kurze Stammfuss darunter liegt im Schatten und ist dunkelgruen
    (spart das vierte Material). A ca. 1.6 m hoch und 1.0 m breit (68 Dreiecke), B ca. 2.8 m und 1.7 m (110 Dreiecke)."""
    v = YOUNG_FIRS[variant]; rng = random.Random(v["seed"]); mb = MeshBuilder(); H = v["height"]
    lx, ly = v["lean"]
    def ax(z): return Vector((lx * z / H, ly * z / H, z))
    tiers = v["tiers"]; zs = [t[0] for t in tiers] + [v["tip"][0]]
    _stick(mb, (0, 0, -0.04), ax(tiers[0][0] + 0.12), 0.05 * H ** 0.5, 0.0, D_, segs=4, roll=rng.uniform(0, 1.5))   # Stammfuss
    for i, (z, R, droop, n, top, accent, ap, shoulder) in enumerate(tiers):
        h = max((zs[i + 1] - z) * 1.5, R * 1.15)
        _fir_tier(mb, rng, ax(z), ax(z + h), R, droop, n, top, accent, ap, shoulder=shoulder,
                  tilt=rng.uniform(0.03, 0.08), ecc=R * 0.06)
    z, R = v["tip"]
    _fir_tier(mb, rng, ax(z), ax(H), R, R * 0.4, 3, L_, shoulder=False, ratio=(1.0, 1.0), notch=(0.72, 0.6))
    return mb.build_object(name)

# --- Wiesenblumen ----------------------------------------------------------------------------
def _cup(mb, top, r, depth, sides, mat, yaw, tilt, dome=0.0):
    """Bluete als umgekehrte Pyramide: flache, leicht geneigte Oberseite (liest sich von oben als Farbtupfer)."""
    ring = []
    for k in range(sides):
        a = yaw + k / sides * math.tau; x, y = math.cos(a) * r, math.sin(a) * r
        ring.append(top + Vector((x, y, x * tilt[0] + y * tilt[1])))
    faces = [(0, 1 + k, 1 + (k + 1) % sides) for k in range(sides)]
    if dome:                                                                       # Mitte angehoben: kein flaches Plaettchen
        _polys(mb, [top - UP * depth] + ring + [top + UP * dome], faces + [(sides + 1, 1 + (k + 1) % sides, 1 + k) for k in range(sides)], mat)
    else:
        _polys(mb, [top - UP * depth] + ring, faces + [tuple(range(1, sides + 1))], mat)

def _spike(mb, top, r, h, mat, yaw, wide=0.68):
    """Bluetenkerze/Knopf als dreikantige Doppelpyramide (6 Dreiecke): breiteste Stelle im unteren Drittel."""
    mid = top - UP * (h * wide)
    ring = [mid + Vector((math.cos(yaw + k * math.tau / 3) * r, math.sin(yaw + k * math.tau / 3) * r, 0)) for k in range(3)]
    _polys(mb, [top - UP * h, top] + ring, [(0, 2 + (k + 1) % 3, 2 + k) for k in range(3)] + [(1, 2 + k, 2 + (k + 1) % 3) for k in range(3)], mat)

def flowers(name="SM_Env_FlowersA", seed=5, kind="A"):
    """Wiesenblumen-Gruppe, 6 Staengel (0.25 bis 0.45 m) auf ca. 0.6 m Flaeche, dazu 1 bis 2 Blattkeile; 70 bzw. 68 Dreiecke, 3 Materialien.
    A: weisse Vierkant-Blueten (Kelch mit angehobener Mitte) und gelbe Knoepfe. B: violette Bluetenkerzen und blaue Kelche.
    Groesser und lockerer als SM_Env_FlowerPatch*: Farbtupfer, die man auch aus 15 m noch sieht."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 6; y0 = rng.uniform(0, math.tau)
    for i in range(n):
        a = y0 + i / n * math.tau + rng.uniform(-0.3, 0.3); d = Vector((math.cos(a), math.sin(a), 0))
        inner = i % 3 == 0
        foot = d * (rng.uniform(0.03, 0.08) if inner else rng.uniform(0.13, 0.20)) - UP * 0.005
        h = rng.uniform(0.39, 0.45) if inner else rng.uniform(0.25, 0.36)
        top = foot + d * (rng.uniform(0.01, 0.04) if inner else rng.uniform(0.05, 0.10)) + UP * h
        yaw = rng.uniform(0, math.tau); tilt = (d.x * -0.45, d.y * -0.45)          # Teller neigen sich nach aussen
        first = i % 2 == 0
        if kind == "A":
            if first:
                _stick(mb, foot, top - UP * 0.012, 0.012, 0.0, "PAL_Leaf", segs=3)
                _cup(mb, top, rng.uniform(0.05, 0.058), 0.045, 4, "PAL_FlowerWhite", yaw, tilt, dome=0.022)
            else:
                _stick(mb, foot, top - UP * 0.05, 0.012, 0.0, "PAL_Leaf", segs=3)
                _spike(mb, top, rng.uniform(0.044, 0.052), 0.062, "PAL_FlowerYellow", yaw, wide=0.5)
        else:
            if first:
                hh = rng.uniform(0.15, 0.19)
                _stick(mb, foot, top - UP * (hh * 0.8), 0.012, 0.0, "PAL_Leaf", segs=3)
                _spike(mb, top, rng.uniform(0.04, 0.046), hh, "PAL_FlowerViolet", yaw)
            else:
                _stick(mb, foot, top - UP * 0.015, 0.012, 0.0, "PAL_Leaf", segs=3)
                _cup(mb, top, rng.uniform(0.045, 0.052), 0.06, 4, "PAL_BerryBlue", yaw, tilt)
    for i in range(1 if kind == "A" else 2):                                       # Blattkeile am Fuss (je 4 Dreiecke)
        a = y0 + 0.6 + i * 2.9 + rng.uniform(-0.3, 0.3); d = Vector((math.cos(a), math.sin(a), 0)); s = Vector((-d.y, d.x, 0))
        L = rng.uniform(0.20, 0.25)
        _polys(mb, [d * 0.02 - s * 0.04 - UP * 0.005, d * 0.02 + s * 0.04 - UP * 0.005, d * (L * 0.45) + UP * 0.11, d * L + UP * 0.035],
               [(0, 1, 2), (0, 2, 3), (2, 1, 3), (1, 0, 3)], "PAL_Leaf")
    return mb.build_object(name)

# --- Reisig ----------------------------------------------------------------------------------
def _branch(mb, pts, radii, mat, roll=0.0):
    """Krummer Dreikant-Ast als eine Insel: Ringe an allen Punkten ausser dem letzten (Spitze). Eine Flaeche zeigt nach
    unten (der Ast liegt flach auf), Unterkante = Mitte - r/2, Oberkante = Mitte + r. 6 Dreiecke je Abschnitt + 4."""
    pts = [Vector(p) for p in pts]; n = len(pts); verts = []
    for i in range(n - 1):
        d = (pts[i + 1] - pts[i]).normalized()
        if i > 0: d = (d + (pts[i] - pts[i - 1]).normalized()).normalized()
        u = d.cross(UP).normalized(); v = u.cross(d)
        for k in range(3):
            a = roll + math.pi / 2 + k * math.tau / 3
            verts.append(pts[i] + (u * math.cos(a) + v * math.sin(a)) * radii[i])
    verts.append(pts[-1]); tip = len(verts) - 1
    faces = [((2, 1, 0), mat)]
    for i in range(n - 2):
        for k in range(3):
            a, b = i * 3 + k, i * 3 + (k + 1) % 3
            faces.append(((a, b, b + 3), mat)); faces.append(((a, b + 3, a + 3), mat))
    for k in range(3):
        faces.append((((n - 2) * 3 + k, (n - 2) * 3 + (k + 1) % 3, tip), mat))
    _island(mb, verts, faces)

def _spray(mb, base, d, L, w, mat, lift=0.035, z_tip=0.012):
    """Trockener Nadelzweig: schmaler, kantiger Keil (4 Dreiecke), Ansatz am Ast, Ruecken angehoben, Spitze am Boden."""
    base = Vector(base); s = Vector((-d.y, d.x, 0)); tip = Vector((base.x + d.x * L, base.y + d.y * L, z_tip))
    mid = base.lerp(tip, 0.42)
    _island(mb, [base, mid - s * (w / 2) + UP * 0.004, mid + s * (w / 2) + UP * (lift + 0.01), tip + UP * 0.0],
            [((0, 1, 2), mat), ((1, 3, 2), mat), ((0, 3, 1), mat), ((0, 2, 3), mat)])

def branch_pile(name="SM_Env_BranchPile"):
    """Reisig am Boden: 5 krumme Dreikant-Aeste (0.9 bis 1.6 m). Zwei liegen auf dem Boden, drei quer darueber (ein Ende am
    Boden, aufgelegt auf einem unteren Ast, Spitze frei). Dazu 4 Seitenzweige und 5 trockene, braune Nadelzweige; 86 Dreiecke.
    Ausdehnung ca. 1.6 x 1.5 m, hoechster Punkt ca. 0.33 m. Unterkante 4 mm im Boden, nichts schwebt."""
    mb = MeshBuilder(); B, W, N = "PAL_Bark", "PAL_WoodWeathered", "PAL_Dirt"
    def g(x, y, r): return (x, y, r * 0.5 - 0.004)                                 # Astmitte so, dass die Unterseite 4 mm im Boden liegt
    # Bodenaeste
    _branch(mb, [g(-0.76, -0.22, 0.060), g(0.0, -0.03, 0.048), (0.78, -0.27, 0.006)], (0.060, 0.048), B)
    _branch(mb, [g(0.60, 0.44, 0.052), g(0.05, 0.24, 0.040), (-0.62, 0.40, 0.006)], (0.052, 0.040), W)
    # Aufgelegte Aeste: Fuss am Boden, Knick liegt auf einem Bodenast (dessen Oberkante = 1.5 r), Spitze frei
    _branch(mb, [g(-0.52, 0.17, 0.044), (-0.20, -0.11, 0.094), (0.04, -0.63, 0.19)], (0.044, 0.032), W)
    _branch(mb, [g(0.78, 0.04, 0.044), (0.43, 0.385, 0.088), (0.20, 0.80, 0.17)], (0.044, 0.032), B)
    _branch(mb, [g(0.56, -0.60, 0.046), (0.33, -0.13, 0.092), (0.06, 0.52, 0.215)], (0.046, 0.034), B)
    # Seitenzweige (Ansatz im Ast, Spitze am Boden bzw. frei nach oben)
    _stick(mb, (-0.42, -0.13, 0.03), (-0.60, -0.46, 0.012), 0.026, 0.0, B, segs=3)
    _stick(mb, (-0.24, 0.31, 0.025), (-0.36, 0.66, 0.012), 0.024, 0.0, W, segs=3)
    _stick(mb, (-0.12, -0.25, 0.11), (0.05, -0.30, 0.33), 0.022, 0.0, W, segs=3)
    _stick(mb, (0.24, 0.08, 0.13), (0.02, 0.10, 0.31), 0.022, 0.0, B, segs=3)
    # Trockene Nadelzweige: an den Enden der Bodenaeste und an den Seitenzweigen
    for base, a, L, w in (((0.60, -0.215, 0.025), -0.45, 0.42, 0.17), ((-0.46, 0.36, 0.022), 2.85, 0.40, 0.16),
                          ((-0.54, -0.36, 0.02), 4.25, 0.34, 0.15), ((-0.32, 0.55, 0.02), 1.6, 0.34, 0.15),
                          ((-0.60, -0.18, 0.03), 2.6, 0.36, 0.16)):
        _spray(mb, base, Vector((math.cos(a), math.sin(a), 0)), L, w, N)
    ob = mb.build_object(name); vs = ob.data.vertices                             # Pivot in die Mitte der Ausdehnung
    cx = (min(v.co.x for v in vs) + max(v.co.x for v in vs)) / 2; cy = (min(v.co.y for v in vs) + max(v.co.y for v in vs)) / 2
    for v in vs: v.co.x -= cx; v.co.y -= cy
    return ob

# --- Bemooster Findling ----------------------------------------------------------------------
ROCK_SINK = 0.15       # m: so tief reicht der Findling unter den Pivot (Hanglage)

def moss_rock(name="SM_Env_MossRock", seed=14):
    """Flacher, bemooster Findling, ca. 1.4 x 1.0 m, 0.6 m hoch, reicht ROCK_SINK unter den Pivot. Vier Siebeneck-Ringe
    (Fuss, Bauch, Schulter, Kopfflaeche), Flanken unten dunkel, oben hell. Moos als kantige Kappe: bedeckt die Kopfflaeche
    und haengt auf einer Seite in Zacken ueber die Schulter. 76 Dreiecke, 3 Materialien."""
    rng = random.Random(seed); mb = MeshBuilder(); n = 7; yaw = rng.uniform(0, math.tau)
    ang = [yaw + (k + rng.uniform(-0.2, 0.2)) * math.tau / n for k in range(n)]
    rad = [rng.uniform(0.9, 1.08) for _ in range(n)]
    tx, ty = 0.07, -0.05                                                           # Kopfflaeche ist schief
    def ring(fx, fy, z, jz=0.0, jr=0.0, tilt=0.0, shift=(0, 0)):
        out = []
        for a, q in zip(ang, rad):
            q2 = q * (1 + rng.uniform(-jr, jr)); x, y = 0.70 * fx * q2 * math.cos(a) + shift[0], 0.50 * fy * q2 * math.sin(a) + shift[1]
            out.append(Vector((x, y, z + rng.uniform(-jz, jz) + (x * tx + y * ty) * tilt)))
        return out
    R = [ring(0.90, 0.90, -ROCK_SINK), ring(1.0, 1.0, 0.12, jz=0.05), ring(0.84, 0.82, 0.36, jz=0.05, jr=0.05, tilt=1.0, shift=(0.02, 0.01)),
         ring(0.50, 0.48, 0.52, jz=0.012, tilt=1.0, shift=(0.05, 0.02))]
    verts = [p for r in R for p in r]; faces = [(tuple(reversed(range(n))), "PAL_RockDark")]
    for b in range(3):
        for k in range(n):
            j = (k + 1) % n; a0, a1, b0, b1 = b * n + k, b * n + j, (b + 1) * n + k, (b + 1) * n + j
            mat = "PAL_RockDark" if b == 0 or (b == 1 and k % 3 == 0) else "PAL_Rock"
            if (k + b) % 2: faces += [((a0, a1, b1), mat), ((a0, b1, b0), mat)]    # Diagonale wechselt: unruhige Bruchflaechen
            else: faces += [((a0, a1, b0), mat), ((a1, b1, b0), mat)]
    faces.append((tuple(range(3 * n, 4 * n)), "PAL_Rock"))
    _island(mb, verts, faces)
    # Mooskappe: innerer Ring ueber der Kopfkante (angehoben), aeusserer Ring haengt auf der Moos-Seite ueber die Schulter
    top, sh = R[3], R[2]; C = sum(top, Vector()) / n; md = Vector((-0.75, 0.66, 0)).normalized(); lift = 0.05
    A, Bq = [], []
    for k in range(n):
        o = (top[k] - C); side = Vector((o.x, o.y, 0)).normalized().dot(md)
        if side > -0.35:                                                           # Moos-Seite: Kappe greift ueber die Kante
            t = (0.95, 0.5)[k % 2] * (0.7 + 0.4 * max(side, 0))
            hang = top[k].lerp(sh[k], min(t, 0.96)); out = Vector((hang.x - C.x, hang.y - C.y, 0)).normalized()
            A.append(top[k] + Vector((o.x, o.y, 0)) * 0.06 + UP * lift)
            Bq.append(hang + out * 0.03 + UP * 0.012)
        else:                                                                      # kahle Seite: Moos endet auf der Kopfflaeche
            A.append(C + o * 0.50 + UP * lift * 0.8)
            Bq.append(C + o * 0.72 + UP * 0.004)
    Ct = C + UP * (lift * 1.25)                                                    # leicht gewoelbt
    mverts = [Ct] + A + Bq; mfaces = []
    for k in range(n):
        j = (k + 1) % n
        mfaces.append(((0, 1 + k, 1 + j), "PAL_Moss"))
        if k % 2:                                                                  # gleiche Diagonale wie die Felsflaeche darunter
            mfaces.append(((1 + k, 1 + n + k, 1 + j), "PAL_Moss")); mfaces.append(((1 + n + k, 1 + n + j, 1 + j), "PAL_Moss"))
        else:
            mfaces.append(((1 + k, 1 + n + k, 1 + n + j), "PAL_Moss")); mfaces.append(((1 + k, 1 + n + j, 1 + j), "PAL_Moss"))
    mfaces.append((tuple(reversed(range(1 + n, 1 + 2 * n))), "PAL_Moss"))
    _island(mb, mverts, mfaces)
    return mb.build_object(name)

# --- Beerenstrauch (Dekor) -------------------------------------------------------------------
def _leaf_mass(mb, rng, loc, r, scale, mats, jitter=0.2, cut=0.45, lim=0.3, squash=(1.0, 1.0, 1.0)):
    """Facettierte Laubmasse (Ikosaeder, 20 Dreiecke) wie assets_style.leaf_ball, Unterseite auf Bodenhoehe gekappt.
    mats = (Flanke/Unterseite, Oberseite). Rueckgabe: [(Flaechenmitte, Normale)] fuer die Beeren."""
    tb = bmesh.new(); bmesh.ops.create_icosphere(tb, subdivisions=1, radius=1.0)
    rot = Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z") @ Matrix.Rotation(rng.uniform(0, math.pi), 3, "X") @ \
          Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z")
    zc = -cut * r * scale[2]
    for v in tb.verts:
        q = Vector((v.co.x * squash[0], v.co.y * squash[1], v.co.z * squash[2]))
        p = (rot @ q) * (r * (1 + rng.uniform(-jitter, jitter)))
        p = Vector((p.x * scale[0], p.y * scale[1], p.z * scale[2]))
        if p.z < zc: p.z = zc; p.x *= 0.8; p.y *= 0.8
        v.co = p + Vector(loc)
    bmesh.ops.recalc_face_normals(tb, faces=tb.faces); tb.normal_update(); out = []
    for f in tb.faces:
        f.smooth = False; f.material_index = mb._mat_index(mats[1] if f.normal.z > lim else mats[0])
        out.append((f.calc_center_median(), f.normal.copy()))
    tb.to_mesh(mb._tmp_me); tb.free(); mb.bm.from_mesh(mb._tmp_me)
    return out

# Laubmassen: (x, y, Radius, Skala)
BERRY_MASSES = (((0.03, 0.05), 0.31, (1.0, 0.95, 1.22)), ((-0.25, -0.09), 0.22, (1.0, 1.0, 1.15)), ((0.27, -0.07), 0.20, (1.0, 1.05, 1.10)))

def berry_bush(name="SM_Env_BerryBush", seed=9, berries=7):
    """Beerenstrauch als Dekor (nicht die Sammelstelle SM_Res_BerryBush): drei kantige Laubmassen, Flanken Laubgruen,
    Oberseiten hell, dazu 7 blaue Beeren (flache Dreikant-Pyramiden, Fuss im Laub) auf den sichtbaren Flaechen.
    Ca. 0.6 m hoch, 0.9 m breit; 88 Dreiecke, 3 Materialien."""
    rng = random.Random(seed); mb = MeshBuilder(); cut = 0.45; cand = []
    for pi, ((x, y), r, sc) in enumerate(BERRY_MASSES):
        for c, nrm in _leaf_mass(mb, rng, (x, y, cut * r * sc[2] - 0.004), r, sc, ("PAL_Leaf", "PAL_LeafBirch"), jitter=0.13, cut=cut):
            cand.append((pi, c, nrm))
    def inside_other(pi, p):
        for qi, ((x, y), r, sc) in enumerate(BERRY_MASSES):
            if qi == pi: continue
            d = Vector(((p.x - x) / (r * sc[0]), (p.y - y) / (r * sc[1]), (p.z - cut * r * sc[2]) / (r * sc[2])))
            if d.length < 1.0: return True
        return False
    ok = [(c, nrm) for pi, c, nrm in cand if -0.3 < nrm.z < 0.92 and c.z > 0.10 and not inside_other(pi, c + nrm * 0.04)]
    ok.sort(key=lambda t: t[1].y)                                                  # Front (-Y) zuerst, dann rundum
    placed = []
    for c, nrm in ok[::2] + ok[1::2]:
        if len(placed) >= berries: break
        if any((c - q).length < 0.13 for q in placed): continue
        placed.append(c); r = rng.uniform(0.04, 0.05)                               # flache Dreikant-Pyramide: Tupfer mit Kante
        u = nrm.orthogonal().normalized(); w = nrm.cross(u); a0 = rng.uniform(0, math.tau)
        t = [c + nrm * 0.036] + [c - nrm * 0.012 + (u * math.cos(a0 + k * math.tau / 3) + w * math.sin(a0 + k * math.tau / 3)) * r for k in range(3)]
        _polys(mb, t, [(0, 1, 2), (0, 2, 3), (0, 3, 1), (1, 3, 2)], "PAL_BerryBlue")
    return mb.build_object(name)

def make_all():
    """Alle Unterwuchs-Modelle in fester Reihenfolge (Name -> Objekt)."""
    obs = [young_fir("SM_Env_FirYoungA", "A"), young_fir("SM_Env_FirYoungB", "B"), flowers("SM_Env_FlowersA", seed=5, kind="A"),
           flowers("SM_Env_FlowersB", seed=8, kind="B"), branch_pile(), moss_rock(), berry_bush()]
    return {o.name: o for o in obs}

# Tri-Budgets (Obergrenzen); der Validator liest diese Tabelle als Text (validate_models.py, BUDGET_SOURCES)
BUDGET = {"SM_Env_FirYoungA": 70, "SM_Env_FirYoungB": 110, "SM_Env_FlowersA": 70, "SM_Env_FlowersB": 70, "SM_Env_BranchPile": 90,
          "SM_Env_MossRock": 80, "SM_Env_BerryBush": 90}
# Unterkante je Modell (min, max) fuer die Pruefung im Export: alles steht auf z = 0, nur der Findling reicht ROCK_SINK darunter
GROUND = {"SM_Env_MossRock": (-ROCK_SINK - 0.01, -ROCK_SINK + 0.03)}
MAX_MATERIALS = 3
