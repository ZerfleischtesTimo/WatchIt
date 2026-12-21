"""Asset-Definitionen fuer die Stil-Szene (M2-Vorlauf). Jede Funktion gibt ein Objekt mit Pivot gemaess Konvention zurueck.
Aufruf ueber tools/blender/build_style_scene.py."""
import math, os, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder

# Stil-Variante fuer Vegetation/Felsen: faceted (Standard) | smooth | puffy  (Umgebungsvariable SMSP_STYLE)
STYLE = os.environ.get("SMSP_STYLE", "faceted")

# --- Umgebung ------------------------------------------------------------------------------
def pine(name="SM_Env_PineA", seed=1, height=8.5, tiers=4):
    """Gestufte, facettierte Kiefer. Pivot Boden-Mitte."""
    rng = random.Random(seed); mb = MeshBuilder()
    trunk_h = height * 0.32
    if STYLE == "puffy":
        mb.cone(0.26, 0.16, trunk_h + 0.5, loc=(0, 0, 0), mat="PAL_Bark", segs=10)
        z = trunk_h * 0.8; r = height * 0.2
        shades = ["PAL_PinNeedleDark", "PAL_PinNeedle", "PAL_PinNeedle", "PAL_PinNeedleLite", "PAL_PinNeedleLite"]
        for i in range(tiers):
            hz = r * 0.55
            mb.lump(r, scale=(1, 1, 0.55), loc=(0, 0, z + hz * 0.5), mat=shades[min(i, 4)], subdiv=2, jitter=0.05, rng=rng, flat=False)
            z += hz * 1.05; r *= 0.78
        mb.lump(r * 0.9, scale=(1, 1, 1.2), loc=(0, 0, z + r * 0.6), mat=shades[-1], subdiv=2, jitter=0.04, rng=rng, flat=False)
        return mb.build_object(name)
    flat = STYLE == "faceted"; segs = 7 if flat else 14
    mb.cone(0.24, 0.13, trunk_h + 0.4, loc=(0, 0, 0), mat="PAL_Bark", segs=segs, flat=flat)
    z = trunk_h * 0.7; r = height * 0.24
    shades = ["PAL_PinNeedleDark", "PAL_PinNeedle", "PAL_PinNeedle", "PAL_PinNeedleLite"]
    for i in range(tiers):
        h = (height - z) * (0.55 if i < tiers - 1 else 1.0)
        top_r = 0.0 if i == tiers - 1 else r * 0.18
        rot = Matrix.Rotation(rng.uniform(0, math.tau), 3, "Z")
        mb.cone(r, top_r, h, loc=(rng.uniform(-.05, .05), rng.uniform(-.05, .05), z), mat=shades[min(i, 3)],
                segs=segs, flat=flat, rot=rot, jitter=r * 0.06 if flat else 0.0, rng=rng)
        z += h * 0.55; r *= 0.74
    return mb.build_object(name)

def rock(name="SM_Env_RockA", seed=3, size=1.4):
    """Facettierter Felsbrocken, Pivot Boden-Mitte (Unterseite abgeflacht auf z=0)."""
    rng = random.Random(seed); mb = MeshBuilder()
    sz = 0.62; flat = STYLE == "faceted"; sub = 1 if flat else 2; jit = 0.22 if flat else 0.12
    mb.lump(size * 0.5, scale=(1.15, 0.9, sz), loc=(0, 0, size * 0.5 * sz * 0.55), mat="PAL_Rock", subdiv=sub, jitter=jit, rng=rng, flat=flat)
    mb.lump(size * 0.26, scale=(1.0, 0.9, 0.8), loc=(size * 0.42, -size * 0.18, size * 0.26 * 0.8 * 0.55), mat="PAL_RockDark", subdiv=sub, jitter=jit, rng=rng, flat=flat)
    return mb.build_object(name)

