"""Moebel fuer das Baumenue (data/furniture.json): SM_Furn_<Id>, Export ueber tools/blender/export_build.py.
Grundflaeche = footprint (X = footprint[0], Y = footprint[1]), Hoehe = height_m (fehlt = tuning.build.place.furniture_height_m),
Pivot Boden-Mitte, Front -Y. Die Aussenmasse treffen den Quader des Spiels (build_shapes.expect), damit Kollision und Vorschau
passen. Tischplatten und Sitzflaechen bleiben frei und liegen auf der Soll-Hoehe: Was der Spieler daraufstellt, steht richtig.
Harte Kanten (MeshBuilder.box, kantige Prismen und Vielecke), Holz auf PAINT_A, Akzente auf PAINT_B."""
import math, random
from mathutils import Matrix, Vector
from stylekit import MeshBuilder
import assets_style as A
import build_shapes as S
from assets_build import prism

LIE_Y = Matrix.Rotation(math.radians(-90), 3, "X")   # Kegelachse (Z) nach +Y legen


def _dims(fid):
    f = S.FURNITURE[fid]
    return f["footprint"][0], f["footprint"][1], f.get("height_m") or S.PLACE["furniture_height_m"]


def _fit(ob, fid):
    """Bringt die Bounding-Box genau auf den Soll-Quader (lineare Streckung je Achse, hoechstens 6 %: sonst stimmt der Entwurf nicht)."""
    w, d, h = _dims(fid); vs = ob.data.vertices
    mn = [min(v.co[i] for v in vs) for i in range(3)]; mx = [max(v.co[i] for v in vs) for i in range(3)]
    tgt = ((-w / 2, w / 2), (-d / 2, d / 2), (0.0, h))
    for i in range(3):
        k = (tgt[i][1] - tgt[i][0]) / (mx[i] - mn[i])
        assert 0.94 < k < 1.06, f"{ob.name}: Achse {'xyz'[i]} ist {mx[i] - mn[i]:.3f} statt {tgt[i][1] - tgt[i][0]:.3f}"
        for v in vs: v.co[i] = tgt[i][0] + (v.co[i] - mn[i]) * k
    return ob


def chair_wood(name="SM_Furn_chair_wood"):
    """Holzstuhl: vier Kanthoelzer, die hinteren laufen als Lehne durch; Sitz aus 4 Brettern, zwei Lehnenbretter, Sitzkissen
    mit Knopf (PAINT_B), seitliche Stege. Sitzhoehe 0.46 m."""
    w, d, h = _dims("chair_wood"); mb = MeshBuilder(); lg = 0.045; ex, ey = w / 2 - lg / 2, d / 2 - lg / 2; sh = 0.43
    for sx in (-1, 1):
        mb.box((lg, lg, sh), loc=(sx * ex, -ey, sh / 2), mat="PAINT_A", bevel=0.008)
        mb.box((lg, lg, h), loc=(sx * ex, ey, h / 2), mat="PAINT_A", bevel=0.008)
        mb.box((0.022, d - 2 * lg, 0.07), loc=(sx * ex, 0, sh - 0.035), mat="PAINT_A", bevel=0.005)
        mb.box((0.022, d - 2 * lg, 0.03), loc=(sx * ex, 0, 0.16), mat="PAINT_A", bevel=0.0)
    for y in (-ey, ey): mb.box((w - 2 * lg, 0.022, 0.07), loc=(0, y, sh - 0.035), mat="PAINT_A", bevel=0.005)
    n = 4; g = 0.006; sd = d - lg - 0.004; sw = (sd - g * (n - 1)) / n
    for i in range(n): mb.box((w, sw, 0.03), loc=(0, -d / 2 + sw / 2 + i * (sw + g), sh + 0.015), mat="PAINT_A", bevel=0.008)
    for z in (0.60, 0.79): mb.box((w - 2 * lg, 0.02, 0.11), loc=(0, ey, z), mat="PAINT_A", bevel=0.006)
    mb.box((w - 0.09, sd - 0.07, 0.035), loc=(0, -d / 2 + sd / 2, sh + 0.03 + 0.0175), mat="PAINT_B", bevel=0.008)
    mb.box((0.03, 0.03, 0.008), loc=(0, -d / 2 + sd / 2, sh + 0.065 + 0.004), mat="PAL_Brass", bevel=0.0)
    return _fit(mb.build_object(name), "chair_wood")


