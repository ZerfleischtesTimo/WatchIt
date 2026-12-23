"""Erzeugt alle Oberflaechen-Texturen selbst (numpy + Pillow, keine Fremdquellen): godot/assets/textures/surf/<name>_{albedo,normal,orm}.png
und die Mittelwerte in godot/assets/textures/surf/surfaces.json. Aufruf: python tools/textures/gen_surfaces.py [--only=wood,bark] [--sheet=<png>]
albedo = neutraler Farbfaktor (die Farbe kommt aus data/palette.json), kachelbar; normal = OpenGL (+Y oben); orm = AO, Rauheit, Metall.
Maserung und Rindenrisse laufen entlang U (waagrecht). Eine Kachel ist tile_m Meter gross (SURFACES)."""
import json, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "godot/assets/textures/surf"
N = 1024

def smooth(t): return t * t * t * (t * (t * 6 - 15) + 10)
def step(a, b, x): return smooth(np.clip((x - a) / (b - a), 0, 1))
def norm(h): return (h - h.min()) / max(h.max() - h.min(), 1e-9)

def vnoise(rng, fu, fv, u=None, v=None):
    """Kachelbares Wertrauschen, fu x fv Zellen; u, v optional verzerrte Koordinaten 0..1."""
    if u is None: v, u = np.meshgrid(np.arange(N) / N, np.arange(N) / N, indexing="ij")
    g = rng.random((fv, fu)); x = u * fu; y = v * fv
    xi = np.floor(x).astype(int); yi = np.floor(y).astype(int); fx = smooth(x - xi); fy = smooth(y - yi)
    a = g[yi % fv, xi % fu]; b = g[yi % fv, (xi + 1) % fu]; c = g[(yi + 1) % fv, xi % fu]; d = g[(yi + 1) % fv, (xi + 1) % fu]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy

def fbm(rng, fu, fv, oct=4, gain=0.5, u=None, v=None):
    s = 0; a = 1; t = 0
    for i in range(oct): s = s + a * vnoise(rng, fu << i, fv << i, u, v); t += a; a *= gain
    return s / t

def grid(): v, u = np.meshgrid(np.arange(N) / N, np.arange(N) / N, indexing="ij"); return u, v

def worley(rng, n, u, v, stretch=1):
    """Kachelbar: Abstand zum naechsten und zweitnaechsten Punkt (Zelleinheiten) und Zufallswert der Zelle. n Zellen in v, n*stretch... in u."""
    nu = max(1, int(round(n / stretch))); pts = rng.random((n, nu, 2)); val = rng.random((n, nu)); x = u * nu; y = v * n
    xi = np.floor(x).astype(int); yi = np.floor(y).astype(int); d1 = np.full(u.shape, 9.0); d2 = d1.copy(); cid = np.zeros(u.shape)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            p = pts[(yi + oy) % n, (xi + ox) % nu]; w = val[(yi + oy) % n, (xi + ox) % nu]
            d = np.hypot(xi + ox + p[..., 0] - x, yi + oy + p[..., 1] - y); near = d < d1
            d2 = np.where(near, d1, np.minimum(d2, d)); cid = np.where(near, w, cid); d1 = np.where(near, d, d1)
    return d1, d2, cid

def mix(a, b, t): return np.asarray(a)[None, None, :] * (1 - t[..., None]) + np.asarray(b)[None, None, :] * t[..., None]

# --- Oberflaechen: geben (rgb 0..1 linear gedacht als Faktor, hoehe 0..1, rauheit 0..1, hoehen-staerke) zurueck -----------------
def _grain(rng, knots, warp=0.018, rings=26):
    """Holzbild laengs U: Jahrringlinien mit Aesten, die die Linien verdraengen."""
    u, v = grid(); w = v + warp * (fbm(rng, 2, 3, 3) - 0.5) * 2; k = np.zeros_like(u); core = np.zeros_like(u)
    for _ in range(knots):
        cu, cv, r = rng.random(), rng.random(), rng.uniform(0.012, 0.026)
        du = (u - cu + 0.5) % 1 - 0.5; dv = (v - cv + 0.5) % 1 - 0.5; d = np.hypot(du * 0.42, dv) / r
        w = w + np.sign(dv) * r * 0.9 * np.exp(-(d * 0.5) ** 2); k = np.maximum(k, np.exp(-(d * 0.75) ** 2)); core = np.maximum(core, 1 - step(0.75, 1.1, d))
    base = vnoise(rng, 1, rings, u, w % 1); lines = np.abs(((w * rings + base * 1.6) % 1) - 0.5) * 2
    fib = vnoise(rng, 6, 256, u, w % 1) * 0.6 + vnoise(rng, 14, 512, u, w % 1) * 0.4
    return u, v, w, lines, fib, k, core

