#!/usr/bin/env python3
"""Fertiges Fern-Gelaende aus den Rohhoehen (gen_map_source.py, «komplett fix», bleibt unangetastet).

Liest heights_core.bin, heights_far.bin und tuning.json -> far_land, schreibt godot/assets/map/heights_land.bin
(float32 LE, far_n x far_n, gleiche Ordnung wie heights_far.bin). Daraus backt bake_world.gd das Mesh terrain_far.res,
und gen_map_image.py zeichnet dieselben Hoehen auf die Papierkarte. Drei Schritte:
  1. See (far_land.lake): Ellipse mit gewelltem Rand, flaches Ufer, Inseln.
     Die Bucht bei der Muendung des Bachs kommt aus tuning.json -> brook.inlet.
  2. Naht: am Kernquadrat gleich hoch wie der Kern, ueber feather_m weich auf die Rohhoehe. Die Rohdaten liegen dort
     bis 25 m zu hoch und begruben den Wald in den Ecken des Kerns.
  3. Innerhalb des Kerns inner_drop_m unter dem Boden, nichts sticht durch.

  python tools/world/shape_far.py
  godot --headless --path godot --script res://tools/bake_world.gd -- --only-far
"""
import json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
MAP = ROOT / "godot/assets/map"
RAW_INNER_M = 20.0          # wie gen_map_source.py: Rohhoehen gelten erst ausserhalb r > core/2 - 20


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def vnoise(x, z, seed):
    g = np.random.default_rng(seed).random((130, 130))
    fx, fz = x + 64, z + 64
    ix, iz = np.floor(fx).astype(int) % 129, np.floor(fz).astype(int) % 129
    tx, tz = smooth(fx - np.floor(fx)), smooth(fz - np.floor(fz))
    return (g[iz, ix] * (1 - tx) + g[iz, ix + 1] * tx) * (1 - tz) + (g[iz + 1, ix] * (1 - tx) + g[iz + 1, ix + 1] * tx) * tz


def blur(a, sigma):
    r = max(1, int(np.ceil(sigma * 3)))
    k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    k /= k.sum()
    for axis in (0, 1):
        pad = [(0, 0), (0, 0)]
        pad[axis] = (r, r)
        p = np.pad(a, pad, mode="edge")
        a = sum(w * np.take(p, range(i, i + a.shape[axis]), axis=axis) for i, w in enumerate(k))
    return a


def sample(grid, size, x, z):
    n = grid.shape[0]
    fx = np.clip((x + size / 2) / size * (n - 1), 0, n - 1.000001)
    fz = np.clip((z + size / 2) / size * (n - 1), 0, n - 1.000001)
    ix, iz = fx.astype(int), fz.astype(int)
    tx, tz = fx - ix, fz - iz
    return (grid[iz, ix] * (1 - tx) + grid[iz, ix + 1] * tx) * (1 - tz) + (grid[iz + 1, ix] * (1 - tx) + grid[iz + 1, ix + 1] * tx) * tz