def table_small(name="SM_Furn_table_small"):
    """Kleiner Tisch: Platte aus 5 Brettern (frei, Oberkante = Soll-Hoehe), Zarge mit Schublade vorn (PAINT_B, Messingknopf),
    H-Steg unten."""
    w, d, h = _dims("table_small"); mb = MeshBuilder(); lg = 0.06; ex, ey = w / 2 - 0.06, d / 2 - 0.06; th = 0.035
    for sx in (-1, 1):
        for sy in (-1, 1): mb.box((lg, lg, h - th), loc=(sx * ex, sy * ey, (h - th) / 2), mat="PAINT_A", bevel=0.008)
        mb.box((0.025, 2 * ey - lg, 0.09), loc=(sx * ex, 0, h - th - 0.045), mat="PAINT_A", bevel=0.006)
        mb.box((0.03, 2 * ey - lg, 0.04), loc=(sx * ex, 0, 0.14), mat="PAINT_A", bevel=0.006)
    for sy in (-1, 1): mb.box((2 * ex - lg, 0.025, 0.09), loc=(0, sy * ey, h - th - 0.045), mat="PAINT_A", bevel=0.006)
    mb.box((2 * ex - 0.03, 0.03, 0.04), loc=(0, 0, 0.14), mat="PAINT_A", bevel=0.006)
    n = 5; g = 0.006; pw = (d - g * (n - 1)) / n
    for i in range(n): mb.box((w, pw, th), loc=(0, -d / 2 + pw / 2 + i * (pw + g), h - th / 2), mat="PAINT_A", bevel=0.008)
    mb.box((0.30, 0.012, 0.065), loc=(0, -ey - 0.0125 - 0.006, h - th - 0.045), mat="PAINT_B", bevel=0.004)
    mb.box((0.03, 0.02, 0.03), loc=(0, -ey - 0.0245 - 0.01, h - th - 0.045), mat="PAL_Brass", bevel=0.0)
    return _fit(mb.build_object(name), "table_small")