def wood(rng):
    u, v, w, lines, fib, k, core = _grain(rng, 5)
    dark = step(0.45, 1.0, lines) * 0.55 + (1 - fib) * 0.35; big = fbm(rng, 2, 5, 3)
    t = np.clip(dark * 0.75 + (big - 0.5) * 0.5 + k * 0.45, 0, 1)
    rgb = mix((1.0, 0.985, 0.95), (0.60, 0.50, 0.40), t); rgb = rgb * (1 - core * 0.45)[..., None]
    h = 0.6 - dark * 0.35 + (fib - 0.5) * 0.25 + core * 0.2
    return rgb, h, 0.72 + dark * 0.2, 2.2

def wood_old(rng):
    """Verwittert: ausgewaschene Fasern stehen vor, Laengsrisse, graue und warme Flecken."""
    u, v, w, lines, fib, k, core = _grain(rng, 4, 0.024, 20)
    crack = np.zeros_like(u); a = vnoise(rng, 3, 64, u, w % 1); b = vnoise(rng, 4, 3); crack = step(0.84, 0.95, a) * step(0.42, 0.7, b)
    dark = step(0.4, 1.0, lines) * 0.6 + (1 - fib) * 0.45; grey = fbm(rng, 3, 4, 4); stain = step(0.55, 0.8, fbm(rng, 2, 6, 4))
    rgb = mix((1.0, 0.98, 0.95), (0.50, 0.43, 0.37), np.clip(dark * 0.8 + k * 0.4, 0, 1)); rgb = rgb * mix((1, 1, 1), (0.88, 0.90, 0.90), step(0.40, 0.75, grey))
    rgb = rgb * mix((1, 1, 1), (0.74, 0.64, 0.54), stain * 0.6) * (1 - crack * 0.52)[..., None] * (1 - core * 0.35)[..., None]
    return rgb, 0.65 - dark * 0.45 - crack * 0.6 + (fib - 0.5) * 0.35, 0.86 + dark * 0.12, 3.4

def paint(rng):
    """Gestrichenes Holz: Pinselzug, Maserung schimmert durch, an Rissen und Raendern abgeblaettert (Holz braun)."""
    u, v, w, lines, fib, k, core = _grain(rng, 3, 0.014, 18)
    brush = vnoise(rng, 3, 150) * 0.6 + vnoise(rng, 5, 330) * 0.4; blot = fbm(rng, 3, 5, 4)
    chipn = fbm(rng, 7, 16, 5, 0.6) * 0.75 + a_lines(lines) * 0.25; top = np.quantile(chipn, .991); chip = step(top, top + .02, chipn); edge = step(top - .03, top, chipn) - chip
    rgb = mix((1.0, 1.0, 1.0), (0.80, 0.78, 0.75), np.clip((blot - 0.35) * 0.9 + (0.5 - brush) * 0.3 + step(0.75, 1, lines) * 0.18, 0, 1))
    woodc = mix((0.88, 0.77, 0.65), (0.68, 0.56, 0.45), np.clip(1 - fib + lines * 0.3, 0, 1))
    rgb = rgb * (1 - chip[..., None]) + woodc * chip[..., None]; rgb = rgb * (1 + edge * 0.05)[..., None]
    h = 0.7 + (brush - 0.5) * 0.14 - step(0.7, 1, lines) * 0.08 - chip * (0.10 + (1 - fib) * 0.08)
    return rgb, h, 0.62 + (blot - 0.5) * 0.2 + chip * 0.28, 2.0
def a_lines(l): return step(0.3, 1.0, l)

