"""Werkplatz, Lager und Lieferung: Saegebock, Lagerkiste (leer/voll), Werkbank, Abwurfkiste, Reparatur-Markierung,
Anschlagbrett, Waescheleine. Jede Funktion gibt ein Objekt zurueck. Konventionen wie stylekit: Meter, Z-up, Front -Y,
Pivot Boden-Mitte. Nur Palettenmaterial PAL_*. Gebautes ist kantig: Bretter 25 mm, Kanthoelzer 60-90 mm, als einzelne
Teile; Rundholz als Sechs- bis Achtkant. Nur Stoff (Sack, Fallschirm, Waesche im Zuber) ist facettiert-organisch.
Bausteine (lathe, rod, prism, gbox, lump, octa) kommen aus assets_camp. Aufruf ueber tools/blender/export_work.py."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_camp import lathe, rod, prism, gbox, lump, octa, _rot, _mat4, YZ_ALONG_X

TAU = math.tau
X_AX = Vector((1, 0, 0))
# lokales (x, y, z) -> Welt (X, Z, -Y): Umriss in der XZ-Ebene, Extrusion entlang Y
XZ_ALONG_Y = Matrix(((1, 0, 0), (0, 0, -1), (0, 1, 0)))

def _frame(a, b, c):
    """3x3-Drehung, deren Spalten die Weltachsen fuer lokal x, y, z sind (a x b = c)."""
    return Matrix((a, b, c)).transposed()

# --- Saegebock ------------------------------------------------------------------------------------------------
def sawhorse(name="SM_Prop_Sawhorse"):
    """Saegebock (ca. 1.1 x 0.7 x 0.8 m): zwei X-Boecke aus Kantholz 55 x 60 mm (je zwei Beine nebeneinander, verbolzt),
    vorn und hinten ein Laengsholm (Brett) auf den Beinen. In der oberen Gabel liegt ein Stamm (Sechskant, die Flaechen
    liegen auf den Beinen) mit Saegeschnitt am ueberstehenden Ende; das abgesaegte Stueck liegt darunter am Boden.
    Vorn lehnt eine Buegelsaege flach am Laengsholm, das Blatt steht am Boden."""
    mb = MeshBuilder()
    H, a, lt, yf = 0.72, 0.035, 0.055, 0.283
    th = math.radians(30); s, c = math.sin(th), math.cos(th)
    run = H * math.tan(th); zx = yf / math.tan(th)          # zx = Hoehe der Kreuzung
    for xc in (-0.30, 0.30):
        for k, (f, t) in enumerate(((-yf, -yf + run), (yf, yf - run))):
            sec = [(f - a, 0.0), (f + a, 0.0), (t + a, H), (t - a, H)]
            if t < f: sec = sec[::-1]
            prism(mb, sec, lt, "PAL_WoodWeathered", _mat4((xc + (k - 0.5) * (lt + 0.002), 0, 0), YZ_ALONG_X))
        gbox(mb, (2 * lt + 0.026, 0.024, 0.024), (xc, 0, zx), "PAL_MetalDark")              # Bolzen in der Kreuzung
    # Laengsholme: Bretter 25 x 90 mm, liegen flach auf den Aussenseiten der unteren Beine
    xo = (lt + 0.002) / 2; z0 = 0.16
    n_f, d_f = Vector((0, -c, s)), Vector((0, s, c)); F0 = Vector((0, -(yf + a), 0))
    n_b, d_b = Vector((0, c, s)), Vector((0, -s, c)); B0 = Vector((0, yf + a, 0))
    R_f, R_b = _frame(X_AX, -n_f, d_f), _frame(X_AX, n_b, d_b)
    mb.box((0.72, 0.025, 0.09), loc=F0 + d_f * (z0 / c) + n_f * 0.0125 + X_AX * -xo, mat="PAL_WoodDark", bevel=0.005, rot=R_f)
    mb.box((0.72, 0.025, 0.09), loc=B0 + d_b * (z0 / c) + n_b * 0.0125 + X_AX * xo, mat="PAL_WoodDark", bevel=0.005, rot=R_b)
    # Stamm: Sechskant, Flaechen liegen auf den Innenseiten der oberen Gabel (30 Grad), eine Flaeche oben
    r_in = 0.075; R = r_in / math.cos(TAU / 12); zc = zx + (r_in + a * c) / s
    M = _mat4((0, 0, zc), YZ_ALONG_X)
    lathe(mb, [(R, -0.530), (R, 0.400)], 6, "PAL_Bark", M)
    lathe(mb, [(R, 0.420), (R, 0.540)], 6, "PAL_Bark", M)
    k = 0.997                                                                               # Steg unter dem Saegeschnitt
    prism(mb, [(-R * k, 0.0), (-R * k / 2, -r_in * k), (R * k / 2, -r_in * k), (R * k, 0.0)], 0.024, "PAL_Bark",
          _mat4((0.410, 0, zc), YZ_ALONG_X))
    for x0, x1 in ((-0.533, -0.528), (0.538, 0.543)):                                       # helle Schnittflaechen
        lathe(mb, [(R * 0.84, x0), (R * 0.84, x1)], 6, "PAL_WoodFresh", M)
    rod(mb, (-0.16, 0.02, zc + r_in - 0.012), (-0.20, 0.05, zc + r_in + 0.045), 0.022, 0.017, segs=5, mat="PAL_Bark")   # Aststummel
    # abgesaegtes Stueck am Boden unter dem ueberstehenden Ende
    p0, p1 = Vector((0.475, -0.20, 0.1)), Vector((0.50, 0.03, 0.1)); u = (p1 - p0).normalized()
    lo, hi = rod(mb, p0, p1, R, segs=6, mat="PAL_Bark", ground=0.0)
    dz = Vector((0, 0, (lo + hi) / 2 - 0.1))
    for q, sgn in ((p0, -1), (p1, 1)):
        rod(mb, q + dz + u * (sgn * -0.002), q + dz + u * (sgn * 0.003), R * 0.84, segs=6, mat="PAL_WoodFresh")
    # Buegelsaege: liegt 25 mm vor den Beinen auf dem vorderen Laengsholm, Blatt unten am Boden
    co = 0.025 + 0.007
    def P(sx, t): return F0 + n_f * co + d_f * t + X_AX * (sx - xo)
    bt, bh = 0.004, 0.035; t0 = s * (bt / 2 - co) / c   # Unterkante des Blatts steht am Boden
    gbox(mb, (0.68, bt, bh), P(0, t0 + bh / 2), "PAL_MetalGrey", rot=R_f)
    pts = [(-0.33, 0.012), (-0.27, 0.25), (0.20, 0.25), (0.33, 0.012)]
    for (s0, t_0), (s1, t_1) in zip(pts, pts[1:]):
        mb.beam(P(s0, t_0), P(s1, t_1), 0.014, 0.014, mat="PAL_SignalRed", bevel=0.0, up=n_f)
    return mb.build_object(name)

# --- Lagerkiste -----------------------------------------------------------------------------------------------
CRATE = dict(W=0.90, D=0.50, H=0.52, t=0.025, gap=0.012, oy=-0.08)

def _crate_body(mb):
    """Offene Bretterkiste: Boden, je Seite drei Bretter (25 mm) mit Fugen, Eckleisten aussen an Front und Rueckseite,
    Seilgriffe an den Schmalseiten (am obersten Brett befestigt), Deckel lehnt hinten an."""
    W, D, H, t, gap, oy = (CRATE[k] for k in ("W", "D", "H", "t", "gap", "oy"))
    bh = (H - 2 * gap) / 3
    gbox(mb, (W - 2 * t, D - 2 * t, t), (0, oy, t / 2), "PAL_WoodWeathered")
    for i in range(3):
        z = bh / 2 + i * (bh + gap)
        for sy in (-1, 1):
            gbox(mb, (W, t, bh), (0, oy + sy * (D / 2 - t / 2), z), "PAL_WoodWeathered" if (i, sy) in ((0, -1), (2, 1)) else "PAL_WoodFresh")
        for sx in (-1, 1):
            gbox(mb, (t, D - 2 * t, bh), (sx * (W / 2 - t / 2), oy, z), "PAL_WoodWeathered" if (i, sx) in ((1, -1), (0, 1)) else "PAL_WoodFresh")
    for sx in (-1, 1):
        for sy in (-1, 1):
            gbox(mb, (0.06, 0.02, H), (sx * (W / 2 - 0.03), oy + sy * (D / 2 + 0.01), H / 2), "PAL_WoodDark")
    # Seilgriffe: Seil (Vierkant 20 mm) liegt aussen an der Schmalseite, Enden stecken im obersten Brett
    zh = H - bh / 2; rw = 0.02
    for sx in (-1, 1):
        xo = sx * (W / 2 + rw / 2 - 0.001)
        pts = [(-0.085, zh + 0.02), (-0.06, zh - 0.07), (0.06, zh - 0.07), (0.085, zh + 0.02)]
        for (y0, z0), (y1, z1) in zip(pts, pts[1:]):
            e = (Vector((0, y1 - y0, z1 - z0))).normalized() * (rw * 0.35)                      # Stoesse ueberlappen
            mb.beam(Vector((xo, oy + y0, z0)) - e, Vector((xo, oy + y1, z1)) + e, rw, rw, mat="PAL_Rope", bevel=0.0, up=(1, 0, 0))
    # Deckel: drei Bretter und zwei Querleisten, lehnt mit 75 Grad an den hinteren Eckleisten
    a = math.radians(75); lt = 0.02; Ll = 0.56; bw = (Ll - 0.01) / 3
    u = Vector((0, -math.cos(a), math.sin(a))); n = Vector((0, math.sin(a), math.cos(a)))   # n zeigt von der Kiste weg
    yc = oy + D / 2 + 0.02
    base = Vector((0, yc + (lt / 2 + H * math.cos(a)) / math.sin(a), (lt / 2) * math.cos(a)))
    R = _frame(u, X_AX, n)
    for k in range(3):
        gbox(mb, (bw, W, lt), base + u * (bw / 2 + k * (bw + 0.005)), "PAL_WoodFresh" if k != 1 else "PAL_WoodWeathered", rot=R)
    for sx in (-1, 1):
        gbox(mb, (Ll - 0.05, 0.06, 0.02), base + u * (Ll / 2) + X_AX * (sx * 0.30) + n * (lt / 2 + 0.01), "PAL_WoodDark", rot=R)

def storage_crate(name="SM_Prop_StorageCrate"):
    """Lagerkiste, leer (ca. 0.95 x 0.7 x 0.55 m), innen hohl. Deckel lehnt hinten an."""
    mb = MeshBuilder(); _crate_body(mb)
    return mb.build_object(name)

def storage_crate_full(name="SM_Prop_StorageCrateFull", seed=17):
    """Dieselbe Lagerkiste, gefuellt: links ein Bretterstapel mit Scheiten obenauf, hinten zwei hochkant eingestellte
    Bretter, rechts ein zugebundener Sack. Scheite, Bretter und Sack ragen ueber den Rand."""
    rng = random.Random(seed); mb = MeshBuilder(); _crate_body(mb)
    W, D, H, t, oy = (CRATE[k] for k in ("W", "D", "H", "t", "oy"))
    xl = -(W / 2 - t - 0.008); y_f = oy - (D / 2 - t - 0.008)
    # Bretterstapel (ein Block bis 44 cm, darauf drei einzelne Bretter)
    bw_x, bd, zb = 0.41, 0.30, 0.44
    gbox(mb, (bw_x, bd, zb - t), (xl + bw_x / 2, y_f + bd / 2, t + (zb - t) / 2), "PAL_WoodWeathered")
    for k in range(3):
        gbox(mb, (bw_x - rng.uniform(0.0, 0.03), 0.094, 0.025), (xl + bw_x / 2 - 0.006 * k, y_f + 0.05 + k * 0.099, zb + 0.0125),
             "PAL_WoodFresh", rot=_rot("Z", rng.uniform(-1.0, 1.0)))
    zt = zb + 0.025
    # Scheite quer auf dem Stapel: drei Spaltscheite, ein Rundling, eins obenauf
    tri = [(-0.055, 0.0), (0.055, 0.0), (0.008, 0.08)]
    ym = y_f + bd / 2
    for x, mat, yaw in ((xl + 0.07, "PAL_WoodFresh", 4), (xl + 0.20, "PAL_WoodFresh", -5), (xl + 0.335, "PAL_WoodFresh", 3)):
        prism(mb, tri, 0.29, mat, _mat4((x, ym, zt), _rot("Z", yaw) @ XZ_ALONG_Y), ground=zt)
    rod(mb, (xl + 0.13, ym - 0.145, zt + 0.2), (xl + 0.145, ym + 0.14, zt + 0.2), 0.045, segs=6, mat="PAL_Bark", ground=zt + 0.018)
    # zwei Bretter hochkant hinter dem Stapel, lehnen an der Innenkante der Rueckwand
    b = math.radians(12); yb_in = oy + D / 2 - t
    ub = Vector((0, math.sin(b), math.cos(b))); nb = Vector((0, -math.cos(b), math.sin(b)))
    Rb = _frame(X_AX, -nb, ub)
    foot = Vector((0, yb_in - (H - t) * math.tan(b), t)) + nb * 0.0125
    for x, L, mat in ((xl + 0.085, 0.62, "PAL_WoodFresh"), (xl + 0.235, 0.55, "PAL_WoodWeathered")):
        gbox(mb, (0.13, 0.025, L), foot + X_AX * x + ub * (L / 2), mat, rot=Rb)
    # Sack mit Hals und Schnur
    sx_, sy_ = 0.215, oy
    Ms = _mat4((sx_, sy_, t), _rot("Z", 20) @ _rot("Y", 3))
    lathe(mb, [(0.14, 0.0), (0.19, 0.10), (0.185, 0.36), (0.10, 0.47), (0.034, 0.515), (0.08, 0.575)], 6,
          "PAL_Canvas", Ms, ground=t, jitter=0.05, rng=rng)
    lathe(mb, [(0.044, 0.507), (0.044, 0.523)], 6, "PAL_Rope", Ms)
    return mb.build_object(name)

# --- Werkbank -------------------------------------------------------------------------------------------------
def workbench(name="SM_Prop_Workbench"):
    """Schwere Werkbank (1.6 x 0.7 x 0.9 m, Rueckwand bis 1.48 m): Beine 90 mm, Zargen, Platte aus drei 60-mm-Bohlen,
    Ablage unten (drei Bretter auf Querholmen) mit Werkzeugkasten, Schraubstock vorn links mit eingespanntem Klotz,
    Rueckwand aus drei Brettern an zwei Staendern; daran haengen Hammer (auf zwei Haken) und Fuchsschwanz (am Griff)."""
    mb = MeshBuilder(); top = 0.90; pt = 0.06; lh = top - pt
    lx, ly, lw = 0.70, 0.28, 0.09
    for sx in (-1, 1):
        for sy in (-1, 1):
            gbox(mb, (lw, lw, lh), (sx * lx, sy * ly, lh / 2), "PAL_WoodDark")
        gbox(mb, (0.03, 2 * ly - lw, 0.12), (sx * (lx + lw / 2 - 0.02), 0, lh - 0.06), "PAL_WoodDark")       # Zarge seitlich
        gbox(mb, (0.04, 2 * ly - lw, 0.07), (sx * lx, 0, 0.25), "PAL_WoodDark")                              # Holm der Ablage
    for sy in (-1, 1):
        gbox(mb, (2 * lx - lw, 0.03, 0.12), (0, sy * (ly + lw / 2 - 0.02), lh - 0.06), "PAL_WoodDark")       # Zarge vorn/hinten
    # Platte: drei Bohlen, hinten buendig mit den Beinen (dort steht die Rueckwand), vorn 35 mm Ueberstand
    yb = ly + lw / 2; pw = 0.225
    for k in range(3):
        mb.box((1.60, pw, pt), loc=(0, yb - pw / 2 - k * (pw + 0.005), top - pt / 2), mat="PAL_WoodFresh", bevel=0.008)
    y_front = yb - 3 * pw - 0.01
    # Ablage
    for y in (-0.155, 0.0, 0.155):
        gbox(mb, (1.44, 0.15, 0.025), (0, y, 0.285 + 0.0125), "PAL_WoodWeathered")
    zs = 0.31
    gbox(mb, (0.40, 0.19, 0.15), (0.38, -0.02, zs + 0.075), "PAL_SignalRed", rot=_rot("Z", -6))              # Werkzeugkasten
    gbox(mb, (0.16, 0.022, 0.03), (0.38, -0.02, zs + 0.165), "PAL_MetalDark", rot=_rot("Z", -6))
    # Rueckwand
    for sx in (-1, 1):
        gbox(mb, (0.07, 0.03, 0.98), (sx * 0.66, yb + 0.015, 0.50 + 0.49), "PAL_WoodDark")
    yp = yb - 0.02                                                                                           # Vorderflaeche der Wand
    for k in range(3):
        gbox(mb, (1.40, 0.02, 0.18), (0, yb - 0.01, top + 0.005 + 0.09 + k * 0.19), "PAL_WoodWeathered")
    # Hammer auf zwei Haken
    xh, zp = 0.30, 1.33
    for dx in (-0.032, 0.032):
        gbox(mb, (0.014, 0.05, 0.014), (xh + dx, yp - 0.022, zp), "PAL_MetalDark")
    gbox(mb, (0.03, 0.02, 0.30), (xh, yp - 0.010, zp + 0.050 - 0.15), "PAL_WoodFresh")
    gbox(mb, (0.12, 0.034, 0.038), (xh, yp - 0.017, zp + 0.007 + 0.019), "PAL_MetalDark")
    # Fuchsschwanz: Griff (C-Form) haengt an einem Haken, Blatt nach unten
    xs, zk = -0.22, 1.40
    gbox(mb, (0.014, 0.05, 0.014), (xs, yp - 0.022, zk), "PAL_MetalDark")
    gbox(mb, (0.13, 0.022, 0.03), (xs, yp - 0.011, zk + 0.007 + 0.015), "PAL_WoodFresh")                     # Griff oben (liegt auf dem Haken)
    gbox(mb, (0.03, 0.022, 0.07), (xs + 0.05, yp - 0.011, zk - 0.028), "PAL_WoodFresh")                      # Griffruecken
    gbox(mb, (0.13, 0.022, 0.03), (xs, yp - 0.011, zk - 0.063 - 0.015), "PAL_WoodFresh")                     # Griff unten, haelt das Blatt
    zbl = zk - 0.078
    prism(mb, [(-0.065, 0.0), (0.0, -0.40), (0.065, -0.40), (0.065, 0.0)], 0.004, "PAL_MetalGrey",
          _mat4((xs, yp - 0.006, zbl), XZ_ALONG_Y))
    # Schraubstock vorn links
    vx = -0.48; yv = y_front + 0.10
    gbox(mb, (0.17, 0.15, 0.02), (vx, yv, top + 0.01), "PAL_MetalDark")                                       # Fussplatte
    gbox(mb, (0.10, 0.11, 0.10), (vx, yv, top + 0.02 + 0.05), "PAL_MetalDark")                                # Koerper
    zj = top + 0.12; yj = yv - 0.055
    gbox(mb, (0.15, 0.03, 0.06), (vx, yj - 0.015, zj - 0.01), "PAL_MetalGrey")                                # feste Backe
    gap = 0.03; ym = yj - 0.03 - gap
    gbox(mb, (0.15, 0.03, 0.13), (vx, ym - 0.015, zj + 0.02 - 0.065), "PAL_MetalGrey")                        # bewegliche Backe
    gbox(mb, (0.05, 0.10, 0.04), (vx, ym + 0.03, top + 0.045), "PAL_MetalGrey")                               # Fuehrung
    gbox(mb, (0.09, gap, 0.17), (vx + 0.005, yj - 0.03 - gap / 2, top + 0.065 + 0.085), "PAL_WoodFresh")      # eingespannter Klotz
    zsp = top + 0.045
    rod(mb, (vx, ym - 0.028, zsp), (vx, ym - 0.085, zsp), 0.02, segs=6, mat="PAL_MetalDark")                  # Spindelkopf
    rod(mb, (vx - 0.035, ym - 0.066, zsp - 0.10), (vx + 0.035, ym - 0.066, zsp + 0.10), 0.008, segs=4, mat="PAL_MetalGrey")   # Knebel
    return mb.build_object(name)

# --- Abwurfkiste ----------------------------------------------------------------------------------------------
def drop_crate(name="SM_Prop_DropCrate", seed=5):
    """Abwurfkiste der Forstverwaltung (ca. 0.85 x 0.9 x 0.75 m): olive Kiste auf Kufen wie SM_Prop_SupplyCrate, zwei
    Blechbaender rundum, Schablonen-Feld vorn und oben (PAL_CrateStencil, 2 mm erhaben), Eckbeschlaege, Griffleisten.
    Obenauf der zusammengefallene Fallschirm (weiss/rot), eine Bahn haengt hinten herunter; vier Leinen laufen von
    den Ringen an den Ecken unter den Stoff."""
    rng = random.Random(seed); mb = MeshBuilder()
    W, D, H, skid = 0.80, 0.80, 0.50, 0.07; T = skid + H
    for x in (-0.33, 0.33):
        mb.box((0.10, D, skid), loc=(x, 0, skid / 2), mat="PAL_WoodDark", bevel=0.008)
    mb.box((W, D, H), loc=(0, 0, skid + H / 2), mat="PAL_CrateOlive", bevel=0.008)
    for x in (-0.24, 0.24):                                                                    # Blechbaender (Huelle, 4 mm vor)
        gbox(mb, (0.05, D + 0.008, H + 0.008), (x, 0, skid + H / 2), "PAL_MetalGrey")
    gbox(mb, (0.36, 0.004, 0.24), (0, -D / 2 - 0.001, skid + H * 0.52), "PAL_CrateStencil")     # Schablonen-Feld vorn
    gbox(mb, (0.36, 0.20, 0.004), (0, -0.25, T + 0.001), "PAL_CrateStencil")                    # und oben
    for sx in (-1, 1):
        for sy in (-1, 1):
            gbox(mb, (0.07, 0.07, 0.09), (sx * (W / 2 - 0.025), sy * (D / 2 - 0.025), skid + 0.045), "PAL_MetalDark")
        gbox(mb, (0.04, 0.26, 0.05), (sx * (W / 2 + 0.02), 0, skid + H * 0.42), "PAL_WoodDark")  # Griffleisten
    # Ringe an den Ecken und Leinen zum Stoff
    for sx in (-1, 1):
        for sy in (-1, 1):
            c0 = Vector((sx * 0.345, sy * 0.345, T))
            gbox(mb, (0.045, 0.012, 0.045), c0 + Vector((0, 0, 0.0215)), "PAL_MetalDark", rot=_rot("Z", 45 * sx * sy))
            rod(mb, c0 + Vector((0, 0, 0.026)), (sx * 0.07 - 0.02, sy * 0.05 + 0.08, T + 0.014), 0.011, segs=4, mat="PAL_Rope")
    # Fallschirm: drei flache Stoffhaufen und eine Bahn, die hinten ueber die Kante haengt
    lump(mb, 0.29, (1.12, 1.0, 0.40), (0.0, 0.08, 0), "PAL_CrateStencil", rng, jitter=0.15, yaw=10, ground=T - 0.003)
    lump(mb, 0.19, (1.2, 0.9, 0.42), (0.17, -0.10, 0), "PAL_SignalRed", rng, jitter=0.15, yaw=35, ground=T - 0.003)
    lump(mb, 0.15, (1.2, 1.0, 0.42), (-0.22, 0.14, 0), "PAL_SignalRed", rng, jitter=0.15, yaw=-20, ground=T - 0.003)
    # rote Bahn haengt links ueber die Kante (oberhalb der Griffleiste)
    lo2 = [(-0.10, T + 0.005), (-0.406, T + 0.005), (-0.412, T - 0.10), (-0.43, T - 0.20)]
    up2 = [(-0.10, T + 0.02), (-0.37, T + 0.023), (-0.423, T + 0.012), (-0.428, T - 0.10), (-0.447, T - 0.195)]
    prism(mb, lo2 + up2[::-1], 0.34, "PAL_SignalRed", _mat4((0, 0.15, 0), XZ_ALONG_Y))
    lo = [(0.12, T + 0.005), (0.406, T + 0.005), (0.413, T - 0.16), (0.428, T - 0.33), (0.455, T - 0.405)]
    up = [(0.12, T + 0.021), (0.36, T + 0.024), (0.424, T + 0.013), (0.430, T - 0.16), (0.445, T - 0.33), (0.472, T - 0.40)]
    prism(mb, lo + up[::-1], 0.44, "PAL_CrateStencil", _mat4((0.06, 0, 0), YZ_ALONG_X))
    return mb.build_object(name)

# --- Reparatur-Markierung -------------------------------------------------------------------------------------
def repair_marker(name="SM_Prop_RepairMarker", seed=3):
    """Markierung fuer eine Reparaturstelle (ca. 0.5 x 0.35 x 0.87 m): Bock aus zwei Latten (leicht gespreizt, nach
    hinten geneigt) mit Querlatte und Stuetze, vorn ein helles Brett als Schild mit Hammer-Symbol (2 mm erhaben, rot),
    darunter liegt ein mit Schnur gebundenes Bündel Latten."""
    rng = random.Random(seed); mb = MeshBuilder()
    zt, yb_, yt_ = 0.86, -0.16, -0.04
    phi = math.atan2(yt_ - yb_, zt); u = Vector((0, math.sin(phi), math.cos(phi))); nf = Vector((0, -math.cos(phi), math.sin(phi)))
    def on_plane(z): return Vector((0, yb_ + (yt_ - yb_) * z / zt, z))
    for sx in (-1, 1):
        mb.beam((sx * 0.20, yb_, 0.004), (sx * 0.12, yt_, zt), 0.045, 0.022, mat="PAL_WoodWeathered", bevel=0.0, up=nf)
    R = _frame(X_AX, -nf, u)
    zc = 0.655; Pc = on_plane(zc) + nf * (0.011 + 0.010)
    mb.box((0.40, 0.02, 0.26), loc=Pc, mat="PAL_CrateStencil", bevel=0.004, rot=R)
    # Hammer-Symbol: Stiel und Kopf als 3 mm starke Plaettchen, 1 mm eingelassen
    Rs = R @ _rot("Y", 35); S = Pc + nf * (0.010 + 0.0005)
    gbox(mb, (0.032, 0.003, 0.14), S + Rs @ Vector((0, 0, -0.025)), "PAL_SignalRed", rot=Rs)
    gbox(mb, (0.10, 0.003, 0.046), S + Rs @ Vector((0, 0, 0.045 + 0.023)), "PAL_SignalRed", rot=Rs)
    # Querlatte hinten und Stuetze
    zq = 0.80; Pq = on_plane(zq) - nf * (0.011 + 0.011)
    gbox(mb, (0.30, 0.022, 0.045), Pq, "PAL_WoodWeathered", rot=R)
    mb.beam(Pq - nf * 0.012, (0, 0.165, 0.004), 0.022, 0.04, mat="PAL_WoodWeathered", bevel=0.0, up=(1, 0, 0))
    # Lattenbuendel unter dem Bock (2 Lagen zu 3 Latten, zwei Schnuere)
    for layer in range(2):
        for k in range(3):
            L = rng.uniform(0.46, 0.52)
            gbox(mb, (L, 0.04, 0.02), (rng.uniform(-0.012, 0.012), -0.04 + (k - 1) * 0.042, 0.01 + layer * 0.02),
                 "PAL_WoodFresh" if (layer + k) % 3 else "PAL_WoodWeathered")
    for x in (-0.13, 0.13):
        gbox(mb, (0.022, 0.124 + 0.008, 0.04 + 0.006), (x, -0.04, 0.02 + 0.001), "PAL_Rope")
    return mb.build_object(name)

# --- Anschlagbrett --------------------------------------------------------------------------------------------
def notice_board(name="SM_Prop_NoticeBoard"):
    """Anschlagbrett (ca. 1.26 x 0.35 x 1.87 m): zwei Pfosten 80 mm, vorn vier Bretter als Tafel, Kopfholz mit zwei
    Giebelstuecken, kleines Satteldach aus zwei Brettern mit Firstleiste. Oben ein olives Kopfschild mit Schablonen-
    Streifen, darunter drei angeheftete Zettel (rote Reissnaegel)."""
    mb = MeshBuilder(); px, ph = 0.52, 1.74
    for sx in (-1, 1):
        mb.box((0.08, 0.08, ph), loc=(sx * px, 0, ph / 2), mat="PAL_WoodDark", bevel=0.006)
    gbox(mb, (1.20, 0.14, 0.05), (0, 0, ph + 0.025), "PAL_WoodDark")
    zc = ph + 0.05; pitch = math.radians(30); s, c = math.sin(pitch), math.cos(pitch); gh = 0.07 * math.tan(pitch)
    for sx in (-1, 1):
        prism(mb, [(-0.07, 0.0), (0.07, 0.0), (0.0, gh)], 0.03, "PAL_WoodDark", _mat4((sx * px, 0, zc), YZ_ALONG_X))
    A = Vector((0, 0, zc + gh)); wb, th = 0.19, 0.02
    s_f, n_f = Vector((0, -c, -s)), Vector((0, -s, c)); s_r, n_r = Vector((0, c, -s)), Vector((0, s, c))
    mb.box((1.26, wb, th), loc=A + s_f * (wb / 2) + n_f * (th / 2), mat="PAL_WoodWeathered", bevel=0.005, rot=_frame(X_AX, -s_f, n_f))
    mb.box((1.26, wb, th), loc=A + s_r * (wb / 2) + n_r * (th / 2), mat="PAL_WoodWeathered", bevel=0.005, rot=_frame(X_AX, s_r, n_r))
    prism(mb, [(0.0, 0.0), (s * th, c * th), (0.0, 0.038), (-s * th, c * th)], 1.264, "PAL_WoodDark", _mat4(A, YZ_ALONG_X))
    # Tafel
    yb = -0.04 - 0.0125; ys = -0.04 - 0.025
    for i in range(4):
        gbox(mb, (1.12, 0.025, 0.19), (0, yb, 0.90 + 0.095 + i * 0.20), "PAL_WoodFresh" if i % 2 else "PAL_WoodWeathered")
    gbox(mb, (0.52, 0.012, 0.075), (0, ys - 0.006, 1.625), "PAL_CrateOlive")
    gbox(mb, (0.38, 0.003, 0.028), (0, ys - 0.012 - 0.001, 1.625), "PAL_CrateStencil")
    for x, z, w, h, deg, mat in ((-0.33, 1.33, 0.19, 0.25, 4, "PAL_CrateStencil"), (0.0, 1.26, 0.17, 0.22, -3, "PAL_FlowerYellow"),
                                 (0.32, 1.36, 0.18, 0.24, 5, "PAL_RadioFace")):
        Rn = _rot("Y", deg)
        gbox(mb, (w, 0.004, h), (x, ys - 0.0015, z), mat, rot=Rn)
        octa(mb, 0.013, Vector((x, ys - 0.007, z)) + Rn @ Vector((0, 0, h / 2 - 0.03)), "PAL_SignalRed")
    return mb.build_object(name)

# --- Waescheleine ---------------------------------------------------------------------------------------------
def wash_line(name="SM_Prop_WashLine", seed=9):
    """Waescheleine (ca. 2.95 x 0.35 x 1.82 m): zwei geschaelte Pfosten (Siebenkant), Leine um die Pfosten geschlungen,
    haengt unter Hemd und Tuch durch. Rotes Hemd an zwei Klammern, helles Tuch mit blauen Streifen ueber die Leine
    gelegt, darunter ein Zinkzuber mit Waesche."""
    rng = random.Random(seed); mb = MeshBuilder(); xp, zl, zh, rr = 1.42, 1.60, 1.72, 0.008
    for sx in (-1, 1):
        rod(mb, (sx * xp, 0, 0), (sx * xp, 0, 1.82), 0.052, 0.040, segs=7, mat="PAL_WoodWeathered")
        lathe(mb, [(0.053, zh - 0.016), (0.053, zh + 0.016)], 7, "PAL_Rope", _mat4((sx * xp, 0, 0)))
    pts = [(-xp + 0.045, zh), (-0.86, zl), (0.86, zl), (xp - 0.045, zh)]
    for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
        rod(mb, (x0, 0, z0), (x1, 0, z1), rr, segs=4, mat="PAL_Rope", phase=TAU / 8)
    # Hemd: flacher Umriss, haengt an zwei Klammern unter der Leine, leicht im Wind
    xs = -0.50
    shirt = [(-0.07, 0.0), (-0.21, -0.03), (-0.40, -0.30), (-0.33, -0.34), (-0.20, -0.16), (-0.20, -0.62), (0.20, -0.62),
             (0.20, -0.16), (0.33, -0.34), (0.40, -0.30), (0.21, -0.03), (0.07, 0.0), (0.0, -0.05)]
    prism(mb, shirt, 0.024, "PAL_SignalRed", _mat4((xs, 0, zl - rr * 0.72), _rot("X", 6) @ XZ_ALONG_Y))
    for dx in (-0.12, 0.12):
        gbox(mb, (0.016, 0.034, 0.07), (xs + dx, 0, zl - 0.008), "PAL_WoodFresh")
    # Tuch: ueber die Leine gelegt (vorn laenger), zwei Streifen
    xt, g, t = 0.48, rr * 0.72, 0.012
    U = [(-g - t, -0.50), (-g - t, g + 0.004), (-g - 0.004, g + t), (g + 0.004, g + t), (g + t, g + 0.004), (g + t, -0.34),
         (g, -0.34), (g, g), (-g, g), (-g, -0.50)]
    prism(mb, U, 0.52, "PAL_CrateStencil", _mat4((xt, 0, zl), YZ_ALONG_X))
    for dz, h in ((-0.42, 0.04), (-0.365, 0.014)):
        gbox(mb, (0.524, t + 0.004, h), (xt, -g - t / 2, zl + dz), "PAL_BerryBlue")
    # Zinkzuber mit Waesche
    xz = 1.02
    lathe(mb, [(0.125, 0.0), (0.165, 0.22), (0.150, 0.22), (0.117, 0.02)], 8, "PAL_MetalGrey", _mat4((xz, 0.0, 0)))
    lump(mb, 0.105, (1.0, 1.0, 0.75), (xz, 0.0, 0), "PAL_Canvas", rng, jitter=0.10, yaw=15, ground=0.02)
    return mb.build_object(name)

ALL = [sawhorse, storage_crate, storage_crate_full, workbench, drop_crate, repair_marker, notice_board, wash_line]
