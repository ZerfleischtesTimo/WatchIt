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

def tower_frame(name="SM_Bld_TowerFrame", seed=11):
    """Turm-Kerngeruest (Ruinenzustand): 4 geneigte Beine, Fundamente, Riegel, X-Streben (3 fehlen/gebrochen),
    Podeste L1/L2, Kabinen-Traeger L3 (3 von 6 intakt), Kabinenpfosten (3 intakt + Stuempfe). Pivot Boden-Mitte."""
    rng = random.Random(seed); mb = MeshBuilder()
    hb, ht, Ht = 3.0, 2.5, 9.0; post = 0.24
    hw = lambda z: hb + (ht - hb) * z / Ht
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((0.7, 0.7, 0.35), loc=(sx * hb, sy * hb, 0.175 - 0.05), mat="PAL_Rock", bevel=0.05, segments=2)
            mb.beam((sx * hb, sy * hb, 0.3), (sx * hw(Ht - 0.22), sy * hw(Ht - 0.22), Ht - 0.22), post, post, mat="PAL_WoodWeathered", bevel=0.025)
    off = post / 2 + 0.03  # Streben aussen auf den Beinen (beruehren die Aussenflaeche)
    broken = {("x+", 1), ("y-", 2), ("x-", 0)}
    def side_pt(side, t, z, d):
        s = 1 if side[1] == "+" else -1; h = hw(z) + d
        return (s * h, t * hw(z), z) if side[0] == "x" else (t * hw(z), s * h, z)
    for lvl, (z0, z1) in enumerate(((0.6, 3.0), (3.0, 6.0), (6.0, 8.6))):
        for side in ("x+", "x-", "y+", "y-"):
            if lvl < 2:  # Riegel innen, 26 cm unter Podesthoehe (Auflager fuer Podestbalken)
                zg = z1 - 0.26
                mb.beam(side_pt(side, -0.96, zg, -(post / 2 + 0.04)), side_pt(side, 0.96, zg, -(post / 2 + 0.04)), 0.08, 0.16, mat="PAL_WoodWeathered")
            if (side, lvl) in broken:   # gebrochene Strebe: nur Stumpf
                mb.beam(side_pt(side, -1, z0, off), side_pt(side, -0.25, z0 + (z1 - z0) * 0.38, off), 0.05, 0.18, mat="PAL_WoodWeathered")
                continue
            mb.beam(side_pt(side, -1, z0, off), side_pt(side, 1, z1, off), 0.05, 0.18, mat="PAL_WoodWeathered")
            mb.beam(side_pt(side, 1, z0, off + 0.05), side_pt(side, -1, z1, off + 0.05), 0.05, 0.18, mat="PAL_WoodWeathered")
    # Podeste L1 (x+ Seite) und L2 (x- Seite) mit Auflagern quer ueber den Turm
    for z, xs in ((3.0, 1), (6.0, -1)):
        h = hw(z)
        hb2 = hw(z - 0.26) - post / 2 - 0.04
        for x in (1.7, 2.3):
            mb.beam((xs * x, -hb2, z - 0.09), (xs * x, hb2, z - 0.09), 0.14, 0.18, mat="PAL_WoodWeathered")
        for i in range(5):
            y = -1.0 + 0.2 + i * 0.4
            mb.box((0.9, 0.38, 0.045), loc=(xs * 1.95, y, z + 0.0225), mat="PAL_WoodWeathered", bevel=0.01)
    # Kabinen-Traeger L3 (6 Stueck, 3 intakt, 3 gebrochene Stuempfe) + Randbalken
    z = Ht
    ty = hw(Ht - 0.22)
    for sy in (-1, 1):   # Randbalken liegen auf den Beinkoepfen
        mb.beam((-ty - 0.2, sy * ty, z - 0.11), (ty + 0.2, sy * ty, z - 0.11), 0.24, 0.22, mat="PAL_WoodWeathered")
    for sx in (-1, 1):   # seitliche Randbalken zwischen den Stirn-Randbalken
        mb.beam((sx * ty, -ty + 0.12, z - 0.11), (sx * ty, ty - 0.12, z - 0.11), 0.24, 0.22, mat="PAL_WoodWeathered")
    for i, x in enumerate((-2.0, -1.2, -0.4, 0.4, 1.2, 2.0)):
        y0 = -ty + 0.12
        if i in (1, 3, 5):   # gebrochene Traeger: haengen vom Randbalken nach unten
            mb.beam((x, y0, z - 0.11), (x, y0 + 0.8 + 0.15 * i, z - 0.11 - 0.35), 0.14, 0.2, mat="PAL_WoodWeathered")
        else:
            mb.beam((x, y0, z - 0.11), (x, -y0, z - 0.11), 0.14, 0.2, mat="PAL_WoodWeathered")
    # Kabinenpfosten: 3 intakt, 5 Stuempfe
    posts = [(-2.4, -2.4), (0, -2.4), (2.4, -2.4), (2.4, 0), (2.4, 2.4), (0, 2.4), (-2.4, 2.4), (-2.4, 0)]
    for i, (x, y) in enumerate(posts):
        hgt = 2.4 if i in (0, 6, 7) else 0.35 + 0.1 * (i % 3)
        mb.box((0.14, 0.14, hgt), loc=(x, y, z + hgt / 2), mat="PAL_WoodWeathered", bevel=0.015)
    return mb.build_object(name)
