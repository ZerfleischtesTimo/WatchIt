"""Stellvertreter-Objekte nur fuer HUD-Icons (tools/blender/render_icons.py): schlichte, erkennbare Formen fuer Moebel,
Bauteile und Geraete, die noch kein eigenes Modell haben. Kantig, flach schattiert, nur PAL_-Farben (data/palette.json).
Diese Objekte werden NICHT exportiert und sind keine Spielmodelle (keine Tri-Budgets, keine Pivot-Regeln).
Konvention: Meter, Z-up, Front -Y, Objekt um x=0 zentriert; die Kamera schaut von vorne rechts oben.
Eintrag in icon_map.json: "proxy": {"<id>": "<bauer>"} oder {"<id>": ["<bauer>", <argument>, ...]}."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder

def rot(axis, deg): return Matrix.Rotation(math.radians(deg), 3, axis)

class Kit:
    """Duenne Huelle um MeshBuilder: kurze Aufrufe, Material ohne PAL_-Vorsatz."""
    def __init__(self): self.mb = MeshBuilder()
    def b(self, size, loc, mat="WoodFresh", r=None):
        self.mb.box(size, loc=loc, mat="PAL_" + mat, bevel=0.008, rot=r)
    def c(self, r, d, loc, mat="MetalGrey", axis="z", r2=None, segs=10):
        """Zylinder/Kegelstumpf, Grundflaeche bei loc, Laenge d entlang +axis."""
        m = {"z": None, "x": rot("Y", 90), "y": rot("X", -90)}[axis]
        self.mb.cone(r, r if r2 is None else r2, d, loc=loc, mat="PAL_" + mat, segs=segs, flat=True, rot=m)
    def beam(self, p0, p1, w, mat="WoodWeathered", h=None):
        self.mb.beam(p0, p1, w, h or w, mat="PAL_" + mat, bevel=0.008)
    def tilted(self, axis, deg, centre):
        """Liefert place(size, local, mat): Boxen auf einer geneigten Ebene; local zaehlt in der Ebene ab centre."""
        r = rot(axis, deg); c = Vector(centre)
        return lambda size, local, mat: self.b(size, c + r @ Vector(local), mat, r)
    def lump(self, r, loc, mat="Leaf", scale=(1, 1, 1), seed=7):
        self.mb.lump(r, scale=scale, loc=loc, mat="PAL_" + mat, rng=random.Random(seed))

# ---------------------------------------------------------------- Flaechen (Wand in der XZ-Ebene)

def fill(k, x0, x1, z0, z1, style, y=0.0, t=0.12):
    """Fuellt ein Rechteck der Wandebene im Stil planks | logs | shingles | metal | glass."""
    w, h, cx, cz = x1 - x0, z1 - z0, (x0 + x1) / 2, (z0 + z1) / 2
    if w <= 0.01 or h <= 0.01: return
    if style == "planks":
        n = max(1, round(w / 0.3)); bw = w / n
        for i in range(n):
            k.b((bw - 0.025, t, h), (x0 + bw * (i + 0.5), y, cz), "WoodFresh" if i % 2 == 0 else "Dirt")
    elif style == "logs":
        n = max(1, round(h / 0.3)); r = h / n / 2
        for i in range(n):
            k.c(r, w, (x0, y, z0 + r * (2 * i + 1)), "WoodWeathered" if i % 2 == 0 else "WoodDark", axis="x", segs=8)
    elif style == "shingles":
        n = max(1, round(h / 0.3)); rh = h / n
        for i in range(n):
            k.b((w, t * 0.7, rh + 0.04), (cx, y - 0.02, z0 + rh * (i + 0.5)), "Bark" if i % 2 == 0 else "WoodDark", rot("X", -10))
    elif style == "metal":
        k.b((w, t * 0.5, h), (cx, y, cz), "MetalGrey")
        n = max(1, round(w / 0.25)); bw = w / n
        for i in range(n):
            k.b((0.06, t, h), (x0 + bw * (i + 0.5), y, cz), "MetalDark")
    elif style == "glass":
        k.b((w, t * 0.3, h), (cx, y, cz), "Glass")

def wall(k, style="planks", hole=None, height=2.0):
    """Wandstueck 2 m breit; hole=(x0,x1,z0,z1) laesst eine Oeffnung frei und rahmt sie."""
    W = 1.0
    if hole is None:
        fill(k, -W, W, 0, height, style)
    else:
        hx0, hx1, hz0, hz1 = hole
        fill(k, -W, hx0, 0, height, style); fill(k, hx1, W, 0, height, style)
        fill(k, hx0, hx1, 0, hz0, style); fill(k, hx0, hx1, hz1, height, style)
        f = 0.08                                                                # Rahmen der Oeffnung
        for x in (hx0, hx1): k.b((f, 0.18, hz1 - hz0 + f), (x, 0, (hz0 + hz1) / 2), "WoodDark")
        for z in (hz0, hz1):
            if z > 0.01: k.b((hx1 - hx0 + f, 0.18, f), ((hx0 + hx1) / 2, 0, z), "WoodDark")
    k.b((2 * W + 0.1, 0.2, 0.1), (0, 0, 0.05), "WoodDark"); k.b((2 * W + 0.1, 0.2, 0.1), (0, 0, height - 0.05), "WoodDark")

def wall_panorama(k):
    fill(k, -1, 1, 0, 0.5, "planks"); fill(k, -0.95, 0.95, 0.5, 1.9, "glass")
    for x in (-1, -0.33, 0.33, 1): k.b((0.09, 0.16, 1.5), (x, 0, 1.25), "WoodDark")
    for z in (0.5, 1.95): k.b((2.1, 0.18, 0.1), (0, 0, z), "WoodDark")

def floor(k, style="planks"):
    S = 1.0
    if style == "planks":
        for i in range(6): k.b((0.31, 2 * S, 0.1), (-S + 0.333 * (i + 0.5), 0, 0.05), "WoodFresh" if i % 2 == 0 else "Dirt")
    elif style == "logs":
        for i in range(7): k.c(0.14, 2 * S, (-S + 0.286 * (i + 0.5), -S, 0.14), "WoodWeathered" if i % 2 == 0 else "WoodDark", axis="y", segs=8)
    elif style == "grate":
        for i in range(6): k.b((0.1, 2 * S, 0.1), (-S + 0.05 + i * 0.38, 0, 0.05), "MetalGrey")
        for i in range(6): k.b((2 * S, 0.1, 0.07), (0, -S + 0.05 + i * 0.38, 0.045), "MetalDark")
    elif style == "parquet":
        k.b((2 * S, 2 * S, 0.06), (0, 0, 0.03), "WoodDark")
        for i in range(4):
            for j in range(4):
                horiz = (i + j) % 2 == 0
                k.b((0.46, 0.2, 0.05) if horiz else (0.2, 0.46, 0.05), (-0.75 + i * 0.5, -0.75 + j * 0.5, 0.08), "WoodFresh" if horiz else "Brass")
                k.b((0.46, 0.2, 0.05) if horiz else (0.2, 0.46, 0.05),
                    (-0.75 + i * 0.5 + (0 if horiz else 0.24), -0.75 + j * 0.5 + (0.24 if horiz else 0), 0.08), "WoodFresh" if horiz else "Brass")
    elif style == "stone":
        k.b((2 * S, 2 * S, 0.06), (0, 0, 0.03), "RockDark")
        cuts = [(-1, -0.2, -1, 0.1), (-0.2, 1, -1, -0.3), (-1, 0.3, 0.1, 1), (0.3, 1, -0.3, 0.45), (0.3, 1, 0.45, 1), (-0.2, 0.3, -0.3, 0.1)]
        for i, (x0, x1, y0, y1) in enumerate(cuts):
            k.b((x1 - x0 - 0.06, y1 - y0 - 0.06, 0.1), ((x0 + x1) / 2, (y0 + y1) / 2, 0.08), "Rock" if i % 2 == 0 else "Ash")

# ---------------------------------------------------------------- Tueren und Fenster

def frame(k, x0, x1, z0, z1, mat="WoodDark", f=0.1, d=0.16):
    for x in (x0, x1): k.b((f, d, z1 - z0 + f), (x, 0, (z0 + z1) / 2), mat)
    for z in (z0, z1): k.b((x1 - x0 + f, d, f), ((x0 + x1) / 2, 0, z), mat)

def door(k, kind="plank"):
    frame(k, -0.55, 0.55, 0, 2.0)
    if kind == "plank":
        fill(k, -0.5, 0.5, 0.05, 1.95, "planks", t=0.08)
        for z in (0.4, 1.6): k.b((0.95, 0.04, 0.12), (0, -0.06, z), "WoodDark")
        k.beam((-0.42, -0.06, 0.46), (0.42, -0.06, 1.54), 0.04, "WoodDark", 0.12)
    elif kind == "dutch":
        fill(k, -0.5, 0.5, 0.05, 0.95, "planks", t=0.08)
        k.b((0.95, 0.04, 0.12), (0, -0.06, 0.8), "WoodDark"); k.b((1.0, 0.12, 0.06), (0, -0.02, 0.98), "WoodDark")
        r = rot("Z", -50); hinge = Vector((-0.5, -0.04, 1.5))                   # obere Haelfte steht offen
        for i in range(3): k.b((0.31, 0.08, 0.9), hinge + r @ Vector((0.17 + i * 0.33, 0, 0)), "WoodFresh" if i % 2 == 0 else "Dirt", r)
        k.b((0.95, 0.04, 0.12), hinge + r @ Vector((0.5, -0.06, 0.25)), "WoodDark", r)
    elif kind == "glass":
        fill(k, -0.45, 0.45, 0.75, 1.9, "glass"); fill(k, -0.5, 0.5, 0.05, 0.7, "planks", t=0.08)
        frame(k, -0.45, 0.45, 0.75, 1.9, "WoodFresh", 0.09, 0.1); k.b((0.07, 0.1, 1.15), (0, 0, 1.32), "WoodFresh")
    k.c(0.06, 0.1, (0.36, -0.14, 1.0), "Brass", axis="y", segs=8)

def door_trap(k):
    for i in range(5): k.b((0.39, 2.0, 0.08), (-0.8 + i * 0.4, 0, 0.04), "WoodWeathered" if i % 2 == 0 else "WoodDark")
    k.b((1.1, 1.1, 0.06), (0, -0.1, 0.02), "WoodCharred")
    r = rot("X", 38)
    for i in range(3): k.b((0.36, 1.1, 0.08), (-0.37 + i * 0.37, 0.02, 0.4), "WoodFresh" if i % 2 == 0 else "Dirt", r)
    k.b((1.1, 0.12, 0.05), (0, -0.25, 0.27), "WoodDark", r)
    k.c(0.09, 0.05, (0, -0.42, 0.14), "Brass", segs=8)

def window(k, kind="single"):
    x, z0, z1 = 0.75, 0.0, 1.5
    if kind == "round":
        k.c(0.8, 0.14, (0, -0.07, 0.8), "WoodDark", axis="y", segs=14); k.c(0.62, 0.18, (0, -0.09, 0.8), "Glass", axis="y", segs=14)
        k.b((1.3, 0.2, 0.06), (0, 0, 0.8), "WoodDark"); k.b((0.06, 0.2, 1.3), (0, 0, 0.8), "WoodDark")
        return
    frame(k, -x, x, z0, z1, "WoodFresh", 0.12, 0.18)
    if kind in ("boards_small", "boards_large"):
        k.b((2 * x, 0.04, z1), (0, 0.04, z1 / 2), "WoodCharred")
        n = 3 if kind == "boards_small" else 4
        for i in range(n):
            k.b((2 * x + 0.3, 0.06, 0.24), (0, -0.1, 0.22 + i * (1.1 / (n - 1))), "WoodWeathered" if i % 2 == 0 else "Dirt", rot("Y", (-8, 6, -4, 9)[i]))
        return
    if kind == "slide":
        fill(k, -x, 0.1, z0, z1, "glass", y=0.03); fill(k, -0.25, x - 0.25, z0, z1, "glass", y=-0.08)
        frame(k, -0.25, x - 0.3, 0.06, z1 - 0.06, "WoodDark", 0.07, 0.06 + 0.16)
        k.b((0.07, 0.1, z1), (0.1, 0.04, z1 / 2), "WoodDark")
        return
    fill(k, -x, x, z0, z1, "glass")
    if kind == "cross":
        k.b((0.07, 0.12, z1), (0, 0, z1 / 2), "WoodFresh"); k.b((2 * x, 0.12, 0.07), (0, 0, z1 / 2), "WoodFresh")
    if kind == "shutters":
        for s in (-1, 1):
            cx = s * (x + 0.42)
            k.b((0.72, 0.06, z1), (cx, -0.06, z1 / 2), "PinNeedle")
            for i in range(5): k.b((0.56, 0.05, 0.12), (cx, -0.1, 0.2 + i * 0.28), "PinNeedleLite", rot("X", 25))

# ---------------------------------------------------------------- Treppen und Gelaender

def flight(k, x0, y, z0, n, dx=0.3, dz=0.28, w=1.2, direction=1):
    """Lauf entlang x: dicke Tritte in zwei Toenen, Wangen darunter (sonst verdeckt die vordere Wange die Stufen)."""
    for i in range(n):
        k.b((dx + 0.05, w, 0.1), (x0 + direction * dx * (i + 0.5), y, z0 + dz * (i + 1)), "WoodFresh" if i % 2 == 0 else "Rope")
    for s in (-1, 1):
        k.beam((x0, y + s * (w / 2 - 0.12), z0 - 0.02), (x0 + direction * dx * n, y + s * (w / 2 - 0.12), z0 + dz * n - 0.02), 0.09, "WoodDark", 0.16)

def stair(k, kind="straight"):
    if kind == "straight":
        flight(k, -0.9, 0, 0, 6)
    elif kind == "ladder":
        t = rot("Y", 14)
        for s in (-1, 1): k.b((0.12, 0.1, 2.0), (0, s * 0.45, 1.0), "WoodDark", t)
        for i in range(5):
            z = 0.25 + i * 0.37
            k.b((0.08, 0.9, 0.1), (math.tan(math.radians(14)) * (z - 1.0), 0, z), "WoodFresh")
    elif kind == "switch":
        flight(k, -0.9, -0.5, 0, 4, 0.3, 0.25, 0.9); k.b((0.95, 1.95, 0.1), (0.75, 0, 1.0), "Dirt")
        flight(k, 0.3, 0.5, 1.0, 4, 0.3, 0.25, 0.9, direction=-1)
        for x, y in ((1.15, -0.9), (1.15, 0.9), (0.35, -0.9)): k.b((0.1, 0.1, 0.95), (x, y, 0.475), "WoodDark")
    elif kind == "spiral":
        k.c(0.09, 2.5, (0, 0, 0), "MetalDark", segs=8)
        for i in range(11):
            a = i * 32 - 150
            k.b((0.85, 0.3, 0.06), (math.cos(math.radians(a)) * 0.45, math.sin(math.radians(a)) * 0.45, 0.2 + i * 0.2),
                "WoodFresh" if i % 2 == 0 else "Dirt", rot("Z", a))

def railing(k, kind="wood"):
    post = "MetalDark" if kind in ("metal", "lattice") else "WoodDark"
    for x in (-1, 0, 1) if kind != "lattice" else (-1, 1): k.b((0.1, 0.1, 1.1), (x, 0, 0.55), post)
    if kind == "wood":
        k.b((2.15, 0.14, 0.08), (0, 0, 1.12), "WoodFresh"); k.b((2.0, 0.06, 0.1), (0, 0, 0.6), "WoodFresh"); k.b((2.0, 0.06, 0.1), (0, 0, 0.2), "WoodFresh")
    elif kind == "rope":
        for z in (1.0, 0.55):
            for s in (-1, 1):
                k.beam((s * 1.0, 0, z), (s * 0.5, 0, z - 0.13), 0.06, "Rope"); k.beam((s * 0.5, 0, z - 0.13), (0, 0, z), 0.06, "Rope")
    elif kind == "lattice":
        k.b((2.1, 0.08, 0.08), (0, 0, 1.1), "MetalDark"); k.b((2.1, 0.08, 0.08), (0, 0, 0.08), "MetalDark")
        for i in range(4):
            x0 = -1 + i * 0.5
            k.beam((x0, 0, 0.1), (x0 + 0.5, 0, 1.08), 0.045, "MetalGrey"); k.beam((x0 + 0.5, 0, 0.1), (x0, 0, 1.08), 0.045, "MetalGrey")
    elif kind == "metal":
        for z in (1.1, 0.75, 0.4): k.c(0.035, 2.1, (-1.05, 0, z), "MetalGrey", axis="x", segs=6)

# ---------------------------------------------------------------- Daecher

def roof(k, kind="pyramid"):
    if kind == "pyramid":
        k.b((2.0, 2.0, 0.14), (0, 0, 0.07), "WoodFresh")
        k.mb.cone(1.6, 0.0, 1.4, loc=(0, 0, 0.14), mat="PAL_Bark", segs=4, flat=True, rot=rot("Z", 45))
        k.mb.cone(0.5, 0.0, 0.46, loc=(0, 0, 1.12), mat="PAL_MetalRust", segs=4, flat=True, rot=rot("Z", 45))
    elif kind == "gable":
        k.b((1.9, 1.9, 0.12), (0, 0, 0.06), "WoodDark")
        for s in (-1, 1):
            for i in range(3):
                k.b((1.3, 0.72, 0.07), (s * 0.5, -0.72 + i * 0.72, 0.55), "Bark" if i % 2 == 0 else "WoodDark", rot("Y", s * 38))
        k.b((0.12, 2.3, 0.1), (0, 0, 0.98), "MetalRust")
        for y in (-0.95, 0.95):                                                 # Giebeldreieck aus Brettern
            for i, wd in enumerate((1.5, 1.0, 0.5)): k.b((wd, 0.08, 0.25), (0, y, 0.25 + i * 0.25), "WoodFresh" if i % 2 == 0 else "Dirt")
    elif kind == "corrugated":
        r = rot("X", 14)
        k.b((2.2, 2.2, 0.05), (0, 0, 0.5), "MetalGrey", r)
        for i in range(8): k.b((0.09, 2.2, 0.09), (-0.96 + i * 0.275, 0, 0.52), "MetalDark", r)
        for x in (-0.9, 0.9): k.b((0.1, 0.1, 0.75), (x, 0.9, 0.36), "WoodDark"); k.b((0.1, 0.1, 0.3), (x, -0.9, 0.15), "WoodDark")
    elif kind == "deck":
        floor(k, "planks")
        for x, y in ((-1, -1), (1, -1), (-1, 1), (1, 1)): k.b((0.09, 0.09, 0.8), (x * 0.96, y * 0.96, 0.5), "WoodDark")
        for s in (-1, 1):
            k.b((2.0, 0.07, 0.07), (0, s * 0.96, 0.86), "WoodFresh"); k.b((0.07, 2.0, 0.07), (s * 0.96, 0, 0.86), "WoodFresh")
    elif kind == "cell":
        fill(k, -1, 1, 0, 1.3, "planks", y=0.9)
        r = rot("X", 16)
        for i in range(4): k.b((0.5, 1.5, 0.07), (-0.75 + i * 0.5, 0.15, 0.98), "Bark" if i % 2 == 0 else "WoodDark", r)
        for x in (-0.85, 0.85): k.beam((x, 0.82, 0.25), (x, -0.4, 0.78), 0.08, "WoodDark")
    elif kind == "patch":
        put = k.tilted("X", 24, (0, 0, 0.5))
        for i in range(4): put((0.5, 2.0, 0.08), (-0.75 + i * 0.5, 0, 0), "Bark" if i % 2 == 0 else "WoodDark")
        put((1.1, 1.0, 0.06), (0.05, -0.1, 0.06), "MetalGrey")
        for x in (-0.38, 0.48):
            for y in (-0.48, 0.28): put((0.13, 0.13, 0.06), (x, y, 0.11), "Brass")

# ---------------------------------------------------------------- Turmkern

def core(k, kind):
    if kind == "brace":
        for x in (-0.8, 0.8): k.b((0.2, 0.2, 2.4), (x, 0, 1.2), "WoodWeathered")
        k.beam((-0.8, -0.04, 0.3), (0.8, -0.04, 2.1), 0.14, "WoodFresh"); k.beam((0.8, 0.04, 0.3), (-0.8, 0.04, 2.1), 0.14, "WoodFresh")
        k.b((0.16, 0.2, 0.16), (0, 0, 1.2), "MetalDark")
    elif kind == "beam":
        for y in (-0.6, 0.6): k.b((2.4, 0.2, 0.24), (0, y, 0.12), "WoodWeathered")
        for i in range(5): k.b((0.14, 1.6, 0.12), (-1.0 + i * 0.5, 0, 0.3), "WoodFresh")
    elif kind == "post":
        k.b((0.8, 0.8, 0.2), (0, 0, 0.1), "Rock"); k.b((0.36, 0.36, 1.5), (0, 0, 0.95), "WoodWeathered")
        k.b((1.5, 0.3, 0.26), (0, 0, 1.8), "WoodDark")
        for s in (-1, 1): k.beam((s * 0.65, 0, 1.7), (0, 0, 1.0), 0.14, "WoodFresh")
    elif kind == "roof_frame":
        for x, y in ((-1, -1), (1, -1), (-1, 1), (1, 1)): k.beam((x, y, 0.06), (0, 0, 1.2), 0.11, "WoodFresh")
        for s in (-1, 1):
            k.b((2.1, 0.13, 0.13), (0, s, 0.065), "WoodDark"); k.b((0.13, 2.1, 0.13), (s, 0, 0.065), "WoodDark")
        k.b((0.18, 0.18, 0.3), (0, 0, 1.2), "WoodDark")
    elif kind == "mast":
        k.c(0.4, 0.14, (0, 0, 0), "MetalDark", segs=8); k.c(0.08, 2.0, (0, 0, 0.1), "MetalGrey", segs=6)
        for z, w in ((1.1, 1.5), (1.5, 1.1), (1.9, 0.7)): k.b((w, 0.09, 0.09), (0, 0, z), "CrateStencil")
        k.b((0.18, 0.18, 0.2), (0, 0, 2.1), "SignalRed")
        for s in (-1, 1): k.beam((s * 0.9, 0, 0.05), (0, 0, 1.0), 0.05, "MetalDark")

# ---------------------------------------------------------------- Technik am Turm

def util(k, kind):
    if kind == "pulley":
        k.b((0.16, 0.16, 2.0), (-0.7, 0, 1.0), "WoodWeathered"); k.b((1.6, 0.14, 0.14), (0, 0, 1.95), "WoodWeathered")
        k.beam((-0.65, 0, 1.2), (0.1, 0, 1.9), 0.1, "WoodDark")
        k.c(0.2, 0.1, (0.6, -0.05, 1.68), "MetalDark", axis="y", segs=10)
        k.c(0.025, 1.0, (0.6, 0, 0.68), "Rope", segs=5)
        k.c(0.24, 0.42, (0.6, 0, 0.22), "MetalGrey", r2=0.3, segs=8)
    elif kind == "rod":
        k.mb.cone(1.1, 0.0, 0.6, loc=(0, 0, 0), mat="PAL_Bark", segs=4, flat=True, rot=rot("Z", 45))
        k.c(0.07, 1.5, (0, 0, 0.4), "MetalGrey", segs=6); k.c(0.16, 0.5, (0, 0, 1.9), "Brass", r2=0.0, segs=6)
        k.lump(0.2, (0, 0, 1.8), "Brass")
        k.beam((0.05, -0.05, 0.6), (0.75, -0.75, 0.02), 0.07, "MetalRust")
    elif kind == "bell":
        k.b((0.14, 0.14, 1.7), (-0.6, 0, 0.85), "WoodWeathered"); k.b((1.3, 0.12, 0.12), (-0.02, 0, 1.64), "WoodWeathered")
        k.beam((-0.55, 0, 1.1), (0.0, 0, 1.58), 0.09, "WoodDark")
        k.c(0.46, 0.55, (0.3, 0, 0.9), "Brass", r2=0.2, segs=10); k.c(0.2, 0.12, (0.3, 0, 1.45), "Brass", r2=0.08, segs=8)
        k.lump(0.11, (0.3, 0, 0.85), "MetalDark"); k.c(0.02, 0.5, (0.3, 0, 0.35), "Rope", segs=5)
    elif kind == "solar_mount":
        solar(k)
    elif kind == "flower_box":
        k.b((2.0, 0.6, 0.5), (0, 0, 0.25), "WoodFresh"); k.b((2.1, 0.7, 0.08), (0, 0, 0.5), "WoodDark"); k.b((1.9, 0.5, 0.06), (0, 0, 0.55), "Dirt")
        for i, (x, m) in enumerate(((-0.75, "FlowerYellow"), (-0.3, "SignalRed"), (0.15, "FlowerWhite"), (0.6, "FlowerViolet"))):
            k.lump(0.2, (x, 0.05, 0.72), "Leaf", seed=i); k.lump(0.14, (x + 0.05, -0.08, 0.98), m, seed=i + 5)
    elif kind == "balcony":
        floor(k, "planks")
        for x in (-1, 0, 1): k.b((0.09, 0.09, 1.0), (x * 0.96, -0.96, 0.55), "WoodDark")
        for y in (0, 1):
            for x in (-1, 1): k.b((0.09, 0.09, 1.0), (x * 0.96, y * 0.96, 0.55), "WoodDark")
        k.b((2.0, 0.08, 0.08), (0, -0.96, 1.05), "WoodFresh"); k.b((2.0, 0.06, 0.08), (0, -0.96, 0.55), "WoodFresh")
        for s in (-1, 1): k.b((0.08, 2.0, 0.08), (s * 0.96, 0, 1.05), "WoodFresh"); k.b((0.06, 2.0, 0.08), (s * 0.96, 0, 0.55), "WoodFresh")

def solar(k):
    """Panel zeigt nach vorne oben (zur Kamera), Zellen blau mit hellem Raster."""
    put = k.tilted("X", 40, (0, 0, 0.75))
    put((2.0, 1.4, 0.07), (0, 0, 0), "CrateStencil")
    for i in range(4):
        for j in range(2): put((0.43, 0.6, 0.05), (-0.72 + i * 0.48, -0.33 + j * 0.66, 0.05), "BerryBlue")
    for x in (-0.8, 0.8):
        k.b((0.08, 0.08, 1.1), (x, 0.42, 0.55), "MetalGrey"); k.b((0.08, 0.08, 0.4), (x, -0.42, 0.2), "MetalGrey"); k.b((0.1, 1.1, 0.08), (x, 0, 0.04), "MetalDark")

# ---------------------------------------------------------------- Moebel

def table(k, w=1.4, d=0.9, h=0.8, top="WoodFresh"):
    k.b((w, d, 0.08), (0, 0, h), top)
    for sx in (-1, 1):
        for sy in (-1, 1): k.b((0.09, 0.09, h), (sx * (w / 2 - 0.1), sy * (d / 2 - 0.1), h / 2), "WoodDark")

def furniture(k, kind):
    if kind == "bed_wood":
        k.b((1.0, 2.0, 0.22), (0, 0, 0.36), "WoodFresh"); k.b((0.92, 1.9, 0.16), (0, 0, 0.54), "CrateStencil")
        k.b((0.92, 1.15, 0.18), (0, -0.38, 0.56), "SignalRed"); k.b((0.7, 0.4, 0.14), (0, 0.68, 0.68), "FlowerWhite")
        k.b((1.1, 0.1, 1.05), (0, 1.0, 0.52), "WoodDark"); k.b((1.1, 0.1, 0.62), (0, -1.0, 0.31), "WoodDark")
    elif kind == "hammock":
        for s in (-1, 1): k.b((0.14, 0.14, 1.7), (s * 1.4, 0, 0.85), "WoodDark")
        pts = [(-1.4, 1.5), (-0.9, 0.95), (-0.3, 0.72), (0.3, 0.72), (0.9, 0.95), (1.4, 1.5)]
        for i in range(5):
            (x0, z0), (x1, z1) = pts[i], pts[i + 1]
            if i in (0, 4): k.beam((x0, 0, z0), (x1, 0, z1), 0.05, "Rope")
            else: k.beam((x0, 0, z0), (x1, 0, z1), 0.9, "Canvas" if i != 2 else "SignalRed", 0.07)
    elif kind == "map_table":
        table(k, 1.7, 1.1, 0.85); k.b((1.3, 0.85, 0.03), (0, 0, 0.9), "CrateStencil")
        k.b((0.5, 0.3, 0.02), (-0.2, 0.1, 0.92), "Grass"); k.b((0.3, 0.3, 0.02), (0.3, -0.15, 0.92), "Sky")
        k.c(0.05, 0.12, (0.2, 0.2, 0.9), "SignalRed", r2=0.0, segs=6)
    elif kind == "firefinder":
        k.b((0.6, 0.6, 0.12), (0, 0, 0.06), "WoodDark"); k.b((0.3, 0.3, 0.9), (0, 0, 0.55), "WoodWeathered")
        k.c(0.75, 0.09, (0, 0, 1.0), "Brass", segs=14); k.c(0.62, 0.03, (0, 0, 1.09), "CrateStencil", segs=14)
        k.b((1.4, 0.07, 0.05), (0, 0, 1.14), "MetalDark", rot("Z", 30))
        for s in (-1, 1): k.b((0.05, 0.1, 0.32), (s * 0.6 * math.cos(math.radians(30)), s * 0.6 * math.sin(math.radians(30)), 1.28), "MetalDark", rot("Z", 30))
    elif kind == "stove":
        k.b((0.9, 0.75, 0.85), (0, 0, 0.6), "MetalDark"); k.b((1.0, 0.85, 0.07), (0, 0, 1.05), "MetalGrey")
        for sx in (-1, 1):
            for sy in (-1, 1): k.b((0.08, 0.08, 0.2), (sx * 0.36, sy * 0.28, 0.1), "MetalGrey")
        k.b((0.46, 0.05, 0.36), (0, -0.39, 0.6), "Ember"); k.b((0.56, 0.04, 0.46), (0, -0.385, 0.6), "MetalGrey")
        k.c(0.13, 1.3, (0.2, 0.15, 1.05), "MetalGrey", segs=8)
    elif kind == "shelf_wall":
        k.b((2.0, 0.45, 0.07), (0, 0, 0.6), "WoodFresh"); k.b((2.0, 0.45, 0.07), (0, 0, 1.3), "WoodFresh")
        for x in (-0.95, 0.95): k.b((0.07, 0.45, 1.5), (x, 0, 0.85), "WoodDark")
        k.b((0.3, 0.3, 0.36), (-0.6, 0, 0.82), "CrateOlive"); k.c(0.13, 0.4, (-0.1, 0, 0.64), "SignalRed", segs=8); k.b((0.5, 0.3, 0.2), (0.5, 0, 0.74), "Brass")
        k.b((0.12, 0.3, 0.44), (-0.7, 0, 1.56), "BerryBlue"); k.b((0.12, 0.3, 0.38), (-0.55, 0, 1.53), "SignalRed"); k.c(0.17, 0.3, (0.4, 0, 1.34), "Glass", segs=8)
    elif kind == "chest":
        k.b((1.5, 0.9, 0.7), (0, 0, 0.35), "MetalGrey"); k.b((1.56, 0.96, 0.26), (0, 0, 0.82), "MetalDark")
        for x in (-0.5, 0.5): k.b((0.14, 1.0, 0.98), (x, 0, 0.49), "MetalDark")
        k.b((0.22, 0.08, 0.26), (0, -0.48, 0.62), "Brass"); k.b((0.5, 0.04, 0.2), (0, -0.46, 0.3), "SignalRed")
    elif kind == "chair":
        k.b((0.6, 0.6, 0.07), (0, 0, 0.55), "WoodFresh")
        for sx in (-1, 1):
            k.b((0.08, 0.08, 0.55), (sx * 0.25, -0.25, 0.275), "WoodDark"); k.b((0.08, 0.08, 1.25), (sx * 0.25, 0.26, 0.625), "WoodDark")
        k.b((0.6, 0.06, 0.16), (0, 0.26, 1.15), "WoodFresh"); k.b((0.6, 0.06, 0.12), (0, 0.26, 0.86), "WoodFresh")
    elif kind == "armchair":
        k.b((1.0, 0.9, 0.35), (0, 0, 0.35), "SignalRed"); k.b((1.0, 0.25, 1.0), (0, 0.42, 0.85), "SignalRed")
        for s in (-1, 1):
            k.b((0.25, 0.9, 0.55), (s * 0.6, 0, 0.5), "MushroomCap"); k.b((0.2, 0.3, 0.5), (s * 0.55, 0.3, 1.2), "MushroomCap")
        k.b((0.74, 0.6, 0.14), (0, -0.1, 0.58), "Canvas")
        for sx in (-1, 1):
            for sy in (-1, 1): k.b((0.1, 0.1, 0.18), (sx * 0.5, sy * 0.35, 0.09), "WoodDark")
    elif kind == "stool":
        k.b((0.8, 0.8, 0.09), (0, 0, 0.55), "WoodFresh")
        for sx in (-1, 1):
            for sy in (-1, 1):
                k.b((0.09, 0.09, 0.3), (sx * 0.3, sy * 0.3, 0.37), "WoodDark"); k.c(0.1, 0.22, (sx * 0.3, sy * 0.3, 0), "Glass", r2=0.07, segs=8)
    elif kind == "table":
        table(k, 1.2, 0.9, 0.8); k.c(0.12, 0.14, (0.2, 0, 0.84), "CrateStencil", r2=0.1, segs=8)
    elif kind == "rug":
        k.c(1.0, 0.04, (0, 0, 0), "SignalRed", segs=18); k.c(0.75, 0.02, (0, 0, 0.04), "CrateStencil", segs=18)
        k.c(0.55, 0.02, (0, 0, 0.06), "BerryBlue", segs=18); k.c(0.25, 0.02, (0, 0, 0.08), "Brass", segs=12)
    elif kind == "curtains":
        k.c(0.04, 2.2, (-1.1, 0, 1.85), "Brass", axis="x", segs=6)
        for s in (-1, 1):
            for i in range(3): k.b((0.2, 0.1, 1.75), (s * (0.45 + i * 0.22), -0.04 if i % 2 else 0.04, 0.95), "SignalRed" if i % 2 == 0 else "MushroomCap")
        fill(k, -0.25, 0.25, 0.1, 1.8, "glass", y=0.12)
    elif kind == "lamp_string":
        for s in (-1, 1): k.b((0.1, 0.1, 1.6), (s * 1.3, 0, 0.8), "WoodDark")
        pts = [(-1.3, 1.55), (-0.8, 1.25), (-0.27, 1.1), (0.27, 1.1), (0.8, 1.25), (1.3, 1.55)]
        for i in range(5): k.beam((pts[i][0], 0, pts[i][1]), (pts[i + 1][0], 0, pts[i + 1][1]), 0.03, "MetalDark")
        for i, (x, z) in enumerate(pts[1:-1]): k.lump(0.14, (x, 0, z - 0.14), ("Ember", "FlowerYellow", "SignalRed", "FlowerYellow")[i], seed=i)
    elif kind == "plant":
        k.c(0.3, 0.5, (0, 0, 0), "MushroomCap", r2=0.42, segs=10); k.c(0.45, 0.08, (0, 0, 0.5), "MetalRust", segs=10)
        k.lump(0.42, (0, 0, 0.95), "Leaf", seed=1); k.lump(0.3, (0.28, 0.1, 1.3), "LeafBirch", seed=2); k.lump(0.28, (-0.25, -0.1, 1.25), "Fern", seed=3)
    elif kind == "tape_player":
        k.b((1.4, 0.4, 0.8), (0, 0, 0.4), "RadioBody"); k.b((1.2, 0.04, 0.42), (0, -0.2, 0.46), "RadioFace")
        for s in (-1, 1): k.c(0.14, 0.05, (s * 0.3, -0.25, 0.46), "MetalDark", axis="y", segs=8)
        for i in range(4): k.b((0.2, 0.1, 0.07), (-0.36 + i * 0.24, -0.1, 0.83), "SignalRed" if i == 0 else "MetalGrey")
        k.b((1.0, 0.05, 0.05), (0, 0, 1.0), "MetalGrey")
        for s in (-1, 1): k.b((0.05, 0.05, 0.2), (s * 0.5, 0, 0.9), "MetalGrey")
    elif kind == "photo_frame":
        frame(k, -0.6, 0.6, 0.1, 1.1, "Brass", 0.14, 0.1); k.b((1.15, 0.04, 0.95), (0, 0.02, 0.6), "Sky")
        k.b((1.15, 0.05, 0.36), (0, 0.0, 0.3), "Grass"); k.mb.cone(0.3, 0, 0.5, loc=(-0.15, 0, 0.44), mat="PAL_PinNeedle", segs=4, flat=True)
        k.c(0.1, 0.05, (0.3, -0.03, 0.85), "FlowerYellow", axis="y", segs=8)
    elif kind == "hat_rack":
        k.c(0.45, 0.1, (0, 0, 0), "WoodDark", segs=8); k.c(0.08, 1.4, (0, 0, 0.1), "WoodFresh", segs=6)
        for a in (0, 90, 180, 270):
            k.beam((0, 0, 1.0), (math.cos(math.radians(a + 30)) * 0.5, math.sin(math.radians(a + 30)) * 0.5, 1.25), 0.08, "WoodDark")
        k.c(0.6, 0.07, (0, 0, 1.5), "Canvas", segs=12); k.c(0.32, 0.32, (0, 0, 1.57), "Canvas", r2=0.26, segs=10); k.c(0.33, 0.1, (0, 0, 1.57), "SignalRed", segs=10)
    elif kind == "trophy_shelf":
        for z in (0.3, 0.95, 1.6): k.b((1.8, 0.45, 0.07), (0, 0, z), "WoodFresh")
        for x in (-0.9, 0.9): k.b((0.08, 0.45, 1.8), (x, 0, 0.95), "WoodDark")
        k.lump(0.2, (-0.5, 0, 0.5), "Rock", seed=3); k.c(0.14, 0.34, (0.4, 0, 0.34), "Brass", r2=0.2, segs=8)
        k.mb.cone(0.2, 0, 0.4, loc=(-0.4, 0, 0.99), mat="PAL_PinNeedle", segs=6, flat=True); k.b((0.36, 0.26, 0.26), (0.45, 0, 1.12), "SignalRed")
        k.lump(0.17, (0, 0, 1.78), "BerryBlue", seed=5)
    elif kind == "clock":
        k.c(0.9, 0.16, (0, 0.0, 0.9), "WoodDark", axis="y", segs=14); k.c(0.74, 0.04, (0, -0.04, 0.9), "CrateStencil", axis="y", segs=14)
        k.b((0.09, 0.05, 0.55), (0, -0.06, 1.15), "MetalDark"); k.b((0.42, 0.05, 0.09), (0.2, -0.06, 0.9), "MetalDark")
        k.c(0.07, 0.04, (0, -0.09, 0.9), "SignalRed", axis="y", segs=6)
    elif kind == "alarm_clock":
        furniture(k, "clock")
        for s in (-1, 1):
            k.c(0.3, 0.14, (s * 0.6, 0.0, 1.7), "Brass", axis="y", segs=8); k.b((0.14, 0.14, 0.3), (s * 0.55, 0.08, 0.08), "MetalDark", rot("Y", s * 20))
    elif kind == "weather":
        k.c(0.34, 0.1, (0, 0, 0), "MetalDark", segs=8); k.c(0.05, 2.1, (0, 0, 0.1), "MetalGrey", segs=6)
        k.b((0.5, 0.4, 0.55), (0, 0, 0.95), "CrateStencil")
        for i in range(3): k.b((0.58, 0.46, 0.04), (0, 0, 0.8 + i * 0.16), "MetalGrey")
        for a in (0, 120, 240):
            x, y = math.cos(math.radians(a)) * 0.5, math.sin(math.radians(a)) * 0.5
            k.beam((0, 0, 2.15), (x, y, 2.15), 0.04, "MetalDark"); k.lump(0.13, (x, y, 2.15), "SignalRed", seed=a)
        k.b((0.7, 0.04, 0.2), (0.35, 0, 1.65), "SignalRed"); k.b((0.5, 0.04, 0.04), (-0.25, 0, 1.65), "MetalDark")
    elif kind == "monitor_desk":
        table(k, 1.8, 0.9, 0.8, "WoodWeathered")
        k.b((0.9, 0.5, 0.7), (-0.3, 0.1, 1.25), "RadioBody"); k.b((0.72, 0.04, 0.5), (-0.3, -0.16, 1.27), "Sky"); k.b((0.4, 0.3, 0.07), (-0.3, 0.1, 0.87), "MetalDark")
        k.b((0.6, 0.3, 0.06), (-0.3, -0.25, 0.87), "RadioFace"); k.b((0.36, 0.4, 0.3), (0.6, 0.1, 0.99), "MetalDark"); k.b((0.08, 0.05, 0.08), (0.52, -0.11, 1.05), "SignalRed")

# ---------------------------------------------------------------- Ausruestung und Technik aus dem Katalog

def gear(k, kind):
    if kind == "hands":
        k.b((0.8, 0.26, 0.9), (0, 0, 0.75), "Skin"); k.b((0.72, 0.28, 0.4), (0, 0, 0.14), "Canvas")
        for i in range(4): k.b((0.17, 0.22, (0.62, 0.74, 0.68, 0.5)[i]), (-0.3 + i * 0.2, 0, 1.2 + (0.31, 0.37, 0.34, 0.25)[i]), "Skin")
        k.b((0.2, 0.24, 0.55), (0.52, 0, 0.72), "Skin", rot("Y", 35))
    elif kind == "boots":
        for s, y in ((-1, 0.0), (1, 0.0)):
            x = s * 0.42
            k.b((0.52, 1.25, 0.14), (x, -0.1 + s * 0.08, 0.07), "WoodCharred"); k.b((0.48, 1.15, 0.36), (x, -0.1 + s * 0.08, 0.32), "Bark")
            k.b((0.46, 0.62, 0.75), (x, 0.17 + s * 0.08, 0.85), "Bark"); k.b((0.5, 0.66, 0.12), (x, 0.17 + s * 0.08, 1.22), "SignalRed")
            for i in range(3): k.b((0.3, 0.05, 0.05), (x, -0.15 + s * 0.08, 0.6 + i * 0.2), "FlowerYellow")
    elif kind == "pack_frame":
        for s in (-1, 1): k.b((0.08, 0.08, 2.0), (s * 0.5, 0.1, 1.0), "WoodFresh")
        for z in (0.2, 0.9, 1.6): k.b((1.1, 0.07, 0.1), (0, 0.1, z), "WoodDark")
        k.b((1.1, 0.6, 0.08), (0, -0.2, 0.2), "WoodDark"); k.b((0.9, 0.5, 0.55), (0, -0.2, 0.52), "CrateOlive"); k.b((0.8, 0.45, 0.4), (0, -0.2, 1.02), "Canvas")
        k.c(0.2, 0.9, (-0.45, -0.2, 1.42), "SignalRed", axis="x", segs=8)
    elif kind == "battery":
        k.b((1.7, 0.8, 0.9), (0, 0, 0.45), "MetalDark"); k.b((1.76, 0.86, 0.12), (0, 0, 0.92), "MetalGrey")
        for i in range(3):
            x = -0.55 + i * 0.55
            k.b((0.44, 0.04, 0.55), (x, -0.41, 0.45), "CrateOlive"); k.c(0.07, 0.14, (x - 0.1, 0, 0.98), "SignalRed", segs=6); k.c(0.07, 0.14, (x + 0.1, 0, 0.98), "Brass", segs=6)
        k.b((0.5, 0.05, 0.14), (0, -0.44, 0.5), "FlowerYellow")
    elif kind == "camera":
        k.c(0.07, 1.3, (0, 0.2, 0), "Bark", segs=6); k.b((0.75, 0.5, 0.6), (0, -0.1, 1.45), "CrateOlive"); k.b((0.85, 0.6, 0.07), (0, -0.1, 1.78), "MetalDark")
        k.c(0.2, 0.2, (0, -0.52, 1.5), "MetalDark", axis="y", segs=10); k.c(0.13, 0.03, (0, -0.55, 1.5), "Sky", axis="y", segs=10)
        k.b((0.08, 0.05, 0.08), (0.26, -0.36, 1.66), "SignalRed"); k.b((0.3, 0.3, 0.3), (0, 0.2, 1.3), "MetalDark")
    elif kind == "smoke_sensor":
        k.c(0.36, 0.1, (0, 0, 0), "MetalDark", segs=8); k.c(0.05, 2.2, (0, 0, 0.1), "MetalGrey", segs=6)
        k.c(0.34, 0.3, (0, 0, 2.2), "CrateStencil", r2=0.26, segs=10); k.c(0.4, 0.06, (0, 0, 2.5), "MetalGrey", segs=10)
        k.c(0.1, 0.1, (0, 0, 2.56), "SignalRed", segs=6)
        k.b((0.6, 0.05, 0.4), (0.25, -0.1, 1.5), "BerryBlue", rot("X", -35)); k.b((0.3, 0.25, 0.4), (0, 0.05, 1.0), "CrateOlive")
    elif kind == "drone":
        k.b((0.7, 0.9, 0.24), (0, 0, 0.42), "CrateOlive"); k.b((0.4, 0.2, 0.2), (0, -0.48, 0.38), "MetalDark"); k.c(0.08, 0.05, (0, -0.62, 0.38), "Sky", axis="y", segs=8)
        for sx in (-1, 1):
            for sy in (-1, 1):
                k.beam((0, 0, 0.45), (sx * 0.85, sy * 0.85, 0.5), 0.09, "MetalDark"); k.c(0.09, 0.16, (sx * 0.85, sy * 0.85, 0.46), "MetalGrey", segs=6)
                k.c(0.42, 0.03, (sx * 0.85, sy * 0.85, 0.63), "CrateStencil", segs=12)
            k.b((0.06, 0.9, 0.06), (sx * 0.3, 0, 0.03), "MetalGrey"); k.b((0.06, 0.06, 0.3), (sx * 0.3, 0, 0.18), "MetalGrey")
        k.b((0.14, 0.1, 0.06), (0, 0.3, 0.57), "SignalRed")
    elif kind == "book":
        r = rot("Y", -8)
        k.b((1.3, 1.7, 0.2), (0, 0, 0.14), "PinNeedle", r); k.b((1.2, 1.62, 0.16), (0.04, 0, 0.14), "CrateStencil", r); k.b((1.3, 1.7, 0.04), (0, 0, 0.25), "PinNeedle", r)
        k.b((0.7, 0.5, 0.03), (0, 0.25, 0.28), "Brass", r); k.b((0.14, 1.72, 0.22), (-0.6, 0, 0.22), "PinNeedleDark", r)
    elif kind in ("swatches_autumn", "swatches_retro"):
        cols = ("SignalRed", "Ember", "FlowerYellow", "MushroomCap") if kind == "swatches_autumn" else ("PinNeedle", "CrateStencil", "Sky", "Brass")
        for i, c in enumerate(cols):
            r = rot("Z", -24 + i * 16)
            k.b((0.5, 1.5, 0.05), (-0.45 + i * 0.3, 0.1 - abs(i - 1.5) * 0.08, 0.03 + i * 0.05), "CrateStencil", r)
            k.b((0.42, 0.9, 0.03), (-0.45 + i * 0.3, 0.3 - abs(i - 1.5) * 0.08, 0.07 + i * 0.05), c, r)
        k.c(0.07, 0.3, (-0.05, -0.62, 0), "Brass", segs=6)

BUILDERS = {"wall": wall, "wall_panorama": wall_panorama, "floor": floor, "door": door, "door_trap": door_trap, "window": window,
            "stair": stair, "railing": railing, "roof": roof, "core": core, "util": util, "solar": solar, "furniture": furniture, "gear": gear}

def build(spec):
    """spec = "bauer" oder ["bauer", argumente...]; in der Wandoeffnung ist das letzte Argument eine Liste (x0,x1,z0,z1)."""
    name, args = (spec, []) if isinstance(spec, str) else (spec[0], spec[1:])
    k = Kit(); BUILDERS[name](k, *[tuple(a) if isinstance(a, list) else a for a in args])
    return k.mb.build_object("ICON_Proxy")
