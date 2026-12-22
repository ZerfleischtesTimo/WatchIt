#!/usr/bin/env python3
"""Stilisierte Papierkarte «Forst-Logbuch» fuer den Kartentisch (PNG, quadratisch).

Zeichnet nur den Untergrund: Papier, Schummerung, Hoehenlinien, Wald/Wiese, Weg und Weiher. Turm, Lager, Spieler,
Rauchsaeulen, Gitter und Beschriftungen zeichnet das Spiel darueber; darum hier kein Text und kein Gitter.

Aufruf:
  python tools/map/gen_map_image.py --out <pfad.png> [--size-m 2400] [--px 1024] [--ss 2] [--seed 7]

Abbildung Welt -> Bild (oben = Norden = -Z, rechts = Osten = +X, Bildmitte = Turm bei x = z = 0):
  u = (x + size_m / 2) / size_m * px          (Pixelkante links = 0, rechts = px)
  v = (z + size_m / 2) / size_m * px          (Pixelkante oben = 0, unten = px)
  Meter pro Pixel = size_m / px (Standard 2400 / 1024 = 2.34375 m/px).

Datenquellen (alle nur gelesen):
  godot/assets/map/map.json          core_size, core_n, far_size, far_n, road (Polylinie [x, y, z] in Weltmetern)
  godot/assets/map/heights_core.bin  float32 LE, core_n x core_n, Zeile = Z (Norden zuerst), Spalte = X (Westen
                                     zuerst), Stuetzpunkte auf linspace(-core/2, core/2, core_n), Welthoehe in m
                                     (wie tools/world/gen_map_source.py schreibt und TerrainSampler.cs liest;
                                     Turmkuppe (0, 0) = 32.2 m, der Weiher ist schon eingetieft).
  godot/assets/map/heights_far.bin   float32 LE, far_n x far_n, gleiche Ordnung auf linspace(-far/2, far/2, far_n).
                                     Achtung: gen_map_source.py hebt das Fernraster ausserhalb r > core/2 - 20 um
                                     FAR_CANOPY_M (Kronendach-Look) und senkt es innen um 30 m (dort liegt der Kern
                                     darueber). Fuer die Karte wird darum (far - FAR_CANOPY_M) als Bodenhoehe genommen
                                     und nur ausserhalb des Kernquadrats verwendet; die verbleibende Stufe an der
                                     Kerngrenze (bis ~18 m) wird in SEAM_FEATHER_M Metern nach aussen ausgeglichen.
  godot/assets/map/splat_core.png    RGBA8 auf demselben Raster wie heights_core: R = Wiese/Gras, G = Weg/Erde,
                                     B = Waldboden (Nadelstreu), A = Fels (so liest Scatter.GroundFits es).
                                     Ausserhalb des Kerns gilt alles als Wald.
  data/tuning.json -> pond           center_xz, size_m, deepest_xz, depth_m. Wasserspiegel wie Pond.Level():
                                     Gelaendehoehe bei deepest_xz + depth_m; Wasser = Rechteck size_m um center_xz,
                                     soweit das Gelaende tiefer liegt als der Spiegel.

Nur Standardbibliothek + numpy + Pillow. Deterministisch (fester Seed fuer Papier und Waldstruktur).
"""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
MAP_DIR = ROOT / "godot/assets/map"

# ---------------------------------------------------------------- Annahmen ueber die Quelldaten
FAR_CANOPY_M = 10.0        # gen_map_source.py: FH + 10.0 ausserhalb r > core/2 - 20 (Kronendach-Look)
FAR_INNER_DROP_M = 30.0    # gen_map_source.py: FH - 30.0 innerhalb (dort liegt der Kern darueber)
FAR_INNER_RING_M = 20.0    # gen_map_source.py: mask = hypot > CORE / 2 - 20
FAR_SMOOTH_CELLS = 0.8     # Gauss auf dem Fernraster (in Rasterzellen zu 18.75 m)
SEAM_FEATHER_M = 90.0      # so weit nach aussen wird die Stufe Kern -> Fernraster ausgeglichen
CONTOUR_SMOOTH_M = 5.0     # Glaettung des Hoehenfelds fuer die Linien (Kern gleich ruhig wie das Fernraster)
SHADE_SMOOTH_M = 10.0      # Glaettung fuer die Schummerung

