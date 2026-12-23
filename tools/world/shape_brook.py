#!/usr/bin/env python3
"""Bach im Osten: entspringt am Fuss des Turmhuegels und laeuft durch die Uferwiese in den See (tuning.json -> brook).

Liest die Rohhoehen des Kerns (tools/world/heights_core_raw.bin, Stand ohne Bach) und brook.points, schreibt
  godot/assets/map/heights_core.bin   Kernhoehen mit eingeschnittenem Bachbett
  godot/assets/map/brook.json         Mittellinie: [x, z, Spiegel, halbe Breite, Gefaelle 0..1] alle step_m
  godot/assets/map/splat_core.png     Bodenart: Kies im Bett, Gras an der Boeschung
Das Wasser faellt immer: der Spiegel ist das laufende Minimum des Gelaendes. An steilen Stellen bildet er Stufen (kleine Faelle).
Danach:  python tools/world/shape_far.py
         godot --headless --path godot --script res://tools/bake_world.gd -- --brook
         python tools/map/gen_map_image.py --out godot/assets/map/map_paper.png --size-m 3200
Mehrfach ausfuehren schadet nicht; einmal gefaellte Tannen kommen nur ueber git zurueck.   [--check] = nur rechnen
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shape_far import blur, sample, smooth, vnoise

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / "godot/assets/map"
RAW = ROOT / "tools/world/heights_core_raw.bin"
HALF = 320.0


def spline(points, step):
    """Catmull-Rom durch die Stuetzpunkte, danach gleichmaessig alle step Meter."""
    p = np.asarray(points, float); p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]]); out = []
    for a, b, c, d in zip(p, p[1:], p[2:], p[3:]):
        for t in np.linspace(0, 1, 40, endpoint=False):
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    out = np.array(out + [p[-2]]); s = np.r_[0, np.cumsum(np.hypot(*np.diff(out, axis=0).T))]
    at = np.linspace(0, s[-1], int(s[-1] / step) + 1)
    return np.c_[np.interp(at, s, out[:, 0]), np.interp(at, s, out[:, 1])], at


def soft(a, n):
    k = np.hanning(2 * n + 3)[1:-1]; k /= k.sum()
    return np.convolve(np.pad(a, n, mode="edge"), k, mode="valid")


def course(raw, d):
    line, s = spline(d["points"], d["step_m"]); u = s / s[-1]; n = len(s)
    # Maeander: seitlich schwingen, an Quelle und Muendung ruhig
    tan = np.gradient(line, axis=0); tan /= np.hypot(*tan.T)[:, None]; side = np.c_[-tan[:, 1], tan[:, 0]]
    swing = (np.sin(s / d["meander_m"] * 2 * np.pi) + .5 * np.sin(s / d["meander_m"] * 2 * np.pi * 1.73 + 1.1)) * d["meander_amp_m"] * smooth(np.minimum(u, 1 - u) / .08)
    line = line + side * swing[:, None]
    half = (d["width_m"][0] + (d["width_m"][1] - d["width_m"][0]) * u) * .5 * (1 + .22 * np.sin(s / 7.3) * np.sin(s / 3.1 + 2))
    low = np.min([sample(raw, 2 * HALF, line[:, 0] + side[:, 0] * o, line[:, 1] + side[:, 1] * o) for o in (-3, -1.5, 0, 1.5, 3)], axis=0)
    base = np.minimum.accumulate(soft(low, 8))
    fall = soft(np.abs(np.gradient(base, d["step_m"])), 10); steep = smooth((fall - .03) / .05); k = d["step_height_m"]
    t = base / k; frac = t - np.floor(t); stairs = k * (np.floor(t) + smooth(frac / .3)) - k * .75
    level = np.minimum.accumulate(np.maximum(base - .15, d["mouth_y"]) * (1 - steep) + stairs * steep)
    level = np.maximum(level, d["mouth_y"])
    rush = np.clip(np.abs(np.gradient(level, d["step_m"])) / .35, 0, 1)
    return line, s, level, half, soft(rush, 1)


def carve(raw, d, line, level, half):
    n = raw.shape[0]; lin = np.linspace(-HALF, HALF, n); out = raw.copy(); dist = np.full((n, n), 99.0)
    reach = d["bank_m"] + half.max() + 2; cell = lin[1] - lin[0]
    lo = np.maximum(((line.min(0) - reach + HALF) / cell).astype(int), 0); hi = np.minimum(((line.max(0) + reach + HALF) / cell).astype(int) + 2, n)
    X, Z = np.meshgrid(lin[lo[0]:hi[0]], lin[lo[1]:hi[1]])
    q = np.hypot(X[..., None] - line[:, 0], Z[..., None] - line[:, 1]); i = q.argmin(-1); r = np.take_along_axis(q, i[..., None], -1)[..., 0]
    h, L = half[i], level[i]; part = raw[lo[1]:hi[1], lo[0]:hi[0]]
    bed = L - d["depth_m"] * np.clip(1.15 - (r / h) ** 2, -.35, 1)
    lip = np.maximum(bed, np.minimum(L + d["lip_m"], bed + 9 * (r > h)))
    shape = np.where(r < h * 1.05, bed, L + d["lip_m"] * smooth((r - h) / .9))
    away = smooth((r - h - .9) / d["bank_m"])
    out[lo[1]:hi[1], lo[0]:hi[0]] = np.where(r < h + .9 + d["bank_m"], shape * (1 - away) + np.maximum(part, L + d["lip_m"] * .8) * away, part)
    far = (r >= h + .9 + d["bank_m"]) ; out[lo[1]:hi[1], lo[0]:hi[0]][far] = part[far]
    dist[lo[1]:hi[1], lo[0]:hi[0]] = r - h
    return out, dist


def paint(dist, d):
    path = MAP / "splat_core.png"; img = np.asarray(Image.open(path).convert("RGBA")).astype(float); n = img.shape[0]
    lin = np.linspace(-HALF, HALF, n); X, Z = np.meshgrid(lin, lin); q = dist + (vnoise(X / 2.6, Z / 2.6, 21) - .5) * 1.6
    green = np.clip((d["green_m"] - q) / 1.5, 0, 1)[..., None] * (1 - np.clip(img[..., 1:2] / 60, 0, 1) * (dist[..., None] > 1)); gravel = np.clip((.55 - q) / .7, 0, 1)[..., None]
    out = img * (1 - green) + np.array([255, 0, 0, 0.]) * green
    out = out * (1 - gravel) + np.array([0, 118, 0, 137.]) * gravel
    changed = int((np.abs(out - img).max(-1) > 2).sum())
    if "--check" not in sys.argv: Image.fromarray(out.round().astype(np.uint8), "RGBA").save(path)
    return changed


if __name__ == "__main__":
    d = json.loads((ROOT / "data/tuning.json").read_text(encoding="utf-8"))["brook"]
    if not RAW.exists(): RAW.write_bytes((MAP / "heights_core.bin").read_bytes())
    raw = np.fromfile(RAW, "<f4"); n = int(round(len(raw) ** .5)); raw = raw.reshape(n, n).astype(float)
    line, s, level, half, rush = course(raw, d); core, dist = carve(raw, d, line, level, half)
    print(f"BACH OK, {s[-1]:.0f} m, Spiegel {level[0]:.1f} bis {level[-1]:.1f} m, tiefster Einschnitt {(raw - core).max():.1f} m, Aufschuettung {(core - raw).max():.1f} m, {int(((rush[1:] > .5) & (rush[:-1] <= .5)).sum())} Stufen")
    if "--check" not in sys.argv:
        core.astype("<f4").tofile(MAP / "heights_core.bin")
        (MAP / "brook.json").write_text(json.dumps({"_doc": "erzeugt von tools/world/shape_brook.py: x, z, Spiegel, halbe Breite, Gefaelle", "step_m": d["step_m"], "line": [[round(float(v), 3) for v in row] for row in np.c_[line, level, half, rush]]}) + "\n", encoding="utf-8", newline="\n")
    print(f"  {paint(dist, d)} Pixel Bodenart")