def build():
    meta = json.loads((MAP / "map.json").read_text(encoding="utf-8"))
    d = json.loads((ROOT / "data/tuning.json").read_text(encoding="utf-8"))["far_land"]
    cn, fn, half = int(meta["core_n"]), int(meta["far_n"]), float(meta["core_size"]) / 2
    core = np.fromfile(MAP / "heights_core.bin", "<f4").reshape(cn, cn).astype(float)
    far = np.fromfile(MAP / "heights_far.bin", "<f4").reshape(fn, fn).astype(float)
    line = np.linspace(-float(meta["far_size"]) / 2, float(meta["far_size"]) / 2, fn)
    X, Z = np.meshgrid(line, line)
    far = np.where(np.hypot(X, Z) > half - RAW_INNER_M, far, 0.0)
    # Huegel im Tal leicht glaetten (das Raster ist groeber als ihr feinstes Rauschen), die Berge bleiben schroff
    h = np.where(far < d["smooth_below_m"], blur(far, d["smooth_cells"]), far)

    # 1. See
    k = d["lake"]
    (cx, cz), (ax, az), level = k["center_xz"], k["half_m"], k["level_y"]
    wob = (vnoise(X / k["wobble_m"], Z / k["wobble_m"], 5) * 0.65 + vnoise(X / k["wobble_m"] * 2.3, Z / k["wobble_m"] * 2.3, 6) * 0.35) * 2 - 1
    s = (np.hypot((X - cx) / ax, (Z - cz) / az) - 1 + wob * k["wobble"]) * min(ax, az)      # rund Meter bis zum Ufer, im Wasser negativ
    bed = level - np.clip(-s * k["bed_slope"], 0.4, k["depth_m"])
    shore = level + 0.5 + k["shore_slope"] * np.clip(s, 0, None)
    wet = smooth((s + 9) / 18)
    lake = bed * (1 - wet) + shore * wet
    h = lake + (h - lake) * smooth((s - k["shore_m"] * 0.15) / k["shore_m"])
    h = np.where(s > 9, np.maximum(h, level + 0.5), h)
    for ix, iz, r, top in k["islands"]:
        q = np.hypot(X - ix, Z - iz) / r
        h = np.maximum(h, level - 3 + (top + 3) * smooth(1.35 - q))

    # 2. Naht
    cx2, cz2 = np.clip(X, -half, half), np.clip(Z, -half, half)
    edge = sample(blur(core, d["edge_smooth_m"] / (2 * half / (cn - 1))), 2 * half, cx2, cz2)
    dist = np.hypot(X - cx2, Z - cz2)
    h = edge + (h - edge) * smooth(dist / d["feather_m"])

    # Bucht bis zur Muendung des Bachs; daneben bleibt das Land am Kernrand ueber dem Seespiegel
    inlet = json.loads((ROOT / "data/tuning.json").read_text(encoding="utf-8"))["brook"]["inlet"]
    near = np.full(h.shape, 99.0)
    for (ax_, az_, ar), (bx_, bz_, br) in zip(inlet, inlet[1:]):
        t = np.clip(((X - ax_) * (bx_ - ax_) + (Z - az_) * (bz_ - az_)) / ((bx_ - ax_) ** 2 + (bz_ - az_) ** 2), 0, 1)
        near = np.minimum(near, np.hypot(X - ax_ - t * (bx_ - ax_), Z - az_ - t * (bz_ - az_)) - (ar + t * (br - ar)))
    dry = (X > half) & (X < cx - ax - k["margin_m"][0] + 40) & (near > 0)
    h = np.where(dry, np.maximum(h, level + 0.4), h)
    h = np.where((X > half) & (near <= 0), np.minimum(h, level - 0.9), h)

    # 3. unter dem Kern verschwinden
    inside = (np.abs(X) < half) & (np.abs(Z) < half)
    depth = half - np.maximum(np.abs(X), np.abs(Z))
    drop = np.minimum(d["inner_drop_m"], d["lip_m"] + depth * d["inner_drop_m"] / 40.0)
    return np.where(inside, sample(core, 2 * half, X, Z) - drop, h).astype("<f4"), core, X, Z, half, level


if __name__ == "__main__":
    h, core, X, Z, half, level = build()
    h.tofile(MAP / "heights_land.bin")
    ring = (np.maximum(np.abs(X), np.abs(Z)) > half) & (np.maximum(np.abs(X), np.abs(Z)) < half + 19)
    step = np.abs(h - sample(core, 2 * half, np.clip(X, -half, half), np.clip(Z, -half, half)))[ring]
    cell = (X[0, 1] - X[0, 0]) ** 2
    print(f"FAR OK, Stufe am Kernrand hoechstens {step.max():.1f} m, im Mittel {step.mean():.1f} m, Wasserflaeche {((h < level) & (np.hypot(X, Z) < 1500) & (X > half)).sum() * cell / 1e4:.0f} ha")