# --- Requisiten ------------------------------------------------------------------------------
def supply_crate(name="SM_Prop_SupplyCrate"):
    """Lieferkiste der Forstzentrale (Oliv, Stencil-Band, Kufen). Pivot Boden-Mitte."""
    mb = MeshBuilder(); W, D, H = 0.9, 0.6, 0.52; skid = 0.07
    for x in (-0.3, 0.3):
        mb.box((0.1, D, skid), loc=(x, 0, skid / 2), mat="PAL_WoodDark", bevel=0.015)
    mb.box((W, D, H), loc=(0, 0, skid + H / 2), mat="PAL_CrateOlive", bevel=0.035, segments=2)
    # Band folgt der Oberflaeche ueber alle 4 Seiten (umlaufende Huelle, 4 mm Ueberstand)
    mb.box((W + 0.008, D + 0.008, 0.11), loc=(0, 0, skid + H * 0.62), mat="PAL_CrateStencil", bevel=0.035, segments=2)
    # Deckelkante (Lippe) + Eck-Beschlaege
    mb.box((W + 0.02, D + 0.02, 0.05), loc=(0, 0, skid + H - 0.025), mat="PAL_CrateOlive", bevel=0.02, segments=2)
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((0.07, 0.07, 0.09), loc=(sx * (W / 2 - 0.025), sy * (D / 2 - 0.025), skid + 0.045), mat="PAL_MetalDark", bevel=0.012)
    # Griffleisten seitlich
    for sx in (-1, 1):
        mb.box((0.04, 0.26, 0.05), loc=(sx * (W / 2 + 0.02), 0, skid + H * 0.4), mat="PAL_WoodDark", bevel=0.012)
    return mb.build_object(name)

# --- Turm-Bauteile ---------------------------------------------------------------------------
def wall_planks(name="SM_Bld_WallPlanks"):
    """Bretterwand (Zellkante 1 m, H 2.4 m). Pivot = Kantenmitte unten, Wand liegt in XZ, Dicke +-Y. Bretter = PAINT_A."""
    mb = MeshBuilder(); n = 6; gap = 0.018; bh = (2.4 - gap * (n - 1)) / n
    for i in range(n):
        z = i * (bh + gap) + bh / 2
        mb.box((0.998, 0.05, bh), loc=(0, 0, z), mat="PAINT_A", bevel=0.012)
    return mb.build_object(name)

def wall_window_small(name="SM_Bld_WallWindowSmall"):
    """Wand mit kleiner Oeffnung (0.6 x 0.6 m, Unterkante 1.0 m). Bretter PAINT_A, Rahmen PAINT_B. Pivot Kantenmitte unten."""
    mb = MeshBuilder(); ow, ob, ot = 0.6, 1.0, 1.6; t = 0.05
    # Bretter unter, ueber und neben der Oeffnung (stossen an den Rahmen, keine Ueberlappung)
    mb.box((0.998, t, ob - 0.06), loc=(0, 0, (ob - 0.06) / 2), mat="PAINT_A", bevel=0.012)
    mb.box((0.998, t, 2.4 - ot - 0.06), loc=(0, 0, ot + 0.06 + (2.4 - ot - 0.06) / 2), mat="PAINT_A", bevel=0.012)
    side = (0.998 - ow - 0.12) / 2
    for sx in (-1, 1):
        mb.box((side, t, ot - ob + 0.12), loc=(sx * (ow / 2 + 0.06 + side / 2), 0, (ob + ot) / 2), mat="PAINT_A", bevel=0.012)
    # Rahmen (PAINT_B), 6 cm Profil, steht 2 cm vor
    for z in (ob - 0.03, ot + 0.03):
        mb.box((ow + 0.12, t + 0.04, 0.06), loc=(0, 0, z), mat="PAINT_B", bevel=0.012)
    for sx in (-1, 1):
        mb.box((0.06, t + 0.04, ot - ob), loc=(sx * (ow / 2 + 0.03), 0, (ob + ot) / 2), mat="PAINT_B", bevel=0.012)
    # Fensterbank
    mb.box((ow + 0.2, 0.14, 0.04), loc=(0, -0.05, ob - 0.08), mat="PAINT_B", bevel=0.012)
    return mb.build_object(name)