# ---------------------------------------------------------------- Stil (Farben 0..255, sRGB)
PAPER = np.array([236, 225, 199], np.float32)
PAPER_DARK = np.array([196, 176, 140], np.float32)      # Rand und Flecken
TINT_FOREST = np.array([214, 217, 178], np.float32)     # gedaempftes Salbeigruen
TINT_MEADOW = np.array([243, 232, 182], np.float32)     # helles, gelbliches Gras
TINT_ROCK = np.array([214, 208, 194], np.float32)       # grauer Fels
TINT_DIRT = np.array([236, 216, 182], np.float32)       # offener Boden
TINT_STRENGTH = 0.55
FOREST_DENSE = np.array([186, 196, 152], np.float32)    # dichtere Bestaende
FOREST_PATCH_M = 160.0                                  # Groesse der Bestandesflecken
FOREST_PATCH_A = 0.12
CONTOUR = np.array([128, 100, 74], np.float32)          # braun-grau
CONTOUR_MINOR_M, CONTOUR_MAJOR_M = 10.0, 50.0
CONTOUR_MINOR_W, CONTOUR_MAJOR_W = 0.9, 1.4             # Linienbreite in Ausgabepixeln
CONTOUR_MINOR_A, CONTOUR_MAJOR_A = 0.40, 0.55
SHADE_LIGHT_AZ_DEG = 315.0                              # Licht von Nordwest (Peilung, 0 = Norden = -Z)
SHADE_LIGHT_EL_DEG = 40.0
SHADE_Z = 2.0                                           # Ueberhoehung, das Gelaende ist sanft
SHADE_STRENGTH = 0.24
WATER = np.array([150, 170, 172], np.float32)           # blau-grau
WATER_SHORE = np.array([84, 104, 112], np.float32)
WATER_SHORE_M = 2.0                                     # Breite des Ufersaums in Weltmetern
ROAD_CASING = np.array([240, 230, 206], np.float32)
ROAD_LINE = np.array([92, 66, 46], np.float32)
ROAD_CASING_W, ROAD_LINE_W = 3.0, 1.6                   # Ausgabepixel
ROAD_DASH_M, ROAD_GAP_M = 16.0, 7.0                     # Strichmuster in Weltmetern
VIGNETTE = 0.20


# ---------------------------------------------------------------- Daten
def load_world() -> dict:
    meta = json.loads((MAP_DIR / "map.json").read_text(encoding="utf-8"))
    cn, fn = int(meta["core_n"]), int(meta["far_n"])
    core = np.fromfile(MAP_DIR / "heights_core.bin", "<f4").reshape(cn, cn).astype(np.float64)
    far = np.fromfile(MAP_DIR / "heights_far.bin", "<f4").reshape(fn, fn).astype(np.float64)
    # Fernraster vereinheitlichen: innen (r <= core/2 - 20) hat der Erzeuger 30 m abgesenkt, aussen 10 m angehoben.
    # Innen +40 -> ueberall "Boden + FAR_CANOPY_M", danach Kronendach abziehen und leicht glaetten (das 18.75-m-Raster
    # enthaelt Rauschen feiner als seine Maschenweite, das als Kruemel in Schummerung und Linien auftaucht).
    fl = np.linspace(-float(meta["far_size"]) / 2, float(meta["far_size"]) / 2, fn)
    fx, fz = np.meshgrid(fl, fl)
    inner = np.hypot(fx, fz) <= float(meta["core_size"]) / 2 - FAR_INNER_RING_M
    far = np.where(inner, far + FAR_INNER_DROP_M + FAR_CANOPY_M, far) - FAR_CANOPY_M
    far = blur(far, FAR_SMOOTH_CELLS)
    splat = np.asarray(Image.open(MAP_DIR / "splat_core.png").convert("RGBA")).astype(np.float64) / 255.0
    if splat.shape[:2] != (cn, cn):
        raise SystemExit(f"splat_core.png hat {splat.shape[:2]}, erwartet {cn} x {cn}")
    pond = json.loads((ROOT / "data/tuning.json").read_text(encoding="utf-8"))["pond"]
    return {"meta": meta, "core": core, "far": far, "splat": splat, "pond": pond,
            "core_size": float(meta["core_size"]), "far_size": float(meta["far_size"])}