def bark(rng):
    """Borke: laengliche Schuppenplatten in zwei Groessen, schmale dunkle Furchen laengs U, darauf blaettrige Lagen und feine Fasern; etwas Flechte."""
    u, v = grid(); wu = u + 0.05 * (fbm(rng, 4, 4, 3) - 0.5); wv = v + 0.05 * (fbm(rng, 3, 5, 4) - 0.5) + 0.022 * (fbm(rng, 9, 14, 3) - 0.5)
    d1, d2, cid = worley(rng, 26, wu, wv, 4.0); f1, f2, fid = worley(rng, 58, wu, wv, 3.2); fray = fbm(rng, 26, 60, 3, 0.6, wu, wv) - 0.5
    furrow = step(0.02, 0.24, d2 - d1 + fray * 0.22); crack = step(0.0, 0.15, f2 - f1 + fray * 0.18); fibre = fbm(rng, 14, 150, 4, 0.62, wu, wv); lay = fbm(rng, 8, 46, 4, 0.6, wu, wv)
    flake = np.modf(lay * 5.0)[0]; edge = step(0.0, 0.25, flake); h = furrow * (0.50 + 0.18 * cid + 0.12 * fid) + crack * furrow * 0.14 + edge * furrow * 0.10 + (fibre - 0.5) * 0.18
    t = np.clip(1 - furrow * (0.60 + 0.20 * crack + 0.20 * edge), 0, 1); rgb = mix((0.92, 0.87, 0.80), (0.42, 0.36, 0.31), t)
    rgb = rgb * mix((1, 1, 1), (0.90, 0.80, 0.70), fid * 0.8) * (0.86 + 0.14 * cid)[..., None] * (0.72 + 0.56 * fibre)[..., None]
    lichen = step(0.60, 0.74, fbm(rng, 6, 7, 5, 0.62) + fray * 0.12) * furrow * (0.55 + 0.45 * fibre); rgb = rgb * (1 - 0.5 * lichen[..., None]) + np.array([0.80, 0.90, 0.70]) * 0.5 * lichen[..., None]
    return rgb, h, 0.92 + 0 * u, 6.0

def bark_birch(rng):
    u, v = grid(); wv = v + 0.01 * (fbm(rng, 3, 3, 3) - 0.5); band = fbm(rng, 28, 5, 3, 0.5, u, wv)
    dash = step(0.70, 0.78, vnoise(rng, 60, 9, u, wv)) * step(0.35, 0.6, vnoise(rng, 9, 6)); scar = step(0.71, 0.80, fbm(rng, 9, 5, 4))
    rgb = mix((1, 0.99, 0.96), (0.80, 0.76, 0.70), band); d = np.clip(dash * 0.8 + scar, 0, 1); rgb = rgb * (1 - 0.80 * d)[..., None]
    return rgb, 0.6 + band * 0.1 - d * 0.35, 0.8 + 0 * u, 2.4

def rock(rng):
    """Fels: gebrochene Flaechen, Schichtung, Risse, helle Flechten."""
    u, v = grid(); wu = u + 0.09 * (fbm(rng, 3, 3, 4) - 0.5); wv = v + 0.09 * (fbm(rng, 3, 3, 4) - 0.5)
    d1, d2, cid = worley(rng, 5, wu, wv); e1, e2, cid2 = worley(rng, 13, wu, wv); big = fbm(rng, 3, 3, 6, 0.55); fine = fbm(rng, 24, 24, 4, 0.6)
    crack = 0.7 * (1 - step(0.0, 0.035, d2 - d1)) * step(0.52, 0.70, fbm(rng, 4, 4, 3)); lay = vnoise(rng, 2, 14, wu, wv)
    h = norm(big * 1.0 + cid * 0.22 + cid2 * 0.10 + lay * 0.18 + fine * 0.22) - crack * 0.30
    t = np.clip(1.0 - norm(h) * 0.85 - (fine - 0.5) * 0.4, 0, 1); rgb = mix((1.0, 0.985, 0.95), (0.55, 0.55, 0.57), t)
    rgb = rgb * mix((1, 1, 1), (1.0, 0.90, 0.78), step(0.5, 0.75, fbm(rng, 4, 3, 4)) * 0.7)
    lich = step(0.63, 0.69, fbm(rng, 7, 7, 5, 0.6)); rgb = rgb * (1 - 0.6 * lich[..., None]) + np.array([0.93, 0.98, 0.82]) * 0.6 * lich[..., None]
    return rgb * (1 - crack * 0.55)[..., None], h, 0.90 - fine * 0.1, 6.0