def stove_wood(name="SM_Furn_stove_wood"):
    """Holzofen: gusseiserner Kasten auf vier Fuessen, Feuertuer mit Glutfenster und Messinggriff, Aschenschublade, Herdplatte
    mit Kessel, Ofenrohr bis auf Soll-Hoehe. Steht auf vier Steinplatten (Brandschutz), daneben drei Scheite."""
    w, d, h = _dims("stove_wood"); mb = MeshBuilder(); g = 0.012; st = 0.05
    for sx in (-1, 1):
        for sy in (-1, 1):
            mb.box((w / 2 - g / 2, d / 2 - g / 2, st), loc=(sx * (w / 4 + g / 4), sy * (d / 4 + g / 4), st / 2),
                   mat="PAL_Rock" if sx * sy > 0 else "PAL_Ash", bevel=0.008)
    bx, bw, bd, bh, z0 = -0.07, 0.46, 0.42, 0.40, st + 0.09
    for sx in (-1, 1):
        for sy in (-1, 1): mb.box((0.05, 0.05, 0.09), loc=(bx + sx * (bw / 2 - 0.04), sy * (bd / 2 - 0.04), st + 0.045), mat="PAL_MetalDark", bevel=0.0)
    mb.box((bw, bd, bh), loc=(bx, 0, z0 + bh / 2), mat="PAL_MetalDark", bevel=0.008)
    mb.box((bw + 0.06, bd + 0.06, 0.03), loc=(bx, 0, z0 + bh + 0.015), mat="PAL_MetalDark", bevel=0.008)
    top = z0 + bh + 0.03; fy = -bd / 2
    mb.box((0.24, 0.016, 0.20), loc=(bx, fy - 0.008, z0 + 0.25), mat="PAL_MetalGrey", bevel=0.005)          # Feuertuer
    mb.box((0.13, 0.006, 0.05), loc=(bx, fy - 0.019, z0 + 0.27), mat="PAL_Ember", bevel=0.0)                 # Glutfenster
    mb.box((0.02, 0.03, 0.09), loc=(bx + 0.09, fy - 0.031, z0 + 0.22), mat="PAL_Brass", bevel=0.0)           # Griff
    mb.box((0.24, 0.014, 0.06), loc=(bx, fy - 0.007, z0 + 0.065), mat="PAL_MetalGrey", bevel=0.004)          # Aschenschublade
    mb.box((0.06, 0.02, 0.02), loc=(bx, fy - 0.024, z0 + 0.065), mat="PAL_Brass", bevel=0.0)
    mb.cone(0.075, 0.075, 0.03, loc=(bx - 0.05, 0.10, top), mat="PAL_MetalDark", segs=8, flat=True)          # Rohrstutzen
    mb.cone(0.055, 0.055, h - top - 0.03, loc=(bx - 0.05, 0.10, top + 0.03), mat="PAL_MetalDark", segs=8, flat=True)
    kx, ky = bx + 0.10, -0.08                                                                                 # Kessel
    mb.cone(0.075, 0.055, 0.085, loc=(kx, ky, top), mat="PAL_MetalGrey", segs=8, flat=True)
    mb.cone(0.035, 0.03, 0.012, loc=(kx, ky, top + 0.085), mat="PAL_MetalGrey", segs=8, flat=True)
    mb.box((0.02, 0.02, 0.018), loc=(kx, ky, top + 0.106), mat="PAL_WoodDark", bevel=0.0)
    mb.beam((kx + 0.055, ky, top + 0.05), (kx + 0.125, ky, top + 0.095), 0.022, 0.022, mat="PAL_MetalGrey", bevel=0.0)
    for x, z, r in ((0.265, st + 0.045, 0.045), (0.35, st + 0.042, 0.042), (0.305, st + 0.118, 0.04)):        # Scheite
        mb.cone(r, r * 0.92, 0.44, loc=(x, -0.2 + (z - st) * 0.2, z), mat="PAL_Bark", segs=6, flat=True, rot=LIE_Y)
    return _fit(mb.build_object(name), "stove_wood")


def plant_pot(name="SM_Furn_plant_pot"):
    """Topfpflanze: kantiger Steintopf (PAINT_A) mit Wulst auf einem Holzuntersetzer (PAINT_B), Erde, 8 ueberhaengende,
    kantige Blaetter in zwei Gruentoenen (helle Oberseite, dunkle Unterseite)."""
    w, d, h = _dims("plant_pot"); mb = MeshBuilder(); rng = random.Random(12)
    mb.box((0.27, 0.27, 0.02), loc=(0, 0, 0.01), mat="PAINT_B", bevel=0.006)
    mb.cone(0.095, 0.125, 0.17, loc=(0, 0, 0.02), mat="PAINT_A", segs=8, flat=True)
    mb.cone(0.14, 0.14, 0.03, loc=(0, 0, 0.19), mat="PAINT_A", segs=8, flat=True)
    mb.cone(0.12, 0.11, 0.01, loc=(0, 0, 0.22), mat="PAL_Dirt", segs=8, flat=True)
    root = Vector((0, 0, 0.225)); n = 8
    for i in range(n):                                                         # aeussere Blaetter auf den Achsen: Umriss = Grundflaeche
        inner = i % 2 == 1; a = i / n * math.tau + (rng.uniform(-0.2, 0.2) if inner else 0.0)
        r = rng.uniform(0.07, 0.11) if inner else w / 2; z = rng.uniform(0.42, 0.5) if inner else rng.uniform(0.28, 0.4)
        if i == 1: z = 0.5
        tip = Vector((math.cos(a) * r, math.sin(a) * r, z)); base = root + Vector((math.cos(a) * 0.03, math.sin(a) * 0.03, 0))
        A.leaf_wedge(mb, base, tip, 0.11 if inner else 0.13, "PAL_Fern" if inner else "PAL_Leaf", "PAL_PinNeedle", lift=0.25, at=0.55)
    return _fit(mb.build_object(name), "plant_pot")