def sample_bilinear(grid: np.ndarray, size: float, x: np.ndarray, z: np.ndarray) -> np.ndarray:
    """Raster auf linspace(-size/2, size/2, n) (Zeile = Z, Spalte = X), Randwerte geklemmt. grid darf (n, n, k) sein."""
    n = grid.shape[0]
    fx = np.clip((x + size / 2) / size * (n - 1), 0, n - 1.000001)
    fz = np.clip((z + size / 2) / size * (n - 1), 0, n - 1.000001)
    ix, iz = fx.astype(int), fz.astype(int)
    tx, tz = fx - ix, fz - iz
    if grid.ndim == 3:
        tx, tz = tx[..., None], tz[..., None]
    a = grid[iz, ix] * (1 - tx) + grid[iz, ix + 1] * tx
    b = grid[iz + 1, ix] * (1 - tx) + grid[iz + 1, ix + 1] * tx
    return a * (1 - tz) + b * tz


def _cubic_w(t: np.ndarray) -> list[np.ndarray]:
    """Catmull-Rom-Gewichte fuer die vier Nachbarn -1, 0, 1, 2."""
    t2, t3 = t * t, t * t * t
    return [(-t3 + 2 * t2 - t) / 2, (3 * t3 - 5 * t2 + 2) / 2, (-3 * t3 + 4 * t2 + t) / 2, (t3 - t2) / 2]


def sample_bicubic(grid: np.ndarray, size: float, x: np.ndarray, z: np.ndarray) -> np.ndarray:
    """Wie sample_bilinear, aber Catmull-Rom (glatte Hoehenlinien auf dem groben Fernraster)."""
    n = grid.shape[0]
    fx = np.clip((x + size / 2) / size * (n - 1), 0, n - 1.000001)
    fz = np.clip((z + size / 2) / size * (n - 1), 0, n - 1.000001)
    ix, iz = np.floor(fx).astype(int), np.floor(fz).astype(int)
    wx, wz = _cubic_w(fx - ix), _cubic_w(fz - iz)
    out = np.zeros_like(fx)
    for j in range(4):
        rz = np.clip(iz + j - 1, 0, n - 1)
        row = np.zeros_like(fx)
        for i in range(4):
            row += wx[i] * grid[rz, np.clip(ix + i - 1, 0, n - 1)]
        out += wz[j] * row
    return out