def window_single(name="SM_Bld_WindowSingle"):
    """Einsatz Einfachfenster fuer window_small (Fluegelrahmen PAINT_B + Glas + Sprosse). Pivot = Oeffnungsmitte unten."""
    mb = MeshBuilder(); ow, oh = 0.6, 0.6; f = 0.04
    for z in (f / 2, oh - f / 2):
        mb.box((ow, 0.04, f), loc=(0, 0, z), mat="PAINT_B", bevel=0.008)
    for sx in (-1, 1):
        mb.box((f, 0.04, oh - 2 * f), loc=(sx * (ow / 2 - f / 2), 0, oh / 2), mat="PAINT_B", bevel=0.008)
    mb.box((0.025, 0.03, oh - 2 * f), loc=(0, 0, oh / 2), mat="PAINT_B", bevel=0.006)
    for sx in (-1, 1):
        mb.box(((ow - 2 * f - 0.025) / 2, 0.008, oh - 2 * f), loc=(sx * ((ow - 2 * f - 0.025) / 4 + 0.0125), 0, oh / 2), mat="PAL_Glass", bevel=0.0)
    return mb.build_object(name)

def stair_flight(name="SM_Bld_StairFlight", broken=False, seed=5, missing=(3, 6, 7), tilted=(8,)):
    """Treppenlauf: Steigung 3.0 m auf 3.0 m Lauf, Breite 0.9 m, Lauf in +X. Pivot = unterer Antritt Mitte.
    broken: einzelne Stufen fehlen/haengen schief, ein Handlauf fehlt (Wangen intakt -> 'heruntergekommen')."""
    mb = MeshBuilder(); rise, run, w = 3.0, 3.0, 0.9; n = 11
    for sy in (-1, 1):
        mb.beam((0, sy * w / 2, 0.1), (run, sy * w / 2, rise + 0.1), 0.05, 0.26, mat="PAL_WoodWeathered")
    for i in range(n):
        x = (i + 0.5) * run / n; z = (i + 1) * rise / (n + 1)
        if broken and i in missing: continue
        rot = Matrix.Rotation(math.radians(-22), 3, "X") if broken and i in tilted else None
        mb.box((0.26, w - 0.06, 0.04), loc=(x, 0, z + 0.13 - (0.08 if rot else 0)), mat="PAL_WoodWeathered", bevel=0.01, rot=rot)
    for sy in (-1, 1):
        if broken and sy == 1: continue
        for k in range(3):
            x = 0.15 + k * (run - 0.3) / 2; z = 0.1 + x * rise / run
            mb.box((0.06, 0.06, 0.95), loc=(x, sy * (w / 2 + 0.06), z + 0.45), mat="PAL_WoodWeathered", bevel=0.012)
        mb.beam((0.15, sy * (w / 2 + 0.06), 1.05), (run - 0.15, sy * (w / 2 + 0.06), 1.05 + (run - 0.3) * rise / run), 0.06, 0.06, mat="PAL_WoodWeathered")
    return mb.build_object(name)

def deck_cell(name="SM_Bld_DeckCell", seed=2):
    """Bodenzelle 1x1 m, 4 Dielen. Pivot = Oberkante Mitte (Slot-Ursprung)."""
    mb = MeshBuilder(); n = 4; gap = 0.012; bw = (1.0 - gap * (n - 1)) / n
    for i in range(n):
        y = -0.5 + bw / 2 + i * (bw + gap)
        mb.box((0.998, bw, 0.045), loc=(0, y, -0.0225), mat="PAINT_A", bevel=0.01)
    return mb.build_object(name)