def rug_round(name="SM_Furn_rug_round"):
    """Runder Flickenteppich: vier gestufte Ringe (16-Eck, PAINT_A / PAINT_B im Wechsel) und acht Rauten im Mittelring."""
    w, d, h = _dims("rug_round"); mb = MeshBuilder(); R = w / 2; z = 0.0
    for r, t, mat in ((R, 0.014, "PAINT_A"), (R * 0.78, 0.008, "PAINT_B"), (R * 0.5, 0.005, "PAINT_A"), (R * 0.2, h - 0.027, "PAINT_B")):
        mb.cone(r, r, t, loc=(0, 0, z), mat=mat, segs=16, flat=True); z += t
    for k in range(8):
        a = k / 8 * math.tau + math.tau / 16; c, s = math.cos(a), math.sin(a); rm = R * 0.64
        pts = [(rm - 0.075, 0), (rm, 0.05), (rm + 0.075, 0), (rm, -0.05)]
        prism(mb, [(c * x - s * y, s * x + c * y) for x, y in pts], 0.022, 0.025, "PAINT_A", "xy")
    return _fit(mb.build_object(name), "rug_round")


def hat_rack(name="SM_Furn_hat_rack"):
    """Hutstaender: Kreuzfuss, achtkantige Stange, vier Haken; obenauf ein Rangerhut, an einem Haken ein roter Schal."""
    w, d, h = _dims("hat_rack"); mb = MeshBuilder()
    mb.box((w, 0.06, 0.05), loc=(0, 0, 0.025), mat="PAINT_A", bevel=0.008)
    for sy in (-1, 1): mb.box((0.06, d / 2 - 0.03, 0.05), loc=(0, sy * (d / 4 + 0.015), 0.025), mat="PAINT_A", bevel=0.008)
    top = h - 0.1
    mb.cone(0.026, 0.02, top - 0.05, loc=(0, 0, 0.05), mat="PAINT_A", segs=8, flat=True)
    for k in range(4):
        a = math.radians(45 + 90 * k); c, s = math.cos(a), math.sin(a)
        mb.beam((c * 0.012, s * 0.012, top - 0.2), (c * 0.15, s * 0.15, top - 0.11), 0.022, 0.022, mat="PAINT_A", bevel=0.0)
    mb.cone(0.17, 0.165, 0.012, loc=(0, 0, top), mat="PAL_Canvas", segs=10, flat=True)                        # Krempe
    mb.cone(0.088, 0.088, 0.02, loc=(0, 0, top + 0.012), mat="PAL_WoodDark", segs=10, flat=True)               # Hutband
    mb.cone(0.085, 0.068, h - top - 0.032, loc=(0, 0, top + 0.032), mat="PAL_Canvas", segs=10, flat=True)      # Krone
    a = math.radians(45); c, s = math.cos(a), math.sin(a); rot = Matrix.Rotation(a, 3, "Z")
    mb.box((0.036, 0.07, 0.05), loc=(c * 0.115, s * 0.115, top - 0.105), mat="PAL_SignalRed", bevel=0.0, rot=rot)     # Schal ueber dem Haken
    mb.box((0.012, 0.06, 0.34), loc=(c * 0.115 + c * 0.012, s * 0.115 + s * 0.012, top - 0.3), mat="PAL_SignalRed", bevel=0.0, rot=rot)
    mb.box((0.012, 0.05, 0.22), loc=(c * 0.115 - c * 0.012, s * 0.115 - s * 0.012, top - 0.24), mat="PAL_SignalRed", bevel=0.0, rot=rot)
    return _fit(mb.build_object(name), "hat_rack")


