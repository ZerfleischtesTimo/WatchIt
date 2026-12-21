#!/usr/bin/env python3
"""Erzeugt die QUELLDATEN der fixen Karte 'Kettle Ridge' (einmalig; danach werden Szenen im Editor gepflegt).
Ausgabe nach godot/assets/map/:
  heights_core.bin  float32 LE, CORE_N x CORE_N, Hoehe in m (Kernbereich 640 x 640 m um den Turm)
  heights_far.bin   float32 LE, FAR_N x FAR_N (Fernbereich 6 x 6 km, grob)
  splat_core.png    RGBA8: R Gras, G Erde/Weg, B Nadelstreu, A Fels
  map.json          Metadaten, Weg-Spline (mit Hoehe), Platzierungen (Baeume, Felsen, Buesche, Masten, Props), Kameras, POIs
Koordinaten = Godot: X Ost, Y oben, Z Sued (Norden = -Z). Turm-Fuss bei (0, SUMMIT, 0).
Aufruf: python3 tools/world/gen_map_source.py"""
import json, math
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
from scipy.ndimage import uniform_filter1d, gaussian_filter

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "godot/assets/map"; OUT.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(1971)   # fester Seed -> deterministisch, Ergebnis wird eingecheckt
SUMMIT = 32.0
CORE = 640.0; CORE_N = 513; FAR = 6000.0; FAR_N = 321

def value_noise(x, z, freq, seed):
    """Glatter 2D-Value-Noise (vektorisiert)."""
    r = np.random.default_rng(seed); g = r.random((258, 258))
    fx = x * freq + 128.0; fz = z * freq + 128.0
    ix = np.floor(fx).astype(int) % 257; iz = np.floor(fz).astype(int) % 257
    tx = fx - np.floor(fx); tz = fz - np.floor(fz)
    sx = tx * tx * (3 - 2 * tx); sz = tz * tz * (3 - 2 * tz)
    a = g[iz, ix]; b = g[iz, ix + 1]; c = g[iz + 1, ix]; d = g[iz + 1, ix + 1]
    return (a * (1 - sx) + b * sx) * (1 - sz) + (c * (1 - sx) + d * sx) * sz

def fbm(x, z, base, octaves, seed):
    v = 0; amp = 1; f = base; tot = 0
    for o in range(octaves):
        v = v + amp * (value_noise(x, z, f, seed + o) * 2 - 1); tot += amp; amp *= 0.5; f *= 2.03
    return v / tot

def smooth(t): t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)

def base_height(x, z):
    r = np.hypot(x, z)
    hill = SUMMIT * (1 - smooth((r - 16) / 105.0))
    # sanfte Taeler/Ruecken + Bergzug im Norden (-Z)
    rolling = fbm(x, z, 1 / 140.0, 4, 10) * 9.0 + fbm(x, z, 1 / 35.0, 2, 30) * 1.2
    north = np.clip(-z - 350, 0, None) * 0.09 + np.clip(-z - 1500, 0, None) * 0.35
    lake = -6.0 * np.exp(-(((x - 520) / 160) ** 2 + ((z + 80) / 120) ** 2))   # Seebecken im Osten
    falloff = smooth((r - 18) / 30.0)   # Kuppe selbst bleibt glatt
    return hill + rolling * falloff + north + lake

# ---------------------------------------------------------------- Weg (Catmull-Rom, Serpentine auf der Suedflanke)
CTRL = np.array([(30, 300), (-20, 230), (-70, 175), (-35, 128), (52, 108), (70, 82), (40, 62), (-38, 58), (-52, 40),
                 (-30, 26), (-12, 19), (-5, 13)], float)   # (x, z) ; z positiv = Sueden
def catmull(p, n_per=40):
    pts = []
    P = np.vstack([p[0], p, p[-1]])
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for t in np.linspace(0, 1, n_per, endpoint=False):
            t2, t3 = t * t, t * t * t
            pts.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    pts.append(p[-1]); return np.array(pts)
road = catmull(CTRL)
# auf ~1 m Abstand neu abtasten
seg = np.linalg.norm(np.diff(road, axis=0), axis=1); s = np.concatenate([[0], np.cumsum(seg)])
L = s[-1]; ss = np.linspace(0, L, int(L))
road = np.stack([np.interp(ss, s, road[:, 0]), np.interp(ss, s, road[:, 1])], 1)
rh = base_height(road[:, 0], road[:, 1])
rh = uniform_filter1d(rh, size=31, mode="nearest")           # Weg glaetten (keine Buckel)
rh[-1] = SUMMIT
MAXG = 0.11                                                   # max. 11 % Steigung (Pickup-tauglich), Ein-/Abtrag im Gelaende
for i in range(len(rh) - 2, -1, -1):
    rh[i] = min(max(rh[i], rh[i + 1] - MAXG), rh[i + 1] + MAXG)
for i in range(1, len(rh)):
    rh[i] = min(max(rh[i], rh[i - 1] - MAXG), rh[i - 1] + MAXG)
