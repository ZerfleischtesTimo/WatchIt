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

def stair_flight(name="SM_Bld_StairFlight", broken=False, seed=5):
    """Treppenlauf: Steigung 3.0 m auf 3.0 m Lauf, Breite 0.9 m, Lauf in +X. Pivot = unterer Antritt Mitte."""
    rng = random.Random(seed); mb = MeshBuilder(); rise, run, w = 3.0, 3.0, 0.9; n = 11
    ang = math.atan2(rise, run); L = math.hypot(rise, run)
    for sy in (-1, 1):
        if broken and sy == 1:
            mb.beam((0, sy * w / 2, 0.1), (run * 0.55, sy * w / 2, rise * 0.55 + 0.1), 0.05, 0.26, mat="PAL_WoodWeathered")
        else:
            mb.beam((0, sy * w / 2, 0.1), (run, sy * w / 2, rise + 0.1), 0.05, 0.26, mat="PAL_WoodWeathered")
    for i in range(n):
        x = (i + 0.5) * run / n; z = (i + 1) * rise / (n + 1)
        if broken and i in (4, 5, 7, 8, 9, 10): continue
        rot = None
        if broken and i == 6:
            rot = Matrix.Rotation(math.radians(-18), 3, "X")
        mb.box((0.26, w - 0.06, 0.04), loc=(x, 0, z + 0.13), mat="PAL_WoodWeathered", bevel=0.01, rot=rot)
    if not broken:
        for sy in (-1, 1):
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
    broken = set() if restored else {("x+", 1), ("y-", 2), ("x-", 0)}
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
    tx = hw(LEG_TOP); ext = 3.5 if restored else 2.75
    for sx in (-1, 1):
        mb.beam((sx * tx, -ext, 8.67), (sx * tx, ext, 8.67), 0.26, 0.22, mat="PAL_WoodWeathered")
    # Traeger entlang X (liegen auf den Querhoelzern); Treppenloch bei y -1.25..0
    ys = [-2.4, -1.6, 0.0, 0.8, 1.6, 2.4] + ([-3.4, 3.4] if restored else [])
    xext = 3.5 if restored else 2.75
    for y in ys:
        if not restored and y in (-1.6, 0.8, 1.6):
            mb.beam((-tx - 0.2, y, 8.89), (-tx + 0.9 + 0.3 * abs(y), y, 8.89 - 0.4), 0.14, 0.22, mat="PAL_WoodWeathered")
        else:
            mb.beam((-xext, y, 8.89), (xext, y, 8.89), 0.14, 0.22, mat="PAL_WoodWeathered")
    if restored:   # Kopfbaender unter der Auskragung
        for sx in (-1, 1):
            for y in (-2.4, 2.4):
                mb.beam((sx * hw(7.6) + sx * 0.14, y, 7.6), (sx * 3.3, y, 8.56), 0.12, 0.12, mat="PAL_WoodWeathered")
        for sy in (-1, 1):
            for x in (-tx, tx):
                mb.beam((x, sy * (hw(7.6) + 0.14), 7.6), (x, sy * 3.3, 8.56), 0.12, 0.12, mat="PAL_WoodWeathered")
    # Kabinenpfosten (stehen auf den Traegern y=+-2.4 bzw. y=0)
    posts = [(-2.4, -2.4), (0, -2.4), (2.4, -2.4), (2.4, 0), (2.4, 2.4), (0, 2.4), (-2.4, 2.4), (-2.4, 0)]
    for i, (x, y) in enumerate(posts):
        hgt = 2.445 if (restored or i in (0, 6, 7)) else 0.35 + 0.1 * (i % 3)
        mb.box((0.14, 0.14, hgt), loc=(x, y, 9.0 + hgt / 2), mat="PAL_WoodWeathered", bevel=0.015)
    if restored:   # Kopfschwelle rundum auf Pfosten (Auflager Dach)
        for sy in (-1, 1):
            mb.box((5.0, 0.16, 0.14), loc=(0, sy * 2.4, 11.445 + 0.07), mat="PAL_WoodWeathered", bevel=0.015)
        for sx in (-1, 1):
            mb.box((0.16, 4.64, 0.14), loc=(sx * 2.4, 0, 11.445 + 0.07), mat="PAL_WoodWeathered", bevel=0.015)
    return mb.build_object(name)

