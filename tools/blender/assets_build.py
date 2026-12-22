"""Modelle der setzbaren Bauteile (freies Bausystem, docs/plan_bausystem.md): SM_Build_<Id> je Bauteil aus
data/buildparts.json, dazu Zustands-Varianten SM_Build_<Id>_Broken / _Boarded. Export: tools/blender/export_build.py.

Jedes Modell sitzt im Quader, den das Spiel fuer das Bauteil rechnet (BuildShapes in godot/src/Build/BuildGrid.cs, gespiegelt
in build_shapes.py): gleicher Pivot, gleiche Ausrichtung. Blender: Wand liegt in XZ, Aussenseite -Y (Godot +Z), Treppe laeuft
nach +Y (Godot -Z), Tuerblatt steht offen nach +Y. Aussehen und Profile folgen den Turm-Modulen SM_Bld_* (assets_style.py):
gleiche Brettzahl, gleiche Rahmen, Anmal-Slots PAINT_A (Flaeche) und PAINT_B (Rahmen, Leisten).
Harte Kanten: nur MeshBuilder.box (Fase hoechstens 8 mm) und kantige Prismen.
Dicht (Befund 22.12.2026, Licht durch die Kabinenwaende): Wandteile genau eine Zelle breit (WHW), Brettfugen mit Feder
(assets_style.tongue), Bretter, Rahmen und Fluegelhoelzer mit assets_style.board (keine Fase quer durch die Wand)."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
from assets_stone import island
import assets_style as A
import build_shapes as S

CELL, WALL_H, WT, FT, RAIL_H, LEAF = S.CELL, S.WALL_H, S.WALL_T, S.FLOOR_T, S.RAIL_H, S.LEAF
assert abs(CELL - 1.0) < 1e-6 and abs(WT - 0.1) < 1e-6 and abs(FT - 0.1) < 1e-6 and abs(RAIL_H - 1.0) < 1e-6 and abs(WALL_H - 2.4) < 1e-6, \
    "assets_build.py ist fuer Zelle 1 m, Wand 2.4 x 0.1 m, Boden 0.1 m, Gelaender 1 m entworfen: bei anderem Tuning Entwurf anpassen"
HW = CELL / 2 - 0.001      # halbe Dielenlaenge der Boeden: 1 mm Luft je Seite
WHW = A.WALL_W / 2         # halbe Breite der Wandteile: genau eine Zelle, Nachbarn stossen ohne Fuge (assets_style.WALL_W)
PT = 0.05                 # Brettstaerke der Waende (wie SM_Bld_WallPlanks)
WOOD = "PAL_WoodWeathered"
RZ90 = Matrix.Rotation(math.radians(90), 4, "Z")


# --- Bausteine -------------------------------------------------------------------------------------------------------
def prism(mb, poly, a, b, mat, plane="xy"):
    """Konvexes Vieleck als kantiges Prisma (eine geschlossene Insel). plane 'xy': Ecken (x, y), von z=a bis z=b;
    'xz': Ecken (x, z), von y=a bis y=b; 'yz': Ecken (y, z), von x=a bis x=b."""
    put = {"xy": lambda u, v, w: (u, v, w), "xz": lambda u, v, w: (u, w, v), "yz": lambda u, v, w: (w, u, v)}[plane]
    n = len(poly); verts = [put(u, v, a) for u, v in poly] + [put(u, v, b) for u, v in poly]
    faces = [(list(range(n)), mat), (list(range(n, 2 * n))[::-1], mat)]
    faces += [((k, (k + 1) % n, (k + 1) % n + n, k + n), mat) for k in range(n)]
    island(mb, verts, faces)


def rows(mb, x0, x1, z0, z1, mat="PAINT_A", target=0.4, gap=0.018, y=0.0, t=PT):
    """Waagrechte Bretter zwischen z0 und z1 (Fugen `gap`), etwa `target` hoch. In jeder Fuge eine Feder (assets_style.tongue):
    die Fuge bleibt als Vertiefung, laesst aber kein Licht durch."""
    n = max(1, round((z1 - z0) / target)); bh = ((z1 - z0) - gap * (n - 1)) / n
    for i in range(n):
        zb = z0 + i * (bh + gap)
        A.board(mb, (x1 - x0, t, bh), loc=((x0 + x1) / 2, y, zb + bh / 2), mat=mat, bevel=0.012)
        if i: A.tongue(mb, x0, x1, zb - gap, zb, y=y, mat=mat)


def sash(mb, x0, x1, z0, z1, f=0.035, d=LEAF, y=0.0, nx=1, nz=1, keep=None, mat="PAINT_B", m=0.022, glass_y=0.012):
    """Fensterfluegel: Rahmen (Profil f, Tiefe d um y), nx x nz Felder mit Sprossen m, je Feld eine Scheibe (duenn, bei
    y + glass_y). keep = Menge (Spalte, Zeile) der vorhandenen Scheiben, None = alle."""
    w, h, xc, zc = x1 - x0, z1 - z0, (x0 + x1) / 2, (z0 + z1) / 2
    for z in (z0 + f / 2, z1 - f / 2): A.board(mb, (w, d, f), loc=(xc, y, z), mat=mat, bevel=0.006)
    for x in (x0 + f / 2, x1 - f / 2): A.board(mb, (f, d, h - 2 * f), loc=(x, y, zc), mat=mat, bevel=0.006)
    pw = (w - 2 * f - m * (nx - 1)) / nx; ph = (h - 2 * f - m * (nz - 1)) / nz
    for c in range(1, nx):
        A.board(mb, (m, d * 0.75, h - 2 * f), loc=(x0 + f + c * pw + (c - 0.5) * m, y, zc), mat=mat, bevel=0.004)
    for r in range(1, nz):
        for c in range(nx):
            A.board(mb, (pw, d * 0.75, m), loc=(x0 + f + c * (pw + m) + pw / 2, y, z0 + f + r * ph + (r - 0.5) * m), mat=mat, bevel=0.004)
    for r in range(nz):
        for c in range(nx):
            if keep is not None and (c, r) not in keep: continue
            mb.box((pw, 0.006, ph), loc=(x0 + f + c * (pw + m) + pw / 2, y + glass_y, z0 + f + r * (ph + m) + ph / 2), mat="PAL_Glass", bevel=0.0)
    return pw, ph


def moved(ob, matrix):
    """Wendet eine Matrix auf das Mesh an (Objekt bleibt im Ursprung, Transforms gelten als angewendet)."""
    ob.data.transform(matrix); ob.data.update()
    return ob


# --- Boeden (Pivot Oberkante Mitte, 1 x 1 x 0.1 m) --------------------------------------------------------------------
def _battens(mb):
    """Zwei Traglatten unter dem Belag (quer zu den Dielen), fuellen die Bodenstaerke bis -0.1 m. Lage +-0.3 m: am Turm
    liegen sie damit neben den Traegern (y = Zelle -0.4 / -0.2 / 0 / +0.4), nichts durchdringt sich."""
    for x in (-0.3, 0.3):
        mb.box((0.05, 0.9, FT - 0.045), loc=(x, 0, -0.045 - (FT - 0.045) / 2), mat=WOOD, bevel=0.006)


def floor_planks(name):
    """Dielenboden: 4 Dielen entlang X wie SM_Bld_DeckCell (PAINT_A), darunter zwei Traglatten."""
    mb = MeshBuilder(); n = 4; gap = 0.012; bw = (CELL - gap * (n - 1)) / n
    for i in range(n):
        mb.box((2 * HW, bw, 0.045), loc=(0, -CELL / 2 + bw / 2 + i * (bw + gap), -0.0225), mat="PAINT_A", bevel=0.01)
    _battens(mb)
    return mb.build_object(name)


def floor_logs(name):
    """Rundholzboden: 8 Halbhoelzer entlang X, oben flach gebeilt (begehbar), unten und seitlich kantig gebrochen."""
    mb = MeshBuilder(); n = 8; w = CELL / n; rng = random.Random(3)
    for i in range(n):
        yc = -CELL / 2 + w * (i + 0.5); h = w / 2 - 0.001; k = rng.uniform(0.85, 1.0)
        poly = [(yc - 0.045 * k, 0), (yc + 0.045 * k, 0), (yc + h, -0.035), (yc + 0.04, -FT), (yc - 0.04, -FT), (yc - h, -0.035)]
        prism(mb, poly, -HW, HW, "PAINT_A", "yz")
    return mb.build_object(name)


def floor_grate(name):
    """Gitterrost: Rahmen aus Flachstahl (PAINT_A), 11 Tragstaebe, 3 Querstaebe, zwei Auflagewinkel darunter."""
    mb = MeshBuilder()
    for sx in (-1, 1): mb.box((0.04, CELL, 0.05), loc=(sx * 0.48, 0, -0.025), mat="PAINT_A", bevel=0.006)
    for sy in (-1, 1): mb.box((0.92, 0.04, 0.05), loc=(0, sy * 0.48, -0.025), mat="PAINT_A", bevel=0.006)
    for i in range(11): mb.box((0.012, 0.92, 0.035), loc=(-0.4 + i * 0.08, 0, -0.0175), mat="PAL_MetalGrey", bevel=0.0)
    for y in (-0.3, 0.0, 0.3): mb.box((0.92, 0.012, 0.012), loc=(0, y, -0.041), mat="PAL_MetalDark", bevel=0.0)
    for y in (-0.4, 0.4): mb.box((CELL, 0.04, 0.05), loc=(0, y, -0.075), mat="PAL_MetalDark", bevel=0.006)
    return mb.build_object(name)


def _clip_y(poly, lo, hi):
    """Schneidet ein konvexes Vieleck auf lo <= y <= hi zu (Sutherland-Hodgman)."""
    for sign, lim in ((1, lo), (-1, hi)):
        out = []
        for i, p in enumerate(poly):
            q = poly[(i + 1) % len(poly)]; a = sign * (p[1] - lim); b = sign * (q[1] - lim)
            if a >= 0: out.append(p)
            if (a >= 0) != (b >= 0):
                t = a / (a - b); out.append((p[0] + (q[0] - p[0]) * t, lim))
        poly = out
        if len(poly) < 3: return []
    return poly


def floor_parquet(name):
    """Fischgratparkett: 4 Bahnen schraeger Staebe (45 Grad, abwechselnd PAINT_A / PAINT_B), jede mit 3 mm Fuge auf einer
    dunklen Tragplatte, darunter Traglatten."""
    mb = MeshBuilder(); cols = 4; cw = CELL / cols; step = cw / 2
    mb.box((CELL, CELL, 0.025), loc=(0, 0, -0.0325), mat="PAL_WoodDark", bevel=0.0)
    for c in range(cols):
        x0 = -CELL / 2 + c * cw; x1 = x0 + cw; s = 1 if c % 2 == 0 else -1
        for k in range(-4, 12):
            y = -CELL / 2 + k * step
            poly = _clip_y([(x0, y - s * cw / 2), (x1, y + s * cw / 2), (x1, y + s * cw / 2 + step), (x0, y - s * cw / 2 + step)], -CELL / 2, CELL / 2)
            if len(poly) < 3: continue
            cx = sum(p[0] for p in poly) / len(poly); cy = sum(p[1] for p in poly) / len(poly)
            area = abs(sum(poly[i][0] * poly[(i + 1) % len(poly)][1] - poly[(i + 1) % len(poly)][0] * poly[i][1] for i in range(len(poly)))) / 2
            if area < 0.0008: continue
            f = 0.955                                                    # Fuge: Stab zur Mitte einziehen
            poly = [(cx + (px - cx) * f, cy + (py - cy) * f) for px, py in poly]
            prism(mb, poly, -0.02, 0.0, "PAINT_A" if (k + c) % 2 else "PAINT_B", "xy")
    _battens(mb)
    return mb.build_object(name)


def floor_stone(name):
    """Steinplatten: vier ungleiche Platten mit Fugen in einem Mörtelbett."""
    mb = MeshBuilder(); g = 0.012
    mb.box((CELL, CELL, FT - 0.035), loc=(0, 0, -0.035 - (FT - 0.035) / 2), mat="PAL_RockDark", bevel=0.006)
    tiles = [(-0.5, 0.08, -0.5, -0.02, "PAL_Rock", 0.0), (0.08, 0.5, -0.5, -0.02, "PAL_Ash", -0.004),
             (-0.5, -0.1, -0.02, 0.5, "PAL_Ash", -0.003), (-0.1, 0.5, -0.02, 0.5, "PAL_Rock", 0.0)]
    for x0, x1, y0, y1, mat, dz in tiles:
        x0 += g / 2 if x0 > -0.5 else 0; x1 -= g / 2 if x1 < 0.5 else 0; y0 += g / 2 if y0 > -0.5 else 0; y1 -= g / 2 if y1 < 0.5 else 0
        mb.box((x1 - x0, y1 - y0, 0.035 + dz), loc=((x0 + x1) / 2, (y0 + y1) / 2, -0.035 + (0.035 + dz) / 2), mat=mat, bevel=0.008)
    return mb.build_object(name)


# --- Waende (Pivot Kantenmitte unten, 1 x 2.4 m, Aussenseite -Y) ------------------------------------------------------
def wall_planks(name):
    """Bretterwand: das Turm-Modul SM_Bld_WallPlanks unveraendert (6 Bretter, PAINT_A)."""
    return A.wall_planks(name)


def wall_logs(name):
    """Blockbohlenwand: 8 Bohlen (0.3 x 0.1 m) mit gebrochenen Kanten, liegen satt aufeinander (PAINT_A)."""
    mb = MeshBuilder(); n = 8; h = WALL_H / n; t = WT / 2
    for i in range(n):
        z = i * h
        poly = [(-t, z + 0.04), (-0.025, z), (0.025, z), (t, z + 0.04), (t, z + h - 0.04), (0.025, z + h), (-0.025, z + h), (-t, z + h - 0.04)]
        prism(mb, poly, -WHW, WHW, "PAINT_A", "yz")
    return mb.build_object(name)


def wall_shingles(name):
    """Schindelwand: 8 Reihen ueberlappender Schindeln (PAINT_A) aussen auf einer Bretterschalung."""
    mb = MeshBuilder(); rng = random.Random(7); n = 8; pitch = WALL_H / n; th = 0.014
    rows(mb, -WHW, WHW, 0.0, WALL_H, mat=WOOD, target=0.8, gap=0.015, y=0.02, t=0.06)
    for k in range(n):
        L = min(pitch + 0.035, WALL_H - k * pitch); a = math.asin(0.02 / L)
        rot = Matrix.Rotation(-a, 3, "X")
        base = (-0.375, -0.125, 0.125, 0.375) if k % 2 else (-0.25, 0.0, 0.25)    # Reihen im Verband versetzt
        xs = [-WHW] + [c + rng.uniform(-0.04, 0.04) for c in base] + [WHW]
        for x0, x1 in zip(xs[:-1], xs[1:]):
            mb.box((x1 - x0 - 0.009, th, L), loc=((x0 + x1) / 2, -0.033, k * pitch + L / 2), mat="PAINT_A", bevel=0.0, rot=rot)
    return mb.build_object(name)


def wall_metal(name):
    """Blechwand: Trapezblech (PAINT_A, 7 Sicken aussen) auf drei Holzriegeln."""
    mb = MeshBuilder()
    mb.box((2 * WHW, 0.012, WALL_H), loc=(0, -0.014, WALL_H / 2), mat="PAINT_A", bevel=0.0)
    for i in range(7):
        xc = -0.42 + i * 0.14
        prism(mb, [(xc - 0.045, -0.02), (xc + 0.045, -0.02), (xc + 0.025, -0.05), (xc - 0.025, -0.05)], 0.0, WALL_H, "PAINT_A", "xy")
    for z in (0.15, WALL_H / 2, WALL_H - 0.15):
        mb.box((2 * WHW, 0.058, 0.07), loc=(0, 0.021, z), mat=WOOD, bevel=0.008)
    return mb.build_object(name)


def wall_half(name):
    """Bruestungswand: 3 Bretter (PAINT_A) und eine Abdeckleiste ueber die ganze Wanddicke (PAINT_B)."""
    mb = MeshBuilder(); h = S.wall_height(S.PARTS["wall_half"])
    rows(mb, -WHW, WHW, 0.0, h - 0.045)
    A.tongue(mb, -WHW, WHW, h - 0.045, h - 0.04)                                  # Schattenfuge unter der Abdeckleiste: dicht
    A.board(mb, (2 * WHW, WT, 0.04), loc=(0, 0, h - 0.02), mat="PAINT_B", bevel=0.012)
    return mb.build_object(name)


def _wall_window(name, ow, oh, sill):
    """Wand mit Fensteroeffnung: Bretter (PAINT_A) stossen an einen 6-cm-Rahmen (PAINT_B, steht 2 cm vor), aussen Fensterbank."""
    mb = MeshBuilder(); f = 0.06; top = sill + oh
    rows(mb, -WHW, WHW, 0.0, sill - f)
    rows(mb, -WHW, WHW, top + f, WALL_H)
    for sx in (-1, 1):
        x0, x1 = sorted((sx * (ow / 2 + f), sx * WHW))
        A.board(mb, (x1 - x0, PT, oh + 2 * f), loc=((x0 + x1) / 2, 0, (sill + top) / 2), mat="PAINT_A", bevel=0.012)
        A.board(mb, (f, PT + 0.04, oh), loc=(sx * (ow / 2 + f / 2), 0, (sill + top) / 2), mat="PAINT_B", bevel=0.012)
    for z in (sill - f / 2, top + f / 2):
        A.board(mb, (ow + 2 * f, PT + 0.04, f), loc=(0, 0, z), mat="PAINT_B", bevel=0.012)
    mb.box((ow + 0.2, 0.095, 0.035), loc=(0, -0.0725, sill - f - 0.0175), mat="PAINT_B", bevel=0.01)   # Fensterbank vor den Brettern
    return mb.build_object(name)


def wall_window_small(name):
    return _wall_window(name, *S.OPENINGS["window_small"])


def wall_window_large(name, damaged=False):
    """Wand mit grosser Oeffnung: das Turm-Modul SM_Bld_WallWindowLarge unveraendert (Fensterband der Kabine)."""
    assert S.OPENINGS["window_large"] == (0.9, 1.2, 0.95), "Turm-Modul hat 0.9 x 1.2 m, Bruestung 0.95 m"
    return A.wall_window_large(name, damaged=damaged)


def wall_door_frame(name):
    """Wand mit Tuerrahmen: Zarge (PAINT_B) um die Oeffnung, schmale Bretter seitlich und ein Sturzfeld darueber (PAINT_A)."""
    mb = MeshBuilder(); ow, oh, _ = S.OPENINGS["door"]; f = 0.05
    for sx in (-1, 1):
        A.board(mb, (f, PT + 0.04, oh), loc=(sx * (ow / 2 + f / 2), 0, oh / 2), mat="PAINT_B", bevel=0.012)
        x0, x1 = sorted((sx * (ow / 2 + f), sx * WHW))
        A.board(mb, (x1 - x0, PT, WALL_H), loc=((x0 + x1) / 2, 0, WALL_H / 2), mat="PAINT_A", bevel=0.012)
    A.board(mb, (ow + 2 * f, PT + 0.04, f), loc=(0, 0, oh + f / 2), mat="PAINT_B", bevel=0.012)
    rows(mb, -(ow / 2 + f), ow / 2 + f, oh + f + 0.012, WALL_H)
    A.tongue(mb, -(ow / 2 + f), ow / 2 + f, oh + f, oh + f + 0.012)               # Schattenfuge ueber der Zarge: dicht
    return mb.build_object(name)


def wall_panorama(name):
    """Panoramawand: schlanker Rahmen ueber die ganze Wanddicke (PAINT_B), niedriges Brettfeld (PAINT_A), darueber eine Scheibe."""
    mb = MeshBuilder(); f = 0.05; base = 0.3
    rows(mb, -WHW, WHW, 0.0, base - 0.012, target=0.3)
    A.tongue(mb, -WHW, WHW, base - 0.012, base)                                   # Schattenfuge unter dem Rahmen: dicht
    for sx in (-1, 1): A.board(mb, (f, WT, WALL_H - base), loc=(sx * (WHW - f / 2), 0, (WALL_H + base) / 2), mat="PAINT_B", bevel=0.012)
    for z in (base + f / 2, WALL_H - f / 2): A.board(mb, (2 * WHW - 2 * f, WT, f), loc=(0, 0, z), mat="PAINT_B", bevel=0.012)
    mb.box((2 * WHW - 2 * f, 0.008, WALL_H - base - 2 * f), loc=(0, 0, (WALL_H + base) / 2), mat="PAL_Glass", bevel=0.0)
    return mb.build_object(name)


# --- Einsaetze (Pivot = Kantenmitte unten der Wand; Fenster sitzen auf Bruestungshoehe) -------------------------------
def window_single(name):
    """Einfachfenster fuer die kleine Oeffnung: Fluegelrahmen mit einer senkrechten Sprosse (wie SM_Bld_WindowSingle)."""
    mb = MeshBuilder(); ow, oh, sill = S.OPENINGS["window_small"]
    sash(mb, -ow / 2, ow / 2, sill, sill + oh, f=0.04, nx=2, m=0.025)
    return mb.build_object(name)


def window_shutters(name):
    """Fensterladen (geschlossen) fuer die kleine Oeffnung: zwei Fluegel aus je 3 Brettchen (PAINT_A) mit Querleisten (PAINT_B)."""
    mb = MeshBuilder(); ow, oh, sill = S.OPENINGS["window_small"]; n = 3; g = 0.006
    for sx in (-1, 1):
        x0, x1 = sorted((sx * 0.003, sx * ow / 2)); sw = (x1 - x0 - g * (n - 1)) / n
        for i in range(n):
            A.board(mb, (sw, 0.024, oh), loc=(x0 + sw / 2 + i * (sw + g), -LEAF / 2 + 0.012, sill + oh / 2), mat="PAINT_A", bevel=0.006)
            if i: A.tongue_v(mb, x0 + i * (sw + g) - g, x0 + i * (sw + g), sill, sill + oh, y=-LEAF / 2 + 0.012, t=0.008)
        for z in (sill + 0.12, sill + oh - 0.12):
            mb.box((x1 - x0 - 0.02, LEAF - 0.024, 0.06), loc=((x0 + x1) / 2, LEAF / 2 - (LEAF - 0.024) / 2, z), mat="PAINT_B", bevel=0.005)
    A.tongue_v(mb, -0.003, 0.003, sill, sill + oh, y=-LEAF / 2 + 0.012, t=0.008)      # Stoss der beiden Fluegel: Schlagleiste, dicht
    return mb.build_object(name)


def window_round(name):
    """Bullauge fuer die kleine Oeffnung: Blechplatte (PAINT_A) mit rundem Ausschnitt, Ring (PAINT_B) ueber die volle
    Fluegeltiefe, Scheibe."""
    mb = MeshBuilder(); ow, oh, sill = S.OPENINGS["window_small"]; hx, hz = ow / 2, oh / 2; zc = sill + hz
    ro, ri = min(hx, hz) - 0.015, min(hx, hz) - 0.07
    ca = math.degrees(math.atan2(hz, hx)); mid = (ca + 90) / 2
    degs = [0, ca / 2, ca, mid, 90, 180 - mid, 180 - ca, 180 - ca / 2, 180, 180 + ca / 2, 180 + ca, 180 + mid, 270, 360 - mid, 360 - ca, 360 - ca / 2]
    def ring(r): return [(math.cos(math.radians(a)) * r, zc + math.sin(math.radians(a)) * r) for a in degs]
    def rect(a):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); t = min(hx / abs(c) if abs(c) > 1e-9 else 1e9, hz / abs(s) if abs(s) > 1e-9 else 1e9)
        return (c * t, zc + s * t)
    O, I = ring(ro), ring(ri); R = [rect(a) for a in degs]; n = len(degs)
    for k in range(n):
        k1 = (k + 1) % n
        prism(mb, [O[k], R[k], R[k1], O[k1]], -0.01, 0.01, "PAINT_A", "xz")
        prism(mb, [I[k], O[k], O[k1], I[k1]], -LEAF / 2, LEAF / 2, "PAINT_B", "xz")
    prism(mb, I, -0.003, 0.003, "PAL_Glass", "xz")
    return mb.build_object(name)


def window_cross(name, broken=False):
    """Sprossenfenster fuer die grosse Oeffnung (2 x 3 Felder, wie SM_Bld_WindowCross). broken: nur 2 von 6 Scheiben, dazu
    zwei Scherben, die noch im Kitt stecken."""
    mb = MeshBuilder(); ow, oh, sill = S.OPENINGS["window_large"]
    pw, ph = sash(mb, -ow / 2, ow / 2, sill, sill + oh, nx=2, nz=3, keep={(0, 0), (1, 2)} if broken else None)
    if broken:
        f, m = 0.035, 0.022
        x0 = m / 2; z0 = sill + f                                            # Feld (1, 0): Scherbe unten links
        prism(mb, [(x0, z0), (x0 + pw * 0.55, z0), (x0, z0 + ph * 0.5)], 0.009, 0.015, "PAL_Glass", "xz")
        x1 = -m / 2; z1 = sill + f + 2 * ph + m                              # Feld (0, 1): Scherbe oben rechts
        prism(mb, [(x1, z1), (x1 - pw * 0.4, z1), (x1, z1 - ph * 0.6)], 0.009, 0.015, "PAL_Glass", "xz")
    return mb.build_object(name)


def window_slide(name):
    """Schiebefenster fuer die grosse Oeffnung: zwei Fluegel hintereinander in einer Laufschiene, mittig ueberlappend."""
    mb = MeshBuilder(); ow, oh, sill = S.OPENINGS["window_large"]; tr = 0.015
    for z in (sill + tr / 2, sill + oh - tr / 2): A.board(mb, (ow, LEAF, tr), loc=(0, 0, z), mat="PAINT_B", bevel=0.005)
    sash(mb, -ow / 2, 0.02, sill + tr, sill + oh - tr, f=0.03, d=0.018, y=-0.01, glass_y=0.0)
    sash(mb, -0.02, ow / 2, sill + tr, sill + oh - tr, f=0.03, d=0.018, y=0.01, glass_y=0.0)
    return mb.build_object(name)


def _boards(name, fits, spec, length):
    """Vernagelte Bretter: liegen aussen auf dem Fensterrahmen (dessen Vorderkante bei y = -0.045), schraeg, mit Nagelkoepfen."""
    mb = MeshBuilder(); _, _, sill = S.OPENINGS[fits]; y = -0.045 - 0.001 - 0.0125
    for dz, ang, h in spec:
        rot = Matrix.Rotation(math.radians(ang), 3, "Y")
        mb.box((length, 0.025, h), loc=(0, y, sill + dz), mat="PAINT_A", bevel=0.008, rot=rot)
        for sx in (-1, 1):
            p = rot @ Vector((sx * (length / 2 - 0.035), 0, 0))
            mb.box((0.014, 0.004, 0.014), loc=(p.x, y - 0.0145, sill + dz + p.z), mat="PAL_MetalDark", bevel=0.0)
    return mb.build_object(name)


def window_boards_large(name):
    """Drei schraege Bretter vor der grossen Oeffnung (wie SM_Bld_WindowBoardsLarge, aber innerhalb der Zellbreite)."""
    return _boards(name, "window_large", ((0.25, 8, 0.2), (0.6, -6, 0.2), (0.95, 5, 0.2)), 0.97)


def window_boards_small(name):
    """Zwei schraege Bretter vor der kleinen Oeffnung."""
    ow, oh, _ = S.OPENINGS["window_small"]
    return _boards(name, "window_small", ((oh * 0.28, 7, 0.16), (oh * 0.72, -9, 0.16)), ow + 0.1)


def _door_open(ob):
    """Tuerblatt aus der Schliesslage (x +-B/2, y -Blatt..0) um die linke Kante 90 Grad nach +Y aufdrehen: so steht der
    Quader des Spiels (Tueren sind dort noch nicht bedienbar und stehen offen)."""
    ow = S.OPENINGS["door"][0]
    return moved(ob, Matrix.Translation((-ow / 2, 0, 0)) @ RZ90 @ Matrix.Translation((ow / 2, 0, 0)))


def _leaf_planks(mb, x0, x1, z0, z1, n, bb=0.006):
    """Tuerblatt-Feld: n senkrechte Bretter aussen (PAINT_A, 24 mm), innen zwei Querleisten und eine Strebe (PAINT_B, 16 mm)."""
    g = 0.006; pw = (x1 - x0 - g * (n - 1)) / n; h = z1 - z0; bt = LEAF - 0.024
    for i in range(n):
        mb.box((pw, 0.024, h), loc=(x0 + pw / 2 + i * (pw + g), -LEAF + 0.012, (z0 + z1) / 2), mat="PAINT_A", bevel=0.008)
        if i: A.tongue_v(mb, x0 + i * (pw + g) - g, x0 + i * (pw + g), z0, z1, y=-LEAF + 0.012, t=0.008)   # Nut und Feder: dicht
    off = min(0.28, h * 0.22)
    for z in (z0 + off, z1 - off):
        mb.box((x1 - x0 - 0.06, bt, 0.11), loc=((x0 + x1) / 2, -bt / 2, z), mat="PAINT_B", bevel=bb)
    mb.beam((x0 + 0.07, -bt / 2 - 0.002, z0 + off + 0.055), (x1 - 0.07, -bt / 2 - 0.002, z1 - off - 0.055), bt - 0.004, 0.09, mat="PAINT_B", bevel=bb)


def door_plank(name):
    """Brettertuer: 5 Bretter mit Z-Verstrebung innen, Riegel aus Eisen. Steht offen (siehe _door_open)."""
    mb = MeshBuilder(); ow, oh, _ = S.OPENINGS["door"]
    _leaf_planks(mb, -ow / 2, ow / 2, 0.0, oh, 5)
    mb.box((0.05, LEAF - 0.024, 0.14), loc=(ow / 2 - 0.045, -(LEAF - 0.024) / 2, oh * 0.5), mat="PAL_MetalDark", bevel=0.004)
    return _door_open(mb.build_object(name))


def door_dutch(name):
    """Stalltuer: zwei Blaetter uebereinander, das untere mit Abdeckbrett. Steht offen."""
    mb = MeshBuilder(); ow, oh, _ = S.OPENINGS["door"]; split = oh / 2
    _leaf_planks(mb, -ow / 2, ow / 2, 0.0, split - 0.03, 4, bb=0.0)
    mb.box((ow, LEAF, 0.03), loc=(0, -LEAF / 2, split - 0.015), mat="PAINT_B", bevel=0.008)
    _leaf_planks(mb, -ow / 2, ow / 2, split + 0.012, oh, 4, bb=0.0)
    for z in ((split - 0.03) / 2, (split + 0.012 + oh) / 2):
        mb.box((0.05, LEAF - 0.024, 0.1), loc=(ow / 2 - 0.045, -(LEAF - 0.024) / 2, z), mat="PAL_MetalDark", bevel=0.004)
    return _door_open(mb.build_object(name))


def door_glass(name):
    """Glastuer: Rahmen (PAINT_B), unten ein Brettfeld (PAINT_A), oben 2 x 2 Scheiben. Steht offen."""
    mb = MeshBuilder(); ow, oh, _ = S.OPENINGS["door"]; st = 0.09; y = -LEAF / 2; iw = ow - 2 * st
    for sx in (-1, 1): mb.box((st, LEAF, oh), loc=(sx * (ow / 2 - st / 2), y, oh / 2), mat="PAINT_B", bevel=0.008)
    for z0, z1 in ((0.0, 0.18), (0.85, 0.94), (oh - st, oh)): mb.box((iw, LEAF, z1 - z0), loc=(0, y, (z0 + z1) / 2), mat="PAINT_B", bevel=0.008)
    mb.box((iw, 0.02, 0.67), loc=(0, y, 0.515), mat="PAINT_A", bevel=0.0)
    m = 0.022; gh = oh - st - 0.94; pw = (iw - m) / 2; ph = (gh - m) / 2
    mb.box((m, 0.03, gh), loc=(0, y, 0.94 + gh / 2), mat="PAINT_B", bevel=0.004)
    for sx in (-1, 1):
        mb.box((pw, 0.03, m), loc=(sx * (pw / 2 + m / 2), y, 0.94 + gh / 2), mat="PAINT_B", bevel=0.004)
        for r in range(2):
            mb.box((pw, 0.006, ph), loc=(sx * (pw / 2 + m / 2), y, 0.94 + ph / 2 + r * (ph + m)), mat="PAL_Glass", bevel=0.0)
    return _door_open(mb.build_object(name))


# --- Treppe (Pivot Antritt Mitte, Lauf nach +Y, eine Ebene hoch) ------------------------------------------------------
def stair_straight(name, broken=False, missing=(3, 6, 7), tilted=(8,)):
    """Gerade Treppe: Steigung level_height_m auf footprint[1] Zellen Lauf, 12 Steigungen (11 Tritte, der zwoelfte ist der
    obere Boden), Breite stair_width_m ueber die Wangen. Wangen unten und oben lotrecht bzw. waagrecht geschnitten: steht
    satt auf dem Boden und endet buendig am oberen Boden. Handlauf beidseitig auf den Wangen. Farbe wie die Turmtreppe
    (verwittertes Holz, kein Anmal-Slot). broken: Tritte fehlen, einer haengt schief, ein Handlauf fehlt (wie
    SM_Bld_StairFlightBroken)."""
    mb = MeshBuilder(); run = S.stair_run(S.PARTS["stair_straight"]); rise = S.LEVEL_H; w = S.STAIR_W
    n = 12; du, dz = run / n, rise / n; k = rise / run; sw = 0.05
    for sy in (-1, 1):                                                         # Wangen: Band z = k*u - 0.10 .. k*u + 0.30
        poly = [(0, 0), (0.10 / k, 0), (run, rise - 0.10), (run, rise), (run - 0.30 / k, rise), (0, 0.30)]
        y0, y1 = sorted((sy * (w / 2 - sw), sy * w / 2))
        prism(mb, poly, y0, y1, WOOD, "xz")
    for i in range(1, n):                                                      # Tritt i: Oberkante i*dz, von (i-1)*du bis i*du
        if broken and i in missing: continue
        rot = Matrix.Rotation(math.radians(-22), 3, "X") if broken and i in tilted else None
        u0 = max(0.0, (i - 1) * du - 0.02)                                     # 2 cm Trittkante ueber dem Tritt darunter
        mb.box((i * du - u0, w - 2 * sw - 0.004, 0.04), loc=((i * du + u0) / 2, 0, i * dz - 0.02 - (0.08 if rot else 0)), mat=WOOD, bevel=0.01, rot=rot)
    for sy in (-1, 1):
        if broken and sy == 1: continue
        y = sy * (w / 2 - sw / 2)
        for u in (0.15, run / 2, run - 0.15):
            mb.box((0.04, 0.04, 0.9), loc=(u, y, k * u + 0.25 + 0.45), mat=WOOD, bevel=0.0)
        mb.beam((0.045, y, k * 0.045 + 1.15), (run - 0.045, y, k * (run - 0.045) + 1.15), 0.05, 0.05, mat=WOOD, bevel=0.008)
    return moved(mb.build_object(name), RZ90)


# --- Gelaender (Pivot Kantenmitte unten, 1 m hoch, Pfosten am -X-Ende auf dem Eckpunkt) -------------------------------
def railing_wood(name):
    """Staketengelaender wie SM_Bld_RailingWood, auf 1.0 m Hoehe gebracht (Modul: 1.05 m): Pfosten und Handlauf PAINT_B,
    6 Staketen PAINT_A."""
    mb = MeshBuilder(); h = RAIL_H
    mb.box((0.09, 0.09, h), loc=(-CELL / 2, 0, h / 2), mat="PAINT_B", bevel=0.012)
    mb.box((0.91, 0.1, 0.05), loc=(0.0, 0, h - 0.05), mat="PAINT_B", bevel=0.012)
    mb.box((0.91, 0.06, 0.05), loc=(0.0, 0, 0.12), mat="PAINT_B", bevel=0.01)
    for i in range(6):
        mb.box((0.035, 0.035, h - 0.22), loc=(-0.375 + i * 0.15, 0, 0.145 + (h - 0.22) / 2), mat="PAINT_A", bevel=0.006)
    return mb.build_object(name)


# Lage des haengenden Gelaenders der Ruine im eigenen Koordinatensystem: 0.35 m abgesackt und 25 Grad in der Gelaenderebene
# verdreht (das +X-Ende ist abgerissen und haengt). So sitzen RailHang1 und RailHang3 der Ruine; RailHang14 ist dort
# spiegelbildlich verdreht, RailHang27 nach innen gekippt: diese zwei weichen im aufgeteilten Turm sichtbar ab.
RAIL_HANG = Matrix.Translation((0, 0, -0.35)) @ Matrix.Rotation(math.radians(25), 4, "Y")


def railing_wood_broken(name):
    """Abgerissenes Gelaender: haengt 0.35 m tiefer und 25 Grad schief an der Balkonkante (Ruine)."""
    return moved(railing_wood(name), RAIL_HANG)


def railing_rope(name):
    """Seilgelaender: Holzpfosten, zwei durchhaengende Seile zum naechsten Pfosten, am Pfosten umwickelt."""
    mb = MeshBuilder(); h = RAIL_H
    mb.box((0.08, 0.08, h), loc=(-CELL / 2, 0, h / 2), mat="PAINT_A", bevel=0.012)
    for z, sag in ((h - 0.1, 0.05), (h * 0.5, 0.07)):
        mb.box((0.096, 0.096, 0.035), loc=(-CELL / 2, 0, z), mat="PAL_Rope", bevel=0.006)
        n = 6; pts = []
        for i in range(n + 1):
            t = i / n; pts.append(Vector((-0.452 + t * 0.912, 0, z - sag * 4 * t * (1 - t))))
        for a, b in zip(pts[:-1], pts[1:]): mb.beam(a, b, 0.022, 0.022, mat="PAL_Rope", bevel=0.0)
    return mb.build_object(name)


def railing_lattice(name):
    """Gittergelaender: Pfosten und Holme (PAINT_B), dazwischen zwei Lagen schraeger Latten (PAINT_A) als Rautengitter."""
    mb = MeshBuilder(); h = RAIL_H; x0, x1, z0, z1 = -0.455, 0.437, 0.145, h - 0.075
    mb.box((0.03, 0.05, z1 - z0), loc=(0.44, 0, (z0 + z1) / 2), mat="PAINT_B", bevel=0.006)      # Endleiste: fasst die Lattenenden am +X-Ende
    mb.box((0.09, 0.09, h), loc=(-CELL / 2, 0, h / 2), mat="PAINT_B", bevel=0.012)
    mb.box((0.91, 0.07, 0.05), loc=(0.0, 0, h - 0.05), mat="PAINT_B", bevel=0.012)
    mb.box((0.91, 0.06, 0.05), loc=(0.0, 0, 0.12), mat="PAINT_B", bevel=0.01)
    for s, y in ((1, -0.006), (-1, 0.006)):                                    # Latten z = s*x + c, auf das Feld zugeschnitten
        c = -1.6
        while c < 1.6:
            c += 0.2; pts = []
            for x in (x0, x1):
                z = s * x + c
                if z0 <= z <= z1: pts.append((x, z))
            for z in (z0, z1):
                x = (z - c) / s
                if x0 < x < x1: pts.append((x, z))
            if len(pts) < 2: continue
            a, b = min(pts), max(pts)
            if math.hypot(b[0] - a[0], b[1] - a[1]) < 0.12: continue
            mb.beam((a[0], y, a[1]), (b[0], y, b[1]), 0.012, 0.03, mat="PAINT_A", bevel=0.0)
    return mb.build_object(name)


def railing_metal(name):
    """Metallgelaender: Vierkantpfosten mit Fussplatte, Handlauf aus Rohr und zwei Flachstahl-Holme (PAINT_A)."""
    mb = MeshBuilder(); h = RAIL_H
    mb.box((0.09, 0.09, 0.012), loc=(-CELL / 2, 0, 0.006), mat="PAL_MetalDark", bevel=0.0)
    mb.box((0.04, 0.04, h - 0.012), loc=(-CELL / 2, 0, 0.012 + (h - 0.012) / 2), mat="PAL_MetalDark", bevel=0.005)
    mb.box((0.96, 0.04, 0.04), loc=(0.0, 0, h - 0.07), mat="PAINT_A", bevel=0.008)
    for z in (h * 0.62, h * 0.3): mb.box((0.96, 0.012, 0.035), loc=(0.0, 0, z), mat="PAINT_A", bevel=0.0)
    mb.box((0.012, 0.012, h * 0.62 - h * 0.3), loc=(0.0, 0, h * 0.46), mat="PAL_MetalDark", bevel=0.0)    # Mittelstab haelt die Holme
    return mb.build_object(name)


# --- Verzeichnis -----------------------------------------------------------------------------------------------------
PARTS = {
    "floor_planks": floor_planks, "floor_logs": floor_logs, "floor_grate": floor_grate, "floor_parquet": floor_parquet, "floor_stone": floor_stone,
    "wall_planks": wall_planks, "wall_logs": wall_logs, "wall_shingles": wall_shingles, "wall_metal": wall_metal, "wall_half": wall_half,
    "wall_window_small": wall_window_small, "wall_window_large": wall_window_large, "wall_door_frame": wall_door_frame, "wall_panorama": wall_panorama,
    "door_plank": door_plank, "door_dutch": door_dutch, "door_glass": door_glass,
    "window_shutters": window_shutters, "window_single": window_single, "window_round": window_round, "window_cross": window_cross,
    "window_slide": window_slide, "window_boards_small": window_boards_small, "window_boards_large": window_boards_large,
    "stair_straight": stair_straight,
    "railing_wood": railing_wood, "railing_rope": railing_rope, "railing_lattice": railing_lattice, "railing_metal": railing_metal,
}
# Zustands-Varianten (Ruine): (Id, Zustand) -> Funktion
VARIANTS = {
    ("stair_straight", "Broken"): lambda n: stair_straight(n, broken=True),
    ("wall_window_large", "Broken"): lambda n: wall_window_large(n, damaged=True),
    ("window_cross", "Broken"): lambda n: window_cross(n, broken=True),
    ("window_cross", "Boarded"): window_boards_large,
    ("railing_wood", "Broken"): railing_wood_broken,
}


def model_name(pid, state=""):
    return f"SM_Build_{pid}" + (f"_{state}" if state else "")