def tower_frame(name="SM_Bld_TowerFrame", restored=False, seed=11):
    """Turm-Kerngeruest. Ruine: 3 X-Streben fehlen, 3 von 6 Kabinen-Traegern gebrochen, 3 Pfosten intakt.
    Ausgebaut: alles komplett + Balkon-Auskragung (Traeger +-3.4 m) + Kopfbaender.
    Hoehen: Beine bis 8.56, Querhoelzer (entlang Y) 8.56-8.78 auf den Beinkoepfen, Traeger (entlang X) 8.78-9.00,
    Dielen 9.00-9.045. Pivot Boden-Mitte."""
    rng = random.Random(seed); mb = MeshBuilder()
    hb, ht, Ht = 3.0, 2.5, 9.0; post = 0.24
    hw = lambda z: hb + (ht - hb) * z / Ht
    LEG_TOP = 8.56
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((0.7, 0.7, 0.35), loc=(sx * hb, sy * hb, 0.175 - 0.05), mat="PAL_Rock", bevel=0.05, segments=2)
            mb.beam((sx * hb, sy * hb, 0.3), (sx * hw(LEG_TOP), sy * hw(LEG_TOP), LEG_TOP), post, post, mat="PAL_WoodWeathered", bevel=0.025)
    off = post / 2 + 0.03
    broken = set() if restored else {("y-", 2)}
    ENTRY = ("x-", 0); ENTRY_CLEAR = 2.0
    def side_pt(side, t, z, d):
        s = 1 if side[1] == "+" else -1; h = hw(z) + d
        return (s * h, t * hw(z), z) if side[0] == "x" else (t * hw(z), s * h, z)
    for lvl, (z0, z1) in enumerate(((0.6, 3.0), (3.0, 6.0), (6.0, 8.4))):
        for side in ("x+", "x-", "y+", "y-"):
            if lvl < 2:
                zg = z1 - 0.26
                mb.beam(side_pt(side, -0.96, zg, -(post / 2 + 0.04)), side_pt(side, 0.96, zg, -(post / 2 + 0.04)), 0.08, 0.16, mat="PAL_WoodWeathered")
            if (side, lvl) in broken:
                mb.beam(side_pt(side, -1, z0, off), side_pt(side, -0.25, z0 + (z1 - z0) * 0.38, off), 0.05, 0.18, mat="PAL_WoodWeathered")
                continue
            if (side, lvl) == ENTRY:
                # Einstieg zur Treppe (Antritt bei x = -1.5, Lauf nach +X): kein Kreuz, nur zwei Kopfbaender oben
                # in den Ecken. Lichte Hoehe am Bein 2.0 m, in der Mitte bis unter den Riegel frei.
                for s_ in (-1, 1):
                    mb.beam(side_pt(side, s_ * 1.0, ENTRY_CLEAR, off), side_pt(side, s_ * 0.62, z1 - 0.3, off), 0.05, 0.18, mat="PAL_WoodWeathered")
                continue
            mb.beam(side_pt(side, -1, z0, off), side_pt(side, 1, z1, off), 0.05, 0.18, mat="PAL_WoodWeathered")
            mb.beam(side_pt(side, 1, z0, off + 0.05), side_pt(side, -1, z1, off + 0.05), 0.05, 0.18, mat="PAL_WoodWeathered")
    for z, xs in ((3.0, 1), (6.0, -1)):
        hb2 = hw(z - 0.26) - post / 2 - 0.04
        for x in (1.7, 2.3):
            mb.beam((xs * x, -hb2, z - 0.09), (xs * x, hb2, z - 0.09), 0.14, 0.18, mat="PAL_WoodWeathered")
        for i in range(5):
            y = -1.0 + 0.2 + i * 0.4
            mb.box((0.9, 0.38, 0.045), loc=(xs * 1.95, y, z + 0.0225), mat="PAL_WoodWeathered", bevel=0.01)
    # Querhoelzer entlang Y auf den Beinkoepfen
    tx = hw(LEG_TOP); ext = 3.5
    for sx in (-1, 1):
        mb.beam((sx * tx, -ext, 8.67), (sx * tx, ext, 8.67), 0.26, 0.22, mat="PAL_WoodWeathered")
    # Traeger entlang X (liegen auf den Querhoelzern); Treppenloch bei y -1.25..0
    ys = [-3.4, -2.4, -1.6, 0.0, 0.8, 1.6, 2.4, 3.4]
    xext = 3.5
    for y in ys:
        if not restored and y == 0.8:   # durchgesackter Traeger (beschaedigt): liegt nur noch einseitig auf
            mb.beam((-xext, y, 8.89), (xext - 0.6, y, 8.89 - 0.18), 0.14, 0.22, mat="PAL_WoodWeathered")
        else:
            mb.beam((-xext, y, 8.89), (xext, y, 8.89), 0.14, 0.22, mat="PAL_WoodWeathered")
    if True:   # Kopfbaender unter der Auskragung
        for sx in (-1, 1):
            for y in (-2.4, 2.4):
                mb.beam((sx * hw(7.6) + sx * 0.14, y, 7.6), (sx * 3.3, y, 8.56), 0.12, 0.12, mat="PAL_WoodWeathered")
        for sy in (-1, 1):
            for x in (-tx, tx):
                mb.beam((x, sy * (hw(7.6) + 0.14), 7.6), (x, sy * 3.3, 8.56), 0.12, 0.12, mat="PAL_WoodWeathered")
    # Kabinenpfosten (stehen auf den Traegern y=+-2.4 bzw. y=0)
    posts = [(-2.4, -2.4), (0, -2.4), (2.4, -2.4), (2.4, 0), (2.4, 2.4), (0, 2.4), (-2.4, 2.4), (-2.4, 0)]
    for i, (x, y) in enumerate(posts):
        hgt = 2.445
        mb.box((0.14, 0.14, hgt), loc=(x, y, 9.0 + hgt / 2), mat="PAL_WoodWeathered", bevel=0.015)
    if True:   # Kopfschwelle rundum auf Pfosten (Auflager Dach)
        for sy in (-1, 1):
            mb.box((5.0, 0.16, 0.14), loc=(0, sy * 2.4, 11.445 + 0.07), mat="PAL_WoodWeathered", bevel=0.015)
        for sx in (-1, 1):
            mb.box((0.16, 4.64, 0.14), loc=(sx * 2.4, 0, 11.445 + 0.07), mat="PAL_WoodWeathered", bevel=0.015)
    return mb.build_object(name)