def metal(rng):
    """Blech: feiner Schliff, Kratzer, Dellen, Schmutz in den Mulden."""
    u, v = grid(); br = vnoise(rng, 4, 420) * 0.6 + vnoise(rng, 8, 512) * 0.4; dent = fbm(rng, 5, 5, 3); dirt = step(0.50, 0.78, fbm(rng, 4, 4, 6, 0.6))
    s = np.zeros_like(u)
    for _ in range(46):
        a = rng.uniform(-0.5, 0.5); cu, cv = rng.random(2); L = rng.uniform(0.03, 0.14); du = (u - cu + 0.5) % 1 - 0.5; dv = (v - cv + 0.5) % 1 - 0.5
        x = du * np.cos(a) + dv * np.sin(a); y = -du * np.sin(a) + dv * np.cos(a); s = np.maximum(s, (np.abs(x) < L) * np.clip(1 - np.abs(y) / 0.0013, 0, 1))
    rgb = mix((0.93, 0.94, 0.95), (0.62, 0.58, 0.53), np.clip(dirt * 0.75 + (br - 0.5) * 0.18, 0, 1)); rgb = np.clip(rgb + 0.16 * s[..., None], 0, 1)
    return rgb, 0.5 + (dent - 0.5) * 0.5 + (br - 0.5) * 0.05 - s * 0.08, 0.42 + dirt * 0.38 + (br - 0.5) * 0.12, 1.6

def rust(rng):
    u, v = grid(); a = fbm(rng, 5, 5, 6, 0.62); b = fbm(rng, 22, 22, 4, 0.6); run = vnoise(rng, 3, 40) * vnoise(rng, 3, 9)
    t = np.clip(a * 1.5 - 0.35 + run * 0.3, 0, 1); rgb = mix((1.0, 0.86, 0.70), (0.46, 0.34, 0.30), t) * (0.74 + 0.5 * b)[..., None]
    return np.clip(rgb, 0, 1), a * 0.5 + b * 0.5, 0.78 + b * 0.2, 3.2

def cloth(rng):
    """Grobes Leinen: Leinwandbindung mit ungleichen Faeden, leichte Falten."""
    u, v = grid(); n = 72; tu = u * n; tv = v * n; over = (np.floor(tu) + np.floor(tv)) % 2; pu = np.sin((tu % 1) * np.pi); pv = np.sin((tv % 1) * np.pi)
    th = np.where(over > 0, pv * (0.6 + 0.4 * pu), pu * (0.6 + 0.4 * pv)); yv = vnoise(rng, 2, n) * 0.5 + vnoise(rng, n, 2) * 0.5; fold = fbm(rng, 3, 3, 4)
    t = np.clip((1 - th) * 0.55 + (0.5 - yv) * 0.45 + (0.5 - fold) * 0.5, 0, 1); rgb = mix((1, 0.99, 0.97), (0.55, 0.52, 0.49), t)
    return rgb, th * 0.5 + fold * 0.9, 0.95 + 0 * u, 2.6

def rope(rng):
    u, v = grid(); d = (u * 16 + v * 4) % 1; tw = np.sin(d * np.pi); f = vnoise(rng, 90, 200, (u + v * .25) % 1, v)
    return mix((1, .98, .94), (.42, .36, .30), np.clip(1 - tw + (f - .5) * .4, 0, 1)), tw + (f - .5) * .2, .95 + 0 * u, 5.0

def shingle(rng):
    """Dachschindeln: 8 Reihen, versetzte, ungleich breite Bretter mit Maserung laengs V, unten dunkle Fuge."""
    u, v = grid(); rows = 8; cols = 10; r = np.floor(v * rows).astype(int); fy = (v * rows) % 1; off = rng.random(rows)[r]
    cut = np.sort(rng.random((rows, cols)) * 0.5 + np.arange(cols)[None, :] + 0.25, axis=1); x = ((u + off) % 1) * cols
    dist = np.full(u.shape, 9.0); idx = np.zeros(u.shape, int)
    for c in range(cols):
        for o in (-cols, 0, cols):
            dd = x - (cut[r, c] + o); m = (dd >= 0) & (dd < 3); less = m & (dd < dist); idx = np.where(less, c, idx); dist = np.minimum(dist, np.abs(dd))
    val = rng.random((rows, cols))[r, idx]; gap = 1 - step(0.02, 0.06, dist); low = step(0.86, 0.99, fy); gr = vnoise(rng, 260, 5) * .6 + vnoise(rng, 512, 9) * .4
    t = np.clip(val * .55 + (gr - .5) * .6 + step(0.0, .35, .35 - fy) * .30, 0, 1); rgb = mix((1, .98, .95), (.45, .41, .39), t) * (1 - .72 * np.maximum(gap, low))[..., None]
    return rgb, fy * .55 + val * .12 + (gr - .5) * .12 - np.maximum(gap, low) * .6, .9 + 0 * u, 5.0