rh = uniform_filter1d(rh, size=9, mode="nearest")
grade = np.abs(np.diff(rh)) / 1.0
road_tree = cKDTree(road)

def road_blend(x, z):
    d, i = road_tree.query(np.stack([x.ravel(), z.ravel()], 1))
    d = d.reshape(x.shape); i = i.reshape(x.shape)
    w = 1 - smooth((d - 3.2) / 6.5)
    return w, rh[i], d

def final_height(x, z):
    h = base_height(x, z)
    w, hr, d = road_blend(x, z)
    h = h * (1 - w) + (hr - 0.05) * w
    r = np.hypot(x, z)
    flat = 1 - smooth((r - 15) / 5.0)                          # ebene Gipfel-Lichtung
    h = h * (1 - flat) + (SUMMIT + fbm(x, z, 1 / 9.0, 2, 77) * 0.25) * flat
    return h, d

# ---------------------------------------------------------------- Kern-Heightmap + Splat
lin = np.linspace(-CORE / 2, CORE / 2, CORE_N)
X, Z = np.meshgrid(lin, lin)
H, RD = final_height(X, Z)
H = H.astype(np.float32)
H.tofile(OUT / "heights_core.bin")
cell = CORE / (CORE_N - 1)
gz, gx = np.gradient(H, cell); slope = np.degrees(np.arctan(np.hypot(gx, gz)))
r = np.hypot(X, Z)
n1 = fbm(X, Z, 1 / 18.0, 3, 5); n2 = fbm(X, Z, 1 / 6.0, 2, 6)
grass = np.clip(1 - smooth((r - 17 - n1 * 4) / 6), 0, 1) + np.clip(n1 - 0.25, 0, 1) * 1.5
dirt = np.clip(1 - smooth((r - 6.5 - n2 * 1.5) / 2.5), 0, 1)                  # Trampelflaeche am Turmfuss
dirt = np.maximum(dirt, 1 - smooth((RD - 2.8) / 1.5))                        # unter dem Weg
needles = np.clip(smooth((r - 15) / 8) - grass * 0.6, 0, 1)
rock = smooth((slope - 32) / 10) * (1 - dirt) + np.clip(n2 - 0.55, 0, 1) * (r > 12) * (r < 24) * 2.0   # Felsnasen auf der Kuppe
S = np.stack([grass, dirt, needles, rock], -1)
S = np.clip(S, 0, None); S = S / np.maximum(S.sum(-1, keepdims=True), 1e-4)
S = gaussian_filter(S, sigma=(0.8, 0.8, 0))
Image.fromarray((np.clip(S, 0, 1) * 255).astype(np.uint8), "RGBA").save(OUT / "splat_core.png")

# ---------------------------------------------------------------- Fern-Heightmap (Kronendach-Look: +12 m Waldhoehe ab 360 m)
flin = np.linspace(-FAR / 2, FAR / 2, FAR_N); FX, FZ = np.meshgrid(flin, flin)
rid = 1 - np.abs(fbm(FX, FZ, 1 / 650.0, 5, 91))                        # Grat-Noise (scharfe Kaemme)
ridge = smooth((-FZ - 1300) / 1500.0) * (120 + rid ** 2.2 * 420)          # Bergkette im Norden mit Gipfeln und Graten
side = smooth((np.abs(FX) - 1400) / 1300.0) * (90 + fbm(FX, FZ, 1 / 500.0, 3, 92) * 70)      # Huegelzuege Ost/West
FH = base_height(FX, FZ) - np.clip(-FZ - 350, 0, None) * 0.09 + fbm(FX, FZ, 1 / 600.0, 3, 90) * 25 + ridge + side
mask = np.hypot(FX, FZ) > CORE / 2 - 20
FH = np.where(mask, FH + 10.0, FH - 30.0).astype(np.float32)     # innen absenken (Kern liegt darueber)
FH.tofile(OUT / "heights_far.bin")

# ---------------------------------------------------------------- Platzierungen
def h_at(x, z):
    return float(final_height(np.array([[x]]), np.array([[z]]))[0][0, 0])
trees = {"FirA": [], "FirB": [], "FirC": []}
sp = 2.55; coords = np.arange(-CORE / 2 + 4, CORE / 2 - 4, sp)   # dichter Tannenwald
for x0 in coords:
    for z0 in coords:
        x = x0 + rng.uniform(-1.0, 1.0); z = z0 + rng.uniform(-1.0, 1.0); rr = math.hypot(x, z)
        if rr < 17.5 or rr > CORE / 2 - 6: continue
        d, _ = road_tree.query((x, z))
        if d < 4.6: continue
        if rng.random() < 0.03: continue
        if rr < 34 and rng.random() < 0.5: continue
        k = "FirA" if rng.random() < 0.5 else ("FirB" if rng.random() < 0.55 else "FirC")
        # Kuppenrand: niedriger Jungwuchs, damit der Blick vom Balkon ueber die Kronen geht
        sc = (0.35 + 0.55 * min(1.0, (rr - 17) / 40.0)) * rng.uniform(0.85, 1.15) if rr < 57 else rng.uniform(0.8, 1.25)
        trees[k].append([round(x, 2), round(h_at(x, z) - 0.15, 2), round(z, 2), round(rng.uniform(0, math.tau), 3), round(sc, 2)])