def wall_window_large(name="SM_Bld_WallWindowLarge", damaged=False):
    """Wand mit grosser Oeffnung (Fensterband): Bruestung 0.95 m, Oeffnung 0.9 x 1.2 m, Sturz. damaged: ein Brett fehlt,
    eines haengt schief. Pivot Kantenmitte unten."""
    mb = MeshBuilder(); t = 0.05; ob, ot = 0.95, 2.15
    n = 3; gap = 0.015; bh = (ob - 0.06 - gap * (n - 1)) / n
    for i in range(n):
        if damaged and i == 1: continue
        if damaged and i == 0:
            mb.box((0.7, t, bh), loc=(-0.12, -0.01, bh / 2 + 0.06), mat="PAINT_A", bevel=0.01, rot=Matrix.Rotation(math.radians(9), 3, "Y")); continue
        mb.box((0.998, t, bh), loc=(0, 0, i * (bh + gap) + bh / 2), mat="PAINT_A", bevel=0.01)
    mb.box((0.998, t, 2.4 - ot - 0.06), loc=(0, 0, ot + 0.06 + (2.4 - ot - 0.06) / 2), mat="PAINT_A", bevel=0.01)
    mb.box((0.998, t + 0.04, 0.06), loc=(0, 0, ob - 0.03), mat="PAINT_B", bevel=0.01)
    mb.box((0.998, t + 0.04, 0.06), loc=(0, 0, ot + 0.03), mat="PAINT_B", bevel=0.01)
    for sx in (-1, 1):
        mb.box((0.045, t + 0.04, ot - ob), loc=(sx * (0.5 - 0.0235), 0, (ob + ot) / 2), mat="PAINT_B", bevel=0.008)
    mb.box((1.0, 0.12, 0.035), loc=(0, -0.06, ob - 0.075), mat="PAINT_B", bevel=0.008)
    return mb.build_object(name)