def ends(rng):
    """Stirnholz: Jahrringe um die Mitte (nicht kachelbar, UV 0..1 ueber die Schnittflaeche)."""
    u, v = grid(); x = u - .5; y = v - .5; a = np.arctan2(y, x) / (2 * np.pi) % 1; r = np.hypot(x, y) * 2; w = r + .06 * (vnoise(rng, 9, 3, a, r % 1) - .5) + .03 * (fbm(rng, 6, 6, 3) - .5)
    ring = np.abs(((w * 13 + .8 * vnoise(rng, 1, 13, a, np.clip(w, 0, .99))) % 1) - .5) * 2; ray = vnoise(rng, 150, 3, a, r % 1); cr = np.zeros_like(u)
    for c in rng.random(5): cr = np.maximum(cr, (1 - step(.0, .005, np.abs(((a - c + .5) % 1) - .5) * r)) * step(.12, .3, r) * (r < rng.uniform(.6, 1.1)))
    t = np.clip(step(.35, 1, ring) * .55 + (ray - .5) * .3 + step(.75, 1.0, r) * .35, 0, 1); rgb = mix((1, .97, .92), (.55, .43, .33), t) * (1 - .6 * cr)[..., None]
    return rgb, .6 - step(.5, 1, ring) * .3 - cr * .5, .85 + 0 * u, 2.4

def soil(rng):
    u, v = grid(); a = fbm(rng, 6, 6, 6, .6); d1, d2, cid = worley(rng, 44, u + .012 * (fbm(rng, 40, 40, 2) - .5), v + .012 * (fbm(rng, 40, 40, 2) - .5)); st = (1 - step(.14, .40, d1)) * (cid > .80)
    rgb = mix((1, .96, .9), (.48, .42, .38), np.clip(1.15 - a * 1.4, 0, 1)); rgb = rgb * (1 - st[..., None] * .3) + np.array([.90, .88, .86]) * st[..., None] * .3 * (.7 + .6 * cid[..., None])
    return rgb, a * .6 + st * .35, .97 + 0 * u, 4.5

def moss(rng):
    """Moospolster: weiche Kissen aus kurzen Trieben, dazwischen dunkle Mulden."""
    u, v = grid(); wu = u + .03 * (fbm(rng, 7, 7, 3) - .5); wv = v + .03 * (fbm(rng, 7, 7, 3) - .5); d1, d2, cid = worley(rng, 9, wu, wv); e1, _, c2 = worley(rng, 70, wu, wv)
    pad = np.clip(1 - d1 * .95, 0, 1); f = np.clip(1 - e1 * 1.2, 0, 1); t = np.clip(1.05 - pad * .75 - f * .45, 0, 1); rgb = mix((1, 1, .86), (.40, .47, .36), t) * (.86 + .14 * c2)[..., None]
    return rgb, pad * .8 + f * .22, .97 + 0 * u, 4.0

def plain(rng):
    """Leder, Kunststoff, Lack, Haut: nur leise Flecken und feines Korn."""
    a = fbm(rng, 4, 4, 5); f = fbm(rng, 60, 60, 3, .6)
    return mix((1, 1, 1), (.80, .79, .77), np.clip((a - .3) * 1.1 + (f - .5) * .3, 0, 1)), a * .25 + f * .3, .62 + a * .2, 1.0

def fur(rng):
    """Kurzes Fell: Haare laengs U in gewellten Bueschen, Spitzen hell, dazwischen dunkler Grund."""
    u, v = grid(); wv = (v + .030 * (fbm(rng, 5, 5, 3) - .5) + .010 * (vnoise(rng, 16, 24) - .5)) % 1; wu = (u + .05 * (vnoise(rng, 6, 40) - .5)) % 1
    hair = vnoise(rng, 12, 150, wu, wv) * .5 + vnoise(rng, 20, 256, wu, wv) * .5; tuft = vnoise(rng, 9, 44, wu, wv); big = fbm(rng, 3, 3, 3)
    t = np.clip(1.08 - hair * .75 - tuft * .42 + (.5 - big) * .35, 0, 1); return mix((1, .98, .94), (.52, .45, .40), t), hair * .55 + tuft * .45, .97 + 0 * u, 3.4