rocks = []
for (x, z, sc) in [(9, 6, 1.4), (-10, -5, 1.0), (7, -9, 0.8), (-12.5, 4, 1.5), (13, -2, 0.9), (4, 13.5, 1.1), (-6, 12.5, 0.7)]:
    rocks.append(["RockB", x, h_at(x, z) - 0.25, z, float(rng.uniform(0, 6.28)), sc])
for i in range(160):
    a = rng.uniform(0, math.tau); rr = rng.uniform(16, 300); x, z = math.cos(a) * rr, math.sin(a) * rr
    if road_tree.query((x, z))[0] < 4: continue
    rocks.append(["RockA" if rng.random() < 0.7 else "RockB", round(x, 2), round(h_at(x, z) - 0.15, 2), round(z, 2), round(float(rng.uniform(0, 6.28)), 2), round(float(rng.uniform(0.5, 1.8)), 2)])
bushes = []
for i in range(1400):
    a = rng.uniform(0, math.tau); rr = rng.uniform(13, 260); x, z = math.cos(a) * rr, math.sin(a) * rr
    d = road_tree.query((x, z))[0]
    if d < 3.1: continue
    if d > 9 and rr > 24 and rng.random() < 0.8: continue    # Unterholz vor allem an Weg- und Lichtungsraendern
    bushes.append([round(x, 2), round(h_at(x, z) - 0.05, 2), round(z, 2), round(float(rng.uniform(0, 6.28)), 2), round(float(rng.uniform(0.6, 1.4)), 2)])
# Strommasten entlang des Weges (alle ~45 m, 5 m neben dem Weg) bis zur Lichtung
poles = []
idx = list(range(len(road) - 1, 0, -45))
for i in idx[:9]:
    p = road[i]; t = road[min(i + 1, len(road) - 1)] - road[max(i - 1, 0)]; t = t / (np.linalg.norm(t) + 1e-6)
    nrm = np.array([t[1], -t[0]]); q = p + nrm * 5.0
    poles.append([round(float(q[0]), 2), round(h_at(*q) - 0.2, 2), round(float(q[1]), 2), round(math.atan2(t[0], t[1]), 3)])
rc = road[-28]
cams = {
    "Cam_Game_Road":     {"pos": [float(rc[0]), float(rh[-28]) + 1.62, float(rc[1])], "look": [0, SUMMIT + 7.0, 0], "fov": 75},
    "Cam_Game_Clearing": {"pos": [-9.5, SUMMIT + 1.62, 12.0], "look": [0, SUMMIT + 6.5, 0], "fov": 75},
    "Cam_Balcony_View":  {"pos": [0.0, SUMMIT + 9.05 + 1.62, -3.2], "look": [-60, SUMMIT + 2.0, -400], "fov": 75},
    "Cam_Hero":          {"pos": [46.0, SUMMIT + 18.0, 74.0], "look": [0, SUMMIT + 7.0, 0], "fov": 30},
    "Cam_Menu":          {"pos": [-34.0, SUMMIT + 3.5, 30.0], "look": [4, SUMMIT + 9.5, -2], "fov": 50},
}
pois = {"tower": [0, SUMMIT, 0], "pickup_wreck": [float(road[180][0] + 4.5), h_at(road[180][0] + 4.5, road[180][1]), float(road[180][1])],
        "landing_zone": [6.0, SUMMIT, -8.0], "fire_demo": [-520.0, float(base_height(np.array([-520.0]), np.array([-1100.0]))[0]), -1100.0]}
grass = []
for i in range(9000):
    a = rng.uniform(0, math.tau); rr = rng.uniform(5.5, 70); x, z = math.cos(a) * rr, math.sin(a) * rr
    d = road_tree.query((x, z))[0]
    near_edge = 2.4 < d < 5.5
    if rr > 18 and not near_edge: continue
    if rr < 6.5 or d < 2.4: continue
    grass.append([round(x, 2), round(h_at(x, z) - 0.03, 2), round(z, 2), round(float(rng.uniform(0, 6.28)), 2), round(float(rng.uniform(0.45, 0.95)), 2)])
meta = {"grass": grass, "summit": SUMMIT, "core_size": CORE, "core_n": CORE_N, "far_size": FAR, "far_n": FAR_N,
        "road": [[round(float(a), 2), round(float(h) + 0.06, 2), round(float(b), 2)] for (a, b), h in zip(road, rh)],
        "road_width": 4.6, "road_max_grade": round(float(grade.max()), 3),
        "trees": trees, "rocks": rocks, "bushes": bushes, "poles": poles, "cameras": cams, "pois": pois}
(OUT / "map.json").write_text(json.dumps(meta), encoding="utf-8")
print(f"Weg {L:.0f} m, max. Steigung {grade.max()*100:.1f} %, Baeume {sum(len(v) for v in trees.values())}, Felsen {len(rocks)}, Buesche {len(bushes)}, Masten {len(poles)}")