def map_table(name="SM_Furn_map_table"):
    """Kartentisch: schwere Platte aus 4 Brettern mit Anschlagleiste vorn, Zarge mit zwei Schubladen (PAINT_B), Ablage unten
    mit Kartenrollen. Auf der Platte: ausgebreitete Karte mit Messinglineal, Stecknadel, Stein als Beschwerer, Kartenrolle
    und Blechtasse (alles bis hoechstens Soll-Hoehe)."""
    w, d, h = _dims("map_table"); mb = MeshBuilder(); lg = 0.08; ex, ey = w / 2 - 0.06, d / 2 - 0.06; top = h - 0.04; th = 0.04
    for sx in (-1, 1):
        for sy in (-1, 1): mb.box((lg, lg, top - th), loc=(sx * ex, sy * ey, (top - th) / 2), mat="PAINT_A", bevel=0.008)
        mb.box((0.03, 2 * ey - lg, 0.12), loc=(sx * ex, 0, top - th - 0.06), mat="PAINT_A", bevel=0.0)
    for sy in (-1, 1): mb.box((2 * ex - lg, 0.03, 0.12), loc=(0, sy * ey, top - th - 0.06), mat="PAINT_A", bevel=0.0)
    n = 4; g = 0.006; pw = (d - g * (n - 1)) / n
    for i in range(n): mb.box((w, pw, th), loc=(0, -d / 2 + pw / 2 + i * (pw + g), top - th / 2), mat="PAINT_A", bevel=0.008)
    mb.box((w, 0.03, 0.018), loc=(0, -d / 2 + 0.015, top + 0.009), mat="PAINT_B", bevel=0.0)                  # Anschlagleiste
    for sx in (-1, 1):                                                                                        # Schubladen
        mb.box((0.46, 0.012, 0.085), loc=(sx * 0.27, -ey - 0.015 - 0.006, top - th - 0.06), mat="PAINT_B", bevel=0.0)
        mb.box((0.03, 0.02, 0.03), loc=(sx * 0.27, -ey - 0.027 - 0.01, top - th - 0.06), mat="PAL_Brass", bevel=0.0)
    mb.box((2 * ex - 0.03, 2 * ey - lg - 0.04, 0.025), loc=(0, 0, 0.22), mat="PAINT_A", bevel=0.006)   # Ablage, liegt zwischen den Seitenstegen
    for sx in (-1, 1): mb.box((0.03, 2 * ey - lg, 0.05), loc=(sx * ex, 0, 0.195), mat="PAINT_A", bevel=0.0)
    for x, r in ((-0.3, 0.035), (-0.2, 0.03), (0.25, 0.035)):                                                 # Kartenrollen auf der Ablage
        mb.cone(r, r, 0.62, loc=(x, -0.31, 0.2325 + r), mat="PAL_RadioFace", segs=8, flat=True, rot=LIE_Y)
    rz = Matrix.Rotation(math.radians(4), 3, "Z")
    mb.box((0.92, 0.66, 0.004), loc=(-0.12, 0.04, top + 0.002), mat="PAL_RadioFace", bevel=0.0, rot=rz)       # Karte
    mb.box((0.30, 0.2, 0.002), loc=(-0.25, 0.1, top + 0.005), mat="PAL_Grass", bevel=0.0, rot=rz)             # Waldflaeche auf der Karte
    mb.box((0.42, 0.03, 0.004), loc=(-0.02, -0.12, top + 0.006), mat="PAL_Brass", bevel=0.0, rot=Matrix.Rotation(math.radians(24), 3, "Z"))
    mb.box((0.012, 0.012, 0.03), loc=(-0.2, 0.13, top + 0.021), mat="PAL_SignalRed", bevel=0.0)               # Stecknadel
    mb.box((0.07, 0.055, 0.03), loc=(0.3, 0.32, top + 0.019), mat="PAL_Rock", bevel=0.008)                    # Beschwerer
    mb.cone(0.02, 0.02, 0.6, loc=(0.56, -0.28, top + 0.02), mat="PAL_RadioFace", segs=8, flat=True, rot=LIE_Y)
    mb.cone(0.036, 0.04, h - top, loc=(0.42, -0.3, top), mat="PAL_MetalGrey", segs=8, flat=True)              # Blechtasse
    mb.box((0.012, 0.03, 0.022), loc=(0.42, -0.345, top + 0.02), mat="PAL_MetalGrey", bevel=0.0)
    return _fit(mb.build_object(name), "map_table")