def smoothstep(e0: float, e1: float, v: np.ndarray) -> np.ndarray:
    t = np.clip((v - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


def blur(a: np.ndarray, sigma: float) -> np.ndarray:
    """Separierbarer Gauss (Rand gespiegelt), nur numpy."""
    if sigma <= 0:
        return a
    r = max(1, int(math.ceil(sigma * 3)))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    for axis in (0, 1):
        pad = [(0, 0)] * a.ndim
        pad[axis] = (r, r)
        p = np.pad(a, pad, mode="reflect")
        acc = np.zeros_like(a)
        for i, w in enumerate(k):
            acc += w * np.take(p, range(i, i + a.shape[axis]), axis=axis)
        a = acc
    return a


def world_height(w: dict, x: np.ndarray, z: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Bodenhoehe in m: Kern im Kernquadrat, sonst Fernraster ohne Kronendach, Stufe an der Grenze ausgeglichen.
    Gibt (Hoehe, Kern-Maske) zurueck."""
    half = w["core_size"] / 2
    in_core = (np.abs(x) <= half) & (np.abs(z) <= half)
    h_core = sample_bilinear(w["core"], w["core_size"], x, z)
    far = lambda xx, zz: sample_bicubic(w["far"], w["far_size"], xx, zz)  # noqa: E731  (schon ohne Kronendach)
    h_far = far(x, z)
    # naechster Punkt auf dem Kernrand und Stufe dort, nach aussen weich auslaufend
    cx, cz = np.clip(x, -half, half), np.clip(z, -half, half)
    dist = np.hypot(x - cx, z - cz)
    near = ~in_core & (dist < SEAM_FEATHER_M)
    if near.any():
        step = sample_bilinear(w["core"], w["core_size"], cx[near], cz[near]) - far(cx[near], cz[near])
        h_far[near] += step * (1 - smoothstep(0, SEAM_FEATHER_M, dist[near]))
    return np.where(in_core, h_core, h_far), in_core


# ---------------------------------------------------------------- Papier
def value_noise(shape: tuple[int, int], cells: int, rng: np.random.Generator) -> np.ndarray:
    """Glatter Wertrausch 0..1 mit etwa `cells` Zellen ueber die Bildbreite."""
    g = rng.random((cells + 3, cells + 3))
    h, wdt = shape
    ys = np.linspace(0, cells, h, endpoint=False)[:, None] + np.zeros((1, wdt))
    xs = np.linspace(0, cells, wdt, endpoint=False)[None, :] + np.zeros((h, 1))
    size = float(cells + 2)   # Raster auf linspace(-size/2, size/2, cells + 3)
    return sample_bicubic(g, size, xs + 1 - size / 2, ys + 1 - size / 2)


def fbm(shape: tuple[int, int], base: int, octaves: int, rng: np.random.Generator) -> np.ndarray:
    acc, amp, tot = np.zeros(shape), 1.0, 0.0
    for o in range(octaves):
        acc += amp * value_noise(shape, base * 2 ** o, rng)
        tot += amp
        amp *= 0.5
    return acc / tot


def paper_layer(n: int, rng: np.random.Generator) -> tuple[np.ndarray, np.ndarray]:
    """Papierfarbe (n, n, 3) und Abdunklungsfaktor fuer den Rand (n, n)."""
    mottle = fbm((n, n), 3, 5, rng)                                   # grossflaechig fleckig
    fine = value_noise((n, n), 90, rng)                               # Fasern / Koernung
    col = PAPER[None, None] * (0.985 + 0.055 * (mottle[..., None] - 0.5) + 0.02 * (fine[..., None] - 0.5))
    # ein paar blasse Flecken (Wasser/Kaffee), sehr dezent
    yy, xx = np.mgrid[0:n, 0:n] / n
    for _ in range(5):
        cx, cy, r = rng.uniform(0.1, 0.9), rng.uniform(0.1, 0.9), rng.uniform(0.05, 0.14)
        d = np.hypot(xx - cx, yy - cy) / r
        wob = 1 + 0.12 * (value_noise((n, n), 12, rng) - 0.5)
        d = d * wob
        spot = (1 - smoothstep(0.75, 1.0, d)) * 0.022 + np.exp(-((d - 0.96) / 0.05) ** 2) * 0.03
        col = col * (1 - spot[..., None]) + PAPER_DARK[None, None] * spot[..., None]
    # Rand: Abstand zur naechsten Kante (0 = Kante), unregelmaessig
    edge = np.minimum(np.minimum(xx, 1 - xx), np.minimum(yy, 1 - yy))
    edge = edge + 0.012 * (value_noise((n, n), 25, rng) - 0.5)
    vign = (1 - smoothstep(0.0, 0.11, edge)) * VIGNETTE + (1 - smoothstep(0.0, 0.012, edge)) * 0.10
    return col, np.clip(vign, 0, 0.45)


# ---------------------------------------------------------------- Zeichnen
def contour_alpha(h: np.ndarray, grad_px: np.ndarray, interval: float, width_px: float) -> np.ndarray:
    """Weiche Hoehenlinien aus dem Hoehenfeld: Abstand zur naechsten Linie in Pixeln = |dh| / |grad h|."""
    dh = np.abs(h - np.round(h / interval) * interval)
    d_px = dh / np.maximum(grad_px, 1e-3)
    return np.clip(width_px / 2 + 0.5 - d_px, 0, 1)


def draw_road(n: int, ss: int, road: np.ndarray, to_px) -> tuple[np.ndarray, np.ndarray]:
    """Weg als (Rand-Maske, Strich-Maske) 0..1 in Bildaufloesung n; intern 4-fach gezeichnet fuer Kantenglaettung."""
    k = 4
    big = n * k
    casing = Image.new("L", (big, big), 0)
    dash = Image.new("L", (big, big), 0)
    pts = [(u * k, v * k) for u, v in to_px(road[:, 0], road[:, 2])]
    dc, dd = ImageDraw.Draw(casing), ImageDraw.Draw(dash)
    wc = max(1, round(ROAD_CASING_W * ss * k))
    wl = max(1, round(ROAD_LINE_W * ss * k))
    dc.line(pts, fill=255, width=wc, joint="curve")
    for p in (pts[0], pts[-1]):
        dc.ellipse([p[0] - wc / 2, p[1] - wc / 2, p[0] + wc / 2, p[1] + wc / 2], fill=255)
    # Strichmuster nach Weglaenge in Metern
    seg = np.hypot(np.diff(road[:, 0]), np.diff(road[:, 2]))
    s = np.concatenate([[0.0], np.cumsum(seg)])
    period = ROAD_DASH_M + ROAD_GAP_M
    start = 0.0
    while start < s[-1]:
        a, b = start, min(start + ROAD_DASH_M, s[-1])
        ts = np.linspace(a, b, max(2, int((b - a) / 1.0) + 2))
        xs, zs = np.interp(ts, s, road[:, 0]), np.interp(ts, s, road[:, 2])
        dd.line([(u * k, v * k) for u, v in to_px(xs, zs)], fill=255, width=wl, joint="curve")
        start += period
    out = []
    for im in (casing, dash):
        out.append(np.asarray(im.resize((n, n), Image.Resampling.BOX)).astype(np.float64) / 255.0)
    return out[0], out[1]


def render(w: dict, size_m: float, px: int, ss: int, seed: int) -> tuple[Image.Image, dict]:
    rng = np.random.default_rng(seed)
    n = px * ss
    mpp = size_m / n                                                   # Meter pro (Rechen-)Pixel
    c = (np.arange(n) + 0.5) * mpp - size_m / 2
    X, Z = np.meshgrid(c, c)                                           # Zeile = Z (oben Norden), Spalte = X

    def to_px(x, z):
        return list(zip(((np.asarray(x) + size_m / 2) / mpp).tolist(), ((np.asarray(z) + size_m / 2) / mpp).tolist()))

    H, in_core = world_height(w, X, Z)
    Hs = blur(H, sigma=max(0.6, CONTOUR_SMOOTH_M / mpp))               # gegen Treppchen in den Linien
    gz, gx = np.gradient(Hs, mpp)                                      # m pro m
    grad_px = np.hypot(gx, gz) * mpp                                   # m pro Pixel
    Hsh = blur(H, sigma=max(0.6, SHADE_SMOOTH_M / mpp))
    sgz, sgx = np.gradient(Hsh, mpp)

    # --- Bodenbedeckung
    sp = sample_bilinear(w["splat"], w["core_size"], X, Z)
    sp = np.where(in_core[..., None], sp, np.array([0.0, 0.0, 1.0, 0.0]))
    sp = sp / np.maximum(sp.sum(-1, keepdims=True), 1e-6)
    sp = np.stack([blur(sp[..., i], 1.0) for i in range(4)], -1)
    tint = (sp[..., 0:1] * TINT_MEADOW + sp[..., 1:2] * TINT_DIRT + sp[..., 2:3] * TINT_FOREST + sp[..., 3:4] * TINT_ROCK)

    paper, vign = paper_layer(n, rng)
    col = paper * (1 - TINT_STRENGTH) + tint * TINT_STRENGTH * (paper / PAPER)

    # Wald nicht ganz gleichmaessig: lockere Bestaende und dichtere Flecken (gross, leise)
    forest = sp[..., 2]
    patch = fbm((n, n), max(4, int(size_m / FOREST_PATCH_M)), 3, rng)
    dens = (smoothstep(0.45, 0.75, patch) * FOREST_PATCH_A * forest)[..., None]
    col = col * (1 - dens) + FOREST_DENSE * (paper / PAPER) * dens

    # --- Schummerung (Licht aus Nordwest: Richtung -X, -Z)
    az = math.radians(SHADE_LIGHT_AZ_DEG)
    el = math.radians(SHADE_LIGHT_EL_DEG)
    lx, lz, ly = math.sin(az) * math.cos(el), -math.cos(az) * math.cos(el), math.sin(el)
    nx, nz, ny = -sgx * SHADE_Z, -sgz * SHADE_Z, np.ones_like(sgx)
    shade = (nx * lx + nz * lz + ny * ly) / np.sqrt(nx * nx + nz * nz + ny * ny)
    rel = shade / ly - 1.0                                             # 0 = flach
    col = col * np.clip(1 + SHADE_STRENGTH * rel, 0.6, 1.15)[..., None]

    # --- Weiher
    pond = w["pond"]
    pcx, pcz = pond["center_xz"]
    psx, psz = pond["size_m"]
    dx, dz = pond["deepest_xz"]
    level = float(sample_bilinear(w["core"], w["core_size"], np.array([dx]), np.array([dz]))[0]) + float(pond["depth_m"])
    rect = (np.abs(X - pcx) <= psx / 2) & (np.abs(Z - pcz) <= psz / 2)
    wet = (rect & (H < level)).astype(np.float64)
    water = smoothstep(0.3, 0.7, blur(wet, 0.5 * ss))
    # Uferlinie: dunkler Saum von WATER_SHORE_M Breite ausserhalb der Wasserflaeche (die Flaeche ist klein,
    # so bleibt der Weiher auf der Karte als Punkt mit Rand lesbar)
    shore = smoothstep(0.04, 0.2, blur(wet, max(0.6, WATER_SHORE_M / mpp)))
    shore = np.clip(shore - water, 0, 1)

    # --- Hoehenlinien (nicht im Wasser)
    major = contour_alpha(Hs, grad_px, CONTOUR_MAJOR_M, CONTOUR_MAJOR_W * ss) * CONTOUR_MAJOR_A
    minor = contour_alpha(Hs, grad_px, CONTOUR_MINOR_M, CONTOUR_MINOR_W * ss) * CONTOUR_MINOR_A
    near_major = np.abs(Hs - np.round(Hs / CONTOUR_MAJOR_M) * CONTOUR_MAJOR_M) < CONTOUR_MINOR_M / 2
    lines = np.where(near_major, major, minor) * (1 - water)
    col = col * (1 - lines[..., None]) + CONTOUR * (paper / PAPER) * lines[..., None]


    # --- Weg
    road = np.asarray(w["meta"]["road"], np.float64)
    casing, dash = draw_road(n, ss, road, to_px)
    cas = (casing * 0.8)[..., None]                                    # heller Saum, hebt den Weg vom Wald ab
    col = col * (1 - cas) + ROAD_CASING * (paper / PAPER) * cas
    solid = (dash * 0.9)[..., None]                                    # dunkle Striche
    col = col * (1 - solid) + ROAD_LINE * solid

    # --- Weiher zuletzt (liegt in der Kehre direkt am Weg; der Wegsaum darf ihn nicht zudecken)
    sh = (shore * 0.85)[..., None]
    col = col * (1 - sh) + WATER_SHORE * sh
    wt = water[..., None]
    col = col * (1 - wt) + WATER * (paper / PAPER) * wt

    # --- Rand abdunkeln, Koernung
    col = col * (1 - vign[..., None]) + PAPER_DARK * 0.85 * vign[..., None]
    col = col + (rng.random((n, n, 1)) - 0.5) * 3.0
    img = Image.fromarray(np.clip(np.round(col), 0, 255).astype(np.uint8), "RGB")
    if ss > 1:
        img = img.resize((px, px), Image.Resampling.LANCZOS)

    stats = {
        "m_per_px": size_m / px,
        "height_at_center_m": float(world_height(w, np.array([0.0]), np.array([0.0]))[0][0]),
        "height_max_m": float(H.max()), "height_min_m": float(H.min()),
        "pond_level_m": level, "pond_px": ((pcx + size_m / 2) / size_m * px, (pcz + size_m / 2) / size_m * px),
        "tower_px": (size_m / 2 / size_m * px, size_m / 2 / size_m * px),
        "highest_px": tuple(float(v) / ss for v in np.unravel_index(np.argmax(np.where(np.hypot(X, Z) < 200, Hs, -1e9)), Hs.shape)[::-1]),
        "water_px_count": float(water.sum()) / (ss * ss),
    }
    return img, stats


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", required=True, help="Ziel-PNG")
    ap.add_argument("--size-m", type=float, default=2400.0, help="Kantenlaenge des Ausschnitts in Metern (Mitte = Turm)")
    ap.add_argument("--px", type=int, default=1024, help="Kantenlaenge des Bildes in Pixeln")
    ap.add_argument("--ss", type=int, default=2, help="Ueberabtastung (Kantenglaettung), 1..4")
    ap.add_argument("--seed", type=int, default=7, help="Seed fuer Papier und Waldstruktur")
    a = ap.parse_args()
    world = load_world()
    img, st = render(world, a.size_m, a.px, max(1, min(4, a.ss)), a.seed)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    img.save(out)
    print(f"{out}: {a.px} x {a.px} px, {a.size_m:.0f} m, {st['m_per_px']:.4f} m/px")
    print(f"  Turm (0, 0) -> Pixel {st['tower_px'][0]:.1f}/{st['tower_px'][1]:.1f}, Hoehe dort {st['height_at_center_m']:.2f} m")
    print(f"  hoechster Punkt im Umkreis 200 m -> Pixel {st['highest_px'][0]:.1f}/{st['highest_px'][1]:.1f}")
    print(f"  Weiher Mitte -> Pixel {st['pond_px'][0]:.1f}/{st['pond_px'][1]:.1f}, Pegel {st['pond_level_m']:.2f} m, "
          f"Wasserflaeche ~{st['water_px_count']:.0f} px")
    print(f"  Hoehen im Ausschnitt {st['height_min_m']:.1f} .. {st['height_max_m']:.1f} m")


if __name__ == "__main__":
    main()