def plaster(rng):
    """Kalkputz: von Hand abgezogen, wolkige Kellenzuege, feines Korn, wenige Haarrisse."""
    u, v = grid(); wu = u + .10 * (fbm(rng, 3, 3, 3) - .5); wv = v + .10 * (fbm(rng, 3, 3, 3) - .5)
    big = fbm(rng, 3, 3, 4); d1, d2, cid = worley(rng, 7, wu, wv); pull = vnoise(rng, 5, 60, wu, wv) * .5 + vnoise(rng, 60, 7, wv, wu) * .5; fine = fbm(rng, 70, 70, 3, .6)
    e1, e2, _ = worley(rng, 3, wu, wv); crack = (1 - step(0.0, .010, e2 - e1)) * step(.60, .72, fbm(rng, 4, 4, 3))
    h = big * .45 + cid * .10 * step(0, .30, d2 - d1) + (pull - .5) * .16 + (fine - .5) * .13 - crack * .10
    t = np.clip((.62 - norm(big)) * 1.0 + (.5 - pull) * .55 + (.5 - fine) * .35 + (cid - .5) * .30 + .12, 0, 1)
    return mix((1, 1, 1), (.80, .765, .70), t) * (1 - .22 * crack)[..., None], h, .92 - fine * .06, 2.6

# name: (Funktion, Startwert, Kachelgroesse in Metern (laengs, quer))
SURFACES = {"wood": (wood, 11, (1.6, 0.8)), "wood_old": (wood_old, 12, (1.6, 0.8)), "paint": (paint, 13, (1.8, 0.9)), "bark": (bark, 14, (1.5, 1.0)),
            "bark_birch": (bark_birch, 15, (1.4, 1.0)), "rock": (rock, 16, (1.8, 1.8)), "metal": (metal, 17, (0.9, 0.9)), "rust": (rust, 18, (0.7, 0.7)),
            "cloth": (cloth, 19, (0.35, 0.35)), "rope": (rope, 20, (0.20, 0.08)), "shingle": (shingle, 21, (2.0, 2.0)), "ends": (ends, 22, (1.0, 1.0)),
            "soil": (soil, 23, (1.5, 1.5)), "plain": (plain, 24, (0.8, 0.8)), "moss": (moss, 25, (0.9, 0.9)), "fur": (fur, 26, (0.26, 0.20)),
            "plaster": (plaster, 27, (1.0, 0.9))}

def write(name):
    fn, seed, tile = SURFACES[name]; rgb, h, rough, k = fn(np.random.default_rng(seed)); rgb = np.clip(rgb, 0, 1)
    h = np.clip(h, -1, 2); gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * .5; gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * .5
    s = k * N / 256.; nx, ny = -gx * s, gy * s; nz = np.ones_like(h); l = np.sqrt(nx * nx + ny * ny + 1); nm = np.stack([nx / l, ny / l, nz / l], -1) * .5 + .5
    blur = np.real(np.fft.ifft2(np.fft.fft2(h) * np.exp(-(np.fft.fftfreq(N)[:, None] ** 2 + np.fft.fftfreq(N)[None, :] ** 2) * (2 * np.pi * 12) ** 2 / 2)))
    ao = np.clip(1 - np.clip(blur - h, 0, 1) * 1.8, .35, 1); orm = np.stack([ao, np.clip(rough, .05, 1), 0 * h], -1)
    lin = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
    for part, img in (("albedo", rgb), ("normal", nm), ("orm", orm)): Image.fromarray((img * 255 + .5).astype(np.uint8)).save(OUT / f"{name}_{part}.png")
    return name, {"tile_m": list(tile), "mean": [round(float(x), 4) for x in lin.reshape(-1, 3).mean(0)]}

if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True); arg = lambda k: next((a.split("=", 1)[1] for a in sys.argv if a.startswith(f"--{k}=")), "")
    names = [n for n in SURFACES if not arg("only") or n in arg("only").split(",")]; meta_file = OUT / "surfaces.json"
    meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}
    with ProcessPoolExecutor(3) as ex: meta.update(dict(ex.map(write, names)))
    meta_file.write_text(json.dumps({k: meta[k] for k in SURFACES if k in meta}, indent=1) + "\n", encoding="utf-8")
    if arg("sheet"):
        s = 300; sheet = Image.new("RGB", (s * 7, s * 2 * ((len(names) + 6) // 7)))
        for i, n in enumerate(names):
            for j, p in enumerate(("albedo", "normal")): sheet.paste(Image.open(OUT / f"{n}_{p}.png").resize((s, s)), (i % 7 * s, (i // 7 * 2 + j) * s))
        sheet.save(arg("sheet"))
    print("SURF OK", len(names), "Oberflaechen")