def window_cross(name="SM_Bld_WindowCross", broken=False):
    """Sprossenfenster fuer window_large (0.906 x 1.2 m, 2x3 Felder). broken: nur 2 von 6 Scheiben. Pivot Oeffnungsmitte unten."""
    mb = MeshBuilder(); w, h, f, m = 0.9, 1.2, 0.035, 0.022
    for z in (f / 2, h - f / 2):
        mb.box((w, 0.035, f), loc=(0, 0, z), mat="PAINT_B", bevel=0.006)
    for x in (-w / 2 + f / 2, w / 2 - f / 2):
        mb.box((f, 0.035, h - 2 * f), loc=(x, 0, h / 2), mat="PAINT_B", bevel=0.006)
    mb.box((m, 0.03, h - 2 * f), loc=(0, 0, h / 2), mat="PAINT_B", bevel=0.005)
    pw = (w - 2 * f - m) / 2; ph = (h - 2 * f - 2 * m) / 3
    for z in (f + ph + m / 2, f + 2 * ph + 1.5 * m):
        for sx in (-1, 1):
            mb.box((pw, 0.03, m), loc=(sx * (pw / 2 + m / 2), 0, z), mat="PAINT_B", bevel=0.004)
    keep = {(0, 0), (1, 2)} if broken else None
    for r in range(3):
        for c, sx in enumerate((-1, 1)):
            if keep is not None and (c, r) not in keep: continue
            zc = f + ph / 2 + r * (ph + m)
            mb.box((pw, 0.006, ph), loc=(sx * (pw / 2 + m / 2), 0.012, zc), mat="PAL_Glass", bevel=0.0)
    return mb.build_object(name)

def window_boards(name="SM_Bld_WindowBoardsLarge"):
    """Vernagelte Bretter fuer window_large (3 schraege Bretter vor der Oeffnung). Pivot Oeffnungsmitte unten."""
    mb = MeshBuilder()
    for i, (z, a) in enumerate(((0.25, 8), (0.6, -6), (0.95, 5))):
        mb.box((1.04, 0.03, 0.2), loc=(0, -0.05, z), mat="PAINT_A", bevel=0.008, rot=Matrix.Rotation(math.radians(a), 3, "Y"))
    return mb.build_object(name)

def roof_pyramid(name="SM_Bld_RoofPyramid", holes=()):
    """Zeltdach aus Brett-Lagen (7 Lagen x 4 Seiten x 3 Segmente), Traufe +-3.3 m, Gratbalken, Stirnbrett, Kamin, Spitze.
    holes: Liste (seite, lage, segment) fehlender Bretter (Dachloecher der Ruine). Pivot = Mitte auf Kopfschwellen-Oberkante."""
    mb = MeshBuilder(); e, h, th, n = 3.3, 1.6, 0.05, 7
    up = Vector((0, 0, 1)); base = 0.12
    sides = [(Vector((0, -1, 0)), Vector((1, 0, 0))), (Vector((1, 0, 0)), Vector((0, 1, 0))),
             (Vector((0, 1, 0)), Vector((-1, 0, 0))), (Vector((-1, 0, 0)), Vector((0, -1, 0)))]
    slope = math.hypot(e, h); wd = slope / n + 0.06
    for si, (nrm, ax) in enumerate(sides):
        d = (-nrm * e + up * h).normalized(); zax = ax.cross(d)
        rot = Matrix((ax, d, zax)).transposed()
        for ci in range(n):
            rm = e * (1 - (ci + 0.5) / n); zm = base + h * (ci + 0.5) / n
            L = 2 * rm + 0.05
            for k in range(3):
                if (si, ci, k) in holes: continue
                off = (k - 1) * L / 3
                c = nrm * rm + ax * off + up * zm + zax * (th / 2) - d * 0.0
                mb.box((L / 3 - 0.01, wd, th), loc=c, mat="PAINT_A", bevel=0.0, rot=rot)
    for sx in (-1, 1):   # Gratbalken ueber den Stoessen
        for sy in (-1, 1):
            mb.beam((sx * e, sy * e, base + 0.06), (sx * 0.05, sy * 0.05, base + h + 0.02), 0.12, 0.1, mat="PAINT_B")
    for nrm, ax in sides:   # Stirnbretter
        mb.box((2 * e + 0.1, 0.04, 0.14), loc=nrm * (e + 0.02) + up * (base - 0.02), mat="PAINT_B", bevel=0.01,
               rot=Matrix((ax, nrm.cross(-ax) * -1, up)).transposed() if False else (Matrix.Rotation(math.radians(90), 3, "Z") if abs(nrm.x) > 0.5 else None))
    for sx in (-1, 1):   # Sparren (sichtbar von unten)
        for sy in (-1, 1):
            mb.beam((sx * 2.4, sy * 2.4, 0.06), (sx * 0.1, sy * 0.1, base + h - 0.1), 0.1, 0.12, mat="PAL_WoodWeathered")
    mb.box((0.36, 0.36, 1.0), loc=(1.0, 0.8, base + h * 0.55 + 0.25), mat="PAL_MetalDark", bevel=0.03)
    mb.box((0.46, 0.46, 0.08), loc=(1.0, 0.8, base + h * 0.55 + 0.79), mat="PAL_MetalDark", bevel=0.02)
    mb.cone(0.05, 0.02, 0.9, loc=(0, 0, base + h - 0.05), mat="PAL_MetalDark", segs=8)
    mb.box((0.36, 0.05, 0.05), loc=(0, 0, base + h + 0.6), mat="PAL_MetalDark", bevel=0.01)
    return mb.build_object(name)