def firefinder_stand(name="SM_Furn_firefinder_stand"):
    """Feuerpeiler mit Sockel: Schrank mit Tuer (PAINT_A / PAINT_B) auf einer Plinthe, runde Tischplatte (16-Eck) mit
    Kartenscheibe, Messing-Gradring, drehbares Peillineal mit zwei Visieren (das vordere hoeher, bis Soll-Hoehe), Nordpfeil."""
    w, d, h = _dims("firefinder_stand"); mb = MeshBuilder(); R = w / 2; zc = h - 0.22
    mb.box((0.58, 0.58, 0.06), loc=(0, 0, 0.03), mat="PAL_WoodDark", bevel=0.008)
    mb.box((0.5, 0.5, zc - 0.06), loc=(0, 0, 0.06 + (zc - 0.06) / 2), mat="PAINT_A", bevel=0.008)
    mb.box((0.36, 0.012, zc - 0.2), loc=(0, -0.25 - 0.006, 0.06 + (zc - 0.06) / 2), mat="PAINT_B", bevel=0.004)
    mb.box((0.025, 0.02, 0.06), loc=(0.14, -0.262 - 0.01, 0.06 + (zc - 0.06) / 2), mat="PAL_Brass", bevel=0.0)
    mb.cone(R, R, 0.04, loc=(0, 0, zc), mat="PAL_WoodDark", segs=16, flat=True)
    zt = zc + 0.04
    mb.cone(R * 0.86, R * 0.86, 0.006, loc=(0, 0, zt), mat="PAL_RadioFace", segs=16, flat=True)
    for k in range(16):                                                                                       # Gradring
        a0, a1 = k / 16 * math.tau, (k + 1) / 16 * math.tau; ri, ro = R * 0.87, R * 0.95
        prism(mb, [(math.cos(a0) * ri, math.sin(a0) * ri), (math.cos(a0) * ro, math.sin(a0) * ro),
                   (math.cos(a1) * ro, math.sin(a1) * ro), (math.cos(a1) * ri, math.sin(a1) * ri)], zt, zt + 0.014, "PAL_Brass", "xy")
    prism(mb, [(-0.025, 0.1), (0.025, 0.1), (0, 0.3)], zt + 0.006, zt + 0.008, "PAL_SignalRed", "xy")          # Nordpfeil
    prism(mb, [(-0.14, -0.2), (0.1, -0.24), (0.16, -0.05), (-0.08, 0.02)], zt + 0.006, zt + 0.008, "PAL_Grass", "xy")
    yaw = math.radians(32); rz = Matrix.Rotation(yaw, 3, "Z"); c, s = math.cos(yaw), math.sin(yaw); zb = zt + 0.016
    mb.box((2 * R * 0.93, 0.03, 0.012), loc=(0, 0, zb + 0.006), mat="PAL_Brass", bevel=0.0, rot=rz)            # Peillineal
    mb.cone(0.04, 0.04, zb - zt - 0.006, loc=(0, 0, zt + 0.006), mat="PAL_MetalDark", segs=8, flat=True)   # Nabe traegt das Lineal
    mb.cone(0.03, 0.02, 0.03, loc=(0, 0, zb + 0.012), mat="PAL_MetalDark", segs=8, flat=True)
    for sgn, vh in ((1, h - zb - 0.012), (-1, 0.09)):                                                         # Visiere
        r = sgn * R * 0.88
        for off in (-0.011, 0.011):                                                                           # zwei Backen, dazwischen der Sehschlitz
            p = rz @ Vector((r, off, 0))
            mb.box((0.006, 0.008, vh - 0.01), loc=(p.x, p.y, zb + 0.012 + (vh - 0.01) / 2), mat="PAL_MetalDark", bevel=0.0, rot=rz)
        p = rz @ Vector((r, 0, 0))
        mb.box((0.006, 0.03, 0.01), loc=(p.x, p.y, zb + 0.012 + vh - 0.005), mat="PAL_MetalDark", bevel=0.0, rot=rz)
    return _fit(mb.build_object(name), "firefinder_stand")


FURNITURE = {"chair_wood": chair_wood, "table_small": table_small, "stove_wood": stove_wood, "plant_pot": plant_pot,
             "rug_round": rug_round, "hat_rack": hat_rack, "map_table": map_table, "firefinder_stand": firefinder_stand}