def wall_window_large(name="SM_Bld_WallWindowLarge"):
    """Wand mit grosser Oeffnung (Fensterband): Bruestung 0.95 m, Oeffnung 0.9 x 1.2 m, Sturz. Pivot Kantenmitte unten."""
    mb = MeshBuilder(); t = 0.05; ob, ot = 0.95, 2.15
    n = 3; gap = 0.015; bh = (ob - 0.06 - gap * (n - 1)) / n
    for i in range(n):
        mb.box((0.998, t, bh), loc=(0, 0, i * (bh + gap) + bh / 2), mat="PAINT_A", bevel=0.01)
    mb.box((0.998, t, 2.4 - ot - 0.06), loc=(0, 0, ot + 0.06 + (2.4 - ot - 0.06) / 2), mat="PAINT_A", bevel=0.01)
    mb.box((0.998, t + 0.04, 0.06), loc=(0, 0, ob - 0.03), mat="PAINT_B", bevel=0.01)
    mb.box((0.998, t + 0.04, 0.06), loc=(0, 0, ot + 0.03), mat="PAINT_B", bevel=0.01)
    for sx in (-1, 1):
        mb.box((0.045, t + 0.04, ot - ob), loc=(sx * (0.5 - 0.0235), 0, (ob + ot) / 2), mat="PAINT_B", bevel=0.008)
    mb.box((1.0, 0.12, 0.035), loc=(0, -0.06, ob - 0.075), mat="PAINT_B", bevel=0.008)
    return mb.build_object(name)

def window_cross(name="SM_Bld_WindowCross"):
    """Sprossenfenster fuer window_large (0.906 x 1.2 m, 2x3 Felder). Pivot Oeffnungsmitte unten."""
    mb = MeshBuilder(); w, h, f = 0.9, 1.2, 0.035
    for z in (f / 2, h - f / 2):
        mb.box((w, 0.035, f), loc=(0, 0, z), mat="PAINT_B", bevel=0.006)
    for x in (-w / 2 + f / 2, w / 2 - f / 2):
        mb.box((f, 0.035, h - 2 * f), loc=(x, 0, h / 2), mat="PAINT_B", bevel=0.006)
    mb.box((0.022, 0.03, h - 2 * f), loc=(0, 0, h / 2), mat="PAINT_B", bevel=0.005)
    for z in (h / 3, 2 * h / 3):
        for sx in (-1, 1):
            mb.box(((w - 2 * f - 0.022) / 2, 0.03, 0.02), loc=(sx * ((w - 2 * f - 0.022) / 4 + 0.011), 0, z), mat="PAINT_B", bevel=0.004)
    mb.box((w - 2 * f, 0.006, h - 2 * f), loc=(0, 0.012, h / 2), mat="PAL_Glass", bevel=0.0)
    return mb.build_object(name)

def roof_pyramid(name="SM_Bld_RoofPyramid"):
    """Zeltdach klassisch, Grundriss Kabine 5x5, Traufe bis +-3.3 m (ueberdeckt den Balkon teilweise).
    Dachflaeche PAINT_A, Stirnbrett PAINT_B, Kamin + Spitze. Pivot = Mitte auf Hoehe Kopfschwelle-Oberkante."""
    import bmesh
    mb = MeshBuilder(); e = 3.3; h = 1.55; th = 0.09
    # Dachkoerper als geschlossene Pyramide mit Dicke (Unterseite flach) -> Prisma aus Box mit verjuengter Oberseite
    mb.cone(e * math.sqrt(2), 0.12, h, loc=(0, 0, th), mat="PAINT_A", segs=4, flat=True, rot=Matrix.Rotation(math.radians(45), 3, "Z"))
    mb.box((2 * e + 0.08, 2 * e + 0.08, th), loc=(0, 0, th / 2), mat="PAINT_B", bevel=0.02)
    mb.box((0.36, 0.36, 0.9), loc=(1.1, 0.9, th + h * 0.42 + 0.3), mat="PAL_MetalDark", bevel=0.03)
    mb.box((0.46, 0.46, 0.08), loc=(1.1, 0.9, th + h * 0.42 + 0.79), mat="PAL_MetalDark", bevel=0.02)
    mb.cone(0.05, 0.02, 0.9, loc=(0, 0, th + h - 0.05), mat="PAL_MetalDark", segs=8)
    mb.box((0.36, 0.05, 0.05), loc=(0, 0, th + h + 0.6), mat="PAL_MetalDark", bevel=0.01)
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