def antenna_mast(name="SM_Bld_AntennaMast"):
    """Funkantenne 4 m mit zwei Querstreben. Pivot Fuss-Mitte."""
    mb = MeshBuilder()
    mb.cone(0.04, 0.025, 4.0, loc=(0, 0, 0), mat="PAL_MetalGrey", segs=8)
    for z, L in ((3.2, 0.9), (3.7, 0.6)):
        mb.box((L, 0.03, 0.03), loc=(0, 0, z), mat="PAL_MetalGrey", bevel=0.005)
    return mb.build_object(name)

def railing_wood(name="SM_Bld_RailingWood"):
    """Staketengelaender 1 m (Pfosten am -X-Ende, Handlauf, Fussholz, 6 Staketen). Pivot Kantenmitte unten."""
    mb = MeshBuilder()
    mb.box((0.09, 0.09, 1.05), loc=(-0.5, 0, 0.525), mat="PAINT_B", bevel=0.012)
    mb.box((0.91, 0.1, 0.05), loc=(0.0, 0, 1.0), mat="PAINT_B", bevel=0.012)
    mb.box((0.91, 0.06, 0.05), loc=(0.0, 0, 0.12), mat="PAINT_B", bevel=0.01)
    for i in range(6):
        x = -0.375 + i * 0.15
        mb.box((0.035, 0.035, 0.83), loc=(x, 0, 0.145 + 0.415), mat="PAINT_A", bevel=0.006)
    return mb.build_object(name)

def utility_pole(name="SM_Env_UtilityPole"):
    """Holzmast 8 m mit Traverse und 2 Isolatoren. Pivot Boden-Mitte."""
    mb = MeshBuilder()
    mb.cone(0.16, 0.12, 8.0, loc=(0, 0, 0), mat="PAL_WoodDark", segs=10)
    mb.box((1.4, 0.1, 0.12), loc=(0, 0, 7.4), mat="PAL_WoodDark", bevel=0.015)
    for x in (-0.55, 0.55):
        mb.cone(0.05, 0.035, 0.14, loc=(x, 0, 7.46), mat="PAL_Glass", segs=8)
    return mb.build_object(name)

def pickup(name="SM_Veh_Pickup"):
    """Abes Pickup (Pivot Boden-Mitte, Front -Y). Lack PAINT_A, Zierteile PAINT_B, Reifen MetalDark."""
    mb = MeshBuilder(); W = 1.8
    for x in (-0.82, 0.82):
        for y in (-1.45, 1.35):
            mb.cone(0.36, 0.36, 0.26, loc=(x - 0.13 * (1 if x > 0 else -1) * 0 , y, 0.36), mat="PAL_MetalDark", segs=14,
                    rot=Matrix.Rotation(math.radians(90), 3, "Y"))
    mb.box((W - 0.1, 4.6, 0.12), loc=(0, -0.05, 0.55), mat="PAL_MetalDark", bevel=0.03)
    mb.box((W, 1.7, 0.55), loc=(0, -1.55, 0.95), mat="PAINT_A", bevel=0.12, segments=2)        # Motorhaube
    mb.box((W, 1.35, 1.1), loc=(0, -0.2, 1.2), mat="PAINT_A", bevel=0.12, segments=2)          # Kabine
    mb.box((W - 0.2, 0.06, 0.5), loc=(0, -0.9, 1.45), mat="PAL_Glass", bevel=0.02)             # Frontscheibe
    for sx in (-1, 1):
        mb.box((0.06, 0.95, 0.45), loc=(sx * (W / 2 + 0.005), -0.25, 1.45), mat="PAL_Glass", bevel=0.02)
        mb.box((0.08, 1.9, 0.5), loc=(sx * (W / 2 - 0.04), 1.4, 1.0), mat="PAINT_A", bevel=0.05)  # Ladeflaeche Seitenwand
    mb.box((W - 0.16, 1.9, 0.08), loc=(0, 1.4, 0.75), mat="PAL_WoodDark", bevel=0.02)          # Ladeboden
    mb.box((W, 0.08, 0.5), loc=(0, 2.33, 1.0), mat="PAINT_A", bevel=0.04)                     # Heckklappe
    mb.box((W + 0.1, 0.16, 0.18), loc=(0, -2.45, 0.68), mat="PAINT_B", bevel=0.05)             # Stossstange vorn
    mb.box((W + 0.1, 0.14, 0.16), loc=(0, 2.45, 0.68), mat="PAINT_B", bevel=0.05)
    for sx in (-1, 1):
        mb.cone(0.11, 0.11, 0.05, loc=(sx * 0.62, -2.42, 0.98), mat="PAL_RadioFace", segs=12, rot=Matrix.Rotation(math.radians(90), 3, "X"))
    return mb.build_object(name)

def bush(name="SM_Env_BushA", seed=4):
    """Niedriger Busch/Unterholz aus 3 weichen Klumpen. Pivot Boden-Mitte."""
    rng = random.Random(seed); mb = MeshBuilder()
    for i, (x, y, r) in enumerate(((0, 0, 0.55), (0.45, 0.15, 0.4), (-0.4, 0.2, 0.38))):
        mb.lump(r, scale=(1, 1, 0.75), loc=(x, y, r * 0.75 * 0.55), mat="PAL_PinNeedleLite" if i else "PAL_PinNeedle", subdiv=1, jitter=0.12, rng=rng, flat=True)
    return mb.build_object(name)

def grass_tuft(name="SM_Env_GrassTuft", seed=6):
    """Grasbueschel: 7 schmale, leicht gebogene Halm-Keile (geschlossene Prismen), 0.35-0.6 m. Pivot Boden-Mitte."""
    rng = random.Random(seed); mb = MeshBuilder()
    for i in range(7):
        a = i / 7 * math.tau + rng.uniform(-0.3, 0.3); r = rng.uniform(0.02, 0.12); h = rng.uniform(0.35, 0.6)
        tilt = Matrix.Rotation(rng.uniform(0.15, 0.45), 3, "X"); yaw = Matrix.Rotation(a, 3, "Z")
        mb.cone(0.035, 0.004, h, loc=(math.cos(a) * r, math.sin(a) * r, 0), mat="PAL_GrassDry" if i % 3 == 0 else "PAL_Grass",
                segs=3, flat=True, rot=yaw @ tilt)
    return mb.build_object(name)
